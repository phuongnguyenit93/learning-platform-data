# Bitwise Operations, Masks, and Logical vs. Arithmetic Shifts

## 1. Why Operate Directly on Bits?

Computers store and process data as bits of 0 and 1. Most programs work with integers, characters, data structures, or high-level objects; compilers and CPUs translate those operations into instructions over registers and memory. In some problems, programmers need direct control over individual bits to represent state compactly, decode data fields, manipulate flags, handle protocols, or optimize a computation.

A **bitwise operation** operates on each bit position of its operands. A **bit mask** is a bit pattern used to select, set, clear, or toggle specific positions. A **bit shift** moves bits left or right by a specified number of positions.

These techniques appear in:

- Status flags and access permissions, such as bits representing read, write, and execute.
- Device control registers and hardware status fields.
- Network protocols, file formats, and binary headers.
- Encodings, checksums, hashes, and cryptographic algorithms.
- Memory allocators, bitmaps, schedulers, and compact data structures.

In **Computer Science System Foundations**, this topic connects binary number representation with digital logic, CPU architecture, the C language, and how data is packed in memory or transmitted across a system.

## 2. Reading a Value as Bits

A fixed-width integer consists of a number of bit positions. For example, consider an 8-bit pattern:

~~~text
Bit index:  7 6 5 4 3 2 1 0
Bit value:  1 0 1 1 0 0 1 0
Weight:   128 64 32 16 8 4 2 1
~~~

The binary pattern 10110010 has an unsigned value of:

\[
128 + 32 + 16 + 2 = 178
\]

The rightmost position is the least significant bit (LSB), usually numbered 0. The leftmost position is the most significant bit (MSB), numbered 7 here.

For an N-bit unsigned integer, bit k has weight \(2^k\), where \(0 \le k < N\). The value of the number can be written as:

\[
x = \sum_{k=0}^{N-1} b_k 2^k,\quad b_k \in \{0,1\}
\]

For example, 8 bits have 256 distinct patterns, representing unsigned values from 0 to 255. If the same 8 bits are interpreted as a signed two's complement number, the range is -128 to 127. A bit pattern does not inherently carry signed or unsigned meaning; the data type and interpretation convention determine its meaning.

When writing code, you must know the width of the data type you are manipulating. The examples below use C's **uint32_t** type, an exact-width 32-bit unsigned integer type when provided by the implementation.

## 3. Four Basic Bitwise Operations

AND, OR, XOR, and NOT apply independently to each corresponding pair of bits.

| A | B | A AND B | A OR B | A XOR B |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 1 | 1 |
| 1 | 1 | 1 | 1 | 0 |

### 3.1. AND — Bitwise AND

The result is 1 only when both input bits are 1.

\[
0 \land 0 = 0,\quad 0 \land 1 = 0,\quad
1 \land 0 = 0,\quad 1 \land 1 = 1
\]

AND is commonly used to preserve selected bits and clear the remaining bits. Example:

~~~text
  10110110
& 00001111
-----------
  00000110
~~~

The mask 00001111 keeps the four lowest bits. Higher bits are zeroed out.

### 3.2. OR — Bitwise OR

The result is 1 if at least one of the two input bits is 1.

~~~text
  10110000
| 00000101
-----------
  10110101
~~~

OR is commonly used to turn on one or more bits without changing other bits.

### 3.3. XOR — Bitwise Exclusive OR

The result is 1 when the two bits differ:

\[
0 \oplus 0 = 0,\quad 0 \oplus 1 = 1,\quad
1 \oplus 0 = 1,\quad 1 \oplus 1 = 0
\]

~~~text
  10110110
^ 00001111
-----------
  10111001
~~~

XOR has several useful properties:

- \(x \oplus 0 = x\): XORing with 0 leaves bits unchanged.
- \(x \oplus x = 0\): XORing a value with itself yields 0.
- \(x \oplus y = y \oplus x\): commutative.
- \((x \oplus y) \oplus y = x\): XORing with the same mask twice restores the original value.

Therefore, XOR is often used to selectively toggle specific bits, compare differences between two bit patterns, or construct cryptographic and error-checking algorithms.

### 3.4. NOT — Bitwise Negation

NOT inverts each bit: 0 becomes 1 and 1 becomes 0.

~~~text
~ 10110010
-----------
  01001101
~~~

The result depends on the width of the data type. In 8 bits, NOT of 10110010 is 01001101. In 32 bits, NOT inverts all 32 bits. In C, the expression ~x undergoes integer promotions before evaluation, so when writing code you must pay attention to the operand type and result type. If you need an exact 8-bit result, cast the result back to uint8_t after negation, e.g., (uint8_t)~value. Using unsigned types with known widths helps prevent confusion.

## 4. Distinguishing Bitwise Operations from Logical Operations

In C, bitwise operators and logical operators have different meanings:

| Purpose | Bitwise operator | Logical operator |
|---|---|---|
| AND | & | && |
| OR | \| | \|\| |
| NOT | ~ | ! |
| XOR | ^ | No dedicated logical XOR operator |

Bitwise operations operate on individual bits of integers. Logical operations evaluate true/false conditions; in C, 0 is false and any nonzero value is true, and the result of a logical operator has type int with value 0 or 1.

Example:

~~~c
unsigned int a = 6;  /* Binary ...0110 */
unsigned int b = 3;  /* Binary ...0011 */

unsigned int bits = a & b;  /* 2: ...0010 */
int both_true = (a != 0) && (b != 0); /* 1: true */
~~~

Another important difference: && and || have short-circuit evaluation. If the left-hand side already determines the result, the right-hand side may not be evaluated. The & and | operators do not have short-circuit semantics. Using the wrong operator can alter both the result and program behavior.

## 5. What Is a Bit Mask?

A **bit mask** is a value containing 1 bits at the positions to select or modify. Zero bits usually represent positions ignored in the corresponding AND, OR, or XOR operation.

For example, an 8-bit mask to select the three lowest bits:

~~~text
Mask:        00000111
Data:        11010110
Data & Mask: 00000110
~~~

A mask can be constructed from a single bit. For bit index k:

\[
mask = 1 \ll k
\]

This means shifting 1 left by k positions. In C code using unsigned types, the expression should have the appropriate type and width. The index k must be strictly less than the bit width of the type; shifting by or beyond the width is undefined behavior in C.

For example, for a 32-bit unsigned integer, bit 5 is selected by:

~~~c
uint32_t mask = UINT32_C(1) << 5;
~~~

The bit pattern of mask has only bit 5 equal to 1, giving the value 32.

## 6. Setting, Clearing, Toggling, and Testing a Bit

Four common operations can be written concisely using a mask.

Suppose x is an unsigned value and mask has 1 bits at the positions to manipulate.

| Operation | Expression | Effect |
|---|---|---|
| Set bit | **x \|= mask** | Bits where mask=1 become 1 |
| Clear bit | **x &= ~mask** | Bits where mask=1 become 0 |
| Toggle bit | **x ^= mask** | Bits where mask=1 are inverted |
| Test bit | **(x & mask) != 0** | Checks if at least one selected bit is 1 |

Example with an 8-bit flag initially 00010010 and mask 00000100:

~~~text
Set:
  00010010
| 00000100
-----------
  00010110

Clear:
  00010110
& 11111011
-----------
  00010010

Toggle:
  00010010
^ 00000100
-----------
  00010110
~~~

To test bit 4, create mask 00010000 and compute AND. If the result is nonzero, that bit is set.

~~~c
#include <stdint.h>
#include <stdbool.h>

bool is_bit_set(uint32_t value, unsigned bit) {
    if (bit >= 32) {
        return false;
    }

    uint32_t mask = UINT32_C(1) << bit;
    return (value & mask) != 0;
}
~~~

In the example, the condition bit < 32 ensures a valid shift count. If bit comes from untrusted input, range checking is necessary before shifting.

## 7. Extracting and Updating a Bit Field

Some formats pack multiple fields into a single integer. For instance, one byte might reserve two bits for version, three bits for message type, and three bits for status flags.

Suppose a byte has the structure:

~~~text
Bit:       7 6 | 5 4 3 | 2 1 0
Field:     Ver | Type  | Flags
Width:      2  |   3   |   3
~~~

To extract a field, shift that field to the right and AND with a mask having as many 1 bits as the field width.

For the Flags field in the lowest three bits:

~~~c
uint8_t flags = header & 0x07;
~~~

For the Type field in bits 3 to 5:

~~~c
uint8_t type = (header >> 3) & 0x07;
~~~

To update a field, clear the old field and insert the new value at the right position:

1. Create the field mask.
2. Shift the mask to the field position.
3. Use AND with the bitwise NOT of the mask to clear old bits.
4. Constrain the new value to the field width.
5. Shift the new value into position and OR it in.

For example, replacing the three Type bits in the byte:

~~~c
uint8_t header = 0xAD;
uint8_t type_mask = 0x07;
uint8_t type_value = 0x02;

header = (uint8_t)((header & (uint8_t)~(type_mask << 3))
                 | ((type_value & type_mask) << 3));
~~~

Constraining type_value with type_mask prevents out-of-range bits from altering neighboring fields. In production code, ensure intermediate types are wide enough and validate input values before type conversion.

A general approach with 32-bit unsigned integers:

~~~c
#include <stdint.h>
#include <stdbool.h>

bool replace_field_u32(uint32_t *value,
                       unsigned shift,
                       unsigned width,
                       uint32_t field_value) {
    if (value == 0 || width == 0 || width > 32 ||
        shift >= 32 || width > 32 - shift) {
        return false;
    }

    uint32_t field_mask =
        UINT32_MAX >> (32 - width);

    uint32_t shifted_mask = field_mask << shift;

    *value = (*value & ~shifted_mask)
           | ((field_value & field_mask) << shift);

    return true;
}
~~~

The condition width > 32 - shift guarantees the field does not extend beyond 32 bits. The expression UINT32_MAX >> (32 - width) also avoids shifting by 32 positions when width equals 32.

## 8. Left Shift and Right Shift

Bit shifting moves bits within an integer by a given number of positions. The two operators in C are:

- Left shift: **x << k**
- Right shift: **x >> k**

Example with 8 bits:

~~~text
x             = 00101101
x << 2        = 10110100
x >> 2        = 00001011
~~~

On a left shift, new bits on the right are filled with 0; bits shifted off the left end are discarded in fixed-width unsigned shifts. On a logical right shift, new bits on the left are filled with 0.

For an N-bit unsigned type, the shift count must be between 0 and N-1. In C, if the shift count is negative or greater than or equal to the width of the promoted type, behavior is undefined. Never assume shifts automatically take the count modulo the width.

### 8.1. Logical Shift

A logical right shift always fills new bits on the left with 0. It is appropriate for data treated as an unsigned bit pattern.

Example:

~~~text
  11010000
>> 3
---------
  00011010
~~~

Even when the initial highest bit is 1, a logical right shift introduces 0 from the left. This is the behavior needed when decoding bit fields or manipulating unsigned integers.

### 8.2. Arithmetic Shift

An arithmetic right shift preserves the sign bit by replicating the highest bit on the left. In hardware, this is the standard way to shift a signed number in two's complement representation.

8-bit illustrative example:

~~~text
  11110000
>> 2 (arithmetic)
---------------
  11111100
~~~

The pattern 11110000 is -16 if interpreted in 8-bit two's complement. An arithmetic right shift by two positions produces 11111100, corresponding to -4.

In C, right-shifting a negative signed integer depends on standard version and implementation rules; you should not rely on it for portable code. When you need a logical shift, use unsigned types. When you need to divide a signed number by a power of two, use division with well-defined rounding rules or write an appropriate function rather than assuming signed right shift is always equivalent.

### 8.3. Signed Left Shift and Overflow

From the perspective of an N-bit word, left-shifting an unsigned value keeps the lower N bits, equivalent to arithmetic modulo \(2^N\), provided the shift count is valid. In C, shifting is performed after integer promotions; the result type is the type of the promoted left operand. Thus, for small types like uint8_t, the shift may be performed in int before converting back to 8 bits. When you need 32-bit behavior, use a uint32_t operand. For signed integers, left-shifting a negative value or producing an unrepresentable result is undefined behavior in common C standards. Therefore, use unsigned types for bit manipulation.

Left shift also does not automatically detect domain-level overflow. For example, shifting 100 left by 1 position in uint8_t can lose the high bit after converting back to 8 bits. If the result must stay within range, check before shifting or compute in a wider type.

## 9. Bit Shifts and Power-of-Two Arithmetic

In the N-bit unsigned integer model, shifting left by k positions is equivalent to multiplying by \(2^k\) modulo \(2^N\):

\[
x \ll k \equiv x \times 2^k \pmod{2^N}
\]

If the result does not overflow N bits, it can be viewed as multiplying by \(2^k\). When applying this in C, consider integer promotions: the shift expression uses the width of the promoted left operand, not necessarily the original width of a small type like uint8_t. Use unsigned types of the desired width and check the shift count.

Logical right shift on an N-bit unsigned integer by k positions is equivalent to unsigned integer division by \(2^k\), discarding the remainder:

\[
x \gg k = \left\lfloor \frac{x}{2^k} \right\rfloor
\]

Example:

~~~text
13 = 00001101
13 >> 1 = 00000110 = 6
13 / 2 = 6, remainder 1
~~~

The low bits shifted out correspond directly to the remainder. For the lowest k bits, you can obtain the remainder of dividing an unsigned integer by \(2^k\) using a mask:

\[
x \bmod 2^k = x \mathbin{\&} (2^k - 1)
\]

For example, extracting the lowest three bits:

~~~text
x        = 11010110  (214)
mask     = 00000111  (7)
x & mask = 00000110  (6)
214 divided by 8 leaves remainder 6
~~~

These equivalences apply cleanly to unsigned values. For negative signed numbers, arithmetic right shift and integer division can round differently; do not replace signed division with a bit shift without considering rounding rules and range.

## 10. Addition and Subtraction at the Bit Level

Binary adders work by adding each pair of bits along with a carry bit, similar to decimal addition but with only the digits 0 and 1.

| A | B | Carry in | Sum bit | Carry out |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 0 | 1 | 1 | 0 |
| 0 | 1 | 0 | 1 | 0 |
| 0 | 1 | 1 | 0 | 1 |
| 1 | 0 | 0 | 1 | 0 |
| 1 | 0 | 1 | 0 | 1 |
| 1 | 1 | 0 | 0 | 1 |
| 1 | 1 | 1 | 1 | 1 |

For a full adder bit, the sum bit is A XOR B XOR Carry-in; carry-out equals (A AND B) OR (Carry-in AND (A XOR B)). In a multi-bit unsigned addition model, you can iterate:

~~~text
sum   = a XOR b
carry = (a AND b) shifted left by 1 bit
a = sum
b = carry
~~~

When carry becomes 0, sum is the result. This is a conceptual model of an adder; actual CPUs use dedicated adder circuits to process multiple bits in parallel and optimize carry propagation.

With two's complement representation, subtraction can be performed by adding the negation:

\[
a - b = a + (\sim b + 1)
\]

In an N-bit unsigned type, operations occur modulo \(2^N\). This explains why two's complement allows the same adder circuitry to perform both addition and subtraction.

## 11. Bit Rotation (Rotate)

Bit shifting discards bits pushed beyond the width. **Bit rotation (rotate)** feeds the pushed-out bits back into the opposite end.

Example of rotating an 8-bit value left by one position:

~~~text
Before:      10010110
Rotate left: 00101101
~~~

The bit 1 at the highest position wraps around to the lowest position. Right rotation works in reverse.

A 32-bit left-rotate function can be written as:

~~~c
#include <stdint.h>

uint32_t rotate_left32(uint32_t x, unsigned count) {
    count &= 31u;
    return (x << count) | (x >> ((32u - count) & 31u));
}
~~~

The AND with 31 restricts count to 0 through 31. The right-shift expression is also kept within valid shift counts when count is 0. Bit rotation appears in certain hash functions, checksums, cryptography, and machine-word processing. Rotation differs from shifting: no bits are lost.

## 12. Application: Permission and Status Flags

Suppose a program needs to store read, write, and execute permissions in a single 32-bit variable:

~~~c
#include <stdint.h>
#include <stdbool.h>

enum {
    PERM_READ    = 1u << 0,
    PERM_WRITE   = 1u << 1,
    PERM_EXECUTE = 1u << 2
};

void permissions_example(void) {
    uint32_t permissions = 0;

    permissions |= PERM_READ | PERM_WRITE; /* Enable read and write. */
    permissions &= ~PERM_WRITE;            /* Clear write permission. */
    permissions ^= PERM_EXECUTE;           /* Toggle execute flag. */

    bool can_read = (permissions & PERM_READ) != 0;
    (void)can_read;
}
~~~

Each permission has its own bit. One variable can store multiple flags without needing a separate boolean variable for each flag. OR combines permissions; AND tests or filters; AND with NOT clears permissions; XOR toggles states.

In real programs, give masks meaningful names, clearly document which bit serves which function, and avoid reusing the same bit for two different meanings.

## 13. Application: Decoding a Header Byte

Suppose a custom protocol defines a one-byte header consisting of:

- Highest two bits: version.
- Next three bits: message type.
- Lowest three bits: flags.

~~~text
Bit:       7 6 | 5 4 3 | 2 1 0
Field:     Ver | Type  | Flags
~~~

It can be decoded as:

~~~c
#include <stdint.h>

void decode_header(uint8_t header) {
    uint8_t version = (uint8_t)((header >> 6) & 0x03);
    uint8_t type    = (uint8_t)((header >> 3) & 0x07);
    uint8_t flags   = (uint8_t)(header & 0x07);

    /* Use version, type, and flags according to the protocol. */
    (void)version;
    (void)type;
    (void)flags;
}
~~~

For example, if header is 10101101:

- Version = 10 binary = 2.
- Type = 101 binary = 5.
- Flags = 101 binary = 5.

Decoding is only correct when both sides agree on the width, order, and meaning of the fields. For data received from a network or file, validate input length, version, and allowed values before use.

## 14. Data Type Widths, Integer Promotions, and Portability in C

C has rules for converting integer types before performing many operations. Narrow types like uint8_t or uint16_t are typically promoted to int or unsigned int (integer promotions). Consequently, bitwise expressions on small types may be evaluated in a wider type before being converted to the destination type.

Several safety guidelines:

- Use fixed-width unsigned types such as uint8_t, uint16_t, or uint32_t when defining bit patterns.
- Use appropriately typed constants like UINT32_C(1), avoiding shifting an unsuitable signed literal.
- Verify the shift count is strictly less than the width of the type after integer promotions.
- Do not left-shift negative numbers or rely on signed overflow.
- Do not assume right-shifting negative numbers behaves identically across all compilers.
- When packing or unpacking fields, use a sufficiently wide intermediate type and validate input data.
- Use static assertions or compile-time checks if an algorithm depends on a specific width.

For example, the expression 1 << 31 may be unsafe if the literal 1 is a 32-bit signed int. For 32-bit unsigned data, write:

~~~c
uint32_t high_bit = UINT32_C(1) << 31;
~~~

Never shift 1 bit by 32 positions in uint32_t. To create an all-ones 32-bit mask, use UINT32_MAX instead of computing (1u << 32) - 1.

## 15. Bit Numbering Is Not Byte Order

When referring to bit 0, bit 1, or the most significant bit of an integer, we are referring to positions within a numeric value by convention. **Endianness**, on the other hand, describes the order of bytes when a multi-byte value is stored in memory or transmitted in a specific format.

For example, the value 0x12345678 is stored as bytes:

- Big-endian: 12 34 56 78.
- Little-endian: 78 56 34 12.

AND, OR, XOR, and shift operations on a numeric value do not change meaning just because a machine is little-endian or big-endian. However, when reading bytes from a network, file, or memory buffer and assembling them into an integer, the program must follow the format's byte order. Do not arbitrarily cast pointers to read external data, as alignment, aliasing, and endianness issues also apply.

## 16. Common Pitfalls in Bit Manipulation

1. **Confusing & with && or | with ||:** one operates on individual bits, while the other evaluates logical conditions.
2. **Forgetting to bound shift counts:** shifting by or beyond the type width causes undefined behavior in C.
3. **Using inappropriate signed types:** left-shifting negative numbers or signed overflow can cause undefined behavior.
4. **Failing to mask a field value before insertion:** bits outside the field can overwrite neighboring fields.
5. **Confusing shift with rotate:** shifting discards pushed-out bits; rotating brings them back at the other end.
6. **Assuming a mask always has the same width:** ~mask inverts all bits of the promoted type, not just the bits written in a short literal.
7. **Confusing bit order with byte order:** bit numbering inside a value and endianness in memory are two distinct concepts.
8. **Using shifts instead of signed division:** results for negative numbers can differ from division rounding rules.

When debugging a bug, write values out in binary, number the bits, identify the width, and trace the operations step by step. This approach usually reveals mask or shift-position errors.

## 17. Key Takeaways

- Bitwise operations act on individual positions of a binary pattern; AND selects bits, OR sets bits, XOR selectively toggles, and NOT negates bits.
- Bit masks are used to select, test, set, clear, toggle, extract, or update bit fields.
- Left and right shifts move bits; logical shift fills with 0, while arithmetic shift typically replicates the sign bit in hardware.
- For unsigned integers, right shift corresponds to integer division by a power of two; left shift corresponds to modular multiplication by the width ignoring domain overflow.
- Bit rotation wraps shifted-out bits back to the opposite end, unlike shifting.
- You must understand type widths, integer promotions, shift counts, and signedness rules in C.
- Bit numbering and endianness are separate concepts: one refers to bit positions within a value, the other to byte order when storing or transmitting data.
