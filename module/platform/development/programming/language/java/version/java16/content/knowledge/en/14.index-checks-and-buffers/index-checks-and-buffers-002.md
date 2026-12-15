# Objects.checkFromToIndex with long and Half-Open Ranges

## 1. What Is a Half-Open Range?

When processing a slice of data, Java typically describes a range using two markers: an inclusive start position and an exclusive end position. This is a half-open range, written as `[from, to)`.

For example, the range `[3, 7)` contains positions `3`, `4`, `5`, and `6`. Position `7` is the upper bound and does not belong to the range. The number of elements in the range is `to - from`, which equals `4` in this example.

Starting in Java 16, `java.util.Objects` provides the `checkFromToIndex(long, long, long)` overload to validate a range with `long` bounds:

~~~java
import java.util.Objects;

long length = 5_000_000_000L;
long from = 2_000_000_000L;
long to = 2_000_000_128L;

long checkedFrom = Objects.checkFromToIndex(from, to, length);
long rangeLength = to - checkedFrom;
~~~

If the range is valid, the method returns `fromIndex`. If the range falls outside the length, it throws `IndexOutOfBoundsException`.

This overload is useful for file offsets, segmented data, or abstractions with a `long` index space. It does not make Java arrays or `ByteBuffer` support `long` indices; the limits of the accessed structure are still determined by that API.

Lesson objectives:

- Understand the meaning of the half-open range `[from, to)`.
- Use `Objects.checkFromToIndex(long, long, long)` to validate ranges.
- Handle upper bounds, empty ranges, and boundary cases properly.
- Distinguish `checkFromToIndex` from `checkIndex` and `checkFromIndexSize`.
- Apply range checks to large offsets and `long` data.
- Avoid off-by-one errors and unsafe range arithmetic.

## 2. Syntax and Validity Conditions

The long overload signature:

~~~java
long Objects.checkFromToIndex(
    long fromIndex,
    long toIndex,
    long length
)
~~~

A valid range must satisfy:

\[
0 \le fromIndex \le toIndex \le length
\]

Where:

- `fromIndex` is the start position, inclusive.
- `toIndex` is the upper bound, exclusive.
- `length` is the number of elements or logical length of the data region.
- The return value is `fromIndex` if all conditions are valid.

For example, if `length = 10`:

- `[0, 10)` covers all ten positions.
- `[2, 5)` includes positions 2, 3, and 4.
- `[9, 10)` includes only position 9.
- `[10, 10)` is a valid empty range at the end of the data region.

The following cases are invalid:

- `fromIndex < 0`.
- `toIndex < fromIndex`.
- `toIndex > length`.
- `length < 0`.

If the range is invalid, the method throws `IndexOutOfBoundsException`. You should not rely on the specific exception message text, as it is not a stable contract for applications to parse.

## 3. Exclusive Upper Bound

The most common point of confusion with `checkFromToIndex` is that `toIndex` is not the last position processed.

With `from = 3` and `to = 7`:

~~~text
Position:  0   1   2   3   4   5   6   7   8   9
                     [---- range ----)
                     ^               ^
                  from = 3         to = 7
~~~

The included positions are 3, 4, 5, and 6. Position 7 lies outside the range.

This convention has several benefits:

- Range length is computed by simple subtraction: `to - from`.
- Two adjacent ranges can be joined without overlap: `[0, 4)` and `[4, 8)`.
- An empty range is naturally represented by `from == to`.
- The upper bound can equal `length`, so a range extending to the end of the data can be expressed without computing the last index as `length - 1`.

Example of two adjacent ranges:

~~~java
long firstStart = Objects.checkFromToIndex(0L, 4L, 8L);
long secondStart = Objects.checkFromToIndex(4L, 8L, 8L);

long firstLength = 4L - firstStart;   // 4
long secondLength = 8L - secondStart; // 4
~~~

The two ranges `[0, 4)` and `[4, 8)` share no elements and miss no positions within `[0, 8)`.

## 4. Empty Ranges and When from Equals to

Half-open ranges allow `fromIndex == toIndex`. This is an empty range with length 0.

~~~java
long start = Objects.checkFromToIndex(4L, 4L, 10L);
long count = 4L - start;

System.out.println(start); // 4
System.out.println(count); // 0
~~~

Empty ranges can occur when:

- A page of data has no elements.
- A user selects a region with no content.
- An operation needs to read zero bytes.
- A slice lies immediately before or after another slice.

In particular, an empty range at the end of the data region is valid:

~~~java
long end = Objects.checkFromToIndex(10L, 10L, 10L);
~~~

The result is `10`. This does not mean index 10 is a valid element. It is simply the end position of an empty range immediately after the last element.

Comparison:

~~~java
Objects.checkFromToIndex(10L, 10L, 10L); // Valid: empty range.
Objects.checkIndex(10L, 10L);            // Invalid: there is no element at index 10.
~~~

Therefore, choose the method according to the operation's meaning: checking a single element versus checking a range.

## 5. Examples Testing Boundary Cases

The following table assumes `length = 10`:

| fromIndex | toIndex | Result | Explanation |
| ---: | ---: | --- | --- |
| 0 | 10 | Valid | Covers the entire region. |
| 0 | 0 | Valid | Empty range at the start. |
| 3 | 7 | Valid | Includes 3, 4, 5, 6. |
| 10 | 10 | Valid | Empty range at the end. |
| 9 | 10 | Valid | Includes only the last element. |
| -1 | 2 | Invalid | Negative lower bound. |
| 4 | 3 | Invalid | Upper bound less than lower bound. |
| 0 | 11 | Invalid | Upper bound exceeds length. |
| 11 | 11 | Invalid | Both bounds exceed length. |

You can test these directly:

~~~java
import java.util.Objects;

class BoundaryDemo {
    static void check(long from, long to, long length) {
        try {
            long start = Objects.checkFromToIndex(from, to, length);
            System.out.printf(
                "[%d, %d) is valid, element count = %d%n",
                start,
                to,
                to - start
            );
        } catch (IndexOutOfBoundsException ex) {
            System.out.printf(
                "[%d, %d) is invalid for length = %d%n",
                from,
                to,
                length
            );
        }
    }

    public static void main(String[] args) {
        check(0, 10, 10);
        check(10, 10, 10);
        check(4, 3, 10);
        check(0, 11, 10);
    }
}
~~~

Catch the exception to report an input error at an appropriate boundary. If an invalid range is a programming bug or an internal invariant violation, let the exception propagate rather than catching and continuing.

## 6. Using the long Overload from Java 16

The `long` overload allows validating bounds larger than the `int` range:

~~~java
import java.util.Objects;

class LongRangeDemo {
    public static void main(String[] args) {
        long logicalLength = 12_000_000_000L;

        long from = 8_000_000_000L;
        long to = 8_000_001_024L;

        long start = Objects.checkFromToIndex(
            from,
            to,
            logicalLength
        );

        System.out.println(start);        // 8000000000
        System.out.println(to - start);   // 1024
    }
}
~~~

If these bounds are cast to `int` before checking, high-order bits can be lost and alter the values. Therefore, keep the bounds as `long` throughout the validation step.

Understand the limit: the method only verifies the relationship among three `long` numbers. It does not by itself provide a data structure capable of reading or writing at all those positions.

For example:

- `FileChannel` supports `long` file positions.
- A segmented storage abstraction can define `long` logical offsets.
- Java arrays still use `int` indices.
- `ByteBuffer` still uses `int` position, limit, and capacity.

## 7. Comparing checkFromToIndex with checkIndex and checkFromIndexSize

The three methods address different checking forms:

| Method | Inputs | Meaning |
| --- | --- | --- |
| `checkIndex(index, length)` | One index and length | Validates a single element: `0 <= index < length`. |
| `checkFromToIndex(from, to, length)` | Two bounds and length | Validates a half-open range: `0 <= from <= to <= length`. |
| `checkFromIndexSize(from, size, length)` | Start bound, count, and length | Validates a region with a specified size. |

If you know both endpoints, use `checkFromToIndex`:

~~~java
long start = Objects.checkFromToIndex(from, to, length);
long size = to - start;
~~~

If you know the starting point and count, use `checkFromIndexSize`:

~~~java
long start = Objects.checkFromIndexSize(from, size, length);
~~~

For valid data, `checkFromIndexSize(from, size, length)` represents the same region as `checkFromToIndex(from, from + size, length)`. However, do not manually compute `from + size` before validation because the addition can overflow. Directly use the overload matching your available inputs.

If you only need to access one element, use `checkIndex`. Do not use a range check for a single index just to get the same return type.

## 8. Applying It to FileChannel Offsets

A file has a `long` size. When processing a byte slice in a file, you can validate both endpoints before performing I/O operations:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.util.Objects;

class FileRange {
    static long checkedLength(
            FileChannel channel,
            long from,
            long to
    ) throws IOException {

        long fileSize = channel.size();
        long checkedFrom = Objects.checkFromToIndex(from, to, fileSize);

        return to - checkedFrom;
    }
}
~~~

Here:

1. `channel.size()` returns the file size as a `long`.
2. `checkFromToIndex` validates that `[from, to)` lies within the current size.
3. The return value is the validated lower bound.
4. `to - checkedFrom` is the byte count of the range.

If reading data is needed, you can use the validated start position and length to drive a read loop over small buffers. `FileChannel.read(buffer, position)` takes a `long` file offset, whereas `ByteBuffer` holds only a finite amount of data with an `int` capacity.

Range checking does not guarantee the read will return all bytes. The file can be truncated after the check, or the read may encounter EOF or a partial read. The application must handle partial reads and I/O errors according to business requirements.

## 9. Handling Ranges in a long-Indexed Abstraction

Not every data structure is an array. An abstraction can expose a length and `long`-indexed read operations:

~~~java
import java.util.Objects;

interface LongIndexedBytes {
    long length();
    byte get(long index);
}

class RangeProcessor {
    static long sum(
            LongIndexedBytes data,
            long from,
            long to
    ) {
        long start = Objects.checkFromToIndex(
            from,
            to,
            data.length()
        );

        long total = 0;
        for (long index = start; index < to; index++) {
            total += data.get(index);
        }
        return total;
    }
}
~~~

The method checks the range once before looping. The loop condition `index < to` preserves the exclusive upper bound convention.

In a real implementation, `LongIndexedBytes.get()` must ensure it accesses data properly—for example, mapping the logical index to a segment and local offset. `checkFromToIndex` validates the range at the abstraction layer; it does not replace internal storage checks if the mapping imposes additional limits of its own.

## 10. Avoiding Off-by-One Errors When Splitting and Merging Ranges

When dividing a region into smaller chunks, keep the half-open convention consistent.

For example, splitting `[0, 10)` into two chunks:

~~~java
long firstFrom = 0;
long firstTo = 5;

long secondFrom = 5;
long secondTo = 10;

Objects.checkFromToIndex(firstFrom, firstTo, 10);
Objects.checkFromToIndex(secondFrom, secondTo, 10);
~~~

The two chunks are `[0, 5)` and `[5, 10)`. They do not overlap and combine cleanly into `[0, 10)`.

Common errors:

- Using `to - 1` as the upper bound when calling `checkFromToIndex`, omitting the last element.
- Using `to` as an index to read, even though it is the exclusive upper bound.
- Using the loop condition `index <= to` instead of `index < to`.
- Adding 1 to an upper bound to "include" the last element, causing overflow when the bound is already near the maximum limit.
- Computing `length - 1` without handling the case where `length` is 0.

If a data source represents a range by start index and *inclusive* end index, convert carefully to a half-open range. When the inclusive end is `inclusiveEnd`, the upper bound is typically `inclusiveEnd + 1`; this addition must be guarded if it can reach `Long.MAX_VALUE`. In many APIs, it is better to store and pass the `[from, to)` pair directly to avoid converting back and forth.

## 11. Common Mistakes and Fixes

1. **Treating `toIndex` as the last included position:** it is an exclusive upper bound. Use the loop condition `index < toIndex`.
2. **Rejecting empty ranges:** `from == to` is valid if the position lies in `[0, length]`.
3. **Assuming `length` is an element index:** `length` can only serve as an upper bound; it is invalid for `checkIndex`.
4. **Using `checkIndex` to validate a slice:** choose `checkFromToIndex` when both endpoints are known.
5. **Computing `from + size` manually before checking:** this can overflow; use `checkFromIndexSize`.
6. **Casting `long` bounds to `int` too early:** keep `long` during validation and narrow only when the target API requires it, after proving the value fits in `int`.
7. **Mistaking long overloads for expanding array limits:** they only validate `long` numbers; arrays still have their own limits.
8. **Assuming range checking guarantees complete I/O:** you still must handle partial reads, EOF, and I/O errors.
9. **Using a closed upper-bound loop condition:** for `[from, to)`, the right condition is `index < to`.
10. **Relying on exception messages:** depend only on the exception type and validity conditions specified by the API.

## 12. Practice Exercises

1. Write a method taking `long from`, `long to`, and `long length` that returns the length after validating with `Objects.checkFromToIndex`.
2. With `length = 12`, determine which ranges are valid: `[0, 12)`, `[12, 12)`, `[11, 12)`, `[12, 13)`, `[5, 4)`.
3. Explain why `[length, length)` is valid while `checkIndex(length, length)` is invalid.
4. Split `[0, 100)` into four consecutive equal-length segments. Validate each segment and prove no element is duplicated or skipped.
5. Compare `checkFromToIndex(4, 9, 20)` with `checkFromIndexSize(4, 5, 20)`.
6. Write a method validating a byte range in a `FileChannel` using `channel.size()`.
7. Find and fix the off-by-one error in the loop `for (long i = from; i <= to; i++)`.
8. Explain why you should not convert `[from, inclusiveEnd]` to `[from, inclusiveEnd + 1)` without considering overflow.

## Key Takeaways

`Objects.checkFromToIndex(long, long, long)` was added in Java 16 to validate a half-open range using `long` bounds. The validity condition is `0 <= fromIndex <= toIndex <= length`; the lower bound is inclusive, and the upper bound is exclusive. The method returns `fromIndex` if valid and throws `IndexOutOfBoundsException` if invalid. Empty ranges are allowed, including `[length, length)`, though `length` is not an element index. Use `checkFromToIndex` when both endpoints are known, `checkFromIndexSize` when starting position and count are known, and `checkIndex` when checking a single element. Keep the half-open convention consistent across loops and range splitting to avoid off-by-one bugs. Long overloads are useful for file offsets and large data abstractions, but do not extend the limits of arrays or `ByteBuffer`.

**Official references:**

- [Java 16 API – Objects.checkFromToIndex(long, long, long)](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/Objects.html#checkFromToIndex(long,long,long))
- [Java 16 API – Objects.checkFromIndexSize(long, long, long)](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/Objects.html#checkFromIndexSize(long,long,long))
- [Java 16 API – Objects.checkIndex(long, long)](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/Objects.html#checkIndex(long,long))
- [Java 16 API – FileChannel](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/FileChannel.html)
