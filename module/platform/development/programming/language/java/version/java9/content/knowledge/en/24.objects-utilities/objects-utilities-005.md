# Checking Ranges with Objects.checkFromToIndex

## Objectives

After this lesson, you can:

- Accurately describe the contract of `Objects.checkFromToIndex(fromIndex, toIndex, length)`.
- Distinguish between the start index, the exclusive end index, and the data region length.
- Identify valid ranges, including empty ranges at the end of an array.
- Use the Java 9 API to validate a range before slicing or processing data.
- Choose correctly among `checkIndex`, `checkFromToIndex`, and `checkFromIndexSize`.

## 1. What Problem Does `checkFromToIndex` Solve?

When a method receives two positions to process a slice of data, it must ensure that the range lies within the source bounds. For example:

~~~java
int[] copyRange(int[] source, int from, int to)
~~~

The method above must confirm that:

- `from` is non-negative.
- `to` does not exceed the source length.
- `from` is not greater than `to`.

Starting in Java 9, `java.util.Objects` provides `checkFromToIndex` to validate these conditions under a unified contract:

~~~java
int checkedFrom = Objects.checkFromToIndex(from, to, source.length);
~~~

If the range is valid, the method returns `from`. If the range is invalid, the method throws `IndexOutOfBoundsException`.

This API only validates numeric values. It does not read, slice, copy, or modify an array or collection. The calling code must still perform the data operation after validation.

## 2. Understanding the `[fromIndex, toIndex)` Range Convention

Java commonly represents a range with an inclusive start index and an exclusive end index:

`[fromIndex, toIndex)`

For a source with `length = 5`, valid element positions are 0 through 4. A valid range must satisfy:

~~~text
0 <= fromIndex <= toIndex <= length
~~~

Examples:

| Range | Valid? | Meaning |
|---|---|---|
| `[0, 5)` | Yes | Takes all 5 elements |
| `[1, 4)` | Yes | Takes elements at indices 1, 2, 3 |
| `[2, 2)` | Yes | Empty range at index 2 |
| `[5, 5)` | Yes | Empty range immediately after the last element |
| `[-1, 2)` | No | Negative start index |
| `[3, 2)` | No | End position comes before start position |
| `[1, 6)` | No | End position exceeds length |

A common point of confusion is that `toIndex` is not the index of the last included element. Because it is an exclusive endpoint, `toIndex == length` is valid and allows including the last element.

An empty range is also valid if its position lies within 0 to `length`. Thus, `[length, length)` is a valid empty range, whereas `[length + 1, length + 1)` lies outside the source.

## 3. Syntax, Return Value, and Exceptions

Java 9 signature:

~~~java
public static int checkFromToIndex(
        int fromIndex,
        int toIndex,
        int length)
~~~

Parameter meanings:

- `fromIndex`: start position, included in the range.
- `toIndex`: end position, excluded from the range.
- `length`: length bound of the source, not the last index.

Result:

- If `0 <= fromIndex <= toIndex <= length`, returns `fromIndex` itself.
- If any condition is not satisfied, throws `IndexOutOfBoundsException`.

The return value is the validated start index. It is not the range length, not the end index, and not a boolean.

Example:

~~~java
int start = Objects.checkFromToIndex(1, 4, 5);
// start == 1
~~~

The range length is still calculated as `toIndex - fromIndex`, which is 3 in the example above.

Do not rely on the exception message text for testing. The contract should rely on the exception type and whether the range is valid.

## 4. Example Usage When Slicing an Array

An array-slicing method can check the range before calling the copy API:

~~~java
import java.util.Arrays;
import java.util.Objects;

public class RangeCopy {
    public static int[] copyRange(
            int[] source, int fromIndex, int toIndex) {

        Objects.requireNonNull(source, "source");

        int checkedFrom = Objects.checkFromToIndex(
                fromIndex, toIndex, source.length);

        return Arrays.copyOfRange(source, checkedFrom, toIndex);
    }
}
~~~

There are two separate check steps:

1. `Objects.requireNonNull` ensures the source reference is not `null`.
2. `Objects.checkFromToIndex` ensures both endpoints lie within the array bounds.

Afterward, `Arrays.copyOfRange` performs the copy. `checkFromToIndex` does not replace the copy operation.

Checking beforehand also clarifies the method's contract. Notably, `Arrays.copyOfRange` can pad with default values if `toIndex` exceeds the array length; if your API requires the range to lie completely within the source, `checkFromToIndex` prevents that expansion behavior.

## 5. Complete Runnable Example

Create the file **CheckFromToIndexDemo.java**:

~~~java
import java.util.Arrays;
import java.util.Objects;

public class CheckFromToIndexDemo {

    private static int[] copyRange(
            int[] source, int fromIndex, int toIndex) {

        Objects.requireNonNull(source, "source");

        int checkedFrom = Objects.checkFromToIndex(
                fromIndex, toIndex, source.length);

        return Arrays.copyOfRange(source, checkedFrom, toIndex);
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

        System.out.println(Arrays.toString(
                copyRange(values, 1, 3)));

        System.out.println(Arrays.toString(
                copyRange(values, 2, 2)));

        System.out.println(Arrays.toString(
                copyRange(values, 4, 4)));

        checkRejected("negative start",
                () -> copyRange(values, -1, 2));

        checkRejected("reversed range",
                () -> copyRange(values, 3, 2));

        checkRejected("end beyond length",
                () -> copyRange(values, 1, 5));
    }
}
~~~

Compile targeting Java 9:

~~~bash
javac --release 9 -Xlint:all -d out CheckFromToIndexDemo.java
java -cp out CheckFromToIndexDemo
~~~

Exact output:

~~~text
[20, 30]
[]
[]
negative start: rejected
reversed range: rejected
end beyond length: rejected
~~~

The output shows:

- `[1, 3)` takes two elements at indices 1 and 2.
- `[2, 2)` is an empty range at index 2.
- `[4, 4)` is an empty range at the end of the array, which is still valid.
- Negative index, reversed range, and end bound exceeding the limit are all rejected.

## 6. Choosing the Right Index-Checking Method

Java 9 provides three methods with related purposes that accept different representations:

| Method | When to use? | Primary condition |
|---|---|---|
| `Objects.checkIndex(index, length)` | Checking a single element | `0 <= index < length` |
| `Objects.checkFromToIndex(from, to, length)` | Both endpoints are already known | `0 <= from <= to <= length` |
| `Objects.checkFromIndexSize(from, size, length)` | Start position and element count are given | `from >= 0`, `size >= 0`, range fits within length |

Method selection examples:

~~~java
int index = Objects.checkIndex(position, values.length);

int from = Objects.checkFromToIndex(
        start, end, values.length);

int checkedStart = Objects.checkFromIndexSize(
        start, count, values.length);
~~~

Use `checkFromToIndex` when the caller already provides `from` and `to`. Use `checkFromIndexSize` when the caller provides `from` and the number of elements to process.

### 6.1. Why Not Add `from + size` Yourself to Check?

An easy-to-write but unsafe check is:

~~~java
if (from < 0 || size < 0 || from + size > length) {
    throw new IndexOutOfBoundsException();
}
~~~

The addition `from + size` can overflow integer bounds. When it overflows, the result can become negative or smaller than the true value, causing the check to let an invalid range slip through.

If the input is expressed as a start position and a size, use:

~~~java
Objects.checkFromIndexSize(from, size, length);
~~~

This API is designed to validate that form of range without relying on integer addition that can overflow.

## 7. Using with Array, List, and String

The method only accepts three integers, so the caller must pass the exact bound of the source:

~~~java
// Array
Objects.checkFromToIndex(from, to, array.length);

// List
Objects.checkFromToIndex(from, to, list.size());

// String: indices counted in UTF-16 code units
Objects.checkFromToIndex(from, to, text.length());
~~~

With `List`, after checking you can use `subList(from, to)`. With `String`, you can use `substring(from, to)`. Those APIs already have their own index checks; calling `checkFromToIndex` beforehand is useful when your method needs to validate the range explicitly or reuse the range across multiple processing steps.

For `String`, `length()` counts UTF-16 code units, not Unicode code points or user-perceived characters. The range check still matches the index convention used by `substring`; if business requirements count by code points, convert indices before slicing.

Always use the exact length of the actual source being processed. Passing a length larger than the actual size by mistake may pass the arithmetic check while the source access still fails.

## 8. Common Mistakes

### Confusing `toIndex` with the Last Element Index

`toIndex` is an exclusive endpoint. To include the element at index 4, `toIndex >= 5` is needed, assuming the source is long enough.

### Rejecting Empty Ranges

The range `[x, x)` is valid when `0 <= x <= length`. Empty ranges are useful for APIs that can accept zero elements without treating that as an error.

### Forgetting Null Checks on the Source

`checkFromToIndex` does not check arrays or collections. Accessing `source.length` when `source` is null throws `NullPointerException` before the range-checking method is called.

### Passing the Wrong Length

For arrays use `array.length`, and for Lists use `list.size()`. Do not pass a collection's capacity or an estimated bound.

### Using the Wrong Method for the Parameter Form

If you have `from` and `to`, use `checkFromToIndex`. If you have `from` and `size`, use `checkFromIndexSize`; avoid computing `from + size` yourself.

### Thinking the Method Slices the Data Automatically

`checkFromToIndex` only validates and returns `fromIndex`. The caller still must call `copyOfRange`, `subList`, `substring`, or the appropriate processing logic.

### Relying on the Exception Message

Messages can vary across implementations or versions. Test the exception type and validity conditions, without locking tests to a specific message string.

## 9. Checklist

- [ ] Verified that `fromIndex` is inclusive and `toIndex` is exclusive.
- [ ] Used the exact length of the source.
- [ ] Understood the condition `0 <= from <= to <= length`.
- [ ] Accepted empty ranges at valid positions, including `[length, length)`.
- [ ] Handled null separately if the source can be null.
- [ ] Selected `checkIndex`, `checkFromToIndex`, or `checkFromIndexSize` according to parameter form.
- [ ] Performed the slicing or copying operation after validation.
- [ ] Did not rely on a specific exception message.
- [ ] Verified examples with an appropriate Java release level.