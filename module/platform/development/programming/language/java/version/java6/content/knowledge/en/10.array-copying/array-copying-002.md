# Arrays.copyOfRange and Half-Open Index Ranges

## 1. What Does Copying an Array Range Do?

When you only need a portion of the data, such as the elements from position 2 up to before position 5, you can create a new array containing that range instead of writing a copy loop yourself.

`Arrays.copyOfRange(original, from, to)` takes the source array and two index bounds. The resulting array starts again at index 0; the source array is neither shortened nor structurally modified.

The key point is that the third parameter **is the ending bound**, not the element count and not the index of the last element included:

```text
requested range: [from, to)
                  ↑     ↑
             included  excluded

resulting array length = to - from
```

Example:

```text
source indices:  0    1    2    3    4
values:         10   20   30   40   50
                     └────────┘
                     [1, 4)

result:         20   30   40
new indices:     0    1    2
```

`copyOfRange(source, 1, 4)` takes indices 1, 2, and 3. The element at index 4 is not part of the range.

This API has existed since Java 6 and is still used in modern Java. The examples in this lesson can run on Java 17 and later. The official contract is at [Arrays.copyOfRange](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html#copyOfRange(int%5B%5D,int,int)).

## 2. Why Use the Range [from, to)?

The inclusive-start, exclusive-end representation makes calculations on contiguous ranges straightforward:

- The number of elements is `to - from`, without needing to add 1.
- Two ranges `[0, split)` and `[split, length)` combine to cover the entire array without duplicating the element at `split`.
- `[k, k)` is an empty range of length 0.
- A range from a position to the end of the array uses `to = source.length`, even though `source[source.length]` is not a valid element access.

Distinguish a **boundary marker** from an **element-access index**. The ending bound may equal the array length because that position itself is not read.

If a problem states "from index 2 to index 4, inclusive of both", translate it to `copyOfRange(source, 2, 5)`. Do not keep the number 4 as `to`.

## 3. Index Conditions and Default Padding

For a non-`null` source, the basic bounds must satisfy:

```text
0 <= from <= original.length
from <= to
```

A potentially surprising point: **`to` is allowed to be greater than `original.length`**. In that case, the new array still has length `to - from`; the portion beyond the source data is padded with the default value for the element type.

Example with source `[10, 20, 30, 40, 50]`:

| Call | Length | Result |
| --- | ---: | --- |
| `copyOfRange(a, 1, 4)` | 3 | `[20, 30, 40]` |
| `copyOfRange(a, 3, 5)` | 2 | `[40, 50]` |
| `copyOfRange(a, 3, 8)` | 5 | `[40, 50, 0, 0, 0]` |
| `copyOfRange(a, 2, 2)` | 0 | `[]` |
| `copyOfRange(a, 5, 5)` | 0 | `[]` |
| `copyOfRange(a, 5, 7)` | 2 | `[0, 0]` |

The last case is valid because `from` equals the source length. It does not read `a[5]`; the entire result is default-padded.

Conversely, `copyOfRange(a, 6, 6)` is invalid even though the requested length is 0: the starting bound already lies past the source length.

### Default Values Depend on the Element Type

| Element type | Padding |
| --- | --- |
| `byte`, `short`, `int`, `long` | Corresponding numeric zero |
| `float`, `double` | Corresponding `0.0` |
| `boolean` | `false` |
| `char` | Character with code 0 |
| Reference types such as `String`, `Integer`, custom classes | `null` |

`Integer[]` is a reference array, so it is padded with `null`, not an `Integer` object holding 0. The character with code 0 is also different from the character `'0'`, which has code 48.

Do not treat padding as data that existed in the source. When processing messages or reading data blocks, zero-padding can hide missing-data errors if the application ought to reject out-of-bounds ranges.

## 4. Mapping Source Positions to the Result

For a position `i` in the resulting array:

```text
corresponding source position = from + i
```

If that source position is still within the array, the value is copied. If it is past the end of the source, the result position receives the default value.

Example `copyOfRange(a, 3, 8)`:

| Result index | Corresponding source position | Value |
| ---: | ---: | --- |
| 0 | 3 | 40 |
| 1 | 4 | 50 |
| 2 | 5 | 0 from padding |
| 3 | 6 | 0 from padding |
| 4 | 7 | 0 from padding |

Therefore, do not reuse the source index when accessing the result. The element `a[3]` is at `result[0]`, not `result[3]`.

## 5. Complete Program: Normal Range, Empty Range, Padding, and Errors

Save the file **CopyOfRangeDemo.java**:

```java
import java.util.Arrays;

public class CopyOfRangeDemo {
    private static void showFailure(String label, Runnable action) {
        try {
            action.run();
            System.out.println(label + ": no error");
        } catch (RuntimeException e) {
            System.out.println(label + ": "
                    + e.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        int[] source = {10, 20, 30, 40, 50};
        int[] middle = Arrays.copyOfRange(source, 1, 4);

        System.out.println("middle: " + Arrays.toString(middle));
        System.out.println("middle length: " + middle.length);
        System.out.println("suffix: "
                + Arrays.toString(Arrays.copyOfRange(source, 3, 5)));
        System.out.println("padded: "
                + Arrays.toString(Arrays.copyOfRange(source, 3, 8)));
        System.out.println("empty: "
                + Arrays.toString(Arrays.copyOfRange(source, 2, 2)));
        System.out.println("end empty: "
                + Arrays.toString(Arrays.copyOfRange(source, 5, 5)));
        System.out.println("all padding: "
                + Arrays.toString(Arrays.copyOfRange(source, 5, 7)));

        middle[0] = 999;
        System.out.println("changed copy: " + Arrays.toString(middle));
        System.out.println("source: " + Arrays.toString(source));

        String[] words = {"A", "B"};
        System.out.println("reference padding: "
                + Arrays.toString(Arrays.copyOfRange(words, 1, 4)));

        boolean[] flags = {true};
        System.out.println("boolean padding: "
                + Arrays.toString(Arrays.copyOfRange(flags, 0, 3)));

        char[] chars = Arrays.copyOfRange(new char[] {'X'}, 0, 2);
        System.out.println("padded char code: " + (int) chars[1]);

        showFailure("negative from",
                () -> Arrays.copyOfRange(source, -1, 2));
        showFailure("from beyond length",
                () -> Arrays.copyOfRange(source, 6, 6));
        showFailure("reversed range",
                () -> Arrays.copyOfRange(source, 3, 2));
        showFailure("null source",
                () -> Arrays.copyOfRange((int[]) null, 0, 0));
    }
}
```

Compile and run:

```shell
javac CopyOfRangeDemo.java
java CopyOfRangeDemo
```

Stdout:

```text
middle: [20, 30, 40]
middle length: 3
suffix: [40, 50]
padded: [40, 50, 0, 0, 0]
empty: []
end empty: []
all padding: [0, 0]
changed copy: [999, 30, 40]
source: [10, 20, 30, 40, 50]
reference padding: [B, null, null]
boolean padding: [true, false, false]
padded char code: 0
negative from: ArrayIndexOutOfBoundsException
from beyond length: ArrayIndexOutOfBoundsException
reversed range: IllegalArgumentException
null source: NullPointerException
```

`middle[0] = 999` only changes the element of the resulting array. The source still keeps 20 at index 1 because the two arrays are different containers.

The `showFailure` helper is only for observing the example. You should not catch every `RuntimeException` and continue like that for business error handling unless recoverability is established.

## 6. Understanding the Exceptions Correctly

Common independent cases:

| Situation | Exception |
| --- | --- |
| `from < 0` | `ArrayIndexOutOfBoundsException` |
| `from > original.length` | `ArrayIndexOutOfBoundsException` |
| `from > to` | `IllegalArgumentException` |
| `original == null` | `NullPointerException` |
| Requested target reference array type cannot hold a copied element | `ArrayStoreException` |

If a single call violates multiple conditions simultaneously, do not design your program around which condition is detected first. Validate your application's input contract properly.

Distinguish these two cases clearly:

- `to > original.length` is a case that can be default-padded.
- `from > original.length` is an invalid starting bound.

Do not infer from `copyOfRange` allowing `to` past the end that every API with `from/to` parameters allows this as well. Using the same interval notation does not imply the same boundary-handling policy.

## 7. A New Array Does Not Mean New Objects

For primitive arrays such as `int[]`, elements are primitive values. For object arrays, elements are references. `copyOfRange` copies the references into a new array; it does not automatically create independent copies of each object.

This is a shallow copy:

```text
source array ── element 0 ──┐
                            ├── same Box object
new array    ── element 0 ──┘
```

The following two operations are different:

- Replacing `copy[0]` with another object changes only the slot in the new array.
- Modifying `copy[0].value` mutates the object currently referenced by both arrays.

For two-dimensional arrays, each element of the outer array is also a reference to a subarray. Copying a range of the outer array does not automatically copy each inner row.

### Declared Type and Actual Array Type

With the three-parameter version for reference arrays, the actual array type of the result matches the source. If a variable has type `Number[]` but points to an `Integer[]`, the copy is still an `Integer[]`.

The four-parameter version lets you request a resulting array type, such as `Number[].class`. It still copies references and still requires the source elements to be compatible with the target type. See [copyOfRange for reference arrays](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html#copyOfRange(U%5B%5D,int,int,java.lang.Class)).

## 8. Complete Program: Shared References and Actual Type

Save the file **ReferenceRangeDemo.java**:

```java
import java.util.Arrays;

public class ReferenceRangeDemo {
    static class Box {
        int value;

        Box(int value) {
            this.value = value;
        }
    }

    public static void main(String[] args) {
        Box[] original = {new Box(10), new Box(20)};
        Box[] copy = Arrays.copyOfRange(original, 0, 1);

        System.out.println("different arrays: " + (original != copy));
        System.out.println("same first object: "
                + (original[0] == copy[0]));

        copy[0].value = 99;
        System.out.println("original object value: " + original[0].value);

        copy[0] = new Box(7);
        System.out.println("original after replacement: "
                + original[0].value);
        System.out.println("copy after replacement: " + copy[0].value);

        int[][] matrix = {{1, 2}, {3, 4}};
        int[][] rows = Arrays.copyOfRange(matrix, 0, 1);
        rows[0][0] = 8;
        System.out.println("original matrix value: " + matrix[0][0]);

        Number[] numbers = new Integer[] {1, 2, 3};
        Number[] sameType = Arrays.copyOfRange(numbers, 0, 2);
        System.out.println("default runtime type: "
                + sameType.getClass().getTypeName());

        try {
            sameType[0] = 1.5;
        } catch (ArrayStoreException e) {
            System.out.println("storing Double: "
                    + e.getClass().getSimpleName());
        }

        Number[] wider = Arrays.copyOfRange(
                numbers, 0, 2, Number[].class);
        wider[0] = 1.5;
        System.out.println("requested runtime type: "
                + wider.getClass().getTypeName());
        System.out.println("wider contents: " + Arrays.toString(wider));

        Number[] mixed = {1, 2.5};
        try {
            Arrays.copyOfRange(mixed, 0, 2, Integer[].class);
        } catch (ArrayStoreException e) {
            System.out.println("incompatible requested type: "
                    + e.getClass().getSimpleName());
        }
    }
}
```

Run:

```shell
javac ReferenceRangeDemo.java
java ReferenceRangeDemo
```

Stdout:

```text
different arrays: true
same first object: true
original object value: 99
original after replacement: 99
copy after replacement: 7
original matrix value: 8
default runtime type: java.lang.Integer[]
storing Double: ArrayStoreException
requested runtime type: java.lang.Number[]
wider contents: [1.5, 2]
incompatible requested type: ArrayStoreException
```

The two `ArrayStoreException` cases occur for reasons at different times:

- `sameType` is created successfully, but assigning a `Double` into `Integer[]` fails afterward.
- Copying from `mixed` to `Integer[]` fails during the copy operation itself because the element `2.5` cannot be stored in the target array.

Requesting `Number[].class` creates a wider container; it does not turn the existing `Integer` elements into objects of another type.

## 9. When Business Logic Requires Strict Slicing

If you are splitting a data packet and require every element of the slice to be present in the source, default padding may be undesirable. In that case, you should also check `to <= source.length` before copying.

Example utility method placed inside an application class:

```java
import java.util.Arrays;
import java.util.Objects;

// Member method, not a standalone program.
static int[] strictSlice(int[] source, int from, int to) {
    Objects.requireNonNull(source, "source");
    Objects.checkFromToIndex(from, to, source.length);
    return Arrays.copyOfRange(source, from, to);
}
```

[`Objects.checkFromToIndex`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Objects.html#checkFromToIndex(int,int,int)) checks that the range lies completely within bounds. Thus `strictSlice(source, 3, 8)` rejects a source of length 5, whereas `Arrays.copyOfRange(source, 3, 8)` produces padding. This is an additional input policy of the utility method.

With externally supplied data, you also need to cap the result size reasonably. A very large `to` bound can request allocation of a huge array; allowing default padding does not make the operation memory-free.

## 10. Choosing the Right Operation and Avoiding Off-by-One Errors

| Need | Appropriate operation |
| --- | --- |
| Create a new array from a range starting at `from` | `Arrays.copyOfRange` |
| Create a new array from the start of the source with a desired length | `Arrays.copyOf` |
| Write a range into an existing target array | `System.arraycopy` |

`copyOfRange` creates the resulting array itself. Do not pass a target array or target position as with `System.arraycopy`.

Common mistakes:

- Using `to = source.length - 1` when you want to go to the end, dropping the last element.
- Using `to = count` when the requirement is "take `count` elements starting at `from`". The right bound is `from + count`, after checking arithmetic and bounds.
- Assuming `from == to` is always valid, even when `from` is already out of the allowed range.
- Assuming an out-of-bounds `to` always throws an exception, thereby accidentally accepting truncated data because it gets padded with 0 or `null`.
- Confusing the resulting array with a view sharing the source array's elements. The container is new; referenced objects may still be shared.
- Repeatedly copying large slices inside a loop when you only need to read them. Every call creates a new container; if an independent array is not needed, you can pass the source along with bounds to process directly according to your application's design.

To compute `from + count` safely with external values, you can check beforehand `count >= 0`, `0 <= from <= source.length`, and `count <= source.length - from` when padding is disallowed. This check avoids adding first and only discovering integer overflow afterward.

## 11. Practice

Given `int[] a = {4, 8, 12, 16};`, predict the result before running:

| Call | Question |
| --- | --- |
| `copyOfRange(a, 1, 3)` | Which indices are taken? |
| `copyOfRange(a, 2, 6)` | How many real elements and how many padding elements? |
| `copyOfRange(a, 4, 4)` | Why does it not access `a[4]`? |
| `copyOfRange(a, 4, 6)` | Where does the entire result come from? |
| `copyOfRange(a, 5, 5)` | Is a length-0 range enough to make the call valid? |

Answers:

1. `[8, 12]`, taking indices 1 and 2.
2. `[12, 16, 0, 0]`, two source elements and two padding elements.
3. `[]`, because the range is empty and a starting bound equal to the source length is permitted.
4. `[0, 0]`, both positions are padding.
5. Throws `ArrayIndexOutOfBoundsException`, because the starting bound exceeds the source length.

Next, try the same requests with `Integer[]` to observe `null` padding, and with an array of mutable objects to distinguish copying the container from copying the objects.
