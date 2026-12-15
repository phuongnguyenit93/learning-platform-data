# `BitSet` in Java: Bit Ordering Convention and Little-Endian Representation

## 1. Objective: Given the Same Byte Sequence, Why Do Readers Misread Bit Positions?

`java.util.BitSet` is a collection of boolean values indexed by **non-negative** integers starting from `0`. It is especially useful when you need to store or manipulate many on/off flags, index sets, or bitwise operations `and`, `or`, `xor`.

Since Java 7, `BitSet` provides APIs for importing/exporting byte or long arrays:

- `BitSet.valueOf(byte[])` and `BitSet.valueOf(long[])`: construct a bit set from a **little-endian representation**.
- `BitSet.valueOf(ByteBuffer)` and `BitSet.valueOf(LongBuffer)`: construct a bit set from the elements between `position` and `limit` of the respective buffer.
- `toByteArray()` and `toLongArray()`: export data into a **little-endian representation** with just enough length to hold the highest `true` bit.

Errors easily occur in three separate areas:

1. **Bit index:** `get(0)` is the least significant bit (LSB) of the first byte, **not** the leftmost `'1'`/`'0'` character when displaying a binary string.
2. **Byte order:** byte at index `0` carries bits `0..7`, byte at index `1` carries bits `8..15`, continuing from low to high. That is what little-endian means for byte representation in `BitSet`.
3. **Representation length:** `BitSet` does not remember the number of high-weight `0` bytes (at the **end** of the little-endian array). On export, unnecessary `0` bytes are stripped. Therefore, exporting and re-importing normally preserves **bit values**, but not necessarily **the original byte length**.

These rules remain valid in Java 17+ and modern Java. The byte/long conversion APIs were added in Java 7, while the `BitSet` class itself existed earlier.

## 2. Bit Indices Start at 0: The Lowest Bit of the First Byte

### 2.1. A Byte Has Eight Bits, Yet Binary Notation Usually Goes from High Bit to Low Bit

Suppose a byte has hex value `0x05`; its familiar binary form is written:

```text
Byte value: 0x05
Binary display (MSB on left):
         0 0 0 0 0 1 0 1
Bit no.: 7 6 5 4 3 2 1 0
                       ^ bit 0 is the rightmost column
```

The bits with value `1` are at positions **0** and **2**. If this is the **first** byte loaded into `BitSet`:

```java
BitSet bits = BitSet.valueOf(new byte[]{0x05});

System.out.println(bits);       // {0, 2}
System.out.println(bits.get(0)); // true
System.out.println(bits.get(1)); // false
System.out.println(bits.get(2)); // true
```

This is an **illustrative snippet inside a method** with `import java.util.BitSet;`, not a standalone Java file.

**Do not read from left to right** and assign the first character to `BitSet.get(0)`. The string `"00000101"` normally displays **bit 7 first and bit 0 last**.

### 2.2. Moving to the Second Byte

With two bytes:

```text
Order in byte[]:            bytes[0] = 0x05    bytes[1] = 0x81
Binary form MSB→LSB:        00000101          10000001
Bit index in BitSet:        7 ... 0           15 ... 8
Bits equal to 1:            {0, 2}            {8, 15}
Entire BitSet:              {0, 2, 8, 15}
```

`0x81` carries both the lowest and highest bit of that byte. Because it is the second byte (index 1), the two corresponding bits in `BitSet` are **8** and **15**, not 0 and 7.

```java
byte[] encoded = {0x05, (byte) 0x81};
BitSet flags = BitSet.valueOf(encoded);

System.out.println(flags);        // {0, 2, 8, 15}
System.out.println(flags.get(8)); // true
System.out.println(flags.get(15));// true
System.out.println(flags.get(7)); // false
```

`(byte) 0x81` requires a cast because `0x81` (129) is outside Java's signed `byte` range (−128 to 127). At the bit level, **the same eight-bit pattern `10000001`** is preserved. Do not deduce bit positions from the displayed negative numeric value of `byte`.

## 3. Formally Specified Byte ↔ Bit Mapping Formula

Given a `byte[] bytes` array, the bit at index `n` in `BitSet.valueOf(bytes)` is defined by:

```java
boolean set = (bytes[n / 8] & (1 << (n % 8))) != 0;
```

The formula applies for `0 <= n < 8 * bytes.length`. It precisely describes the meaning of `BitSet.valueOf(byte[])` per the Java API documentation.

| Component | Role | Example with `n=15` |
| --- | --- | --- |
| `n / 8` | **Byte** position containing the bit, integer division | `15 / 8 = 1` |
| `n % 8` | **Bit** position within the byte (0..7) | `15 % 8 = 7` |
| `1 << (n % 8)` | Mask selecting the bit inside the byte | `1 << 7 = 0x80` |
| `bytes[n / 8] & mask` | Checks whether the bit is enabled | `0x81 & 0x80 != 0` |

Thus, the general mapping from the pair `byteIndex` and `bitWithinByte` is:

```text
globalBitIndex = 8 * byteIndex + bitWithinByte

0 <= bitWithinByte <= 7
```

**Key rule to remember:** In `BitSet`, the first byte holds **the lower bit indices**, and within each byte, **the least significant bit has the lowest index**.

### 3.1. Signed Java `byte` Does Not Break Bit Checks

`byte` is a signed type, so `(byte) 0x81` reads numerically as `-127`. When bitwise operators are applied, Java performs numeric promotion to `int`, yet masking `&` with the proper low-bit mask still yields the right result.

To print a byte as two hex digits, apply an explicit mask:

```java
byte value = (byte) 0x81;
System.out.printf("%02X%n", value & 0xFF); // 81
```

Without `& 0xFF`, formatting a sign-extended `byte` value could produce more than two digits instead of the two-digit representation you want. When interfacing with binary APIs, **the bit pattern in the byte** matters more than how Java prints its signed value.

### 3.2. `BitSet.set(n)` Uses the Same Indexing System

```java
BitSet bits = new BitSet();
bits.set(0);
bits.set(2);
bits.set(8);
bits.set(15);

System.out.println(bits); // {0, 2, 8, 15}
```

If `bits.toByteArray()` is called, the content is `05 81`. You can think of `set(15)` as turning on bit `7` of byte `1` in a little-endian representation.

**Do not equate `BitSet.toString()` with a binary string.** `toString()` lists **the indices of `true` bits**, in the form `{0, 2, 8, 15}`, rather than printing all eight bits of each byte.

## 4. Little-Endian `byte[]`: First Byte Holds the Least Significant Bits

Suppose two bytes `34 12` represent a 16-bit value in little-endian:

```text
Byte array in memory order:          34 12
Lowest byte / byte index 0:          0x34
Next byte / byte index 1:            0x12

Numeric value if unsigned 16-bit: 0x1234
BitSet.valueOf(new byte[]{0x34, 0x12})
Bits equal to 1: {2, 4, 5, 9, 12}
```

Explanation:

- `0x34 = 00110100`: bits within the first byte equal to `1` are at positions `2,4,5`.
- `0x12 = 00010010`: bits within the second byte equal to `1` are at positions `1,4`, so their global indices are `9,12`.
- The resulting set is `{2,4,5,9,12}`.

This is precisely what little-endian means when `BitSet` converts between **bit indices** and **byte arrays**. **Do not reverse bits within each byte** just because you see the term little-endian; bit `0` is still the LSB of the first byte.

### 4.1. Little-Endian Does Not Mean "Bit String Read Left-to-Right"

There are at least two independent concepts to specify when exchanging data:

1. **Byte order (endianness):** when a value spans multiple bytes, at which position does the least significant byte appear?
2. **Bit numbering within a byte:** is bit `0` the LSB or MSB of the byte?
3. **Bit transmission order (if applicable):** in a serial transmission protocol, which bit is actually sent on the wire first?

`BitSet.valueOf(byte[])` clearly defines **the first two conventions** for bit-index mapping: byte `0` holds indices 0..7; within a byte, the LSB has the smallest index. It **does not define** which physical protocol transmits which byte/bit first.

Some standards label "bit 0" as the MSB of the first byte, or number bits in network diagrams from left to right. That is a **different convention**, and you cannot directly use `BitSet.get(0)` to mean "the leftmost bit" without conversion.

### 4.2. Example of the MSB-First Case Within a Byte

```java
BitSet bits = BitSet.valueOf(new byte[]{(byte) 0x80});

System.out.println(bits.get(0)); // false
System.out.println(bits.get(7)); // true
```

The first bit seen when writing the binary string `10000000` is **bit 7**, not bit 0, under `BitSet`'s convention.

If a protocol numbers bit `0` from the MSB, an explicit **bit-index conversion within each byte** is needed. For instance, for protocol logical index `p` in 0..7, the corresponding `BitSet` index in the same byte is `7-p`; for byte index `i`, the global index is `8*i + (7-p)`. Do not reverse byte order if the real difference is only **MSB-first numbering within each byte**.

## 5. `toByteArray()`: Little-Endian and Drops Trailing `0` Bytes

### 5.1. Exported Data Is Trimmed to the Highest `true` Bit

Given:

```java
byte[] input = {0x05, (byte) 0x81, 0x00};
BitSet bits = BitSet.valueOf(input);
byte[] output = bits.toByteArray();
```

`BitSet` holds bits `{0,2,8,15}`. The input array has **three bytes**, yet because the third byte is `0x00` and carries no `true` bit, `output` has only **two bytes**:

```text
input  = 05 81 00
output = 05 81
```

Per the Java API:

```java
output.length == (bits.length() + 7) / 8
```

Here `bits.length() == 16` (highest `true` bit is 15, plus one), so `output.length == 2`.

**Do not confuse `BitSet.length()` with initially allocated bit capacity.** It is `highestSetBit + 1`, or `0` if all bits are false. For `new BitSet(1000)`, if no bits are set yet, `length()` is still `0`; the constructor only hints initial capacity, it does not make 1000 bits `true`.

### 5.2. Three Size Metrics Are Not Identical

| API / value | Interpretation | Example `{0,2,8,15}` |
| --- | --- | --- |
| `bits.cardinality()` | Number of bits equal to `true` | `4` |
| `bits.length()` | Highest `true` bit index + 1 | `16` |
| `bits.size()` | Number of bits of space **currently in use to represent bits** per implementation | Do not rely on a fixed value for serialization |
| `bits.toByteArray().length` | Minimum number of bytes needed to hold the highest true bit | `2` |
| `input.length` | Byte count of original format or buffer | `3` |

`BitSet.size()` may reflect internal allocation strategy and vary when implementation or state changes; **do not use `size()` as the protocol's meaningful bit count**.

### 5.3. Keeping a Fixed Byte Length When a Protocol Requires It

If a protocol requires exactly **three bytes**, store the length outside `BitSet` and append `0` bytes on the high-weight side (the end of the little-endian array):

```java
int requiredBytes = 3;
byte[] fixedWidth = Arrays.copyOf(
        bits.toByteArray(), requiredBytes);
```

Example result: `05 81 00`. This is an **illustrative snippet** requiring `import java.util.Arrays`.

**Remember to verify sufficient capacity before truncating/packing data.** If the highest true bit does not fit in the protocol's allowed byte count, `Arrays.copyOf` with a smaller size will **silently drop data** without throwing an error.

A safer illustrative helper:

```java
static byte[] toFixedWidth(BitSet bits, int byteCount) {
    if (byteCount < 0 || byteCount > Integer.MAX_VALUE / 8) {
        throw new IllegalArgumentException("invalid byte count");
    }
    if (bits.length() > byteCount * 8) {
        throw new IllegalArgumentException("bit set exceeds field width");
    }
    return Arrays.copyOf(bits.toByteArray(), byteCount);
}
```

This is a method **placed in a class importing BitSet/Arrays**. It ensures `byteCount` is valid and does not silently lose set bits. In protocols with special byte-length rules, those constraints must be validated separately.

### 5.4. Round-Trip Guarantees Bit Values, Not Original Byte Count

For any `BitSet s`:

```java
BitSet decoded = BitSet.valueOf(s.toByteArray());
System.out.println(decoded.equals(s)); // true
```

The `true` bits are preserved. However, for an input byte array with trailing `0` bytes, `Arrays.equals(input, s.toByteArray())` can be `false` because `BitSet` **does not store a fixed width**.

For an empty bitset (no bits true), `new BitSet().toByteArray()` returns an **empty byte array**, not a single `0x00` byte.

## 6. `long[]`: 64 Bits per Element, Same Little-Endian Convention

The second API is `BitSet.valueOf(long[])`. Here, each `long` element holds **64 bits**, and element index `0` stores bits `0` through `63`.

Specification formula:

```java
boolean set = (longs[n / 64] & (1L << (n % 64))) != 0;
```

Applies for `0 <= n < 64 * longs.length`.

| Index | In long element | Bit within long |
| --- | --- | --- |
| `0` | `longs[0]` | `0` (LSB) |
| `63` | `longs[0]` | `63` (MSB) |
| `64` | `longs[1]` | `0` |
| `65` | `longs[1]` | `1` |
| `127` | `longs[1]` | `63` |

Example:

```java
BitSet flags = BitSet.valueOf(
        new long[]{Long.MIN_VALUE, 2L});

System.out.println(flags);                     // {63, 65}
System.out.println(flags.toLongArray().length); // 2
```

`Long.MIN_VALUE` carries **bit 63** equal to `1` in `longs[0]`; `2L` carries **bit 1** in `longs[1]`, so the global index is `64 + 1 = 65`.

`toLongArray()` also exports little-endian in **order of 64-bit words**, and the minimum number of words needed is:

```java
int words = (flags.length() + 63) / 64;
```

When passing the same bitset through `toByteArray()`, bits `{63,65}` produce nine bytes:

```text
00 00 00 00 00 00 00 80 02
```

The first eight bytes represent the `Long.MIN_VALUE` word in little-endian, and the ninth byte contains bit `65` in byte group index `8`.

**Distinction:** For `long[]`, "little-endian" describes **the order of long-words in the sequence** and bit order within each long. A Java `long` value has no intrinsic byte order while sitting inside a `long[]` element; byte order only arises when you encode the `long` itself into bytes using an API such as `ByteBuffer`.

## 7. `ByteBuffer`, `LongBuffer`, and the `ByteOrder` Pitfall

### 7.1. `BitSet.valueOf(ByteBuffer)` Reads Only the Remaining Data

```java
ByteBuffer buffer = ByteBuffer.wrap(
        new byte[]{0x55, 0x02, (byte) 0x80, 0x66});

buffer.position(1);
buffer.limit(3);

BitSet bits = BitSet.valueOf(buffer);
System.out.println(bits);              // {1, 15}
System.out.println(buffer.position()); // 1
```

In this example, `ByteBuffer` has four bytes, but the remaining region from `position=1` up to `limit=3` only contains:

```text
02 80
```

`0x02` has low bit `1`; `0x80` is the second byte of **the viewed region**, so its bit `7` becomes global index `15`. Byte `0x55` at the start and `0x66` past the limit are ignored.

Per the Java API, `BitSet.valueOf(ByteBuffer)`:

- Reads from `position` up to **before** `limit` (the corresponding index positions in the buffer).
- Does not change `position` or `limit` of the passed buffer.
- Does not retain a reference to the buffer after constructing the bitset: modifying buffer contents later does not automatically mutate the created BitSet.
- Assigns bit index `0` to **the lowest bit of the first byte in the remaining region**, not bit 0 of the whole underlying buffer.

### 7.2. Why Does `ByteBuffer.order(BIG_ENDIAN)` Not Change How `valueOf(ByteBuffer)` Interprets Bits?

`ByteBuffer.order(ByteOrder.BIG_ENDIAN)` or `LITTLE_ENDIAN` controls how **multi-byte type** read/write operations like `getShort()`, `getInt()`, and `getLong()` interpret bytes.

However, `BitSet.valueOf(ByteBuffer)` is **defined directly per byte** by the Java API:

```java
BitSet.valueOf(bb).get(n) ==
        ((bb.get(bb.position() + n / 8)
                & (1 << (n % 8))) != 0)
```

Therefore, given the **same byte sequence, same position/limit**, setting `bb.order(ByteOrder.BIG_ENDIAN)` and then switching to `LITTLE_ENDIAN` **does not change the resulting `BitSet`**. The API always applies `BitSet`'s own little-endian mapping.

```java
ByteBuffer buffer = ByteBuffer.wrap(new byte[]{0x02, (byte) 0x80});

buffer.order(ByteOrder.BIG_ENDIAN);
BitSet first = BitSet.valueOf(buffer);

buffer.order(ByteOrder.LITTLE_ENDIAN);
BitSet second = BitSet.valueOf(buffer);

System.out.println(first.equals(second)); // true
```

This is an illustrative snippet importing `java.nio.ByteBuffer`, `java.nio.ByteOrder`, and `java.util.BitSet`.

**Very easy-to-miss point:** If you use `ByteBuffer.getLong()`, `ByteBuffer.asLongBuffer()`, or an operation converting bytes into longs **before** calling `BitSet.valueOf(long[])`, then the `ByteOrder` of that byte→long step **can change the long values**. The rule "changing order has no effect" above applies only to reading the **same byte stream** directly with `BitSet.valueOf(ByteBuffer)`, not to arbitrary intermediate conversion pipelines.

## 8. Converting When Data Comes from a Big-Endian Protocol

### 8.1. If the Protocol Defines Big-Endian Integers

Suppose two bytes on the network are:

```text
12 34
```

Under the **big-endian convention for an unsigned 16-bit integer**, the value is `0x1234`. Yet passing directly:

```java
BitSet wrongForBigEndian = BitSet.valueOf(
        new byte[]{0x12, 0x34});
```

interprets those bytes under **BitSet's little-endian rule**, equivalent to placing `0x12` in the low position and `0x34` in the high position. The true bits would be:

```text
{1, 4, 10, 12, 13}
```

If the goal is to reproduce **the bit positions of the numeric value 0x1234** with bit `0` as that number's LSB, you must reverse the order of the **two bytes**:

```java
byte[] bigEndian = {0x12, 0x34};
byte[] littleEndian = {bigEndian[1], bigEndian[0]};

BitSet correct = BitSet.valueOf(littleEndian);
System.out.println(correct); // {2, 4, 5, 9, 12}
```

This code converts the **byte order of a multi-byte numeric value**. It does not reverse bits inside each byte because bit `0` is still the LSB of the number.

### 8.2. If the Protocol Numbers Bits MSB-First

Some protocols number "bit 0" as the **MSB of the first byte**, rather than the LSB of the value. In that case, **reversing byte order alone is not enough**: you must also convert the **bit numbering convention**.

For example, a byte `0x80`:

- Per an MSB-first protocol spec, "bit 0" may be the set bit.
- In `BitSet`, `BitSet.valueOf(new byte[]{(byte) 0x80}).get(7) == true`.
- To represent "bit 0" in the protocol's sense, either use an index conversion formula or place a mapping layer at the data boundary. Do not silently mix numbering conventions across different layers.

**Verify the data format explicitly before converting:** byte order, bit numbering, field width, signedness, transmission order, and padding can all be independent properties of a protocol.

### 8.3. Do You Need `ByteBuffer.order(LITTLE_ENDIAN)` Before Loading Into `BitSet`?

**Not needed** if calling `BitSet.valueOf(ByteBuffer)` directly: the method already defines little-endian byte interpretation. Setting `ByteOrder` is only needed when **reading/writing multi-byte primitives yourself** or building a buffer in a protocol-required format.

Do not confuse "byte order" with character order inside a hex string: `34 12` is the order of two bytes, while each byte `0x34`/`0x12` is still written with two hex digits per standard notation.

## 9. Complete Java 17+ Program: Verifying All Conventions

The following standalone program demonstrates:

- Bit indices of data `05 81 00` and the list of true bits.
- Byte count stripped when exporting `toByteArray()`, restoring fixed length, and round-trip.
- `long[]` array with bits at positions `63` and `65`.
- `ByteBuffer.position()/limit()` and how changing `ByteOrder` does not alter `BitSet.valueOf(ByteBuffer)`.
- Converting two big-endian bytes to little-endian to preserve the bit positions of a 16-bit integer.
- The MSB bit in a byte corresponding to index `7` of `BitSet`.
- Several real assertions throwing `AssertionError` if behavior differs from expectations.

Create the file **`BitSetLittleEndianDemo.java`**:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;
import java.util.BitSet;
import java.util.StringJoiner;

public final class BitSetLittleEndianDemo {

    static String hex(byte[] bytes) {
        StringJoiner result = new StringJoiner(" ");
        for (byte value : bytes) {
            result.add(String.format("%02X", value & 0xFF));
        }
        return result.toString();
    }

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) {
        byte[] source = {(byte) 0x05, (byte) 0x81, (byte) 0x00};
        BitSet flags = BitSet.valueOf(source);

        System.out.println("bytes=" + hex(source));
        System.out.println("setBits=" + flags);
        System.out.println("get(2)=" + flags.get(2));
        System.out.println("get(7)=" + flags.get(7));
        System.out.println("get(15)=" + flags.get(15));
        System.out.println("logicalLength=" + flags.length());
        System.out.println("count=" + flags.cardinality());
        System.out.println("serialized=" + hex(flags.toByteArray()));
        System.out.println("serializedBytes="
                + flags.toByteArray().length);
        System.out.println("roundTrip="
                + BitSet.valueOf(flags.toByteArray()).equals(flags));
        System.out.println("fixedWidth="
                + hex(Arrays.copyOf(flags.toByteArray(), source.length)));

        source[0] = 0;
        System.out.println("afterSourceEdit=" + flags);

        BitSet fromLongs = BitSet.valueOf(
                new long[]{Long.MIN_VALUE, 2L});
        System.out.println("longBits=" + fromLongs);
        System.out.println("longWords="
                + fromLongs.toLongArray().length);
        System.out.println("longBytes="
                + hex(fromLongs.toByteArray()));

        ByteBuffer view = ByteBuffer.wrap(
                new byte[]{0x55, 0x02, (byte) 0x80, 0x66});
        view.position(1);
        view.limit(3);
        view.order(ByteOrder.BIG_ENDIAN);

        BitSet fromBuffer = BitSet.valueOf(view);
        System.out.println("bufferBits=" + fromBuffer);
        System.out.println("bufferPos=" + view.position());

        view.order(ByteOrder.LITTLE_ENDIAN);
        System.out.println("bufferOrderIndependent="
                + fromBuffer.equals(BitSet.valueOf(view)));

        byte[] networkBigEndian = {0x12, 0x34};
        System.out.println("bigEndianRaw="
                + BitSet.valueOf(networkBigEndian));
        System.out.println("bigEndianConverted="
                + BitSet.valueOf(new byte[]{
                    networkBigEndian[1], networkBigEndian[0]}));

        System.out.println("msbBit7="
                + BitSet.valueOf(new byte[]{(byte) 0x80}).get(7));
        System.out.println("emptyBytes="
                + new BitSet().toByteArray().length);

        check(flags.get(0) && flags.get(2)
                && flags.get(8) && flags.get(15),
                "bit index mapping");

        check(Arrays.equals(new byte[]{0x05, (byte) 0x81},
                flags.toByteArray()),
                "minimal little-endian output");

        check(fromLongs.get(63) && fromLongs.get(65)
                && !fromLongs.get(64),
                "long word mapping");

        check(view.position() == 1 && view.limit() == 3,
                "ByteBuffer unchanged");

        System.out.println("checks=PASS");
    }
}
```

Compile and run with JDK 17 or newer Java:

```bash
javac BitSetLittleEndianDemo.java
java BitSetLittleEndianDemo
```

**Exact stdout:**

```text
bytes=05 81 00
setBits={0, 2, 8, 15}
get(2)=true
get(7)=false
get(15)=true
logicalLength=16
count=4
serialized=05 81
serializedBytes=2
roundTrip=true
fixedWidth=05 81 00
afterSourceEdit={0, 2, 8, 15}
longBits={63, 65}
longWords=2
longBytes=00 00 00 00 00 00 00 80 02
bufferBits={1, 15}
bufferPos=1
bufferOrderIndependent=true
bigEndianRaw={1, 4, 10, 12, 13}
bigEndianConverted={2, 4, 5, 9, 12}
msbBit7=true
emptyBytes=0
checks=PASS
```

This is a **complete standalone program**, requiring no external libraries. Isolated snippets in other sections illustrate a single rule and must be placed inside a suitable class/method or with appropriate imports before compiling.

### 9.1. Explaining the Results to Remember

- `setBits={0, 2, 8, 15}`: the first two bytes `05 81` carry exactly four true bits.
- `get(2)=true`, `get(7)=false`, `get(15)=true`: confirms bit indexing by LSB and byte offset.
- `logicalLength=16`: highest true bit is `15`, so logical length is `16`.
- `count=4`: `cardinality()` counts true bits, not bytes or logical length.
- `serialized=05 81` and `serializedBytes=2`: the trailing `00` byte from the source array is absent from the minimal export.
- `roundTrip=true`: bit content is preserved using `BitSet.valueOf(flags.toByteArray())`.
- `fixedWidth=05 81 00`: uses the external length of 3 bytes to restore padding on the proper little-endian side.
- `afterSourceEdit={0, 2, 8, 15}`: `BitSet.valueOf(byte[])` creates independent bitset state and does not keep referencing the input array to pick up changes automatically.
- `longBits={63, 65}`, `longWords=2`, and nine bytes in `longBytes`: the first long word contains bit 63, the second word contains bit 65.
- `bufferBits={1, 15}` and `bufferPos=1`: reads only the remaining buffer region without advancing the caller's buffer position.
- `bufferOrderIndependent=true`: given the same byte contents, buffer `ByteOrder` does not change how `BitSet.valueOf(ByteBuffer)` derives bits.
- `bigEndianRaw` differs from `bigEndianConverted`: reverse bytes when the source describes a multi-byte big-endian numeric value.
- `msbBit7=true`: the highest bit of the first byte corresponds to `BitSet.get(7)`.
- `emptyBytes=0`: an empty bitset exports an empty array.
- `checks=PASS`: all assertions in the program passed; if any failed, the program throws `AssertionError`.

## 10. Workflow for Working with Real Binary Data

### Step 1 — Identify "Bit 0" in the Data Specification

Before using `BitSet`, explicitly document:

- Is bit 0 the LSB of the entire number or the MSB of the first byte?
- Is the first byte the least significant or most significant byte?
- What is the total field length in bits or bytes?
- Is the remainder of the last byte padding that must be `0`, or does it hold other data?
- Is the data a **bit field** with multiple flags, or an **unsigned integer** to decode into a numeric value?
- For a protocol, how are bit/byte transmission orders defined?

Saying only "bit 0" without specifying the convention can cause two components to process the same data into two different sets of flags.

### Step 2 — Convert Byte Order If Different from `BitSet`'s Convention

If the source is already little-endian with LSB-first bit numbering, you can use `BitSet.valueOf(bytes)` directly.

If the source is a big-endian number, reverse the byte order within **the field boundary** or read the value using an API configured with `ByteOrder.BIG_ENDIAN` and map its bits according to the chosen convention. With multiple fields packed in a packet, **do not reverse the entire packet**; convert only the fields that need conversion to avoid breaking the layout.

If the source is MSB-first within each byte, convert **bit indices within each byte** explicitly. Reversing byte order and reversing bit order are **two distinct transformations**.

### Step 3 — Work Inside `BitSet` Using Non-Negative Indices

```java
BitSet flags = new BitSet();
flags.set(0);
flags.set(8);
flags.clear(8);
boolean enabled = flags.get(0);
```

In `BitSet`, an index is a stable logical address independent of binary display strings. `set(from, to)` uses the **[from, to)** interval, where `from` is inclusive and `to` is exclusive.

Use clearly named constants:

```java
static final int FLAG_READ = 0;
static final int FLAG_WRITE = 2;

BitSet permissions = new BitSet();
permissions.set(FLAG_READ);
permissions.set(FLAG_WRITE);
```

This is an illustrative snippet in a class/method context. Do not scatter shift and mask operations if you have already chosen `BitSet` as the primary model for the flag set.

### Step 4 — Export Data with the Length, Padding, and Endianness Required by the Target API

After processing, `toByteArray()` returns minimal little-endian bytes. If the destination requires a fixed-width field, add padding **toward the high-weight byte side**, while verifying no true bit exceeds the allowed length.

If the destination requires big-endian, reverse the byte order after applying the appropriate fixed width. **Do not reverse order before padding**, because padding is part of the field-size convention and is easily placed on the wrong end.

For MSB-first protocols, you must also map bit numbering appropriately before serializing; do not rely solely on `ByteBuffer.order()`.

### Step 5 — Test with Values Having Bits at Both Ends of Each Byte

Data that is all `00` or all `FF` **is not enough** to catch many ordering bugs. For example, `05 81` has true bits at both the low and high ends of bytes, making mapping errors easy to spot.

Add edge cases:

- Bits `0`, `7`, `8`, `15` to check byte boundaries.
- Bits `63`, `64`, `65` to check long-word boundaries.
- Bytes with bit `7` equal to `1` (negative signed `byte` values).
- `00` bytes on the high-weight side to verify padding.
- Buffers with `position != 0` and `limit < capacity`.
- Empty input, all false bits, and a single true bit at a high position.
- Big-endian and little-endian source data, plus MSB-first fields if required by the protocol.

**Proper tests must compare both bit positions and the exported byte sequence**, not merely verify that the count of true bits matches.

## 11. Common Mistakes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Treating the leftmost character of `"10000000"` as `BitSet.get(0)` | Reads the wrong bit, confusing index `0` with `7` | Specify LSB/MSB clearly; `0x80` sets `get(7)` |
| Assuming the first byte holds the highest bits | Inverts byte order semantics | For `valueOf(byte[])`, the first byte holds bits `0..7` |
| Passing `BitSet.valueOf(bigEndianBytes)` directly for big-endian numbers | High-weight bytes are treated at low positions | Reverse byte order within the field scope |
| Assuming `ByteBuffer.order(BIG_ENDIAN)` changes `BitSet.valueOf(buffer)` | Does not change as expected | Convert byte data beforehand or use appropriate numeric reads |
| Printing a negative Java `byte` and thinking data bits are negative/corrupted | Confusing display | Use `value & 0xFF` and `%02X` formatting |
| Using `BitSet.size()` as message size | Depends on internal capacity | Store protocol length separately |
| Thinking `length()` is the number of true bits | Wrong when true bits are sparse | `cardinality()` counts true bits, `length()` is highest index + 1 |
| Expecting `toByteArray()` to keep trailing `00` bytes from input | Loses padding/fixed length | Store `byteCount` externally, pad on export |
| Building fixed-width via `Arrays.copyOf` without overflow check | Truncates high true bits | Check `bits.length() <= 8 * byteCount` |
| Using `BitSet.toString()` as wire encoding | `{0, 2}` string is not bytes | Use `toByteArray()` and an explicit protocol |
| Assuming `valueOf(ByteBuffer)` reads the entire capacity | Reads wrong data region | Understand `position..limit`, check when needed |
| Assuming `valueOf(byte[])` keeps a reference to the original array | Relies on changes propagating automatically | API creates an independent bitset; test after modifying input |
| Reversing only bits, not bytes, for big-endian numbers | Maps multi-byte values incorrectly | Separate byte order from bit numbering |
| Using all-`00`/all-`FF` data to test endianness | Fails to detect reversed order | Use asymmetric patterns like `05 81`, `12 34` |

## 12. Review Questions

**Question 1.** For `byte[]{0x01, 0x02}`, which indices are `true` bits?  
**Answer:** `{0, 9}`. The first byte sets bit 0, and the second byte has low bit 1 set, so its global index is `8+1=9`.

**Question 2.** For `byte[]{(byte) 0x80}`, what are the values of `get(0)` and `get(7)`?  
**Answer:** `get(0) == false`, `get(7) == true`. In `BitSet`, bit 0 is the LSB.

**Question 3.** How many bytes does `BitSet.valueOf(new byte[]{0x05, (byte)0x81, 0x00}).toByteArray()` have?  
**Answer:** `2` bytes, with contents `05 81`. The high-weight `00` byte was stripped because it carries no true bits.

**Question 4.** Does changing `ByteBuffer.order(BIG_ENDIAN)` to `LITTLE_ENDIAN` change `BitSet.valueOf(ByteBuffer)` for the same byte sequence?  
**Answer:** No. The API maps individual bytes directly using its own little-endian convention; `ByteOrder` only affects multi-byte operations performed on the buffer.

**Question 5.** Which indices does `BitSet.valueOf(new long[]{Long.MIN_VALUE, 2L})` enable?  
**Answer:** `63` and `65`. The highest bit of word 0 and bit 1 of word 1.

**Question 6.** Are `length()`, `size()`, and `cardinality()` the same?  
**Answer:** No. `length()` = highest set index + 1; `size()` describes implementation representation capacity; `cardinality()` is the number of true bits.

**Question 7.** If a protocol uses 16-bit unsigned big-endian `12 34`, what is needed for `BitSet` to have the bit indices of the number `0x1234`?  
**Answer:** Switch the byte order to `34 12` (little-endian) before calling `valueOf(byte[])`. If the protocol also uses MSB-first for **bit index names**, handle the bit numbering convention as well.

**Question 8.** Why can `BitSet` not automatically remember a 256-bit field width when all bits are false?  
**Answer:** `BitSet` stores bit states, while `length()` is derived from the highest true bit. When all are false, `length()==0` and `toByteArray()` is empty. The 256-bit width is protocol metadata and must be stored separately.

## 13. Summary and Official Documentation

**Principles never to confuse:**

- `BitSet` assigns index **0** to the LSB of the first byte in byte representation.
- `valueOf(byte[])` and `toByteArray()` use little-endian: `bytes[n/8]` holds bit index `n`, at position `n%8` within the byte.
- `valueOf(long[])` and `toLongArray()` follow the same idea over 64-bit words: `longs[n/64]`, position `n%64`.
- `ByteBuffer.order()` does not change the per-byte direct interpretation rule of `BitSet.valueOf(ByteBuffer)`.
- `toByteArray()` does not preserve zero padding or original width: store fixed-width length **externally**.
- Byte order, bit numbering, and wire/transmission order are **separate concepts**; read the data source specification carefully before converting.

### Still-Valid Java API Sources

- [Java SE 17 — `java.util.BitSet`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/BitSet.html): `valueOf` for byte/long/buffer, bit index formulas, `toByteArray`, `toLongArray`, `length`, `size`, and `cardinality`.
- [Java SE 17 — `java.nio.ByteBuffer`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteBuffer.html): `position`, `limit`, and `order` for multi-byte primitives.
- [Java SE 17 — `java.nio.ByteOrder`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteOrder.html): `BIG_ENDIAN` and `LITTLE_ENDIAN`.
- [Java SE 17 — `java.util.Arrays`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Arrays.html): `copyOf` and array utilities for fixed-width data.