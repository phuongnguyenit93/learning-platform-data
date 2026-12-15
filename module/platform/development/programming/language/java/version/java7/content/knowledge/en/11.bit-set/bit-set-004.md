# Java 7 — BitSet: Exporting Data with `toByteArray()` and `toLongArray()`

## Lesson Objectives

`java.util.BitSet` is a structure that stores a set of bits with non-negative indices, supporting `set`, `clear`, `get`, `or`, `and`, `xor`, and other bit operations. When you need to **export bit state out of a program** — saving to a file, building a binary payload, passing between APIs, or constructing transport data — two important methods are:

- `byte[] toByteArray()`: exports as a sequence of bytes, with **lower-indexed bits first** and bytes in little-endian order.
- `long[] toLongArray()`: exports as a sequence of 64-bit `long` words, with **the word containing lower bits first**.

Both were added in **Java 7** and **remain valid in modern Java**. They do not export object metadata or a complete storage format with version, checksum, or fixed width. The returned array has the **minimum** length sufficient to hold the highest set bit; therefore, serializing to a specific protocol requires an exact understanding of bit numbering, bit placement within each byte/word, signed-value representation, and handling of trailing zero bits.

After this lesson, you will be able to:

1. Accurately predict `toByteArray()` and `toLongArray()` from a set of bit indices.
2. Understand the mapping formula from `n` to `bytes[n/8]` or `longs[n/64]` and the **least significant bit first** ordering.
3. Distinguish `BitSet.length()`, `size()`, and `cardinality()`; compute the exact exported data size.
4. Handle **signed** Java bytes without corrupting binary bits.
5. Restore a bit set from an array using `BitSet.valueOf(byte[])` or `BitSet.valueOf(long[])` and write round-trip tests.
6. Know how to build a **fixed-width** payload or design a storage contract with metadata instead of assuming the exported array preserves original width.
7. Avoid confusing little-endian `BitSet` with byte formats of external libraries, `BigInteger`, `ByteBuffer`, or a network protocol with a different byte order.
8. Understand the limits of array export with mutable `BitSet`, sparse data, and multithreaded programming.

The complete examples run on **JDK 17+** using `javac --release 17`. All stdout outputs are verified by real program execution, without relying on outdated Java knowledge.

## 1. Data Model: Indexed Bits, Not a Fixed-Width Binary String

A `BitSet` is a set of enabled (`true`) bits. Bit positions are numbered starting at **0**:

```java
BitSet flags = new BitSet();
flags.set(0);
flags.set(7);
flags.set(8);
System.out.println(flags); // {0, 7, 8}
```

This is an **illustrative snippet** placed inside a method, requiring `import java.util.BitSet;`. The positions `0`, `7`, `8` are indices, not byte values. This differs from some "bit string" representations that usually print the highest bit first.

Another critical point: **`BitSet` does not store a "business width" itself**. A bitset with bit `0` set and a bitset created with the intent of representing 32 flags that only has bit `0` set represent **the same set of bits** as far as `BitSet` is concerned, even though an external protocol might expect two different widths.

```text
Set bits: {0, 7, 8}

Byte 0 corresponds to bits 0..7:
  internal position: 7 6 5 4 3 2 1 0
  value:             1 0 0 0 0 0 0 1  = 0x81

Byte 1 corresponds to bits 8..15:
  internal position: 15 14 13 12 11 10 9 8
  value:             0  0  0  0  0  0  0 1 = 0x01

toByteArray() -> [0x81, 0x01] (low byte placed first)
```

**Note on notation:** In each byte row in the diagram, higher bit indices are printed on the left for readability, matching standard binary notation. In the **byte array**, the byte holding lower-indexed bits still comes **first**. Do not confuse display order when printing numbers with byte order when storing or transmitting data.

### 1.1. Three Measurements to Distinguish

| Property | Meaning | What is it used for? |
| --- | --- | --- |
| `length()` | Highest set bit index plus 1; 0 if empty | Calculating the minimum length needed for representation |
| `cardinality()` | Number of bits actually set | Counting true flags; **not export length** |
| `size()` | Number of bits of internal storage space currently held by the implementation | Capacity information; **should not be used as serialized width** |

Example with set bits `{0,7,8}`:

- `length() == 9` because the highest index is `8`.
- `cardinality() == 3`.
- `toByteArray().length == 2` because 2 bytes are needed to reach bit `8`.
- `size()` can be greater than `9` because `BitSet` allocates internal storage in blocks. It is not the data width you agreed upon with a receiving system.

## 2. `toByteArray()`: Formula Mapping Bits to Bytes

Per the API contract, for `BitSet bits`:

```text
byte[] bytes = bits.toByteArray();

bytes.length = (bits.length() + 7) / 8

bit n belongs to byte:
    byteIndex = n / 8
    bitOffset = n % 8

bits.get(n) ==
    ((bytes[n / 8] & (1 << (n % 8))) != 0)
```

These expressions apply only to indices still within the returned array; for any index beyond the returned array, the corresponding bit is `false`. The length formula above holds for normal valid `BitSet` states and reflects **omitting unnecessary high zero bytes**.

### 2.1. What Does Little-Endian Mean Here?

- `bytes[0]` holds bits with indices `0..7`.
- `bytes[1]` holds bits `8..15`.
- `bytes[2]` holds bits `16..23`.
- Within each byte, bit `n % 8` has weight `2^(n%8)`: bit `0` has weight 1, bit `7` has weight 128.

Consequently, if only bit `8` is set, the data is `[0x00, 0x01]`, **not** `[0x01, 0x00]`. Low byte first is something both sides must agree on when integrating with an external storage format.

### 2.2. Java `byte` Is Signed

Java `byte` has values from `-128` to `127`. When a byte has bit 7 set, its binary value may print as a negative number. For example:

- `0x81` corresponds to `-127` when viewed as `byte`.
- `0x80` corresponds to `-128`.
- `0xFF` corresponds to `-1`.

**Negative values in `Arrays.toString(byte[])` do not mean bits are corrupted**. Memory still holds the exact 8 binary bits; only the signed numeric interpretation differs. To view the unsigned value, use `Byte.toUnsignedInt(bytes[i])` or `bytes[i] & 0xFF`.

## 3. Program A — Exporting Bytes, Printing Hex, and Restoring

Save all of the following code to **`ByteExportDemo.java`**:

```java
import java.util.BitSet;
import java.util.Arrays;

public final class ByteExportDemo {
    public static void main(String[] args) {
        BitSet flags = new BitSet();
        flags.set(0);
        flags.set(7);
        flags.set(8);
        flags.set(15);
        flags.set(23);

        byte[] bytes = flags.toByteArray();
        System.out.println("bits=" + flags);
        System.out.println("length=" + flags.length());
        System.out.println("byteCount=" + bytes.length);
        System.out.println("signedBytes=" + Arrays.toString(bytes));
        System.out.print("hex=");
        for (int i = 0; i < bytes.length; i++) {
            if (i > 0) {
                System.out.print(" ");
            }
            System.out.printf("%02X", Byte.toUnsignedInt(bytes[i]));
        }
        System.out.println();
        System.out.println("roundTrip=" + flags.equals(BitSet.valueOf(bytes)));

        bytes[0] = 0;
        System.out.println("afterArrayMutation=" + flags.get(0));
    }
}
```

Run in the directory containing the file:

```bash
javac --release 17 -encoding UTF-8 ByteExportDemo.java
java ByteExportDemo
```

**Exact stdout:**

```text
bits={0, 7, 8, 15, 23}
length=24
byteCount=3
signedBytes=[-127, -127, -128]
hex=81 81 80
roundTrip=true
afterArrayMutation=true
```

### 3.1. Hand Calculation Before Running

The set bits are `{0,7,8,15,23}`.

| Byte | Bit positions contained in byte | Set bits | Hex value | Signed `byte` |
| --- | --- | --- | --- | --- |
| `bytes[0]` | 0..7 | 0, 7 | `0x81` | `-127` |
| `bytes[1]` | 8..15 | 8, 15 | `0x81` | `-127` |
| `bytes[2]` | 16..23 | 23 | `0x80` | `-128` |

- The highest bit is `23`, so `length() == 24` and the byte count is `(24 + 7) / 8 == 3`.
- Printing `Arrays.toString(bytes)` uses the signed representation and produces `[-127, -127, -128]`.
- The hex line uses `Byte.toUnsignedInt`, displaying `81 81 80`.
- `BitSet.valueOf(bytes)` interprets the byte sequence in the same little-endian order and reconstructs the exact bits; `roundTrip=true`.
- Assigning `bytes[0] = 0` **after exporting** leaves `flags` unchanged: `afterArrayMutation=true`. The array returned by `toByteArray()` is a new copy of the data, not a live window that mutates bits inside `BitSet`.

### 3.2. Do Not Confuse Hex Display Format with Endianness

The line `hex=81 81 80` prints **in array byte order**. Another library may expect a big-endian sequence or an MSB-first bit sequence; in that case, the same hex characters can mean something different.

When writing a protocol, explicitly specify:

1. Where is bit `0`?
2. Which bit indices does the first byte contain?
3. Within a byte, is bit offset `0` the least-significant or most-significant bit?
4. Is the payload allowed to omit high 0 bytes?
5. What is the maximum/minimum width, and is there separate metadata?

Never leave two ends of a system to "guess" these questions.

## 4. `toLongArray()`: 64-Bit Words and Low-First Ordering

`toLongArray()` exports the `BitSet` contents as a `long[]` array. Each element contains **64 bit positions**:

```text
long[] words = bits.toLongArray();

words.length = (bits.length() + 63) / 64

bit n belongs to long:
    wordIndex = n / 64
    bitOffset = n % 64

bits.get(n) ==
    ((words[n / 64] & (1L << (n % 64))) != 0)
```

As with byte arrays, the access formula applies only while `wordIndex` is within the array; any bit beyond the exported data is `false`. The returned array omits **unnecessary high zero longs**.

### 4.1. Order and Meaning of 64-Bit Words

- `words[0]` represents bits `0..63`.
- `words[1]` represents bits `64..127`.
- `words[2]` represents bits `128..191`.
- Within each word, bit offset 0 has weight `1L`; bit offset 63 is the highest bit.

**Important:** A `long[]` array holds **64-bit values**, not directly a byte stream in a file/network format. If you need to convert each `long` into bytes, you must explicitly define and apply a byte order; you cannot treat "Java `long[]` is already little-endian" as a guarantee of how an arbitrary binary library will encode a `long` to bytes.

### 4.2. The `long` Type Is Also Signed

A `long` with bit 63 set is represented as a negative signed number. That does not alter the bit contents:

- `0x8000000000000000L` corresponds to `Long.MIN_VALUE`.
- If both bit 0 and bit 63 are set, the first word is `0x8000000000000001`, which prints in signed decimal as `-9223372036854775807`.
- To inspect binary/hex form without sign interpretation, use `Long.toHexString(word)` or bitwise operations.

Do not compare the signed decimal values in `Arrays.toString(long[])` directly against protocol docs written with unsigned longs and conclude the data differs. Compare the **64-bit pattern**.

## 5. Program B — Exporting Longs Across the 63/64 and 127/128 Boundaries

Save as **`LongExportDemo.java`**:

```java
import java.util.Arrays;
import java.util.BitSet;

public final class LongExportDemo {
    public static void main(String[] args) {
        BitSet flags = new BitSet();
        for (int bit : new int[]{0, 63, 64, 70, 130}) {
            flags.set(bit);
        }
        long[] words = flags.toLongArray();
        System.out.println("bits=" + flags);
        System.out.println("length=" + flags.length());
        System.out.println("longCount=" + words.length);
        System.out.println("longValues=" + Arrays.toString(words));
        System.out.print("hexWords=");
        for (int i = 0; i < words.length; i++) {
            if (i > 0) {
                System.out.print(" ");
            }
            System.out.print(Long.toHexString(words[i]).toUpperCase());
        }
        System.out.println();
        System.out.println("roundTrip=" + flags.equals(BitSet.valueOf(words)));
        words[0] = 0;
        System.out.println("afterArrayMutation=" + flags.get(63));
    }
}
```

Run commands:

```bash
javac --release 17 -encoding UTF-8 LongExportDemo.java
java LongExportDemo
```

**Exact stdout:**

```text
bits={0, 63, 64, 70, 130}
length=131
longCount=3
longValues=[-9223372036854775807, 65, 4]
hexWords=8000000000000001 41 4
roundTrip=true
afterArrayMutation=true
```

### 5.1. Explaining Each `long` Element

| Position | Bit range | Set bits | Hex content |
| --- | --- | --- | --- |
| `words[0]` | 0..63 | 0, 63 | `8000000000000001` |
| `words[1]` | 64..127 | 64, 70 | `41` (i.e. 0x41) |
| `words[2]` | 128..191 | 130 | `4` (i.e. 0x4) |

- The highest set bit is `130`, so `length() == 131`.
- Number of `long`s = `(131 + 63) / 64 == 3`.
- `words[0]` has the highest bit of a signed long set, so it prints as a negative number in decimal.
- `words[1]` has offsets `64-64 = 0` and `70-64 = 6`, so `1 + 64 = 65`, hex `0x41`.
- `words[2]` has offset `130-128 = 2`, so `1L << 2 == 4`.
- `BitSet.valueOf(words)` reconstructs the exact bit set.
- Mutating `words[0]` after exporting **does not modify the original `BitSet`**, since it is a new array.

### 5.2. When Should You Choose `long[]`?

`long[]` is suitable when the consumer operates on **64-bit words** for bitwise processing, computation, or integration with Java APIs accepting `long[]`. `byte[]` is better when an API accepts **byte payloads**, files, sockets, or binary codecs. Neither choice automatically handles metadata, logical size, or an external protocol's endianness.

**Do not** switch to `long[]` simply believing it saves binary storage space: one `long` takes 8 bytes, and exporting as `long[]` can carry extra trailing zero bits in the final word. The two arrays are **two representations**, not equal-sized elements.

## 6. Minimum Length: High Zero Bits Are Not Stored

Both export methods create an array just large enough to reach bit `length()-1`. Thus the lengths are:

```text
byteCount = (bitSet.length() + 7) / 8
longCount = (bitSet.length() + 63) / 64
```

This is not `size()/8` or `cardinality()/8`.

- If the `BitSet` is empty (no bits set), `length() == 0`, and both methods return a **0-length array**.
- If bit `0` is set, byte export has 1 element and long export has 1 element.
- If bit `15` is set, byte export has 2 elements while long export still has 1.
- If the highest bit is cleared, the exported size can **shrink** even if the object previously had a larger capacity.
- Two `BitSet` instances with the same set bits produce identical exported contents, even if they were previously allocated with different capacities.

An application may need an exact **256-bit** representation for a bitmap. If all bits are 0, `toByteArray()` does not return 32 bytes; it returns **`new byte[0]`** in length. If a protocol requires 32 bytes, padding and width tracking are required.

## 7. Program C — Empty, Capacity, Clear, and Export Size

Save into **`MinimalLengthDemo.java`**:

```java
import java.util.BitSet;
import java.util.Arrays;

public final class MinimalLengthDemo {
    public static void main(String[] args) {
        BitSet empty = new BitSet(256);
        System.out.println("emptyLength=" + empty.length());
        System.out.println("emptySize=" + empty.size());
        System.out.println("emptyBytes=" + empty.toByteArray().length);
        System.out.println("emptyLongs=" + empty.toLongArray().length);

        BitSet set = new BitSet(256);
        set.set(0);
        set.set(15);
        System.out.println("beforeLength=" + set.length());
        System.out.println("beforeBytes=" + set.toByteArray().length);
        System.out.println("beforeLongs=" + set.toLongArray().length);

        set.clear(15);
        System.out.println("afterLength=" + set.length());
        System.out.println("afterBytes=" + set.toByteArray().length);
        System.out.println("afterLongs=" + set.toLongArray().length);

        set.clear();
        System.out.println("clearedBytes=" + set.toByteArray().length);
        System.out.println("clearedLongs=" + set.toLongArray().length);
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 MinimalLengthDemo.java
java MinimalLengthDemo
```

Output on the tested JDK:

```text
emptyLength=0
emptySize=256
emptyBytes=0
emptyLongs=0
beforeLength=16
beforeBytes=2
beforeLongs=1
afterLength=1
afterBytes=1
afterLongs=1
clearedBytes=0
clearedLongs=0
```

### 7.1. Analysis

`new BitSet(256)` requests capacity to hold at least 256 bits under the implementation's storage management. In the test, `size()` reports 256, yet **no** bits are set, so `length() == 0` and both export arrays are empty.

When bit `15` is set, the highest bit is 15, so `length() == 16`, requiring 2 bytes and 1 long. After `clear(15)`, the remaining highest bit is 0, so `length() == 1`, requiring 1 byte and 1 long. Once all bits are cleared, both exports have length 0.

**Rule:** Do not store `size()` as the "number of meaningful bits" when your data consists of enabled flags. `size()` relates to storage capacity and does not reflect a protocol-determined width. If you must know that a bit set represents exactly 256 positions, the metadata `256` must live in the **contract outside `BitSet`**.

### 7.2. 8-Bit and 64-Bit Boundaries

| Highest set bit | `length()` | Minimum bytes | Minimum longs |
| --- | ---: | ---: | ---: |
| No bits set | 0 | 0 | 0 |
| 0 | 1 | 1 | 1 |
| 7 | 8 | 1 | 1 |
| 8 | 9 | 2 | 1 |
| 15 | 16 | 2 | 1 |
| 63 | 64 | 8 | 1 |
| 64 | 65 | 9 | 2 |
| 127 | 128 | 16 | 2 |
| 128 | 129 | 17 | 3 |

The table clearly shows: **the exported element count depends on the highest set bit position**, not on how many flags are true.

## 8. `BitSet.valueOf(...)` and Round-Trip Restoration

The two corresponding directions:

```java
byte[] binary = bits.toByteArray();
BitSet fromBytes = BitSet.valueOf(binary);

long[] words = bits.toLongArray();
BitSet fromLongs = BitSet.valueOf(words);
```

This is an **illustrative snippet** requiring `import java.util.BitSet` and an already created variable `bits`. For a normal `BitSet` with no concurrent modification during export, both round-trips preserve **the set bits**:

```text
bits.equals(BitSet.valueOf(bits.toByteArray())) == true
bits.equals(BitSet.valueOf(bits.toLongArray())) == true
```

### 8.1. What Does Round-Trip Preserve?

- Preserves all set bit positions.
- Bit positions not included in the array are interpreted as `false`.
- Does not preserve "previously allocated capacity", protocol width, or the number of trimmed high 0 bytes.
- Does not automatically preserve metadata such as version, checksum, external library bit order, timestamp, or business constraints.
- The array from export is **independent data**; modifying the returned array does not directly modify the original `BitSet`'s state. Conversely, `valueOf(...)` uses the data contents at restoration time; subsequent mutations to the source array should not be treated as operations on the constructed `BitSet`.

A successful round-trip **only proves that the two Java APIs' contracts are compatible with each other**. It does not prove that a non-Java program reads the same byte order or width as expected.

### 8.2. High Zero Bytes Are Normalized

Example with an externally supplied array:

```java
byte[] padded = {1, 0, 0};
BitSet bits = BitSet.valueOf(padded);
byte[] canonical = bits.toByteArray();
// canonical is [1], without the two trailing zero bytes.
```

This is an **illustrative snippet**; requires importing `BitSet`. Both input `[1,0,0]` and output `[1]` represent the same bit set with only bit `0` set. However, if a protocol requires exactly 3 bytes, **you cannot rely on `toByteArray()` alone to preserve that width**.

## 9. Fixed Width and Storage Contract

A practical problem: an external system requires **exactly 4 bytes**, with bit `0` as the first flag and bit `31` as the last flag.

A `BitSet` with bits `0` and `12` set will export at least 2 bytes:

```text
bits = {0, 12}
toByteArray() = [0x01, 0x10]
```

If sent directly, the payload is only 2 bytes long and **violates the 4-byte contract**. The proper approach is to **validate that all bits lie within bounds**, then pad the **end of the array** with zero bytes, because low bytes come first.

### Program D — `FixedWidthDemo.java`

```java
import java.util.BitSet;
import java.util.Arrays;

public final class FixedWidthDemo {
    private static byte[] encode(BitSet bits, int widthBytes) {
        if (widthBytes < 0 || (long) bits.length() > (long) widthBytes * 8L) {
            throw new IllegalArgumentException("bit set does not fit");
        }
        return Arrays.copyOf(bits.toByteArray(), widthBytes);
    }

    public static void main(String[] args) {
        BitSet flags = new BitSet();
        flags.set(0);
        flags.set(12);
        byte[] fixed = encode(flags, 4);
        System.out.println("minimal=" + Arrays.toString(flags.toByteArray()));
        System.out.println("fixed=" + Arrays.toString(fixed));
        System.out.println("fixedLength=" + fixed.length);
        System.out.println("decoded=" + BitSet.valueOf(fixed));
        System.out.println("equal=" + flags.equals(BitSet.valueOf(fixed)));

        try {
            encode(flags, 1);
            System.out.println("unexpected-success");
        } catch (IllegalArgumentException e) {
            System.out.println("reject=" + e.getMessage());
        }

        byte[] leadingZeroSuffix = new byte[]{1, 0, 0};
        BitSet decoded = BitSet.valueOf(leadingZeroSuffix);
        System.out.println("decodedLength=" + decoded.length());
        System.out.println("canonical=" + Arrays.toString(decoded.toByteArray()));
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 FixedWidthDemo.java
java FixedWidthDemo
```

Stdout:

```text
minimal=[1, 16]
fixed=[1, 16, 0, 0]
fixedLength=4
decoded={0, 12}
equal=true
reject=bit set does not fit
decodedLength=1
canonical=[1]
```

### 9.1. Why Must You Check Size Before Copying?

`Arrays.copyOf(source, requestedLength)` can **truncate the end** if `requestedLength` is smaller than the source length. With bit data, truncating the end can **silently drop high set bits** without raising an error. In the example, the guard:

```java
(long) bits.length() > (long) widthBytes * 8L
```

prevents a set bit from falling outside the allowed domain. Casting to `long` before multiplying avoids overflow when computing `widthBytes * 8` as `int` for large values.

This method is an example for **width measured in bytes** and a `BitSet`-style little-endian contract. If the protocol requires a bit count not divisible by 8 (for example 13 bits), you must verify **the highest bit is less than 13**, and also specify how unused bits in the last byte are zeroed. You cannot rely solely on byte count as the complete contract for every format.

### 9.2. Why Pad at the End?

`toByteArray()` puts the byte holding low bits first. Thus you keep existing elements intact and append `0` bytes at the **end**, rather than prepending zeros which would shift every bit's position.

If an external format requires big-endian, you must apply an **agreed-upon byte-order conversion step**, never guessing whether to pad the front or back by intuition. Codec design needs tests on both sides.

### 9.3. Decoding When Width Is Not Stored Inside `BitSet`

When receiving a fixed 4-byte array, `BitSet.valueOf(bytes)` restores the set bits, but does not store "the width was 32 bits" inside the `BitSet`. If internal APIs need to know that 32 bits is the valid domain, store `widthBits=32` separately from the object or wrap it in a value type with its own contract.

This is important for:
- Versioned flags with reserved positions for future expansion.
- Permission/feature bitmaps with a fixed total flag count.
- Device communication frames or binary payloads following a defined standard.
- Encodings with a header recording width/schema version.

Do not treat `BitSet.size()` as the place to recover protocol width after decoding; it reflects storage management, not the number of business-meaningful bits.

## 10. Program E — Bit Boundaries and Independent Source Arrays

Save as **`BoundaryAndCopyDemo.java`**:

```java
import java.util.BitSet;
import java.util.Arrays;

public final class BoundaryAndCopyDemo {
    public static void main(String[] args) {
        int[] indexes = {7, 8, 63, 64};
        BitSet bits = new BitSet();
        for (int index : indexes) {
            bits.set(index);
        }
        System.out.println("bit7=" + bits.get(7));
        System.out.println("bit8=" + bits.get(8));
        System.out.println("bit63=" + bits.get(63));
        System.out.println("bit64=" + bits.get(64));
        System.out.println("length=" + bits.length());
        System.out.println("byteCount=" + bits.toByteArray().length);
        System.out.println("longCount=" + bits.toLongArray().length);
        System.out.println("byteHexFirst=" + Integer.toHexString(
                Byte.toUnsignedInt(bits.toByteArray()[0])));
        System.out.println("byteHexSecond=" + Integer.toHexString(
                Byte.toUnsignedInt(bits.toByteArray()[1])));
        System.out.println("lastByte=" + bits.toByteArray()[8]);

        byte[] originalBytes = {0, -128, 1, 0};
        BitSet restored = BitSet.valueOf(originalBytes);
        System.out.println("restored=" + restored);
        originalBytes[1] = 0;
        System.out.println("afterInputMutation=" + restored.get(15));
        System.out.println("canonicalBytes=" + Arrays.toString(restored.toByteArray()));
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 BoundaryAndCopyDemo.java
java BoundaryAndCopyDemo
```

Stdout:

```text
bit7=true
bit8=true
bit63=true
bit64=true
length=65
byteCount=9
longCount=2
byteHexFirst=80
byteHexSecond=1
lastByte=1
restored={15, 16}
afterInputMutation=true
canonicalBytes=[0, -128, 1]
```

### 10.1. Interpretation

- Setting bit `7` produces `0x80` in the first byte.
- Setting bit `8` produces `0x01` in the second byte.
- Setting bit `63` stays in `words[0]`, yet in the eighth byte (index 7).
- Setting bit `64` creates element `words[1]` and the ninth byte (index 8).
- The highest bit is 64, so `length() == 65`; `byteCount` is `ceil(65/8) = 9` and `longCount` is `ceil(65/64) = 2`.
- The input array `{0, -128, 1, 0}` corresponds to byte index 1 having bit offset 7 (global bit `15`), byte index 2 having offset 0 (global bit `16`); the trailing 0 byte adds no bits.
- After constructing `BitSet`, mutating `originalBytes[1]` does not alter the restored bit set (`afterInputMutation=true`).
- Re-exporting produces the minimal form `[0, -128, 1]`, dropping the trailing high 0 byte.

### 10.2. Reading Signed `byte[]` Properly

`Byte.toUnsignedInt` is supported on modern JDKs and is well suited when printing hex values. Example:

```java
int unsigned = Byte.toUnsignedInt((byte) 0x80); // 128
boolean highBit = (unsigned & 0x80) != 0;       // true
```

This is an illustrative code snippet. Do not write comparisons like `bytes[i] > 127` because a signed Java `byte` can never exceed 127. To test bits, use bit masks as in the `BitSet` formula.

## 11. Exporting Data to a Protocol: What Must Be Agreed Upon First

`toByteArray()` and `toLongArray()` are **representation helpers**, not standalone self-describing serialization formats. Before saving or sending over a network, establish the contract:

| Contract element | Questions to answer |
| --- | --- |
| Bit positions | Which flag does bit 0 represent? Are there reserved bits? |
| Bit order within a byte | Is offset `0` the least-significant or most-significant bit? |
| Byte order | Does the low byte come first or last in the payload? |
| Word order | If sending `long[]`, what is the order of the 64-bit words? |
| Byte order of a `long` when encoded | Use little-endian or big-endian for the 8 bytes of each word? |
| Width | Minimal or fixed form, and how many bits/bytes? |
| Trailing zeros | May high zero bytes/words be omitted? |
| Schema version | Can bit positions be reassigned meanings in other versions? |
| Input limits | What is the maximum payload length? Largest valid bit index? |
| Integrity | Is there a length header, checksum, or corruption check? |

### 11.1. Little-Endian in the API Does Not Make the Network Little-Endian

`BitSet.toByteArray()` produces low bytes first. However, a standard `ByteBuffer` uses an API-defined byte order (the default for `ByteBuffer` is big-endian), and protocol libraries may enforce different rules. If you pass `long[]` through a byte-oriented writer, that writer uses its own byte order, **not inferred from `BitSet`**.

The example below only illustrates specifying byte order when encoding **one `long` into 8 bytes**, not a general-purpose serializer:

```java
ByteBuffer buffer = ByteBuffer.allocate(Long.BYTES)
        .order(ByteOrder.LITTLE_ENDIAN);
buffer.putLong(0x0000000000000041L);
byte[] out = buffer.array(); // [65, 0, 0, 0, 0, 0, 0, 0]
```

This is an **illustrative snippet** requiring `import java.nio.ByteBuffer` and `java.nio.ByteOrder`. It shows how, when a **fixed 8-byte** format is needed, the `long` value 65 can be written in little-endian. In a real system, to convert multiple words while preserving width, you must define the word count, bounds, and trailing-zero handling.

Do not use `new BigInteger(bytes)` assuming it preserves `BitSet` semantics, because `BigInteger(byte[])` has its own signed two's-complement **big-endian** rules. If you must interoperate with `BigInteger`, choose the constructor/API and reversal/signedness steps according to a verified specification rather than converting ad hoc.

### 11.2. Interoperating with Byte Streams in Other Languages

When designing a decoder for Python, Go, C, Rust, or an external service:

- Explicitly state that the first byte contains bits `0..7`.
- The last byte may contain only a few significant low bits with the remaining high bits equal to 0.
- To read bit `n`: access byte `n/8` and mask `1 << (n%8)` if within payload bounds.
- For `long[]`, each word `longs[i]` contains `64` bits starting at `64*i`.
- If the data stores width separately, verify after decoding that no invalid bits exist outside that width.
- Establish fixed test vectors such as `{0,7,8} => 81 01` or `{0,63,64}` on both sides.

Do not rely on `BitSet.toString()`, which displays **a list of set bit indices** like `{0, 7, 8}`, as a wire format. That string is useful for debugging, not as a stable binary codec designed for a protocol.

## 12. Sparse Data, Size, and Export Cost

`BitSet` is generally efficient when manipulating bits within a moderate range, especially when bitwise operations are needed. However, these exported arrays **are not a sparse list of set bit indices**. If there is only **one bit at a very large index**, `toByteArray()` still has to allocate enough bytes from bit 0 up to that position.

Semantic example:

```java
BitSet sparse = new BitSet();
sparse.set(1_000_000);
int byteCount = sparse.toByteArray().length; // 125001
int longCount = sparse.toLongArray().length; // 15626
```

The snippet above is **illustrative**. Calculation:

- The highest bit is 1,000,000, so `length() = 1,000,001`.
- `ceil(1_000_001/8) = 125001` bytes.
- `ceil(1_000_001/64) = 15626` longs.
- `cardinality() = 1` even though the exported arrays must contain many zero values in between.

Do not confuse a long array with having many true bits. For extremely sparse data at very large indices, you may need a **list of set indices** representation or a specialized sparse structure, depending on the problem and operation frequency. Do not automatically choose `BitSet` for every index set just because it is bit-compact in theory.

### 12.1. Do Not Export Unnecessarily in a Hot Loop

Each call to `toByteArray()`/`toLongArray()` creates an array containing a snapshot of the bit representation at the time of the call. Calling it repeatedly in a tight loop can cause allocation and copying overhead. If you only need to check `get`, `nextSetBit`, `cardinality`, or do bitwise math in Java, using `BitSet` directly may make more sense.

When performance truly matters, benchmark with your application's data. Do not assume `toLongArray()` is always faster than `toByteArray()` just because each element holds 64 bits; the two APIs serve different consumers and conversion costs.

### 12.2. Thread-Safety and Snapshot Consistency

`BitSet` is mutable and does not automatically guarantee thread safety for concurrent access. If one thread is calling `set`/`clear` while another thread exports, do not rely on the output being a consistent business snapshot without proper synchronization.

You can use clear ownership, locking, or a stable copy before serializing, depending on requirements. Do not treat the independence of the returned array from the original object as proof that export is **atomic** under arbitrary concurrent modification.

## 13. Edge Cases and False Assumptions

### 13.1. An Empty Export Array Can Be Completely Valid

`new BitSet().toByteArray().length == 0` and `new BitSet().toLongArray().length == 0` are normal. Do not interpret length 0 as an I/O error or assume there must be at least 1 byte/word just to represent an "empty bitmap".

If an external protocol disallows empty payloads, build the **protocol's storage representation**, such as zero-padding to the full width; do not change `BitSet` semantics.

### 13.2. Do Not Use `cardinality()` to Compute Byte Count

A bit set with 1 position set at bit `130` requires 17 bytes and 3 longs, even though `cardinality()==1`. Computing by `cardinality` will truncate data.

### 13.3. Do Not Use `size()` to Infer Minimum Length

`BitSet` capacity is a storage detail. An empty `BitSet(256)` still exports 0 bytes. If a 256-bit record is needed, width metadata must be maintained by the API/protocol.

### 13.4. Do Not Reverse Bytes Thinking `toByteArray()` Is Big-Endian

Bit `8` belongs in `bytes[1]`, offset 0. Reversing the bytes of a small array changes the meaning of bit indices. Only convert endianness if **explicitly** required by an external format, and verify with concrete test vectors.

### 13.5. Do Not Treat Negative Signed `byte`/`long` Values as Corrupted Data

Value `-128` is the pattern `0x80`; value `Long.MIN_VALUE` is the pattern with bit 63 set. Use masks, `Byte.toUnsignedInt`, or hex to read bits accurately.

### 13.6. Do Not Infer Byte Width from the Maximum Bits in a Schema

A 128-flag schema does not mean `toByteArray()` always returns 16 bytes. If the highest currently set bit is only bit `0`, the output has 1 byte. Padding is needed if the protocol is fixed-width.

### 13.7. Do Not Assume `valueOf` Preserves Trailing Zero Bytes

`BitSet.valueOf(new byte[]{1,0,0}).toByteArray()` returns `[1]`; it preserves the bit pattern, not the padding/width of the input array.

### 13.8. Do Not Think `long[]` Is Already a Little-Endian Byte Sequence

`long[]` is an array of typed words; when writing to a file, you must specify the writer and byte order. Two output paths can encode the same bitset yet have different padding sizes.

### 13.9. Do Not Use `toString()` Instead of a Codec

`BitSet.toString()` displays bit indices in human-readable format. It is not a payload specification with width, version, or byte order for external systems.

### 13.10. Do Not Drop High Bits When Copying Arrays

`Arrays.copyOf(bits.toByteArray(), fixedWidth)` can truncate if the width is insufficient. Always check maximum bit index and overflow conditions beforehand.

### 13.11. Do Not Assume Mutating the Exported Result Updates the BitSet

Modifying `bytes[0]` or `words[0]` does not update the bits stored in `BitSet`. To change the bitset, use `set`/`clear` or reconstruct with `valueOf` and replace the object per application contract.

### 13.12. Do Not Ignore Input Limits from the Network

External data can be very large. Before calling `valueOf` or allocating, check payload length, quota, width, version, and error policies. With untrusted data, never allocate huge arrays solely based on an unvalidated length field.

## 14. Complete Test Matrix

The following scenarios can serve as tests when implementing an exporter/importer:

| `BitSet` state | `length` | `toByteArray().length` | `toLongArray().length` | Assertion to verify |
| --- | ---: | ---: | ---: | --- |
| Empty | 0 | 0 | 0 | No automatic padding |
| `{0}` | 1 | 1 | 1 | Lowest bit |
| `{7}` | 8 | 1 | 1 | First byte has pattern `0x80` |
| `{8}` | 9 | 2 | 1 | Crosses into second byte |
| `{63}` | 64 | 8 | 1 | Highest bit of first long |
| `{64}` | 65 | 9 | 2 | Crosses into second long |
| `{127}` | 128 | 16 | 2 | Highest bit of second long |
| `{128}` | 129 | 17 | 3 | Crosses into third long |
| `{0,7,8,15,23}` | 24 | 3 | 1 | Byte hex `81 81 80` |
| `{0,63,64,70,130}` | 131 | 17 | 3 | Long hex `8000000000000001 41 4` |

### 14.1. Correctness of the Transformation

For any `BitSet` within the supported range:

```text
original.equals(BitSet.valueOf(original.toByteArray())) == true

original.equals(BitSet.valueOf(original.toLongArray())) == true

toByteArray().length == (original.length() + 7) / 8

toLongArray().length == (original.length() + 63) / 64
```

Furthermore, within the byte array bounds:

```text
original.get(n) == ((bytes[n / 8] & (1 << (n % 8))) != 0)
```

And within the long array bounds:

```text
original.get(n) == ((longs[n / 64] & (1L << (n % 64))) != 0)
```

### 14.2. Property Test with a Deterministic Dataset

To reduce the risk of missing boundary checks, you can run a set of 2,000 random bit states **with a fixed seed**, verifying simultaneously:

- Byte and long lengths according to the formulas.
- Round-trip for both export forms.
- Every bit in the range 0..319 matches both representations exactly.

Save the following program to **`BitSetPropertyChecks.java`**:

```java
import java.util.BitSet;
import java.util.Random;

public final class BitSetPropertyChecks {
    public static void main(String[] args) {
        Random random = new Random(20261104L);
        int checked = 0;
        for (int trial = 0; trial < 2000; trial++) {
            BitSet bits = new BitSet();
            for (int k = 0; k < 70; k++) {
                int bit = random.nextInt(300);
                if (random.nextBoolean()) {
                    bits.set(bit);
                } else {
                    bits.clear(bit);
                }
            }
            byte[] b = bits.toByteArray();
            long[] l = bits.toLongArray();
            if (b.length != (bits.length() + 7) / 8) {
                throw new AssertionError("byte length");
            }
            if (l.length != (bits.length() + 63) / 64) {
                throw new AssertionError("long length");
            }
            if (!bits.equals(BitSet.valueOf(b)) || !bits.equals(BitSet.valueOf(l))) {
                throw new AssertionError("round trip");
            }
            for (int index = 0; index < 320; index++) {
                boolean fromBytes = index < b.length * 8
                        && ((b[index / 8] & (1 << (index % 8))) != 0);
                boolean fromLongs = index < l.length * 64
                        && ((l[index / 64] & (1L << (index % 64))) != 0);
                if (bits.get(index) != fromBytes || bits.get(index) != fromLongs) {
                    throw new AssertionError("bit mismatch at " + index);
                }
            }
            checked++;
        }
        System.out.println("roundTrips=" + checked);
        System.out.println("bitMappingVerified=true");
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 BitSetPropertyChecks.java
java BitSetPropertyChecks
```

Exact stdout:

```text
roundTrips=2000
bitMappingVerified=true
```

The seed makes the test repeatable. It is a **supplementary test**, not a replacement for boundary test vectors at 7/8, 63/64, trailing zeros, or cross-system protocol integration tests. In CI, you can keep this test since it uses bounded inputs and iterations with no external dependencies.

## 15. Project Adoption Workflow

When you need to export a real `BitSet`:

1. **Identify the output consumer:** do you need `byte[]` (I/O, codec) or `long[]` (64-bit word processing logic)?
2. **Define bit numbering:** which flag is bit 0, are there reserved bits, is there a schema version?
3. **Define size rules:** minimal like the Java API or fixed-size as required by an external format?
4. **Check bounds:** highest bit index, width, size limit, potential overflow/truncation.
5. **If fixed width:** normalize to the agreed byte order, padding/copying after validation.
6. **If writing `long[]` to bytes:** specify little/big-endian for each `long` in the external codec.
7. **Test round-trip in Java:** `valueOf(toByteArray())` and `valueOf(toLongArray())` must preserve set bits.
8. **Test interoperability:** verify test vectors with bits 0, 7, 8, 63, 64, 127, 128 and empty bitset on both sides.
9. **Check signed data:** when logging/debugging, use unsigned/hex; do not treat negative bytes as errors.
10. **Assess snapshots/concurrency:** do not export while state is being modified without proper coordination.
11. **Document the public API contract:** format, byte order, width, version, bit flag semantics.
12. **Measure cost when needed:** sparse data, frequent exports, or large payloads can create substantial allocations.

### Code Review Checklist

- [ ] No confusion between `length()`, `size()`, and `cardinality()`.
- [ ] Bytes are not reversed when using `BitSet.toByteArray()`.
- [ ] Tests verify bit `n` lies in byte `n/8`, offset `n%8`.
- [ ] Tests verify bit `n` lies in long `n/64`, offset `n%64`.
- [ ] Signed `byte`/`long` understood, using unsigned/hex to compare patterns.
- [ ] Verified that an empty bitset returns an empty array.
- [ ] Verified that clearing high bits can shorten the exported array.
- [ ] If payload is fixed-size, padded on the correct side and checked that bits do not exceed width.
- [ ] If format is external to Java, clear endianness contract and cross-language tests exist.
- [ ] Round-trip tests exist using both `BitSet.valueOf` overloads.
- [ ] Exported arrays are not assumed to share storage with the BitSet.
- [ ] Memory/payload limits are enforced and lack of synchronization during mutable serialization is avoided.

## 16. Practice Exercises

**Exercise 1 — Compute bytes from bit indices.** Given a `BitSet` with bits `{0,1,7,8,14}`, manually compute `toByteArray()` in hex and the byte count. Then write a `BitSet` program to verify.

**Exercise 2 — 7/8 boundary.** Set only bit `7` and compare against setting only bit `8`. What are the length and nonzero position of `toByteArray()`?

**Exercise 3 — 63/64 boundary.** For `{63,64}`, predict `toLongArray().length`, which element is negative in signed decimal, and what hex pattern each long has.

**Exercise 4 — Signed values.** Why does byte `0x80` print as `-128`? Write code using `Byte.toUnsignedInt` to return `128`, then verify bit offset `7` is set.

**Exercise 5 — Clearing high bits.** Given `{0,15}`, print both export lengths, clear bit `15`, and print again. Why is `size()` unsuitable as a basis for truncating payloads?

**Exercise 6 — Fixed width.** A protocol requires exactly 8 bytes. Use the approach from `FixedWidthDemo` to encode `{0,12,63}`; try `{64}` and confirm encoding must be rejected.

**Exercise 7 — Receiving padded data.** Decode `new byte[]{1,0,0,0}`, then export again. Why is the minimal output only `[1]`? How do you send back exactly 4 bytes if needed?

**Exercise 8 — Words and bytes.** Set bits `63` and `64`. Compare `toByteArray().length` and `toLongArray().length`; explain why the two arrays cannot be compared directly by element count to deduce byte size.

**Exercise 9 — Interop.** One service writes a bitmap in big-endian, while another restores it with `BitSet.valueOf(byte[])`. Specify a test vector that catches the byte-order mismatch before deployment.

**Exercise 10 — Sparse.** A `BitSet` only has bit `1_000_000` set. Compute the byte and long export sizes; compare with sending a single integer index. Which problems suit a sparse representation over a dense one?

**Exercise 11 — Concurrency.** One thread can `set`/`clear` flags while another thread calls `toByteArray`. Why must you not assume the output is an atomic snapshot? Propose an ownership or synchronization solution.

**Exercise 12 — Property test.** Run `BitSetPropertyChecks` and add fixed test bits at boundaries 7/8, 63/64, 127/128. State why seeded property tests do not replace integration tests with non-Java protocols.

## Official Documentation Still in Effect

- [Java SE 17 — `java.util.BitSet` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/BitSet.html): contracts for `toByteArray()`, `toLongArray()`, `valueOf(byte[])`, `valueOf(long[])`, `length()`, `size()`, `cardinality()`, and bit order description.
- [Java SE 17 — `java.lang.Byte` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Byte.html): `Byte.toUnsignedInt` and converting signed byte values to unsigned int.
- [Java SE 17 — `java.lang.Long` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Long.html): signed long representation, `toHexString`.
- [Java SE 17 — `java.util.Arrays` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Arrays.html): `copyOf` used for fixed-size padding after verifying no bits are truncated.
- [Java SE 17 — `java.nio.ByteBuffer` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteBuffer.html): operations for converting longs to bytes and byte order when encoding protocols.
- [Java Language Specification 17 — `4.2 Primitive Types and Values](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html#jls-4.2): semantics of `byte` and `long` in Java.

**Conclusion:** `BitSet.toByteArray()` exports low bytes first, and `BitSet.toLongArray()` exports low 64-bit words first; both return the **minimal array containing all set bits**. Use `BitSet.valueOf` to restore the bit set, but do not assume they automatically store **width, version, or byte order of non-Java protocols**. Check bit position formulas, signed bytes, padding, bounds, and round-trips before sending data into I/O or inter-system communication.