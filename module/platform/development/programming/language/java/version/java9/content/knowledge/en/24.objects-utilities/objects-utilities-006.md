# Checking Start Position and Length with Objects.checkFromIndexSize

## Objectives

After this lesson, you can:

- Explain the contract of `Objects.checkFromIndexSize(fromIndex, size, length)`.
- Distinguish representing a range by start position and element count from using two endpoints.
- Properly handle empty ranges, ranges reaching the end of the source, and negative values.
- Avoid overflow bugs when checking `fromIndex + size` manually.
- Choose correctly among `checkIndex`, `checkFromToIndex`, and `checkFromIndexSize`.

## 1. Why Is checkFromIndexSize Needed?

A method often receives a start position and the number of elements to process, for example:

~~~java
int[] copy(int[] source, int offset, int count)
~~~

Here, `offset` is the start position and `count` is the number of elements to take. For the range to lie completely within the source, it is necessary to guarantee:

- The start position is non-negative.
- The element count is non-negative.
- The range ends without exceeding the source length.

Starting in Java 9, `java.util.Objects.checkFromIndexSize` provides the standard check for this representation:

~~~java
int checkedOffset =
        Objects.checkFromIndexSize(offset, count, source.length);
~~~

If the range is valid, the method returns `offset` itself. If invalid, the method throws `IndexOutOfBoundsException`.

The method only validates three numeric values. It does not slice, copy, or access data. After validation, the caller still must perform the corresponding operation.

## 2. Java 9 Contract and Range Rules

Signature added in Java 9:

~~~java
public static int checkFromIndexSize(
        int fromIndex,
        int size,
        int length)
~~~

All parameters are `int`:

- `fromIndex`: starting position of the range.
- `size`: number of elements to process.
- `length`: length of the source.

The range is valid when it satisfies the mathematical conditions:

~~~text
fromIndex >= 0
size >= 0
fromIndex + size <= length
length >= 0
~~~

The data range can be understood as:

`[fromIndex, fromIndex + size)`

The end position is excluded. When `size == 0`, the range is empty; the start position can equal `length` itself.

Examples with a source of length 5:

| fromIndex | size | Valid? | Meaning |
|---:|---:|---|---|
| 0 | 5 | Yes | Takes the entire source |
| 1 | 3 | Yes | Takes elements 1, 2, 3 |
| 2 | 0 | Yes | Empty range at position 2 |
| 5 | 0 | Yes | Empty range immediately after the last element |
| -1 | 1 | No | Negative start position |
| 1 | -1 | No | Negative size |
| 4 | 2 | No | Range exceeds length |
| 6 | 0 | No | Start position lies outside the source |

For a valid range, the return value is `fromIndex`, not `size` or the end position. If the end position is needed after validation, you can compute `checkedFrom + size`: this addition is safe because the range has already been verified to lie within `length`.

Version note: the Java 9 overload accepts three `int` values. Do not pass a `long` directly or cast `long` to `int` without verifying the value falls within the representable range of `int`. If business logic requires 64-bit indices, validate using safe `long` arithmetic separately before converting.

## 3. Why Should You Not Check Using Addition Yourself?

A seemingly reasonable check is:

~~~java
if (fromIndex < 0
        || size < 0
        || fromIndex + size > length) {
    throw new IndexOutOfBoundsException();
}
~~~

However, `int` has a representation limit. If `fromIndex + size` exceeds `Integer.MAX_VALUE`, the addition can overflow and produce a negative number or a value smaller than the true mathematical sum. The check condition can then let an invalid range slip through.

For example, with `fromIndex = Integer.MAX_VALUE` and `size = 1`, `int` addition overflows. This range cannot fit in a source whose maximum length is `Integer.MAX_VALUE`.

`Objects.checkFromIndexSize` is designed to check ranges without relying on naive overflowing addition. When inputs are a start position and a size, use this method instead of writing the check yourself.

If business data uses `long`, you can check using subtraction after confirming all values are non-negative and `size <= length`:

~~~java
static long checkLongRange(long from, long size, long length) {
    if (from < 0 || size < 0 || length < 0
            || size > length || from > length - size) {
        throw new IndexOutOfBoundsException("Invalid range");
    }
    return from;
}
~~~

The condition `size > length` is checked first, so `length - size` cannot underflow when both are non-negative. This is a custom check for the `long` domain; the `Objects.checkFromIndexSize` method in Java 9 still takes `int`.

## 4. Using Before Slicing or Copying an Array

Example method accepting an array, a start position, and an element count:

~~~java
import java.util.Arrays;
import java.util.Objects;

public class RangeCopy {
    public static int[] copy(
            int[] source, int fromIndex, int size) {

        Objects.requireNonNull(source, "source");

        int checkedFrom = Objects.checkFromIndexSize(
                fromIndex, size, source.length);

        int toIndex = checkedFrom + size;
        return Arrays.copyOfRange(source, checkedFrom, toIndex);
    }
}
~~~

There are two separate check steps:

1. `Objects.requireNonNull` confirms the source array is not `null`.
2. `Objects.checkFromIndexSize` confirms the start position and element count lie within bounds.

Afterward, the code computes the end position and calls `Arrays.copyOfRange`. Because the range has been checked, `checkedFrom + size` does not exceed `source.length` and cannot overflow in a valid Java array.

This also clarifies the method's contract: `copy(source, 2, 0)` returns an empty array, and `copy(source, source.length, 0)` is also valid. If size is negative or the range goes out of bounds, the method fails before copying.

## 5. Complete Runnable Example

Create the file **CheckFromIndexSizeDemo.java**:

~~~java
import java.util.Arrays;
import java.util.Objects;

public class CheckFromIndexSizeDemo {

    private static int[] copy(
            int[] source, int fromIndex, int size) {

        Objects.requireNonNull(source, "source");

        int checkedFrom = Objects.checkFromIndexSize(
                fromIndex, size, source.length);

        return Arrays.copyOfRange(
                source, checkedFrom, checkedFrom + size);
    }

    private static void checkRejected(
            String label, Runnable operation) {

        try {
            operation.run();
            System.out.println(label + ": unexpected success");
        } catch (IndexOutOfBoundsException ex) {
            System.out.println(label + ": rejected");
        }
    }

    public static void main(String[] args) {
        int[] values = {10, 20, 30, 40};

        System.out.println(Arrays.toString(copy(values, 1, 2)));
        System.out.println(Arrays.toString(copy(values, 2, 0)));
        System.out.println(Arrays.toString(copy(values, 4, 0)));

        checkRejected("negative start", () -> copy(values, -1, 1));
        checkRejected("negative size", () -> copy(values, 1, -1));
        checkRejected("range beyond end", () -> copy(values, 3, 2));

        checkRejected("overflow-sized range",
                () -> Objects.checkFromIndexSize(
                        Integer.MAX_VALUE, 1, Integer.MAX_VALUE));
    }
}
~~~

Compile and run with Java 9:

~~~bash
javac --release 9 -Xlint:all -d out CheckFromIndexSizeDemo.java
java -cp out CheckFromIndexSizeDemo
~~~

Exact output:

~~~text
[20, 30]
[]
[]
negative start: rejected
negative size: rejected
range beyond end: rejected
overflow-sized range: rejected
~~~

The example tests empty ranges, negative values, a range beyond the end, and a case with potential integer overflow.

## 6. Distinguishing the Three Index-Checking Methods of Objects

Java 9 has three methods commonly used when validating a position or data range:

| Method | Input data | Condition |
|---|---|---|
| `Objects.checkIndex(index, length)` | A single element index | `0 <= index < length` |
| `Objects.checkFromToIndex(from, to, length)` | Start position and exclusive end position | `0 <= from <= to <= length` |
| `Objects.checkFromIndexSize(from, size, length)` | Start position and element count | `from >= 0`, `size >= 0`, range fits within length |

Choose based on how the caller expresses the request:

~~~java
// Need to access a single element.
int checkedIndex = Objects.checkIndex(index, values.length);

// Caller already has both endpoints.
int checkedFrom = Objects.checkFromToIndex(
        from, to, values.length);

// Caller has start position and element count.
int checkedStart = Objects.checkFromIndexSize(
        from, size, values.length);
~~~

There is no need to convert `size` into `to` just to call another method. Using the right API keeps parameter semantics clear and avoids error-prone manual arithmetic.

## 7. Applying with Array, List, and String

The method only accepts three integers, so the exact length of the source must be passed:

~~~java
// Array
Objects.checkFromIndexSize(from, size, array.length);

// List
Objects.checkFromIndexSize(from, size, list.size());

// String: length counted in UTF-16 code units
Objects.checkFromIndexSize(from, size, text.length());
~~~

After checking:

- For an array, you can use `Arrays.copyOfRange(array, from, from + size)`.
- For a List, you can use `list.subList(from, from + size)`.
- For a String, you can use `text.substring(from, from + size)`.

These access APIs also perform their own bounds checks. Calling `checkFromIndexSize` beforehand is useful when a method needs to validate the range once and reuse it across multiple processing steps, or wants to publish an explicit input contract.

For `String`, `length()` counts UTF-16 code units, not Unicode code points or user-perceived characters. The range is checked under the exact index system used by `substring`. If business requirements count by code points, positions must be converted before calling the API.

Always pass the exact length of the source itself. Passing a length larger than the actual size can let the arithmetic check succeed while data access still fails.

## 8. Common Mistakes

### Confusing size with the End Position

`size` is the number of elements, not the end index. With `from = 2` and `size = 3`, the range is `[2, 5)`.

### Rejecting size Equal to 0

A size of 0 creates an empty range. It is valid whenever `0 <= from <= length`, including the case `from == length`.

### Adding fromIndex and size Yourself Before Checking

Addition can overflow integers. Validate with `checkFromIndexSize` first; compute the end position only after the method has accepted the range.

### Forgetting Null Checks on the Source

`checkFromIndexSize` does not take the source reference. If you need to read `array.length`, handle null beforehand to produce a clear error message.

### Passing the Wrong Length

For arrays use `array.length`, for Lists use `list.size()`, and for Strings use `string.length()`. Do not use capacity or an estimated bound.

### Thinking the Method Slices the Data Automatically

The method only validates and returns the start position. The caller must still call `copyOfRange`, `subList`, `substring`, or the appropriate operation.

### Locking Tests to Exception Messages

The important contract is whether the range is valid and which exception type is thrown. Do not depend on a specific message string across implementations.

## 9. Checklist

- [ ] Understood that `fromIndex` is the start position and `size` is the element count.
- [ ] Used the exact length of the source.
- [ ] Verified `fromIndex >= 0` and `size >= 0`.
- [ ] Understood that the range must lie completely within the source.
- [ ] Accepted `size` equal to 0 at valid positions, including the end of the source.
- [ ] Used `checkFromIndexSize` instead of manually adding before checking.
- [ ] Handled source nullness separately.
- [ ] Chosen correctly among `checkIndex`, `checkFromToIndex`, and `checkFromIndexSize`.
- [ ] Performed the data operation after validation.
- [ ] Verified examples with `javac --release 9`.