# Bulk Put on LongBuffer, FloatBuffer, and DoubleBuffer

## 1. What Is Bulk Put Used For?

`LongBuffer`, `FloatBuffer`, and `DoubleBuffer` belong to Java NIO and are used to store and manipulate primitive `long`, `float`, and `double` values respectively. Beyond single-element writes via `put(value)`, each class provides bulk `put` methods to transfer multiple elements in a single call.

Bulk put is useful when:

- Copying a slice from a primitive array into a buffer.
- Transferring remaining data from one typed buffer to another buffer of the same type.
- Writing data in batches to reduce method-call overhead in code.
- Preparing data for subsequent NIO processing steps.

The bulk put APIs of all three classes follow the same usage model:

| Buffer | Source array | Source buffer |
| --- | --- | --- |
| `LongBuffer` | `long[]` | `LongBuffer` |
| `FloatBuffer` | `float[]` | `FloatBuffer` |
| `DoubleBuffer` | `double[]` | `DoubleBuffer` |

These are stable NIO APIs present since earlier Java versions and still usable in modern Java. This lesson situates them in a JDK 16 environment; bulk put should not be mistaken for a new feature introduced specifically in Java 16.

Lesson objectives:

- Use `put(array)` and `put(array, offset, length)`.
- Use `put(sourceBuffer)` to transfer multiple elements between typed buffers.
- Understand the effects on `position`, `limit`, and `remaining`.
- Distinguish relative bulk put from single-element write operations.
- Handle `BufferOverflowException`, `ReadOnlyBufferException`, and array bounds errors.
- Choose an appropriate copy approach without unintentionally altering source state.

## 2. Common Bulk Put Overloads

For `LongBuffer`, commonly used overloads include:

~~~java
LongBuffer put(long[] src)
LongBuffer put(long[] src, int offset, int length)
LongBuffer put(LongBuffer src)
~~~

`FloatBuffer` and `DoubleBuffer` provide equivalent overloads for their respective primitive types:

~~~java
FloatBuffer put(float[] src)
FloatBuffer put(float[] src, int offset, int length)
FloatBuffer put(FloatBuffer src)

DoubleBuffer put(double[] src)
DoubleBuffer put(double[] src, int offset, int length)
DoubleBuffer put(DoubleBuffer src)
~~~

Meanings:

- `put(src)`: copies all elements of the array into the destination buffer.
- `put(src, offset, length)`: copies `length` elements from the source array, starting at `offset`.
- `put(srcBuffer)`: copies the remaining elements of the source buffer, i.e., the region from `srcBuffer.position()` up to before `srcBuffer.limit()`.

These methods are relative operations: on success, the destination buffer's `position` advances by the number of elements written. For the overload taking a source buffer, the source buffer's `position` is also updated after transferring data.

## 3. Bulk Put from an Array with put(array)

Example with `LongBuffer`:

~~~java
import java.nio.LongBuffer;

class LongArrayPut {
    public static void main(String[] args) {
        long[] values = {10L, 20L, 30L, 40L};

        LongBuffer buffer = LongBuffer.allocate(6);
        buffer.put(values);

        System.out.println(buffer.position()); // 4
        System.out.println(buffer.limit());    // 6
        System.out.println(buffer.remaining()); // 2

        buffer.flip();

        while (buffer.hasRemaining()) {
            System.out.println(buffer.get());
        }
    }
}
~~~

After `put(values)`:

- Four elements from the array are written into the buffer.
- Destination buffer's `position` increases from 0 to 4.
- `limit` remains 6.
- `remaining()` is 2 because the buffer can still accept two more elements.

`put(values)` does not modify the source array. Java arrays have no `position` or `limit`; only the destination buffer's state is updated.

### FloatBuffer and DoubleBuffer

Usage is identical, differing only in the primitive type:

~~~java
import java.nio.FloatBuffer;
import java.nio.DoubleBuffer;

class FloatingPointPut {
    public static void main(String[] args) {
        float[] temperatures = {21.5f, 22.0f, 23.25f};
        FloatBuffer floatBuffer = FloatBuffer.allocate(5);
        floatBuffer.put(temperatures);

        double[] measurements = {1.25, 2.5, 5.0};
        DoubleBuffer doubleBuffer = DoubleBuffer.allocate(5);
        doubleBuffer.put(measurements);

        System.out.println(floatBuffer.position());  // 3
        System.out.println(doubleBuffer.position()); // 3
    }
}
~~~

There is no automatic type conversion between typed buffers in bulk put. `FloatBuffer` takes `float[]` or `FloatBuffer`; `DoubleBuffer` takes `double[]` or `DoubleBuffer`; `LongBuffer` takes `long[]` or `LongBuffer`.

## 4. Copying an Array Slice with put(array, offset, length)

When transferring only part of an array, use the overload with `offset` and `length`:

~~~java
import java.nio.LongBuffer;

class LongArraySlicePut {
    public static void main(String[] args) {
        long[] source = {100L, 200L, 300L, 400L, 500L};

        LongBuffer target = LongBuffer.allocate(4);
        target.put(source, 1, 3);

        System.out.println(target.position()); // 3

        target.flip();
        while (target.hasRemaining()) {
            System.out.println(target.get());
        }
    }
}
~~~

The written values are `200`, `300`, `400`.

Parameters:

- `src`: source array.
- `offset`: first index in the source array.
- `length`: number of elements to copy.

The source range is the half-open interval `[offset, offset + length)`. Array bounds must be valid: `offset >= 0`, `length >= 0`, and `offset + length` must not exceed `src.length`.

You can use this overload with `FloatBuffer` and `DoubleBuffer` in the same way:

~~~java
float[] floatSource = {1.0f, 2.0f, 3.0f, 4.0f};
FloatBuffer floatTarget = FloatBuffer.allocate(3);
floatTarget.put(floatSource, 1, 2); // Writes 2.0f, 3.0f

double[] doubleSource = {10.0, 20.0, 30.0, 40.0};
DoubleBuffer doubleTarget = DoubleBuffer.allocate(3);
doubleTarget.put(doubleSource, 0, 3); // Writes the first three elements
~~~

If `offset` or `length` is invalid, the method throws `IndexOutOfBoundsException`. If the destination buffer lacks room, it throws `BufferOverflowException`.

## 5. Bulk Put from Another Typed Buffer

You can copy the remaining part of a source buffer into a destination buffer of the same type:

~~~java
import java.nio.LongBuffer;

class LongBufferToBuffer {
    public static void main(String[] args) {
        LongBuffer source = LongBuffer.wrap(
            new long[] {11L, 22L, 33L, 44L}
        );

        source.position(1);
        LongBuffer target = LongBuffer.allocate(5);

        target.put(source);

        System.out.println(source.position()); // 4
        System.out.println(source.limit());    // 4
        System.out.println(target.position()); // 3
        System.out.println(target.limit());    // 5
    }
}
~~~

`source.position(1)` sets the next read position at element `22`. Because `source.remaining()` equals 3, bulk put transfers `22`, `33`, and `44`.

On success:

- `source.position()` is advanced to `source.limit()`.
- `target.position()` increases by the number of elements copied.
- Both buffers' `limit` values remain unchanged.

Examples with the remaining types:

~~~java
FloatBuffer floatSource = FloatBuffer.wrap(
    new float[] {1.5f, 2.5f, 3.5f}
);
floatSource.position(1);

FloatBuffer floatTarget = FloatBuffer.allocate(4);
floatTarget.put(floatSource); // Copies 2.5f, 3.5f

DoubleBuffer doubleSource = DoubleBuffer.wrap(
    new double[] {10.0, 20.0, 30.0}
);
doubleSource.position(1);

DoubleBuffer doubleTarget = DoubleBuffer.allocate(4);
doubleTarget.put(doubleSource); // Copies 20.0, 30.0
~~~

Source and destination must have the same buffer type. You cannot pass a `DoubleBuffer` directly into `FloatBuffer.put(...)` or `LongBuffer.put(...)`.

## 6. Understanding position, limit, and remaining During Bulk Put

Relative bulk put writes data starting at the destination buffer's current `position`. The number of writable elements is:

\[
remaining = limit - position
\]

Before writing `n` elements, the destination buffer must satisfy:

\[
n \le limit - position
\]

Example:

~~~java
LongBuffer buffer = LongBuffer.allocate(8);

buffer.position(2);
buffer.limit(6);

long[] values = {10L, 20L, 30L};

buffer.put(values);
~~~

The buffer has `remaining() = 6 - 2 = 4`, so there is enough room for three elements. Afterward:

- New `position` is 5.
- `limit` remains 6.
- `remaining()` is 1.

If a buffer only has two slots left when writing three elements, the operation fails with `BufferOverflowException`.

### Capacity Is Not Equivalent to Remaining

`capacity` is the allocated storage, `limit` is the active boundary, and `position` is the next operation location. Relative bulk put uses `remaining()`, not the full `capacity`, to decide whether enough space is available.

For example, a buffer with capacity 10 yet position 7 and limit 9 only has space for 2 elements. Having capacity 10 does not permit writing three more elements in the current state.

If you want to write across the entire allocated capacity, call `clear()` before writing. `clear()` resets `position` to 0 and `limit` to `capacity`; it does not erase old content in memory.

## 7. Combining Bulk Put with flip and Reading Data

A common workflow is writing multiple elements and then switching the buffer to read mode with `flip()`:

~~~java
import java.nio.FloatBuffer;

class FloatBatch {
    public static void main(String[] args) {
        FloatBuffer buffer = FloatBuffer.allocate(6);

        buffer.put(new float[] {1.0f, 2.0f, 3.0f});
        buffer.put(new float[] {4.0f, 5.0f});

        System.out.println(buffer.position()); // 5

        buffer.flip();

        while (buffer.hasRemaining()) {
            float value = buffer.get();
            System.out.println(value);
        }
    }
}
~~~

Before `flip()`, the buffer is in write mode:

- `position` equals the number of elements written.
- `limit` equals the initial `capacity` (if unchanged).

After `flip()`:

- `limit` is set to the old `position`.
- `position` is set to 0.
- Subsequent reads traverse the exact region just written.

`flip()` does not copy data or modify elements inside the buffer; it only updates state.

## 8. Checking Sufficient Space Before Bulk Put

You can proactively check `remaining()` to provide clear diagnostics before writing:

~~~java
import java.nio.BufferOverflowException;
import java.nio.LongBuffer;

class CheckedLongPut {
    static void putAll(LongBuffer target, long[] source) {
        if (source.length > target.remaining()) {
            throw new BufferOverflowException();
        }

        target.put(source);
    }
}
~~~

In most cases, manual pre-checking is unnecessary because `put` already checks and throws `BufferOverflowException` per its contract. Explicit checking is useful when reporting errors at a custom API layer or combining multiple business rules.

If checking manually, use `remaining()` rather than `capacity() - position` to reflect the buffer's current state even when `limit` is smaller than `capacity`.

When the source is another buffer, the number of elements to transfer is `source.remaining()`:

~~~java
if (source.remaining() > target.remaining()) {
    throw new IllegalArgumentException("Target has insufficient remaining space");
}

target.put(source);
~~~

This example explicitly turns insufficient space into `IllegalArgumentException` per the helper's contract. Without such a requirement, you can let `target.put(source)` throw `BufferOverflowException`.

## 9. Read-Only Buffers and ReadOnlyBufferException

A buffer created via `asReadOnlyBuffer()` does not permit writing. Any `put` method, including bulk put, throws `ReadOnlyBufferException`.

~~~java
import java.nio.LongBuffer;

class ReadOnlyExample {
    public static void main(String[] args) {
        LongBuffer writable = LongBuffer.allocate(4);
        LongBuffer readOnly = writable.asReadOnlyBuffer();

        // Throws ReadOnlyBufferException.
        readOnly.put(new long[] {1L, 2L});
    }
}
~~~

Check `isReadOnly()` when an API needs to report an error or decide behavior before writing:

~~~java
if (target.isReadOnly()) {
    throw new IllegalArgumentException("Target buffer is read-only");
}

target.put(values);
~~~

Here the helper chooses a custom exception for its own contract. When calling NIO APIs directly, the standard exception is `ReadOnlyBufferException`.

Do not confuse a read-only buffer with a buffer where `remaining() == 0`:

- Read-only: writes are forbidden even when space remains.
- No remaining space: writes are permitted by access rights yet no space is left; bulk put throws `BufferOverflowException`.

## 10. Exceptions to Know

| Exception | Common cause |
| --- | --- |
| `BufferOverflowException` | Number of elements to write exceeds `target.remaining()`. |
| `ReadOnlyBufferException` | Destination buffer does not permit writes. |
| `IndexOutOfBoundsException` | `offset` or `length` of the source array slice is invalid. |
| `NullPointerException` | Source array or source buffer is null. |
| `IllegalArgumentException` | For `put(sourceBuffer)`, source and destination are the exact same buffer object. |

With `put(sourceBuffer)`, do not pass the destination buffer itself as the source. If you need to read from the same data region while keeping an independent position state, consider `duplicate()` or `slice()` according to the intended data region; however, understand that they share content with the original buffer.

Bulk put methods validate conditions before completing the operation. When a capacity or write-permission error occurs, do not rely on partial data having been copied; handle the exception and buffer state according to the API contract.

## 11. Preserving the Source Buffer's Position

`put(sourceBuffer)` advances the source's `position` to `limit` after copying. If you need to keep the source's position unchanged, use a view with independent state:

~~~java
LongBuffer source = LongBuffer.wrap(new long[] {10L, 20L, 30L});
source.position(1);

LongBuffer sourceView = source.duplicate();
LongBuffer target = LongBuffer.allocate(4);

target.put(sourceView);

System.out.println(source.position());     // 1
System.out.println(sourceView.position()); // 3
System.out.println(target.position());     // 2
~~~

`duplicate()` shares content with the original buffer while maintaining separate `position`, `limit`, and `mark`. Copying updates `sourceView`'s position without altering `source`'s position.

Note that `duplicate()` does not create a copy of the data. If one side writes to the shared memory, the other side observes the content change in the corresponding region.

If an independent snapshot is needed, copy the data into a separate buffer or array; do not treat `duplicate()` as a deep copy.

## 12. Synthesis Example for All Three Typed Buffers

The following example demonstrates bulk put from arrays, from a source buffer, and reading back:

~~~java
import java.nio.DoubleBuffer;
import java.nio.FloatBuffer;
import java.nio.LongBuffer;

public class TypedBufferBulkPut {
    public static void main(String[] args) {
        LongBuffer longs = LongBuffer.allocate(5);
        longs.put(new long[] {10L, 20L});
        longs.put(new long[] {30L, 40L, 50L}, 1, 2);
        longs.flip();

        FloatBuffer floats = FloatBuffer.allocate(4);
        FloatBuffer floatSource = FloatBuffer.wrap(
            new float[] {1.5f, 2.5f, 3.5f}
        );
        floatSource.position(1);
        floats.put(floatSource);
        floats.flip();

        DoubleBuffer doubles = DoubleBuffer.allocate(4);
        doubles.put(new double[] {0.25, 0.5, 0.75});
        doubles.flip();

        while (longs.hasRemaining()) {
            System.out.println("long: " + longs.get());
        }

        while (floats.hasRemaining()) {
            System.out.println("float: " + floats.get());
        }

        while (doubles.hasRemaining()) {
            System.out.println("double: " + doubles.get());
        }
    }
}
~~~

Analysis:

- `LongBuffer` writes the first two elements, then writes two elements from an array starting at offset 1.
- `FloatBuffer` receives the remaining portion of `floatSource`, since the source set `position` to 1.
- `DoubleBuffer` receives the entire `double` array.
- Each buffer calls `flip()` before reading back.
- Primitive types of source and destination always match.

## 13. Common Mistakes and Fixes

1. **Confusing `put(array, offset, length)` with `put(array, from, to)`:** the third parameter is the element count, not an upper bound.
2. **Using `capacity()` to compute currently available space:** relative bulk put relies on `remaining() = limit - position`.
3. **Forgetting position advances after writing:** after bulk put, destination `position` advances by the number of elements copied.
4. **Forgetting source position changes when using `put(sourceBuffer)`:** the source is consumed up to `limit`; use `duplicate()` if you need to preserve the original position.
5. **Writing too many elements:** check count against `remaining` or handle `BufferOverflowException`.
6. **Writing to a read-only buffer:** check `isReadOnly()` if needed or handle `ReadOnlyBufferException`.
7. **Passing a buffer of a different primitive type:** use matching pairs `LongBuffer`/`long[]`, `FloatBuffer`/`float[]`, `DoubleBuffer`/`double[]`.
8. **Using the destination buffer itself as source:** `put(sourceBuffer)` does not allow `source` to be the same object as `destination`.
9. **Assuming `duplicate()` copies data:** it only creates a view with independent state; content remains shared.
10. **Forgetting to flip before reading written data:** after writing, `position` sits at the end of the written region; call `flip()` to switch to read mode.

## 14. Practice Exercises

1. Create a `LongBuffer` with capacity 8 and write a 5-element array using `put(array)`. Record `position`, `limit`, and `remaining`.
2. Use `put(array, offset, length)` to copy the middle three elements of a `long[]` array.
3. Create a source `FloatBuffer`, change its `position`, and use `put(sourceBuffer)`. Observe both buffers' positions after copying.
4. Repeat the previous exercise with `DoubleBuffer`.
5. Try writing more elements than `target.remaining()` and observe `BufferOverflowException`.
6. Create a read-only buffer and call bulk put. Observe `ReadOnlyBufferException`.
7. Use `duplicate()` to copy data while keeping the source buffer's `position` unchanged.
8. Explain why `put(array, offset, length)` does not modify the source array.
9. Write a helper checking sufficient space with `remaining()` before calling bulk put.
10. Explain why `FloatBuffer` does not directly accept a `double[]` or `DoubleBuffer`.

## Key Takeaways

`LongBuffer`, `FloatBuffer`, and `DoubleBuffer` support bulk put from primitive arrays or source buffers of the same type. `put(array)` copies the entire array; `put(array, offset, length)` copies a slice; `put(sourceBuffer)` copies the remaining region from `position` to `limit` of the source. For relative bulk put, destination `position` advances by the number of elements written; when the source is a buffer, source `position` also advances to `limit` upon success. Writable capacity is determined by `remaining()`, not merely `capacity`. Read-only destinations trigger `ReadOnlyBufferException`, insufficient space triggers `BufferOverflowException`, and invalid array ranges trigger `IndexOutOfBoundsException`. Use `duplicate()` when independent positions are needed while sharing content; make an explicit copy if independent data is required. These are stable NIO APIs and continue to apply in modern Java.

**Official references:**

- [Java API – LongBuffer](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/LongBuffer.html)
- [Java API – FloatBuffer](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/FloatBuffer.html)
- [Java API – DoubleBuffer](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/DoubleBuffer.html)
- [Java API – Buffer](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/Buffer.html)
- [Java API – BufferOverflowException](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/BufferOverflowException.html)
- [Java API – ReadOnlyBufferException](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/ReadOnlyBufferException.html)
