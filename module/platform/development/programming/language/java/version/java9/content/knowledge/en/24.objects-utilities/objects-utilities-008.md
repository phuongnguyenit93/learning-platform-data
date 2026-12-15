# Applying Java 9 `int` Overloads in Method Contracts

Starting in Java 9, `java.util.Objects` provides three index- and range-checking methods for `int`: `checkIndex`, `checkFromToIndex`, and `checkFromIndexSize`. They help methods validate index arguments right at the API boundary, clearly express validity conditions, and avoid writing error-prone comparisons manually.

All three methods return the validated starting index if valid; if the condition is not satisfied, they throw `IndexOutOfBoundsException`. They only check relationships among integers, do not access arrays or collections, and do not replace null reference checks.

## 1. Why Should Indices Be Checked in Method Contracts?

When a method receives `index`, `fromIndex`, `toIndex`, or `size`, callers need to know the accepted value domain. For example, an element-reading method has the contract `0 <= index < length`; a range-copying method has the contract `0 <= from <= to <= length`.

If every method writes its own condition, it is very easy to confuse `<` with `<=`, forget empty range cases, or compute `from + size` and hit integer overflow. The helpers in `Objects` centralize these common rules.

```java
public int elementAt(int index) {
    Objects.checkIndex(index, values.length);
    return values[index];
}
```

The check makes the method's input precondition explicit. If `index` is invalid, the error is reported immediately before accessing the element.

## 2. `Objects.checkIndex(int index, int length)`

This method checks a single index:

```java
int checkedIndex = Objects.checkIndex(index, length);
```

Validity condition:

\[0 \leq index < length\]

- `index` must be greater than or equal to `0`.
- `index` must be strictly less than `length`.
- If valid, the method returns `index` itself.
- If invalid, the method throws `IndexOutOfBoundsException`.

Example:

```java
int[] scores = {70, 80, 90};
int index = Objects.checkIndex(1, scores.length);
System.out.println(scores[index]);
```

Output:

```text
80
```

For an array of length `3`, valid indices are `0`, `1`, `2`. Index `3` is already out of range because the last index is always `length - 1`. When `length` is `0`, no element index is valid.

Because the method returns the validated index, it can be used directly inside an expression:

```java
return values[Objects.checkIndex(index, values.length)];
```

## 3. `Objects.checkFromToIndex(int fromIndex, int toIndex, int length)`

This method checks a range described by a start position and an end position:

```java
int checkedFrom = Objects.checkFromToIndex(fromIndex, toIndex, length);
```

Validity condition:

\[0 \leq fromIndex \leq toIndex \leq length\]

The range is represented by the **start-inclusive, end-exclusive** convention: `[fromIndex, toIndex)`. The method returns `fromIndex` if valid; otherwise, it throws `IndexOutOfBoundsException`.

Example with an array of length `5`:

| Range | Valid? | Element count |
| --- | --- | ---: |
| `[0, 3)` | Yes | 3 |
| `[2, 5)` | Yes | 3 |
| `[2, 2)` | Yes | 0 |
| `[5, 5)` | Yes | 0 |
| `[3, 2)` | No | — |
| `[-1, 2)` | No | — |
| `[1, 6)` | No | — |

Allowing `fromIndex == toIndex` is very useful: it is a valid empty range. When both equal `length`, the empty range sits immediately after the last element and is still valid.

Example usage in a method returning a copy of a range:

```java
static int[] copyRange(int[] values, int fromIndex, int toIndex) {
    Objects.requireNonNull(values, "values");
    Objects.checkFromToIndex(fromIndex, toIndex, values.length);
    return Arrays.copyOfRange(values, fromIndex, toIndex);
}
```

The method validates both the ordering of the endpoints and the upper bound of the array. It does not copy data itself; the copy operation is still performed by `Arrays.copyOfRange`.

## 4. `Objects.checkFromIndexSize(int fromIndex, int size, int length)`

This method checks a range by start position and element count:

```java
int checkedFrom = Objects.checkFromIndexSize(fromIndex, size, length);
```

Equivalent validity conditions:

\[0 \leq fromIndex \leq length\]

\[0 \leq size \leq length - fromIndex\]

The checked range corresponds to `[fromIndex, fromIndex + size)`. If valid, the method returns `fromIndex`; otherwise, it throws `IndexOutOfBoundsException`.

Example with `length = 5`:

| `fromIndex` | `size` | Corresponding range | Valid? |
| ---: | ---: | --- | --- |
| 0 | 3 | `[0, 3)` | Yes |
| 2 | 3 | `[2, 5)` | Yes |
| 5 | 0 | `[5, 5)` | Yes |
| 4 | 2 | `[4, 6)` | No |
| -1 | 1 | `[-1, 0)` | No |
| 2 | -1 | `[2, 1)` | No |

### Why Is the `fromIndex + size` Variant Useful?

Many APIs accept a start position and a length instead of two endpoints. If you check manually using:

```java
if (fromIndex < 0 || size < 0 || fromIndex + size > length) {
    throw new IndexOutOfBoundsException();
}
```

the addition `fromIndex + size` can overflow `int`. Upon overflow, the result can become negative or smaller than the true mathematical value, causing the comparison to let invalid input pass.

`checkFromIndexSize` checks according to the relation `size <= length - fromIndex` after validating the bounds. This approach avoids relying on addition that can overflow.

Example:

```java
Objects.checkFromIndexSize(
    1_500_000_000,
    1_000_000_000,
    Integer.MAX_VALUE
);
```

The range above is invalid and the method throws `IndexOutOfBoundsException`, even though adding the first two arguments using `int` would overflow.

## 5. Comparing the Three `int` Overloads

| Method | Input data | Primary condition | Return value |
| --- | --- | --- | --- |
| `checkIndex(index, length)` | A single index | `0 <= index < length` | `index` |
| `checkFromToIndex(from, to, length)` | Two endpoints | `0 <= from <= to <= length` | `from` |
| `checkFromIndexSize(from, size, length)` | Start position and count | `0 <= from <= length` and `0 <= size <= length - from` | `from` |

How to choose:

- Accessing a single element only: `checkIndex`.
- API receives an inclusive start and exclusive end: `checkFromToIndex`.
- API receives a start position and an element count: `checkFromIndexSize`.

Do not convert parameters arbitrarily just to use a different helper. Pick the overload that directly matches how the method contract describes the range.

## 6. Using in API Contracts

### Checking Indices Before Reading or Writing

```java
public int get(int index) {
    return elements[Objects.checkIndex(index, elements.length)];
}

public void set(int index, int value) {
    elements[Objects.checkIndex(index, elements.length)] = value;
}
```

Checking at the beginning of the method makes the contract of `get` and `set` clear: the index must point to an existing element.

### Checking a Range by Two Endpoints

```java
public int[] slice(int fromIndex, int toIndex) {
    Objects.checkFromToIndex(fromIndex, toIndex, elements.length);
    return Arrays.copyOfRange(elements, fromIndex, toIndex);
}
```

The contract accepts empty ranges and forbids `toIndex` from exceeding the source length.

### Checking a Range by Size

```java
public void readInto(
        int[] destination,
        int sourceOffset,
        int destinationOffset,
        int size) {
    Objects.requireNonNull(destination, "destination");
    Objects.checkFromIndexSize(sourceOffset, size, elements.length);
    Objects.checkFromIndexSize(destinationOffset, size, destination.length);
    System.arraycopy(elements, sourceOffset, destination, destinationOffset, size);
}
```

The method independently checks the source range and the destination range before copying. Both ranges must have enough space for the same `size` elements.

### Checking and Returning the Validated Index

Because the helpers return `index` or `fromIndex`, they can be embedded in a return expression or subsequent call. However, in complex methods, calling the check as a separate statement often makes it easier for readers to see the contract condition.

## 7. Null Handling and Exception Types

The `check...` methods only take integer values. They do not check the array or collection reference you intend to access.

Example:

```java
Objects.checkIndex(index, values.length);
```

If `values` is `null`, the expression `values.length` causes `NullPointerException` before `checkIndex` is called. When the contract needs a clear null message, check separately:

```java
Objects.requireNonNull(values, "values");
Objects.checkIndex(index, values.length);
```

Distinguish the two error types:

- `NullPointerException`: an input reference required to be non-null is null.
- `IndexOutOfBoundsException`: an integer index or range lies outside the valid domain.

Do not catch `IndexOutOfBoundsException` and proceed to access using the original index. If the input violates the contract, let the error propagate or translate it to a domain exception at the API boundary when the public contract requires it.

## 8. Complete Example Running with Java 9 or Later

The following program illustrates all three helpers, empty ranges, checking source/destination regions, and a case where addition could overflow `int`.

```java
import java.util.Arrays;
import java.util.Objects;

public class Main {
    static int getAt(int[] values, int index) {
        Objects.requireNonNull(values, "values");
        Objects.checkIndex(index, values.length);
        return values[index];
    }

    static int[] copyRange(int[] values, int fromIndex, int toIndex) {
        Objects.requireNonNull(values, "values");
        Objects.checkFromToIndex(fromIndex, toIndex, values.length);
        return Arrays.copyOfRange(values, fromIndex, toIndex);
    }

    static void copyInto(
            int[] source,
            int fromIndex,
            int size,
            int[] destination,
            int destinationIndex) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(destination, "destination");
        Objects.checkFromIndexSize(fromIndex, size, source.length);
        Objects.checkFromIndexSize(destinationIndex, size, destination.length);
        System.arraycopy(source, fromIndex, destination, destinationIndex, size);
    }

    public static void main(String[] args) {
        int[] values = {10, 20, 30, 40};
        int[] destination = new int[4];

        System.out.println(getAt(values, 2));
        System.out.println(Arrays.toString(copyRange(values, 1, 3)));

        copyInto(values, 1, 2, destination, 1);
        System.out.println(Arrays.toString(destination));

        try {
            getAt(values, 4);
        } catch (IndexOutOfBoundsException ex) {
            System.out.println("index rejected");
        }

        try {
            copyRange(values, 3, 2);
        } catch (IndexOutOfBoundsException ex) {
            System.out.println("range rejected");
        }

        try {
            copyInto(values, 3, 2, destination, 0);
        } catch (IndexOutOfBoundsException ex) {
            System.out.println("size rejected");
        }

        try {
            Objects.checkFromIndexSize(1_500_000_000, 1_000_000_000, Integer.MAX_VALUE);
        } catch (IndexOutOfBoundsException ex) {
            System.out.println("overflow-safe rejection");
        }
    }
}
```

Save as `Main.java`, compile and run with JDK 9 or later:

```bash
javac --release 9 Main.java
java Main
```

Exact stdout:

```text
30
[20, 30]
[0, 20, 30, 0]
index rejected
range rejected
size rejected
overflow-safe rejection
```

Explanation:

1. `getAt(values, 2)` reads the third element, which has value `30`.
2. `copyRange(values, 1, 3)` extracts the range `[1, 3)`, namely the two elements `20` and `30`.
3. `copyInto` checks both source and destination ranges before copying; the destination array becomes `[0, 20, 30, 0]`.
4. Index `4` is invalid for an array of length `4`.
5. The range with `fromIndex = 3`, `toIndex = 2` is out of order.
6. The range starting at `3` with size `2` exceeds an array of length `4`.
7. The large integer case is safely rejected without needing to allocate a huge array.

## 9. Limitations to Understand Properly

- The helpers validate integer bounds; they do not perform read, write, slice, or copy operations on data.
- They do not replace `Objects.requireNonNull` for input references.
- Checking an index does not guarantee the accessible object keeps the same size afterward. For mutable data structures shared across multiple threads, separate synchronization or thread-safe design is required.
- For APIs using `int` to represent indices and lengths, use the corresponding `int` overloads so the contract matches parameter types.
- Do not depend on the specific error message text of `IndexOutOfBoundsException`; check the exception type and validity conditions in the contract.
- Do not compute `fromIndex + size` manually before validation. Use `checkFromIndexSize` to avoid overflow bugs during the check step.

## 10. Common Mistakes

1. **Using `index <= length`.** The last element index is `length - 1`; use `checkIndex` to check the boundary accurately.
2. **Assuming `toIndex` is the last included position.** `checkFromToIndex` uses an exclusive end range, so the range length is `toIndex - fromIndex`.
3. **Rejecting empty ranges.** `fromIndex == toIndex` is valid if within bounds; it represents a range with zero elements.
4. **Using `fromIndex + size` to check.** The addition can overflow `int`; choose `checkFromIndexSize`.
5. **Checking only the source range when copying.** The destination range also needs enough space; check both sides before operating.
6. **Forgetting null checks.** `values.length` on a null reference causes `NullPointerException` before the helper runs; use `requireNonNull` when a clear contract is needed.
7. **Confusing exception types.** Index boundary violations cause `IndexOutOfBoundsException`; null inputs cause `NullPointerException`.
8. **Thinking helpers guarantee safety when another thread modifies data.** The helper only checks values at the time of the call; it does not lock the collection or create an atomic transaction.

## 11. Takeaways

1. Java 9 adds three `int` index/range checking helpers in `java.util.Objects`.
2. `checkIndex(index, length)` validates a single element with condition `0 <= index < length`.
3. `checkFromToIndex(from, to, length)` validates a half-open range `[from, to)` with condition `0 <= from <= to <= length`.
4. `checkFromIndexSize(from, size, length)` validates a range by size and avoids potentially overflowing addition.
5. All three return `index` or `fromIndex` when valid and throw `IndexOutOfBoundsException` when invalid.
6. Check null separately with `Objects.requireNonNull`.
7. Place checks at method boundaries so input contracts are clear and maintainable.