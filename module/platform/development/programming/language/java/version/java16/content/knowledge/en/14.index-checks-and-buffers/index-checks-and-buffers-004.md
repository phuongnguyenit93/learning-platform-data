# Negative Inputs, Zero Length, and Valid End Boundaries

## 1. Why Is Understanding Edge Cases Necessary?

When accessing an array, buffer, file, or logical data region, bugs frequently appear at boundary values: negative indices, zero length, a position equal to the length, or the last element. These cases must be clearly distinguished to avoid off-by-one errors and out-of-bounds access.

Java provides checking methods in `java.util.Objects` such as `checkIndex`, `checkFromToIndex`, and `checkFromIndexSize`. Since Java 16, these methods have `long` overloads, which are useful for file offsets and data structures with large logical index domains.

~~~java
import java.util.Objects;

long length = 5;
long lastIndex = Objects.checkIndex(4, length); // Valid
~~~

With `length = 5`, valid element indices are `0` through `4`. Index `5` is already outside the region, even though it equals the length value itself.

Lesson objectives:

- Identify negative inputs and understand why they are invalid.
- Distinguish zero length from a region containing elements.
- Determine the last valid element when length is positive.
- Distinguish an element index from the exclusive upper bound of a range.
- Validate inputs before accessing data or narrowing types.
- Write clear boundary checks for APIs accepting external data.

## 2. Basic Rules of a Single Index

A valid element index must satisfy:

\[
0 \le index < length
\]

Two key conditions:

- The index must not be negative.
- The index must be less than the length.

`Objects.checkIndex(index, length)` performs this check and returns `index` itself if valid. If invalid, it throws `IndexOutOfBoundsException`.

~~~java
import java.util.Objects;

class IndexExample {
    static long checkedIndex(long index, long length) {
        return Objects.checkIndex(index, length);
    }

    public static void main(String[] args) {
        long length = 5;

        System.out.println(checkedIndex(0, length)); // 0
        System.out.println(checkedIndex(4, length)); // 4
    }
}
~~~

With `length = 5`:

| Index | Result | Reason |
| ---: | --- | --- |
| -1 | Invalid | Negative index. |
| 0 | Valid | First element. |
| 1 | Valid | Within range. |
| 4 | Valid | Last element. |
| 5 | Invalid | Equal to length, out of bounds. |

Do not use `index <= length` to check a single element. The correct condition is `index < length`.

## 3. Negative Inputs: index, fromIndex, and size

Range-checking methods take parameters with distinct meanings. Each value must fit within its valid domain.

### Negative Index

~~~java
Objects.checkIndex(-1, 5);
~~~

This call throws `IndexOutOfBoundsException` because no element has a negative index in a zero-based region.

### Negative fromIndex

~~~java
Objects.checkFromToIndex(-1, 3, 5);
Objects.checkFromIndexSize(-1, 4, 5);
~~~

Both are invalid because the start position is negative.

### Negative Size

~~~java
Objects.checkFromIndexSize(2, -1, 5);
~~~

`size` is an element count, so it cannot be negative. A size of 0 means processing zero elements; a negative size does not represent a valid data region.

### toIndex Less Than fromIndex

~~~java
Objects.checkFromToIndex(4, 3, 5);
~~~

The upper bound cannot precede the lower bound. Ranges follow the half-open convention `[fromIndex, toIndex)`, so the condition must be `fromIndex <= toIndex`.

Do not silently clamp negative values to 0 or ignore them if business rules require rejecting invalid input. Decide explicitly at the API boundary: reject with an exception, return an error result, or normalize according to a documented rule.

## 4. Negative Lengths Must Be Rejected at Data Boundaries

`length` represents the element count or logical size of a region. A negative length does not describe a valid data region.

When `length` comes directly from `array.length`, `ByteBuffer.capacity()`, or `FileChannel.size()`, the source API provides the length according to its contract. However, if `length` is a parameter passed by a caller, validate it as a separate invariant.

Example:

~~~java
import java.util.Objects;

class RangeChecks {
    static long checkedStart(long from, long size, long length) {
        if (length < 0) {
            throw new IllegalArgumentException("length must be non-negative");
        }

        return Objects.checkFromIndexSize(from, size, length);
    }
}
~~~

Here:

- `length < 0` is invalid domain data, so the helper rejects it with `IllegalArgumentException`.
- Errors in `from` or `size` are reported by the range-check API with `IndexOutOfBoundsException`.
- Checking `length` first also clarifies the invariant and avoids running range math on a meaningless length.

Do not treat a negative `length` as an empty region. An empty region has a length of exactly 0; a negative length is invalid input.

## 5. Zero Length: No Valid Element Indices

If `length = 0`, the condition `0 <= index < 0` cannot hold for any index.

Therefore, even index 0 is invalid:

~~~java
Objects.checkIndex(0, 0); // Throws IndexOutOfBoundsException
~~~

This commonly occurs with:

- Empty arrays.
- Buffers with a current limit of 0.
- Empty files.
- Query results with zero elements.
- A data slice containing zero bytes.

Example with an empty array:

~~~java
byte[] data = new byte[0];

System.out.println(data.length); // 0
Objects.checkIndex(0, data.length); // Invalid
~~~

There is no first element when the length is 0. Do not attempt to access `data[0]` or compute a last index for an empty region.

### Zero Length Can Still Have a Valid Empty Range

Checking a single element and checking a range are two different operations. The empty range `[0, 0)` is valid:

~~~java
long start1 = Objects.checkFromToIndex(0, 0, 0);
long start2 = Objects.checkFromIndexSize(0, 0, 0);

System.out.println(start1); // 0
System.out.println(start2); // 0
~~~

No elements are selected, yet the start and end positions both sit cleanly at the boundary of the empty region.

Conversely, a range requesting one element is invalid:

~~~java
Objects.checkFromIndexSize(0, 1, 0); // Throws IndexOutOfBoundsException
~~~

Rule of thumb:

- `length = 0`: no valid element index exists.
- `[0, 0)`: valid empty range.
- `[0, 1)`: invalid because it requests an element from a region with none.

## 6. Last Valid Element

When `length > 0`, the last valid index is:

\[
lastIndex = length - 1
\]

Example with `length = 5`:

~~~java
long length = 5;
long lastIndex = length - 1;

long checked = Objects.checkIndex(lastIndex, length);
System.out.println(checked); // 4
~~~

Reference table:

| length | Valid indices | Last index |
| ---: | --- | ---: |
| 1 | 0 | 0 |
| 2 | 0, 1 | 1 |
| 5 | 0, 1, 2, 3, 4 | 4 |
| 10 | 0 through 9 | 9 |

The condition to compute `length - 1` is `length > 0`. If length is 0, the result -1 is not a valid index; there is no last element.

### Checking the Last Element with checkIndex

~~~java
static long lastValidIndex(long length) {
    if (length <= 0) {
        throw new IllegalArgumentException(
            "length must be positive to have a last element"
        );
    }

    return Objects.checkIndex(length - 1, length);
}
~~~

This helper clearly shows two steps:

1. Ensure the region has at least one element.
2. Check the last index according to the standard JDK rule.

If length comes from an array or buffer, you can directly use that structure's length. For an abstraction with a `long` logical length, you must still ensure the underlying access mechanism supports the corresponding index range.

## 7. Distinguishing Last Index from Range Upper Bound

A common source of off-by-one bugs is confusing the last index with the exclusive upper bound.

With `length = 5`:

- The last index is `4`.
- The upper bound of the full range is `5`.
- The full data range is `[0, 5)`.

~~~java
long length = 5;

long lastIndex = Objects.checkIndex(length - 1, length);
long rangeStart = Objects.checkFromToIndex(0, length, length);
long rangeEndExclusive = length;

System.out.println(lastIndex);        // 4
System.out.println(rangeStart);       // 0
System.out.println(rangeEndExclusive); // 5
~~~

`checkFromToIndex` returns `fromIndex`, not `toIndex`. In the example, `rangeEndExclusive` is tracked separately as `length`.

Range `[0, 5)` includes indices 0, 1, 2, 3, and 4. Upper bound 5 is allowed to equal length because it is not used as an element index.

### Single-Element Range for the Last Element

You can represent the last element alone using the range `[length - 1, length)` when length is positive:

~~~java
long length = 5;
long from = Objects.checkFromToIndex(length - 1, length, length);
long count = length - from;

System.out.println(from);  // 4
System.out.println(count); // 1
~~~

With `length = 0`, you cannot use `length - 1` to describe a last element. Handle the empty case before computing it.

## 8. End Boundaries with Large long Values

The `long` overloads are useful when the logical length exceeds the `int` range. Boundary rules remain identical:

\[
0 \le index < length
\]

Example:

~~~java
long length = Long.MAX_VALUE;
long lastIndex = length - 1;

long checked = Objects.checkIndex(lastIndex, length);
System.out.println(checked == Long.MAX_VALUE - 1); // true
~~~

`Long.MAX_VALUE` is not a valid index when `length` is also `Long.MAX_VALUE`, because the condition requires the index to be strictly less than length. The last index is `Long.MAX_VALUE - 1`.

With large lengths, do not cast the index to `int` before checking. If the target structure only supports int indices, validate against the actual length of that structure before converting:

~~~java
static byte get(byte[] data, long requestedIndex) {
    long checked = Objects.checkIndex(
        requestedIndex,
        (long) data.length
    );

    return data[Math.toIntExact(checked)];
}
~~~

Java arrays still use `int` indices. The long overload only helps validate a `long` input before converting to the index range supported by arrays.

## 9. Example Testing Negative, Empty, and End-Boundary Cases

You can group the key cases into a small program:

~~~java
import java.util.Objects;

public class BoundaryChecks {
    static void expectOutOfBounds(String label, Runnable action) {
        try {
            action.run();
            throw new AssertionError(label + " should fail");
        } catch (IndexOutOfBoundsException expected) {
            System.out.println(label + ": rejected");
        }
    }

    public static void main(String[] args) {
        long length = 5;

        // Valid start boundary and last element.
        System.out.println(Objects.checkIndex(0, length)); // 0
        System.out.println(Objects.checkIndex(4, length)); // 4

        // Negative index and index equal to length are invalid.
        expectOutOfBounds("negative index",
            () -> Objects.checkIndex(-1, length));
        expectOutOfBounds("index at length",
            () -> Objects.checkIndex(length, length));

        // No element exists when length is 0.
        expectOutOfBounds("empty data index",
            () -> Objects.checkIndex(0, 0));

        // But an empty range at position 0 is valid.
        System.out.println(
            Objects.checkFromIndexSize(0, 0, 0)
        );

        // The single last element is described by [4, 5).
        System.out.println(
            Objects.checkFromToIndex(4, 5, 5)
        );
    }
}
~~~

The `expectOutOfBounds` helper only illustrates verifying exceptions in the example. In applications, handle exceptions at boundaries appropriate to your API contract rather than catching and ignoring all errors.

## 10. Checking Before Accessing Arrays or Buffers

For arrays, you can accept a `long` index from input, validate against the array's actual length, and then convert to `int`:

~~~java
import java.util.Objects;

class SafeArrayAccess {
    static int get(int[] values, long index) {
        Objects.requireNonNull(values, "values");

        long checkedIndex =
            Objects.checkIndex(index, (long) values.length);

        return values[Math.toIntExact(checkedIndex)];
    }
}
~~~

For `ByteBuffer`, position, limit, and capacity are all managed as `int`. For absolute access operations such as `get(index)` or `put(index, value)`, the index must be before the limit. For relative operations, the current position must still be less than the limit; the number of remaining elements is given by `remaining()`. Capacity is the allocated storage limit and limit cannot exceed capacity. Do not use long overloads to assume a buffer can be accessed beyond `int` limits.

Also distinguish:

- `capacity` is the allocated capacity.
- `limit` is the current boundary of the region readable or writable by the corresponding operation.
- `position` is the current position of the buffer.

Choosing the right boundary depends on the operation. An index smaller than capacity yet greater than limit is still invalid for absolute access; relative operations rely on position and remaining rather than taking an index from the caller.

## 11. Summary Table of Boundary Cases

| Case | Check | Result |
| --- | --- | --- |
| Negative index | `checkIndex(-1, 5)` | Invalid. |
| Index 0 with positive length | `checkIndex(0, 5)` | Valid. |
| Last index | `checkIndex(4, 5)` | Valid. |
| Index equal to length | `checkIndex(5, 5)` | Invalid. |
| Any index with length 0 | `checkIndex(0, 0)` | Invalid. |
| Empty range at start | `checkFromToIndex(0, 0, 0)` | Valid. |
| Empty range at end | `checkFromToIndex(5, 5, 5)` | Valid. |
| Single last element | `checkFromToIndex(4, 5, 5)` | Valid. |
| Negative size | `checkFromIndexSize(0, -1, 5)` | Invalid. |
| Negative from | `checkFromIndexSize(-1, 1, 5)` | Invalid. |
| Negative length from caller | Guard length before checking | Reject invalid domain input. |

## 12. Common Mistakes and Fixes

1. **Using `index <= length`:** the last element is `length - 1`; use `index < length`.
2. **Treating index 0 as valid when length is 0:** there are no elements in an empty region.
3. **Computing `length - 1` without checking length:** only compute the last index when `length > 0`.
4. **Confusing the range upper bound with the last index:** range `[0, length)` has upper bound `length`, while the last element is `length - 1`.
5. **Treating an empty range as an error:** `[0, 0)` and `[length, length)` are valid if bounds are within limits.
6. **Ignoring negative index or size:** reject invalid data at the API boundary; do not silently clamp to 0 unless business rules require it.
7. **Failing to check caller-supplied length:** validate non-negative length before using it as a logical size.
8. **Casting long to int before checking:** this can alter the value; check as `long` first and then use `Math.toIntExact`.
9. **Using capacity instead of limit for every ByteBuffer operation:** determine the appropriate boundary for the current read or write operation.
10. **Relying on exception messages:** depend on the exception type and API conditions rather than parsing message strings.

## 13. Practice Exercises

1. For `length = 5`, list all valid indices and the first invalid index at the upper end.
2. Explain why `checkIndex(0, 0)` throws an exception while `checkFromIndexSize(0, 0, 0)` is valid.
3. Write a method `lastIndex(long length)` that only returns the last index when length is positive; reject zero or negative lengths.
4. Write a helper accepting `long length` from a caller and rejecting negative lengths with `IllegalArgumentException`.
5. Test the cases `fromIndex = -1`, `size = -1`, `fromIndex = length`, and `size = 0` using `checkFromIndexSize`.
6. Represent the last element of a region using `checkFromToIndex(length - 1, length, length)`. Handle the `length == 0` case separately.
7. Use `Long.MAX_VALUE` as the length and determine the last valid index.
8. Write a method taking `byte[]` and a `long` index; validate before converting to `int` and accessing the element.
9. Explain the difference between capacity, limit, and position when checking `ByteBuffer` access regions.

## Key Takeaways

A valid element index must satisfy `0 <= index < length`. Thus, negative indices and indices equal to length are invalid. When length is 0, no element can be accessed, yet the empty range `[0, 0)` remains valid because it requests no elements. When length is positive, the last index is `length - 1`; compute this value only after confirming length is greater than 0. Do not confuse the last index with the exclusive upper bound: the entire region has range `[0, length)`. For caller-supplied data, reject negative lengths as invalid domain input, validate ranges with `Objects`, and narrow `long` to `int` only after validation. These boundary rules apply to both `int` and `long` overloads in modern Java.

**Official references:**

- [Java API – Objects.checkIndex](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/Objects.html#checkIndex(long,long))
- [Java API – Objects.checkFromToIndex](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/Objects.html#checkFromToIndex(long,long,long))
- [Java API – Objects.checkFromIndexSize](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/Objects.html#checkFromIndexSize(long,long,long))
- [Java API – ByteBuffer](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/ByteBuffer.html)
- [Java API – Math.toIntExact](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/lang/Math.html#toIntExact(long))
