# Empty Ranges, Negative Values, and Overflow Risks When Computing Indices

When processing an array, List, buffer, or data region, index checking must handle three categories of edge cases properly: **empty ranges**, **negative values**, and **overflow when computing the end position**. Starting in Java 9, `java.util.Objects` provides `checkIndex`, `checkFromToIndex`, and `checkFromIndexSize` to validate these conditions under a unified contract.

The methods return the starting index if valid and throw `IndexOutOfBoundsException` if the index or range is invalid. They are particularly useful when an API accepts a start position together with the number of elements to process.

## 1. Half-Open Range Convention

Java APIs commonly represent a range as a half-open interval:

~~~text
[from, to)
~~~

This means:

- The element at `from` is included.
- The element at `to` is excluded.
- The number of elements in the range is `to - from`.
- `to` can equal the data length because it is an exclusive end bound, not the index of an element to access.

For example, with an array of length 5:

| Range | Selected elements | Element count |
|---|---|---:|
| `[0, 5)` | Indices 0, 1, 2, 3, 4 | 5 |
| `[1, 3)` | Indices 1, 2 | 2 |
| `[2, 2)` | No elements | 0 |
| `[5, 5)` | No elements, right after the last element | 0 |

An empty range can still be valid. For example, `[2, 2)` is an empty range inside the data; `[length, length)` is an empty range at the end of the data. Both bounds must lie within limits and `from` must not be greater than `to`.

## 2. The Three Checking Methods of Objects

Java 9 provides overloads accepting `int` and `long`:

~~~java
Objects.checkIndex(index, length);
Objects.checkFromToIndex(fromIndex, toIndex, length);
Objects.checkFromIndexSize(fromIndex, size, length);
~~~

| Method | Validity condition | Returns |
|---|---|---|
| `checkIndex(index, length)` | `0 <= index < length` | `index` |
| `checkFromToIndex(from, to, length)` | `0 <= from <= to <= length` | `from` |
| `checkFromIndexSize(from, size, length)` | `0 <= from`, `0 <= size`, range starting at from with size elements fits within length | `from` |

`checkIndex` is used for a single position. The other two methods validate ranges. Choose the method according to how the API represents data: if you already have from/to, use `checkFromToIndex`; if you have from/size, use `checkFromIndexSize`.

## 3. Empty Ranges and Zero Length

An empty range does not mean the start index is wrong. For a given `length`, an empty range is valid when both bounds are equal and lie between 0 and length.

~~~java
Objects.checkFromToIndex(2, 2, 5); // valid
Objects.checkFromToIndex(5, 5, 5); // valid
Objects.checkFromIndexSize(5, 0, 5); // valid
~~~

Conversely, checking a single index has a different rule:

~~~java
Objects.checkIndex(5, 5); // IndexOutOfBoundsException
~~~

Position 5 is not a valid index in data with 5 elements; it can only serve as the end position of an empty range.

When `length = 0`:

- No single index is valid because no value satisfies `0 <= index < 0`.
- The range `[0, 0)` is valid.
- `checkFromIndexSize(0, 0, 0)` is valid.
- Any range with negative from, positive to, or positive size is invalid.

This is useful for APIs that can accept empty lists: there is no need to treat an empty range as an error if the contract allows a no-op.

## 4. Negative Values Must Be Rejected

Index, start position, and size must not be negative. Some examples:

~~~java
Objects.checkIndex(-1, 5);            // invalid
Objects.checkFromToIndex(-1, 2, 5);   // invalid
Objects.checkFromToIndex(3, 2, 5);    // invalid: from > to
Objects.checkFromIndexSize(1, -1, 5); // invalid
~~~

Distinguish the cases:

- Negative index: position does not exist.
- Negative from: range starts before the data.
- Negative size: element count has no meaning.
- From greater than to: the order of the two bounds is reversed.

Do not silently clamp negative values to 0 if the API contract requires the caller to pass a valid range. Silently clamping parameters can mask bugs at the call site and alter business semantics. Only normalize values when that behavior is explicitly described in the API design.

## 5. Overflow Risk When Computing from + size

A common mistake is computing the end position manually with addition:

~~~java
int to = from + size;
~~~

`int` addition can overflow. Java does not throw an exception automatically when integer arithmetic exceeds its limit; the result can wrap around to a negative number or a smaller value than expected.

Example:

~~~java
int from = Integer.MAX_VALUE - 5;
int size = 10;
int to = from + size; // overflows to a negative number
~~~

Mathematically, the end position is greater than `Integer.MAX_VALUE`, yet `int` cannot represent that value. If code only checks `to <= length`, the negative value after overflow can make the condition evaluate incorrectly.

When an API receives from and size, use:

~~~java
Objects.checkFromIndexSize(from, size, length);
~~~

This method checks the range without requiring the caller to add the two numbers for validation. It catches cases where the computed end position exceeds the numeric type's limit.

If you need `to` for use after validation, you can compute `from + size` after the call succeeds. Once the conditions have been checked, the valid sum lies in `[0, length]` and therefore cannot exceed the valid length.

## 6. Overflow with long

Use the `long` overloads when the API's index or size domain is represented as long:

~~~java
long from = Long.MAX_VALUE - 3;
long size = 8;

Objects.checkFromIndexSize(from, size, Long.MAX_VALUE);
// IndexOutOfBoundsException
~~~

Switching to `long` widens the representable range, but does not eliminate the risk of overflow. The sum of two long values can still exceed `Long.MAX_VALUE`. Therefore, do not assume that merely casting int to long and adding them yourself is always safe.

Choose the overload with the type matching your data. If the API takes `long`, use long checks; if the API operates on standard Java arrays, array length is int so the int overload is usually appropriate.

## 7. checkFromToIndex or checkFromIndexSize?

The two methods express a range in two ways:

~~~java
Objects.checkFromToIndex(from, to, length);
Objects.checkFromIndexSize(from, size, length);
~~~

Use `checkFromToIndex` when the caller already has both bounds. The method directly checks `0 <= from <= to <= length`; it does not require adding from and size.

Use `checkFromIndexSize` when the caller provides a start position and an element count. This method is suitable when avoiding errors from computing `from + size` manually.

Do not convert back and forth just to call the other method. Keep the API's parameter representation and use the matching check function.

## 8. Applying When Copying Data

A copy operation needs to check both the source range and the target range. Example with `System.arraycopy`:

~~~java
static void copy(
        int[] source,
        int sourceFrom,
        int[] target,
        int targetFrom,
        int size) {

    Objects.checkFromIndexSize(sourceFrom, size, source.length);
    Objects.checkFromIndexSize(targetFrom, size, target.length);

    System.arraycopy(source, sourceFrom, target, targetFrom, size);
}
~~~

If the source is valid but the target does not have enough space, the operation still fails. Checking both sides validates the function's contract before copying.

For an API receiving from/to, you can validate and pass the range to another function:

~~~java
static int[] copyRange(int[] values, int from, int to) {
    Objects.checkFromToIndex(from, to, values.length);
    return Arrays.copyOfRange(values, from, to);
}
~~~

Note that `Arrays.copyOfRange` pads with default values if the end position exceeds the source array length. If your application's contract requires the range to lie completely within the original array, check with `checkFromToIndex` before calling it.

## 9. Runnable Example with Java 17+

Create the file **IndexRangeSafetyDemo.java**:

~~~java
import java.util.Arrays;
import java.util.Objects;

public class IndexRangeSafetyDemo {
    static int[] copyRange(int[] values, int from, int to) {
        Objects.checkFromToIndex(from, to, values.length);
        return Arrays.copyOfRange(values, from, to);
    }

    static void copySize(
            int[] source,
            int sourceFrom,
            int[] target,
            int targetFrom,
            int size) {

        Objects.checkFromIndexSize(sourceFrom, size, source.length);
        Objects.checkFromIndexSize(targetFrom, size, target.length);
        System.arraycopy(source, sourceFrom, target, targetFrom, size);
    }

    public static void main(String[] args) {
        int[] values = {10, 20, 30, 40};

        System.out.println("empty range: "
                + Arrays.toString(copyRange(values, 4, 4)));
        System.out.println("middle range: "
                + Arrays.toString(copyRange(values, 1, 3)));

        int[] target = new int[4];
        copySize(values, 0, target, 1, 2);
        System.out.println("copied: " + Arrays.toString(target));

        try {
            Objects.checkIndex(-1, values.length);
        } catch (IndexOutOfBoundsException exception) {
            System.out.println("negative index rejected");
        }

        try {
            Objects.checkFromToIndex(3, 2, values.length);
        } catch (IndexOutOfBoundsException exception) {
            System.out.println("reversed range rejected");
        }

        try {
            Objects.checkFromIndexSize(1, -1, values.length);
        } catch (IndexOutOfBoundsException exception) {
            System.out.println("negative size rejected");
        }

        try {
            Objects.checkFromIndexSize(
                    Integer.MAX_VALUE - 5,
                    10,
                    Integer.MAX_VALUE
            );
        } catch (IndexOutOfBoundsException exception) {
            System.out.println("int overflow range rejected");
        }

        try {
            Objects.checkFromIndexSize(
                    Long.MAX_VALUE - 3,
                    8L,
                    Long.MAX_VALUE
            );
        } catch (IndexOutOfBoundsException exception) {
            System.out.println("long overflow range rejected");
        }

        Objects.checkFromIndexSize(4, 0, 4);
        System.out.println("empty range at end accepted");
    }
}
~~~

Compile and run:

~~~bash
javac IndexRangeSafetyDemo.java
java IndexRangeSafetyDemo
~~~

Stdout output:

~~~text
empty range: []
middle range: [20, 30]
copied: [0, 10, 20, 0]
negative index rejected
reversed range rejected
negative size rejected
int overflow range rejected
long overflow range rejected
empty range at end accepted
~~~

The example demonstrates a valid empty range at the end of the array, a middle range, copying with both source and target checked, negative values, and overflow cases for both int and long.

## 10. Exceptions and Limitations to Remember

The three checking methods throw `IndexOutOfBoundsException` if the values are invalid. This is an unchecked exception; APIs typically let the exception propagate to the caller or catch it at a layer that can provide an appropriate response.

Do not rely on the exception message content to identify the error. Message text is not stable business data. Rely on the exception type and the method contract.

These methods only check the index and length values passed in at the time of the call. They do not:

- Check whether the data object is null.
- Lock the array or List.
- Prevent another thread from modifying the data after the check step.
- Guarantee another object has the same size.
- Replace business rules regarding access permissions or capacity limits.

If the data structure can change concurrently, checking and then accessing afterward can suffer from a race condition. Synchronization or a thread-safe data structure is required to meet thread-safety requirements.

## 11. Common Mistakes

**Treating length as the last valid index:** the last index is `length - 1`; `length` can only serve as an exclusive end position.

**Rejecting all empty ranges:** `[from, from)` is valid if the bound lies in `[0, length]`. Do not confuse an empty range with a single index.

**Accepting negative numbers:** index, from, and size must all be non-negative. `from` also must not be greater than `to`.

**Adding from + size manually before checking:** int/long addition can overflow. Use `checkFromIndexSize` if the API accepts from and size.

**Checking only one side when copying:** both the source region and the target region must be validated.

**Using long yet still adding manually:** long also has a limit. Use the long overload of Objects to validate the range.

**Using checkFromToIndex for from/size parameters without converting semantics:** the second parameter of this method is toIndex, not the element count.

## 12. Selection Checklist

- Single position: `checkIndex(index, length)`.
- Two start/end bounds: `checkFromToIndex(from, to, length)`.
- Start position and count: `checkFromIndexSize(from, size, length)`.
- Allow empty ranges if business logic permits; `from == to` or `size == 0` can be valid.
- Reject negative index/from/size and reversed ranges.
- Do not add from and size manually with arithmetic that can overflow.
- Use the int or long overload matching the data type.
- Check both source and target when copying.
- Handle null and concurrent updates under separate contracts.

The index-checking methods of `Objects` are current APIs as of Java 9. Using the right function for each range style helps handle empty ranges accurately, reject negative values, and avoid overflow bugs when validating data regions.