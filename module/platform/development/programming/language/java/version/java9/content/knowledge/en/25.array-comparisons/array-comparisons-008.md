# Combining equals, compare, and mismatch for the Right Purpose

The three method groups `Arrays.equals`, `Arrays.compare`, and `Arrays.mismatch` all operate on array contents, but they answer three different questions. Choosing the right method makes code intent clear, simplifies data diagnostics, and avoids confusing "equal by equals" with "equal by comparison order".

- `equals` returns a boolean: do two arrays have the same contents under the equality rules being used?
- `compare` returns a negative number, 0, or a positive number: which array comes first in lexicographical order?
- `mismatch` returns the first differing position or -1: where does the data start differing?

Since Java 9, all three API groups have overloads accepting ranges of two arrays. You can combine them to inspect a region, determine that region's order, and report the exact differing position without copying subarrays.

## 1. Start from the Question You Need to Answer

If you only need to check whether two arrays are equal, use `Arrays.equals`:

~~~java
boolean same = Arrays.equals(expected, actual);
~~~

If you need to sort arrays or determine which array is lexicographically smaller, use `Arrays.compare`:

~~~java
int order = Arrays.compare(first, second);

if (order < 0) {
    System.out.println("first comes before second");
} else if (order > 0) {
    System.out.println("first comes after second");
} else {
    System.out.println("both arrays are equal according to comparison order");
}
~~~

If you need to find the first differing data point for displaying an error or logging, use `Arrays.mismatch`:

~~~java
int index = Arrays.mismatch(expected, actual);

if (index == -1) {
    System.out.println("No difference");
} else {
    System.out.println("Differ at index " + index);
}
~~~

Do not check `order == -1` or `order == 1`. The contract of `compare` only guarantees a negative sign, 0, or a positive sign; a non-zero return value can have any magnitude.

## 2. Relationship Among equals, compare, and mismatch

For primitive arrays, the three methods use the corresponding comparison rules for each type. For object arrays, pay attention to how two elements are determined to be equivalent:

- `Arrays.equals(Object[], Object[])` compares each pair of elements using `Objects.equals` rules, meaning it calls `equals` on non-null elements.
- `Arrays.compare(T[], T[])` uses natural ordering `Comparable.compareTo`.
- `Arrays.mismatch(Object[], Object[])` finds the first differing element according to element equality.
- Overloads taking a `Comparator` use the `Comparator` to decide ordering or equivalence of elements.

Because a class's `equals` and `compareTo` are not required to be consistent with each other, `Arrays.compare(a, b) == 0` does not always mean `Arrays.equals(a, b)` returns true.

### Important Example with BigDecimal

`BigDecimal.equals` considers both value and scale. `BigDecimal.compareTo` compares numeric value and ignores scale differences:

~~~java
BigDecimal[] a = {new BigDecimal("1.0")};
BigDecimal[] b = {new BigDecimal("1.00")};

System.out.println(Arrays.equals(a, b));   // false
System.out.println(Arrays.compare(a, b));  // 0
System.out.println(Arrays.mismatch(a, b)); // 0
~~~

Both elements have the same numeric value, so `compare` returns 0. However, the differing scale causes `equals` to return false and `mismatch` to report a difference at index 0.

This is not a bug in `Arrays`. The two APIs are applying two different definitions of equivalence. When data needs to be compared by numeric value, pass the same `Comparator` to the overloads that support `Comparator`:

~~~java
Comparator<BigDecimal> numericOrder = BigDecimal::compareTo;

boolean sameNumerically = Arrays.equals(a, b, numericOrder);
int numericComparison = Arrays.compare(a, b, numericOrder);
int numericMismatch = Arrays.mismatch(a, b, numericOrder);
~~~

With this `Comparator`, the two arrays are considered equivalent by numeric value: `equals` returns true, `compare` returns 0, and `mismatch` returns -1.

A `Comparator` must have consistent, stable rules that match business semantics. If the `Comparator` does not establish a valid ordering or has side effects, sorting and comparison results can become unpredictable.

## 3. Using the Same Comparator to Check, Sort, and Find Differences

For object arrays, if business logic uses a custom ordering, use the same `Comparator` across related operations:

~~~java
Comparator<String> ignoreCase = String.CASE_INSENSITIVE_ORDER;

boolean same = Arrays.equals(first, second, ignoreCase);
int order = Arrays.compare(first, second, ignoreCase);
int mismatch = Arrays.mismatch(first, second, ignoreCase);
~~~

When the `Comparator` returns 0 for two corresponding elements:

- `equals(..., comparator)` considers that pair of elements equivalent.
- `compare(..., comparator)` considers that pair of elements to produce no ordering difference.
- `mismatch(..., comparator)` moves on to the next element.

If the `Comparator` ignores letter case, the two arrays `["Java"]` and `["java"]` are considered equal under the `Comparator`, even though `String.equals` returns false.

Do not mix rules within the same processing flow. For example, checking with a case-insensitive `Comparator` and then searching for mismatches with a non-`Comparator` overload may report a difference that the earlier check deemed insignificant.

## 4. Combining Range Overloads to Inspect and Diagnose a Region

Java 9 added overloads taking two slices using the half-open interval convention `[fromIndex, toIndex)`:

~~~java
Arrays.equals(a, fromA, toA, b, fromB, toB);
Arrays.compare(a, fromA, toA, b, fromB, toB);
Arrays.mismatch(a, fromA, toA, b, fromB, toB);
~~~

A data-region comparison workflow can be written as follows. This example also handles the case where the two slices have different lengths:

~~~java
int fromA = 2;
int toA = 6;
int fromB = 4;
int toB = 8;

int lengthA = toA - fromA;
int lengthB = toB - fromB;
boolean same = Arrays.equals(a, fromA, toA, b, fromB, toB);

if (same) {
    System.out.println("The two slices are equal");
} else {
    int mismatch = Arrays.mismatch(a, fromA, toA, b, fromB, toB);
    int commonLength = Math.min(lengthA, lengthB);

    if (mismatch < commonLength) {
        int absoluteA = fromA + mismatch;
        int absoluteB = fromB + mismatch;
        System.out.println(
            "Differ at a[" + absoluteA + "] and b[" + absoluteB + "]"
        );
    } else if (lengthA > lengthB) {
        System.out.println(
            "Slice A has remaining element at a[" + (fromA + mismatch) + "]"
        );
    } else {
        System.out.println(
            "Slice B has remaining element at b[" + (fromB + mismatch) + "]"
        );
    }
}
~~~

When using range overloads, `mismatch` returns a relative index counted from the start of the slice. To find the index in the original array, add the result to the corresponding `fromIndex`.

If the two slices share an identical common part but have different lengths, `mismatch` returns the length of the shorter slice. That value does not point to a differing element on both sides; it indicates the point where one slice ended earlier. Therefore, compare the lengths of both slices when interpreting `mismatch`.

### Using compare After mismatch

When two regions differ, `compare` tells you which region comes first in lexicographical order. `mismatch` tells you the first differing point:

~~~java
int order = Arrays.compare(a, fromA, toA, b, fromB, toB);
int mismatch = Arrays.mismatch(a, fromA, toA, b, fromB, toB);

if (order == 0) {
    System.out.println("The two regions are equivalent in comparison order");
} else {
    System.out.println(
        "Region A " + (order < 0 ? "comes before" : "comes after")
        + " region B; relative differing index=" + mismatch
    );
}
~~~

If you only need to determine whether they are equal, there is no need to call all three APIs. Call `mismatch` or `compare` additionally only when that result is actually needed for diagnostics or subsequent decisions.

## 5. Comparing Byte Data: Equality, Differing Position, and Unsigned Order

In binary data, a Java `byte` is signed, yet its content is often interpreted in the unsigned range 0 to 255. When you need to compare byte ordering that way, use `Arrays.compareUnsigned`.

Byte equality does not change under signed or unsigned interpretation: the same bit pattern is still the same byte. Therefore, you can use `Arrays.equals` or `Arrays.mismatch` to check equality and find the differing position; use `compareUnsigned` when unsigned ordering is needed.

~~~java
byte[] expected = {(byte) 0x10, (byte) 0xFF, 0x20};
byte[] actual = {(byte) 0x10, 0x01, 0x20};

boolean same = Arrays.equals(expected, actual);
int mismatch = Arrays.mismatch(expected, actual);
int unsignedOrder = Arrays.compareUnsigned(expected, actual);

System.out.println(same);             // false
System.out.println(mismatch);         // 1
System.out.println(unsignedOrder > 0); // true
~~~

At index 1, byte `0xFF` has an unsigned value of 255, which is greater than `0x01`. `compareUnsigned` reflects that order, while `mismatch` still points to the first position with a differing byte pattern.

For other primitive arrays, use `compare` if the data semantics are ordinary signed numbers. Choose `compareUnsigned` only when the data format specifies an unsigned interpretation.

## 6. Using compare to Sort Arrays

`Arrays.compare` can serve as a `Comparator` for arrays of the same element type. When sorting a list of arrays, lexicographical ordering compares the first element, then subsequent elements sequentially if the beginnings match:

~~~java
List<int[]> rows = new ArrayList<>();
rows.add(new int[] {2, 5});
rows.add(new int[] {1, 9});
rows.add(new int[] {1, 3});
rows.add(new int[] {1, 3, 0});

rows.sort(Arrays::compare);
~~~

After sorting, the order is:

1. `[1, 3]`
2. `[1, 3, 0]`
3. `[1, 9]`
4. `[2, 5]`

Two arrays sharing a common prefix are compared at their first differing element. If one array is a prefix of the other, the shorter array comes first.

For object arrays requiring custom rules, pass an explicit `Comparator`:

~~~java
Comparator<String[]> byCaseInsensitiveOrder =
    (left, right) -> Arrays.compare(
        left,
        right,
        String.CASE_INSENSITIVE_ORDER
    );

rowsOfNames.sort(byCaseInsensitiveOrder);
~~~

Do not use natural ordering when the element class does not implement `Comparable`. If the data type lacks a suitable natural ordering, provide a `Comparator`.

## 7. Null and Range Bounds

The APIs do not share the same null-handling contract:

- `Arrays.equals(null, null)` returns true.
- `Arrays.equals(null, nonNullArray)` returns false.
- `Arrays.compare` and `Arrays.mismatch` require non-null arrays; passing null throws `NullPointerException`.
- Range overloads also require valid arrays and ranges within array lengths.

For two slices, `fromIndex` is inclusive and `toIndex` is exclusive. If `fromIndex > toIndex`, the API throws `IllegalArgumentException`. If an index is negative or exceeds array length, the API throws an out-of-bounds index error.

If input data can be null, decide clearly whether null means "no array", "empty array", or invalid data. Do not automatically replace null with an empty array if business logic needs to distinguish the two states.

## 8. Runnable Java Example

The example below demonstrates the difference between equality and natural ordering of `BigDecimal`, then uses a unified `Comparator`, diagnoses a data slice, and compares unsigned bytes.

~~~java
import java.math.BigDecimal;
import java.util.Arrays;
import java.util.Comparator;

public class ArrayComparisonWorkflow {
    public static void main(String[] args) {
        BigDecimal[] first = {new BigDecimal("1.0"), new BigDecimal("2.00")};
        BigDecimal[] second = {new BigDecimal("1.00"), new BigDecimal("2.0")};

        System.out.println("natural equals=" + Arrays.equals(first, second));
        System.out.println("natural compare="
            + Arrays.compare(first, second));
        System.out.println("natural mismatch="
            + Arrays.mismatch(first, second));

        Comparator<BigDecimal> numeric = BigDecimal::compareTo;
        System.out.println("numeric equals="
            + Arrays.equals(first, second, numeric));
        System.out.println("numeric compare="
            + Arrays.compare(first, second, numeric));
        System.out.println("numeric mismatch="
            + Arrays.mismatch(first, second, numeric));

        int[] expected = {8, 10, 20, 30, 40, 9};
        int[] actual = {7, 10, 20, 99, 40, 6};
        int mismatch = Arrays.mismatch(
            expected, 1, 5,
            actual, 1, 5
        );
        int order = Arrays.compare(
            expected, 1, 5,
            actual, 1, 5
        );
        System.out.println("range mismatch=" + mismatch);
        System.out.println("range absolute index=" + (1 + mismatch));
        System.out.println("range first before second=" + (order < 0));

        byte[] high = {(byte) 0xFF};
        byte[] low = {0x01};
        System.out.println("unsigned mismatch="
            + Arrays.mismatch(high, low));
        System.out.println("unsigned first greater="
            + (Arrays.compareUnsigned(high, low) > 0));
    }
}
~~~

Compile and run with Java 17 or later:

~~~shell
javac --release 17 -Xlint:all ArrayComparisonWorkflow.java
java ArrayComparisonWorkflow
~~~

Exact stdout output:

~~~text
natural equals=false
natural compare=0
natural mismatch=0
numeric equals=true
numeric compare=0
numeric mismatch=-1
range mismatch=2
range absolute index=3
range first before second=true
unsigned mismatch=0
unsigned first greater=true
~~~

Explanation:

1. `BigDecimal` values have different scales, so `equals` returns false. Natural ordering uses `compareTo`, which treats the two numeric values as equivalent, so `compare` returns 0.
2. `mismatch` does not use natural `compareTo` in the non-`Comparator` overload; it detects a difference by `equals` at index 0.
3. When passing a `Comparator` that uses `compareTo`, `equals` with the `Comparator` returns true and `mismatch` returns -1.
4. Both integer slices start at index 1. The first differing element is at relative index 2, corresponding to absolute index 3.
5. With bytes, the bit patterns differ at index 0. `compareUnsigned` indicates 255 is greater than 1.

## 9. Choosing the Right Workflow

| Requirement | Workflow |
|---|---|
| Only check whether two arrays are equal | `Arrays.equals(a, b)` |
| Check and report differing position | `equals`, then `mismatch` if needed |
| Need both differing position and order | `mismatch` and `compare` with the same element rules |
| Compare two regions without creating subarrays | Use range overloads of all three APIs |
| Object arrays with custom equality rules | Pass the same `Comparator` to overloads supporting `Comparator` |
| Sort arrays in lexicographical order | Use `Arrays.compare` as a `Comparator` |
| Compare bytes in unsigned range | `Arrays.compareUnsigned`; use `equals`/`mismatch` for bit patterns |
| Need to compare nested array contents | `Arrays.deepEquals` and `Arrays.deepHashCode` |

## 10. Common Pitfalls

- **Assuming compare returning 0 always means equals is true:** this can be wrong when `compareTo` is inconsistent with `equals`, such as `BigDecimal` with different scales.
- **Using mismatch without a Comparator after equals with a Comparator:** the two steps may apply different equivalence rules and report results inconsistent with business intent.
- **Treating mismatch from a range overload as an absolute index:** the result is a relative offset; add `fromIndex` to get the position in the original array.
- **Treating mismatch equal to the shorter slice length as a differing element:** that case typically means one slice ended earlier while the common part was identical.
- **Relying on exact -1 or 1 values from compare:** check only whether the sign is negative, 0, or positive.
- **Using signed compare for unsigned byte data:** use `compareUnsigned` when ordering from 0 to 255 is required.
- **Calling equals, compare, and mismatch in every situation:** compute only what is needed for the result or error message.
- **Creating subarrays to compare a region:** range overloads can process two slices directly and avoid allocating copies.
- **Ignoring null and index contracts:** validate data and bounds before calling the API if they come from untrusted sources.

## 11. Official References

- [Arrays — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Arrays.html): contracts of `equals`, `compare`, `mismatch`, `compareUnsigned`, and overloads taking `Comparator`/ranges.
- [Comparator — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Comparator.html): rules for building custom orderings.
- [BigDecimal — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigDecimal.html): differences between `equals` and `compareTo`.
- [Comparable — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Comparable.html): contract of natural ordering and requirement for consistency with `equals`.