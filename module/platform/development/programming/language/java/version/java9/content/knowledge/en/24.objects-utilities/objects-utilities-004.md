# Checking Indices with checkIndex

Starting in Java 9, the `java.util.Objects` class provides index and range checking methods: `checkIndex`, `checkFromToIndex`, and `checkFromIndexSize`. These methods help validate parameters before accessing an array, List, buffer, or data region.

They return the input index if valid and throw `IndexOutOfBoundsException` if the range is invalid. As a result, code can both check the condition and directly use the validated value.

## 1. The Three Checking Methods

The `int` overloads have the form:

~~~java
int checkIndex(int index, int length)
int checkFromToIndex(int fromIndex, int toIndex, int length)
int checkFromIndexSize(int fromIndex, int size, int length)
~~~

Java 9 also provides corresponding overloads that take `long` and return `long`, suitable when indices or lengths are represented as long.

| Method | Validity condition | Return value |
|---|---|---|
| `checkIndex(index, length)` | `0 <= index < length` | `index` |
| `checkFromToIndex(from, to, length)` | `0 <= from <= to <= length` | `from` |
| `checkFromIndexSize(from, size, length)` | `0 <= from`, `0 <= size`, and `from + size <= length` | `from` |

In the two range-checking methods, the convention is a half-open interval `[from, to)`: the element at position `from` is included, while position `to` is excluded. Therefore, the length of the range is `to - from`.

## 2. Objects.checkIndex

`Objects.checkIndex(index, length)` is used when validating a single index. Valid indices start at 0 and are strictly less than `length`.

~~~java
int index = Objects.checkIndex(requestedIndex, values.length);
int value = values[index];
~~~

If `requestedIndex` is valid, the method returns that same index. If the index is negative or greater than or equal to length, the method throws `IndexOutOfBoundsException`.

Example:

- With `length = 4`, valid indices are 0, 1, 2, 3.
- `index = -1` is invalid.
- `index = 4` is also invalid because the last index is `length - 1`.
- With `length = 0`, no single index is valid.

A common pattern in an array access method:

~~~java
static int get(int[] values, int index) {
    return values[Objects.checkIndex(index, values.length)];
}
~~~

The array is accessed using the exact index returned by the method after validation.

## 3. Objects.checkFromToIndex

Use `Objects.checkFromToIndex(fromIndex, toIndex, length)` when an API takes the start and end bounds of a range.

Validity condition:

~~~text
0 <= fromIndex <= toIndex <= length
~~~

The checked interval is `[fromIndex, toIndex)`. `toIndex` can equal `length` because it is an exclusive end bound, not the index of an element to access.

Example with a 5-element array:

| Range | Valid? | Explanation |
|---|---|---|
| `[0, 5)` | Yes | Includes all 5 elements |
| `[1, 3)` | Yes | Includes indices 1 and 2 |
| `[2, 2)` | Yes | Empty range at a valid position |
| `[0, 6)` | No | End bound exceeds length |
| `[-1, 2)` | No | Negative start bound |
| `[4, 2)` | No | Start bound is greater than end bound |

An empty range such as `[2, 2)` is valid if that position lies within the allowed bounds. With `length = 5`, the range `[5, 5)` is also valid because it sits immediately after the last element.

Usage example:

~~~java
static int[] copyRange(int[] values, int from, int to) {
    Objects.checkFromToIndex(from, to, values.length);
    return Arrays.copyOfRange(values, from, to);
}
~~~

Explicit checking is especially useful with `Arrays.copyOfRange`, because that API can pad with default values when the end bound exceeds the source array length. If your method's contract requires the range to lie completely within the source, check it beforehand.

## 4. Objects.checkFromIndexSize

Use `Objects.checkFromIndexSize(fromIndex, size, length)` when an API takes a starting position and an element count.

Equivalent validity conditions:

~~~text
0 <= fromIndex
0 <= size
fromIndex + size <= length
~~~

The method returns `fromIndex` if valid. This fits APIs such as `System.arraycopy`, where parameters are expressed as a source position and a length to copy.

~~~java
static void copyInto(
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

Both the source range and the target range must be valid. Checking only the source is not enough because the target region can also go out of bounds.

An important benefit is checking range addition safely against integer overflow. You should not write `fromIndex + size <= length` yourself without handling overflow: if the sum exceeds `Integer.MAX_VALUE`, `int` addition can wrap around to a negative number and make the check behave incorrectly. `checkFromIndexSize` is designed to handle this case properly.

## 5. Distinguishing checkFromToIndex and checkFromIndexSize

The two methods express the same kind of range but take different parameters:

~~~java
Objects.checkFromToIndex(from, to, length);
Objects.checkFromIndexSize(from, size, length);
~~~

If you already have the two bounds `from` and `to`, use `checkFromToIndex`. If you already have a starting position and an element count, use `checkFromIndexSize`.

Mathematically, when no overflow occurs:

~~~text
to = from + size
size = to - from
~~~

There is no need to convert parameters yourself just to call the other method. Choosing the overload that matches how your API describes the range makes the code easier to read and reduces the risk of calculation errors.

## 6. Exception Handling and Return Values

All three methods throw `IndexOutOfBoundsException` when the index or range is invalid. This is an unchecked exception, so there is no need to declare `throws` or force catching it in the method signature.

Typically, a library or API method lets the exception propagate to the caller. Only catch the exception when the application has a specific way to handle it, such as turning it into an input validation error at an interface layer or displaying an appropriate message.

Do not rely on the exception message text to drive control flow. Message wording can vary across implementations or runtime versions; rely on the exception type and the API contract.

The return value can be used directly:

~~~java
return values[Objects.checkIndex(index, values.length)];
~~~

Or called standalone to validate before a sequence of operations:

~~~java
Objects.checkFromIndexSize(offset, count, buffer.length);
process(buffer, offset, count);
~~~

If the return value is not needed, the method can be called as a validation step. However, do not use a check result to assume another object or another data region is also valid.

## 7. Runnable Example with Java 17+

Create the file **ObjectsCheckIndexDemo.java**:

~~~java
import java.util.Arrays;
import java.util.Objects;

public class ObjectsCheckIndexDemo {
    static int get(int[] values, int index) {
        return values[Objects.checkIndex(index, values.length)];
    }

    static int[] copyRange(int[] values, int from, int to) {
        Objects.checkFromToIndex(from, to, values.length);
        return Arrays.copyOfRange(values, from, to);
    }

    static void copyInto(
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

        System.out.println("get: " + get(values, 2));
        System.out.println("range: " + Arrays.toString(copyRange(values, 1, 3)));

        int[] target = new int[4];
        copyInto(values, 0, target, 1, 2);
        System.out.println("copied: " + Arrays.toString(target));

        try {
            get(values, -1);
        } catch (IndexOutOfBoundsException exception) {
            System.out.println("index rejected");
        }

        try {
            copyRange(values, 1, 5);
        } catch (IndexOutOfBoundsException exception) {
            System.out.println("range rejected");
        }

        try {
            copyInto(values, Integer.MAX_VALUE, target, 0, 2);
        } catch (IndexOutOfBoundsException exception) {
            System.out.println("size range rejected");
        }
    }
}
~~~

Compile and run:

~~~bash
javac ObjectsCheckIndexDemo.java
java ObjectsCheckIndexDemo
~~~

Stdout output:

~~~text
get: 30
range: [20, 30]
copied: [0, 10, 20, 0]
index rejected
range rejected
size range rejected
~~~

In the example, `get` checks a single index, `copyRange` validates two half-open bounds, and `copyInto` checks both the source and target regions. The `Integer.MAX_VALUE` with size 2 case is safely rejected, even though ordinary `int` addition would overflow.

## 8. Applying to APIs and Data Structures

These methods are useful when writing:

- Functions accessing an array or memory region by index.
- Functions processing a slice of data by a from/to pair.
- Functions copying data taking an offset and size.
- APIs operating on a buffer, slice, or sub-region of a collection.
- Constructors or methods receiving indices from callers that need to validate input contracts.

When checking an index for a List, pass `list.size()` as length:

~~~java
static <T> T elementAt(java.util.List<T> list, int index) {
    return list.get(Objects.checkIndex(index, list.size()));
}
~~~

Note that the check and the access must apply to the same object and the same bound. If the data structure can be modified by another thread between checking and accessing, checking beforehand does not by itself provide atomicity or thread-safety. Synchronization or an appropriate data structure is required when concurrent updates exist.

These methods also do not replace `null` checks: if the object is null, reading `length` or calling `size()` can still throw `NullPointerException`. Validate null according to a separate contract when needed.

## 9. Common Mistakes

**Using length as the last valid index**

The last index is `length - 1`. With one element, the valid index is 0; an index equal to length is always out of range.

**Assuming the end of a range is inclusive**

`checkFromToIndex(from, to, length)` uses the interval `[from, to)`. The element at `to` is not part of the range.

**Confusing size with toIndex**

`checkFromIndexSize(from, size, length)` takes the number of elements, not the end bound. Passing `to` in the size position can produce the wrong range.

**Checking only the source region when copying**

A copy operation needs to check both source and target. An out-of-bounds target region still fails even when the source region is valid.

**Adding from + size manually with int**

The addition can overflow. Use `checkFromIndexSize` to validate the range per contract and avoid arithmetic bugs.

**Using checks as a synchronization mechanism**

These methods only validate bounds at the time of the call. They do not lock the array or List and do not prevent another thread from mutating the data structure.

**Catching too broadly or relying on exception messages**

Catch `IndexOutOfBoundsException` when handling that specific error type; do not parse the message string to infer which index was wrong.

## 10. Selection Checklist

- Single index: `Objects.checkIndex(index, length)`.
- Two start/end bounds: `Objects.checkFromToIndex(from, to, length)`.
- Start position and count: `Objects.checkFromIndexSize(from, size, length)`.
- Use the `int` or `long` overload matching the index type.
- Check both source and target regions before copy operations.
- Do not manually add index and size using arithmetic that can overflow.
- Remember that ranges are half-open and can be empty when the bounds are valid.
- Handle null and concurrent access under separate contracts.

The index-checking methods of `Objects` are current APIs as of Java 9. They standardize index and range validation, clarify input contracts, and reduce boundary and overflow bugs in data-handling code.