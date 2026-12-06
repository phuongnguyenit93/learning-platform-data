# Arrays.toString and Arrays.deepToString

## 1. Why are these two methods needed?

Arrays in Java are objects, but displaying an array directly usually does not show the elements inside. When logging, debugging, or inspecting data during development, the two methods `java.util.Arrays.toString(...)` and `Arrays.deepToString(...)` help produce a readable string representation.

Both methods have existed since **Java 5** and remain useful in modern Java:

- `Arrays.toString(array)` represents **an array and its direct elements**.
- `Arrays.deepToString(array)` represents **the recursive contents of an object array**, including subarrays across multiple levels.

Example:

```java
import java.util.Arrays;

int[] scores = {8, 9, 10};
System.out.println(Arrays.toString(scores));
// [8, 9, 10]

int[][] matrix = {
    {1, 2},
    {3, 4}
};
System.out.println(Arrays.deepToString(matrix));
// [[1, 2], [3, 4]]
```

If an array is printed simply by calling the `toString()` inherited from `Object`, the result is usually the class name along with the object's hash code, not the list of elements. `Arrays.toString` and `Arrays.deepToString` are designed to present array contents in an easily observable way.

**Note:** These two methods produce strings for display; they do not convert arrays into a recoverable storage format like JSON, CSV, or a data exchange protocol.

## 2. `Arrays.toString`: representing elements at the current level

`Arrays.toString` has overloads for primitive array types and reference arrays:

| Array type | How to call |
| --- | --- |
| `boolean[]` | `Arrays.toString(booleanArray)` |
| `byte[]` | `Arrays.toString(byteArray)` |
| `char[]` | `Arrays.toString(charArray)` |
| `short[]` | `Arrays.toString(shortArray)` |
| `int[]` | `Arrays.toString(intArray)` |
| `long[]` | `Arrays.toString(longArray)` |
| `float[]` | `Arrays.toString(floatArray)` |
| `double[]` | `Arrays.toString(doubleArray)` |
| Reference array `Object[]` | `Arrays.toString(objectArray)` |

Example:

```java
import java.util.Arrays;

public class ArraysToStringDemo {
    public static void main(String[] args) {
        boolean[] enabled = {true, false, true};
        char[] letters = {'J', 'a', 'v', 'a'};
        double[] prices = {12.5, 18.0, 20.75};
        String[] names = {"An", "Bình", "Chi"};

        System.out.println(Arrays.toString(enabled));
        // [true, false, true]

        System.out.println(Arrays.toString(letters));
        // [J, a, v, a]

        System.out.println(Arrays.toString(prices));
        // [12.5, 18.0, 20.75]

        System.out.println(Arrays.toString(names));
        // [An, Bình, Chi]
    }
}
```

Elements are separated by a comma and a space. An empty array is represented as `[]`.

For reference arrays, each element is represented via its string value. A `null` element is printed as the text `null`; regular objects use their own `toString()` representation.

```java
Object[] values = {"Java", 42, null, Boolean.TRUE};

System.out.println(Arrays.toString(values));
// [Java, 42, null, true]
```

The method only **reads** the array to build the string; it does not sort, alter elements, or resize the array.

## 3. `Arrays.deepToString`: recursive representation of nested arrays

Multidimensional arrays in Java are actually **arrays containing arrays**. For example, `int[][]` is an array whose elements each have type `int[]`. If `Arrays.toString` is called on the outer array, the method only formats the direct elements; each subarray is still represented as a separate array object.

```java
import java.util.Arrays;

public class NestedArrayDemo {
    public static void main(String[] args) {
        int[][] matrix = {
            {1, 2},
            {3, 4}
        };

        System.out.println(Arrays.toString(matrix));
        // Các phần tử con có dạng như [I@...; không hiển thị các số bên trong.

        System.out.println(Arrays.deepToString(matrix));
        // [[1, 2], [3, 4]]
    }
}
```

`Arrays.deepToString(Object[])` descends into elements if an element is itself an array, then continues representing the contents at lower levels.

Example with a mixed array:

```java
Object[] data = {
    "report",
    new int[] {10, 20},
    new String[] {"draft", "approved"},
    new Object[] {"owner", new long[] {100L, 200L}}
};

System.out.println(Arrays.deepToString(data));
// [report, [10, 20], [draft, approved], [owner, [100, 200]]]
```

Points to remember:

- `deepToString` accepts a **reference array `Object[]`** at the outermost level.
- Primitive arrays can appear **inside** an object array and have their contents formatted recursively.
- An empty array at a level is represented by `[]`.
- Non-array elements still use their normal string representation.

### 3.1. Do not call `deepToString` directly for a one-dimensional primitive array

`int[]` is not `Object[]`; therefore the following snippet does not compile:

```java
int[] numbers = {1, 2, 3};

// Không biên dịch: int[] không thể truyền vào deepToString(Object[])
// System.out.println(Arrays.deepToString(numbers));
```

For a one-dimensional primitive array, use the corresponding overload of `Arrays.toString`:

```java
int[] numbers = {1, 2, 3};
System.out.println(Arrays.toString(numbers)); // [1, 2, 3]
```

Conversely, `int[][]` **can** be passed to `deepToString`, because the outer array type `int[][]` is a reference array type assignable to `Object[]`; each of its elements is an `int[]`.

## 4. Comparing results and choosing the right method

| Data | `Arrays.toString(...)` | `Arrays.deepToString(...)` |
| --- | --- | --- |
| `int[] {1, 2}` | `[1, 2]` | Not directly applicable |
| `String[] {"A", "B"}` | `[A, B]` | `[A, B]` |
| `int[][] {{1, 2}, {3, 4}}` | Represents each child `int[]` as an object string, typically in the form `[I@...` | `[[1, 2], [3, 4]]` |
| `Object[] {"A", new int[] {1, 2}}` | `[A, [I@...]` | `[A, [1, 2]]` |
| Empty array | `[]` | `[]` |

For a one-dimensional array containing strings or non-array objects, the two methods usually produce the same result. The difference becomes clear when there are **nested arrays**.

Practical rules:

- One-dimensional array: use `Arrays.toString`.
- Multidimensional array or object array containing subarrays: use `Arrays.deepToString`.
- Non-nested object array: using `toString` is sufficient; using `deepToString` is also fine if consistent formatting is desired for structures that might be nested.

Do not use `deepToString` mechanically for every case: choose according to the data structure and log-reading goal.

## 5. Handling null values, null elements, and empty arrays

The following three states are not the same:

1. **The array reference is `null`**: there is no array object.
2. **Empty array**: there is an array object, but it has no elements.
3. **Array containing `null` elements**: the array exists and has at least one position holding no object.

Example:

```java
import java.util.Arrays;

String[] noArray = null;
String[] empty = {};
String[] withNull = {null};

System.out.println(Arrays.toString(noArray));  // null
System.out.println(Arrays.toString(empty));    // []
System.out.println(Arrays.toString(withNull)); // [null]

Object[] nestedNull = {null, new int[] {1, 2}};
System.out.println(Arrays.deepToString(nestedNull));
// [null, [1, 2]]
```

Both methods represent an outermost `null` array reference as the text `null` if the appropriate overload receives that value. `deepToString` also represents inner `null` elements as the text `null`.

### 5.1. Calling `Arrays.toString(null)` may fail to compile

`Arrays.toString` has multiple overloads for different array types. When passing a `null` literal without a specific type, the compiler cannot choose a unique matching overload:

```java
// Có thể báo lỗi ambiguous method call:
// Arrays.toString(null);
```

Cast explicitly to the desired array type:

```java
System.out.println(Arrays.toString((int[]) null));    // null
System.out.println(Arrays.toString((Object[]) null)); // null
```

With `deepToString`, the single parameter has type `Object[]`, so you can write `Arrays.deepToString(null)`; in readable code, it is still good to use a typed variable or explicit cast if the context could be confusing.

## 6. Self-referential arrays: avoiding infinite recursion

An object array can contain itself or contain another array that leads back to it. Example:

```java
import java.util.Arrays;

public class CyclicArrayDemo {
    public static void main(String[] args) {
        Object[] values = new Object[2];
        values[0] = "root";
        values[1] = values;

        System.out.println(Arrays.deepToString(values));
        // [root, [...]]
    }
}
```

`Arrays.deepToString` detects cyclic references among the arrays being traversed and represents the back-reference with `[...]`, avoiding infinite recursion.

Indirect cyclic references are also handled:

```java
Object[] first = new Object[1];
Object[] second = new Object[1];

first[0] = second;
second[0] = first;

System.out.println(Arrays.deepToString(first));
// [[[...]]]
```

This is a useful detail when debugging array structures with repeated references. However, it does not mean every object graph is traversed deeply: the method only recurses through **elements that are arrays**. If an element is a regular object and its `toString()` recurses on itself, that behavior is determined by the object's class.

## 7. Custom elements: output also depends on `toString()`

For an `Object[]` array, both `toString` and `deepToString` must produce a representation for each non-array element. For user-defined objects, the result depends on that class's `toString()` method.

```java
import java.util.Arrays;

final class User {
    private final String username;
    private final int level;

    User(String username, int level) {
        this.username = username;
        this.level = level;
    }

    @Override
    public String toString() {
        return "User{username='" + username + "', level=" + level + "}";
    }
}

public class ObjectArrayDemo {
    public static void main(String[] args) {
        User[] users = {
            new User("an", 3),
            new User("binh", 5)
        };

        System.out.println(Arrays.toString(users));
        // [User{username='an', level=3}, User{username='binh', level=5}]
    }
}
```

If `toString()` is not overridden, `Object`'s default representation usually takes the form of class name and hash code, such as `User@...`. It does not automatically print the object's fields.

`deepToString` also **does not reflect deeply through an object's fields**. For example, if `User` has a field `int[] scores`, `deepToString(new Object[] {user})` still calls `user.toString()`; it does not automatically open the `scores` field to print the numbers.

If a complex object structure needs to be logged, define `toString()` purposefully or use a serializer/logging framework suited to the requirements. Avoid writing sensitive information such as passwords, tokens, or personal data into log strings.

## 8. Practical example: logging matrices and nested data

The following example simulates a computation result containing an integer matrix and mixed metadata:

```java
import java.util.Arrays;

public class MatrixLogDemo {
    public static void main(String[] args) {
        int[][] latencyByRegion = {
            {12, 15, 11},
            {20, 18, 17},
            {9, 10, 8}
        };

        Object[] diagnostic = {
            "service=checkout",
            "status=healthy",
            latencyByRegion,
            new String[] {"database", "cache"}
        };

        System.out.println("Ma trận: "
                + Arrays.deepToString(latencyByRegion));

        System.out.println("Chẩn đoán: "
                + Arrays.deepToString(diagnostic));
    }
}
```

Output:

```text
Ma trận: [[12, 15, 11], [20, 18, 17], [9, 10, 8]]
Chẩn đoán: [service=checkout, status=healthy, [[12, 15, 11], [20, 18, 17], [9, 10, 8]], [database, cache]]
```

In this example:

- `latencyByRegion` is an `int[][]`, so `deepToString` helps view all the rows.
- `diagnostic` is an `Object[]`, containing strings, a two-dimensional array, and a string array.
- `deepToString` goes deep through the subarrays, helping log the structure readably without nested loops.

In real systems, consider the array size and which data is allowed to be logged. A very large array can create a long string, increase memory overhead, and make logs hard to search. You can limit the number of elements or only log statistics when data is large.

## 9. Common mistakes

| Mistake | Cause | How to handle |
| --- | --- | --- |
| Using `array.toString()` to print contents | Arrays inherit `Object`'s default representation | Use `Arrays.toString(array)` |
| Using `Arrays.toString(matrix)` and expecting to see numbers in rows | Only formats top-level elements; subarrays remain objects | Use `Arrays.deepToString(matrix)` |
| Calling `deepToString(intArray)` with `int[]` | `int[]` is not `Object[]` | Use `Arrays.toString(intArray)` |
| Assuming `deepToString` traverses all fields of an object | The method only recurses through array elements | Define `toString()` yourself or use an appropriate serializer |
| Calling `Arrays.toString(null)` directly | Multiple overloads make the call ambiguous | Cast `(int[]) null`, `(Object[]) null`, or use a typed variable |
| Confusing a `null` array with an empty array | One has no array object, the other has length 0 | Check `array == null` and `array.length == 0` separately |
| Using the result to parse back into an array | This is a display format, not serialization | Use JSON, a binary format, or an appropriate data protocol |
| Logging large arrays without limits | Large output string, high memory cost, and hard to inspect | Limit the number of elements or log a summary |

## 10. Practice exercises

**Exercise 1 — Primitive arrays:** Create `int[]`, `double[]`, `char[]`, and `boolean[]` arrays. Use `Arrays.toString` to print each array. Test with an empty array and explain the result.

**Exercise 2 — Multidimensional arrays:** Create an `int[][]` with three rows of different lengths. Compare `Arrays.toString(matrix)` and `Arrays.deepToString(matrix)`. Why does only the second method display the contents of each row?

**Exercise 3 — Mixed arrays:** Create an `Object[]` containing a string, an `int[]`, a `String[]`, and a `null` element. Print using both methods and explain the difference.

**Exercise 4 — Cyclic references:** Create an `Object[]` that contains itself. Use `Arrays.deepToString` and observe the `[...]` notation. Try creating an indirect reference cycle through two arrays.

**Exercise 5 — Custom objects:** Create a `Product` class with a code and price. Override `toString()`, then place multiple `Product` instances in a `Product[]` and print with `Arrays.toString`. State why the result changes when the override is removed.

## 11. Key takeaways

- **`Arrays.toString`** prints the direct elements of an array; it has overloads for primitive arrays and object arrays.
- **`Arrays.deepToString`** goes deep through elements that are arrays, suitable for multidimensional arrays or `Object[]` containing subarrays.
- `int[]` uses `Arrays.toString`; `int[][]` can use `Arrays.deepToString` because the outer array is `Object[]`.
- A `null` array, an empty array, and an array containing `null` elements are three different cases; `Arrays.toString(null)` can cause overload ambiguity without casting.
- For regular object elements, the string depends on the object's `toString()`; `deepToString` does not automatically reflect through object fields.
- `deepToString` handles cyclic references between arrays using the `[...]` notation, yet the output of both methods remains only a **representation for reading**, not a serialization format.
