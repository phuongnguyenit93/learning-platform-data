# Bit Reversal and Byte Order Reversal

## 1. Two Different Operations on Binary Representation

In Java, primitive integers such as `int` and `long` have fixed-width binary representations. Sometimes a program needs to reverse the order of bits or reverse the order of bytes in that representation, such as when processing binary protocols, file formats, checksums, bit encodings, or low-level algorithms.

Java provides standard methods:

- `Integer.reverse(int)` and `Long.reverse(long)` reverse the order of all bits of a value.
- `Integer.reverseBytes(int)` and `Long.reverseBytes(long)` reverse the order of bytes, preserving the bit order inside each byte.
- `Short.reverseBytes(short)` reverses the two bytes of a short value.

The two groups of methods have different purposes. Bit reversal turns the lowest bit into the highest bit and vice versa. Byte reversal only swaps the positions of 8-bit groups. They should not be used interchangeably when handling endianness or data formats.

These APIs date from Java 5 and still apply in modern Java.

## 2. Representing Integers by Bits and Bytes

One byte has 8 bits. Primitive integer types have fixed widths:

| Type | Width | Byte Count |
| --- | ---: | ---: |
| `short` | 16 bits | 2 |
| `int` | 32 bits | 4 |
| `long` | 64 bits | 8 |

For example, the int value `0x01234567` consists of four bytes in order from the most significant byte to the least significant byte:

```text
Giá trị: 0x01234567

Byte:     01       23       45       67
Bit:    00000001 00100011 01000101 01100111
        byte cao                         byte thấp
```

In Java, hex representation makes byte boundaries clearer than decimal numbers. `Integer.toHexString()` and `Long.toHexString()` are useful for observing bit patterns:

```java
int value = 0x01234567;
System.out.println(Integer.toHexString(value)); // 1234567
System.out.printf("%08X%n", value);             // 01234567
```

`toHexString()` does not automatically pad leading zeros. When needing to display all 8 hex digits for int or 16 hex digits for long, use fixed-width formatting such as `%08X` and `%016X`.

## 3. Reversing All Bits with Integer.reverse()

`Integer.reverse(int value)` returns an int value whose 32-bit order is reversed relative to the argument:

- Bit at position 0 moves to position 31.
- Bit at position 1 moves to position 30.
- ...
- Bit at position 31 moves to position 0.

Example:

```java
int value = 0x01234567;
int reversed = Integer.reverse(value);

System.out.printf("original = %08X%n", value);
System.out.printf("reversed = %08X%n", reversed);
```

Output:

```text
original = 01234567
reversed = E6A2C480
```

Each bit is moved to the symmetric position across all 32 bits. The method does not merely reorder the four bytes: the bit order inside each byte is also reversed.

### 3.1. Example with a Simple Bit Pattern

Suppose we only consider a byte with value `00010010`. Reversing the 8 bits of that byte produces `01001000`. However, `Integer.reverse()` always reverses all 32 bits:

```text
8 bit:  00010010  ->  01001000

32 bit: 00000000 00000000 00000000 00010010
        01001000 00000000 00000000 00000000
```

If you need to reverse only the low 8 bits of an int value, you can use `Integer.reverse()` and then shift the reversed byte back to the low position:

```java
int oneByte = 0x12;
int reversedEightBits = Integer.reverse(oneByte & 0xFF) >>> 24;

System.out.printf("%02X%n", reversedEightBits); // 48
```

ANDing with `0xFF` strips bits outside the low byte. The unsigned right shift `>>> 24` moves the reversed eight bits from the top of the int down to the low eight bits. This reverses bits within one byte; it is not reversing the byte order of an int.

## 4. Reversing Bit Order of long with Long.reverse()

`Long.reverse(long value)` performs the same operation across all 64 bits of type long:

```java
long value = 0x0123456789ABCDEFL;
long reversed = Long.reverse(value);

System.out.printf("original = %016X%n", value);
System.out.printf("reversed = %016X%n", reversed);
```

Output:

```text
original = 0123456789ABCDEF
reversed = F7B3D591E6A2C480
```

Difference between the two overloads:

| Method | Width Reversed |
| --- | ---: |
| `Integer.reverse(value)` | 32 bits |
| `Long.reverse(value)` | 64 bits |

Fixed width matters significantly. The same bit pattern in the low part will have a different number of bits reversed depending on whether int or long is used.

## 5. Reversing Byte Order with Integer.reverseBytes()

`Integer.reverseBytes(int value)` swaps the order of the four bytes in an int value while preserving the bit order inside each byte.

Example:

```java
int value = 0x01234567;
int reversedBytes = Integer.reverseBytes(value);

System.out.printf("original      = %08X%n", value);
System.out.printf("reversedBytes = %08X%n", reversedBytes);
```

Output:

```text
original      = 01234567
reversedBytes = 67452301
```

Looking byte by byte:

```text
Trước:  01  23  45  67
Sau:    67  45  23  01
```

The bits inside byte `01` still keep the order `00000001`; the byte is just moved to a different position. This is the core difference from `Integer.reverse()`.

### 5.1. Reversing Bytes Does Not Mean Reversing Bits

With `0x01234567`:

| Operation | Hex Result | Meaning |
| --- | --- | --- |
| `Integer.reverse(value)` | `E6A2C480` | Reverses all 32 bits |
| `Integer.reverseBytes(value)` | `67452301` | Reverses four bytes |

Do not use `reverse()` to change byte order when reading files or protocols. It also alters the bit order inside every byte, leaving the data no longer in its original format.

## 6. Reversing Byte Order of long and short

### 6.1. Long.reverseBytes()

`Long.reverseBytes(long value)` reverses the order of the eight bytes of a long:

```java
long value = 0x0123456789ABCDEFL;
long reversedBytes = Long.reverseBytes(value);

System.out.printf("original      = %016X%n", value);
System.out.printf("reversedBytes = %016X%n", reversedBytes);
```

Output:

```text
original      = 0123456789ABCDEF
reversedBytes = EFCDAB8967452301
```

### 6.2. Short.reverseBytes()

`Short.reverseBytes(short value)` swaps the two bytes of a short:

```java
short value = (short) 0x1234;
short reversedBytes = Short.reverseBytes(value);

System.out.printf("original      = %04X%n", value & 0xFFFF);
System.out.printf("reversedBytes = %04X%n", reversedBytes & 0xFFFF);
```

Output:

```text
original      = 1234
reversedBytes = 3412
```

In the print expression, `value & 0xFFFF` converts the view of short to an unsigned 16-bit pattern. When short is promoted to int, a negative short value can be sign-extended; the mask keeps only the 16 bits to be observed.

Java has `reverseBytes()` methods for short, int, and long. There is no corresponding overload for byte because a byte only has one byte and thus no internal byte order to swap.

## 7. Understanding Endianness Properly

**Endianness** describes the byte order when a multi-byte value is stored or transmitted:

- **Big-endian**: the most significant byte is placed first.
- **Little-endian**: the least significant byte is placed first.

For the 32-bit value `0x01234567`:

```text
Big-endian:     01 23 45 67
Little-endian:  67 45 23 01
```

Both byte sequences represent the same value if the reader and writer agree on byte order. Endianness only specifies byte order; it does not reverse bit order within each byte.

`Integer.reverseBytes()` can be useful when needing to convert a bit pattern to the opposite byte order. However, a primitive int in Java does not itself carry endian metadata. The value `0x01234567` itself is still the same numeric value; byte order only arises when reading/writing the value as a sequence of bytes.

## 8. Using ByteBuffer and ByteOrder When Reading/Writing Data

When processing binary data, `ByteBuffer` lets you specify byte order directly:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

int value = 0x01234567;

ByteBuffer bigEndian = ByteBuffer.allocate(4);
bigEndian.order(ByteOrder.BIG_ENDIAN);
bigEndian.putInt(value);

ByteBuffer littleEndian = ByteBuffer.allocate(4);
littleEndian.order(ByteOrder.LITTLE_ENDIAN);
littleEndian.putInt(value);

byte[] bigBytes = bigEndian.array();
byte[] littleBytes = littleEndian.array();
```

The two byte arrays have different orders yet both encode the same int. This approach expresses intent clearly and avoids having to swap bytes manually before writing.

### 8.1. Reading Data According to a Specified Byte Order

Suppose a file format specifies a 4-byte integer in little-endian:

```java
byte[] data = {
        (byte) 0x67, (byte) 0x45,
        (byte) 0x23, (byte) 0x01
};

ByteBuffer buffer = ByteBuffer.wrap(data);
buffer.order(ByteOrder.LITTLE_ENDIAN);

int value = buffer.getInt();
System.out.printf("%08X%n", value); // 01234567
```

There is no need to call `Integer.reverseBytes()` if `ByteBuffer.order()` is already configured properly for the format. Avoid reversing bytes twice because that can put the data into the wrong byte order.

`ByteBuffer` uses big-endian by default. Set byte order according to the file or protocol specification, not based on the byte order of the machine running the code.

## 9. When to Use reverseBytes() Directly?

There are cases where a program has already read an int/long value but needs to swap the byte order in the bit pattern before forwarding it to another API. In such cases `reverseBytes()` can be the appropriate operation.

Example:

```java
int networkValue = 0x12345678;
int swapped = Integer.reverseBytes(networkValue);

System.out.printf("value   = %08X%n", networkValue);
System.out.printf("swapped = %08X%n", swapped);
```

However, in network communication applications, remember the protocol may already specify big-endian (network byte order). If using `ByteBuffer` or a serialization API with explicit byte-order configuration, prefer declaring byte order at the read/write boundary. Only use reverseBytes when the data contract genuinely requires transforming the bit pattern.

## 10. Combining Bit Reversal and Byte Reversal

The two operations can be combined, but their order and purpose must be clear:

```java
int value = 0x01234567;

int bitReversed = Integer.reverse(value);
int byteReversed = Integer.reverseBytes(value);
int both = Integer.reverse(Integer.reverseBytes(value));

System.out.printf("original = %08X%n", value);
System.out.printf("bits     = %08X%n", bitReversed);
System.out.printf("bytes    = %08X%n", byteReversed);
System.out.printf("both     = %08X%n", both);
```

For a fixed-width value, reversing bits twice returns the original bit pattern; the same applies to reversing bytes twice. Reversing bits and then reversing bytes can be understood as two independent permutations on the bit pattern, but do not combine them just to "normalize" data if the format does not require it.

Some properties useful for testing:

- `Integer.reverse(Integer.reverse(x)) == x`.
- `Integer.reverseBytes(Integer.reverseBytes(x)) == x`.
- `Long.reverse(Long.reverse(x)) == x`.
- `Long.reverseBytes(Long.reverseBytes(x)) == x`.
- `Short.reverseBytes(Short.reverseBytes(x)) == x`.

Reversals are invertible transformations over the entire bit pattern of the corresponding type.

## 11. Negative Values and Two's Complement Representation

Java uses two's complement representation for signed integers. The reverse methods still operate on the entire fixed bit pattern, even when the numeric value is negative.

Example:

```java
int negative = -2;
int reversed = Integer.reverse(negative);
int reversedBytes = Integer.reverseBytes(negative);

System.out.printf("negative       = %08X%n", negative);
System.out.printf("reversed bits  = %08X%n", reversed);
System.out.printf("reversed bytes = %08X%n", reversedBytes);
```

The hex result shows the bit pattern after transformation. If printed directly as a decimal number, the result may be negative because the highest bit of int/long is interpreted as the sign bit. That does not mean the reversal failed.

To inspect bit patterns, use full-width hex formatting or `Integer.toBinaryString()` / `Long.toBinaryString()`. These binary string conversion functions show the bit pattern; for negative numbers, they display the two's complement form without prepending a minus sign.

## 12. Limits and Caveats When Working with Bits

- `Integer.reverse()` always reverses 32 bits; `Long.reverse()` always reverses 64 bits. To reverse a shorter bit field, mask and shift to the exact width.
- `reverseBytes()` only changes byte positions; it does not convert character encodings or number formats.
- Java primitives have no attached byte order; byte order is a property of read/write operations.
- Do not assume the machine's native byte order. The data format must specify endianness explicitly.
- Reversing bytes twice or reversing bits twice restores the original bit pattern.
- When using short, remember signed promotion to int and mask with `0xFFFF` when inspecting 16 bits.
- When shifting bits in Java, use `>>>` for unsigned right shift; `>>` preserves the sign bit.
- Avoid using these reversals in place of encryption, checksums, or data protection. They only permute bits/bytes and provide no security.

## 13. Common Mistakes

| Mistake | Cause | How to handle |
| --- | --- | --- |
| Using `Integer.reverse()` to change endianness | The method also reverses bits inside each byte | Use `Integer.reverseBytes()` or ByteBuffer.order() |
| Thinking `reverseBytes()` reverses bits inside a byte | The method only swaps byte positions | Use `reverse()` if full bit reversal is genuinely needed |
| Assuming int has a fixed endianness in Java | A primitive is a numeric value, not a byte array | Specify byte order at the read/write layer |
| Calling reverseBytes after ByteBuffer already read with the right endianness | Reverses bytes a second time and corrupts the value | Choose one place responsible for endian conversion |
| Printing short directly and seeing negative numbers | Short is sign-extended upon type promotion | Mask with `0xFFFF` when displaying 16-bit patterns |
| Reversing 8 bits with Integer.reverse and taking the wrong byte | Reverse reverses all 32 bits | Mask input byte and shift `>>> 24` |
| Using `>>` when unsigned right shift is needed | `>>` copies the sign bit | Use `>>>` |
| Using bit/byte reversal as secure encryption | Permutation is invertible and keyless | Use appropriate cryptographic algorithms if security is needed |

## 14. Self-Check Exercises

1. Explain the difference between `Integer.reverse()` and `Integer.reverseBytes()`.
2. Compute the hex result of `Integer.reverseBytes(0x01234567)`.
3. Use `Integer.reverse()` to reverse all 32 bits of `0x01234567`.
4. Use `Long.reverseBytes()` with `0x0123456789ABCDEF`.
5. Use `Short.reverseBytes()` with `0x1234`; explain why mask `0xFFFF` is needed when printing.
6. Write a function to reverse the low 8 bits of an int using `Integer.reverse()` and unsigned shift.
7. Describe the byte sequence of `0x01234567` in big-endian and little-endian.
8. Use ByteBuffer to read four little-endian bytes into an int.
9. Why is it unnecessary to call reverseBytes if ByteBuffer already has the right ByteOrder set?
10. Prove in code that reversing bits twice restores the original value.
11. Why can the reverse result of a negative number still be negative?
12. Explain why byte reversal or bit reversal is not a secure encryption mechanism.

## 15. Principles for Application in Modern Java

- Use `Integer.reverse()` and `Long.reverse()` when needing to reverse the order of all bits of the corresponding width type.
- Use `Integer.reverseBytes()`, `Long.reverseBytes()`, or `Short.reverseBytes()` when needing to swap byte order.
- Distinguish bit reversal from changing endianness; the two operations produce different bit patterns.
- Prefer ByteBuffer with ByteOrder to read/write binary formats with specified endianness.
- Do not infer byte order from the OS or CPU; follow the data specification.
- Mask to the proper width when handling byte/short and use `>>>` for unsigned right shift.
- Verify results with full-width hex and double-reversal properties.
- Do not use bit/byte reversal as an encryption algorithm or security measure.

## References

- [Java SE 25 API – Integer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Integer.html) — `reverse(int)`, `reverseBytes(int)`, and bit display utilities.
- [Java SE 25 API – Long](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Long.html) — `reverse(long)` and `reverseBytes(long)`.
- [Java SE 25 API – Short](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Short.html) — `reverseBytes(short)`.
- [Java SE 25 API – ByteBuffer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteBuffer.html) — reading/writing primitive types by byte order.
- [Java SE 25 API – ByteOrder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteOrder.html) — big-endian, little-endian, and native byte order.
