# Testing Invalid Indices, Empty Arrays, and Null Sources

## 1. Boundary Testing to Avoid Misunderstanding the Contract

An array-copying operation must not only work on normal data. Bugs often appear at the boundaries:

- Starting index equals the exact source length.
- Copy range has length 0.
- Ending index exceeds the tail of the source.
- Source is an empty array.
- Source is `null`.

These cases do not mean the same thing. In particular, **an empty array is a valid array object**, whereas `null` means there is no array object to use.

The goal of testing is to assert behavior according to the method's contract: which results are valid, which exceptions are expected, and which data must remain unchanged. You should not merely run a test, see an exception, and conclude every unusual index is invalid.

This lesson uses `Arrays.copyOf`, `Arrays.copyOfRange`, and several comparison cases with `System.arraycopy`. These APIs still apply in modern Java; the complete test program runs on Java 17+.

## 2. Write Down the Exact Conditions Before Writing Tests

### Arrays.copyOf

For a non-`null` source array:

```java
int[] copied = Arrays.copyOf(source, newLength);
```

This is a call template; matching variables are needed in a program.

- `newLength >= 0` is a valid result length in terms of sign.
- `newLength == 0` creates an empty array.
- `newLength > source.length` is permitted; extra slots receive default values.
- `newLength < 0` causes `NegativeArraySizeException`.
- A `null` source causes `NullPointerException`, even when the desired length is 0.

Do not impose a "new length must be within source length" rule on `copyOf`. If you write a test expecting an exception when increasing the length, that test is checking a requirement that does not belong to the API's contract.

### Arrays.copyOfRange

`Arrays.copyOfRange(source, from, to)` uses the half-open interval `[from, to)`: inclusive of `from`, exclusive of `to`.

For a non-`null` source, the key constraints are:

```text
0 <= from <= source.length
from <= to
result length = to - from
```

`to` may be greater than `source.length`; that is the padding case, not automatically an out-of-bounds error. The contract of the copy overloads is described in the [Arrays documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html).

Suppose `source = new int[] {3, 6, 9}`:

| Test case | Expected result |
| --- | --- |
| `copyOfRange(source, 0, 3)` | `[3, 6, 9]` |
| `copyOfRange(source, 3, 3)` | Empty array |
| `copyOfRange(source, 3, 5)` | `[0, 0]` |
| `copyOfRange(source, 1, 5)` | `[6, 9, 0, 0]` |
| `copyOfRange(source, -1, 1)` | `ArrayIndexOutOfBoundsException` |
| `copyOfRange(source, 4, 4)` | `ArrayIndexOutOfBoundsException` |
| `copyOfRange(source, 2, 1)` | `IllegalArgumentException` |

The `(4, 4)` case is very instructive: the requested range has length 0, yet the starting position is already outside the permitted bounds. **An empty range does not make arbitrary indices valid.**

## 3. An Empty Array Differs from null Even When Copying Zero Elements

Let:

```java
int[] empty = new int[0];
int[] missing = null;
```

Both variables have the same declared type `int[]`, but different states.

| Operation | With `empty` | With `missing` |
| --- | --- | --- |
| `Arrays.copyOf(source, 0)` | Valid empty array | `NullPointerException` |
| `Arrays.copyOf(source, 2)` | `[0, 0]` | `NullPointerException` |
| `Arrays.copyOfRange(source, 0, 0)` | Valid empty array | `NullPointerException` |
| `Arrays.copyOfRange(source, 0, 2)` | `[0, 0]` | `NullPointerException` |
| Reading `source.length` | Value 0 | `NullPointerException` |

Do not represent an empty source by writing `null` in a test. These two inputs must be tested separately because they represent two different contracts.

When calling a method with multiple overloads for different array types, an untyped `null` literal can prevent the compiler from resolving an overload. Use a typed variable such as `int[] missing = null;` or cast explicitly `(int[]) null` in tests. A compile-time overload-resolution error is different from a runtime exception.

## 4. Each Error Case Should Violate One Primary Condition

A good test helps the reader know why it failed.

For example, to test a starting position past a source of length 3, use `from = 4, to = 4`. The ordering condition `from <= to` still holds, so the error observed is the starting position.

To test a reversed range, use `from = 2, to = 1`. Neither value exceeds the source length; what is wrong is the range ordering.

Do not use a call like the following to test the `null` source rule specifically:

```java
Arrays.copyOfRange((int[]) null, -5, -10);
```

This snippet deliberately has multiple invalid arguments. If the contract does not guarantee check precedence, a test should not lock into one exception type just because one current JVM version checks that condition first.

With a `null` source, keep normal indices such as `0, 0`. With a negative length, use a non-`null` source. Separating them keeps tests clear and less coupled to implementation details.

## 5. Standalone Test Program Without External Libraries

The following program verifies both results and exception types. If any case fails, it throws `AssertionError` and does not print the PASS line.

Save as `ArrayCopyBoundaryChecks.java`:

```java
import java.util.Arrays;

public class ArrayCopyBoundaryChecks {
    private static int checks;

    private static void checkArray(
            String label, int[] expected, int[] actual) {
        if (!Arrays.equals(expected, actual)) {
            throw new AssertionError(label
                    + ": expected " + Arrays.toString(expected)
                    + ", actual " + Arrays.toString(actual));
        }
        checks++;
    }

    private static void expectThrows(
            String label,
            Class<? extends RuntimeException> expected,
            Runnable action) {

        try {
            action.run();
        } catch (RuntimeException actual) {
            if (!expected.isInstance(actual)) {
                throw new AssertionError(label
                        + ": expected " + expected.getSimpleName()
                        + ", actual " + actual.getClass().getSimpleName(),
                        actual);
            }
            checks++;
            return;
        }

        throw new AssertionError(label + ": expected an exception");
    }

    public static void main(String[] args) {
        int[] source = {3, 6, 9};
        int[] empty = new int[0];
        int[] missing = null;

        checkArray("copy empty to empty",
                new int[0], Arrays.copyOf(empty, 0));
        checkArray("expand empty",
                new int[] {0, 0}, Arrays.copyOf(empty, 2));
        checkArray("copy to zero",
                new int[0], Arrays.copyOf(source, 0));

        expectThrows("negative length", NegativeArraySizeException.class,
                () -> Arrays.copyOf(source, -1));
        expectThrows("null source with zero length", NullPointerException.class,
                () -> Arrays.copyOf(missing, 0));

        checkArray("full range",
                new int[] {3, 6, 9}, Arrays.copyOfRange(source, 0, 3));
        checkArray("empty range at end",
                new int[0], Arrays.copyOfRange(source, 3, 3));
        checkArray("padding from end",
                new int[] {0, 0}, Arrays.copyOfRange(source, 3, 5));
        checkArray("empty range on empty",
                new int[0], Arrays.copyOfRange(empty, 0, 0));
        checkArray("padding from empty",
                new int[] {0, 0}, Arrays.copyOfRange(empty, 0, 2));
        checkArray("end beyond source",
                new int[] {6, 9, 0, 0},
                Arrays.copyOfRange(source, 1, 5));

        expectThrows("negative start", ArrayIndexOutOfBoundsException.class,
                () -> Arrays.copyOfRange(source, -1, 1));
        expectThrows("start after end of source",
                ArrayIndexOutOfBoundsException.class,
                () -> Arrays.copyOfRange(source, 4, 4));
        expectThrows("reversed range", IllegalArgumentException.class,
                () -> Arrays.copyOfRange(source, 2, 1));
        expectThrows("null with empty range", NullPointerException.class,
                () -> Arrays.copyOfRange(missing, 0, 0));
        expectThrows("invalid start on empty",
                ArrayIndexOutOfBoundsException.class,
                () -> Arrays.copyOfRange(empty, 1, 1));

        checkArray("source unchanged",
                new int[] {3, 6, 9}, source);

        System.arraycopy(empty, 0, empty, 0, 0);
        checks++;

        expectThrows("arraycopy invalid start with zero length",
                IndexOutOfBoundsException.class,
                () -> System.arraycopy(source, 4, empty, 0, 0));
        expectThrows("arraycopy null with zero length",
                NullPointerException.class,
                () -> System.arraycopy(missing, 0, empty, 0, 0));

        System.out.println("PASS: " + checks + " checks");
    }
}
```

Compile and run:

```shell
javac ArrayCopyBoundaryChecks.java
java ArrayCopyBoundaryChecks
```

Stdout:

```text
PASS: 20 checks
```

Enabling `-ea` is not required: the example does not use the Java `assert` keyword, and instead explicitly throws `AssertionError` when expectations fail.

`expectThrows` checks via `expected.isInstance(actual)`, so it also accepts a subclass of the expected exception type. If no exception or a different exception type occurs, the test case fails.

The comparisons use `Arrays.equals`, not `==`. Two distinct array objects can still hold the same expected values.

## 6. Why Compare Against System.arraycopy?

The last three cases remind us that not every copying API shares the same boundary rules.

`System.arraycopy` copies into an existing target array and requires valid source and target ranges. For a copy length of 0:

- Copying from an empty array at position 0 to an empty array at position 0 is valid.
- A starting position beyond the array length is still invalid.
- A `null` source still causes `NullPointerException`.

The method's contract specifies index errors as `IndexOutOfBoundsException`; do not force tests to expect one specific subclass based only on the message from a single run. See [System.arraycopy](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#arraycopy(java.lang.Object,int,java.lang.Object,int,int)).

Do not copy-paste `copyOfRange` tests onto `arraycopy` expecting reads past the end to be padded as well. Each call must be tested according to its own contract.

## 7. Moving to JUnit Jupiter

When a project has JUnit Jupiter configured, the same cases can be expressed with `assertArrayEquals`, `assertThrows`, and `assertDoesNotThrow`.

The snippet below is a test class in a project with JUnit Jupiter, not a program run directly with the `java` command:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ArrayCopyBoundaryTest {
    @Test
    void emptySourceCanProducePadding() {
        int[] empty = new int[0];

        int[] copied = java.util.Arrays.copyOfRange(empty, 0, 2);

        assertArrayEquals(new int[] {0, 0}, copied);
    }

    @Test
    void nullSourceIsInvalidEvenForEmptyRange() {
        int[] source = null;

        assertThrows(NullPointerException.class,
                () -> java.util.Arrays.copyOfRange(source, 0, 0));
    }
}
```

`assertThrows` accepts the specified exception type or any of its subclasses. If you truly require an exact single class, JUnit has `assertThrowsExactly`; only use this stricter requirement when the contract under test guarantees it. These methods are described in [JUnit Jupiter Assertions](https://docs.junit.org/6.1.3/api/org.junit.jupiter.api/org/junit/jupiter/api/Assertions.html).

An exception-asserting test should put the call under test directly inside the lambda. Do not bundle unrelated operations inside, because another operation could throw the same exception type and let the test pass mistakenly.

For instance, a `null` source test should not just write `() -> source.length`: that exception comes from reading `length`, without ever proving the copy call was tested.

## 8. Testing Contents, Length, and Source Preservation

Checking only "does not throw" leaves out a lot of information.

For a valid call, you can verify:

- Exact expected length.
- Elements come from the right positions.
- Extra slots have the right default values if the contract allows padding.
- The source remains intact when using copy-creating methods such as `copyOf` or `copyOfRange`.

`assertArrayEquals` or the comparison in the standalone example already checks both length and the order of values. If you add a separate length check, use it when it makes failure messages clearer, not to pad test count.

With reference arrays, add corresponding cases for `null` in padding. A valid array containing a `null` element differs from the source reference itself being `null`.

If switching to `System.arraycopy`, do not assume every error leaves the target untouched. Element-type errors when copying reference arrays can leave the leading portion already copied. That is a different group of contracts from the invalid-index cases in this lesson.

## 9. Common Test-Writing Mistakes

| Mistake | Why the test is wrong | How to fix |
| --- | --- | --- |
| Expecting an error when `to > source.length` with `copyOfRange` | The API allows padding when the starting position is valid | Verify the padded contents |
| Testing only ordinary sources | Misses empty, end-boundary, and `null` cases | Choose cases right at the boundaries |
| Using a `null` source instead of an empty array | The two states have different contracts | Create `new int[0]` for empty cases |
| Violating multiple conditions and locking onto the first exception | May depend on an implementation's check order | Isolate each case to one primary condition |
| Catching `Exception` and treating it as passing | May mask an entirely different bug | Verify the expected exception type |
| Using `==` to check array contents | Compares references instead | Use element-wise array comparison |
| Asserting exact JDK error message text | Messages are not always a stable contract | Prefer exception type and data state |
| Placing a side-effecting/failing operation before the tested call | May test the wrong operation by mistake | Narrow the lambda to the exact call |

In real projects, prioritize testing the policies and index arithmetic you write yourself. If a wrapper function treats `null` as an empty source, that is the wrapper's own contract and must be named, documented, and tested separately; do not attribute that behavior to `Arrays.copyOf`.

## 10. Self-Check

1. Given a source of length 3, does `copyOfRange(source, 3, 3)` fail? **No; this is a valid empty range at the ending boundary.**
2. With that same source, is `copyOfRange(source, 4, 4)` valid because the range is empty? **No; the starting position already exceeds the source.**
3. Given an empty source, what does `copyOfRange(empty, 0, 2)` produce for `int[]`? **`[0, 0]`.**
4. With a `null` source, can requesting a length-0 result skip the error? **No; `NullPointerException` behavior must still be verified.**
5. Why should testing a negative new length use a non-`null` source? **To test only one primary invalid condition and avoid depending on error-detection order.**
6. Is a test that just catches any exception sufficient? **No; you must verify both the exact exception type and the exact operation throwing it.**
