# Unsigned Integers and Signed Two's Complement Integers

## 1. The Same Bit Pattern Can Carry Different Meanings

Computers store data as bits of 0 and 1. A group of bits by itself is just a pattern; its meaning depends on how the program interprets it.

Consider the 8-bit pattern:

~~~text
11111101
~~~

If read as an unsigned integer, this pattern has the value 253. If read as a signed integer in two's complement, it has the value -3. The stored bits are identical; only the interpretation rule differs.

The two most important interpretations are:

- **Unsigned integer:** every bit contributes a positive weight.
- **Two's complement signed integer:** the highest bit represents a negative weight; the remaining bits represent positive weights.

In **Computer Science System Foundations**, this representation bridges binary numbers, digital logic, CPU registers, arithmetic operations, memory, and the C language. Understanding bit interpretation properly helps prevent overflow bugs, type conversion errors, and binary data parsing mistakes.

## 2. Unsigned Integers

An unsigned integer of width \(N\) bits uses all bits to represent non-negative values. The bit at position \(k\) has weight \(2^k\), with the lowest position numbered 0.

For bit pattern \(b_{N-1}\ldots b_1b_0\), the value is:

\[
U = \sum_{k=0}^{N-1} b_k 2^k
\]

Since all bits equal to 0 gives the minimum value and all bits equal to 1 gives the maximum value:

\[
\boxed{0 \le U \le 2^N-1}
\]

8-bit examples:

~~~text
00000000 = 0
00000001 = 1
00000101 = 5
01111111 = 127
10000000 = 128
11111111 = 255
~~~

With 8 bits, there are \(2^8=256\) distinct patterns, giving an unsigned range from 0 to 255.

Unsigned integers are suitable when data is inherently non-negative, such as sizes, counts, counters, packet lengths, indices, or bit fields. They are also commonly used when manipulating bit patterns modulo \(2^N\).

## 3. Signed Two's Complement Integers

Two's complement uses the same \(N\) bits, but assigns a negative weight to the highest bit. The value is computed as:

\[
S = -b_{N-1}2^{N-1} + \sum_{k=0}^{N-2} b_k2^k
\]

Therefore, the representable range is:

\[
\boxed{-2^{N-1} \le S \le 2^{N-1}-1}
\]

With 8 bits:

- The highest bit has weight \(-128\).
- The remaining bits have weights 64, 32, 16, 8, 4, 2, and 1.
- The minimum value is -128.
- The maximum value is 127.

Examples:

~~~text
00000000 =   0
00000001 =   1
00000101 =   5
01111111 = 127
10000000 = -128
11111111 =  -1
~~~

Two's complement has several useful properties:

- There is only one representation of 0.
- Addition and subtraction can share most of the arithmetic circuitry.
- Addition on bit patterns can follow standard binary addition rules; if the result lies within the representable range, signed interpretation yields the mathematically correct answer.
- There is exactly one more negative value than positive values: with N bits there are 2^(N-1) negative values, 2^(N-1)-1 positive values, and one zero.

## 4. Forming the Two's Complement Representation of a Negative Number

To form the two's complement representation of a negative number \(-x\) in a fixed width:

1. Write the binary representation of the positive number \(x\) in exactly \(N\) bits.
2. Invert all bits: 0 becomes 1, 1 becomes 0.
3. Add 1.

Example forming -5 in 8 bits:

~~~text
+5:          00000101
Invert bits: 11111010
Add 1:       11111011
~~~

Therefore:

\[
-5 \longleftrightarrow 11111011
\]

Another way to view this is taking \(2^N-x\). With \(N=8\) and \(x=5\):

\[
2^8-5 = 256-5 = 251
\]

251 in 8-bit binary is 11111011. Interpreting that pattern in two's complement yields -5.

### 4.1. Why Does Inverting and Adding 1 Produce the Negation?

For an \(N\)-bit word, bitwise inversion is equivalent to:

\[
\sim x = (2^N-1)-x
\]

Adding 1 gives:

\[
\sim x + 1 = 2^N-x
\]

In arithmetic modulo \(2^N\), this value is the additive inverse of \(x\). Interpreting the resulting pattern in two's complement produces \(-x\), provided the value lies within the representable range.

### 4.2. The Minimum Value Edge Case

With 8 bits, the minimum value is -128 and has pattern:

~~~text
10000000
~~~

There is no +128 in the 8-bit signed range. Thus, taking the absolute value of -128 cannot produce +128 in the same 8-bit signed type. This is an edge case to watch out for when writing an absolute-value function or processing negative numbers.

## 5. Decoding a Bit Pattern in Two's Complement

There are two common practical approaches.

**Method 1: Use bit weights.** If the highest bit is 1, take its negative weight and add the remaining positive weights.

Example with 8-bit 11111011:

\[
-128+64+32+16+8+0+2+1=-5
\]

**Method 2: Treat as unsigned and subtract \(2^N\).** If the highest bit is 1, the signed value equals the unsigned value minus \(2^N\).

With 11111011:

- Unsigned value is 251.
- Width is 8 bits, so \(2^N=256\).
- Signed value is \(251-256=-5\).

The second method is very convenient when analyzing data read from files, networks, or hardware registers. You must know the exact bit-field width before applying it.

## 6. Comparing Value Ranges by Width

With the same number of bits, unsigned and signed partition the value range differently:

| Width | Number of bit patterns | Unsigned | Signed two's complement |
|---:|---:|---:|---:|
| 8 bits | \(2^8=256\) | 0 to 255 | -128 to 127 |
| 16 bits | \(2^{16}\) | 0 to 65,535 | -32,768 to 32,767 |
| 32 bits | \(2^{32}\) | 0 to 4,294,967,295 | -2,147,483,648 to 2,147,483,647 |
| 64 bits | \(2^{64}\) | 0 to \(2^{64}-1\) | \(-2^{63}\) to \(2^{63}-1\) |

With \(N\) bits:

- Unsigned has \(2^N\) non-negative values.
- Signed two's complement has \(2^{N-1}\) negative values and \(2^{N-1}\) non-negative values, including 0.

If a problem needs to represent large non-negative quantities, unsigned can utilize all bits for positive magnitude. If both negative and positive numbers are needed, signed two's complement reserves the highest bit as a sign bit under the negative-weight rule.

## 7. Addition and Subtraction on Bit Patterns

Binary adder circuits add pairs of bits and carries. Addition does not require a separate circuit exclusively for signed numbers: the CPU can add bit patterns using the same rule.

Example adding 5 and -3 in 8 bits:

~~~text
     00000101   (+5)
   + 11111101   (-3)
   ----------
   1 00000010
~~~

Discarding the carry past bit 7 leaves:

~~~text
00000010 = 2
~~~

The result is accurately \(5+(-3)=2\).

Subtraction can be converted into addition with the negation:

\[
a-b = a+(\sim b+1)
\]

Example \(5-3\):

~~~text
  00000101   (+5)
+ 11111101   (-3)
----------
1 00000010
~~~

The 8-bit result is 00000010, which is 2.

For an \(N\)-bit unsigned word, addition and subtraction are generally understood modulo \(2^N\): bits exceeding the width are discarded. For signed two's complement, the same result pattern represents the correct arithmetic result only if the mathematical result falls within the signed range. This is the fixed-width bit-word arithmetic model; in C, integer promotions of small types must also be considered.

## 8. Overflow

Overflow occurs when the mathematical result falls outside the range that the data type can represent.

### 8.1. Unsigned Overflow

For operations performed on an unsigned type of width \(N\) bits, the result is defined modulo \(2^N\). If the result exceeds \(2^N-1\), higher bits are discarded according to this rule. In C, small types like uint8_t are usually promoted to int before addition; the intermediate calculation can yield 256, and assigning back to uint8_t reduces the result modulo 256.

8-bit example:

~~~text
  11111111   (255)
+ 00000001   (1)
----------
1 00000000
~~~

Discarding the carry outside 8 bits:

~~~text
00000000 = 0
~~~

Since \(255+1=256\) and \(256 \bmod 256=0\), the 8-bit unsigned result is 0. This is defined behavior for unsigned operations in C when the operation is actually performed in the corresponding unsigned type.

### 8.2. Signed Overflow

With 8-bit signed integers, the range is only -128 to 127. Consider:

~~~text
  01111111   (+127)
+ 00000001   (+1)
----------
  10000000
~~~

The pattern 10000000 is interpreted as -128, but the expected mathematical result is +128, which lies outside the 8-bit signed range. This is signed overflow.

In hardware, addition may produce the bit pattern 10000000. However, in the C language, overflow of a signed integer expression is **undefined behavior**. Compilers are allowed to optimize code under the assumption that the program never causes signed overflow. You must not rely on the result "wrapping around" like unsigned arithmetic.

### 8.3. Detecting Overflow in Signed Addition

When adding two signed two's complement numbers, overflow can be identified from the signs:

- Adding two non-negative numbers yields a negative result: positive overflow.
- Adding two negative numbers yields a non-negative result: negative overflow.
- Adding two numbers of opposite signs: addition cannot overflow under this sign rule.

In C, do not perform a potentially overflowing addition and then inspect the result, because undefined behavior may have already occurred. Check bounds before adding or use a wider type capable of holding the result.

Example safe check for **int32_t**:

~~~c
#include <stdint.h>
#include <stdbool.h>
#include <limits.h>

bool add_i32(int32_t a, int32_t b, int32_t *out) {
    if (out == 0) {
        return false;
    }

    if (b > 0 && a > INT32_MAX - b) {
        return false; /* Positive overflow. */
    }

    if (b < 0 && a < INT32_MIN - b) {
        return false; /* Negative overflow. */
    }

    *out = a + b;
    return true;
}
~~~

The calculations in the check conditions stay within the **int32_t** range. The addition is performed only after confirming that the result is representable.

## 9. Extending and Narrowing Bit Width

When converting a value to a wider type, choose the extension method matching the meaning of the data.

### 9.1. Zero Extension

For unsigned values, add 0 bits on the left to increase width without changing the value.

~~~text
8-bit:   11111011         = 251 unsigned
16-bit:  0000000011111011 = 251 unsigned
~~~

### 9.2. Sign Extension

For signed two's complement values, replicate the sign bit on the left to preserve the numeric value.

~~~text
8-bit:   11111011         = -5 signed
16-bit:  1111111111111011 = -5 signed
~~~

If you zero-extend a signed pattern instead of sign-extending it, the value can change. For instance, zero-extending 11111011 to 0000000011111011 yields 251 rather than -5.

### 9.3. Narrowing Width

When narrowing bit width, high bits are discarded. This can change the value.

Example:

~~~text
16-bit: 0001001000110100
8-bit:          00110100
~~~

Keeping the lower 8 bits of the 16-bit pattern 0x1234 yields 0x34. For unsigned types, converting to a narrower unsigned type is defined modulo \(2^N\). For signed types, if the value is not representable in the target type, do not rely on the conversion result; rules can depend on the C standard version and implementation.

## 10. Conversions Between Signed and Unsigned in C

Conversions between signed and unsigned types are a common source of bugs. Exact-width types such as uint8_t and uint32_t are defined in stdint.h if the implementation supports those exact widths; they are not required to exist on every C platform.

### 10.1. Negative Signed to Unsigned

When converting a value to an unsigned type of width \(N\), the result is taken modulo \(2^N\).

8-bit example:

~~~c
#include <stdint.h>

uint8_t x = (uint8_t)-1;
~~~

The result is 255 because:

\[
-1 \bmod 256 = 255
\]

Similarly, converting -1 to **uint32_t** produces **UINT32_MAX**.

### 10.2. Out-of-Range Unsigned to Signed

If an unsigned value is larger than the maximum value of the destination signed type, do not assume the result will always preserve the bit pattern as desired. In traditional C standards, out-of-range conversions to signed types are implementation-defined or raise an implementation-defined signal. Check the range before converting.

### 10.3. Operations Mixing Signed and Unsigned

In expressions mixing signed and unsigned types, **usual arithmetic conversions** can convert the signed operand to unsigned before comparison or arithmetic.

Example on a system where **int** and **unsigned int** are both 32 bits:

~~~c
int a = -1;
unsigned int b = 1;

if (a < b) {
    /* This branch is not taken on such common systems. */
}
~~~

The value **a** is converted to unsigned, becoming a very large value (UINT_MAX), so the comparison is no longer comparing -1 and 1 as originally intended.

A clearer way is to ensure both operands share the same range and meaning before comparing. If data can be negative, check the sign before converting to unsigned.

## 11. Edge Cases to Watch Out For

### 11.1. The Minimum Value Has No Negation in the Same Type

For 8-bit signed integers, the range is -128 to 127. The negation of -128 is +128, but +128 is not representable in that type.

The same holds for **INT32_MIN**: its mathematical absolute value is one greater than **INT32_MAX**. Therefore, **abs(INT_MIN)** cannot represent its result in the same **int** type; handle it separately or use a wider type with sufficient range.

### 11.2. Counters and Subtraction

If an unsigned variable is used as a counter and decremented when its value is 0, the result wraps around to the type's maximum value. Example:

~~~c
uint8_t count = 0;
count--;
~~~

After the operation is converted back to the destination type, count's value is 255.

If domain logic forbids negative values or wraparound, check before decrementing.

### 11.3. Value Comparison vs. Bit-Pattern Comparison

Identical bit patterns can carry different signed or unsigned meanings. For example, 11111111 is 255 unsigned but -1 signed. Therefore, comparison results depend on the data type, not just the bit sequence.

## 12. In-Memory Representation and Endianness

Signed vs. unsigned is how a numeric value is interpreted. **Endianness** describes the byte order of a multi-byte value when stored in memory or transmitted in a given format.

For example, the 32-bit value 0x12345678 can be stored as:

| Byte order | Byte sequence at increasing addresses |
|---|---|
| Big-endian | 12 34 56 78 |
| Little-endian | 78 56 34 12 |

Endianness does not change the numeric value the program intends to represent. It only affects how bytes are arranged. When reading data from a network or file, the program must follow the byte order specified by the protocol.

For a single byte, byte order does not change the bit order in binary notation. When assembling multiple bytes into a 16-, 32-, or 64-bit number, byte order becomes significant.

Do not arbitrarily cast pointers to read a byte region as an integer without considering alignment, aliasing, and endianness. Using byte-order conversion functions or explicit byte assembly is much easier to control.

## 13. Choosing Signed vs. Unsigned in Programs

Choose the type based on the data's meaning and operations:

| Data | Usually suitable type | Reason |
|---|---|---|
| Temperature that can be negative | Signed | Needs to represent both sides of 0 |
| Item count | Unsigned or clearly defined count type | Domain value is non-negative |
| Memory size, byte length | API unsigned type, usually **size_t** | Represents non-negative size |
| Offset that can be negative | Signed | Needs to represent direction or difference |
| Flags and status bits | Unsigned | Clear bit manipulation, well-defined modulo behavior |
| Protocol value specified as signed | Width and decoding matching the protocol | Must match the data format |

Do not choose unsigned merely because data is "usually non-negative." If an algorithm needs subtractions that might produce negative values, using unsigned can cause wraparound and create hard-to-spot bugs. Conversely, using signed for a counter or bit field requiring the full non-negative range sacrifices half of the representable range.

In C, **size_t** is the unsigned type used for object sizes and **sizeof** results. When comparing size_t with a signed variable, check the sign and convert intentionally to prevent unintended unsigned promotion in comparisons.

## 14. C Example: Reading a Byte Under Two Interpretations

A byte received from a file or device can be interpreted in two ways. The following example shows that the same pattern 0xFD is 253 unsigned or -3 in 8-bit two's complement.

~~~c
#include <stdint.h>
#include <stdio.h>

int main(void) {
    uint8_t raw = UINT8_C(0xFD);

    /* Unsigned interpretation. */
    unsigned int unsigned_value = raw;

    /* Explicit 8-bit two's complement decoding. */
    int signed_value;
    if ((raw & UINT8_C(0x80)) == 0) {
        signed_value = raw;
    } else {
        signed_value = (int)raw - 256;
    }

    printf("unsigned = %u\n", unsigned_value);
    printf("signed   = %d\n", signed_value);

    return 0;
}
~~~

Output:

~~~text
unsigned = 253
signed   = -3
~~~

The example decodes the signed value using arithmetic on **int**, a type capable of representing both 0 to 255 and results from -128 to 127. This clearly expresses the protocol rule and avoids directly casting an out-of-range unsigned value to a narrow signed type.

## 15. Common Misconceptions

- **"If the highest bit is 1, the number is always negative."** Only true when the pattern is interpreted as signed two's complement. For unsigned, that bit has a positive weight.
- **"Unsigned never overflows."** Unsigned still has modulo-\(2^N\) wraparound; that can violate business logic.
- **"Signed overflow automatically wraps around."** Hardware produces a bit pattern, but signed overflow in C is undefined behavior.
- **"Inverting bits negates the number."** To negate in two's complement, invert the bits and then add 1.
- **"Every negative number has an additive inverse in the same type."** The minimum signed value has no representable negation in the same width.
- **"Converting signed to unsigned only changes how it's viewed."** Conversion applies a modulo-\(2^N\) rule, which can produce a very large value.
- **"With the same bit count, comparisons always yield the same result."** Signed/unsigned types affect comparison behavior and expression conversions.
- **"Endianness determines whether a number is negative or positive."** Endianness only governs byte order; signedness governs how the value is interpreted.

## 16. Key Takeaways

- A bit pattern does not inherently carry signed or unsigned meaning; the data type and interpretation rule determine the value.
- \(N\)-bit unsigned has range 0 to \(2^N-1\).
- \(N\)-bit signed two's complement has range \(-2^{N-1}\) to \(2^{N-1}-1\).
- To form a negative number in two's complement, invert the bits of its absolute value and add 1.
- Addition and subtraction use the same bit rules; unsigned operates modulo \(2^N\), while signed is valid only if the result lies within the representable range.
- Signed overflow in C is undefined behavior; do not rely on hardware wraparound.
- Zero extension preserves unsigned values; sign extension preserves signed values.
- Type conversions and mixed signed/unsigned operations can alter results; check range and sign before converting.
- Endianness concerns byte order in memory or protocols, independent of signedness.
