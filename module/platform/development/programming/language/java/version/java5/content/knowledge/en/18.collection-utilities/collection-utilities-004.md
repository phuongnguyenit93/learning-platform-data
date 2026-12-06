# Arrays.equals and Arrays.deepEquals

## 1. Why are array comparison methods needed?

In Java, arrays are objects, but **arrays do not override `equals(Object)` to compare contents**. Therefore, two different arrays containing the same elements can still produce `false` when using `==` or calling `equals` directly.

~~~java
int[] first = {1, 2, 3};
int[] second = {1, 2, 3};

System.out.println(first == second);      // false
System.out.println(first.equals(second)); // false
~~~

The two variables point to two separate array objects. The `equals` method is inherited from `Object`, so it compares object identity rather than iterating through each element.

The `java.util.Arrays` library provides two important methods:

- **`Arrays.equals(...)`**: compares two one-dimensional arrays based on the contents of corresponding elements.
- **`Arrays.deepEquals(...)`**: deeply compares two object arrays, continuing down into elements that are themselves arrays.

These two APIs were introduced in Java 5 and remain useful in modern Java, especially when validating data, writing tests, comparing processing results, building value object classes, and working with multidimensional arrays.

This lesson belongs to the **Collection Utilities** chapter of module **JAVA_VERSION_JAVA5**. The focus is on accurately understanding the difference between shallow and deep comparison, choosing the right overload for the array type, handling `null`, and preserving the `equals`/`hashCode` contract when arrays are used inside objects.

## 2. `Arrays.equals`: comparing the contents of an array

Basic usage:

~~~java
import java.util.Arrays;

int[] expected = {10, 20, 30};
int[] actual = {10, 20, 30};

System.out.println(Arrays.equals(expected, actual)); // true
~~~

`Arrays.equals` returns `true` when:

1. The two array references are the same, or both are `null`.
2. If only one array is `null`, the result is `false`.
3. If both are non-`null`, their lengths must be equal.
4. Each pair of elements at the same position must be equal according to the element type's rules.

Example:

~~~java
int[] a = {1, 2, 3};
int[] sameValues = {1, 2, 3};
int[] differentOrder = {3, 2, 1};
int[] differentLength = {1, 2};

System.out.println(Arrays.equals(a, sameValues));      // true
System.out.println(Arrays.equals(a, differentOrder));  // false
System.out.println(Arrays.equals(a, differentLength)); // false
~~~

**Element order is part of an array's value.** `Arrays.equals` does not treat an array as an unordered set. If two arrays contain the same elements but at different positions, they are not equal according to this method.

### Does not modify the arrays

`Arrays.equals` only reads elements for comparison. It does not sort, modify data, or create a result array. If order normalization is needed before comparing, perform that step purposefully on a copy when the original data must be preserved.

## 3. Overloads of Arrays.equals

`Arrays.equals` has overloads for the eight primitive array types and object arrays:

| Array type | How to call |
|---|---|
| `byte[]` | `Arrays.equals(byteA, byteB)` |
| `short[]` | `Arrays.equals(shortA, shortB)` |
| `int[]` | `Arrays.equals(intA, intB)` |
| `long[]` | `Arrays.equals(longA, longB)` |
| `char[]` | `Arrays.equals(charA, charB)` |
| `float[]` | `Arrays.equals(floatA, floatB)` |
| `double[]` | `Arrays.equals(doubleA, doubleB)` |
| `boolean[]` | `Arrays.equals(booleanA, booleanB)` |
| `Object[]` | `Arrays.equals(objectA, objectB)` |

Example with primitives:

~~~java
boolean[] flagsA = {true, false, true};
boolean[] flagsB = {true, false, true};

char[] codeA = {'J', 'A', 'V', 'A'};
char[] codeB = {'J', 'A', 'V', 'A'};

long[] idsA = {100L, 200L};
long[] idsB = {100L, 200L};

System.out.println(Arrays.equals(flagsA, flagsB)); // true
System.out.println(Arrays.equals(codeA, codeB));   // true
System.out.println(Arrays.equals(idsA, idsB));     // true
~~~

You cannot pass `int[]` directly to the overload accepting `Object[]`. Although every array in Java is an object, a primitive array is not an object array:

~~~java
int[] numbers = {1, 2, 3};

// Không biên dịch:
// Arrays.equals((Object[]) numbers, (Object[]) numbers);
~~~

Choose the overload matching the array type. For `int[]`, calling `Arrays.equals(intArrayA, intArrayB)` automatically selects the `int[]` overload.

## 4. Comparing object arrays using each element's equals

For two `Object[]` arrays, `Arrays.equals` compares elements at the same position using that element's `equals` rule, with `null` handling.

~~~java
String[] namesA = {"An", "Bình"};
String[] namesB = {"An", "Bình"};

System.out.println(Arrays.equals(namesA, namesB)); // true
~~~

The strings are different objects or may be reused, yet `String.equals` compares string contents.

`null` elements are also handled:

~~~java
String[] first = {"Java", null, "Collections"};
String[] second = {"Java", null, "Collections"};
String[] third = {"Java", "null", "Collections"};

System.out.println(Arrays.equals(first, second)); // true
System.out.println(Arrays.equals(first, third));  // false
~~~

Two elements that are both `null` are considered equal. `null` is not equal to the string `"null"`.

### Arrays containing domain objects

If the elements are of a user-defined class, the result depends on that class's `equals` contract:

~~~java
class UserId {
    private final long value;

    UserId(long value) {
        this.value = value;
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) {
            return true;
        }
        if (!(obj instanceof UserId)) {
            return false;
        }
        UserId other = (UserId) obj;
        return value == other.value;
    }

    @Override
    public int hashCode() {
        return (int) (value ^ (value >>> 32));
    }
}

UserId[] usersA = {new UserId(10L), new UserId(20L)};
UserId[] usersB = {new UserId(10L), new UserId(20L)};

System.out.println(Arrays.equals(usersA, usersB)); // true
~~~

`Arrays.equals` does not inherently know the meaning of `UserId`; it calls `equals` on each element. If the element class does not override `equals`, the comparison can fall back to object identity and yield unexpected results.

## 5. Why is Arrays.equals not enough for multidimensional arrays?

In Java, a multidimensional array is actually **an array containing other arrays**. For example, `int[][]` is an array of `int[]` references, not a two-dimensional data block with special `equals` rules.

~~~java
int[][] matrixA = {
    {1, 2},
    {3, 4}
};

int[][] matrixB = {
    {1, 2},
    {3, 4}
};

System.out.println(Arrays.equals(matrixA, matrixB)); // false
~~~

At the outer level, `matrixA` and `matrixB` are `int[][]`, which are also object arrays because their elements are `int[]` references. The `Arrays.equals(Object[], Object[])` overload compares each row using the subarray's `equals`. Subarrays do not override `equals`, so rows that are different objects are not equal.

If the exact same row reference is reused, the result can differ:

~~~java
int[] row = {1, 2};

int[][] first = {row};
int[][] second = {row};

System.out.println(Arrays.equals(first, second)); // true
~~~

The two outer arrays are different, but the row element at the same position is **the same `row` object**. This is reference comparison of the subarray, not row content comparison.

**Conclusion:** `Arrays.equals` only compares one level of elements in the array it receives. If an element is itself an array, it does not automatically descend into further levels.

## 6. Arrays.deepEquals: deep comparison of nested arrays

`Arrays.deepEquals(Object[] a, Object[] b)` is designed for object arrays that may contain subarrays. It compares elements recursively; when encountering an element that is an array, it continues using the comparison rule appropriate for that array.

~~~java
int[][] matrixA = {
    {1, 2},
    {3, 4}
};

int[][] matrixB = {
    {1, 2},
    {3, 4}
};

System.out.println(Arrays.deepEquals(matrixA, matrixB)); // true
~~~

Unlike `Arrays.equals`, this method enters each row and compares the primitive elements inside.

A more general example with nested object arrays:

~~~java
Object[] first = {
    "config",
    new int[] {10, 20},
    new Object[] {"READ", "WRITE"}
};

Object[] second = {
    "config",
    new int[] {10, 20},
    new Object[] {"READ", "WRITE"}
};

System.out.println(Arrays.equals(first, second));     // false
System.out.println(Arrays.deepEquals(first, second)); // true
~~~

`Arrays.equals` only compares each element at the outer level. The two `int[]` elements are two different arrays so they are not equal under default array `equals`. `deepEquals` recognizes that element as a primitive array and compares its contents; likewise for nested `Object[]`.

### deepEquals only accepts object arrays at the outer level

The method signature is:

~~~java
Arrays.deepEquals(Object[] a1, Object[] a2)
~~~

Therefore, one-dimensional primitive arrays cannot be passed directly:

~~~java
int[] a = {1, 2};
int[] b = {1, 2};

// Không biên dịch:
// Arrays.deepEquals(a, b);
~~~

For `int[]`, use `Arrays.equals(a, b)`.

However, primitive arrays can reside **inside an object array**:

~~~java
Object[] a = {new int[] {1, 2}};
Object[] b = {new int[] {1, 2}};

System.out.println(Arrays.deepEquals(a, b)); // true
~~~

And a two-dimensional array of type `int[][]` can be passed to `deepEquals`, because at the outer level it is an `Object[]` consisting of `int[]` elements:

~~~java
int[][] a = {{1, 2}, {3, 4}};
int[][] b = {{1, 2}, {3, 4}};

System.out.println(Arrays.deepEquals(a, b)); // true
~~~

This is an important distinction between **one-dimensional primitive arrays** and **multidimensional arrays with primitive rows**.

## 7. Rules for handling null

Both `Arrays.equals` and `Arrays.deepEquals` handle `null` array references by the same rules:

| First array | Second array | Result |
|---|---|---|
| `null` | `null` | `true` |
| `null` | Empty array | `false` |
| Empty array | Empty array of compatible type | `true` |
| Non-empty array | `null` | `false` |

Example:

~~~java
String[] absentA = null;
String[] absentB = null;
String[] empty = new String[0];
String[] values = {"Java"};

System.out.println(Arrays.equals(absentA, absentB)); // true
System.out.println(Arrays.equals(absentA, empty));   // false
System.out.println(Arrays.equals(empty, new String[0])); // true
System.out.println(Arrays.equals(values, null));     // false
~~~

For nested arrays, `null` elements at the same position are also compared safely:

~~~java
Object[] a = {"header", null, new int[] {1, 2}};
Object[] b = {"header", null, new int[] {1, 2}};

System.out.println(Arrays.deepEquals(a, b)); // true
~~~

If one subarray is `null` and the corresponding subarray is an empty array, those two values are different:

~~~java
Object[] a = {null};
Object[] b = {new int[0]};

System.out.println(Arrays.deepEquals(a, b)); // false
~~~

### Null calls can be ambiguous with Arrays.equals

`Arrays.equals` has multiple overloads for array types. Because the `null` literal can convert to multiple array types, the following call may fail to compile due to ambiguity:

~~~java
// Có thể gây lỗi chọn overload:
// Arrays.equals(null, null);
~~~

Cast to clearly state the array type to compare:

~~~java
System.out.println(
    Arrays.equals((int[]) null, (int[]) null)
); // true

System.out.println(
    Arrays.equals((String[]) null, (String[]) null)
); // true
~~~

`Arrays.deepEquals` only has an overload taking `Object[]`, so two `null` arguments do not create the same kind of overload ambiguity:

~~~java
System.out.println(Arrays.deepEquals(null, null)); // true
~~~

In application code, use explicitly typed variables or cast at the call site so the intent is clear.

## 8. Comparing float and double has special rules

For `float[]` and `double[]` arrays, `Arrays.equals` does not merely use regular primitive `==`. The rules are defined consistently with `Float.equals` and `Double.equals`:

- Two NaN values are considered equal.
- `+0.0` and `-0.0` are considered different.

Example:

~~~java
double[] positiveZero = {+0.0d};
double[] negativeZero = {-0.0d};

double[] nanA = {Double.NaN};
double[] nanB = {Double.NaN};

System.out.println(positiveZero[0] == negativeZero[0]); // true
System.out.println(Arrays.equals(positiveZero, negativeZero)); // false
System.out.println(Arrays.equals(nanA, nanB)); // true
~~~

This difference is important when testing numerical algorithms, scientific data, or data that may contain NaN and signed zeros.

For `Double[]` arrays, `Arrays.equals(Object[], Object[])` calls `equals` on the `Double` elements, which also has the corresponding rules. For nested `double[]` arrays inside `Object[]`, `deepEquals` descends and applies the specialized overload for `double[]`.

Do not replace `Arrays.equals(double[], double[])` with a loop using `a[i] == b[i]` if you want to preserve the API's comparison contract.

## 9. Distinguishing equals, deepEquals, and reference comparison

| Method/expression | What is compared? | Nested arrays |
|---|---|---|
| `a == b` | Do two variables point to the same array object? | Does not enter elements |
| `a.equals(b)` | Still object identity by default | Does not enter elements |
| `Arrays.equals(a, b)` | One-level element contents | Subarrays are compared using the element's own `equals` |
| `Arrays.deepEquals(a, b)` | Recursive contents of object arrays | Descends into subarrays |

A combined example:

~~~java
String[] a = {"A", "B"};
String[] b = {"A", "B"};

System.out.println(a == b);                  // false
System.out.println(a.equals(b));             // false
System.out.println(Arrays.equals(a, b));     // true
System.out.println(Arrays.deepEquals(a, b)); // true
~~~

For a one-dimensional array containing `String`, `equals` and `deepEquals` produce the same result. `deepEquals` becomes essential when array elements are themselves arrays.

**Do not use `deepEquals` as a general-purpose way to compare arbitrary objects.** It is specialized for nested array structures. For non-array objects, the method still relies on that object's `equals`.

## 10. The hashCode contract accompanying equals

When a class uses an array as state and defines `equals` based on array contents, it must define a consistent `hashCode`.

The accompanying APIs are:

- `Arrays.hashCode(...)`: content hash code for one-dimensional arrays.
- `Arrays.deepHashCode(Object[])`: recursive hash code for object arrays that may be nested.

Mandatory rule:

**If two arrays are equal according to `Arrays.equals`, their corresponding hash codes according to `Arrays.hashCode` must be equal.** For deep comparison, use the corresponding `deepEquals` and `deepHashCode` pair.

~~~java
int[] first = {1, 2, 3};
int[] second = {1, 2, 3};

System.out.println(Arrays.equals(first, second)); // true
System.out.println(
    Arrays.hashCode(first) == Arrays.hashCode(second)
); // true
~~~

Nested array example:

~~~java
Object[] a = {new int[] {1, 2}, new String[] {"X", "Y"}};
Object[] b = {new int[] {1, 2}, new String[] {"X", "Y"}};

System.out.println(Arrays.deepEquals(a, b)); // true
System.out.println(
    Arrays.deepHashCode(a) == Arrays.deepHashCode(b)
); // true
~~~

Do not use `a.hashCode()` or `array.hashCode()` in place of `Arrays.hashCode` or `Arrays.deepHashCode`. An array's `Object.hashCode()` does not hash element contents.

### Example value object containing a primitive array

~~~java
import java.util.Arrays;

final class ByteKey {
    private final byte[] bytes;

    ByteKey(byte[] bytes) {
        if (bytes == null) {
            throw new IllegalArgumentException("bytes không được null");
        }
        this.bytes = bytes.clone();
    }

    public byte[] getBytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) {
            return true;
        }
        if (!(obj instanceof ByteKey)) {
            return false;
        }
        ByteKey other = (ByteKey) obj;
        return Arrays.equals(bytes, other.bytes);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
~~~

The `ByteKey` class clones the array upon receiving data and when returning it externally so callers cannot alter internal state. `equals` compares byte contents, and `hashCode` uses the same value definition.

If a class needs to store nested array structures, design defensive copying appropriate to the depth and mutability of elements; an array's `clone()` only creates a shallow copy.

## 11. Nested arrays and ragged data structures

Java allows multidimensional arrays whose rows have different lengths:

~~~java
int[][] left = {
    {1, 2},
    {3},
    {}
};

int[][] right = {
    {1, 2},
    {3},
    {}
};

System.out.println(Arrays.deepEquals(left, right)); // true
~~~

`deepEquals` compares each corresponding subarray. Rows do not need to have the same length as each other; each pair of corresponding rows just needs equal contents.

If a row differs in content or length, the result is `false`:

~~~java
int[][] a = {{1, 2}, {3}};
int[][] b = {{1, 2}, {3, 4}};

System.out.println(Arrays.deepEquals(a, b)); // false
~~~

Both the outer array and each subarray are compared positionally. If row order changes, the result also changes.

### Arrays with mixed-type structures

An `Object[]` can hold many kinds of elements, including primitive arrays and object arrays:

~~~java
Object[] recordA = {
    "order-01",
    new int[] {2, 4},
    new String[] {"PAID", "SHIPPED"}
};

Object[] recordB = {
    "order-01",
    new int[] {2, 4},
    new String[] {"PAID", "SHIPPED"}
};

System.out.println(Arrays.deepEquals(recordA, recordB)); // true
~~~

`deepEquals` recognizes the array types at elements and applies the specialized comparison. Non-array elements are compared with `equals`.

Even so, for complex domain data, a class with explicit fields is usually easier to maintain than a mixed-type `Object[]`. `deepEquals` is a comparison tool, not a substitute for data model design.

## 12. When to use equals, when to use deepEquals?

You can decide based on the structure of the array:

| Data | Method to use | Example |
|---|---|---|
| One-dimensional primitive array | `Arrays.equals` | `int[]`, `byte[]`, `double[]` |
| One-dimensional object array whose elements have appropriate `equals` | `Arrays.equals` | `String[]`, `Integer[]`, `UserId[]` |
| Array containing subarrays | `Arrays.deepEquals` | `int[][]`, `String[][]`, `Object[][]` |
| `Object[]` with primitive array or object array elements | `Arrays.deepEquals` | `new Object[] {new int[] {1}}` |
| Two array references needing a check for the same object | `==` | Checking identity or `null` |
| Two collections such as `List` or `Set` | Use collection's `equals` | `listA.equals(listB)` |

Some quick examples:

~~~java
int[] idsA = {1, 2};
int[] idsB = {1, 2};
System.out.println(Arrays.equals(idsA, idsB)); // true

String[][] namesA = {{"An"}, {"Bình"}};
String[][] namesB = {{"An"}, {"Bình"}};
System.out.println(Arrays.deepEquals(namesA, namesB)); // true
~~~

If the array has only one level and elements are not arrays, `Arrays.equals` is usually the direct choice. If there is a nested array structure, use `deepEquals` to compare down to child levels.

## 13. Common mistakes

| Error | Cause | How to handle |
|---|---|---|
| Using `array1.equals(array2)` to compare contents | Arrays do not override `Object.equals` | Use `Arrays.equals` or `Arrays.deepEquals` |
| Using `Arrays.equals` on a two-dimensional array and expecting deep content comparison | It only compares one level; child rows are still compared via `equals` | Use `Arrays.deepEquals` |
| Calling `Arrays.deepEquals(intArrayA, intArrayB)` | `int[]` is not `Object[]` | Use `Arrays.equals(intArrayA, intArrayB)` |
| Comparing arrays while ignoring order | The API compares positionally | Normalize on a copy or use a suitable collection if business logic is unordered |
| Calling `Arrays.equals(null, null)` | Ambiguity among multiple overloads | Cast null to the desired array type |
| Using `array.hashCode()` for content hashing | That is an identity hash of the array | Use `Arrays.hashCode` or `deepHashCode` |
| Comparing hash codes to conclude two arrays are equal | Hashes can collide | Use the corresponding `equals` method |
| Shallow copying while thinking all elements are isolated | Subarrays or objects are still shared | Determine the required copy depth |
| Using `deepEquals` for arbitrary object graphs | It only recursively handles array structures | Design `equals` according to the object model |

### Note on cyclic structures

`deepEquals` is designed for ordinary nested array structures. Avoid creating self-referential `Object[]` arrays or indirect cycles between arrays when calling deep comparison. That is not an appropriate data model for regular tree-like recursive comparison and can lead to non-terminating recursion.

## 14. Practical example: verifying data processing results

Suppose a function builds a permission matrix by rows and columns. We want to verify the actual result against the expected result:

~~~java
import java.util.Arrays;

public class MatrixCheckDemo {

    static int[][] buildPermissions() {
        return new int[][] {
            {1, 0, 1},
            {1, 1, 0}
        };
    }

    public static void main(String[] args) {
        int[][] expected = {
            {1, 0, 1},
            {1, 1, 0}
        };

        int[][] actual = buildPermissions();

        if (!Arrays.deepEquals(expected, actual)) {
            throw new AssertionError("Ma trận quyền không đúng");
        }

        System.out.println("Kết quả đúng");
    }
}
~~~

If `deepEquals` is replaced with `equals`, the check will fail because the rows are separate subarrays. Using `deepEquals` accurately reflects the requirement: **every value in every row and every column must match**.

For multidimensional test data, this is a simple way to compare structures without writing manual nested loops.

### Writing a check for a one-dimensional array

~~~java
int[] expectedIds = {10, 20, 30};
int[] actualIds = loadIds();

if (!Arrays.equals(expectedIds, actualIds)) {
    throw new AssertionError("Danh sách ID không khớp");
}
~~~

Here `int[]` is a one-dimensional array, so `Arrays.equals` is right. There is no need to use `deepEquals`.

## 15. Self-check exercises

### Exercise 1 — Comparing primitive arrays

~~~java
int[] a = {1, 2, 3};
int[] b = {1, 2, 3};
int[] c = {3, 2, 1};

System.out.println(Arrays.equals(a, b));
System.out.println(Arrays.equals(a, c));
~~~

**Answer:** `true`, `false`. The first two arrays have the same length and values at each position; array `c` reverses the order.

### Exercise 2 — Comparing two-dimensional arrays

~~~java
int[][] a = {{1, 2}, {3, 4}};
int[][] b = {{1, 2}, {3, 4}};

System.out.println(Arrays.equals(a, b));
System.out.println(Arrays.deepEquals(a, b));
~~~

**Answer:** `false`, `true`. `equals` compares each row by subarray identity; `deepEquals` descends into the primitive elements.

### Exercise 3 — Object array containing primitive arrays

~~~java
Object[] a = {new int[] {7, 8}};
Object[] b = {new int[] {7, 8}};

System.out.println(Arrays.equals(a, b));
System.out.println(Arrays.deepEquals(a, b));
~~~

**Answer:** `false`, `true`. `equals` sees two `int[]` arrays with different references; `deepEquals` recognizes and compares the primitive array contents.

### Exercise 4 — Null and empty arrays

~~~java
String[] a = null;
String[] b = new String[0];

System.out.println(Arrays.equals(a, null));
System.out.println(Arrays.equals(a, b));
System.out.println(Arrays.equals(b, new String[0]));
~~~

**Answer:** `true`, `false`, `true`. Two null references are equal; null differs from an empty array; two empty arrays of the same type have equal contents.

### Exercise 5 — Subarray element order

~~~java
String[][] a = {{"READ", "WRITE"}};
String[][] b = {{"WRITE", "READ"}};

System.out.println(Arrays.deepEquals(a, b));
~~~

**Answer:** `false`. `deepEquals` preserves element order within each subarray.

### Exercise 6 — Choosing the right method

You have two variables `byte[] digestA` and `byte[] digestB` and want to check whether their byte contents are identical. Choose `equals`, `Arrays.equals`, or `Arrays.deepEquals`?

**Answer:** `Arrays.equals(digestA, digestB)`. This is a one-dimensional primitive array; `deepEquals` does not directly accept `byte[]`, while the array's `equals` compares identity.

### Exercise 7 — Hash code contract

If `Arrays.equals(a, b)` returns `true`, which method is used to obtain the corresponding content hash code? What if `a` and `b` are `Object[]` with multiple nested subarrays?

**Answer:** one-dimensional arrays use `Arrays.hashCode`; nested array structures use `Arrays.deepHashCode`. Two arrays equal under the corresponding equals method must have equal hash codes.

## 16. Takeaways for applying in modern Java

**`Arrays.equals` compares one-level contents; `Arrays.deepEquals` compares subarrays recursively.** For one-dimensional primitive arrays, choose the matching `equals` overload. For `Object[]` containing nested arrays or multidimensional arrays like `int[][]`, use `deepEquals`. For non-array elements, both methods rely on that element's `equals` contract.

Always remember that arrays are objects yet have no default content `equals`; element order matters; `null` differs from an empty array; and `float`/`double` have special comparison rules matching their wrappers. If a class defines `equals` based on arrays, use `Arrays.hashCode` or `Arrays.deepHashCode` accordingly to maintain the `hashCode` contract. These APIs remain the standard, simple, and clear choice for array comparison in modern Java.
