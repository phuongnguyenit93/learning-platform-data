# Objects.checkFromIndexSize with long and Addition Overflow Checking

## 1. Why Check Ranges by Position and Size?

A data processing operation is often described by a starting position and the number of elements to read or write. For example, reading 512 bytes starting at offset 2,000,000,000 in a file. Here we have:

- `fromIndex`: the starting position.
- `size`: the number of elements or bytes to process.
- `length`: the total valid length of the data region.

Java provides `Objects.checkFromIndexSize(long, long, long)` to validate these three values in the `long` domain. The `long` overload has existed since Java 16 and remains useful for file offsets or data structures with large logical indices.

~~~java
import java.util.Objects;

long fileSize = 8_000_000_000L;
long position = 5_000_000_000L;
long requestedBytes = 4_096L;

long checkedPosition =
    Objects.checkFromIndexSize(position, requestedBytes, fileSize);
~~~

If the range is valid, the method returns `fromIndex`. If the position, size, or length is invalid, it throws `IndexOutOfBoundsException`.

The key point is checking the range without manually computing `fromIndex + size` before validation. `long` integer addition can overflow and produce a negative result or a value smaller than the actual sum. Using the range-checking API avoids this bug.

Lesson objectives:

- Understand the validity conditions of `checkFromIndexSize(long, long, long)`.
- Distinguish starting position from element count.
- Understand why `fromIndex + size` can overflow.
- Validate ranges safely before computing an upper bound.
- Use `Math.addExact` when computing the end offset is truly needed.
- Apply this to arrays, `ByteBuffer`, `FileChannel`, and abstractions with `long` offsets.

## 2. Syntax and Validity Conditions

The long overload signature:

~~~java
long Objects.checkFromIndexSize(
    long fromIndex,
    long size,
    long length
)
~~~

The described range is `[fromIndex, fromIndex + size)`. The equivalent validity conditions are:

\[
0 \le fromIndex \le length
\]

\[
0 \le size \le length - fromIndex
\]

Where:

- `fromIndex` is the starting position, inclusive.
- `size` is the number of elements to process, not the last index.
- `length` is the length of the data region.
- The upper bound is the position immediately after the last element, exclusive.
- The return value is `fromIndex` if the range is valid.

Example:

~~~java
long start = Objects.checkFromIndexSize(3L, 4L, 10L);
long endExclusive = start + 4L;
~~~

The checked range is `[3, 7)`, containing positions 3, 4, 5, and 6. The element count is 4.

Invalid conditions include:

- `fromIndex < 0`.
- `size < 0`.
- `length < 0`.
- `fromIndex > length`.
- `size > length - fromIndex`.

If any of these conditions occur, the method throws `IndexOutOfBoundsException`. Do not rely on the specific exception message string to drive business logic.

## 3. Distinguishing size from the Last Index

`size` represents the count of elements to process. It is neither the last index nor the upper bound.

Suppose:

~~~java
long fromIndex = 3;
long size = 4;
long length = 10;
~~~

The corresponding range is `[3, 7)`:

| Position | Included in range? |
| ---: | --- |
| 2 | No |
| 3 | Yes |
| 4 | Yes |
| 5 | Yes |
| 6 | Yes |
| 7 | No |

You can compute the upper bound after validation:

~~~java
long checkedFrom = Objects.checkFromIndexSize(fromIndex, size, length);
long endExclusive = checkedFrom + size;
~~~

Because the range is already valid, `checkedFrom + size` cannot exceed `length`. If you want to explicitly express overflow-checked addition, use `Math.addExact`:

~~~java
long endExclusive = Math.addExact(checkedFrom, size);
~~~

Do not confuse the three representations:

| Input data | Appropriate API |
| --- | --- |
| A single element at an index | `Objects.checkIndex(index, length)` |
| Start and end endpoints | `Objects.checkFromToIndex(from, to, length)` |
| Start position and count | `Objects.checkFromIndexSize(from, size, length)` |

Choosing the API based on the available input form avoids unnecessary manual range conversions.

## 4. Empty Ranges and Boundary Cases

`size = 0` represents an empty range. An empty range is valid if `fromIndex` is between 0 and `length`, including the position immediately after the last element.

~~~java
long start = Objects.checkFromIndexSize(10L, 0L, 10L);

System.out.println(start); // 10
~~~

This is the range `[10, 10)`. It contains no elements, yet it is a valid starting position for a zero-element operation.

Boundary table with `length = 10`:

| fromIndex | size | Result | Explanation |
| ---: | ---: | --- | --- |
| 0 | 10 | Valid | Covers the entire region. |
| 3 | 4 | Valid | Covers positions 3 through 6. |
| 9 | 1 | Valid | Covers only the last element. |
| 10 | 0 | Valid | Empty range at the end. |
| 0 | 0 | Valid | Empty range at the start. |
| 10 | 1 | Invalid | No element exists at position 10. |
| 11 | 0 | Invalid | Start position already exceeds length. |
| -1 | 1 | Invalid | Negative start position. |
| 3 | -1 | Invalid | Negative size. |
| 0 | 11 | Invalid | Size exceeds length. |

An empty range does not mean any arbitrary position is valid. `fromIndex` must still lie within `[0, length]`.

## 5. Why Can fromIndex + size Overflow?

The `long` type has a maximum value of `Long.MAX_VALUE`. Integer addition in Java does not throw an exception when the result exceeds the limit; it wraps around keeping the low-order bits and can produce a negative value.

Example:

~~~java
long length = Long.MAX_VALUE;
long fromIndex = Long.MAX_VALUE - 4;
long size = 10;

long endExclusive = fromIndex + size;

System.out.println(endExclusive); // Overflowed value, becomes negative.
System.out.println(endExclusive <= length); // true, even though the range exceeds the limit.
~~~

The range starts only 4 units before the valid upper limit, yet requests processing 10 units. The actual range is invalid because it exceeds `length`.

The following hand-written condition is unsafe:

~~~java
if (fromIndex + size <= length) {
    // May mistakenly accept an overflowed range.
}
~~~

In the example, the addition overflows to a negative number. That negative value is still less than `length`, causing the condition to evaluate to `true` even though the request is out of bounds.

This is a severe logic bug because the check appears valid while losing the original mathematical value.

## 6. Using checkFromIndexSize Instead of Pre-Check Addition

Pass the position, size, and length directly to the API:

~~~java
import java.util.Objects;

class RangeValidator {
    static long validate(
            long fromIndex,
            long size,
            long length
    ) {
        return Objects.checkFromIndexSize(fromIndex, size, length);
    }
}
~~~

Testing the overflow case from the previous section:

~~~java
long length = Long.MAX_VALUE;
long fromIndex = Long.MAX_VALUE - 4;
long size = 10;

long checked = Objects.checkFromIndexSize(fromIndex, size, length);
~~~

This call throws `IndexOutOfBoundsException` because 10 elements cannot fit starting from the given position within a region of length `Long.MAX_VALUE`.

Logically, after confirming `length` and `fromIndex` are non-negative, you can check using subtraction:

~~~java
static boolean isRangeValid(
        long fromIndex,
        long size,
        long length
) {
    return fromIndex >= 0
        && size >= 0
        && length >= 0
        && fromIndex <= length
        && size <= length - fromIndex;
}
~~~

The subtraction `length - fromIndex` is only performed after confirming non-negative values and `fromIndex <= length`. Under those conditions, the subtraction cannot overflow.

In application code, prefer `Objects.checkFromIndexSize` to follow the standard JDK rules and produce consistent exceptions. The boolean helper above only illustrates how to write a safe condition when a true/false result is genuinely needed.

## 7. When to Use Math.addExact?

After the range is validated, an application sometimes needs the exclusive upper bound to pass to another API or store as metadata.

You can use:

~~~java
long checkedFrom =
    Objects.checkFromIndexSize(fromIndex, size, length);

long endExclusive = Math.addExact(checkedFrom, size);
~~~

`Math.addExact` returns the sum if the addition does not overflow; if it overflows, it throws `ArithmeticException`.

In this case, because the range is already valid, the sum cannot exceed `length` or `Long.MAX_VALUE`. Using `addExact` clarifies the intent of overflow-safe arithmetic while guarding against future changes to surrounding logic.

Do not use `Math.addExact(fromIndex, size)` as a full replacement for range validation. An addition that does not overflow can still produce an upper bound larger than `length`:

~~~java
long length = 100;
long fromIndex = 90;
long size = 20;

long endExclusive = Math.addExact(fromIndex, size); // 110, no overflow.
~~~

The sum 110 still falls outside a region of length 100. Therefore, you must check range validity, not merely overflow.

The proper workflow:

1. Check `fromIndex`, `size`, and `length` using `checkFromIndexSize`.
2. Compute the upper bound only after validation if needed.
3. Use `Math.addExact` when you want to explicitly express overflow-checked addition.

## 8. Checking Ranges Before Casting long to int

Some APIs accept `int` indices and sizes, while application input may be `long`. Validate in the long domain first, then convert types.

Example with a byte array:

~~~java
import java.util.Arrays;
import java.util.Objects;

class ByteArraySlices {
    static byte[] copyRange(
            byte[] data,
            long fromIndex,
            long size
    ) {
        long checkedFrom = Objects.checkFromIndexSize(
            fromIndex,
            size,
            (long) data.length
        );

        int start = Math.toIntExact(checkedFrom);
        int end = Math.toIntExact(Math.addExact(checkedFrom, size));

        return Arrays.copyOfRange(data, start, end);
    }
}
~~~

Analysis:

- `data.length` is converted to `long` to invoke the matching overload.
- `checkFromIndexSize` confirms the entire region fits within the array.
- Only after validation are the lower and upper bounds converted to `int`.
- `Math.toIntExact` throws `ArithmeticException` if a value cannot be represented as `int`.
- Because the range lies within the array, valid positions can be converted to the array's index range.

Do not cast `fromIndex` or `size` to `int` before checking. Early narrowing can drop high-order bits and turn a large input into a small, seemingly valid value.

This example does not extend Java array limits. It only handles `long` inputs safely before calling `int`-based array APIs.

## 9. Applying It to File Offsets and FileChannel

`FileChannel` uses `long` file positions. When reading a region with a starting position and requested byte count, you can validate with `checkFromIndexSize`:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.util.Objects;

class FileRangeReader {
    static int readOnce(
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

Here:

1. `channel.size()` returns the file length as a `long`.
2. `target.remaining()` reports how many bytes can still be written into the buffer; this value is an `int`.
3. Convert the requested byte count to `long` to validate alongside the offset and file size.
4. `checkFromIndexSize` validates the entire intended range.
5. `channel.read(target, checkedPosition)` accepts a `long` offset.

The name `readOnce` emphasizes that a single call to `FileChannel.read` may read fewer bytes than requested. If the application needs to read all bytes, it must loop and handle partial reads, EOF, and I/O errors.

Validation also does not lock the file. If another process changes the file size after validation, the read operation may produce results different from expected. Range validation is an input check, not a file synchronization mechanism.

`ByteBuffer` still has `int` capacity, position, and limit. Long overloads are only suitable for file offsets and logical ranges; they do not turn a buffer into a long-sized memory region.

## 10. Comparing the Three Checking Methods

| Method | Input data | Use when |
| --- | --- | --- |
| `Objects.checkIndex(index, length)` | One index | Checking a single element. |
| `Objects.checkFromToIndex(from, to, length)` | Two endpoints | Lower bound and exclusive upper bound are known. |
| `Objects.checkFromIndexSize(from, size, length)` | Start position and count | Start point and number of elements to process are known. |

Example of two ways to represent the same region:

~~~java
long from = 4;
long to = 9;
long size = 5;
long length = 20;

Objects.checkFromToIndex(from, to, length);
Objects.checkFromIndexSize(from, size, length);
~~~

Both check the region `[4, 9)`. The difference is the input form: one takes `to`, the other takes `size`.

If you only have `from` and `size`, do not compute `to = from + size` manually before checking. Call `checkFromIndexSize` directly.

## 11. Common Mistakes and Fixes

1. **Using `fromIndex + size <= length` before checking:** the addition can overflow. Use `Objects.checkFromIndexSize`.
2. **Confusing size with the last index:** size is the element count; the range is `[fromIndex, fromIndex + size)`.
3. **Forgetting to reject negative size:** size must be greater than or equal to 0.
4. **Assuming `fromIndex == length` is always invalid:** it is valid when size is 0, forming an empty range at the end.
5. **Assuming `Math.addExact` replaces range validation:** a non-overflowing addition can still exceed length.
6. **Casting long to int before validation:** this can lose high-order bits. Check in the long domain first, then use `Math.toIntExact`.
7. **Assuming long overloads make arrays or `ByteBuffer` larger:** checking APIs only validate arithmetic ranges; target structures keep their own limits.
8. **Assuming a valid range guarantees complete I/O reads:** you still need to handle partial reads, EOF, and I/O errors.
9. **Writing a subtraction check without validating inputs first:** only compute `length - fromIndex` after ensuring non-negative values and `fromIndex <= length`.
10. **Relying on exception messages:** depend only on the exception type and API contract.

## 12. Practice Exercises

1. Write a method accepting `long fromIndex`, `long size`, and `long length`; use `Objects.checkFromIndexSize` and return the validated start position.
2. With `length = 100`, identify the valid `(fromIndex, size)` pairs: `(0, 100)`, `(90, 10)`, `(100, 0)`, `(100, 1)`, `(101, 0)`, `(-1, 1)`.
3. Use `Long.MAX_VALUE` to construct an example where `fromIndex + size` overflows. Explain why `fromIndex + size <= length` can falsely accept it.
4. Write a boolean function checking a range using `size <= length - fromIndex`, ensuring non-negative checks occur before subtraction.
5. After validating a range, compute `endExclusive` using `Math.addExact`.
6. Write a method taking `byte[]` and two `long` parameters; validate before converting to `int` to copy a slice.
7. Write a method reading a file slice using `FileChannel`, `channel.size()`, and `checkFromIndexSize`.
8. Explain why `Math.addExact` detects overflow but does not by itself detect a range exceeding `length`.

## Key Takeaways

`Objects.checkFromIndexSize(long, long, long)` was added in Java 16 to check a data region using a `long` starting position, element count, and length. The validity conditions are non-negative `fromIndex` and `size`, `fromIndex` not exceeding `length`, and `size` not exceeding `length - fromIndex`. The method returns `fromIndex` if valid and throws `IndexOutOfBoundsException` if invalid. Avoid adding `fromIndex + size` manually before validation because `long` addition can overflow and invalidate the check condition. When an upper bound is needed, validate the range first before computing it; `Math.addExact` is useful for expressing checked addition but does not replace range validation. For APIs taking only `int`, validate in the `long` domain first and then narrow with `Math.toIntExact`. This is a stable API that continues to be useful when working with file offsets and large data, while arrays and `ByteBuffer` retain their own limits.

**Official references:**

- [Java 16 API – Objects.checkFromIndexSize(long, long, long)](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/Objects.html#checkFromIndexSize(long,long,long))
- [Java 16 API – Objects.checkFromToIndex(long, long, long)](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/Objects.html#checkFromToIndex(long,long,long))
- [Java 16 API – Objects.checkIndex(long, long)](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/Objects.html#checkIndex(long,long))
- [Java API – Math.addExact](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/lang/Math.html#addExact(long,long))
- [Java API – FileChannel](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/FileChannel.html)
