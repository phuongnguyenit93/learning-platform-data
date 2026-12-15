# Comparing Purpose Against System.arraycopy

## 1. Both Copy Elements, but Solve Different Needs

When working with arrays, we commonly encounter two needs:

- Creating a new array containing all or a slice of the source data.
- Writing a slice of data into an already existing target array at a specific position.

`Arrays.copyOf` and `Arrays.copyOfRange` are convenient for the first need. `System.arraycopy` directly expresses the second need.

Do not choose just because a method name includes "copy". First identify **who creates the target container, where the data starts in the target, and which parts of the target the application wants to preserve**.

Example:

```text
creating a new array:
source [A B C D] → new result [B C]

writing into an existing target:
source [A B C D]
          └─┘
target before [x x x x x x]
target after  [x x B C x x]
```

Both cases transfer elements B and C, but the second case must keep the `x` slots outside the written region. That is why the target-position parameter of `System.arraycopy` has its own purpose.

These APIs are still used in modern Java. This lesson uses examples running on Java 17 and later, without relying on obsolete behavior.

## 2. Selection Table by Purpose

| Characteristic | Arrays.copyOf | Arrays.copyOfRange | System.arraycopy |
| --- | --- | --- | --- |
| Creates a new resulting array | Yes | Yes | No, caller supplies target |
| Return value | New array | New array | `void` |
| Starting point in source | 0 | `from` | `srcPos` |
| Starting point in target | 0 | 0 | `destPos` |
| How size is specified | `newLength`: result length | `to - from`: result length | `length`: number of elements to transfer |
| Use when preserving the rest of an existing target | Not its direct role | Not its direct role | Appropriate |
| Shifting elements within the same array | Not directly | Not directly | Yes, including overlapping regions |

Quick selection examples:

- Want an independent copy of the container: `Arrays.copyOf(source, source.length)`.
- Want a slice from index 2 up to before index 5: `Arrays.copyOfRange(source, 2, 5)`.
- Want to place those three elements into a target starting at index 4: `System.arraycopy(source, 2, target, 4, 3)`.

Detailed contracts: [Arrays.copyOf and copyOfRange](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html), [System.arraycopy](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#arraycopy(java.lang.Object,int,java.lang.Object,int,int)).

## 3. Reading the Five Parameters of System.arraycopy Correctly

Method signature:

```java
public static void arraycopy(
        Object src, int srcPos,
        Object dest, int destPos,
        int length)
```

This is the API signature, not a declaration to copy into your program.

| Parameter | Role |
| --- | --- |
| `src` | Source array object |
| `srcPos` | Starting index to read from in the source |
| `dest` | Existing target array object |
| `destPos` | Starting index to write to in the target |
| `length` | Number of elements to copy |

For each `i` from 0 to `length - 1`, the corresponding positions are:

```text
src[srcPos + i] → dest[destPos + i]
```

Example:

```java
// Illustrative snippet; both arrays have been initialized.
System.arraycopy(source, 1, target, 2, 2);
```

This call takes two elements at source indices 1 and 2, and writes them into target indices 2 and 3. The final `2` is the **count**, not the ending bound of the source or target range.

Both array parameters have the declared type `Object` so that one signature can accept many kinds of arrays. That does not mean any `Object` is a valid argument: they must still be arrays of compatible types at runtime.

## 4. Complete Program: New Array and Existing Target Array

Save the file **ArrayCopyPurposeDemo.java**:

```java
import java.util.Arrays;

public class ArrayCopyPurposeDemo {
    public static void main(String[] args) {
        int[] source = {2, 4, 6, 8};

        int[] expanded = Arrays.copyOf(source, 6);
        int[] slice = Arrays.copyOfRange(source, 1, 3);

        int[] target = new int[6];
        Arrays.fill(target, -1);
        int[] targetAlias = target;
        System.arraycopy(source, 1, target, 2, 2);

        System.out.println("expanded: " + Arrays.toString(expanded));
        System.out.println("slice: " + Arrays.toString(slice));
        System.out.println("target: " + Arrays.toString(target));
        System.out.println("same target object: "
                + (targetAlias == target));
        System.out.println("alias sees write: " + targetAlias[2]);
        System.out.println("source: " + Arrays.toString(source));

        expanded[0] = 100;
        System.out.println("source after new copy edit: " + source[0]);

        int[] right = {1, 2, 3, 4, 5};
        System.arraycopy(right, 0, right, 1, 4);
        System.out.println("shift right: " + Arrays.toString(right));

        int[] left = {1, 2, 3, 4, 5};
        System.arraycopy(left, 1, left, 0, 4);
        System.out.println("shift left: " + Arrays.toString(left));
    }
}
```

Compile and run with JDK 17 or later:

```shell
javac ArrayCopyPurposeDemo.java
java ArrayCopyPurposeDemo
```

Stdout:

```text
expanded: [2, 4, 6, 8, 0, 0]
slice: [4, 6]
target: [-1, -1, 4, 6, -1, -1]
same target object: true
alias sees write: 4
source: [2, 4, 6, 8]
source after new copy edit: 2
shift right: [1, 1, 2, 3, 4]
shift left: [2, 3, 4, 5, 5]
```

### Observed Differences

`expanded` and `slice` are two new arrays. `expanded` is longer than the source, so it has two trailing zeros. `slice` starts again from index 0 in the result.

`System.arraycopy` does not reassign the `target` reference to a different array. It writes into the very array that `targetAlias` also points to, so that other reference sees the written data.

Target slots outside indices 2 and 3 still hold -1. There is no "clear the remaining slots" rule after the copy operation.

When the source and target are two different primitive arrays, writing to the target does not modify the source. In the two element-shifting examples, the source and target are intentionally the same array, so that array itself changes.

## 5. Overlapping Regions: No Need to Choose Loop Direction Manually

For the right-shift operation:

```text
before: [1 2 3 4 5]
read:    └─────┘       source indices 0..3
write:     └─────┘     target indices 1..4
after:  [1 1 2 3 4]
```

If you manually write a loop from left to right and overwrite directly in the same array, a newly written value can become the source for a later iteration, corrupting the data.

`System.arraycopy` supports overlapping regions within the same array. You can reason about it as if the source range were set aside before writing to the target. This is a rule about the outcome, not a guarantee that every call allocates an actual temporary array.

When shifting left, the last slot still retains its old value because it lies outside the written region. An application managing a buffer must also update the count of used elements. With reference arrays, after removing an element by shifting left, you often also need to assign `null` to the leftover slot to avoid retaining an unneeded reference.

Do not use `Arrays.copyOfRange` expecting an in-place shift: it returns a new array. If you want to use the new result, the caller must store or return that result.

## 6. Bounds Difference: arraycopy Does Not Pad Data

With `System.arraycopy`, the source range must have enough data and the target range must have enough space. You must ensure positions are non-negative, `length >= 0`, and both ranges fit within their respective arrays.

To check without integer-overflow addition, you can express it after validating positions as:

```text
length <= source.length - srcPos
length <= target.length - destPos
```

If source data is insufficient or target space is insufficient, the method reports a bounds error. It does not automatically:

- Extend the target array.
- Transfer fewer elements according to remaining capacity.
- Pad with 0 or `null` for missing source elements.
- Ignore the out-of-bounds portion.

Meanwhile:

- `Arrays.copyOf(source, newLength)` creates a result of the requested length; if longer than the source, it has default padding.
- `Arrays.copyOfRange(source, from, to)` can also pad when `to` exceeds the end of the source and `from` is still valid.
- Padding values are numeric 0 by type, `false` for boolean, code-0 char for `char`, or `null` for references.

Choosing to create a new array to grow is different from expecting the old array to resize itself. Java arrays have fixed length; assigning the result of `copyOf` to a variable only makes that variable point to a different array. References still holding the old array continue to see the old length.

## 7. Element Types and Partial Target Writes

`System.arraycopy` is not a tool for converting every element type:

- It does not automatically convert `int[]` to `long[]`, even though assigning a single `int` value to `long` is valid.
- It does not automatically box `int[]` to `Integer[]`.
- For reference arrays, each transferred element must be storable in the target array's actual runtime type.

An important point when the target already contains data: if a reference element is incompatible, the elements preceding it in the requested range may already have been written. Therefore, do not assume every copy failure leaves the target untouched.

Conversely, bounds errors or incompatible primitive array types are caught per contract before modifying the target. Do not merge these two situations into a single blanket conclusion "if there's an error, nothing changes."

## 8. Complete Program: Bounds, Types, and Partial Writes

Save the file **ArrayCopyFailureDemo.java**:

```java
import java.util.Arrays;

public class ArrayCopyFailureDemo {
    public static void main(String[] args) {
        int[] source = {1, 2, 3};
        int[] smallTarget = {9, 9};

        try {
            System.arraycopy(source, 0, smallTarget, 0, 3);
        } catch (IndexOutOfBoundsException e) {
            System.out.println("bounds error");
        }
        System.out.println("after bounds error: "
                + Arrays.toString(smallTarget));

        long[] longTarget = {-1L, -1L, -1L};
        try {
            System.arraycopy(source, 0, longTarget, 0, 3);
        } catch (ArrayStoreException e) {
            System.out.println("primitive type mismatch");
        }
        System.out.println("after primitive mismatch: "
                + Arrays.toString(longTarget));

        Object[] mixed = {"ok", 42, "later"};
        String[] strings = {"old0", "old1", "old2"};
        try {
            System.arraycopy(mixed, 0, strings, 0, 3);
        } catch (ArrayStoreException e) {
            System.out.println("reference element mismatch");
        }
        System.out.println("after reference mismatch: "
                + Arrays.toString(strings));
    }
}
```

Run:

```shell
javac ArrayCopyFailureDemo.java
java ArrayCopyFailureDemo
```

Stdout:

```text
bounds error
after bounds error: [9, 9]
primitive type mismatch
after primitive mismatch: [-1, -1, -1]
reference element mismatch
after reference mismatch: [ok, old1, old2]
```

In the final case, `"ok"` was successfully written to slot 0. The element `42` could not be assigned into `String[]`, so the operation stopped there and slots 1 and 2 retained their old data.

When target integrity matters, you can check compatibility or prepare the full result in a separate container before publishing it. Simply "catching the exception and continuing to use the target as the old data" can cause the application to use mixed data.

A separate container does not by itself create a transaction across multiple threads either. If there is concurrent data sharing, publishing the result and mutation rights still require proper coordination mechanisms.

## 9. Using Both API Groups Together When Concatenating Arrays

You do not have to pick a single API for an entire algorithm. For example, concatenating two arrays can use `copyOf` to create the resulting container, and then `arraycopy` to write the second segment:

```java
import java.util.Arrays;

// Member method, not a standalone program.
static int[] concatenate(int[] first, int[] second) {
    int totalLength = Math.addExact(first.length, second.length);
    int[] result = Arrays.copyOf(first, totalLength);
    System.arraycopy(second, 0, result, first.length, second.length);
    return result;
}
```

With `first = [3, 5]` and `second = [7, 9, 11]`, the result is `[3, 5, 7, 9, 11]`.

Each API has a clear role:

1. `Math.addExact` checks that adding the lengths does not overflow `int`.
2. `copyOf` allocates the result and places the first array at the beginning.
3. `arraycopy` places the second array at the exact position after the first array.

The method assumes both source arrays are non-`null`. Even if the addition does not overflow, allocation can still fail if the size exceeds the environment's memory limit.

An equivalent alternative is doing `new int[totalLength]` yourself and calling `arraycopy` twice. Which option is clearer depends on the algorithm; do not turn an expressive difference into a speed claim without measuring.

## 10. Copy Depth and Performance Are Two Separate Questions

Both API groups copy **element values**. For object arrays, element values are references, so they do not automatically create copies of individual objects.

Creating a new target array isolates the container's slots. It does not guarantee both sides are independent when mutating the state of shared element objects.

Regarding performance, consider the actual work:

- If a new resulting array is always needed, using `new` for the target before `arraycopy` still has allocation cost.
- If an appropriate buffer already exists, `arraycopy` lets you write directly into it.
- Reusing a target can reduce allocation, but requires managing old data, ownership, and whether other threads are using the target.
- Do not call `arraycopy` "always faster" just because it is a method on the `System` class; measure with your JDK, data sizes, and usage pattern.

Prioritize expressing the right intent and contract first. Optimization should not alter error handling or accidentally expose a shared container.

## 11. Common Mistakes When Switching APIs

| Mistake | Consequence |
| --- | --- |
| Using `to` from `copyOfRange` as `length` for `arraycopy` | Copies the wrong number of elements; the right count is `to - from` |
| Forgetting to allocate the target | Target may be `null` and cause `NullPointerException` |
| Expecting `arraycopy` to expand the target automatically | Bounds error |
| Writing into a target currently used elsewhere | That code sees overwritten data |
| Ignoring reference-element incompatibility errors | Target may already be partially modified |
| Using new-array creation instead of in-place shift but discarding the result | The active array does not change |
| Assuming switching APIs creates a deep copy | Element objects remain shared |

Example of correctly switching a range that lies entirely within the source:

```java
import java.util.Arrays;

// Illustrative snippet; 0 <= from <= to <= source.length.
int[] slice1 = Arrays.copyOfRange(source, from, to);

int[] slice2 = new int[to - from];
System.arraycopy(source, from, slice2, 0, to - from);
```

The condition `to <= source.length` here is critical. If the original version intentionally allowed `copyOfRange` to pad past the source, replacing it with an `arraycopy` call of the same count will no longer have equivalent behavior.

## 12. Practice Choosing the API

1. You need to return an array of the first four elements of the source. Choose the API that directly expresses the requirement and state what happens if the source has fewer than four elements.
2. You have a buffer of length 20, need to write three elements at position 10, and preserve all other slots. Identify the five parameters of `arraycopy`.
3. You need to insert an element into the middle of the active data region in an array with spare room. Sketch the region to shift right, then determine where to write the new element.
4. Given an `Object[]` source containing a string then an integer, predict the target `String[]` array after the copy fails.
5. Rewrite the array concatenation method using one allocation and two `arraycopy` calls; test the cases where one or both sources are empty.

The deciding question when choosing an API is: do you need a **new resulting array**, a **new sub-range**, or to **write into a specific region of an existing array**? Only after that do you examine bounds, element types, ownership, and error-handling paths.
