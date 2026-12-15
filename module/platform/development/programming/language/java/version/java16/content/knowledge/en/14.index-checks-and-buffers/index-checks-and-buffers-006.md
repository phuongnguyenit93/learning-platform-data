# IndexOutOfBoundsException(long) and Message String Dependency Limits

Starting in Java 16, the **IndexOutOfBoundsException** class gained a constructor taking a **long** index. This change allows APIs and applications working with data regions whose indices or offsets exceed the **int** limit to pass the invalid value directly into the exception without lossy casting.

An important limitation accompanying the new constructor concerns the detail message: the Java documentation guarantees that the index is included in the message, but **does not specify the exact format of that string**. Therefore, code can use the message to aid human diagnosis, but should not parse the message string to extract the index, drive business logic, or form a contract between components.

Java 16 also added `long`-typed index and range-checking methods in **java.util.Objects**. This is the stable approach for boundary checks in APIs with large data regions. This knowledge continues to apply in modern Java, especially when working with storage abstractions or the Foreign Function & Memory API finalized in Java 22.

## 1. What Is IndexOutOfBoundsException?

**IndexOutOfBoundsException** is an unchecked exception in the `RuntimeException` hierarchy. It indicates that an index or data range lies outside the valid bounds of an object or data region.

Example:

~~~java
int[] values = {10, 20, 30};

int value = values[3]; // ArrayIndexOutOfBoundsException
~~~

The array has three elements, so valid indices are 0, 1, and 2. Accessing index 3 triggers an error.

Other APIs also throw `IndexOutOfBoundsException` when an index, offset, or range is invalid. This exception has two common constructor groups:

| Constructor | Purpose | Version |
| --- | --- | --- |
| IndexOutOfBoundsException() | Creates an exception with no detail message | Java 1.0 |
| IndexOutOfBoundsException(String) | Creates an exception with a caller-supplied message | Java 1.0 |
| IndexOutOfBoundsException(int) | Includes the out-of-bounds `int` index in the detail message | Java 9 |
| IndexOutOfBoundsException(long) | Includes the out-of-bounds `long` index in the detail message | Java 16 |

The constructor taking **long** is a new addition in Java 16. It is useful when an index comes from an API whose data domain is represented by `long`.

## 2. Why Is a long Constructor Needed?

Before Java 16, the index-accepting constructor of `IndexOutOfBoundsException` only accepted `int`. When an API managing a data region with `long` offsets encountered an invalid index, code had to format a string manually or cast to `int`.

Casting can lose data:

~~~java
long index = 3_000_000_000L;

int truncated = (int) index;
System.out.println(truncated); // -1294967296
~~~

The original value is larger than `Integer.MAX_VALUE`. When cast to `int`, the unrepresentable portion is lost and the result becomes a different, negative number. Creating an exception with the cast value produces misleading diagnostic information.

Since Java 16, you can pass it directly:

~~~java
long index = 3_000_000_000L;

throw new IndexOutOfBoundsException(index);
~~~

The `long` constructor preserves the original index value in the detail message. There is no need to cast to `int` or manually concatenate strings just to include the index in the message.

### Use Cases

This constructor is useful for APIs or abstractions with `long` indices or offsets, such as:

- A storage abstraction managing large data regions.
- A class reading files or data regions with `long` offsets.
- Native or mapped memory regions whose size is represented as `long`.
- APIs operating on `MemorySegment` in the modern Foreign Function & Memory API.

Java 16 added `long` range checks alongside this constructor. A major motivation was off-heap memory APIs needing to validate offsets and sizes beyond the `int` range. The Foreign Function & Memory API became standard in Java 22; when reading documentation or writing modern applications, use the standard API of your target JDK rather than older incubator versions.

## 3. The long Constructor Does Not Make Java Arrays Accept long Indices

It is necessary to distinguish the index type from the data structure's limits.

According to the Java Language Specification, Java array element access uses `int` indices. An array access expression with a `long` index is invalid and causes a compile-time error.

~~~java
int[] values = {10, 20, 30};
long index = 1L;

// int value = values[index]; // Compile-time error
~~~

Having a `long` constructor on `IndexOutOfBoundsException` does not change this rule. It only allows representing erroneous indices from APIs that accept `long` indices.

If an application API accepts `long` but ultimately accesses a Java array, it must validate the range first and then convert to `int`:

~~~java
static int get(int[] values, long index) {
    Objects.checkIndex(index, values.length);
    return values[(int) index];
}
~~~

After the check succeeds, `index` lies between 0 and `values.length - 1`. Because Java array lengths are represented by `int`, converting to `int` at the array access step is safe.

Do not cast before checking:

~~~java
static int unsafeGet(int[] values, long index) {
    int narrowed = (int) index;
    return values[narrowed];
}
~~~

If `index` exceeds the `int` range, casting can turn it into a different value. Checking after casting will no longer validate the original index.

## 4. Combining with Objects.checkIndex(long, long)

Java 16 added a `long` overload for **Objects.checkIndex**:

~~~java
long checkedIndex = Objects.checkIndex(index, length);
~~~

The valid range is the half-open interval:

\[
0 \le index < length
\]

The method:

- Returns `index` if the index is valid.
- Throws `IndexOutOfBoundsException` if `index` is negative, `index` is greater than or equal to `length`, or `length` is negative.
- Returns `long`, preserving the index type.

Example building an API that reads from a `long`-indexed data region:

~~~java
interface LongByteStore {
    long size();
    byte get(long index);
}

static byte read(LongByteStore store, long index) {
    long checked = Objects.checkIndex(index, store.size());
    return store.get(checked);
}
~~~

Here `LongByteStore` is an illustrative abstraction. Concrete APIs may represent a file, memory region, or another storage layer capable of accepting `long` offsets.

Using `Objects.checkIndex` centralizes boundary rules in a standard method, reducing the risk of inconsistent conditions written in different places.

## 5. Checking a Range with Objects.checkFromToIndex

When an API takes a start point and an end point, Java 16 provides the `long` overload:

~~~java
long checkedFrom = Objects.checkFromToIndex(fromIndex, toIndex, length);
~~~

The range is interpreted as:

\[
[fromIndex,\ toIndex)
\]

Validity condition:

\[
0 \le fromIndex \le toIndex \le length
\]

Where:

- `fromIndex` is included in the range.
- `toIndex` is the end bound and is excluded from the range.
- An empty range is allowed when `fromIndex` equals `toIndex`.
- `length` must be non-negative.

Example:

~~~java
static long checkedRangeStart(
        long fromIndex,
        long toIndex,
        long length) {

    return Objects.checkFromToIndex(fromIndex, toIndex, length);
}
~~~

Some cases:

| fromIndex | toIndex | length | Result |
| ---: | ---: | ---: | --- |
| 0 | 10 | 10 | Valid |
| 3 | 7 | 10 | Valid |
| 5 | 5 | 10 | Valid, empty range |
| -1 | 3 | 10 | Invalid |
| 8 | 7 | 10 | Invalid |
| 0 | 11 | 10 | Invalid |

Use this method when an API already has both `from` and `to` endpoints. Do not silently alter endpoint semantics if the API contract uses a closed range or another convention.

## 6. Checking Offset and Size with Objects.checkFromIndexSize

When an API takes a start position and a count of elements to read/write, use the `long` overload of **Objects.checkFromIndexSize**:

~~~java
long checkedFrom = Objects.checkFromIndexSize(fromIndex, size, length);
~~~

Validity conditions:

- `fromIndex` is non-negative.
- `size` is non-negative.
- `fromIndex + size` does not exceed `length`.
- `length` is non-negative.

The method returns `fromIndex` when valid and throws `IndexOutOfBoundsException` when the range is invalid.

Example:

~~~java
static long validateRead(
        long offset,
        long byteCount,
        long storageSize) {

    return Objects.checkFromIndexSize(
        offset,
        byteCount,
        storageSize
    );
}
~~~

This is the appropriate choice for reading or writing a data segment given an offset and byte count.

### Avoiding Overflow When Checking Ranges Manually

Do not write checks like this:

~~~java
if (fromIndex + size > length) {
    throw new IndexOutOfBoundsException(fromIndex);
}
~~~

`long` addition can overflow. For example, a `fromIndex` near `Long.MAX_VALUE` and a positive `size` can wrap the result around to a negative number. Subsequent comparisons can evaluate incorrectly and allow an invalid range.

`Objects.checkFromIndexSize` is designed to handle overflow during range checks. Prefer this method over manual addition and comparison.

## 7. Comparing the Three long Checking Methods

| Method | Input | Main condition | Return value |
| --- | --- | --- | --- |
| Objects.checkIndex(index, length) | Single index | 0 ≤ index < length | index |
| Objects.checkFromToIndex(from, to, length) | Two endpoints | 0 ≤ from ≤ to ≤ length | from |
| Objects.checkFromIndexSize(from, size, length) | Start point and count | from ≥ 0, size ≥ 0, from + size ≤ length, handles overflow | from |

The `long` overloads were added in Java 16. The corresponding `int` overloads have existed since Java 9. If your data and API contract use `int`, continue using the `int` overloads; if the index domain is genuinely `long`, use the `long` overloads to avoid lossy casting and inaccurate checks.

These checking methods only verify the arithmetic relationship between the index/range and length. They do not verify that a resource is open, a memory region is still alive, the current thread has access permission, or the operation satisfies alignment rules. Those conditions belong to the respective resource API's contract.

## 8. Detail Message Limitations: No Fixed String Format

This is the most important point about the `long` constructor.

The Java SE 16 documentation describes the `int` and `long` constructors as follows: the out-of-range index is included in the detail message, yet **the exact presentation format of the detail message is unspecified**.

This means applications can rely on the index information being present in the message, but must not assume the string always follows a fixed pattern like:

~~~text
Index out of range: 3000000000
~~~

Another JDK or implementation may format the information differently. Message content can also vary across APIs that throw the exception, since each API may construct its own detail message.

Distinguish these cases:

| Exception creation | What can be relied upon |
| --- | --- |
| new IndexOutOfBoundsException(long) | The index is included in the message; the exact format is not guaranteed |
| new IndexOutOfBoundsException(String) | The detail message passed by the caller is stored as the message |
| new IndexOutOfBoundsException() | No detail message |

Even when an application supplies its own `String` message, do not use the message as a data protocol. Strings may be edited, localized, changed across versions, or altered when an exception is wrapped inside another exception.

## 9. Why Should You Not Parse getMessage()?

Example of what not to do:

~~~java
try {
    Objects.checkIndex(index, length);
} catch (IndexOutOfBoundsException exception) {
    String message = exception.getMessage();

    if (message.contains("Index out of range")) {
        // Relying on message format to control logic
    }
}
~~~

This snippet depends on text not guaranteed by the API. If the format changes, the logic can break even though the exception type and boundary-checking behavior remain correct.

The proper approach is to keep the input data in separate variables:

~~~java
try {
    Objects.checkIndex(index, length);
} catch (IndexOutOfBoundsException exception) {
    logger.warn(
        "Index outside range: index={}, length={}",
        index,
        length
    );
    throw exception;
}
~~~

Here `index` and `length` come from the program's own data, so there is no need to extract them from the message.

If callers need structured information, the API should return a result or use a custom exception with explicit fields:

~~~java
final class StorageIndexException
        extends IndexOutOfBoundsException {

    private final long index;
    private final long length;

    StorageIndexException(long index, long length) {
        super("Storage index is outside the valid range");
        this.index = index;
        this.length = length;
    }

    long index() {
        return index;
    }

    long length() {
        return length;
    }
}
~~~

A custom exception stores `index` and `length` in directly accessible fields. The detail message serves only for log reading or diagnostics.

## 10. Testing Exceptions Properly

When testing a method that uses `Objects.checkIndex`, assert the exception type and the failure condition.

Example with JUnit 5:

~~~java
@Test
void rejectsIndexOutsideRange() {
    long index = 3_000_000_000L;
    long length = 2_000_000_000L;

    assertThrows(
        IndexOutOfBoundsException.class,
        () -> Objects.checkIndex(index, length)
    );
}
~~~

Do not assert the exact default message string:

~~~java
assertEquals(
    "Index out of range: 3000000000",
    exception.getMessage()
);
~~~

Such a test depends on an unspecified format. It can fail across JDK updates even while API behavior remains correct.

If you are testing an exception constructed by your own application with a custom message, you may test that message as part of an internal contract your application actively maintains. Still, distinguish application-defined messages from messages generated by JDK libraries.

## 11. Synthesis Example: Validating a long-Indexed Data Region

Suppose a storage layer has a capacity represented as `long`. An API needs to read a region given an offset and byte count:

~~~java
interface ByteRegion {
    long byteSize();
    byte get(long offset);
}

static byte readByte(ByteRegion region, long offset) {
    Objects.checkIndex(offset, region.byteSize());
    return region.get(offset);
}

static void validateCopy(
        ByteRegion source,
        long sourceOffset,
        ByteRegion target,
        long targetOffset,
        long byteCount) {

    Objects.checkFromIndexSize(
        sourceOffset,
        byteCount,
        source.byteSize()
    );

    Objects.checkFromIndexSize(
        targetOffset,
        byteCount,
        target.byteSize()
    );
}
~~~

The two checks ensure both source and target regions contain enough bytes for the operation. This avoids manually adding offset and byteCount, preventing overflow in range expressions.

This is an example of an abstraction with `long` offsets, not direct Java array access. With `MemorySegment` on modern JDKs, access operations also take `long` offsets and enforce the segment's own safety rules such as bounds, lifetime, thread access, and alignment.

## 12. Misconceptions to Avoid

| Misconception | Reality |
| --- | --- |
| Java arrays since Java 16 can use `long` indices | Java arrays still use `int` indices per the JLS |
| The `long` constructor makes every API support large data | Only APIs contracted to accept `long` indices/ranges benefit |
| `getMessage()` always has a fixed format | The `int`/`long` constructors explicitly note the exact format is unspecified |
| Indices can be extracted by parsing the message | Keep the index in a typed variable or field instead |
| Manually checking `from + size` is always safe | `long` addition can overflow |
| `Objects.checkFromIndexSize` validates all resource state | It checks range arithmetic; lifetime, thread, alignment, and access rights are managed by the resource API |
| The `long` constructor replaces all other constructors | The `String` constructor remains useful when applications define custom messages |

## 13. Conclusion

Java 16 added **IndexOutOfBoundsException(long)** to directly represent invalid `long`-typed indices. This constructor is useful for APIs with large indices or offsets and avoids lossy casts to `int`.

Alongside this change, **Objects.checkIndex(long, long)**, **checkFromToIndex(long, long, long)**, and **checkFromIndexSize(long, long, long)** provide a unified way to validate indices and ranges, with the from/size check handling overflow as well.

The key limitation to remember is that the detail message of the `int`/`long` constructors only guarantees inclusion of the index; the exact format is not promised. Therefore, test exceptions by type and conditions, keep index/length values in structured numeric forms, and use the message solely for diagnostics. At the same time, do not confuse `long`-indexed resources with Java arrays: arrays still use `int` indices per the language specification.

## References

- [IndexOutOfBoundsException — Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/lang/IndexOutOfBoundsException.html)
- [Objects — Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/Objects.html)
- [IndexOutOfBoundsException — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/IndexOutOfBoundsException.html)
- [Objects — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Objects.html)
- [JLS — Arrays, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-10.html)
- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454)
- [MemorySegment — Java SE 22 API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/MemorySegment.html)
