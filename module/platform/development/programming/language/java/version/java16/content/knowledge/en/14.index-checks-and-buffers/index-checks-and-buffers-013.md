# Testing Read-Only Buffers, Invalid Indices, Empty Regions, and Binary Data

When working with `ByteBuffer`, a thorough test must verify both data and buffer state. Frequently overlooked edge cases include read-only buffers, indices exceeding `limit` even while within `capacity`, copy regions with `length` equal to 0, bytes with values greater than 127, and multi-byte data dependent on byte order. If tests only check a single successful read, boundary bugs can surface late during packet parsing or binary data processing.

`ByteBuffer` and current absolute-access APIs remain widely used on modern JDKs. This lesson shows how to test these cases using JUnit Jupiter, distinguish absolute from relative operations, and verify deterministic binary data without depending on backing arrays.

## 1. Buffer States to Verify

A buffer has four state properties that commonly affect operations:

| Property | Role | Question when writing tests |
|---|---|---|
| capacity | Maximum number of elements the buffer was created to hold | How many bytes are allocated in the buffer? |
| limit | Active boundary of the readable/writable region | Is the index before `limit`? |
| position | Location of the next relative operation | Does the operation change `position`? |
| mark | Saved position for `reset` | Is `mark` still valid after the operation? |

With absolute get/put, the index is passed directly and `position` is not used as the starting point. With relative get/put, the operation starts at `position` and typically advances `position` on success.

`limit` matters more than `capacity` when verifying indices. For instance, if a buffer has capacity 16 yet limit 5, index 5 is not a valid read position even though memory is allocated.

## 2. Read-Only Buffers Allow Reads While Forbidding Writes Through That View

You can create a read-only view with `asReadOnlyBuffer()`:

~~~java
ByteBuffer writable = ByteBuffer.wrap(
        new byte[] {10, 20, 30, 40});
ByteBuffer readOnly = writable.asReadOnlyBuffer();

System.out.println(readOnly.isReadOnly()); // true
System.out.println(readOnly.get(1));       // 20
readOnly.put(1, (byte) 99);                // ReadOnlyBufferException
~~~

A read-only buffer still supports read operations such as `get()`, `get(index)`, bulk `get`, and typed reads like `getInt()`. Operations that modify content through the read-only view itself throw `ReadOnlyBufferException`.

Read-only is an access restriction of the view, not an immutable copy of the data. If the original buffer remains writable and another part of the program modifies content through the original buffer, the read-only view observes those changes because both views share memory.

Example:

~~~java
ByteBuffer original = ByteBuffer.wrap(new byte[] {1, 2, 3});
ByteBuffer readOnly = original.asReadOnlyBuffer();

original.put(0, (byte) 9);

System.out.println(readOnly.get(0)); // 9
~~~

Therefore, a read-only buffer prevents callers from writing via that reference, yet does not guarantee the underlying data will never change. If an independent snapshot is required, copy the data to a separate buffer or array and control ownership of the copy.

## 3. Testing Successful Reads and Rejected Writes

Tests should prove that a read-only view can still read data and rejects each major write operation:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.ByteBuffer;
import java.nio.ReadOnlyBufferException;
import org.junit.jupiter.api.Test;

class ReadOnlyBufferTest {
    @Test
    void allowsReadsAndRejectsWrites() {
        ByteBuffer source = ByteBuffer.wrap(
                new byte[] {10, 20, 30, 40});
        ByteBuffer readOnly = source.asReadOnlyBuffer();

        assertTrue(readOnly.isReadOnly());
        assertEquals(20, readOnly.get(1));

        assertThrows(ReadOnlyBufferException.class,
                () -> readOnly.put(1, (byte) 99));
        assertThrows(ReadOnlyBufferException.class,
                () -> readOnly.put((byte) 99));
    }
}
~~~

In this test, both absolute `put` and relative `put` must be rejected. Separate assertions if you want to pinpoint which write API was accidentally called in production code.

A read-only buffer can still serve as the source for a writable destination buffer:

~~~java
ByteBuffer source = ByteBuffer.wrap(new byte[] {4, 5, 6})
        .asReadOnlyBuffer();
ByteBuffer target = ByteBuffer.allocate(3);

target.put(source);
~~~

This is valid because the program only reads from `source` and writes into `target`. Read-only status does not prevent a buffer from being used as a data source.

## 4. Valid Indices Are Determined by limit

For absolute `get(index)`, the basic conditions are:

- `index` is non-negative.
- `index` is less than `limit`.

If `index` is negative or greater than or equal to `limit`, the operation throws `IndexOutOfBoundsException`. `capacity` does not alter this rule.

~~~java
ByteBuffer buffer = ByteBuffer.allocate(8);
buffer.limit(3);

buffer.get(2); // Valid
buffer.get(3); // IndexOutOfBoundsException
~~~

You can explicitly test the case where `capacity` is still large yet `limit` has been narrowed:

~~~java
@Test
void absoluteReadUsesLimitRatherThanCapacity() {
    ByteBuffer buffer = ByteBuffer.allocate(8);
    buffer.put(0, (byte) 11);
    buffer.put(1, (byte) 22);
    buffer.put(2, (byte) 33);
    buffer.limit(3);

    assertEquals(33, buffer.get(2));
    assertThrows(IndexOutOfBoundsException.class,
            () -> buffer.get(3));
}
~~~

Setting `limit` before reading allows tests to accurately simulate a valid parsed or externally received data region.

## 5. Distinguishing Index Errors from Insufficient Data Errors

The two kinds of operations have distinct failure conditions:

| Operation | Failure condition | Common exception |
|---|---|---|
| Absolute `get(index)` | Negative index or `index >= limit` | `IndexOutOfBoundsException` |
| Absolute bulk `get(index, dst, offset, length)` | Invalid source or destination region | `IndexOutOfBoundsException` |
| Relative `get()` | `remaining` is 0 | `BufferUnderflowException` |
| Relative bulk `get(dst, offset, length)` | `length` exceeds `remaining` | `BufferUnderflowException` |
| Relative `put(byte)` | `remaining` is 0 | `BufferOverflowException` |
| Writing to read-only buffer | Buffer does not allow writing | `ReadOnlyBufferException` |

Example:

~~~java
@Test
void distinguishesAbsoluteIndexFailureFromRelativeUnderflow() {
    ByteBuffer buffer = ByteBuffer.wrap(new byte[] {1, 2});

    assertThrows(IndexOutOfBoundsException.class,
            () -> buffer.get(buffer.limit()));

    buffer.position(buffer.limit());
    assertThrows(java.nio.BufferUnderflowException.class,
            buffer::get);
}
~~~

Do not catch all these exceptions and convert them into an empty result. An invalid index typically indicates a programming bug or malformed input; underflow can mean insufficient bytes have arrived to parse a complete structure.

## 6. Checking Absolute Bulk Get Regions

Since Java 13, `ByteBuffer` has an absolute bulk get overload that reads a region starting at `index` into a slice of a byte array:

~~~java
buffer.get(index, destinationArray, offset, length);
~~~

The method reads `length` bytes:

- From the buffer starting at `index`.
- Writes into the array starting at `offset`.
- Does not change the buffer's `position`.

The ranges must satisfy:

~~~java
length <= buffer.limit() - index
length <= destinationArray.length - offset
~~~

Once `index` and `offset` are confirmed non-negative, checking via subtraction avoids integer overflow when adding `index + length`.

Example:

~~~java
ByteBuffer buffer = ByteBuffer.wrap(
        new byte[] {10, 20, 30, 40, 50});
buffer.position(2);
buffer.limit(4);

byte[] output = new byte[3];
buffer.get(1, output, 1, 2);
~~~

The two bytes at buffer indices 1 and 2 are written into `output` indices 1 and 2. The buffer's `position` remains 2; `output` index 0 is untouched.

## 7. Testing Invalid Index, Offset, and Length

Tests should cover both sides of a bulk operation: the read region in the buffer and the write region in the array.

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.nio.ByteBuffer;
import org.junit.jupiter.api.Test;

class BufferRangeTest {
    @Test
    void rejectsInvalidSourceIndexAndLength() {
        ByteBuffer source = ByteBuffer.wrap(new byte[] {1, 2, 3, 4});
        byte[] destination = new byte[4];

        assertThrows(IndexOutOfBoundsException.class,
                () -> source.get(-1, destination, 0, 1));
        assertThrows(IndexOutOfBoundsException.class,
                () -> source.get(4, destination, 0, 1));
        assertThrows(IndexOutOfBoundsException.class,
                () -> source.get(2, destination, 0, 3));
        assertThrows(IndexOutOfBoundsException.class,
                () -> source.get(0, destination, 0, -1));
    }

    @Test
    void rejectsInvalidDestinationArrayRange() {
        ByteBuffer source = ByteBuffer.wrap(new byte[] {1, 2, 3, 4});
        byte[] destination = new byte[3];

        assertThrows(IndexOutOfBoundsException.class,
                () -> source.get(0, destination, -1, 1));
        assertThrows(IndexOutOfBoundsException.class,
                () -> source.get(0, destination, 2, 2));
    }
}
~~~

If a buffer has a `limit` lower than `capacity`, add a test where the source region exceeds `limit` yet remains within `capacity`. This scenario often arises when a buffer holds a packet larger than the currently valid data portion.

## 8. Empty Regions: length Equal to 0

An empty region is a valid case in many bulk APIs. It can appear when a parser reads a zero-length field, an optional payload with no data, or a slice to copy containing zero bytes.

For absolute bulk get, `length` equal to 0 reads no bytes and does not alter `position`. Starting positions must still lie within permitted bounds:

- `index` can equal `limit` when `length` is 0.
- `offset` can equal `destinationArray.length` when `length` is 0.
- Negative `index` or `offset` remains invalid.
- `index` greater than `limit` or `offset` greater than array length remains invalid.

Example:

~~~java
@Test
void acceptsEmptyAbsoluteReadAtEndBoundaries() {
    ByteBuffer source = ByteBuffer.wrap(new byte[] {1, 2, 3});
    source.position(1);
    source.limit(3);
    source.mark();

    byte[] destination = new byte[2];
    destination[0] = 90;
    destination[1] = 91;

    source.get(source.limit(), destination, destination.length, 0);

    assertEquals(1, source.position());
    assertEquals(90, destination[0]);
    assertEquals(91, destination[1]);

    source.reset();
    assertEquals(1, source.position());
}
~~~

Do not confuse an empty region with an invalid region. For example, `length` 0 with a negative `index` must still be rejected. An empty-region test should check both destination data and `position` to confirm the operation has no side effects.

### Empty Regions with Relative Bulk Get

Relative bulk get with `length` equal to 0 consumes no data and does not advance `position`:

~~~java
@Test
void emptyRelativeReadDoesNotAdvancePosition() {
    ByteBuffer source = ByteBuffer.wrap(new byte[] {1, 2, 3});
    source.position(1);
    byte[] destination = new byte[2];

    source.get(destination, 1, 0);

    assertEquals(1, source.position());
}
~~~

Relative operations still use `position` and `remaining` per their contract. When testing empty regions, do not assume arbitrary indices or offsets are accepted simply because `length` is 0.

## 9. Java byte Is Signed: Testing Binary Data Properly

The `byte` type in Java has a value range from -128 to 127. A byte in a binary protocol is often interpreted as an unsigned value from 0 to 255. Reading a byte whose high bit is 1 yields a negative number in Java.

Example:

~~~java
byte value = (byte) 0xFF;

System.out.println(value);                    // -1
System.out.println(Byte.toUnsignedInt(value)); // 255
~~~

When testing unsigned protocol fields, use `Byte.toUnsignedInt` rather than comparing a `byte` directly against a positive integer:

~~~java
ByteBuffer packet = ByteBuffer.wrap(
        new byte[] {(byte) 0x7F, (byte) 0x80, (byte) 0xFF});

assertEquals(127, Byte.toUnsignedInt(packet.get(0)));
assertEquals(128, Byte.toUnsignedInt(packet.get(1)));
assertEquals(255, Byte.toUnsignedInt(packet.get(2)));
~~~

If comparing raw bytes directly, write expected values as byte literals or explicit casts:

~~~java
assertArrayEquals(
        new byte[] {(byte) 0x7F, (byte) 0x80, (byte) 0xFF},
        actual);
~~~

## 10. Testing Byte Order of Multi-Byte Data

`ByteBuffer` defaults to `BIG_ENDIAN`: the most significant byte comes first. You can select `LITTLE_ENDIAN` when a protocol or file format specifies the reverse byte order.

Example with the same byte sequence:

~~~java
byte[] bytes = {
        0x01, 0x02, 0x03, 0x04
};

ByteBuffer buffer = ByteBuffer.wrap(bytes);

int bigEndian = buffer.getInt(0);
int littleEndian = buffer.duplicate()
        .order(java.nio.ByteOrder.LITTLE_ENDIAN)
        .getInt(0);

System.out.printf("%08X%n", bigEndian);    // 01020304
System.out.printf("%08X%n", littleEndian); // 04030201
~~~

`getInt(index)` is an absolute read, so it does not alter `position`. When testing binary data, set the byte order explicitly if the format specifies one; do not rely on a default merely because it happens to match the development machine.

Byte order only affects how groups of bytes are interpreted into multi-byte types like `short`, `int`, `long`, `float`, or `double`. `get(byte)` and `get(byte[])` operations still return the exact byte sequence in stored order.

## 11. Testing Binary Payloads with Arrays Without Depending on buffer.array()

Not every `ByteBuffer` allows calling `array()`:

- Direct buffers do not have an accessible Java backing array.
- Read-only buffers do not expose a writable backing array.
- Code calling `array()` may pass with heap buffers yet fail when switched to direct or read-only buffers.

To inspect data, read it out into a separate byte array using bulk get:

~~~java
@Test
void readsBinaryPayloadFromReadOnlyBuffer() {
    byte[] expected = {
            0x00, 0x7F, (byte) 0x80, (byte) 0xFF
    };

    ByteBuffer source = ByteBuffer.wrap(expected)
            .asReadOnlyBuffer();
    byte[] actual = new byte[expected.length];

    source.get(0, actual, 0, actual.length);

    assertArrayEquals(expected, actual);
    assertEquals(0, source.position());
}
~~~

This works for heap buffers, direct buffers, and read-only buffers as long as the read region is valid. It also confirms that absolute bulk get preserves `position`.

## 12. Testing Direct Buffers and Read-Only Views

Some bugs only appear when implementations no longer rely on a backing array. Include at least one test using a direct buffer if production code supports direct memory:

~~~java
@Test
void readsDirectReadOnlyBufferWithoutAccessingBackingArray() {
    ByteBuffer direct = ByteBuffer.allocateDirect(4);
    direct.put(new byte[] {11, 22, 33, 44});
    direct.flip();

    ByteBuffer readOnly = direct.asReadOnlyBuffer();
    byte[] actual = new byte[4];
    readOnly.get(0, actual, 0, actual.length);

    assertArrayEquals(
            new byte[] {11, 22, 33, 44},
            actual);
    assertTrue(readOnly.isDirect());
    assertTrue(readOnly.isReadOnly());
}
~~~

This test does not call `array()` and does not assume the buffer has a backing array. Direct buffers carry different allocation and management costs than heap buffers, so avoid allocating small direct buffers in every unit test if the code does not use them; choose representative tests for real execution paths.

## 13. ByteBuffer.equals Does Not Compare Entire Capacity

`ByteBuffer.equals` compares the remaining elements from `position` up to before `limit` of the two buffers. It does not compare full `capacity` or every byte ever written.

Example:

~~~java
ByteBuffer first = ByteBuffer.wrap(new byte[] {1, 2, 3, 4});
ByteBuffer second = ByteBuffer.wrap(new byte[] {9, 2, 3, 8});

first.position(1);
second.position(1);
first.limit(3);
second.limit(3);

System.out.println(first.equals(second)); // true
~~~

Both buffers are equal across their remaining portion `[2, 3]`, even though bytes outside that region differ. Therefore:

- Use `assertArrayEquals` when verifying an entire byte payload.
- Use `equals` when the goal is truly comparing remaining sequences per the `Buffer` contract.
- Set `position`/`limit` explicitly if comparing a slice.
- Do not use a buffer's `hashCode` as a checksum over full backing memory if buffer state can change.

## 14. Testing Buffer State After Absolute Reads

Absolute `get` and absolute bulk `get` do not move `position`. Any valid `mark` also remains resettable when the operation does not alter `position`:

~~~java
@Test
void absoluteBulkReadPreservesPositionLimitAndMark() {
    ByteBuffer source = ByteBuffer.wrap(
            new byte[] {10, 20, 30, 40});
    source.position(1);
    source.limit(4);
    source.mark();

    byte[] output = new byte[2];
    source.get(0, output, 0, 2);

    assertArrayEquals(new byte[] {10, 20}, output);
    assertEquals(1, source.position());
    assertEquals(4, source.limit());

    source.reset();
    assertEquals(1, source.position());
}
~~~

This is an important check when a buffer is shared across multiple processing stages. If a parser reads a field at an absolute index, the caller can resume relative reads from the previous position.

## 15. Recommended Test Matrix for Buffers

| Category | Data / Condition | Outcome to verify |
|---|---|---|
| Read-only | Valid byte read | Content is readable |
| Read-only | Absolute or relative write | `ReadOnlyBufferException` |
| Read-only source | Copy to writable destination | Succeeds |
| Index | Negative index | `IndexOutOfBoundsException` |
| Index | Index equal to `limit` | `IndexOutOfBoundsException` for single-byte read |
| Limit | Large `capacity` with smaller `limit` | Does not read past `limit` |
| Bulk range | Source range exceeds `limit` | `IndexOutOfBoundsException` |
| Bulk range | Destination array range exceeds length | `IndexOutOfBoundsException` |
| Empty range | `length` 0, start at valid boundary | Reads no bytes, `position` unchanged |
| Empty range | `length` 0, yet `index`/`offset` negative or out of bounds | Rejected |
| Binary | Bytes `0x80` and `0xFF` | Unsigned check with `Byte.toUnsignedInt` |
| Endianness | Multi-byte data | `BIG_ENDIAN`/`LITTLE_ENDIAN` matches format |
| Direct | Direct read-only buffer | Readable without calling `array()` |
| State | Absolute read after setting `mark` | `position`, `limit`, `mark` preserved |
| Equality | Two buffers with same remaining yet different bytes outside remaining | `equals` can be true; array comparison checks full payload |

## 16. Test Review Checklist

- [ ] Tests distinguish read-only views from writable buffers.
- [ ] Tests verify successful reads from read-only buffers.
- [ ] Tests write to read-only buffers and assert `ReadOnlyBufferException`.
- [ ] Tests verify a read-only source can be copied to a writable destination.
- [ ] Tests cover negative index, index equal to `limit`, and regions exceeding `limit`.
- [ ] Tests separate absolute index failures from relative underflow.
- [ ] Tests cover both source range and destination array range of bulk get.
- [ ] Tests cover empty regions with `length` equal to 0 at valid boundaries.
- [ ] Tests cover empty regions with invalid `index`/`offset`.
- [ ] Tests include data with unsigned bytes greater than 127.
- [ ] Tests verify byte order of multi-byte fields.
- [ ] Tests include direct buffers if the application uses direct memory.
- [ ] General buffer tests do not depend on `array()`.
- [ ] Tests verify `position`, `limit`, and `mark` after absolute reads.
- [ ] Tests choose `assertArrayEquals` or `ByteBuffer.equals` appropriately for the goal.

## 17. Key Takeaways

- Read-only buffers remain readable; all write operations through that view are rejected.
- A read-only view can share content with a mutable original buffer, so it is not an immutable snapshot.
- Valid absolute indices are determined by `limit`, not `capacity`.
- Absolute `get` reports index errors via `IndexOutOfBoundsException`; relative `get` reports insufficient data via `BufferUnderflowException`.
- Absolute bulk get reads a region starting at `index` into an array `offset` without changing `position`.
- Regions with `length` equal to 0 read no bytes, yet `index` and `offset` must still lie within permitted boundaries.
- `byte` is signed in Java; use `Byte.toUnsignedInt` when interpreting protocol bytes as unsigned.
- Set `ByteOrder` explicitly when parsing multi-byte data.
- Direct and read-only buffers should not be forced to use `array()`; bulk get into a separate array gives predictable verification.
- `ByteBuffer.equals` compares only the remaining sequence, not the entire `capacity`.

Buffer tests should cover read/write permissions, index bounds, empty regions, and binary payloads. When tests validate both data and `position`/`limit`/`mark` without depending on a backing array, your test suite becomes more reliable as the application moves between heap, direct, and read-only buffers on modern JDKs.

## References

- [Java SE 16 ByteBuffer API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/ByteBuffer.html) — absolute get, bulk get, read-only buffers, and byte order.
- [Java SE 26 ByteBuffer API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/ByteBuffer.html) — current API contract and absolute overloads.
- [Java SE 26 Buffer API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/Buffer.html) — capacity, limit, position, and mark.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/) — assertions and exception testing with JUnit Jupiter.
