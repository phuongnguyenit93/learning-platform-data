# Comparing Single-Dimensional vs. Nested Arrays

## 1. Why does comparing two arrays easily give surprising results?

In Java, arrays are objects, yet **arrays do not override `equals()` and `hashCode()` to compare contents**. Therefore, two different arrays containing identical elements are still not equal when calling `equals()` directly.

Java provides the utility class `java.util.Arrays` to compare, compute hash codes, and represent array contents. You need to choose the right method:

- `Arrays.equals(...)` compares contents at **one level**.
- `Arrays.deepEquals(...)` recursively compares contents of **nested arrays**.
- `Arrays.hashCode(...)` and `Arrays.deepHashCode(...)` must be chosen to match the comparison method.
- `Arrays.toString(...)` and `Arrays.deepToString(...)` serve the two corresponding display levels.

These APIs remain relevant in modern Java. They are especially important when using arrays as data in value objects, keys in `HashMap`, test data, or matrix structures.

After this lesson, you will be able to:

- Distinguish reference comparison from content comparison.
- Choose the right `Arrays.equals` overload for primitive arrays and object arrays.
- Explain why `Arrays.equals` on a two-dimensional array is still a shallow comparison.
- Use `Arrays.deepEquals` for nested arrays, including primitive arrays located inside.
- Maintain the `equals()`/`hashCode()` contract when a class contains arrays.
- Choose `toString`, `deepToString`, `mismatch`, or `compare` for the right purpose.

## 2. Default array equals() is reference comparison

Arrays do not have their own `equals()` implementation to compare element by element. When calling `a.equals(b)`, the method inherited from `Object` is used; two arrays are equal only if they are **the same object**.

```java
int[] first = {1, 2, 3};
int[] second = {1, 2, 3};
int[] sameReference = first;

System.out.println(first == second);             // false
System.out.println(first.equals(second));        // false
System.out.println(first == sameReference);      // true
System.out.println(first.equals(sameReference)); // true
```

Both `==` and `equals()` here check whether two variables reference the same array. They do not compare the numbers `1`, `2`, `3` in sequence.

`Objects.equals(first, second)` does not solve this either: that method calls the object's `equals()` when both references are non-`null`; for arrays, the result is still reference comparison.

To compare contents, you must use the appropriate API in `Arrays`.

## 3. One-dimensional arrays: use Arrays.equals

### 3.1. Primitive arrays

`Arrays.equals` has overloads for each primitive array type such as `byte[]`, `short[]`, `int[]`, `long[]`, `char[]`, `float[]`, `double[]`, and `boolean[]`.

```java
import java.util.Arrays;

int[] left = {10, 20, 30};
int[] right = {10, 20, 30};
int[] different = {10, 20, 31};

System.out.println(Arrays.equals(left, right));     // true
System.out.println(Arrays.equals(left, different)); // false
```

The method compares lengths and values at each position. Two arrays with the same contents in the same order are equal; if even one position differs or the lengths differ, the result is `false`.

There is no need to write a manual loop for normal cases. `Arrays.equals` expresses intent directly and avoids missing edge cases.

### 3.2. Object arrays

For `Object[]`, `Arrays.equals` compares each pair of elements using `Objects.equals` semantics:

```java
import java.util.Arrays;

String[] first = {"Java", "Collections"};
String[] second = {"Java", "Collections"};
String[] third = {"Java", "Concurrency"};

System.out.println(Arrays.equals(first, second)); // true
System.out.println(Arrays.equals(first, third));  // false
```

For non-array elements, the result depends on the element's own `equals()`. For example, `String` defines `equals()` by content, so two strings with the same characters are considered equal.

If an array holds domain objects, ensure those classes have an `equals()` contract matching the application's concept of equality. `Arrays.equals` cannot infer on its own that two objects sharing a few fields are equal.

### 3.3. When an element is an array

This is the easiest place to get confused. If an object array contains another array, `Arrays.equals` still compares only **one level**:

```java
int[] row1 = {1, 2};
int[] row2 = {1, 2};

int[][] matrixA = {row1};
int[][] matrixB = {row2};

System.out.println(Arrays.equals(matrixA, matrixB)); // false
```

`int[][]` is an array of `int[]` references. When calling the `Arrays.equals(Object[], Object[])` overload, the two elements at index 0 are compared with `Objects.equals(row1, row2)`. Because `row1` and `row2` are two distinct array objects, they are not equal under default `equals()`.

**Conclusion:** `Arrays.equals` is right for one-dimensional arrays whose elements are values or objects that define appropriate `equals()`. It does not automatically descend into arrays contained inside.

## 4. Nested arrays: use Arrays.deepEquals

`Arrays.deepEquals(Object[] a1, Object[] a2)` compares contents **recursively**. When encountering an element that is also an array, it continues comparing the contents of the subarray; if the element is not an array, it uses that element's `equals()`.

```java
import java.util.Arrays;

int[][] matrixA = {
    {1, 2},
    {3, 4}
};

int[][] matrixB = {
    {1, 2},
    {3, 4}
};

int[][] matrixC = {
    {1, 2},
    {3, 5}
};

System.out.println(Arrays.deepEquals(matrixA, matrixB)); // true
System.out.println(Arrays.deepEquals(matrixA, matrixC)); // false
```

`matrixA` and `matrixB` are two different outer array objects, and each row is also a different array. `deepEquals` descends into each row and compares the primitive values inside, returning `true`.

### 4.1. Multidimensional arrays with primitive elements still work with deepEquals

An important point: `int[]` is a one-dimensional primitive array and cannot be passed directly to `deepEquals`, because the method signature takes `Object[]`. However, `int[][]` is an `Object[]`: each of its elements is an `int[]` object.

```java
int[] oneDimensionalA = {1, 2};
int[] oneDimensionalB = {1, 2};

// Arrays.deepEquals(oneDimensionalA, oneDimensionalB);
// Không biên dịch: int[] không phải Object[].

System.out.println(Arrays.equals(
        oneDimensionalA, oneDimensionalB)); // true

int[][] twoDimensionalA = {{1, 2}};
int[][] twoDimensionalB = {{1, 2}};

System.out.println(Arrays.deepEquals(
        twoDimensionalA, twoDimensionalB)); // true
```

Method selection rules:

| Data type | Appropriate content comparison |
| --- | --- |
| `int[]`, `double[]`, `boolean[]`... | `Arrays.equals(a, b)` |
| `String[]`, `Integer[]`, single-level `Object[]` | `Arrays.equals(a, b)` |
| `int[][]`, `String[][]`, `Object[][]` | `Arrays.deepEquals(a, b)` |
| `Object[]` containing subarrays, including primitive arrays | `Arrays.deepEquals(a, b)` |

### 4.2. Nested arrays with different depths

`deepEquals` compares structure at each position, not just the total element count:

```java
Object[] first = {
    new int[] {1, 2},
    new Object[] {"A", new long[] {3L, 4L}}
};

Object[] second = {
    new int[] {1, 2},
    new Object[] {"A", new long[] {3L, 4L}}
};

Object[] differentShape = {
    new int[] {1, 2},
    new Object[] {"A", new int[] {3, 4}}
};

System.out.println(Arrays.deepEquals(first, second)); // true
System.out.println(Arrays.deepEquals(first, differentShape)); // false
```

At the deepest position, `long[]` and `int[]` are two different primitive array types; `deepEquals` does not treat them as having the same contents just because the numbers look similar.

### 4.3. Non-array elements still use equals

Recursion only continues when an element is an array. For elements that are regular objects, `deepEquals` still relies on `equals()`:

```java
record UserId(String value) {}

Object[] a = {new UserId("u-10"), new int[] {1, 2}};
Object[] b = {new UserId("u-10"), new int[] {1, 2}};

System.out.println(Arrays.deepEquals(a, b)); // true
```

The example uses `record` (Java 16+); `record` generates `equals()` and `hashCode()` based on record components. For a regular class, you need to define both methods yourself if value-based comparison is desired.

## 5. Null and edge cases

`Arrays` comparison methods have clear rules when arguments are `null`:

| Arguments | Result |
| --- | --- |
| Both arrays `null` | `true` |
| One array `null`, one array non-`null` | `false` |
| Both empty arrays of the same kind | `true` |
| Two arrays of different lengths | `false` |
| At least one pair of unequal elements | `false` |

Example:

```java
int[] noValuesA = {};
int[] noValuesB = {};

System.out.println(Arrays.equals((int[]) null, (int[]) null)); // true
System.out.println(Arrays.equals(null, noValuesA)); // false
System.out.println(Arrays.equals(noValuesA, noValuesB)); // true

String[][] emptyA = {};
String[][] emptyB = {};
System.out.println(Arrays.deepEquals(emptyA, emptyB)); // true
```

`null` here is the **array reference**. An array may be non-`null` yet contain `null` elements; such elements are compared using `Objects.equals` rules and are handled safely:

```java
String[] a = {"Java", null};
String[] b = {"Java", null};
String[] c = {"Java", "null"};

System.out.println(Arrays.equals(a, b)); // true
System.out.println(Arrays.equals(a, c)); // false
```

For nested arrays, a child row can be `null`; `deepEquals` also treats two `null` rows as equal and a `null` row with a non-`null` row as unequal.

## 6. Hash code: must stay synchronized with comparison

If an array is used inside a class with `equals()`, that class must also define a compatible `hashCode()`:

> If two objects are equal according to `equals()`, they must have the same `hashCode()`.

Therefore:

- If using `Arrays.equals` for one-level contents, use `Arrays.hashCode`.
- If using `Arrays.deepEquals` for nested contents, use `Arrays.deepHashCode`.

One-dimensional array example:

```java
import java.util.Arrays;

int[] a = {1, 2, 3};
int[] b = {1, 2, 3};

System.out.println(Arrays.equals(a, b)); // true
System.out.println(Arrays.hashCode(a) == Arrays.hashCode(b)); // true
```

Nested array example:

```java
int[][] a = {{1, 2}, {3, 4}};
int[][] b = {{1, 2}, {3, 4}};

System.out.println(Arrays.deepEquals(a, b)); // true
System.out.println(
        Arrays.deepHashCode(a) == Arrays.deepHashCode(b)); // true
```

If you use `Arrays.deepEquals` yet use `Arrays.hashCode` for nested arrays, two objects can be equal while their hash codes are not computed over the same structure. This breaks the contract of `HashMap` and `HashSet`.

### 6.1. Value object containing a two-dimensional array

Example of a class representing an integer matrix:

```java
import java.util.Arrays;
import java.util.Objects;

final class MatrixKey {
    private final int[][] values;

    MatrixKey(int[][] source) {
        Objects.requireNonNull(source, "source");
        this.values = new int[source.length][];

        // Sao chép cả mảng ngoài và từng hàng để tránh chia sẻ hàng con.
        for (int i = 0; i < source.length; i++) {
            this.values[i] =
                    source[i] == null ? null : source[i].clone();
        }
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof MatrixKey)) {
            return false;
        }
        MatrixKey that = (MatrixKey) other;
        return Arrays.deepEquals(this.values, that.values);
    }

    @Override
    public int hashCode() {
        return Arrays.deepHashCode(values);
    }
}
```

This class uses defensive copying in the constructor, including each row, so data used as a key cannot be mutated through the input array. If a getter returning the internal array is provided, callers could still modify the data; continue returning a deep copy or provide dedicated value-reading methods.

Why care? `HashMap` chooses a bucket based on `hashCode()` when adding a key. If array contents alter the hash code after the key has been placed in the map, looking up that key again can fail. Keys used in hash-based collections should be immutable with respect to the fields participating in `equals()` and `hashCode()`.

## 7. Displaying contents: toString and deepToString

`Arrays.toString` displays elements at one level. If an element is an array, it invokes the default representation of the subarray object, typically looking like `[I@...` or `[Ljava.lang.String;@...`, rather than actual contents.

```java
int[] row = {1, 2};
int[][] matrix = {{1, 2}, {3, 4}};

System.out.println(Arrays.toString(row)); // [1, 2]
System.out.println(Arrays.toString(matrix));
// Các phần tử hàng hiển thị dạng định danh mảng, không phải nội dung hàng.

System.out.println(Arrays.deepToString(matrix));
// [[1, 2], [3, 4]]
```

Corresponding rules:

| Purpose | Single level | Recursive for nested arrays |
| --- | --- | --- |
| Equality comparison | `Arrays.equals` | `Arrays.deepEquals` |
| Hash computation | `Arrays.hashCode` | `Arrays.deepHashCode` |
| Display | `Arrays.toString` | `Arrays.deepToString` |

`deepToString` is very useful when logging or inspecting matrix data, but logging does not replace comparison. Two identical display strings do not necessarily mean the `equals()` contracts of inner objects match if elements are user-defined objects.

## 8. When you need the mismatch position: Arrays.mismatch

Since Java 9, `Arrays.mismatch` helps find the first position where two arrays differ. It returns:

- `-1` if the two arrays are equal under the corresponding single-level comparison.
- The first index with differing elements.
- If one array is a prefix of the other, the index equal to the length of the shorter array.

```java
import java.util.Arrays;

int[] expected = {10, 20, 30, 40};
int[] actual = {10, 20, 35, 40};
int[] prefix = {10, 20};

System.out.println(Arrays.mismatch(expected, actual)); // 2
System.out.println(Arrays.mismatch(expected, prefix)); // 2
System.out.println(Arrays.mismatch(expected, expected.clone())); // -1
```

For nested object arrays, `mismatch(Object[], Object[])` compares outer-level elements using their `equals()`; it **does not replace `deepEquals` for recursive comparison**. For example, two `int[]` rows that are different objects are still treated as a mismatch at that row index.

If you need to compare nested contents and only need a boolean result, use `deepEquals`. If you need the mismatch position inside each row, iterate through each row and call the corresponding `mismatch` overload on the subarray.

## 9. Equality comparison and ordering comparison are two different needs

`equals` answers the question “do two arrays have the same contents under the chosen rule?”. `compare` answers “which array comes first in lexicographical order?”.

Since Java 9, `Arrays.compare` provides ordering comparison for supported array types. Example:

```java
int[] a = {1, 2, 9};
int[] b = {1, 3, 0};

System.out.println(Arrays.equals(a, b)); // false
System.out.println(Arrays.compare(a, b) < 0); // true
```

`compare` compares from left to right; at the first differing position, the result determines which array is smaller/larger by element order. If the common prefix is identical but lengths differ, the shorter array comes first. `compareUnsigned` has variants for integer types needing unsigned comparison.

Do not use `compare` solely to check equality when `equals` expresses intent more clearly. For nested arrays, also do not assume `Arrays.compare(Object[], Object[])` automatically recurses into subarrays; a comparator or nested logic matching the data contract is needed.

## 10. Common errors

| Error | Cause | How to fix |
| --- | --- | --- |
| Using `a.equals(b)` for two arrays with the same contents | Arrays inherit `Object.equals`, comparing references | Use `Arrays.equals` or `Arrays.deepEquals` |
| Using `Arrays.equals` for `int[][]` and expecting element-by-element number comparison | The object array overload only compares child rows at one level | Use `Arrays.deepEquals` |
| Calling `Arrays.deepEquals` directly on `int[]` | `int[]` is not `Object[]` | Use `Arrays.equals` for one-dimensional primitive arrays |
| Using `Arrays.hashCode` for data compared with `deepEquals` | Shallow hash does not follow nested structure | Use `Arrays.deepHashCode` |
| Using `Arrays.toString` to log a matrix | Child rows display array identities | Use `Arrays.deepToString` |
| Thinking different primitive array types can be compared directly as the same type | Different primitive array types are distinct types | Convert data explicitly if business logic requires |
| Using a mutable array as a `HashMap` key and then altering contents | `hashCode` changes after the key is added | Use an immutable copy or do not mutate contents |
| Thinking `deepEquals` compares all objects by fields | Non-array elements still use `equals()` | Define `equals()` properly for the element type |

For array structures with cyclic references (for example an object array containing itself, directly or indirectly), do not assume `deepEquals` and `deepHashCode` are general graph algorithms with cycle detection. Recursing on a cyclic structure may not terminate normally. If the application needs to compare object graphs with cycles, design an algorithm that tracks visited pairs of objects.

## 11. Self-check exercises

### Exercise 1: One-dimensional array

```java
int[] a = {2, 4, 6};
int[] b = {2, 4, 6};
System.out.println(a.equals(b));
System.out.println(Arrays.equals(a, b));
```

**Answer:** The first line prints `false` because the two references are different. The second line prints `true` because `Arrays.equals` compares each value.

### Exercise 2: Two-dimensional array

```java
int[][] a = {{1, 2}, {3, 4}};
int[][] b = {{1, 2}, {3, 4}};
System.out.println(Arrays.equals(a, b));
System.out.println(Arrays.deepEquals(a, b));
```

**Answer:** The first line prints `false` because the child rows are different array objects. The second line prints `true` because `deepEquals` recursively compares values inside each row.

### Exercise 3: Choosing hash code

A class uses `Arrays.deepEquals(matrixA, matrixB)` in `equals()`. Should `Arrays.hashCode(matrix)` or `Arrays.deepHashCode(matrix)` be used in `hashCode()`?

**Answer:** Use `Arrays.deepHashCode`. Both methods must inspect data at the same depth to preserve the equality and hash code contract.

### Exercise 4: Nested arrays and object elements

```java
Object[] a = {new String[] {"x", "y"}};
Object[] b = {new String[] {"x", "y"}};
```

Which method produces a content comparison result for the two inner string arrays?

**Answer:** `Arrays.deepEquals(a, b)`. `Arrays.equals(a, b)` only compares the two child `String[]` arrays using default array `equals()`, i.e., reference comparison.

### Exercise 5: Mismatch position

```java
int[] a = {5, 6, 7, 8};
int[] b = {5, 6, 9, 8};
System.out.println(Arrays.mismatch(a, b));
```

**Answer:** Prints `2`, because the first index with differing values is 2. The `mismatch` API has existed since Java 9.

### Exercise 6: Value object

A `GridKey` class contains `String[][] cells`. State the pair of methods needed to compare and compute the hash code across the entire contents of all rows.

**Answer:** `Arrays.deepEquals(cells, that.cells)` in `equals()` and `Arrays.deepHashCode(cells)` in `hashCode()`. If this object is used as a key in a hash-based collection, ensure the array contents are not modified after creating the key, such as by deep copying upon receiving data and not exposing internal arrays.

## 12. Reference documentation

- [Java SE 25 API — Arrays](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html): `equals`, `deepEquals`, `hashCode`, `deepHashCode`, `toString`, `deepToString`, `mismatch`, and `compare`.
- [Java SE 25 API — Object.equals](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html#equals(java.lang.Object)): default `equals()` contract.
- [Java SE 25 API — Objects](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Objects.html): `equals` and `deepEquals` when handling general references.
- [Java Language Specification — Arrays](https://docs.oracle.com/javase/specs/jls/se25/html/jls-10.html): array types, multidimensional arrays, and type relationships.

**Key takeaway:** One-dimensional arrays use `Arrays.equals`; nested arrays use `Arrays.deepEquals`. If a class uses arrays in `equals()`, use the corresponding hash method (`hashCode` or `deepHashCode`) and protect data from unintended modification. `toString`/`deepToString` are for display, while `mismatch`/`compare` serve dedicated positional or ordering comparison needs.
