# Lexicographical Comparison with Arrays.compare

Since Java 9, the `java.util.Arrays` class provides `Arrays.compare(...)` to compare two arrays in lexicographical order. The method treats each array as an ordered sequence of elements: comparing from start to finish, stopping at the first differing position, or using length to decide when one array is a prefix of the other.

`Arrays.compare` is useful when you need to sort or compare sequences of values, composite keys, array-represented versions, or binary data already represented as elements. The method does not sort and does not modify either array; it only returns the comparison result.

## 1. Lexicographical Comparison Rules

For two arrays `a` and `b` with the same element type, the rules are applied in order:

1. Compare `a[0]` with `b[0]`.
2. If the two elements are equal according to the data type's comparison rules, move to the next position.
3. At the first differing position, the comparison result of those two elements determines the order of both arrays.
4. If all elements in the common part are equal, the shorter array comes before the longer array.
5. If both arrays have the same length and every pair of elements is equal according to the comparison rules, the result is 0.

Example:

```java
int[] a = {2, 4, 7};
int[] b = {2, 5, 1};

int result = Arrays.compare(a, b);
```

Both arrays have 2 as their first element. At the next position, 4 is less than 5, so `a` comes before `b`. Elements 7 and 1 no longer have any effect because the order was determined at the first differing position.

Some edge cases:

| First array | Second array | Result |
|---|---|---|
| `[1, 3, 5]` | `[1, 4, 0]` | First array is less because 3 is less than 4 |
| `[2, 4]` | `[2, 4, 0]` | First array is less because it is a shorter prefix |
| `[2, 4, 0]` | `[2, 4]` | First array is greater because it is longer after an equal common part |
| `[7, 8]` | `[7, 8]` | Equal, result is 0 |
| `[]` | `[1]` | Empty array is less than an array with one element |
| `[]` | `[]` | Equal, result is 0 |

This is an element-order comparison, not a length-first comparison. A longer array can still come before a shorter array if its first differing element is smaller.

## 2. Return Value

`Arrays.compare` returns an integer:

- Negative number: the first array is less than the second array.
- 0: the two arrays are equal according to the comparison rules being used.
- Positive number: the first array is greater than the second array.

Rely only on the sign of the result. Do not assume the method always returns exactly `-1` or `1`. A clear way to write it is usually:

```java
int result = Arrays.compare(first, second);

if (result < 0) {
    System.out.println("first comes before second");
} else if (result > 0) {
    System.out.println("first comes after second");
} else {
    System.out.println("Both arrays are equal according to comparison order");
}
```

`Arrays.compare(a, b) == 0` is also not necessarily equivalent to `Arrays.equals(a, b)` in every case. For object arrays, a comparator can treat two different objects as equal in order if the comparator returns 0. `Arrays.equals` checks equality using element `equals`; `Arrays.compare` checks ordering.

## 3. Commonly Used Overloads

`Arrays.compare` has overloads for primitive arrays and object arrays:

| Array type | Invocation |
|---|---|
| Primitive | `Arrays.compare(int[] a, int[] b)` |
| Other primitives | `Arrays.compare(byte[] a, byte[] b)`, `Arrays.compare(long[] a, long[] b)`, `Arrays.compare(double[] a, double[] b)`, and the remaining primitive types |
| Objects with natural ordering | `Arrays.compare(T[] a, T[] b)` where `T` implements `Comparable` |
| Objects with custom rules | `Arrays.compare(T[] a, T[] b, Comparator<? super T> cmp)` |
| A slice of two arrays | Overloads taking start and end indices for each array |

The range-comparison overloads use the half-open interval `[fromIndex, toIndex)`: including elements starting from the start index and excluding the end index. Example:

```java
int[] full = {99, 2, 4, 99};
int[] pair = {2, 4};

int result = Arrays.compare(full, 1, 3, pair, 0, 2);
// Compares [2, 4] with [2, 4], result is 0.
```

Indices and ranges must be valid for their respective arrays. Validate bounds when computing indices dynamically from external data.

## 4. Comparing Object Arrays and Using Comparator

For object arrays, overloads without a comparator use the natural ordering of the elements. The element type must implement `Comparable`:

```java
String[] first = {"An", "Binh"};
String[] second = {"An", "Chi"};

int result = Arrays.compare(first, second);
```

`String` implements `Comparable<String>`, so Java can compare the elements according to natural string ordering.

If a different rule is needed, pass a `Comparator`:

```java
String[] lower = {"An", "binh"};
String[] upper = {"An", "Binh"};

int natural = Arrays.compare(lower, upper);
int ignoreCase = Arrays.compare(
        lower,
        upper,
        String.CASE_INSENSITIVE_ORDER
);
```

In natural ordering, lowercase and uppercase letters have different positions according to `String` character order. A case-insensitive comparator can treat the two corresponding elements as equal.

A comparator should define a consistent and transitive ordering. If the comparator returns 0 for two different objects, `Arrays.compare` considers them equal in order at that position; this does not assert that the two objects share the same reference or that `equals` returns true.

For object arrays containing `null` elements, behavior depends on the overload and comparator. Natural ordering does not automatically define an order for `null`; if the data may contain nulls, use a comparator with an explicit null policy, such as `Comparator.nullsFirst(...)` or `Comparator.nullsLast(...)`. Both array references passed in must themselves be non-null.

## 5. Distinguishing Signed and Unsigned Comparison

For signed integer types such as `byte`, `short`, `int`, and `long`, `Arrays.compare` uses signed numeric order. Java interprets the highest bit as the sign bit.

When you need to compare values under an unsigned interpretation, Java 9 also provides `Arrays.compareUnsigned` for `byte[]`, `short[]`, `int[]`, and `long[]` arrays.

Example with bytes:

```java
byte[] highBit = {(byte) 0xFF};
byte[] lowValue = {(byte) 0x01};

System.out.println(Arrays.compare(highBit, lowValue) < 0);
System.out.println(Arrays.compareUnsigned(highBit, lowValue) > 0);
```

Output:

```text
true
true
```

Explanation:

- `(byte) 0xFF` has a signed value of -1. In signed order, -1 is less than 1.
- In unsigned comparison, the same bit pattern `0xFF` is interpreted as 255. Therefore, 255 is greater than 1.
- `compareUnsigned` does not modify bits or convert the source arrays. It only changes how values are interpreted during comparison.

Use unsigned comparison when elements represent binary fields, data bytes, or unsigned integers in protocols or storage formats. For standard Java arithmetic data, signed `Arrays.compare` is usually the appropriate choice.

## 6. Notes on float and double

When comparing `float[]` or `double[]`, element ordering follows the rules of `Float.compare` or `Double.compare`:

- `NaN` is ordered after all normal numeric values, including positive infinity.
- NaN values are considered equal under this comparison.
- `-0.0` is less than `+0.0`.

The last point differs from the mathematical comparison `-0.0 == +0.0` in Java, which evaluates to true. If the ordering of floating-point data matters, remember that `Arrays.compare` uses the total ordering rules of the corresponding wrapper class, not just the `<` and `>` operators.

## 7. Runnable Java Example

The following example demonstrates lexicographical order, prefixes, equal arrays, signed/unsigned comparison, comparators, and signed zero.

```java
import java.util.Arrays;

public class Main {
    public static void main(String[] args) {
        int[] first = {2, 4, 7};
        int[] second = {2, 5, 1};

        System.out.println("first < second: "
                + (Arrays.compare(first, second) < 0));

        System.out.println("shorter prefix < longer: "
                + (Arrays.compare(new int[]{2, 4}, new int[]{2, 4, 0}) < 0));

        System.out.println("equal contents: "
                + (Arrays.compare(new int[]{2, 4}, new int[]{2, 4}) == 0));

        byte[] highBit = {(byte) 0xFF};
        byte[] lowValue = {(byte) 0x01};

        System.out.println("signed byte order: "
                + (Arrays.compare(highBit, lowValue) < 0));
        System.out.println("unsigned byte order: "
                + (Arrays.compareUnsigned(highBit, lowValue) > 0));

        String[] lower = {"An", "binh"};
        String[] upper = {"An", "Binh"};

        System.out.println("natural String order: "
                + (Arrays.compare(lower, upper) > 0));
        System.out.println("case-insensitive order equal: "
                + (Arrays.compare(lower, upper, String.CASE_INSENSITIVE_ORDER) == 0));

        double[] floatingA = {-0.0, Double.NaN};
        double[] floatingB = {+0.0, Double.NaN};

        System.out.println("negative zero < positive zero: "
                + (Arrays.compare(floatingA, floatingB) < 0));
    }
}
```

Save the code to `Main.java` and run with JDK 17 or later:

```bash
javac --release 17 Main.java
java Main
```

Stdout output:

```text
first < second: true
shorter prefix < longer: true
equal contents: true
signed byte order: true
unsigned byte order: true
natural String order: true
case-insensitive order equal: true
negative zero < positive zero: true
```

Each output line reflects a specific rule:

1. Array `first` is less than `second` because 4 is less than 5 at the first differing position.
2. Array `[2, 4]` is less than `[2, 4, 0]` because it is a shorter prefix.
3. Two arrays with the same elements in the same order return 0.
4. Byte `0xFF` is less than `0x01` in signed order but greater in unsigned order.
5. Natural String ordering is case-sensitive; the case-insensitive comparator yields 0.
6. `-0.0` is ordered before `+0.0` under `Double.compare` ordering.

## 8. How Does Arrays.compare Differ from equals and sort?

| API | Purpose | Modifies source arrays? |
|---|---|---|
| `Arrays.compare(a, b)` | Determines lexicographical order between two arrays | No |
| `Arrays.compareUnsigned(a, b)` | Compares in unsigned order for supported types | No |
| `Arrays.equals(a, b)` | Checks whether two arrays have the same length and equal corresponding elements | No |
| `Arrays.sort(a)` | Sorts elements within a single array | Yes |

`Arrays.equals` returns a boolean and is suitable when you only need to check equality. `Arrays.compare` returns an ordering sign, making it suitable when you need to sort multiple arrays or decide which array comes first.

`Arrays.sort` sorts an array in place. It does not replace `Arrays.compare`: if you only want to compare two sequences in their current order, do not sort them first because doing so changes the positional meaning of the elements.

## 9. Practical Applications

**Sorting sequences of numbers**

You can use `Arrays.compare` as a comparator when sorting a list of arrays:

```java
List<int[]> sequences = new ArrayList<>();
sequences.add(new int[]{2, 4});
sequences.add(new int[]{1, 9});
sequences.add(new int[]{2, 3, 8});

sequences.sort(Arrays::compare);
```

The sequences are sorted in lexicographical order. This snippet requires importing `java.util.ArrayList` and `java.util.List`.

**Comparing composite keys**

A multi-field key can be represented as an array or an object with a comparator. Lexicographical comparison lets the first differing field determine the order; later fields are used only when earlier fields are equal. In business applications, choose data types that accurately represent the value domain and avoid forcing heterogeneous fields into a single array just to use the API.

**Comparing binary data**

`Arrays.compareUnsigned` is suitable when each element is a bit-pattern unit that must be interpreted as an unsigned value. This is useful when comparing byte slices or integers decoded from protocols. Determine byte order (endianness) beforehand when converting multiple bytes into integers; `compareUnsigned` does not decode byte order for you.

## 10. Common Pitfalls

- **Comparing length only:** lexicographical order compares elements first and considers length only when the common part is equal.
- **Assuming the result is only -1, 0, or 1:** rely only on negative, zero, or positive.
- **Using compare when only an equality check is needed:** `Arrays.equals` expresses intent more clearly.
- **Confusing signed and unsigned:** `byte` in Java is signed; use `compareUnsigned` if bit patterns must be interpreted as unsigned values.
- **Forgetting a comparator for objects:** object arrays require natural ordering or a comparator; the comparator must suit the data and null policy.
- **Directly comparing two different array types:** there is no universal overload for every pair of primitive types; convert the data or write an intentional comparator.
- **Assuming the method sorts the array:** `Arrays.compare` does not alter the original order of either array.
- **Ignoring NaN and signed zero:** float/double ordering follows `Float.compare` and `Double.compare`.

## 11. Usage Checklist

- Do both arrays have the same element type, or is conversion needed first?
- Is signed or unsigned ordering required?
- For objects, does natural ordering fit the business logic, or is a `Comparator` needed?
- Are there null elements, or does the comparator need a null-handling rule?
- Are you comparing the entire arrays or only a range `[fromIndex, toIndex)`?
- Does the code check only the sign of the result rather than relying on a specific integer value?
- Could float/double data contain NaN or both forms of zero?

`Arrays.compare` has been the standard API since Java 9 for comparing two arrays in lexicographical order. Understanding the first differing element rule, prefix cases, signed/unsigned ordering, and object comparators helps you choose the right overload and avoid confusing comparison, equality checking, and sorting.
