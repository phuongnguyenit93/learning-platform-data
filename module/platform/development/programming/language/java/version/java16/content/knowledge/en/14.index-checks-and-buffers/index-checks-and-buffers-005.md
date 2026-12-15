# Return Values of Index Checks and IndexOutOfBoundsException

## 1. What Do the Checking Methods Return?

The index-checking methods in `java.util.Objects` both validate a range and return a checked value that the caller can continue using. This keeps code concise and avoids repeating the same check expression.

The three commonly used methods have the following return semantics:

| Method | Return value when valid | Exception when invalid |
| --- | --- | --- |
| `Objects.checkIndex(index, length)` | `index` itself | `IndexOutOfBoundsException` |
| `Objects.checkFromToIndex(from, to, length)` | `from` itself | `IndexOutOfBoundsException` |
| `Objects.checkFromIndexSize(from, size, length)` | `from` itself | `IndexOutOfBoundsException` |

The `long` overloads were added in Java 16; the `int` overloads have the same return semantics and throw the same exception type.

Importantly, these methods do not return `length`, `toIndex`, `size`, or the upper bound of the range. They return the validated single index or lower bound. The caller retains the other values if needed further.

Example:

~~~java
import java.util.Objects;

long checkedIndex = Objects.checkIndex(requestedIndex, dataLength);
long checkedFrom = Objects.checkFromToIndex(from, to, dataLength);
long checkedStart = Objects.checkFromIndexSize(from, size, dataLength);
~~~

If a call completes normally, the return value already satisfies the corresponding boundary condition. Otherwise, the method throws an exception and returns no value to continue with.

Lesson objectives:

- Understand the exact return values of the three checking methods.
- Distinguish index, start point, size, and upper bound.
- Use return values directly when accessing or processing data.
- Understand `IndexOutOfBoundsException` and when it is thrown.
- Distinguish range errors from null errors or invalid business data.
- Handle exceptions at the appropriate API boundary and avoid depending on exception messages.

## 2. Return Value of checkIndex

`Objects.checkIndex(index, length)` checks a single element. The validity condition is:

\[
0 \le index < length
\]

When valid, the method returns the exact `index` value passed in:

~~~java
int index = Objects.checkIndex(requestedIndex, values.length);
String value = values[index];
~~~

Example with `long`:

~~~java
long index = Objects.checkIndex(requestedIndex, logicalLength);
~~~

There is no conversion or index normalization. If the input is 4 and valid, the result is also 4.

### Using Directly in Expressions

Because the method returns the index, you can place it directly where an index is required:

~~~java
String value = values[Objects.checkIndex(index, values.length)];
~~~

This style works well when the expression is short and readable. If the index is used in multiple places, store the result in a `checkedIndex` variable to make it clear that validation is complete.

With arrays, the `int` overload returns `int`, fitting array access syntax directly. The `long` overload returns `long`; if accessing an array afterward, you must ensure the value fits within the array's index range and then narrow to `int`.

~~~java
long checked = Objects.checkIndex(requestedIndex, (long) values.length);
String value = values[Math.toIntExact(checked)];
~~~

In the example, checking against the actual length of the array proves the index is non-negative and less than `values.length`; `Math.toIntExact` performs a checked narrowing conversion.

## 3. Return Value of checkFromToIndex

`Objects.checkFromToIndex(fromIndex, toIndex, length)` validates a half-open range:

\[
0 \le fromIndex \le toIndex \le length
\]

When valid, the method returns `fromIndex`, the checked lower bound.

~~~java
long checkedFrom =
    Objects.checkFromToIndex(from, to, dataLength);

long count = to - checkedFrom;
~~~

The return value is neither `to` nor `to - from`. If you need the upper bound, keep the `to` variable; if you need the element count, compute `to - checkedFrom` after the range has been validated.

Example processing a slice:

~~~java
import java.util.Objects;

class RangeReader {
    static void process(byte[] data, int from, int to) {
        int start = Objects.checkFromToIndex(from, to, data.length);

        for (int i = start; i < to; i++) {
            System.out.println(data[i]);
        }
    }
}
~~~

The loop begins at the checked value and stops before `to`, preserving the `[from, to)` semantics.

### Empty Ranges Still Return fromIndex

If `fromIndex == toIndex` and both bounds are within limits, the empty range is valid:

~~~java
long start = Objects.checkFromToIndex(8L, 8L, 10L);
System.out.println(start); // 8
~~~

The method still returns the lower bound `8`. It does not return `0` to represent the element count, even though the count of an empty range is `0`.

An important case is an empty range at the end:

~~~java
long end = Objects.checkFromToIndex(length, length, length);
~~~

The result is `length`. This value is valid as the lower bound of an empty range, though not a valid index for accessing an element.

## 4. Return Value of checkFromIndexSize

`Objects.checkFromIndexSize(fromIndex, size, length)` checks a region described by a start position and an element count.

Validity conditions:

\[
0 \le fromIndex \le length
\]

\[
0 \le size \le length - fromIndex
\]

When valid, the method returns `fromIndex`, not `size` or `fromIndex + size`.

~~~java
long checkedStart =
    Objects.checkFromIndexSize(from, size, dataLength);

long endExclusive = checkedStart + size;
~~~

After a successful check, `checkedStart + size` lies within `length`. If you want to express overflow-checked addition explicitly, you can use `Math.addExact` after the range is validated:

~~~java
long endExclusive = Math.addExact(checkedStart, size);
~~~

### Example Using the Return Value to Copy an Array Slice

~~~java
import java.util.Arrays;
import java.util.Objects;

class ByteSlices {
    static byte[] copy(byte[] source, int from, int size) {
        int checkedFrom =
            Objects.checkFromIndexSize(from, size, source.length);

        int endExclusive = checkedFrom + size;
        return Arrays.copyOfRange(source, checkedFrom, endExclusive);
    }
}
~~~

`checkedFrom` is the validated starting position. `size` remains the element count requested by the caller. The upper bound is computed after validation succeeds.

Do not confuse the return value with the checked element count. If you need the element count, use `size`; if you need the upper bound, compute it from the starting position and size after validation.

## 5. Why Do These Methods Throw IndexOutOfBoundsException?

If an index or range fails to meet the method's conditions, `Objects` throws `IndexOutOfBoundsException`.

Examples:

~~~java
Objects.checkIndex(-1, 5);              // Negative index.
Objects.checkIndex(5, 5);               // Index equals length.
Objects.checkFromToIndex(4, 3, 5);      // to less than from.
Objects.checkFromIndexSize(2, -1, 5);  // Negative size.
Objects.checkFromIndexSize(4, 2, 5);   // Range exceeds length.
~~~

When a call throws an exception:

- The method returns no value.
- Subsequent statements in the same execution flow do not run, unless the exception is caught at an appropriate place.
- The caller can let the exception propagate, catch it to convert to an error result, or translate it into an exception belonging to its own API contract.
- Data should not be accessed using unvalidated input values.

`IndexOutOfBoundsException` is an unchecked exception, a subclass of `RuntimeException`. Callers are not required to declare `throws` or catch the exception when calling these methods.

### Exceptions Are Thrown Immediately at the Check Step

~~~java
int checked = Objects.checkIndex(index, values.length);
use(values[checked]);
~~~

If the index is invalid, the first line throws an exception and the `use(...)` line never executes. This is the advantage of placing the check directly before the indexed operation.

## 6. Distinguishing Range Errors from Other Input Errors

Not every invalid input is an index error. Different kinds of problems may warrant different exception types.

| Situation | Common check | Common exception type |
| --- | --- | --- |
| Negative or out-of-bounds index | `Objects.checkIndex` | `IndexOutOfBoundsException` |
| Range outside region | `Objects.checkFromToIndex` or `checkFromIndexSize` | `IndexOutOfBoundsException` |
| Required object reference is null | `Objects.requireNonNull` | `NullPointerException` |
| Argument violates business rules | Check per method contract | Typically `IllegalArgumentException` |
| Resource not found | Lookup API or domain layer | Possibly `NoSuchElementException` or a custom exception |

Example:

~~~java
import java.util.Objects;

static byte read(byte[] data, long index) {
    Objects.requireNonNull(data, "data");

    long checked = Objects.checkIndex(index, (long) data.length);
    return data[Math.toIntExact(checked)];
}
~~~

If `data` is null, `requireNonNull` throws `NullPointerException` before checking the index. If `data` exists but the index is invalid, `checkIndex` throws `IndexOutOfBoundsException`.

Do not use `IndexOutOfBoundsException` to report every invalid input. Choose the exception that accurately indicates the violation so callers can understand and handle it appropriately.

## 7. Handling Exceptions at the Right Boundary

Checking methods are designed to report range errors right at the point of validation. You can let the exception propagate if the current method is not responsible for error translation.

Example internal method:

~~~java
static byte getByte(byte[] data, int index) {
    int checked = Objects.checkIndex(index, data.length);
    return data[checked];
}
~~~

The method does not need to catch and rethrow the same exception:

~~~java
static byte getByte(byte[] data, int index) {
    try {
        int checked = Objects.checkIndex(index, data.length);
        return data[checked];
    } catch (IndexOutOfBoundsException ex) {
        throw ex;
    }
}
~~~

The second snippet adds no useful behavior. Only catch an exception when there is real work to do, such as adding context at an API boundary or translating it into an error type specified by a public contract.

### Translating Exceptions at an API Boundary When Needed

~~~java
class RequestRangeException extends RuntimeException {
    RequestRangeException(String message, Throwable cause) {
        super(message, cause);
    }
}

class PublicRangeApi {
    static byte read(byte[] data, int index) {
        try {
            int checked = Objects.checkIndex(index, data.length);
            return data[checked];
        } catch (IndexOutOfBoundsException ex) {
            throw new RequestRangeException(
                "Requested byte position is outside the data",
                ex
            );
        }
    }
}
~~~

This example is only appropriate if the API intends to expose a custom exception. If `IndexOutOfBoundsException` already aligns with the method's contract, letting the original exception propagate is usually simpler.

Avoid catching `RuntimeException` too broadly just to turn all errors into a generic message; doing so can mask bugs or failures unrelated to range bounds.

## 8. Do Not Rely on Exception Messages

Do not inspect message text to determine exactly which parameter was wrong:

~~~java
try {
    Objects.checkIndex(index, length);
} catch (IndexOutOfBoundsException ex) {
    // Do not parse ex.getMessage() to drive business logic.
}
~~~

Message wording can vary across JDK versions or implementations. A stable contract should rely on:

- The exception type.
- The validity conditions documented in the API.
- The input values managed by the application itself.

If a UI needs to display a friendly error, construct the message from data already available in the application layer:

~~~java
static int checkedUserIndex(int index, int length) {
    try {
        return Objects.checkIndex(index, length);
    } catch (IndexOutOfBoundsException ex) {
        throw new IllegalArgumentException(
            "Index " + index + " is outside a collection of size " + length,
            ex
        );
    }
}
~~~

Only convert to `IllegalArgumentException` if the method's contract treats this as an invalid argument passed by the caller. If the method is designed as a collection access operation, `IndexOutOfBoundsException` may be the more natural choice.

## 9. Using Check Results to Write Less Repetitive Code

The return value allows validating and using an index in a single expression:

~~~java
byte value = data[Objects.checkIndex(index, data.length)];
~~~

Or storing it in a variable for reuse:

~~~java
int checkedIndex = Objects.checkIndex(index, data.length);

byte value = data[checkedIndex];
logAccess(checkedIndex);
~~~

For ranges:

~~~java
int checkedFrom = Objects.checkFromToIndex(from, to, data.length);

for (int i = checkedFrom; i < to; i++) {
    consume(data[i]);
}
~~~

For position and size:

~~~java
int checkedFrom = Objects.checkFromIndexSize(from, size, data.length);
int checkedTo = checkedFrom + size;

consumeRange(data, checkedFrom, checkedTo);
~~~

This style makes it clear that the start point has been checked. There is no need to rewrite the same condition in multiple places.

However, do not call the check repeatedly inside a loop if length and indices do not change. Checking once before starting the operation is usually clearer and more efficient.

## 10. Notes on Using int and long Overloads

The `int` overloads return `int`; the `long` overloads return `long`. The return type matches the chosen overload.

~~~java
int checkedInt = Objects.checkIndex(indexInt, lengthInt);

long checkedLong = Objects.checkIndex(indexLong, lengthLong);
~~~

Java selects the overload based on argument types. Do not rely on integer literals converting implicitly in certain contexts to guess which overload is chosen; use explicit variable types when controlling the index domain.

When the target API only accepts `int`, validate against the target structure's actual length before casting:

~~~java
long checked = Objects.checkIndex(requestedIndex, (long) array.length);
int arrayIndex = Math.toIntExact(checked);
byte value = array[arrayIndex];
~~~

The `long` overload is useful for validating inputs with a large domain. It does not extend the index limits of arrays or `ByteBuffer`.

## 11. Summary Table of Usage and Results

| Method | Condition | Return value | Range error |
| --- | --- | --- | --- |
| `checkIndex(index, length)` | `0 <= index < length` | `index` | `IndexOutOfBoundsException` |
| `checkFromToIndex(from, to, length)` | `0 <= from <= to <= length` | `from` | `IndexOutOfBoundsException` |
| `checkFromIndexSize(from, size, length)` | `0 <= from <= length` and `0 <= size <= length - from` | `from` | `IndexOutOfBoundsException` |

Points to remember:

- The return value is the validated input value, not the length.
- `checkFromToIndex` and `checkFromIndexSize` return the starting point, not the upper bound.
- Empty ranges can be valid and still return `from`.
- When invalid, an exception is thrown rather than returning a sentinel value.
- These methods do not perform null checks on data objects and do not validate domain rules beyond range bounds.

## 12. Practice Exercises

1. Write a method using `Objects.checkIndex` that returns the validated index. Explain whether the return value differs from the input index.
2. Call `checkFromToIndex(3, 7, 10)` and determine the return value, element count, and upper bound.
3. Call `checkFromIndexSize(3, 4, 10)` and explain why the method returns 3 rather than 4 or 7.
4. Write a snippet that directly uses the return value of `checkIndex` to access an array.
5. Try a negative index and observe `IndexOutOfBoundsException`. Explain why the access statement after the check does not run.
6. Compare a `data == null` error with an out-of-bounds index error. Use `requireNonNull` and `checkIndex` for their intended purposes.
7. Write a public API that translates `IndexOutOfBoundsException` into a custom domain exception while preserving the original exception as the cause.
8. Explain why you should not parse `getMessage()` of an exception.
9. Write an example using a `long` overload, then safely converting to `int` for an array.
10. For each method, record the return data type when calling the `int` overload versus the `long` overload.

## Key Takeaways

`Objects.checkIndex` returns the checked index itself; `checkFromToIndex` and `checkFromIndexSize` return `fromIndex` itself. They do not return the length, size, or upper bound of the range. When inputs are invalid, the methods throw `IndexOutOfBoundsException` and return no value for the caller to proceed with. Use the return value directly or store it in a `checkedIndex`/`checkedFrom` variable to indicate that validation succeeded. Distinguish range errors from null references and business-rule errors; use `requireNonNull` or an appropriate domain exception for those cases. Only catch exceptions when translating errors at an API boundary or adding context; do not catch and rethrow the exact same exception and do not depend on specific message wording. These are stable semantics of the `Objects` API in modern Java, including the `long` overloads introduced in Java 16.

**Official references:**

- [Java API – Objects.checkIndex](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/Objects.html#checkIndex(long,long))
- [Java API – Objects.checkFromToIndex](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/Objects.html#checkFromToIndex(long,long,long))
- [Java API – Objects.checkFromIndexSize](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/Objects.html#checkFromIndexSize(long,long,long))
- [Java API – IndexOutOfBoundsException](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/lang/IndexOutOfBoundsException.html)
- [Java API – Objects.requireNonNull](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/Objects.html#requireNonNull(T,java.lang.String))
