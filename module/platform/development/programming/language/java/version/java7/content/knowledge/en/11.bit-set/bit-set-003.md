# Converting from Byte or Long Arrays Using `BitSet.valueOf` (Java 7+)

> **Topic:** Converting bit data stored in `byte[]` or `long[]` into `java.util.BitSet` using the static `BitSet.valueOf(...)` methods. The focus is on the **least-significant bit first rule (little-endian bit order within each element and lowest-index element first)**, how to compute bit indices, the difference between integer sign and bit patterns, converting back with `toByteArray()`/`toLongArray()`, trailing zero data, and pitfalls when transmitting/storing binary data. These methods were added in Java 7 and **still work in Java 17+**.

## 1. Why Do We Need `BitSet.valueOf`?

`BitSet` is a structure storing a set of **on/off bit positions** (true/false) with non-negative indices. Instead of creating hundreds of `boolean` variables, an application can use:

```java
BitSet flags = new BitSet();
flags.set(0);
flags.set(9);
System.out.println(flags.get(9)); // true
```

This is a snippet in a class/method that has imported `java.util.BitSet`. A bit position can represent an access permission, a processed status, or a data flag.

In practice, bits are often **already present** in a byte array or a sequence of 64-bit words from another API, a binary file, or an application-defined protocol. Calling `set(index)` bit by bit is both verbose and prone to ordering mistakes. `BitSet.valueOf` converts an **existing bit pattern** into a new `BitSet` according to a uniform rule.

Use cases:

- Reading a permission bitmap or flag set from a `byte[]` passed in by the system.
- Converting `long[]` words into a set of bit positions to call `get`, `set`, `clear`, `cardinality`.
- Parsing a `ByteBuffer`/`LongBuffer` region with the same bit rules when the source is already in buffer form.
- Exporting the bitmap back to primitive elements for storing/exchanging data **when both sides agree on the convention**.

**Scope of responsibility:** `BitSet.valueOf` interprets a **bit pattern**. It does not verify whether the data matches a protocol version, valid flag count, or allowed permissions. Those rules must still be checked by the application.

## 2. Overloads to Know and Versions

In Java SE 17, the relevant overloads include:

```java
public static BitSet valueOf(byte[] bytes);
public static BitSet valueOf(long[] longs);
public static BitSet valueOf(ByteBuffer bb);
public static BitSet valueOf(LongBuffer lb);
```

These are **abbreviated signatures from the API**, not code redefining the methods. All four methods have existed since **Java 7**. The two buffer overloads accept types from `java.nio`.

| Method | Input data | Grouping rule | Result |
| --- | --- | --- | --- |
| `BitSet.valueOf(byte[])` | 8 bits per element | Low bit in byte first, element `[0]` first | New `BitSet` |
| `BitSet.valueOf(long[])` | 64 bits per element | Low bit in long first, element `[0]` first | New `BitSet` |
| `BitSet.valueOf(ByteBuffer)` | Remaining bytes from `position` to `limit` | Same as `byte[]` | New `BitSet` |
| `BitSet.valueOf(LongBuffer)` | Remaining longs from `position` to `limit` | Same as `long[]` | New `BitSet` |

**Syntax note:** `valueOf` here is a **static factory method** on `BitSet`, not `byte[].valueOf(...)` or an instance method. To call it, import:

```java
import java.util.BitSet;
```

When the input is valid, the method creates a `BitSet` object **independent of the input array/buffer** with respect to bit state. Modifying the array/buffer afterward does not alter the converted bits.

## 3. Formula for Converting `byte[]` to Bit Index

A Java `byte` has **8 bits** but is a signed number at the value representation level (`-128` to `127`). `BitSet.valueOf(byte[])` does not care whether it is positive or negative: it reads **the 8 bits of each element**.

For element `bytes[i]`:

- Bits within the element have offset `k = 0..7`, where `k=0` has weight `2^0` and `k=7` has weight `2^7`.
- If bit `k` of `bytes[i]` is set, `BitSet` will have a global bit at index **`8 * i + k`**.
- Element `bytes[0]` holds positions `0..7`, `bytes[1]` holds `8..15`, `bytes[2]` holds `16..23`…

Expressing the same rule in a table:

| Element | Corresponding positions in BitSet |
| --- | --- |
| `bytes[0]` | `0..7` |
| `bytes[1]` | `8..15` |
| `bytes[2]` | `16..23` |
| `bytes[3]` | `24..31` |
| `bytes[i]` | `8*i..8*i+7` |

This is often described as **little-endian** with respect to bit conversion. It does not mean `BitSet` guesses "the endianness of a protocol" from the data; you must **confirm the external protocol** uses the same convention.

### 3.1. Single-Byte Example

```java
BitSet bits = BitSet.valueOf(new byte[] {0x05});
System.out.println(bits); // {0, 2}
```

This is a snippet with `import java.util.BitSet`. `0x05 = 0000_0101` has bit `0` and bit `2` set. `BitSet` numbers from the least significant bit, so it prints `{0, 2}`.

With the sign bit of a byte:

```java
BitSet signBit = BitSet.valueOf(new byte[] {(byte) 0x80});
System.out.println(signBit); // {7}
```

`0x80` has bit `7` set, but the integer literal `0x80` is `128`, exceeding the range of `byte`. The `(byte)` cast intentionally represents that exact 8-bit pattern. That is why `(byte) 0x80` prints as `-128` when viewed as a signed number, yet `BitSet` still sets bit `7`, with **no concept of a "negative bit"**.

### 3.2. Two Bytes Are Not Two Bits

```java
BitSet bits = BitSet.valueOf(new byte[] {0x01, 0x02});
System.out.println(bits); // {0, 9}
```

`bytes[0] = 0x01` sets index 0. `bytes[1] = 0x02` sets bit offset 1 of the second byte, so the global index is `8 + 1 = 9`. A very common mistake is thinking two array elements correspond to positions 0 and 1 in `BitSet`; in reality, each element holds **8 positions**.

## 4. Complete Program: `valueOf(byte[])` with Signed Bytes

Save as `BitSetBytesDemo.java`:

```java
import java.util.Arrays;
import java.util.BitSet;

public class BitSetBytesDemo {
    public static void main(String[] args) {
        byte[] input = {(byte) 0x81, (byte) 0x02, (byte) 0x80};
        BitSet flags = BitSet.valueOf(input);

        System.out.println("bits=" + flags);
        System.out.println("length=" + flags.length());
        System.out.println("count=" + flags.cardinality());
        System.out.println("bytes=" + Arrays.toString(flags.toByteArray()));

        input[0] = 0;
        System.out.println("copied=" + flags.get(0));
    }
}
```

Compile and run on JDK 17+:

```bash
javac -encoding UTF-8 --release 17 BitSetBytesDemo.java
java BitSetBytesDemo
```

Stdout verified with `javac`/`java`:

```text
bits={0, 7, 9, 23}
length=24
count=4
bytes=[-127, 2, -128]
copied=true
```

**Part-by-part breakdown:**

- `input[0] = (byte) 0x81`, binary `1000_0001`, so it sets bits **0, 7**.
- `input[1] = (byte) 0x02`, binary `0000_0010`, so it sets index `8+1 = 9`.
- `input[2] = (byte) 0x80`, binary `1000_0000`, so it sets index `16+7 = 23`.
- `flags.length()` is **24**, because the highest set bit is 23 and `length()` returns the highest position + 1.
- `flags.cardinality()` is **4**, because there are exactly four set bits. `length` is not the count of set bits.
- `flags.toByteArray()` creates a new array with the corresponding bit pattern; Java prints `0x81` as `-127` and `0x80` as `-128` because `byte` is signed.
- After `input[0] = 0`, bit 0 in `flags` remains set, so `copied=true`. `valueOf` does not maintain a live view over the source array.

Even though the source array contains negative numbers, the bitmap data **is not rejected**. All bits are read completely, including the sign bit of the last byte.

## 5. Formula for Converting `long[]` to Bit Index

For `long[]`, each element is a **64-bit word**:

- `longs[0]` holds bit positions `0..63`.
- `longs[1]` holds `64..127`.
- `longs[2]` holds `128..191`.
- The bit at offset `k = 0..63` in `longs[i]` maps to **`64*i+k`**.

| Element | Position range in BitSet |
| --- | --- |
| `longs[0]` | `0..63` |
| `longs[1]` | `64..127` |
| `longs[2]` | `128..191` |
| `longs[i]` | `64*i..64*i+63` |

Just like `byte[]`, Java `long` is a signed type, yet `BitSet` uses the **64-bit pattern** rather than treating a negative number as invalid data.

Example:

```java
BitSet flags = BitSet.valueOf(new long[] {1L, 2L});
System.out.println(flags); // {0, 65}
```

`longs[0]=1L` sets bit 0; `longs[1]=2L` sets bit offset 1 of the second word, which is **global bit 65**.

### 5.1. Which Bit Is `Long.MIN_VALUE`?

`Long.MIN_VALUE` has a 64-bit pattern where only **bit 63** (the sign bit) is set. Therefore:

```java
BitSet oneWord = BitSet.valueOf(new long[] {Long.MIN_VALUE});
System.out.println(oneWord); // {63}
```

This is a snippet. If `Long.MIN_VALUE` is at `longs[1]`, the set bit will be **64 + 63 = 127**. There are no negative indices.

### 5.2. `-1L` Contains 64 Set Bits

The two's-complement representation of `-1L` consists of 64 one-bits:

```java
BitSet all = BitSet.valueOf(new long[] {-1L});
System.out.println(all.cardinality()); // 64
System.out.println(all.get(63));       // true
System.out.println(all.get(64));       // false
```

This is a snippet. Bit 64 does not belong to the first word (which only covers indices 0..63), so it is false. Do not confuse bit-pattern interpretation with signed/magnitude integer interpretation.

## 6. Complete Program: Multiple Words and the Sign Bit of `long`

Save as `BitSetLongsDemo.java`:

```java
import java.util.Arrays;
import java.util.BitSet;

public class BitSetLongsDemo {
    public static void main(String[] args) {
        long[] input = {(1L << 5) | 1L, Long.MIN_VALUE};
        BitSet flags = BitSet.valueOf(input);

        System.out.println("bits=" + flags);
        System.out.println("length=" + flags.length());
        System.out.println("count=" + flags.cardinality());
        System.out.println("words=" + Arrays.toString(flags.toLongArray()));

        BitSet signed = BitSet.valueOf(new long[] {-1L});
        System.out.println("allBitsCount=" + signed.cardinality());
        System.out.println("contains0=" + signed.get(0));
        System.out.println("contains63=" + signed.get(63));
        System.out.println("contains64=" + signed.get(64));
    }
}
```

```bash
javac -encoding UTF-8 --release 17 BitSetLongsDemo.java
java BitSetLongsDemo
```

Verified stdout:

```text
bits={0, 5, 127}
length=128
count=3
words=[33, -9223372036854775808]
allBitsCount=64
contains0=true
contains63=true
contains64=false
```

Explanation:

- `(1L << 5) | 1L` sets bit 5 and bit 0 in the first word; the word's value is **33**.
- `Long.MIN_VALUE` in `input[1]` sets bit 63 of **the second word**, corresponding to global position **127**.
- Since the highest bit is 127, `length() = 128`; there are three set bits, so `cardinality() = 3`.
- `toLongArray()` returns the word-based representation: `33` and the negative number `Long.MIN_VALUE`. The minus sign is merely how Java displays the `long` value.
- `BitSet.valueOf(new long[]{-1L})` sets exactly positions `0..63`, 64 in total.

**Version note:** `BitSet.valueOf(long[])` was added in Java 7 and requires no external libraries outside the JDK. The `<<` and `|` operators used here are bit-shift and bitwise OR on `long`, **different from the `|` symbol used in multi-catch syntax**.

## 7. Relationship Between Byte Arrays and Long Arrays

One `long` word contains **64 bits = 8 bytes**. If both array types use **the same little-endian convention**, they can represent the exact same `BitSet`.

For example, a flag set with positions **0, 9, 70** enabled:

- Position 0: byte 0, offset 0; long 0, offset 0.
- Position 9: byte 1, offset 1; long 0, offset 9.
- Position 70: byte 8, offset 6; long 1, offset 6.

When exported with `toByteArray()`, byte 8 contains `0x40` (64), byte 1 is `0x02`, and byte 0 is `0x01`. When exported with `toLongArray()`, the first word is `2^0 + 2^9 = 513` and the second word is `2^6 = 64`.

**Quick reference table:**

| Bit index | `byte[]`: element / offset | `long[]`: element / offset |
| --- | --- | --- |
| 0 | `[0]` / 0 | `[0]` / 0 |
| 7 | `[0]` / 7 | `[0]` / 7 |
| 8 | `[1]` / 0 | `[0]` / 8 |
| 9 | `[1]` / 1 | `[0]` / 9 |
| 63 | `[7]` / 7 | `[0]` / 63 |
| 64 | `[8]` / 0 | `[1]` / 0 |
| 70 | `[8]` / 6 | `[1]` / 6 |
| 127 | `[15]` / 7 | `[1]` / 63 |

This also explains why **word order** differs from **byte order**: advancing one `long[]` element jumps 64 bits, whereas advancing one `byte[]` element jumps 8 bits.

Do not perform conversions manually based on **signed decimal values** of individual bytes/longs. The goal is to preserve the **bit pattern**.

## 8. Converting Back and Verifying Round-Trip

Two APIs paired with `valueOf` are:

```java
byte[] bytes = flags.toByteArray();
long[] words = flags.toLongArray();
```

This is a snippet with an already-defined `BitSet flags`. The arrays are newly created in the corresponding **little-endian** order.

If you start from a `BitSet`, export it to `byte[]` or `long[]`, and re-import with `valueOf`, you should get **the same set of enabled bits**:

```java
BitSet a = BitSet.valueOf(original.toByteArray());
BitSet b = BitSet.valueOf(original.toLongArray());

boolean sameBytes = a.equals(original);
boolean sameLongs = b.equals(original);
```

This is a snippet. `equals` compares logical bit content, not object identity.

### 8.1. Runnable Program: Round-Trip and Trailing-Zero Stripping

Save as `BitSetRoundTripDemo.java`:

```java
import java.util.Arrays;
import java.util.BitSet;

public class BitSetRoundTripDemo {
    public static void main(String[] args) {
        BitSet original = new BitSet();
        original.set(0);
        original.set(9);
        original.set(70);

        byte[] bytes = original.toByteArray();
        long[] words = original.toLongArray();

        System.out.println("bytes=" + Arrays.toString(bytes));
        System.out.println("words=" + Arrays.toString(words));
        System.out.println("fromBytes=" + BitSet.valueOf(bytes).equals(original));
        System.out.println("fromLongs=" + BitSet.valueOf(words).equals(original));

        original.clear(70);
        System.out.println("trimmedBytes=" + Arrays.toString(original.toByteArray()));
        System.out.println("trimmedLongs=" + Arrays.toString(original.toLongArray()));
        System.out.println("trailingZerosSame=" +
            BitSet.valueOf(new byte[] {1, 0, 0}).equals(
                BitSet.valueOf(new byte[] {1})));
        System.out.println("zeroWords=" +
            Arrays.toString(BitSet.valueOf(new long[] {0L, 0L}).toLongArray()));
    }
}
```

```bash
javac -encoding UTF-8 --release 17 BitSetRoundTripDemo.java
java BitSetRoundTripDemo
```

Verified stdout:

```text
bytes=[1, 2, 0, 0, 0, 0, 0, 0, 64]
words=[513, 64]
fromBytes=true
fromLongs=true
trimmedBytes=[1, 2]
trimmedLongs=[513]
trailingZerosSame=true
zeroWords=[]
```

**Key takeaways:**

- `toByteArray` needs 9 bytes to reach the highest bit position 70 (byte 8), so the output contains **interior** zero bytes.
- `toLongArray` only needs two words, with values `513` and `64`.
- `fromBytes=true` and `fromLongs=true` prove both representations reconstruct the same **bit set**, not necessarily the same original source array metadata/length.
- Clearing bit 70 leaves 9 as the highest set bit; therefore `toByteArray()` shrinks to two bytes `[1, 2]` and `toLongArray()` shrinks to one word `[513]`.
- `new byte[]{1,0,0}` and `new byte[]{1}` have the same set bit content: bit 0. `BitSet` does not store information saying "there were three source bytes".
- `new long[]{0L,0L}` produces an empty bit set; `toLongArray()` returns an empty array `[]`.

**Easy-to-miss point:** the round-trip `BitSet → byte[] → BitSet` preserves **the set bits**, whereas the round-trip `original byte[] → BitSet → byte[]` **does not necessarily preserve the original byte count** if trailing bytes are all zero. `BitSet` is a set of bits, not a verbatim container for source buffer length.

## 9. `length()`, `cardinality()`, `size()`, and Array Lengths Differ

To avoid errors when converting, distinguish:

- `length()`: **highest set bit position + 1**; returns 0 if no bits are set.
- `cardinality()`: number of bits with value true.
- `size()`: number of bits the **internal representation** can currently hold; not the count of set bits, and not a data-format guarantee.
- `toByteArray().length`: minimum number of bytes to hold the highest set bit position, equal to `ceil(length()/8)` if any bit is set.
- `toLongArray().length`: minimum number of words to hold the highest set bit position, equal to `ceil(length()/64)` if any bit is set.

If the bit set is empty, both `toByteArray()` and `toLongArray()` return a **0-length array**; they do not return an all-zero array of whatever length you originally supplied on input.

**Practical consequence:** do not use `BitSet.size()` as the number of bytes to write to a file or network. That is an implementation capacity detail, whereas serialized data from `toByteArray()`/`toLongArray()` depends on which bits are actually set.

### 9.1. Where Do the Zeros "Disappear"?

The source array `new byte[]{1, 0, 0}` has two extra zero bytes at the **end of the array**. Once imported into BitSet, neither of those bytes holds any set bit; when exported back, they are omitted. However, with `new byte[]{1, 0, 2}`, the **middle** zero byte still appears on export because the third byte has a set bit.

This is why you must separate **logical bitmap content** from **outer data frame length**.

## 10. Exporting a Fixed-Length Array When a Protocol Requires It

If a system transmits exactly 4 bytes or 16 bytes for a bitmap field, `toByteArray()` does not automatically maintain that length. You must **enforce the fixed byte count at the serialization layer** while also checking that the bitset does not exceed bounds.

A small example with explicit error checking:

Save as `BitSetFixedWidthDemo.java`:

```java
import java.util.Arrays;
import java.util.BitSet;

public class BitSetFixedWidthDemo {
    static byte[] encode(BitSet bits, int widthBytes) {
        if (widthBytes < 0 || bits.length() > (long) widthBytes * Byte.SIZE) {
            throw new IllegalArgumentException("bit set does not fit");
        }
        return Arrays.copyOf(bits.toByteArray(), widthBytes);
    }

    public static void main(String[] args) {
        BitSet flags = BitSet.valueOf(new byte[] {1, 0, 0});
        System.out.println("fixed=" + Arrays.toString(encode(flags, 4)));

        BitSet tooWide = new BitSet();
        tooWide.set(32);
        try {
            encode(tooWide, 4);
        } catch (IllegalArgumentException error) {
            System.out.println("error=" + error.getMessage());
        }

        try {
            BitSet.valueOf((byte[]) null);
        } catch (NullPointerException error) {
            System.out.println("nullInput=" + error.getClass().getSimpleName());
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 BitSetFixedWidthDemo.java
java BitSetFixedWidthDemo
```

Verified stdout:

```text
fixed=[1, 0, 0, 0]
error=bit set does not fit
nullInput=NullPointerException
```

**Analysis:**

1. `flags` only has bit 0 set. `toByteArray()` is `[1]`, but `Arrays.copyOf(..., 4)` **pads three 0 bytes** at the end to match the protocol length.
2. If bit 32 is set, it cannot fit in four bytes (which only cover positions 0..31). `encode` rejects it instead of silently truncating bits.
3. The comparison uses `(long) widthBytes * Byte.SIZE` to prevent overflow when multiplying large `int` values. `Byte.SIZE` is the constant 8.
4. `BitSet.valueOf((byte[]) null)` throws NPE. You must cast when demonstrating with null because there are **multiple `valueOf` overloads**; `valueOf(null)` is ambiguous.

**Do not treat this program as a default protocol format** if one side uses big-endian or has its own header/version/checksum. This is a technique for exporting an **exact length**, not a substitute for a binary specification between systems.

### 10.1. What Else Must Both Sides Agree On?

When storing/transmitting bitmaps, explicitly confirm:

- Maximum bit count and allowed byte/word count.
- Bit numbering: which flag is bit 0, bit 7, bit 64.
- Byte order/word order and how external data is packed.
- Whether the format preserves trailing zeros or transmits original length separately.
- How to handle extra bytes, out-of-range bits, and null data.
- Input size limits before allocating memory from untrusted sources.
- Compatibility when upgrading protocol versions or adding new flags.

`BitSet.valueOf` handles the **bit conversion step**; it does not replace designing and validating the protocol.

## 11. Beyond Arrays: `valueOf(ByteBuffer)` and `valueOf(LongBuffer)`

When working with NIO, you may have a `ByteBuffer` or `LongBuffer` instead of an array. The two overloads:

```java
BitSet fromBytes = BitSet.valueOf(byteBuffer);
BitSet fromWords = BitSet.valueOf(longBuffer);
```

This is a snippet with two existing buffer variables. Values **are taken from the remaining portion of the buffer** — the range from `position` to `limit`, rather than reading every element across the entire capacity.

- `BitSet.valueOf(ByteBuffer)` treats each remaining byte as 8 bits, with the first byte in the remaining region holding bits `0..7`.
- `BitSet.valueOf(LongBuffer)` treats each remaining long as 64 bits, with the first word holding bits `0..63`.
- These methods **do not modify `position` or `limit`** of the input buffer.
- Bits are copied into the new BitSet; no live view of the buffer is kept.
- `BitSet.valueOf(ByteBuffer)` determines bit ordering **within bytes** using the same rules as `byte[]`, without letting `ByteBuffer.order()` reinterpret it as a big-endian bitmap.

### 11.1. Runnable Example: Region, Position, Limit, and Copy

Save as `BitSetBuffersDemo.java`:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.LongBuffer;
import java.util.BitSet;

public class BitSetBuffersDemo {
    public static void main(String[] args) {
        ByteBuffer bytes = ByteBuffer.wrap(new byte[] {99, 1, 2, 4});
        bytes.position(1);
        bytes.limit(3);
        bytes.order(ByteOrder.BIG_ENDIAN);
        BitSet bits = BitSet.valueOf(bytes);

        System.out.println("byteBits=" + bits);
        System.out.println("bytePosition=" + bytes.position());
        System.out.println("byteLimit=" + bytes.limit());
        bytes.put(1, (byte) 0);
        System.out.println("byteCopied=" + bits.get(0));

        LongBuffer words = LongBuffer.wrap(new long[] {99L, 1L, Long.MIN_VALUE, 55L});
        words.position(1);
        words.limit(3);
        BitSet longBits = BitSet.valueOf(words);

        System.out.println("longBits=" + longBits);
        System.out.println("longPosition=" + words.position());
        System.out.println("longLimit=" + words.limit());
    }
}
```

```bash
javac -encoding UTF-8 --release 17 BitSetBuffersDemo.java
java BitSetBuffersDemo
```

Verified stdout:

```text
byteBits={0, 9}
bytePosition=1
byteLimit=3
byteCopied=true
longBits={0, 127}
longPosition=1
longLimit=3
```

**Reading the example:**

- `ByteBuffer` initially has four bytes, but `position=1` and `limit=3` mean only two bytes at indices **1, 2** participate in conversion, with values `1, 2`. Therefore, the set bits are `0` and `9`. Byte `99` before position and byte `4` at/after limit do not participate.
- `order(ByteOrder.BIG_ENDIAN)` in the example proves that `valueOf(ByteBuffer)` does not reverse bit numbering according to the buffer's "big-endian mode".
- After conversion, `position` is still 1 and `limit` is still 3; furthermore, modifying the source byte at index 1 does not clear bit 0 already copied into BitSet (`byteCopied=true`).
- `LongBuffer` selects two words at indices 1 and 2, corresponding to `1L` and `Long.MIN_VALUE`. The two set bits are **0** and **127**. Position and limit remain unchanged.

### 11.2. Difference from Reading a `long` Value from a ByteBuffer

`ByteBuffer.getLong()` interprets **eight bytes** as a single `long` value according to the buffer's configured byte order. `BitSet.valueOf(ByteBuffer)`, by contrast, treats **each byte** as its own 8-bit group according to `BitSet` rules.

If an application explicitly parses a `long` from a big-endian `ByteBuffer` and then passes it to `BitSet.valueOf(long[])`, the result may differ from passing eight bytes directly to `BitSet.valueOf(byte[])`. To make the two approaches match, normalize byte/word order per protocol before converting.

Do not guess based on a runtime's or binary format's default byte order. Write tests with **asymmetric** bytes (for example `1, 2` instead of all 0s) to catch order-reversal bugs.

## 12. Snapshot and Input Independence

`valueOf` does not "attach" the `BitSet` to the source array. In `BitSetBytesDemo`, after calling `valueOf(input)` and mutating `input[0]`, the contents of `flags` did not change.

The reverse is also important: `toByteArray()` and `toLongArray()` return **an array containing the bit representation generated for that call**, not a mechanism to mutate live BitSet state through that array. To set or clear bits, call `set`/`clear`/`flip` on the `BitSet` itself.

### 12.1. Why Does This Matter in Multithreaded Code?

`BitSet` is **mutable** and provides no thread-safety guarantees for unsynchronized concurrent modifications. The fact that the factory returns a snapshot independent of the source array **does not** make concurrent updates to a BitSet from multiple threads safe. If sharing a mutated BitSet across threads, use synchronization or a sharing design appropriate for your consistency requirements.

For untrusted inputs, also cap array/buffer sizes before constructing a BitSet to avoid unexpected memory consumption. `valueOf` is not a security validator for data formats.

## 13. Common Pitfalls with Signed Bytes

Java `byte` only directly represents values `-128..127`. Some bytes in binary formats have the highest bit set and thus print as negative numbers.

Example:

```java
byte signed = (byte) 0xFF; // Java value is -1.
int unsigned = signed & 0xFF; // 255.
BitSet bits = BitSet.valueOf(new byte[] {signed});
```

This is a snippet. `0xFF` has all eight bits set, so the result contains positions `0..7`. `& 0xFF` is useful if you need to **display or process the byte as an unsigned integer**, but it is **not required** for `BitSet.valueOf` to read bits properly: the factory defines its mapping over the 8-bit pattern.

Do not convert a negative byte to a decimal string, parse it back, and expect to preserve protocol semantics without an explicit format. Keep data in `byte[]`/`ByteBuffer` form and use bitwise operations in the right places.

### 13.1. Bit Shifting on Bytes Requires Remembering Type Promotion

In Java, shift operators on `byte` normally promote the operand to `int`. When writing a utility to read individual bits manually, a clear pattern is:

```java
int unsigned = bytes[i] & 0xFF;
boolean set = (unsigned & (1 << offset)) != 0;
```

This is a snippet with `byte[] bytes`, a valid element index `i`, and `offset = 0..7`. However, if the goal is simply to convert the **entire array**, calling `BitSet.valueOf(bytes)` is simpler and less error-prone.

### 13.2. Little-Endian Reading Does Not Mean Reversing All Bits

"Little-endian" here means the first byte holds the lower indices and the lower bits in each byte correspond to lower indices. It does **not** require calling `Integer.reverse` or reversing the binary string of each element before calling `valueOf`. Reversing bits manually a second time typically turns bit 0 into bit 7 or swaps group order, creating subtle bugs that are hard to notice when data is mostly zeros.

## 14. Common Pitfalls with Signed `long` and Bit Shifting

`Long.MIN_VALUE` is the pattern with the sign bit set; `-1L` is the all-ones pattern. `BitSet` numbers bits from 0, so there is no bit "-63" or "negative bit".

Example:

```java
long word = 1L << 63; // Long.MIN_VALUE.
BitSet flags = BitSet.valueOf(new long[] {word});
System.out.println(flags.get(63)); // true
```

This is a snippet. Numerically, `word` is negative; as a bit representation, it has bit 63 set.

**Be careful when creating masks:** use `1L << k` when manipulating 64-bit words, not `1 << k` when `k` can reach 63. `1` is a 32-bit `int`; `int` shift-count semantics differ from `long` and will produce the wrong mask when computing high bits.

However, if you already have an entire `long[]` array, there is no need to extract masks manually and call `BitSet.set` — `valueOf(longs)` performs the conversion for the whole bit pattern.

## 15. Is `BitSet` Just Like a Fixed `boolean[]` Array?

Not quite.

- `boolean[]` keeps **the caller-supplied length** even if every element is false.
- `BitSet` stores the set of true positions with dynamic growth. `length()` is tied to the highest true bit, **not the problem's original logical length**.
- `BitSet` is very useful for fairly large bit sets, set operations like `and`, `or`, `xor`, or iterating set bits with `nextSetBit`.
- A `BitSet` created from `byte[]`/`long[]` does not store the original array length in any queryable contract field; trailing zeros are not distinguished.

If a problem requires exactly 128 flags (even when all are false), the application must retain **length 128** as separate information or per protocol specification, rather than inferring it from `flags.length()`.

If each bit represents a **multi-valued state** or needs per-item metadata, `BitSet` may not be appropriate. Choose data structures based on the contract rather than merely optimizing a few bytes of memory.

## 16. Quick Mistake Identification Table

| Misconception or wrong code | Why it is incorrect | Right direction |
| --- | --- | --- |
| `bytes[1]` is bit 1 | Each byte holds 8 bits | Byte 1 maps to bits 8..15 |
| `longs[1]` is bit 1 | Each long holds 64 bits | Long 1 maps to bits 64..127 |
| `0x80` is positive byte 128 | Java byte is signed | Use `(byte) 0x80`; bit 7 is still set |
| `Long.MIN_VALUE` represents a "negative bit" | BitSet uses non-negative indices | The Long.MIN_VALUE bit pattern sets bit 63 |
| `valueOf` mutates the input array | Factory creates an independent BitSet | Input array does not become a live view |
| Editing `toByteArray()[i]` edits the BitSet | Exported array is not a direct update view | Use `set`/`clear`/`flip` |
| `length() == cardinality()` | One is highest bit + 1, the other counts true bits | Use the right method |
| `size()` equals serialized data size | `size` describes internal capacity | Use output array length and protocol |
| Exporting back must preserve all trailing zero bytes | BitSet does not store input length | Pass length separately or pad to width |
| `ByteBuffer.valueOf` reads full capacity | Only reads the remaining region | Check `position` and `limit` |
| `ByteBuffer.order(BIG_ENDIAN)` reverses BitSet bits | `valueOf(ByteBuffer)` has its own byte/bit rule | Convert byte order explicitly at protocol layer |
| Using `1 << 63` to create a high bit on long | `1` is a 32-bit int | Use `1L << 63` |
| Reading external binary data without length checks | Risks bad data, wasted RAM, or schema mismatch | Validate size/range/version first |
| Using mutable BitSet concurrently without sync | No guarantee that mutations are thread-safe | Synchronize or use immutable/ownership design |
| Passing `BitSet.valueOf(null)` to test null | Multiple overloads make the call ambiguous | Cast explicitly, e.g., `(byte[]) null` |
| Assuming all bitmap protocols are little-endian | External protocols may differ | Normalize endianness per specification first |

## 17. Checklist Before Using `valueOf` in Production

1. **What is the source data?** `byte[]`, `long[]`, `ByteBuffer`, `LongBuffer`, or another file/network format?
2. **Is bit numbering consistent?** Which flag corresponds to bit 0; in what order are offsets within a byte/long numbered?
3. **Is the source big-endian?** If so, convert to the expected order before calling `BitSet.valueOf`.
4. **How many logical bits are there?** Do you need to store length separately even if trailing bits are 0?
5. **Which export method is right?** `toByteArray` or `toLongArray`, and do you need to pad to exact size?
6. **Are data bounds checked?** Prevent oversized inputs or setting bits outside the protocol's allowed range.
7. **Is null checking needed?** `valueOf` does not use null as an encoding for an "empty set".
8. **Are negative numbers treated as errors?** For bit patterns, negative bytes/longs are valid; do not reject them.
9. **Is a mutable BitSet shared across threads?** Appropriate synchronization is needed.
10. **Are boundary tests in place for 7/8, 63/64, 127/128, and trailing zeros?**
11. **Have round-trips been tested against the external spec?** `BitSet` round-trips logically, but does not preserve frame length.
12. **Is the Java version right?** The `valueOf` overloads in this lesson exist since Java 7 and run on JDK 17+; demo compile commands set `--release 17` explicitly.

## 18. Practice Exercises with Answers

**Exercise 1.** Which positions does `BitSet.valueOf(new byte[]{0x01, 0x02})` turn on?  
**Answer:** `0` and `9`, not 0 and 1.

**Exercise 2.** What are `cardinality` and `length` for `BitSet.valueOf(new byte[]{(byte)0x80})`?  
**Answer:** `cardinality() = 1`, `length() = 8`, because bit 7 is set.

**Exercise 3.** Which bit does `BitSet.valueOf(new long[]{0L, 1L})` turn on?  
**Answer:** Only bit `64`; the second word starts at bit 64.

**Exercise 4.** Which bit does `BitSet.valueOf(new long[]{Long.MIN_VALUE})` turn on?  
**Answer:** Bit `63`; if from `longs[1]`, it is bit `127`.

**Exercise 5.** What is `BitSet.valueOf(new long[]{-1L}).cardinality()`?  
**Answer:** `64`, because all 64 bits of `-1L` are 1.

**Exercise 6.** `new byte[]{1, 0, 0}` is converted to BitSet and exported via `toByteArray()`. How many bytes remain?  
**Answer:** One byte `[1]`, because the two trailing zero bytes contribute no set bits.

**Exercise 7.** What does `toLongArray()` return for a BitSet with bits `0, 9, 70` set?  
**Answer:** `[513, 64]`. The first word sets bits 0 and 9; the second word sets bit offset 6.

**Exercise 8.** Why is `length()` in the case above 71 rather than 3?  
**Answer:** `length()` is highest set bit index + 1 (`70 + 1 = 71`); the number of set bits is `cardinality() = 3`.

**Exercise 9.** A buffer has capacity 100, with `position=10`, `limit=12`. How many bytes does `valueOf(ByteBuffer)` read?  
**Answer:** Two bytes (`10` and `11`), not 100 bytes. Position/limit are not changed by the call.

**Exercise 10.** A protocol requires a 16-byte bitmap, yet `toByteArray()` returns only one byte. Did Java lose data?  
**Answer:** Not necessarily. It uses the minimal representation containing set bits. You must pad with zero bytes up to 16 bytes and enforce the bit-index bounds rule.

**Exercise 11.** Should `BitSet.size()` be used to determine outgoing network frame length?  
**Answer:** No. `size()` is internal storage capacity and does not define data frame length.

**Exercise 12.** If the input array changes after `valueOf`, does the BitSet change too?  
**Answer:** No. The factory creates new bit content and does not keep a live view.

**Exercise 13.** Does `BitSet.valueOf((byte[])null)` return an empty set or throw an error?  
**Answer:** Throws `NullPointerException`. An empty set can be created with `new BitSet()` or `BitSet.valueOf(new byte[0])`.

**Exercise 14.** Input is long `1L << 63`. Why must it not be replaced with `1 << 63`?  
**Answer:** Literal `1` is `int`; bit shifting in `int` is not equivalent to shifting a 64-bit `long`. Use `1L` to build masks on long.

**Exercise 15.** Does `BitSet.valueOf(ByteBuffer)` require `ByteOrder.LITTLE_ENDIAN` to be correct?  
**Answer:** No. The method interprets individual bytes according to `BitSet` rules. Buffer byte order matters for multi-byte numeric reads like `getLong()`, and does not cause `valueOf(ByteBuffer)` to invert bit numbering direction.

### Practice A — 7/8 Boundary

Create `byte[]` arrays `{(byte)0x80}` and `{0, 1}` respectively. Predict `get(7)`, `get(8)`, `length()`, and `cardinality()`. Verify with a Java 17 program.

### Practice B — 63/64 Boundary

Create `long[]{Long.MIN_VALUE, 1L}`, then verify `get(63)==true`, `get(64)==true`, and `cardinality()==2`. Compare with the equivalent `byte[]` array via round-trip.

### Practice C — Trailing Zeros

Create `new byte[]{0,0,1,0,0}`, import into BitSet, and export back to a byte array. Explain why the **leading** zero bytes must still be kept when data has a set bit in the third byte, whereas **trailing** zeros are stripped.

### Practice D — Buffer Range

Use `ByteBuffer.wrap` with multiple bytes, adjust position/limit, and call `valueOf`. Assert `position`/`limit` are unchanged; try modifying the buffer after conversion and verify BitSet does not change.

### Practice E — Exporting Exact Width

Modify `BitSetFixedWidthDemo.encode` to accept a **logical bit** count instead of a byte count. From the bit count, compute the required byte count, guard against overflow, and verify all set bits lie within the valid range. Cross-check against the application's wire format.

## 19. Reference Documentation

- [Oracle Java SE 17 — java.util.BitSet](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/BitSet.html): `valueOf(byte[])`, `valueOf(long[])`, buffer overloads, `toByteArray`, `toLongArray`, `length`, `cardinality`, and `size`.
- [Oracle Java SE 17 — ByteBuffer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteBuffer.html): position, limit, remaining, and byte order.
- [Oracle Java SE 17 — LongBuffer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/LongBuffer.html): long data in the remaining region.
- [Oracle Java SE 17 — Byte](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Byte.html) and [Long](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Long.html): bit widths and how Java represents signed primitive types.
- [Java Language Specification 17 — `15.19, Shift Operators](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.19): shift operators and effects of `int`/`long` types.

**Core takeaway:** `BitSet.valueOf(byte[])` numbers bits as **8*i + k** and `BitSet.valueOf(long[])` as **64*i + k**, where `k` is the bit position from low to high. Negative `byte`/`long` values **do not lose the sign bit**. `toByteArray()`/`toLongArray()` support round-tripping the bit set, but **do not preserve input array length when trailing elements are all zeros**. When a fixed binary format is needed, maintain length and byte order conventions at the protocol layer, validate bounds, and only then export the data.