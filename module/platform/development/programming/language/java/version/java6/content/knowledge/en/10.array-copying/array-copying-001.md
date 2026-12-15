# Arrays.copyOf and Resizing Arrays

## 1. "Resizing" Actually Means Replacing the Array

A Java array has a fixed length once created. `Arrays.copyOf` does not stretch or shrink the existing array object itself; it creates **a new array**, copies the appropriate portion of the data, and returns a reference to the new array.

This is a useful tool when you need to:

- Keep an independent copy of the array's element slots.
- Create a longer array to have extra room.
- Take the leading portion of an array by creating a shorter copy.
- Trim a buffer down to the exact number of elements used before returning the result.

Fixed length is a property of the array object, while an array variable only holds a reference to that object. This distinction is described in [JLS Chapter 10 on Arrays](https://docs.oracle.com/javase/specs/jls/se25/html/jls-10.html).

The `Arrays.copyOf` methods have existed since Java 6 and are still used in modern Java. The examples below run on Java 17+.

## 2. Syntax and the Three Main Outcomes

For an integer array:

```java
int[] copied = Arrays.copyOf(original, newLength);
```

This is an illustrative syntax snippet; in a program, you need `import java.util.Arrays;`, an `original` array, and a valid `newLength`.

`newLength` is the **length of the resulting array**, not the number of elements to add and not the last index.

Suppose the source array is `[10, 20, 30]`:

| Call | Resulting array | What happens |
| --- | --- | --- |
| `Arrays.copyOf(source, 3)` | `[10, 20, 30]` | Creates a new array of the same length |
| `Arrays.copyOf(source, 5)` | `[10, 20, 30, 0, 0]` | Keeps the leading elements, pads with default values |
| `Arrays.copyOf(source, 2)` | `[10, 20]` | Keeps the first two elements, drops the tail from the copy |
| `Arrays.copyOf(source, 0)` | `[]` | Creates a valid empty array |

The rule can be expressed in terms of indices:

- The resulting array has exactly `newLength` elements.
- Indices from `0` up to before `min(source.length, newLength)` receive the corresponding values from the source.
- If the result is longer than the source, the remaining slots receive the default value.
- The source array is not modified by the copy operation itself.

The contract of the overloads for primitive and reference types is specified in the [Arrays.copyOf documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html#copyOf(int%5B%5D,int)).

### What Do the Extra Slots Contain?

| Element type | Value in new slots |
| --- | --- |
| `byte`, `short`, `int` | `0` |
| `long` | `0L` |
| `float` | `0.0f` |
| `double` | `0.0d` |
| `char` | Character with code 0, written as `'\u0000'` |
| `boolean` | `false` |
| Reference types such as `String`, `Student`, `int[]` | `null` |

These are the default values of Java array elements, according to [JLS §4.12.5](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.12.5). The character with code 0 is neither the digit character `'0'` nor a space.

Increasing the length of a `Student[]` does not automatically create new `Student` objects. The new slots only hold `null`; if you want objects in them, you must instantiate them separately.

## 3. Complete Runnable Example: Same Length, Longer, Shorter, and Reassignment

Save as `CopyOfLengthDemo.java`:

```java
import java.util.Arrays;

public class CopyOfLengthDemo {
    public static void main(String[] args) {
        int[] source = {10, 20, 30};

        int[] sameLength = Arrays.copyOf(source, source.length);
        int[] longer = Arrays.copyOf(source, 5);
        int[] shorter = Arrays.copyOf(source, 2);
        int[] empty = Arrays.copyOf(source, 0);

        System.out.println("source: " + Arrays.toString(source));
        System.out.println("same: " + Arrays.toString(sameLength));
        System.out.println("same object: " + (source == sameLength));
        System.out.println("longer: " + Arrays.toString(longer));
        System.out.println("shorter: " + Arrays.toString(shorter));
        System.out.println("empty length: " + empty.length);

        sameLength[0] = 99;
        System.out.println("source after editing copy: "
                + Arrays.toString(source));

        int[] alias = source;
        source = Arrays.copyOf(source, 4);

        System.out.println("source length: " + source.length);
        System.out.println("alias length: " + alias.length);

        alias[1] = 77;
        System.out.println("source after editing old array: "
                + Arrays.toString(source));
        System.out.println("old array: " + Arrays.toString(alias));

        String[] names = Arrays.copyOf(new String[] {"An"}, 3);
        System.out.println("names: " + Arrays.toString(names));

        boolean[] flags = Arrays.copyOf(new boolean[] {true}, 3);
        System.out.println("flags: " + Arrays.toString(flags));
    }
}
```

Compile and run:

```shell
javac CopyOfLengthDemo.java
java CopyOfLengthDemo
```

Stdout:

```text
source: [10, 20, 30]
same: [10, 20, 30]
same object: false
longer: [10, 20, 30, 0, 0]
shorter: [10, 20]
empty length: 0
source after editing copy: [10, 20, 30]
source length: 4
alias length: 3
source after editing old array: [10, 20, 30, 0]
old array: [10, 77, 30]
names: [An, null, null]
flags: [true, false, false]
```

Points to observe:

1. Copying with the same length still returns a new array. `source == sameLength` is `false`.
2. For `int[]`, modifying a slot of the copy does not modify the corresponding slot of the source.
3. The statement `source = Arrays.copyOf(source, 4)` changes the reference stored in the `source` variable.
4. The `alias` variable still holds the old array of length 3; it does not automatically switch to the new array.
5. Because the old array is still referenced, it continues to exist and can still be modified through `alias`.

You can visualize the reassignment like this:

```text
Before reassignment:
source ----+
           +----> old array [10, 20, 30]
alias -----+

After source = Arrays.copyOf(source, 4):
source ---------> new array [10, 20, 30, 0]
alias ----------> old array [10, 20, 30]
```

If you only call `Arrays.copyOf(source, 4);` and discard the return value, the `source` variable still points to the old array. The method does not automatically reassign the caller's variable.

## 4. Shortening Truncates the Tail, Rather Than Saving and Restoring

Consider this illustrative snippet:

```java
int[] original = {10, 20, 30};
int[] shortened = Arrays.copyOf(original, 2);
int[] expandedAgain = Arrays.copyOf(shortened, 3);
```

Result:

```text
original      = [10, 20, 30]
shortened     = [10, 20]
expandedAgain = [10, 20, 0]
```

The value `30` is not in `shortened`, so expanding that shortened copy cannot bring `30` back. The new slot is filled with `0`.

This does not mean the first call erased `30` from `original`. The source array still retains its data. However, if the application keeps only the truncated copy and has no other data source, `copyOf` does not save the dropped portion for you.

If you want to extract a middle slice, such as from index 1 up to before index 3, `copyOf` is not the API that directly expresses that intent: it always copies from the beginning. In that case, look at `Arrays.copyOfRange`.

## 5. Reference Arrays: New Array, Underlying Objects May Still Be Shared

With `int[]`, the copied values are integers. With `StringBuilder[]` or `Student[]`, the value in each slot is **a reference to an object**. `Arrays.copyOf` copies these references; it does not automatically create copies of individual objects.

This is a **shallow copy**.

Save as `CopyOfReferenceDemo.java`:

```java
import java.util.Arrays;

public class CopyOfReferenceDemo {
    public static void main(String[] args) {
        StringBuilder[] source = {new StringBuilder("A")};
        StringBuilder[] copied = Arrays.copyOf(source, 2);

        System.out.println("same array: " + (source == copied));
        System.out.println("same element: " + (source[0] == copied[0]));
        System.out.println("new slot is null: " + (copied[1] == null));

        copied[0].append("B");
        System.out.println("source element: " + source[0]);

        copied[0] = new StringBuilder("C");
        System.out.println("source after replacement: " + source[0]);
        System.out.println("copy after replacement: " + copied[0]);

        String[] names = {"An"};
        Object[] preservedType = Arrays.copyOf(names, 2);
        System.out.println("preserved String array: "
                + (preservedType.getClass() == String[].class));

        try {
            preservedType[1] = Integer.valueOf(7);
        } catch (ArrayStoreException e) {
            System.out.println("incompatible store rejected");
        }

        Object[] objectArray = Arrays.copyOf(names, 2, Object[].class);
        objectArray[1] = Integer.valueOf(7);
        System.out.println("explicit Object array: "
                + (objectArray.getClass() == Object[].class));
        System.out.println("object contents: "
                + Arrays.toString(objectArray));
    }
}
```

Compile and run:

```shell
javac CopyOfReferenceDemo.java
java CopyOfReferenceDemo
```

Stdout:

```text
same array: false
same element: true
new slot is null: true
source element: AB
source after replacement: AB
copy after replacement: C
preserved String array: true
incompatible store rejected
explicit Object array: true
object contents: [An, 7]
```

Distinguish two kinds of modifications:

- `copied[0].append("B")` mutates the object currently referenced by both arrays, so reading through `source[0]` also sees `AB`.
- `copied[0] = new StringBuilder("C")` replaces the reference value in one slot of the new array. The slot `source[0]` is not reassigned.

With `String[]`, strings are immutable objects, so there is no operation to mutate a string's contents in place like `StringBuilder.append`. Even so, the copying mechanism is still reference copying.

### Multidimensional Arrays Also Require Distinguishing Outer and Inner Layers

The following illustrative snippet uses `int[][]`:

```java
int[][] matrix = {{1, 2}, {3, 4}};
int[][] copied = Arrays.copyOf(matrix, 3);

copied[0][0] = 99;
```

After this snippet:

- `copied` is a new outer array of length 3.
- `matrix[0]` and `copied[0]` still point to the same `int[]` array, so `matrix[0][0]` is also `99`.
- `copied[2]` is `null`, not a new row filled with zeros.

If you need to isolate each row, you must copy the row arrays separately. If the rows also contain mutable objects, you must further decide whether to copy those objects as well. `copyOf` does not choose a deep-copy policy for your domain logic on its own.

## 6. Runtime Array Type and the Three-Parameter Overload

The final part of `CopyOfReferenceDemo` shows that a variable's type and the array object's actual type can differ.

With the two-parameter overload for reference arrays:

```java
String[] names = {"An"};
Object[] copied = Arrays.copyOf(names, 2);
```

The `copied` variable has the declared type `Object[]`, but the created object is still a `String[]`. Therefore, storing an `Integer` into this array is checked and rejected at runtime with an `ArrayStoreException`.

If you intentionally need an `Object[]` array, you can explicitly specify the resulting array type:

```java
Object[] copied = Arrays.copyOf(names, 2, Object[].class);
```

The third parameter is an **array type**, such as `Object[].class` or `String[].class`, not `Object.class` or `String.class`.

This overload does not convert the values of individual elements. For example:

```java
Number[] values = {Integer.valueOf(1), Double.valueOf(2.5)};
Integer[] integers = Arrays.copyOf(values, 2, Integer[].class);
```

This illustrative snippet throws `ArrayStoreException`: the copied `Double` is incompatible with an `Integer` slot. It does not automatically convert `2.5` to `2`. Only the elements that actually need to be copied must be storable in the target array type.

Similarly, `Arrays.copyOf(intArray, length)` still returns `int[]`; the method is not a tool for automatically converting `int[]` to `long[]` or boxing it into `Integer[]`.

## 7. Using It to Trim a Buffer to the Actual Element Count

In data processing, an array's length may represent **capacity**, while another variable represents the **number of elements used**.

Illustrative snippet:

```java
int[] buffer = new int[8];
int size = 0;

buffer[size++] = 42;
buffer[size++] = 0;
buffer[size++] = 17;

int[] result = Arrays.copyOf(buffer, size);
```

`buffer.length` is 8, but `size` is 3. The `result` array is `[42, 0, 17]`, with an exact length of 3.

Do not infer the number of used elements by counting nonzero values. In the example, `0` is real data. Nor does `Arrays.copyOf` automatically know the meaning of `size`; the caller must pass the exact length to keep.

If you pass `buffer.length` instead of `size`, the result retains the unused capacity as well. With reference data, the same mistake can introduce extra `null` values into the result.

### When Adding Many Elements

You can use `copyOf` to expand an array when capacity runs out. However, if every time you add one element you create a copy that is only 1 slot longer, building n elements requires copying a total of:

```text
0 + 1 + 2 + ... + (n - 1)
```

The amount of copying grows quadratically, O(n²). This is a consequence of how it is used, not something inherent to using `copyOf`.

When data grows many times, use an appropriate capacity-managing structure, such as `ArrayList` for reference elements, or a batch capacity-growth strategy for primitive arrays. You can still use `copyOf` once at the end to trim to the actual size.

Each copy requires a new array. During the transition from the old array to the new array, both may coexist; the memory cost is not merely the difference in length.

## 8. Exceptions and Common Usage Mistakes

| Case | What to understand |
| --- | --- |
| `newLength < 0` | Throws `NegativeArraySizeException` |
| Source array is `null` | Throws `NullPointerException`, even when requesting length 0 |
| `newLength == 0`, valid source | Creates a valid empty array |
| `newLength > source.length` | Valid; not an out-of-bounds error, extra slots are default-filled |
| Three-parameter target type cannot hold a copied element | Throws `ArrayStoreException` |
| Length is too large or memory is insufficient to allocate | Array creation is not guaranteed; may encounter `OutOfMemoryError` |

Other mistakes:

- **Confusing the new length with the increment.** To grow from 3 to 5, pass `5`, not `2`.
- **Ignoring the return value.** The source array does not resize itself.
- **Reassigning a parameter inside a method and expecting the caller's variable to change.** Java passes references by value; if a method creates a new array, it should return that array and let the caller receive it.
- **Assuming a shallow copy isolates all data.** You must account for nested objects and subarrays that remain shared.
- **Using `==` to check contents.** `==` checks whether two references point to the same array object. For one-dimensional arrays, use `Arrays.equals` when you want to compare element values.
- **Printing an array directly and struggling to read its contents.** Use `Arrays.toString` for one-dimensional arrays; for nested arrays, you can use `Arrays.deepToString`.

## 9. Choosing the Right Copy Operation

| Need | Usually appropriate tool |
| --- | --- |
| New array from the beginning of the source, possibly resized | `Arrays.copyOf` |
| New array from a range starting at a non-zero position | `Arrays.copyOfRange` |
| New copy of the same length and same array type | `clone()` or `Arrays.copyOf(source, source.length)` |
| Copy into an existing target array with specific source/target positions | `System.arraycopy` |
| Creating copies of mutable inner objects | Define object-copying logic yourself; copying the outer array once is not enough |

These tools differ in scope and how they handle indices. For the simple task of "keep the leading portion and create an array of length N", `Arrays.copyOf` expresses the intent directly.

## 10. Self-Check

1. What does `Arrays.copyOf(new int[] {4, 5}, 4)` produce? **`[4, 5, 0, 0]`.**
2. Does `Arrays.copyOf(new String[] {"A", "B"}, 3)` create an empty string in the last slot? **No; the last slot is `null`.**
3. Does copying with the same length return the source array itself? **No; it is a new array.**
4. What does trimming `[4, 5, 6]` down to length 1 and then expanding that trimmed copy to 3 produce? **`[4, 0, 0]`; the two dropped values are not automatically restored.**
5. Does copying a `Student[]` automatically create new `Student` instances? **No; corresponding slots initially hold the same object references.**
6. Does assigning a copied array from `String[]` to an `Object[]` variable automatically allow adding arbitrary objects? **No; with the two-parameter overload, the runtime array type is still `String[]`.**
