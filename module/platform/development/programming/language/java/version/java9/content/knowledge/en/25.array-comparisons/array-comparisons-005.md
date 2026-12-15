# Comparing Whole Arrays or Two Specified Ranges in Java

Java provides static methods in `java.util.Arrays` to compare array contents. Since Java 9, the `equals`, `compare`, and `mismatch` API groups have additional overloads that accept start and end indices for two array slices. This allows you to compare two data regions directly without creating subarrays via `copyOfRange`.

The three operations serve different purposes:

- `Arrays.equals(...)`: checks whether two arrays or two slices have equal contents.
- `Arrays.compare(...)`: compares in lexicographical order, returning a negative number, 0, or a positive number.
- `Arrays.mismatch(...)`: finds the first position where two arrays or two slices differ; returns -1 if there is no difference.

Choosing the right operation depends on the question you need to answer: whether you only need to know if they are equal, need to determine which array comes first, or need to find where the data starts differing.

## 1. Reference Comparison vs. Content Comparison

With arrays, the `==` operator checks whether two variables reference the same object. It does not traverse elements:

~~~java
int[] first = {1, 2, 3};
int[] second = {1, 2, 3};

System.out.println(first == second); // false
~~~

Both arrays have the same contents, but they are two distinct objects, so `==` returns false.

Use `Arrays.equals` to compare contents:

~~~java
System.out.println(Arrays.equals(first, second)); // true
~~~

Do not use `first.equals(second)` to compare elements. Arrays inherit `equals` from `Object`, so that call also compares object identity just like `==`.

## 2. Arrays.equals: Comparing Whole Arrays

General form:

~~~java
Arrays.equals(array1, array2)
~~~

The API has overloads for each primitive array type such as `byte[]`, `short[]`, `int[]`, `long[]`, `char[]`, `boolean[]`, `float[]`, `double[]`, as well as object arrays.

Two arrays are considered equal when:

1. Both are null; or
2. Both are non-null, have the same length, and corresponding elements are equal according to the rules of the invoked overload.

If one array is null and the other is non-null, the result is false. Two empty arrays of the same type have equal contents.

Example with integer arrays:

~~~java
int[] a = {10, 20, 30};
int[] b = {10, 20, 30};
int[] c = {10, 20};

System.out.println(Arrays.equals(a, b)); // true
System.out.println(Arrays.equals(a, c)); // false
~~~

For object arrays, comparison is performed pair by pair using rules equivalent to `Objects.equals`: two null elements are considered equal; one null element and one non-null element are not equal; non-null elements are compared using `equals`.

~~~java
String[] x = {"Java", null, "Stream"};
String[] y = {"Java", null, "Stream"};

System.out.println(Arrays.equals(x, y)); // true
~~~

If the element class defines its own `equals`, the result depends on how that class defines equality. If the class only inherits `Object.equals`, two distinct objects are still unequal even if their data fields are identical.

### Comparing Object Arrays by Comparator

Java also provides an overload accepting a `Comparator`:

~~~java
String[] first = {"Java", "Stream"};
String[] second = {"java", "STREAM"};

boolean sameIgnoringCase = Arrays.equals(
    first,
    second,
    String.CASE_INSENSITIVE_ORDER
);
~~~

The `Comparator` determines when two elements are considered equivalent in this comparison. If the `Comparator` returns 0 for each corresponding pair of elements, the two arrays are considered equal according to the `Comparator`, even if `String.equals` returns false.

Use only a `Comparator` whose rules are consistent with the equality semantics your application needs. Do not assume this result matches `Arrays.equals(first, second)` without a `Comparator`.

## 3. Comparing Two Array Slices Using Range Overloads

Since Java 9, you can compare two specified slices directly:

~~~java
Arrays.equals(
    array1, fromIndex1, toIndex1,
    array2, fromIndex2, toIndex2
)
~~~

Each slice uses the convention:

- `fromIndex` is the start index, inclusive in the slice.
- `toIndex` is the end index, exclusive from the slice.
- The slice length is `toIndex - fromIndex`.

Example:

~~~java
int[] left = {9, 1, 2, 3, 8};
int[] right = {7, 1, 2, 3, 0};

boolean sameMiddle = Arrays.equals(
    left, 1, 4,
    right, 1, 4
);

System.out.println(sameMiddle); // true
~~~

Both selected slices contain the elements `[1, 2, 3]`, so the result is true even though the two entire arrays differ.

If the two slices have different lengths, `Arrays.equals` returns false. There is no need to create subarrays manually:

~~~java
// Direct approach: no temporary arrays allocated
boolean equal = Arrays.equals(left, 1, 4, right, 1, 4);

// Can be done by copying, but allocates extra arrays
boolean equalByCopies = Arrays.equals(
    Arrays.copyOfRange(left, 1, 4),
    Arrays.copyOfRange(right, 1, 4)
);
~~~

Range overloads are generally preferable when you only need to compare a region, especially for large arrays or when avoiding temporary array allocations.

Range overloads also have variants accepting a `Comparator` for object arrays:

~~~java
boolean sameIgnoringCase = Arrays.equals(
    first, 0, first.length,
    second, 0, second.length,
    String.CASE_INSENSITIVE_ORDER
);
~~~

## 4. Arrays.compare: Comparing in Lexicographical Order

`Arrays.compare(a, b)` compares elements sequentially from the start of the arrays. The result is:

- Negative number if the first array comes before the second array.
- 0 if the two arrays are equal according to the comparison rules.
- Positive number if the first array comes after the second array.

Do not rely on specific numeric values such as -1 or 1. The contract only requires negative, zero, or positive sign.

Example:

~~~java
int[] a = {1, 4, 7};
int[] b = {1, 5, 0};

System.out.println(Arrays.compare(a, b) < 0); // true
~~~

Both arrays share the first element 1. At the next position, 4 is less than 5, so array `a` comes before `b`. The last elements do not need to be inspected.

### Rule When One Array Is a Prefix of Another

If every element in the shorter slice equals the corresponding element of the longer slice, the shorter slice is considered less:

~~~java
int[] shortArray = {1, 2};
int[] longArray = {1, 2, 0};

System.out.println(Arrays.compare(shortArray, longArray) < 0); // true
~~~

Even though the first two elements match, the shorter array comes before the longer array.

### Comparing Two Slices with Arrays.compare

Since Java 9, you can pass ranges for both arrays:

~~~java
int result = Arrays.compare(
    left, 1, 4,
    right, 1, 4
);
~~~

If the two slices are equal, the result is 0. If they differ, the order is determined by the first differing element; if one slice is a prefix of the other, length determines the result.

For object arrays, overloads without a `Comparator` require elements to implement `Comparable`. You can pass a `Comparator` to choose a custom order:

~~~java
String[] first = {"Alpha", "beta"};
String[] second = {"alpha", "BETA"};

int result = Arrays.compare(
    first,
    second,
    String.CASE_INSENSITIVE_ORDER
);
~~~

The result is 0 because the `Comparator` ignores case differences.

## 5. Arrays.mismatch: Finding the First Differing Position

`Arrays.mismatch(a, b)` returns the index of the first element where two arrays are not equal:

- Returns index 0 if they differ at the very first element.
- Returns another index if they share a common prefix.
- Returns -1 if both arrays are equal.
- If the common part is equal but lengths differ, returns the length of the shorter slice.

Example:

~~~java
int[] a = {4, 7, 8, 9};
int[] b = {4, 7, 3, 9};

System.out.println(Arrays.mismatch(a, b)); // 2
~~~

The two arrays first differ at index 2.

### mismatch with Two Specified Slices

Range overloads are also available since Java 9:

~~~java
int mismatch = Arrays.mismatch(
    left, 1, 4,
    changed, 1, 4
);
~~~

The returned value is a relative index counted from the start of the slice, not the absolute index of the original array. If the result is 1, the differing element is at position `fromIndex + 1` in each array.

For example, if the slice starts at index 1 and `mismatch` returns 1, the absolute index is 2.

For two slices with matching beginnings but different lengths, `mismatch` returns the length of the shorter slice. For two completely equal slices, the result is -1.

### Combining mismatch with equals and compare

The three methods complement one another:

- Need a true/false answer: use `equals`.
- Need an ordering for sorting or lexicographical comparison: use `compare`.
- Need the position where data differs for diagnostics: use `mismatch`.

There is no need to write a manual loop to find the first differing element when the `mismatch` API already meets the requirement.

## 6. Unsigned Comparison with compareUnsigned

For binary data, `byte` in Java is a signed type with a value range from -128 to 127. However, many byte formats store values in the unsigned range from 0 to 255.

`Arrays.compareUnsigned` compares `byte`, `short`, `int`, or `long` elements as unsigned values. This matters when comparing binary data, encoded values, or integers stored in unsigned representation.

~~~java
byte[] high = {(byte) 0xFF};
byte[] zero = {0};

System.out.println(Arrays.compare(high, zero) < 0);         // true
System.out.println(Arrays.compareUnsigned(high, zero) > 0); // true
~~~

With signed comparison, byte `0xFF` has value -1, which is less than 0. With unsigned comparison, that same byte represents 255, which is greater than 0.

Range overloads are also available:

~~~java
int order = Arrays.compareUnsigned(
    firstBytes, start1, end1,
    secondBytes, start2, end2
);
~~~

Do not use `compareUnsigned` for all numeric arrays. Use it only when the data semantics are unsigned numbers; for ordinary Java integers, use `compare`.

## 7. Nested Arrays: equals and deepEquals

A two-dimensional array in Java is actually an array containing other arrays. Therefore, `Arrays.equals` on the outer array only compares each element using that element's `equals`. Since elements are subarrays, `equals` is inherited from `Object` and thus compares references.

~~~java
int[][] first = {{1, 2}, {3}};
int[][] second = {{1, 2}, {3}};

System.out.println(Arrays.equals(first, second));     // false
System.out.println(Arrays.deepEquals(first, second)); // true
~~~

The two outer arrays contain different subarray objects, so shallow comparison returns false. `Arrays.deepEquals` recurses into nested arrays and compares corresponding contents.

For hash codes as well, choose the matching pair:

- `Arrays.equals` pairs with `Arrays.hashCode`.
- `Arrays.deepEquals` pairs with `Arrays.deepHashCode`.

If using arrays as keys in equality-based structures, ensure that `equals` and `hashCode` calculations are consistent. Arrays do not implement content-based equality on their own for that purpose.

## 8. Special Cases with float and double

Comparing `float[]` and `double[]` arrays has special rules. With `Arrays.equals`, elements are compared according to rules corresponding to `Float.floatToIntBits` or `Double.doubleToLongBits`:

- NaN is canonicalized during bit comparison, so one NaN compares equal to another NaN.
- `+0.0` and `-0.0` are distinguished, so they are not equal in this array comparison.

Example:

~~~java
System.out.println(Arrays.equals(
    new float[] {Float.NaN},
    new float[] {Float.NaN}
)); // true

System.out.println(Arrays.equals(
    new float[] {0.0f},
    new float[] {-0.0f}
)); // false
~~~

`Arrays.compare` uses the corresponding ordering rules of `Float`/`Double`. If business logic requires an approximate comparison with tolerance for floating-point numbers, `Arrays` methods do not apply an epsilon automatically; you need to write a suitable `Comparator` or threshold check function.

## 9. Checking Slice Indices and Bounds

Range overloads use the half-open interval `[fromIndex, toIndex)`. For example, `fromIndex = 2`, `toIndex = 5` takes indices 2, 3, 4.

When passing an invalid range:

- `fromIndex > toIndex` throws `IllegalArgumentException`.
- A negative index or `toIndex` exceeding array length throws an out-of-bounds index error (`IndexOutOfBoundsException` or a specific subtype per the API).

Explicitly validate start/end values if they come from external data. Do not mistake `toIndex` for the last included index.

Example with an array of length 5:

| fromIndex | toIndex | Elements included |
|---:|---:|---|
| 0 | 5 | Indices 0, 1, 2, 3, 4 |
| 1 | 4 | Indices 1, 2, 3 |
| 2 | 2 | Empty slice |
| 3 | 2 | Invalid because start index is greater than end index |

Two empty slices have the same length and no elements, so they are considered equal when both ranges are valid.

## 10. Runnable Java Example

The following example illustrates whole-array comparison, slice comparison, finding mismatches, lexicographical order, unsigned comparison, `Comparator`, nested arrays, and floating-point rules.

~~~java
import java.util.Arrays;

public class ArrayComparisonExamples {
    public static void main(String[] args) {
        int[] left = {9, 1, 2, 3, 8};
        int[] sameSlice = {7, 1, 2, 3, 0};
        int[] changedSlice = {7, 1, 9, 3, 0};

        System.out.println("whole equals=" + Arrays.equals(left, sameSlice));
        System.out.println("slice equals="
            + Arrays.equals(left, 1, 4, sameSlice, 1, 4));
        System.out.println("slice compare="
            + Arrays.compare(left, 1, 4, sameSlice, 1, 4));
        System.out.println("slice mismatch="
            + Arrays.mismatch(left, 1, 4, changedSlice, 1, 4));
        System.out.println("slice compare changed="
            + Arrays.compare(left, 1, 4, changedSlice, 1, 4));

        int[] prefix = {1, 2};
        int[] longer = {1, 2, 0};
        System.out.println("prefix mismatch="
            + Arrays.mismatch(prefix, longer));
        System.out.println("prefix compare="
            + Arrays.compare(prefix, longer));

        byte[] signed = {(byte) 0xFF};
        byte[] zero = {0};
        System.out.println("signed compare="
            + Arrays.compare(signed, zero));
        System.out.println("unsigned compare="
            + Arrays.compareUnsigned(signed, zero));

        String[] words1 = {"Alpha", "beta"};
        String[] words2 = {"alpha", "BETA"};
        System.out.println("case-insensitive equals="
            + Arrays.equals(words1, words2, String.CASE_INSENSITIVE_ORDER));
        System.out.println("case-insensitive compare="
            + Arrays.compare(words1, words2, String.CASE_INSENSITIVE_ORDER));

        String[][] matrix1 = {{"A", "B"}, {"C"}};
        String[][] matrix2 = {{"A", "B"}, {"C"}};
        System.out.println("nested shallow equals="
            + Arrays.equals(matrix1, matrix2));
        System.out.println("nested deep equals="
            + Arrays.deepEquals(matrix1, matrix2));

        float[] floats1 = {Float.NaN, 0.0f};
        float[] floats2 = {Float.NaN, -0.0f};
        System.out.println("NaN equals NaN="
            + Arrays.equals(new float[] {Float.NaN}, new float[] {Float.NaN}));
        System.out.println("positive zero equals negative zero="
            + Arrays.equals(new float[] {0.0f}, new float[] {-0.0f}));
        System.out.println("float arrays equal=" + Arrays.equals(floats1, floats2));
    }
}
~~~

Save in `ArrayComparisonExamples.java`, then compile and run with Java 17 or later:

~~~shell
javac --release 17 -Xlint:all ArrayComparisonExamples.java
java ArrayComparisonExamples
~~~

Exact stdout output:

~~~text
whole equals=false
slice equals=true
slice compare=0
slice mismatch=1
slice compare changed=-1
prefix mismatch=2
prefix compare=-1
signed compare=-1
unsigned compare=255
case-insensitive equals=true
case-insensitive compare=0
nested shallow equals=false
nested deep equals=true
NaN equals NaN=true
positive zero equals negative zero=false
float arrays equal=false
~~~

Output explanation:

1. The two full arrays differ, but the two slices from index 1 to before index 4 are equal.
2. `compare` returns 0 for equal slices; when the second element in the slice differs, the result is negative because 2 is less than 9.
3. `mismatch` returns 1, meaning the difference is at the second relative position in the slice, corresponding to index 2 of the original array.
4. `[1, 2]` and `[1, 2, 0]` have an equal common part, so mismatch returns 2 and compare indicates the shorter array comes first.
5. Byte `0xFF` has a signed value of -1 but an unsigned value of 255.
6. The case-insensitive `Comparator` considers the two String arrays equal according to the `Comparator`.
7. `deepEquals` compares subarray contents; `equals` only compares subarray references.
8. NaN equals NaN under `Arrays.equals` rules; +0.0 differs from -0.0.

## 11. Choosing an API by Purpose

| Purpose | API |
|---|---|
| Check whether two entire arrays are equal | `Arrays.equals(a, b)` |
| Check whether two slices are equal | `Arrays.equals(a, fromA, toA, b, fromB, toB)` |
| Compare lexicographical order of whole arrays | `Arrays.compare(a, b)` |
| Compare lexicographical order of two slices | `Arrays.compare(a, fromA, toA, b, fromB, toB)` |
| Find first differing position | `Arrays.mismatch(a, b)` |
| Find mismatch within two slices | `Arrays.mismatch(a, fromA, toA, b, fromB, toB)` |
| Compare integers as unsigned | `Arrays.compareUnsigned(a, b)` |
| Compare nested arrays | `Arrays.deepEquals(a, b)` |
| Compare elements by custom rules | Overloads accepting `Comparator` |

## 12. Common Pitfalls

- **Using `==` or `array.equals(other)` to compare contents:** these compare array identity. Use `Arrays.equals`.
- **Using `Arrays.equals` on two-dimensional arrays and expecting deep comparison:** use `Arrays.deepEquals` when recursive comparison of nested arrays is needed.
- **Mistaking `toIndex` for the last included index:** it is an exclusive endpoint of the slice.
- **Creating two subarrays just to compare them:** range overloads can compare two slices directly.
- **Using `Arrays.compare` as a boolean check:** negative/0/positive results represent ordering; use `equals` if you only need true/false.
- **Thinking mismatch returns an absolute index when using range overloads:** the result is a relative index counted from the start of the slice.
- **Assuming compare always returns -1 or 1:** rely only on negative, zero, or positive sign.
- **Using signed compare for unsigned byte data:** consider `compareUnsigned` when data carries unsigned semantics.
- **Assuming +0.0 equals -0.0 in Arrays.equals:** these two values are distinguished; NaN is canonicalized per `Float`/`Double` bit rules.
- **Using equals when custom ordering is needed:** use the `Comparator` overload of `equals` or `compare`, depending on purpose.

## 13. Official References

- [Arrays — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html): contracts of `equals`, `compare`, `compareUnsigned`, `mismatch`, `deepEquals`, and range overloads.
- [Comparator — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Comparator.html): rules for building custom ordering for object arrays.
- [Object.equals — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Object.html#equals(java.lang.Object)): default equality contract based on object identity.
- [Java Language Specification — Expressions, Java SE 26](https://docs.oracle.com/javase/specs/jls/se26/html/jls-15.html): expression rules and array element access in Java.