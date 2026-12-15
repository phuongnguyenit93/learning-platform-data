# Rules for null, NaN, +0.0, and -0.0 When Comparing Arrays

## 1. Why Distinguish Comparison Rules?

When comparing arrays in Java, the result depends on the chosen API and the data type inside the array. Three classes of behavior are commonly confused:

- **Array reference:** whether two variables point to the same array object.
- **Array contents:** whether corresponding elements are equal according to the element type's rules.
- **Floating-point values:** how `NaN`, `+0.0`, and `-0.0` are treated as equal.

`null` also appears in two different places: the array reference itself can be null, and a reference-type array such as `Double[]` can contain null elements. Primitive arrays such as `double[]` cannot contain null.

To compare accurately, choose appropriately among `Objects.equals`, `Objects.deepEquals`, `Arrays.equals`, `Arrays.deepEquals`, `Double.equals`, and `Double.compare`.

## 2. Null Rules: Array References and Array Elements

### Comparing Two Nullable References

`Objects.equals(a, b)` handles null first:

- Both references are null: returns `true`.
- Only one reference is null: returns `false`.
- Both are non-null: calls `a.equals(b)`.

For arrays, `equals` is inherited from `Object`, so it does not compare contents. Two distinct array objects remain unequal even if they contain the same elements.

```java
int[] first = {1, 2};
int[] second = {1, 2};

System.out.println(Objects.equals(null, null)); // true
System.out.println(Objects.equals(first, second)); // false
System.out.println(Objects.equals(first, first)); // true
```

If you want to compare contents, use `Arrays.equals` or `Objects.deepEquals` depending on array structure.

### Null at the Array Level with Arrays.equals

`Arrays.equals` overloads handle null array references by the same principle:

- Both arrays are null: `true`.
- One array is null, one is non-null: `false`.
- Both arrays are non-null: compares length and corresponding elements.

Example:

```java
double[] missingA = null;
double[] missingB = null;
double[] empty = {};

System.out.println(Arrays.equals(missingA, missingB)); // true
System.out.println(Arrays.equals(missingA, empty));    // false
```

A null array is different from an empty array. An empty array is an object with length 0; null points to no array object.

### Null Inside Reference-Type Arrays

`Double[]` can contain null because each element is a reference. When using `Arrays.equals` on two `Double[]` arrays, two null elements at the same position are considered equal; one null element and one non-null element are not equal.

```java
Double[] first = {null, 1.0};
Double[] second = {null, 1.0};

System.out.println(Arrays.equals(first, second)); // true
```

Conversely, `double[]` holds primitive numeric values and cannot contain null. If data has a "no number" state, choose an appropriate representation such as `Double[]`, a custom domain type, or a clearly defined sentinel value.

## 3. Objects.equals Does Not Compare Array Contents

`Objects.equals` is a null-safe comparison utility for objects. It does not automatically turn an array comparison into a content comparison.

```java
String[] left = {"Java", "9"};
String[] right = {"Java", "9"};

System.out.println(Objects.equals(left, right)); // false
System.out.println(Objects.equals(left, left));  // true
```

The first result is false because `left` and `right` are two different array objects. To compare single-dimensional contents, use `Arrays.equals(left, right)`. For nested arrays, consider `Arrays.deepEquals` or `Objects.deepEquals`.

## 4. How Do Arrays.equals and deepEquals Differ?

### Arrays.equals: Single-Level Comparison

`Arrays.equals` has overloads for primitive arrays and object arrays. It checks length and then compares elements at matching positions.

For primitive arrays such as `int[]` or `double[]`, the comparison uses the rules for that element type. For `Object[]`, elements are compared using `equals`. Therefore, if an element is itself an array, comparison at this level still only checks the subarray's reference.

```java
Object[] first = {new int[] {1, 2}};
Object[] second = {new int[] {1, 2}};

System.out.println(Arrays.equals(first, second)); // false
```

The elements here are two separate `int[]` objects; the subarray's `equals` does not compare contents.

### Arrays.deepEquals: Recursive Comparison of Nested Arrays

`Arrays.deepEquals(Object[] a, Object[] b)` compares contents recursively. When encountering an element that is an array, it continues comparing the subarray's contents; it also handles primitive arrays nested inside object arrays.

```java
Object[] first = {new int[] {1, 2}};
Object[] second = {new int[] {1, 2}};

System.out.println(Arrays.deepEquals(first, second)); // true
```

Note that the signature of `Arrays.deepEquals` takes `Object[]` at the outermost level. For a single-level primitive array such as `double[]`, use the `Arrays.equals(double[], double[])` overload. If you want a general API taking two `Object`s that also handles top-level primitive arrays, you can use `Objects.deepEquals(a, b)`.

### Objects.deepEquals: Deep Comparison Across Two Objects

`Objects.deepEquals(a, b)` handles null and compares deeply when both arguments are arrays. For non-array objects, it operates according to `equals` rules. Thus, this method is useful when the reference type at compile time is `Object` and the actual runtime value may be an array.

```java
Object left = new double[] {1.0, 2.0};
Object right = new double[] {1.0, 2.0};

System.out.println(Objects.equals(left, right));     // false
System.out.println(Objects.deepEquals(left, right)); // true
```

For two one-dimensional arrays of the same type, `Objects.deepEquals` can produce results matching the `Arrays.equals` overload. For nested structures, use deep comparison to compare inner levels.

## 5. Rules of NaN and Signed Zero in Floating-Point Comparisons

Java uses IEEE 754 floating-point types. This leads to two special cases:

- `NaN` (Not-a-Number) represents an undefined numeric result such as `0.0 / 0.0`. Under primitive numeric comparison, NaN is not equal to any value, including itself.
- `+0.0` and `-0.0` have the same numeric value under the `==` operator, but have different bit representations and can produce different results in certain operations.

Basic rules:

```java
double value = Double.NaN;

System.out.println(value == value); // false
System.out.println(+0.0d == -0.0d); // true
```

Do not use the `==` operator alone to check for NaN. Use `Double.isNaN(value)` or `Float.isNaN` with the appropriate primitive value.

## 6. Double.equals and Double.compare

When floating-point numbers are boxed in `Double`, comparison rules change compared to the `==` operator.

### Double.equals

`Double.equals` uses canonicalized bit representation via `Double.doubleToLongBits`:

- All NaN values are canonicalized to the same representation and are considered equal.
- `+0.0` and `-0.0` have different bit representations and are therefore not equal.

```java
Double nanA = Double.NaN;
Double nanB = Double.longBitsToDouble(0x7ff8000000000001L);

System.out.println(nanA.equals(nanB)); // true
System.out.println(Double.valueOf(+0.0d).equals(-0.0d)); // false
```

This also affects comparing elements in `Double[]` using `Arrays.equals`, because object elements are compared with `equals`.

### Double.compare

`Double.compare(a, b)` provides a total ordering for two double values:

- NaNs are considered equal when compared.
- NaN is ordered greater than positive infinity.
- `-0.0` is ordered less than `+0.0`.
- For ordinary values, negative, 0, or positive results indicate the corresponding order.

Example:

```java
System.out.println(Double.compare(Double.NaN, Double.NaN)); // 0
System.out.println(Double.compare(+0.0d, -0.0d));            // 1
System.out.println(Double.compare(-0.0d, +0.0d));            // -1
```

This rule is useful when sorting or building a comparator. Do not confuse `Double.compare(a, b) == 0` with the `a == b` operator; the two can differ for NaN and signed zero.

## 7. Arrays.equals with double[] and Double[]

For `double[]`, `Arrays.equals` uses rules equivalent to comparing the canonicalized bit representation of each double value:

- Two NaN elements are considered equal, even if their original NaN bit payloads differ.
- `+0.0` and `-0.0` are considered different.

For `Double[]`, `Arrays.equals` compares each element using `Double.equals`:

- Two null elements at the same position are considered equal.
- Two NaN elements are considered equal.
- `+0.0` and `-0.0` are considered different.

`Arrays.deepEquals` also applies the appropriate rules to primitive arrays nested inside object arrays. Therefore, deep comparison does not turn signed zeros into the same value; it still follows the comparison rules of the element type.

## 8. Runnable Example: null, NaN, and Signed Zero

The following program tests array-level null, object arrays, primitive arrays, deep comparison, NaNs with different payloads, and both forms of signed zero.

```java
import java.util.Arrays;
import java.util.Objects;

public class ArrayNullNanRulesDemo {
    public static void main(String[] args) {
        double nanA =
                Double.longBitsToDouble(0x7ff8000000000001L);
        double nanB =
                Double.longBitsToDouble(0x7ff8000000000002L);
        double[] positiveZero = {+0.0d};
        double[] negativeZero = {-0.0d};
        double[] firstNaN = {nanA};
        double[] secondNaN = {nanB};

        System.out.println("Objects.equals null/null = "
                + Objects.equals(null, null));
        System.out.println("Objects.deepEquals null/null = "
                + Objects.deepEquals(null, null));
        System.out.println("Arrays.equals null/null = "
                + Arrays.equals((double[]) null, (double[]) null));
        System.out.println("Arrays.equals null/empty = "
                + Arrays.equals((double[]) null, new double[0]));
        System.out.println("Objects.equals distinct arrays = "
                + Objects.equals(positiveZero, new double[] {+0.0d}));
        System.out.println("Objects.deepEquals arrays = "
                + Objects.deepEquals(positiveZero, new double[] {+0.0d}));
        System.out.println("Arrays.equals +0/-0 = "
                + Arrays.equals(positiveZero, negativeZero));
        System.out.println("Arrays.equals NaN payloads = "
                + Arrays.equals(firstNaN, secondNaN));

        Double[] boxedNullsA = {null, nanA};
        Double[] boxedNullsB = {null, nanB};
        System.out.println("Double[] null and NaN elements = "
                + Arrays.equals(boxedNullsA, boxedNullsB));
        System.out.println("Double[] +0/-0 = "
                + Arrays.equals(
                        new Double[] {+0.0d},
                        new Double[] {-0.0d}));

        System.out.println("primitive NaN == NaN = " + (nanA == nanA));
        System.out.println("primitive +0 == -0 = " + (+0.0d == -0.0d));
        System.out.println("Double NaN equals = "
                + Double.valueOf(nanA).equals(Double.valueOf(nanB)));
        System.out.println("Double +0 equals -0 = "
                + Double.valueOf(+0.0d).equals(Double.valueOf(-0.0d)));
        System.out.println("Double.compare NaN payloads = "
                + Double.compare(nanA, nanB));
        System.out.println("Double.compare +0/-0 = "
                + Double.compare(+0.0d, -0.0d));

        Object[] nestedA = {new double[] {nanA, +0.0d}};
        Object[] nestedB = {new double[] {nanB, +0.0d}};
        Object[] nestedZero = {new double[] {nanB, -0.0d}};
        System.out.println("Arrays.deepEquals nested NaN = "
                + Arrays.deepEquals(nestedA, nestedB));
        System.out.println("Arrays.deepEquals nested signed zero = "
                + Arrays.deepEquals(nestedA, nestedZero));
        System.out.println("Double bits canonicalize NaN = "
                + (Double.doubleToLongBits(nanA)
                        == Double.doubleToLongBits(nanB)));
        System.out.println("Raw bits preserve NaN payload = "
                + (Double.doubleToRawLongBits(nanA)
                        != Double.doubleToRawLongBits(nanB)));
    }
}
```

Save the source code in `ArrayNullNanRulesDemo.java`, then compile and run with Java 17 or later:

```bash
javac --release 17 -Xlint:all ArrayNullNanRulesDemo.java
java ArrayNullNanRulesDemo
```

Output:

```text
Objects.equals null/null = true
Objects.deepEquals null/null = true
Arrays.equals null/null = true
Arrays.equals null/empty = false
Objects.equals distinct arrays = false
Objects.deepEquals arrays = true
Arrays.equals +0/-0 = false
Arrays.equals NaN payloads = true
Double[] null and NaN elements = true
Double[] +0/-0 = false
primitive NaN == NaN = false
primitive +0 == -0 = true
Double NaN equals = true
Double +0 equals -0 = false
Double.compare NaN payloads = 0
Double.compare +0/-0 = 1
Arrays.deepEquals nested NaN = true
Arrays.deepEquals nested signed zero = false
Double bits canonicalize NaN = true
Raw bits preserve NaN payload = true
```

The example was compiled with `javac --release 17 -Xlint:all` and the run output matches line by line. The two NaN values in the example have different bit payloads; `doubleToLongBits` canonicalizes them, while `doubleToRawLongBits` preserves the original payload.

## 9. When Exact Bit Comparison Is Needed

Comparing numeric values and comparing bit representations are two different requirements.

- `Double.doubleToLongBits(value)` canonicalizes all NaNs to a single canonical NaN representation.
- `Double.doubleToRawLongBits(value)` preserves NaN bits, including the payload.
- `Double.isNaN(value)` checks whether a value is NaN.
- `Double.isInfinite(value)` checks for infinity.
- `Double.isFinite(value)` checks for a finite value.

If the goal is comparing numeric content under Java's contracts, use `Arrays.equals`, `Double.equals`, or `Double.compare` as required. Use raw bits only when the application genuinely needs to distinguish NaN payloads or inspect binary formats.

Do not arbitrarily replace exact comparisons with an ad-hoc error threshold. If the problem requires approximate comparison, define the tolerance according to units, scale, value domain, and explicit handling for NaN/infinity.

## 10. Choosing the Right API for the Purpose

| Purpose | API |
|---|---|
| Compare two nullable objects using `equals` | `Objects.equals(a, b)` |
| Deeply compare two objects that may be arrays | `Objects.deepEquals(a, b)` |
| Compare single-level array contents | `Arrays.equals(a, b)` |
| Recursively compare nested arrays | `Arrays.deepEquals(a, b)` |
| Compare two Double values per wrapper contract | `Double.equals` |
| Establish a total ordering for double values | `Double.compare(a, b)` |
| Check for NaN | `Double.isNaN(value)` |
| Compare canonicalized NaN bits | `Double.doubleToLongBits(value)` |
| Preserve NaN bit payload | `Double.doubleToRawLongBits(value)` |

## 11. Review Checklist

1. Can arguments be null at the array level?
2. Do you need to compare references or array contents?
3. Does the array contain nested arrays or inner primitive arrays?
4. Are the elements primitives or wrappers such as `Double`?
5. Could the data contain NaN or both `+0.0` and `-0.0`?
6. Is the requirement to compare by numeric value, by `equals`, by `compare` ordering, or by raw bits?
7. If using arrays as keys or components of data structures, do the `equals` and `hashCode` logic follow the same rules?

Comparison results are meaningful only when the chosen API matches the data contract. For arrays, separate null, identity, and contents; for floating-point numbers, explicitly define how NaN and signed zero are handled before comparing.