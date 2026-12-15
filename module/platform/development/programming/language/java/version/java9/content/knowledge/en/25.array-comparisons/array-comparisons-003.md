# Finding the First Differing Position with mismatch

Java 9 added the `Arrays.mismatch()` methods to find **the first position where two arrays are no longer correspondingly equal**. The method returns the index of the first differing element; if the two arrays are completely equal, the result is `-1`.

`mismatch()` is useful when comparing binary data, computation results, primitive arrays, object arrays, or subranges of two arrays. For object arrays, you can pass a `Comparator` to define what makes two elements equivalent in the comparison.

This API was introduced in Java 9 and remains the current standard API. The content below focuses on the contract of `Arrays.mismatch()` and how to use it in application code.

## Objectives

- Understand the return values of `Arrays.mismatch()`.
- Distinguish between equal arrays, differing elements, and differing lengths.
- Use overloads for primitive arrays and object arrays.
- Compare using a custom `Comparator`.
- Compare subranges with range overloads and convert relative indices.
- Recognize special cases for `float`, `double`, `null`, and bounds checking.

## 1. Meaning of `Arrays.mismatch()`

`Arrays.mismatch(a, b)` traverses both arrays at matching positions, starting from the beginning of the arrays. The result is the first position where the two corresponding elements differ according to the equality rules of the invoked overload.

| Result | Meaning |
| --- | --- |
| `0` | The very first elements already differ |
| Positive integer `k` | Elements from index `0` to `k - 1` match; index `k` is the first difference |
| `-1` | Both arrays have the same length and all corresponding elements match |
| Length of the shorter array | One array is a complete prefix of the longer array; all elements in the common part match |

Example:

~~~java
int[] expected = {2, 4, 6, 8, 10};
int[] actual = {2, 4, 7, 8, 10};

int index = Arrays.mismatch(expected, actual);
System.out.println(index); // 2
~~~

Both arrays have the same elements at indices `0` and `1`. Index `2` contains `6` in `expected` and `7` in `actual`, so the result is `2`.

### 1.1. Equal Arrays

If both arrays have the same length and all corresponding elements are equal, the method returns `-1`:

~~~java
int[] first = {1, 2, 3};
int[] second = {1, 2, 3};

System.out.println(Arrays.mismatch(first, second)); // -1
~~~

This is a quick way to check whether two arrays are equal according to the overload's element rules. If you only need a boolean, `Arrays.equals()` expresses intent more directly; `mismatch()` is useful when you need to know the differing position.

### 1.2. One Array Is a Prefix of the Other

Different lengths also count as a difference. If every element of the shorter array matches the beginning of the longer array, the result is the length of the shorter array:

~~~java
int[] shortArray = {1, 2};
int[] longArray = {1, 2, 3, 4};

System.out.println(Arrays.mismatch(shortArray, longArray)); // 2
~~~

Index `2` is the first position where the shorter array no longer has a corresponding element. Therefore, `-1` is returned only when both contents and lengths match.

## 2. Overloads by Array Type

Java 9 provides `mismatch()` overloads for primitive arrays:

- `boolean[]`
- `byte[]`
- `char[]`
- `short[]`
- `int[]`
- `long[]`
- `float[]`
- `double[]`

There is also an overload for object arrays `T[]`. Overloads without range parameters compare both entire arrays.

Example with byte arrays:

~~~java
byte[] packetA = {0x10, 0x20, 0x30};
byte[] packetB = {0x10, 0x21, 0x30};

int index = Arrays.mismatch(packetA, packetB);
System.out.println(index); // 1
~~~

With primitive arrays, comparison is based on the element values of the corresponding type. There is no need to box each element into an object.

## 3. Comparing Object Arrays

For `T[]`, the default overload compares element pairs using `Objects.equals(elementA, elementB)`. Therefore:

- Two `null` references at the same position are considered equal.
- `null` and a non-`null` object are considered different.
- Two distinct object instances can still be equal if their `equals()` returns `true`.
- For custom classes, the result depends on that class's `equals()` contract.

Example:

~~~java
String[] first = {"Java", "Stream", "Array"};
String[] second = {"Java", "stream", "Array"};

System.out.println(Arrays.mismatch(first, second)); // 1
~~~

`String.equals()` is case-sensitive, so `"Stream"` differs from `"stream"` at index `1`.

### 3.1. Using a `Comparator` to Customize Comparison

Java 9 provides an overload taking `Comparator<? super T>`. Two elements are considered matching when the comparator returns `0` for that pair. If the comparator returns a non-`0` value, that position is a mismatch.

~~~java
String[] first = {"Java", "Stream", "Array"};
String[] second = {"Java", "stream", "Array"};

int index = Arrays.mismatch(first, second, String.CASE_INSENSITIVE_ORDER);
System.out.println(index); // -1
~~~

In the example, the comparator is case-insensitive, so elements at all three positions are considered equivalent.

The comparator must accurately describe the business rule. If the array may contain `null`, the comparator needs to be designed to handle `null`; a comparator that does not support `null` may throw `NullPointerException` when invoked.

### 3.2. Equality of Nested Elements

The object array overload compares each element using `Objects.equals()`, and does not automatically perform a deep comparison for nested arrays. Arrays in Java do not override `equals()`, so two nested arrays that are different instances are generally not equal under default comparison even if their inner contents are identical.

If elements are nested arrays, clearly determine the requirement: identity comparison, object equality, or deep content comparison. `Arrays.mismatch()` does not automatically turn the comparison into deep equality by default.

## 4. Comparing a Subrange with Range Overloads

In addition to overloads comparing entire arrays, `Arrays.mismatch()` has overloads that accept a pair of bounds for each array:

~~~java
Arrays.mismatch(a, aFromIndex, aToIndex, b, bFromIndex, bToIndex)
~~~

The index intervals follow the **half-open** convention (closed at start, open at end): `fromIndex` is inclusive, `toIndex` is exclusive. The range length is `toIndex - fromIndex`.

Range overloads return a **relative index within the slice being compared**, not the absolute index in the original array.

Example:

~~~java
String[] first = {"skip", "red", "green", "blue", "tail"};
String[] second = {"ignore", "red", "Green", "blue", "ignore"};

int relativeIndex = Arrays.mismatch(first, 1, 4, second, 1, 4);
System.out.println(relativeIndex); // 1
~~~

The compared slices are indices `1`, `2`, `3` of each array. Within that slice, `red` matches at relative index `0`; `green` and `Green` differ at relative index `1`.

To convert to the absolute index in the first array, add `aFromIndex` to the result when the result is not `-1`:

~~~java
int absoluteIndex = relativeIndex == -1 ? -1 : 1 + relativeIndex;
System.out.println(absoluteIndex); // 2
~~~

### 4.1. Range Overloads with a Comparator

For object arrays, you can combine range overloads with a comparator:

~~~java
int relativeIndex = Arrays.mismatch(
    first, 1, 4, second, 1, 4, String.CASE_INSENSITIVE_ORDER
);
System.out.println(relativeIndex); // -1
~~~

In the selected slice, `red`, `green`, and `blue` are equal ignoring case, so the result is `-1`.

### 4.2. Range Bounds Validation

Range overloads validate the bounds of each array:

- A negative `fromIndex` or a `toIndex` exceeding the array length causes `ArrayIndexOutOfBoundsException`.
- `fromIndex > toIndex` causes `IllegalArgumentException`.
- Passing a `null` array causes `NullPointerException`.

Do not use range overloads without validating offsets and lengths from external data. With offset/length inputs, check conditions before computing `toIndex` to avoid integer overflow.

## 5. Special Cases to Note with `float` and `double`

The `float[]` and `double[]` overloads follow rules equivalent to how Java represents floating-point equality in array comparisons:

- `+0.0` and `-0.0` are considered different.
- NaN values are canonicalized during bit comparison, so NaNs with different payloads are still considered equal.
- Two finite values are compared according to the value representation of their respective type.

Example:

~~~java
System.out.println(Arrays.mismatch(
    new double[] {0.0}, new double[] {-0.0}
)); // 0

double anotherNaN = Double.longBitsToDouble(0x7ff8000000000001L);
System.out.println(Arrays.mismatch(
    new double[] {Double.NaN}, new double[] {anotherNaN}
)); // -1
~~~

This detail matters when data may contain signed zeros or NaN. If your business domain requires different rules, normalize the data or use an appropriate custom comparison.

## 6. Practical Applications

### 6.1. Finding the First Differing Byte

When comparing two buffers converted to `byte[]`, `mismatch()` returns the first position that differs. That position can be used to isolate skewed input or output data.

~~~java
byte[] received = {0x01, 0x02, 0x7F, 0x04};
byte[] expected = {0x01, 0x02, 0x70, 0x04};

int mismatch = Arrays.mismatch(expected, received);
if (mismatch >= 0) {
    System.out.println("Different byte at index " + mismatch);
}
~~~

### 6.2. Comparing Test Results

When testing an algorithm that produces an array, `mismatch()` pinpoints the first incorrect position instead of merely reporting that the two arrays are unequal. You can use the result to build contextual error messages:

~~~java
int index = Arrays.mismatch(expected, actual);
if (index >= 0) {
    throw new AssertionError(
        "Mismatch at " + index + ": expected=" + expected[index]
            + ", actual=" + actual[index]
    );
}
~~~

The snippet above assumes both arrays have the same type and `index` is a valid index in both arrays when the mismatch occurs within the common elements. If the result equals the length of the shorter array, the difference is due to length; check array lengths before accessing elements at that index.

## 7. Complete Example Running on Java 9

This example demonstrates primitive arrays, object arrays, comparators, and range overloads. Results do not depend on array identity.

**File:** `ArraysMismatchDemo.java`

~~~java
import java.util.Arrays;
import java.util.Comparator;

public class ArraysMismatchDemo {
    public static void main(String[] args) {
        int[] expected = {2, 4, 6, 8, 10};
        int[] actual = {2, 4, 7, 8, 10};
        System.out.println(Arrays.mismatch(expected, actual));

        int[] same = {2, 4, 6, 8, 10};
        System.out.println(Arrays.mismatch(expected, same));

        int[] prefix = {2, 4};
        System.out.println(Arrays.mismatch(prefix, expected));

        String[] first = {"Java", "Stream", "Array"};
        String[] second = {"Java", "stream", "Array"};
        System.out.println(Arrays.mismatch(first, second));
        System.out.println(Arrays.mismatch(first, second, String.CASE_INSENSITIVE_ORDER));

        String[] rangeFirst = {"skip", "red", "green", "blue", "tail"};
        String[] rangeSecond = {"ignore", "red", "Green", "blue", "ignore"};
        System.out.println(Arrays.mismatch(rangeFirst, 1, 4, rangeSecond, 1, 4));
        System.out.println(Arrays.mismatch(
            rangeFirst, 1, 4, rangeSecond, 1, 4, String.CASE_INSENSITIVE_ORDER
        ));
    }
}
~~~

Compile and run with JDK 9 or later:

~~~text
javac --release 9 ArraysMismatchDemo.java
java ArraysMismatchDemo
~~~

Output:

~~~text
2
-1
2
1
-1
1
-1
~~~

Explanation in order:

1. The first two `int` arrays differ at index `2`.
2. `expected` and `same` are equal, so the result is `-1`.
3. `{2, 4}` is a prefix of `expected`, so the mismatch is `2`, the length of the shorter array.
4. The two String arrays differ under default comparison at index `1`.
5. The case-insensitive comparator considers the two String arrays equal, so the result is `-1`.
6. The default range overload returns the relative index `1` within the slice.
7. The range overload with the comparator treats the elements in the slice as equivalent and returns `-1`.

## 8. Common Pitfalls

| Mistake | Cause | How to handle |
| --- | --- | --- |
| Thinking `-1` means no differing elements in the common part even when lengths differ | One array can be a prefix of the other | Remember that when lengths differ, the result is the length of the shorter array |
| Using a range result as an absolute index | Range overloads return a relative index | Add `aFromIndex` when you need the absolute index in the first array |
| Confusing `mismatch()` with `compare()` | One method returns the differing position; the other returns ordering | Use `mismatch()` to find the position; use `compare()` when you need to know which array comes first |
| Comparing objects without checking `equals()` | The default overload uses element equality | Implement an appropriate `equals()` or pass a comparator |
| Expecting deep comparison for nested arrays | Object arrays use `Objects.equals()` on each element | Define deep comparison rules clearly and handle them separately |
| Passing a comparator that does not handle `null` | The comparator may be invoked with `null` elements | Use a null-safe comparator if the data can contain nulls |
| Reading the element at the returned index when one array is shorter | The index can equal the shorter array's length | Check lengths before accessing the element |
| Providing a range with invalid offset or length | Invalid slice bounds | Validate `fromIndex`, `toIndex`, and length before calling |

## 9. Practical Guidelines

1. Use `Arrays.mismatch()` when you need the first differing position between two arrays.
2. Understand `-1` as both arrays having the same length and all corresponding elements matching.
3. If one array is a prefix of the other, the result is the length of the shorter array.
4. For object arrays, check the `equals()` contract or pass a `Comparator` according to business requirements.
5. With range overloads, remember the result is a relative index within the selected slice.
6. Validate range bounds and handle null array cases.
7. Note the rules for `+0.0`, `-0.0`, and NaN when comparing `float[]` or `double[]`.
8. When you only need to know whether two arrays are equal, choose `Arrays.equals()` to express intent clearly.

## 10. Self-Check

- What does `Arrays.mismatch()` return when two arrays are completely equal? `-1`.
- If two arrays match in the first three elements but differ at the fourth element, what is the result? `3`, because indices are 0-based.
- If the shorter array is a prefix of the longer array, what is the result? The length of the shorter array.
- Which comparison rule does the default object array overload use? `Objects.equals()` for each pair of elements.
- When passing a comparator, when is a pair of elements considered matching? When `comparator.compare(a, b)` returns `0`.
- Do range overloads return a relative or absolute index? Relative to the start of the compared slice.
- Are `+0.0` and `-0.0` considered equal in `double[]`? No, they produce a mismatch.
- Do NaNs with different payloads produce a mismatch? No, NaN values are canonicalized during comparison.

Key takeaway: **`Arrays.mismatch()` returns the first position where two arrays differ, or `-1` if they are completely equal.** With range overloads, the result is a relative offset; with object arrays, a comparator lets you define equality according to business rules.