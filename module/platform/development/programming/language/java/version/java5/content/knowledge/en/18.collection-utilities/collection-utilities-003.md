# Arrays.hashCode and Arrays.deepHashCode

## 1. Why are two ways of computing array hashes needed?

In Java, arrays are objects but **do not implement content comparison like regular collections**. Two arrays with the same elements are still not automatically considered equal when using `equals()`; by default they inherit identity behavior from `Object`. The utility class `java.util.Arrays` provides methods to compare and compute hashes based on array contents.

The two methods have similar names but serve two different structures:

- `Arrays.hashCode(...)` computes a hash for **elements at a single level**. If an element is itself an array, the subarray element is treated as a regular object.
- `Arrays.deepHashCode(Object[])` computes a hash **recursively** for nested arrays, including primitive arrays located inside a reference array.

These two APIs are still used in modern Java when implementing `equals()`/`hashCode()` for data types with array fields, comparing nested data structures, or testing data.

After this lesson, you will be able to:

- Choose the right shallow or deep `hashCode` based on the array structure.
- Distinguish primitive arrays, reference arrays, and multidimensional arrays when calling overloads.
- Pair `Arrays.hashCode` with `Arrays.equals`, and `Arrays.deepHashCode` with `Arrays.deepEquals`.
- Handle `null`, understand the limits of hashing, and avoid bugs when using mutable arrays as keys.

## 2. `Arrays.hashCode`: computing a single-level hash

`Arrays.hashCode` has overloads for primitive arrays such as `byte[]`, `short[]`, `int[]`, `long[]`, `char[]`, `float[]`, `double[]`, `boolean[]`, and for `Object[]`.

Example with a primitive array:

```java
import java.util.Arrays;

public class PrimitiveArrayHashDemo {
    public static void main(String[] args) {
        int[] first = {10, 20, 30};
        int[] second = {10, 20, 30};
        int[] different = {10, 20, 31};

        System.out.println(Arrays.hashCode(first));
        System.out.println(Arrays.hashCode(second));
        System.out.println(Arrays.hashCode(different));
        System.out.println(Arrays.equals(first, second)); // true
    }
}
```

The two arrays `first` and `second` have the same contents so `Arrays.hashCode` returns the same value. The array `different` usually has a different hash, but **there is no guarantee that two different arrays always have different hashes**; hash collisions are permitted.

### 2.1. General formula

For the array overloads, the result is built from the hashes of the elements in order. You can visualize the general form:

$$
h_0 = 1,\qquad h_{i+1} = 31h_i + e_i
$$

Where `e_i` is the corresponding hash value of the element at position `i`. For reference elements, `null` contributes `0`, and other elements use `hashCode()`. For primitives, the API applies a conversion/hash appropriate for the data type; for example `long` combines two 32-bit halves, and `float` and `double` use bit representations according to the wrapper class rules.

The multiplier `31` is an implementation detail of the API algorithm, not a value that applications need to re-implement themselves. When you need to hash an array, call the built-in overload to ensure the same contract as `Arrays.equals`.

### 2.2. `Object[]` arrays are only processed shallowly

For `Object[]`, each element is processed using the `hashCode()` of the element object itself:

```java
import java.util.Arrays;

public class ObjectArrayHashDemo {
    public static void main(String[] args) {
        String[] first = {"Java", "Collections"};
        String[] second = {"Java", "Collections"};

        System.out.println(Arrays.hashCode(first)
                == Arrays.hashCode(second)); // true
        System.out.println(Arrays.equals(first, second)); // true
    }
}
```

Here, `String` has content-based `equals()` and `hashCode()`, so two arrays with the same strings at the same positions produce equal hashes.

But if an element is a subarray:

```java
int[][] first = {
    {1, 2},
    {3, 4}
};

int[][] second = {
    {1, 2},
    {3, 4}
};

System.out.println(Arrays.hashCode(first));
System.out.println(Arrays.hashCode(second));
```

`int[][]` is a reference array whose elements have type `int[]`. When calling `Arrays.hashCode(first)`, the `Object[]` overload is used; each child `int[]` is treated as a regular object. Primitive arrays do not override `Object.hashCode()` by content, so shallow hashing does not enter the integers inside.

Because identity hashes can collide, one should not assert that the two results in the example above are definitely different. What is certain is that `Arrays.hashCode` **does not recurse to compute the content hash of each subarray**.

## 3. `Arrays.deepHashCode`: computing a recursive hash

`Arrays.deepHashCode(Object[])` is intended for reference arrays that may contain elements that are themselves arrays. The method descends through each level:

- If an element is `null`, it contributes `0`.
- If an element is a primitive array, it uses the content-based hash from the corresponding primitive overload.
- If an element is a reference array, it continues computing `deepHashCode` recursively.
- If an element is not an array, it uses that object's `hashCode()`.

Example:

```java
import java.util.Arrays;

public class DeepArrayHashDemo {
    public static void main(String[] args) {
        String[][] first = {
            {"Java", "5"},
            {"Collections"}
        };
        String[][] second = {
            {"Java", "5"},
            {"Collections"}
        };

        System.out.println(Arrays.deepHashCode(first)
                == Arrays.deepHashCode(second)); // true
        System.out.println(Arrays.deepEquals(first, second)); // true
    }
}
```

The two outer arrays and the subarrays are created independently, yet they have the same contents. `deepHashCode` enters each subarray, so the result matches the content structure of the two array trees.

### 3.1. Primitive multidimensional arrays still work with `deepHashCode`

A two-dimensional array like `int[][]` is actually a reference array with `int[]` elements. Therefore, it can be passed to `deepHashCode(Object[])`:

```java
import java.util.Arrays;

int[][] matrixA = {{1, 2}, {3, 4}};
int[][] matrixB = {{1, 2}, {3, 4}};

System.out.println(Arrays.deepHashCode(matrixA)
        == Arrays.deepHashCode(matrixB)); // true
```

Conversely, `int[]` is not `Object[]`, so it cannot be passed directly to `deepHashCode`:

```java
int[] values = {1, 2, 3};
System.out.println(Arrays.hashCode(values)); // Hợp lệ

// Arrays.deepHashCode(values); // LỖI BIÊN DỊCH: int[] không phải Object[]
```

For one-dimensional primitive arrays, `Arrays.hashCode(int[])` is the right choice. There is no need to box every integer into `Integer` just to call `deepHashCode`.

### 3.2. Primitive arrays inside `Object[]`

```java
import java.util.Arrays;

Object[] first = {
    "header",
    new int[] {10, 20},
    new String[] {"A", "B"}
};

Object[] second = {
    "header",
    new int[] {10, 20},
    new String[] {"A", "B"}
};

System.out.println(Arrays.deepHashCode(first)
        == Arrays.deepHashCode(second)); // true
```

Here, `deepHashCode` recognizes that the second element is an `int[]` and the third element is a `String[]`, and then computes the hash based on the contents of each subarray. This is the main difference compared to `Arrays.hashCode(Object[])`.

## 4. Comparing `hashCode` with `equals`: must choose the same depth

The Java contract rule requires: if two objects are equal according to `equals()`, they must have the same `hashCode()`. For arrays, `Arrays` provides corresponding pairs of methods:

| Structure | Content comparison | Hash computation |
| --- | --- | --- |
| One-dimensional primitive array | `Arrays.equals(a, b)` | `Arrays.hashCode(a)` |
| One-dimensional reference array, no need to compare subarrays by content | `Arrays.equals(a, b)` | `Arrays.hashCode(a)` |
| Reference array with nested array structure | `Arrays.deepEquals(a, b)` | `Arrays.deepHashCode(a)` |

Correct example for a nested structure:

```java
import java.util.Arrays;

Object[] left = {
    "order",
    new int[] {100, 200}
};
Object[] right = {
    "order",
    new int[] {100, 200}
};

boolean equal = Arrays.deepEquals(left, right);
int leftHash = Arrays.deepHashCode(left);
int rightHash = Arrays.deepHashCode(right);

System.out.println(equal);              // true
System.out.println(leftHash == rightHash); // true
```

Do not mix `Arrays.deepEquals` with `Arrays.hashCode` for the same content model if subarray elements are compared recursively: two structures could be equal under deep equality, while shallow hashing does not reflect the same recursive contents.

### 4.1. Equal hashes do not prove two arrays are equal

The contract only requires:

$$
a \text{ equals } b \implies \operatorname{hash}(a) = \operatorname{hash}(b)
$$

The converse is **not true**:

$$
\operatorname{hash}(a) = \operatorname{hash}(b) \not\implies a \text{ equals } b
$$

Two arrays with different contents can still have a hash collision. Therefore:

- Use `equals`/`deepEquals` to determine equality.
- Use hashes for grouping, choosing buckets, or supporting hash-based structures.
- Do not use a hash value alone as a unique ID, security checksum, or proof of unchanged content.

## 5. Handling `null`

Both methods have clear rules if the **outermost array parameter is `null`**:

```java
import java.util.Arrays;

int[] numbers = null;
Object[] objects = null;

System.out.println(Arrays.hashCode(numbers));     // 0
System.out.println(Arrays.deepHashCode(objects)); // 0
```

For a reference array containing a `null` element:

```java
import java.util.Arrays;

Object[] values = {"A", null, "C"};

System.out.println(Arrays.hashCode(values));
System.out.println(Arrays.deepHashCode(values));
```

In this example there are no nested arrays, so both methods produce the same result: `null` contributes `0`; the strings contribute their content hashes.

When there is a `null` subarray element, `deepHashCode` also treats that element as `null` without attempting to access the array:

```java
Object[] nested = {
    new int[] {1, 2},
    null,
    new String[] {"x"}
};

System.out.println(Arrays.deepHashCode(nested)); // Hợp lệ
```

Do not confuse the two situations:

- `Object[]` parameter is `null`: the entire hash result is `0`.
- An array with length greater than 0 containing a `null` element: that element contributes `0`, while the other elements are still processed.

## 6. Arrays with cyclic references: do not use deep hash as if cycles were supported

`deepHashCode` is designed to traverse nested array structures. It **is not a cycle-detection algorithm**. If an array directly or indirectly contains a reference pointing back to itself, the result of the hash computation is undefined under the API contract; recursive implementations can lead to infinite recursion and `StackOverflowError`.

Example that should not be run:

```java
Object[] cyclic = new Object[1];
cyclic[0] = cyclic;

// Không gọi:
// Arrays.deepHashCode(cyclic);
// Cấu trúc tự tham chiếu không được deepHashCode hỗ trợ như một cây hữu hạn.
```

For data that may contain cycles (object graphs, doubly-linked structures, or graphs), define a traversal strategy with an identity-based `visited` set, or use another data model with clear hashing rules. Do not assume `deepHashCode` will handle cyclic references automatically.

## 7. Using in `equals()` and `hashCode()` of custom classes

A practical case is a class with array fields that needs to define content-based equality. If the arrays are nested, use both deep methods consistently:

```java
import java.util.Arrays;
import java.util.Objects;

public final class MatrixKey {
    private final String name;
    private final int[][] cells;

    public MatrixKey(String name, int[][] cells) {
        this.name = Objects.requireNonNull(name, "name");
        Objects.requireNonNull(cells, "cells");
        this.cells = new int[cells.length][];
        for (int i = 0; i < cells.length; i++) {
            this.cells[i] = cells[i] == null
                    ? null
                    : Arrays.copyOf(cells[i], cells[i].length);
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
        return name.equals(that.name)
                && Arrays.deepEquals(cells, that.cells);
    }

    @Override
    public int hashCode() {
        int result = name.hashCode();
        result = 31 * result + Arrays.deepHashCode(cells);
        return result;
    }
}
```

The example class:

- Compares `cells` by nested content using `Arrays.deepEquals`.
- Computes the hash of the same field using `Arrays.deepHashCode`.
- Defensively copies the input array so the caller cannot directly mutate the internal structure through the original reference.
- The `name` field is an immutable `String`; therefore the example does not need to copy it.

This is an illustrative example for a primitive two-dimensional array. In a real library, clearly define policies for `null` subarrays, input values, access permissions, and internal mutability.

### 7.1. Why is defensive copying needed?

Suppose an object is used as a key in a `HashMap`. If the contents of an array participating in `equals`/`hashCode` change after insertion, the new hash may differ from the hash at insertion time. In that case, `get(key)` or `remove(key)` may fail to find the entry under the old bucket.

Therefore, a class using arrays in equality/hashing should:

1. Keep the state participating in the hash immutable throughout its lifetime as a key; or
2. Not use that mutable object as a key in a hash-based collection; or
3. Create a snapshot/copy when receiving data and not expose mutable references.

Merely declaring an array field as `final` **does not make the array contents immutable**. `final int[] values` only prevents reassigning the `values` reference; `values[0]` can still be modified.

## 8. Distinguishing from `Object.hashCode()` and `Arrays.asList(...)`

Java arrays do not override `equals()`/`hashCode()` to compare by content. Therefore:

```java
int[] a = {1, 2};
int[] b = {1, 2};

System.out.println(a.equals(b)); // false: so sánh định danh
System.out.println(a.hashCode() == b.hashCode()); // không được bảo đảm

System.out.println(java.util.Arrays.equals(a, b)); // true
System.out.println(java.util.Arrays.hashCode(a)
        == java.util.Arrays.hashCode(b)); // true
```

`Arrays.asList(array)` is also not a general replacement for `Arrays.hashCode`:

- For `String[]`, `Arrays.asList(strings)` creates a list whose elements are strings; `List.equals`/`hashCode` inspects elements according to the collection contract.
- For primitive arrays like `int[]`, calling `Arrays.asList(intArray)` infers a list with **a single element which is the `int[]` array itself**, not a list of the corresponding `Integer` values.
- `Arrays.asList` creates a fixed-size list backed by the original array; it does not turn a multidimensional array into an automatic deep equality structure.

If the goal is to hash a primitive array, use the `Arrays.hashCode` overload directly. If the goal is equality/hashing for nested arrays, use the `deepEquals`/`deepHashCode` pair.

## 9. Comprehensive example: choosing the right API by structure

```java
import java.util.Arrays;

public class ArrayHashChoiceDemo {
    public static void main(String[] args) {
        int[] primitiveA = {1, 2};
        int[] primitiveB = {1, 2};

        System.out.println(Arrays.equals(primitiveA, primitiveB)); // true
        System.out.println(Arrays.hashCode(primitiveA)
                == Arrays.hashCode(primitiveB)); // true

        Object[] shallowA = {
            "row",
            new int[] {1, 2}
        };
        Object[] shallowB = {
            "row",
            new int[] {1, 2}
        };

        System.out.println(Arrays.equals(shallowA, shallowB)); // false
        // Phần tử int[] so sánh theo định danh ở mức shallow.

        System.out.println(Arrays.deepEquals(shallowA, shallowB)); // true
        System.out.println(Arrays.deepHashCode(shallowA)
                == Arrays.deepHashCode(shallowB)); // true

        int[][] matrixA = {{1, 2}, {3, 4}};
        int[][] matrixB = {{1, 2}, {3, 4}};

        System.out.println(Arrays.deepEquals(matrixA, matrixB)); // true
        System.out.println(Arrays.deepHashCode(matrixA)
                == Arrays.deepHashCode(matrixB)); // true
    }
}
```

The output demonstrates three situations:

1. One-dimensional primitive array: use `equals` and `hashCode` with the same primitive overload.
2. Reference array containing subarrays: shallow comparison/hashing treats subarrays as objects; use `deepEquals` and `deepHashCode` if structural comparison is needed.
3. Primitive two-dimensional array: the outer type is `int[][]`, meaning an `Object[]` containing `int[]`; the deep APIs can be used to descend into each row.

## 10. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| `Arrays.hashCode(Object[])` automatically recurses into all subarrays | It is a shallow hash; subarray elements are processed using their normal `hashCode()` |
| `Arrays.deepHashCode(int[])` is valid | No; `int[]` is not `Object[]`. Use `Arrays.hashCode(int[])` |
| `Arrays.hashCode(int[][])` automatically computes a deep hash | `int[][]` matches the `Object[]` overload, but the hash only processes one level. Use `deepHashCode` if the contents of each `int[]` are needed |
| Two different arrays always have different hashes | Hashes can collide; equal hashes do not prove equal contents |
| Deep hash and shallow equals can be mixed | Choose a pair of the same depth: `equals/hashCode` or `deepEquals/deepHashCode` |
| Arrays with cyclic references are handled automatically by deep hash | Cycles are not supported like finite trees; results are undefined and may cause excessive recursion |
| A `final` array field is immutable | Element contents can still be modified |
| Using hash as a unique ID | A hash only supports hash structures; it is not a collision-free identifier |

## 11. Application rules

- For one-dimensional primitive arrays, call the matching `Arrays.hashCode` overload.
- For `Object[]` without a need to descend into subarrays, `Arrays.hashCode` is a single-level hash.
- For nested arrays, use `Arrays.deepHashCode` and pair it with `Arrays.deepEquals` when defining structural equality.
- If an array participates in an object's `equals`/`hashCode`, keep the data immutable or copy defensively; do not let the hash change while the object is serving as a key.
- Do not treat a hash as a unique value, security checksum, or long-term persistent identifier.
- Do not use `deepHashCode` for structures with cyclic references; if graph processing is needed, design an algorithm with cycle detection.

## References

- [Java SE 25 API – `Arrays.hashCode`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html#hashCode(java.lang.Object[])) — single-level content hash overloads for primitive and reference arrays.
- [Java SE 25 API – `Arrays.deepHashCode`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html#deepHashCode(java.lang.Object[])) — recursive hash rules for nested arrays.
- [Java SE 25 API – `Arrays.equals` and `Arrays.deepEquals`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html) — corresponding content comparison operations.
- [Java SE 25 API – `Object.equals` and `Object.hashCode`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html) — general equality/hash contract.
