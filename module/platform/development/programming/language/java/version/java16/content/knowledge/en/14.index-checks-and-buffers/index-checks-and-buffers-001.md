# Objects.checkIndex with long for Indices Exceeding the int Range

## 1. Why Are long Index Checks Needed?

Java has two overload groups of index-checking methods in `java.util.Objects`: one taking `int` and one taking `long`. The `long` overloads were added in Java 16 to help validate indices and ranges in data structures whose logical address space exceeds the `int` range.

For example, a file may have its size and read position represented as `long`. A segmented data store may also use a logical `long` index, even though each component array is still accessed using `int`.

~~~java
import java.util.Objects;

long fileSize = 5_000_000_000L;
long position = 4_000_000_000L;

long checked = Objects.checkIndex(position, fileSize);
~~~

`Objects.checkIndex(long, long)` validates that the index is non-negative and less than the length. If valid, the method returns that index; if invalid, it throws `IndexOutOfBoundsException`.

An important distinction: the `long` overloads allow checking a large index space, but they do not turn Java arrays or `ByteBuffer` into structures accessible with `long` indices. Java arrays still have `int`-typed length and index limits; large structures require APIs or storage designs that support `long` offsets, such as files, segmented data, or a custom abstraction.

Lesson objectives:

- Understand the `Objects.checkIndex(long, long)` overload introduced in Java 16.
- Distinguish checking a single index from checking a range.
- Use `checkFromToIndex` and `checkFromIndexSize` for ranges.
- Avoid casting `long` to `int` before validation.
- Apply long index checks to file offsets and large data structures.
- Understand the limitations of index checks and situations that require handling overflow.

## 2. The long Overloads in Objects

Java 16 provides three primary checking methods with `long` parameters:

~~~java
Objects.checkIndex(long index, long length)

Objects.checkFromToIndex(
    long fromIndex,
    long toIndex,
    long length
)

Objects.checkFromIndexSize(
    long fromIndex,
    long size,
    long length
)
~~~

All three methods return a `long` when the conditions are valid. They throw `IndexOutOfBoundsException` if the index or range is out of bounds.

| Method | Valid condition | Return value |
| --- | --- | --- |
| `checkIndex(index, length)` | `0 <= index < length` | `index` |
| `checkFromToIndex(from, to, length)` | `0 <= from <= to <= length` | `from` |
| `checkFromIndexSize(from, size, length)` | `0 <= from`, `0 <= size`, and the range of size `size` fits within `length` | `from` |

The two range overloads match two common ways of describing a range:

- Use `from` and `to` when you already have a start point and an end point, with `to` as the exclusive upper bound.
- Use `from` and `size` when you know the start point and the number of elements to process.

The corresponding `int` overloads have existed since earlier Java versions. This lesson focuses on the `long` overloads added in Java 16.

## 3. Checking a Single Index with checkIndex

A valid index must satisfy:

\[
0 \le index < length
\]

Example:

~~~java
import java.util.Objects;

class IndexDemo {
    static long checkedPosition(long index, long length) {
        return Objects.checkIndex(index, length);
    }

    public static void main(String[] args) {
        long length = 6_000_000_000L;

        long position = checkedPosition(4_500_000_000L, length);
        System.out.println(position); // 4500000000
    }
}
~~~

The method returns the checked index, so it can be used directly in an expression:

~~~java
long position = Objects.checkIndex(requestedPosition, dataLength);
~~~

If `requestedPosition` is negative or greater than or equal to `dataLength`, Java throws `IndexOutOfBoundsException`.

### Exclusive Upper Bound

With `length = 10`, valid indices are from `0` to `9`:

| Index | Result |
| ---: | --- |
| `-1` | Invalid |
| `0` | Valid |
| `9` | Valid |
| `10` | Invalid |

`length` represents the number of elements, not the last index. Therefore, do not use the condition `index <= length` for single-element access.

If `length` is `0`, no valid element index exists. Calling `Objects.checkIndex(0L, 0L)` will throw `IndexOutOfBoundsException`.

## 4. Checking a Range with checkFromToIndex

When an operation needs to process from position `fromIndex` up to before `toIndex`, use:

~~~java
long start = Objects.checkFromToIndex(fromIndex, toIndex, length);
~~~

The condition is:

\[
0 \le fromIndex \le toIndex \le length
\]

The range is a half-open interval `[fromIndex, toIndex)`: the start position is inclusive, and the end position is exclusive.

~~~java
import java.util.Objects;

class RangeDemo {
    static long checkedStart(long from, long to, long length) {
        return Objects.checkFromToIndex(from, to, length);
    }

    public static void main(String[] args) {
        long length = 8_000_000_000L;

        long start = checkedStart(
            2_000_000_000L,
            2_000_000_128L,
            length
        );

        System.out.println(start); // 2000000000
    }
}
~~~

An empty range is allowed if both bounds are equal and within limits:

~~~java
long start = Objects.checkFromToIndex(length, length, length);
~~~

This case returns `length`, representing an empty range at the end of the data. However, `length` is still not a valid index for reading an element with `checkIndex`.

## 5. Checking a Range with checkFromIndexSize

If you know the start position and the element count, use:

~~~java
long start = Objects.checkFromIndexSize(fromIndex, size, length);
~~~

The corresponding conditions are:

- `fromIndex` is non-negative.
- `size` is non-negative.
- The range starting at `fromIndex` with `size` elements must lie completely within data of length `length`.

Example:

~~~java
import java.util.Objects;

class SliceDemo {
    static long checkedStart(long from, long size, long length) {
        return Objects.checkFromIndexSize(from, size, length);
    }

    public static void main(String[] args) {
        long fileSize = 9_000_000_000L;

        long start = checkedStart(
            7_000_000_000L,
            512L,
            fileSize
        );

        System.out.println(start); // 7000000000
    }
}
~~~

A range with `size = 0` is permitted if `fromIndex` is between `0` and `length`, including the position immediately after the last element:

~~~java
long end = Objects.checkFromIndexSize(length, 0L, length);
~~~

Do not use `checkIndex` to check a range. `checkIndex` requires an element to exist; the two range methods also allow an empty range at the end of the data.

## 6. Why Are long Overloads Important for Large Data?

The `int` type is a 32-bit signed integer, so its maximum value is `2_147_483_647`. The `long` type is a 64-bit signed integer, so it can represent much larger values.

Several APIs and abstractions work with `long` sizes or positions, for example:

- File sizes and positions.
- Offsets in segmented storage data.
- Logical indices in large data stores.
- Positions in a randomly accessed data stream.
- An abstraction representing an address space larger than the `int` limit.

Before using the `long` overloads, you must understand the limits of the underlying data structure. `long` only widens the numeric domain that the check can validate; it does not allocate an array larger than the JVM limit, make `ByteBuffer` accept a `long` index, or turn an `int`-only API into one that supports long indices.

## 7. Practical Example: Checking Offsets When Reading FileChannel

`FileChannel` provides read operations at a file position represented as `long`. You can combine `channel.size()` with `Objects.checkFromIndexSize` to validate the requested range before reading:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.util.Objects;

class FileReaderSupport {
    static int readOnceAt(
            FileChannel channel,
            long position,
            ByteBuffer target
    ) throws IOException {

        long fileSize = channel.size();

        long checkedPosition = Objects.checkFromIndexSize(
            position,
            (long) target.remaining(),
            fileSize
        );

        return channel.read(target, checkedPosition);
    }
}
~~~

Analysis:

1. `channel.size()` returns the file size as a `long`.
2. `target.remaining()` returns the number of free bytes remaining in the `ByteBuffer` as an `int`; converting it to `long` explicitly expresses the check in the long domain.
3. `checkFromIndexSize` validates that the entire target read region lies within the current file size.
4. The return value is the checked starting position.
5. `channel.read(target, checkedPosition)` uses the `long` file position.

The name `readOnceAt` emphasizes that this is a single read. `FileChannel.read` may read fewer bytes than requested; if reading all bytes is required, the application must loop to handle partial reads and EOF. Range checking also does not lock the file: if another process changes the file size concurrently, the I/O operation may still read fewer bytes than expected or encounter a state different from the size just checked.

The `ByteBuffer` in the example still has its capacity and position managed using `int`. Here, `long` is used for the file position; it does not enable the buffer to hold more than its own limit.

## 8. Do Not Cast long to int Before Checking

A dangerous bug is casting a `long` index to `int` before validation:

~~~java
long requestedIndex = 4_294_967_296L;

// Unsafe: casting can discard high-order bits.
int index = (int) requestedIndex;
Objects.checkIndex(index, array.length);
~~~

`4_294_967_296L` narrows to `0` when cast to `int`. If the array has an element at index `0`, the check after casting may succeed even though the original index was out of range.

With a `long` input and an array, check with the `long` overload first before narrowing:

~~~java
import java.util.Objects;

class ArrayAccess {
    static byte get(byte[] data, long requestedIndex) {
        long checkedIndex =
            Objects.checkIndex(requestedIndex, (long) data.length);

        // After checking, index is guaranteed to be within the array's index range.
        return data[(int) checkedIndex];
    }
}
~~~

Here, `data.length` does not exceed the Java array index range. Once `checkIndex` confirms `0 <= requestedIndex < data.length`, casting to `int` is safe.

This example only illustrates validating a `long` input before accessing an array. It does not allow an array to have a length exceeding the Java array limit.

## 9. Avoiding Overflow When Checking Ranges Manually

You should not check a range manually by adding directly:

~~~java
// Do not use this approach for long data:
if (offset + size <= length) {
    // Process range
}
~~~

If `offset + size` exceeds `Long.MAX_VALUE`, integer addition can overflow and produce a negative value or a value smaller than the actual sum. The check condition may then evaluate incorrectly.

Use the overload designed for ranges:

~~~java
long checkedOffset =
    Objects.checkFromIndexSize(offset, size, length);
~~~

This method checks the relationship between the starting position, size, and length according to the API rules, avoiding error-prone manual addition that can overflow.

If the application still needs to compute the end position after validation, it can use exact arithmetic:

~~~java
long checkedOffset =
    Objects.checkFromIndexSize(offset, size, length);

long endExclusive = Math.addExact(checkedOffset, size);
~~~

`Math.addExact` throws `ArithmeticException` if the addition overflows. Only use it when the end value is genuinely needed; if you only need to validate the range, the result from `checkFromIndexSize` is usually sufficient.

Also remember that `Objects.checkIndex` cannot detect a computation that already overflowed before being passed in. If an index is produced by addition or multiplication, validate the operands or use methods like `Math.addExact` and `Math.multiplyExact` during the computation step.

## 10. Choosing the Right Method for Each Need

| Need | Method |
| --- | --- |
| Read or write a single element at a `long` index | `Objects.checkIndex(index, length)` |
| Check a region from `from` up to before `to` | `Objects.checkFromToIndex(from, to, length)` |
| Check a region starting at `from` with `size` elements | `Objects.checkFromIndexSize(from, size, length)` |
| Access an array using a `long` input | Check against array length first, then narrow to `int` |
| Read at a file offset | Check the range against the `long` file size, then call an I/O API that accepts a `long` offset |
| Access a `ByteBuffer` | Respect the buffer's `int` index/capacity; do not treat long overloads as extending buffer limits |

An easy rule of thumb:

- Single element: `checkIndex`.
- Two endpoints: `checkFromToIndex`.
- Start point plus count: `checkFromIndexSize`.

## 11. Common Pitfalls

1. **Using `index <= length`:** an element index must be strictly less than `length`; use `checkIndex`.
2. **Using `checkIndex` for a range:** it only checks a single element; use `checkFromToIndex` or `checkFromIndexSize`.
3. **Mistaking `toIndex` for the last included element:** ranges use an exclusive upper bound in the form `[from, to)`.
4. **Casting `long` to `int` before checking:** this can drop high-order bits and make an invalid index look valid.
5. **Assuming long overloads make arrays larger:** Java arrays still have `int` index limits.
6. **Assuming `ByteBuffer` supports long indices:** buffers still use `int` positions and sizes.
7. **Manually checking `offset + size <= length`:** the addition can overflow; use `checkFromIndexSize`.
8. **Assuming checkIndex guarantees I/O success:** it only validates the range at the time of the check; reads can still encounter partial reads, EOF, or I/O errors.
9. **Relying on exception message text:** rely on the exception type and API conditions, not on a specific message string.
10. **Forgetting to check negative lengths or invalid input data:** the methods reject invalid ranges; for custom domain invariants, still validate at the appropriate layer.

## 12. Practice Exercises

1. Write a method accepting `long index` and `long length` that returns the result of `Objects.checkIndex`.
2. With `length = 10`, list valid values of `from` and `to` for `checkFromToIndex`.
3. Compare `checkFromToIndex(3, 7, 10)` with `checkFromIndexSize(3, 4, 10)`. Explain why both represent the same region.
4. Write a method that checks a file data region using `checkFromIndexSize(long, long, long)`.
5. Write a method taking `byte[]` and `long index`; validate using the long overload before casting to `int`.
6. Try passing `4_294_967_296L` into an array access method. Compare the result of casting to `int` first versus checking as `long` first.
7. Explain why `offset + size <= length` can fail under arithmetic overflow and replace it with `checkFromIndexSize`.
8. Explain the remaining limitation when using `long` for a file offset while using `ByteBuffer` to hold the read data.

## Key Takeaways

Java 16 added `long` overloads for `Objects.checkIndex`, `checkFromToIndex`, and `checkFromIndexSize`. They allow checking indices or ranges in data spaces with `long`-typed lengths, returning the starting position or index if valid and throwing `IndexOutOfBoundsException` if invalid. Use `checkIndex` for a single element, `checkFromToIndex` for two endpoints, and `checkFromIndexSize` for a position plus size. Validate before narrowing `long` to `int`; only cast after proving the value fits within the array or `int`-accepting API's domain. Long overloads are useful for file offsets and large data structures, but they do not extend the limits of arrays or `ByteBuffer`. When checking regions, prefer the built-in APIs to avoid addition that can overflow, and still handle I/O errors or concurrent data modifications separately.

**Official references:**

- [Java 16 API – Objects.checkIndex(long, long)](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/Objects.html#checkIndex(long,long))
- [Java 16 API – Objects.checkFromToIndex(long, long, long)](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/Objects.html#checkFromToIndex(long,long,long))
- [Java 16 API – Objects.checkFromIndexSize(long, long, long)](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/Objects.html#checkFromIndexSize(long,long,long))
- [Java API – FileChannel](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/FileChannel.html)
- [Java API – ByteBuffer](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/ByteBuffer.html)
