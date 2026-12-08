# Value Ranges, Sign Extension, Bit Truncation, and Integer Overflow

## 1. Bit Width Determines Value Range

Computers store integers using a finite number of bits. A value can be represented using 8, 16, 32, 64 bits, or another width depending on the data type and architecture. When the width is fixed at \(n\) bits, there are only \(2^n\) distinct bit patterns. Therefore, integer types always have a finite value range.

The two common interpretations are:

- **Unsigned integer:** every bit pattern represents a non-negative value.
- **Signed integer:** bits are interpreted to represent both negative and positive values; the common method on modern CPUs is two's complement.

Conversions between types of different widths may require adding bits, discarding bits, or reinterpreting the same bit pattern. Without an accurate grasp of the rules, a program can produce unexpected values, compare incorrectly, compute inaccurately, or allocate memory with unsafe sizes.

This lesson focuses on four related concepts:

- **Value range:** the values representable for a given bit width and interpretation.
- **Sign extension:** increasing the width of a signed number by replicating the sign bit.
- **Bit truncation:** reducing width by keeping only the lower bits.
- **Integer overflow:** a mathematical result falling outside the range representable by the target type.

## 2. Value Range of Unsigned Integers

For an \(n\)-bit unsigned integer, every bit contributes to the value by binary positional weight:

\[
x = \sum_{i=0}^{n-1} b_i 2^i
\]

Each bit \(b_i\) takes the value 0 or 1. The minimum value occurs when all bits are 0; the maximum value occurs when all bits are 1.

\[
0 \leq x \leq 2^n - 1
\]

Examples:

| Width | Minimum value | Maximum value |
|---:|---:|---:|
| 8 bits | 0 | 255 |
| 16 bits | 0 | 65,535 |
| 32 bits | 0 | 4,294,967,295 |
| 64 bits | 0 | 18,446,744,073,709,551,615 |

With 8 bits:

\[
11111111_2 = 128+64+32+16+8+4+2+1 = 255
\]

There is no other bit pattern to represent 256 in 8-bit unsigned. If an operation requires a result larger than 255, the program must use a wider type, detect overflow, or intentionally apply modulo/saturation rules as required.

## 3. Value Range of Signed Two's Complement Integers

### 3.1. Two's Complement Interpretation

For an \(n\)-bit signed integer in two's complement, the highest bit is the sign bit. If the highest bit is 0, the value is non-negative; if 1, the value is negative. The interpretation formula for a bit pattern is:

\[
x = -b_{n-1}2^{n-1} + \sum_{i=0}^{n-2} b_i2^i
\]

Value range:

\[
-2^{n-1} \leq x \leq 2^{n-1}-1
\]

Examples:

| Width | Minimum value | Maximum value |
|---:|---:|---:|
| 8 bits | -128 | 127 |
| 16 bits | -32,768 | 32,767 |
| 32 bits | -2,147,483,648 | 2,147,483,647 |
| 64 bits | -9,223,372,036,854,775,808 | 9,223,372,036,854,775,807 |

### 3.2. Why Does the Negative Range Have One Extra Value?

With \(n\) bits, there are \(2^n\) bit patterns. Two's complement partitions the patterns into \(2^{n-1}\) negative values and \(2^{n-1}\) non-negative values. Because 0 belongs to the non-negative group, the negative range extends one unit further in magnitude than the positive range.

With 8 bits:

- Non-negative values: 0 to 127.
- Negative values: -128 to -1.

Consequently, the absolute value of the smallest negative number cannot be represented in the same 8-bit signed type:

\[
|-128| = 128 > 127
\]

This is a common source of bugs when programs take the absolute value of the minimum signed integer or attempt to negate it within the same width.

### 3.3. Same Bits, Different Values

The bit pattern `11111111` can be interpreted as:

- 8-bit unsigned: 255.
- 8-bit signed two's complement: -1.

The bits do not change; only the interpretation changes. Therefore, when reading binary data from files, networks, or device registers, the program must know the data type, width, and representation convention.

## 4. Sign Extension and Zero Extension

When bringing a narrower number into a wider operation or register, the CPU or compiler must extend the bit pattern. The extension method depends on how the number is interpreted.

### 4.1. Zero Extension

**Zero extension** increases width by adding 0 bits on the left. This preserves the value of unsigned integers.

Example extending 8 bits to 16 bits:

\[
11111011_2 \quad \longrightarrow \quad 0000000011111011_2
\]

If originally interpreted as unsigned:

\[
11111011_2 = 251
\]

After zero extension, the value remains 251.

### 4.2. Sign Extension

**Sign extension** increases width by copying the sign bit of a signed number into the newly added positions on the left. If the sign bit is 0, the added bits are 0; if the sign bit is 1, the added bits are 1.

Example of -5 in 8-bit two's complement:

\[
-5 = 11111011_2
\]

Extending to 16 bits:

\[
11111011_2 \quad \longrightarrow \quad 1111111111111011_2
\]

The new 16-bit pattern still represents -5. The added 1 bits preserve the negative value as width increases.

### 4.3. Comparing the Two Extension Methods

Same 8-bit pattern `11111011`:

| Original interpretation | Extension | 16-bit pattern | Value after extension |
|---|---|---|---:|
| Unsigned 251 | Zero extension | `0000000011111011` | 251 |
| Signed -5 | Sign extension | `1111111111111011` | -5 |

If you take a negative number and zero-extend it, the result changes:

\[
0000000011111011_2 = 251
\]

Hence, using the wrong extension type can turn a negative number into a large positive number.

### 4.4. General Rules

- Extending an unsigned integer: add 0 bits on the left.
- Extending a signed two's complement integer: replicate the sign bit.
- Extending addresses or bitmasks: follow the data type convention; do not assume sign extension by default.
- When converting from a smaller type to a larger type in a programming language: rules depend on the source type, destination type, and language conversion rules.

In assembly, some ISAs provide dedicated instructions for sign extension and zero extension. For instance, x86 has instruction forms such as `MOVSX`/`MOVSXD` for sign extension and `MOVZX` for zero extension. Exact instruction names depend on the architecture.

## 5. Bit Truncation

### 5.1. How Does Truncation Work?

When converting from a wider type to a narrower type, high bits are discarded and only the lowest \(m\) bits are kept if the target type has width \(m\).

Example truncating from 16 bits down to 8 bits:

\[
0000000100101100_2 \quad \longrightarrow \quad 00101100_2
\]

The original value is 300; the remaining 8-bit pattern is 44. The discarded high bits contained the information needed to distinguish 300 from 44.

For unsigned integers, keeping the lowest \(m\) bits is equivalent to taking the remainder modulo \(2^m\):

\[
x_{\text{truncated}} = x \bmod 2^m
\]

Therefore, truncation preserves the value only if the original value lies within the range of the target type.

### 5.2. Truncating Signed Numbers

Truncating a signed number also keeps the low bits, while the resulting pattern is interpreted according to the target type. The value can change sign or magnitude.

For example, -130 in 16-bit two's complement:

\[
-130 = 1111111101111110_2
\]

Truncating to 8 bits:

\[
01111110_2 = 126
\]

This example shows that truncation can change both the magnitude and the sign of a value. This is bit truncation at the representation level; when casting in a programming language, follow the language's conversion rules. Another case:

\[
-129 \; (16\text{-bit}) \longrightarrow 01111111_2 = 127 \; (8\text{-bit})
\]

Neither result represents the original value anymore.

### 5.3. When Does Truncation Preserve the Value?

For an \(m\)-bit unsigned destination type, the value is preserved if:

\[
0 \leq x \leq 2^m - 1
\]

For an \(m\)-bit signed two's complement destination type, the value is preserved if:

\[
-2^{m-1} \leq x \leq 2^{m-1}-1
\]

Before narrowing a type, check that the value lies within the target range. Otherwise, clearly define whether the application should report an error, saturate, wrap modulo, or use a wider type.

### 5.4. Truncation Is Not Rounding

Truncation here means discarding high bits when reducing integer bit width. It is not floating-point rounding. When converting floating-point numbers to integers, languages have separate rules for fractional parts, ranges, and unrepresentable cases.

## 6. Integer Overflow

### 6.1. What Is Overflow?

Overflow occurs when a mathematical result lies outside the range that the target type can represent. With fixed-width integer operations, hardware still produces a bit pattern of fixed width; that pattern may no longer represent the intended mathematical result.

8-bit unsigned example:

\[
250 + 10 = 260
\]

However, the 8-bit unsigned range is only 0 to 255. If the result is kept in 8 bits modulo 256:

\[
260 \bmod 256 = 4
\]

The resulting bit pattern is `00000100`, which is 4. This is wraparound.

### 6.2. Signed Overflow

With 8-bit signed two's complement, the range is -128 to 127. The addition:

\[
127 + 1 = 128
\]

cannot be represented in 8-bit signed. Hardware produces the bit pattern `10000000`; interpreted in 8-bit two's complement, the value is -128. This signals signed overflow at the hardware operation level.

Another example:

\[
-128 - 1 = -129
\]

The mathematical result is smaller than the minimum value -128. If only 8 bits are kept, the resulting pattern wraps to another value within the representable range.

Key point: the behavior of an operation in a programming language does not necessarily match the bit-level description of hardware. For example, signed overflow in C is undefined behavior; the compiler is permitted to assume the program never performs an invalid signed overflow. Therefore, you must not rely on signed wraparound in C just because the CPU produces a specific bit pattern.

## 7. Distinguishing Carry and Signed Overflow

These two concepts are frequently confused:

- **Carry-out:** the carry bit exiting the highest bit when adding in unsigned binary arithmetic.
- **Signed overflow:** a signed operation's result falling outside the representable range of the signed type.

### 7.1. Unsigned Example with Carry

8-bit addition:

\[
11111111_2 + 00000001_2 = 1\,00000000_2
\]

The full result needs 9 bits. Keeping only 8 bits gives `00000000` with carry-out equal to 1. For unsigned, this signals that the sum exceeded 255.

### 7.2. Signed Overflow Without Carry-Out

8-bit signed addition:

\[
01111111_2 + 00000001_2 = 10000000_2
\]

The final carry-out is 0, yet +127 + 1 exceeds the 8-bit signed range. Thus signed overflow occurs.

### 7.3. Rule for Detecting Signed Overflow in Addition

In two's complement addition, signed overflow occurs when both operands have the same sign, yet the result has the opposite sign:

- Positive + positive gives a negative result.
- Negative + negative gives a non-negative result.

A common hardware formula:

\[
V = C_{\text{in,MSB}} \oplus C_{\text{out,MSB}}
\]

where \(C_{\text{in,MSB}}\) is the carry into the sign bit and \(C_{\text{out,MSB}}\) is the carry out of the sign bit.

Carry and overflow can occur together or independently; their meaning depends on signed vs. unsigned interpretation and the status flags provided by the ISA.

### 7.4. Overflow in Subtraction

For subtraction, the signed overflow condition can also be inferred from the operand signs and the result sign. For \(A-B\), overflow occurs when A and B have opposite signs and the result has a sign different from A.

Carry/borrow flags after subtraction follow different conventions across ISAs. Some architectures represent carry as "no borrow," so always read the ISA documentation before using flags for unsigned comparisons.

## 8. Overflow in Other Operations

Overflow does not occur only in addition:

- **Multiplication:** the product of two n-bit numbers can require up to 2n bits to hold the full result.
- **Subtraction:** unsigned subtraction can require a borrow; signed subtraction can overflow if the result lies outside the range.
- **Left shift:** high bits pushed beyond the width can change the value; language rules for shifting signed numbers must be checked.
- **Increment/decrement:** incrementing the maximum value or decrementing the minimum value can overflow.
- **Size calculation:** multiplying element count by element size can overflow before memory allocation.
- **Type conversion:** casting to a narrower type or different signedness can lose information or produce unexpected values.

When designing algorithms, consider the width of intermediate operands as well, not just the type of the variable receiving the final result. Assigning a result to a wide variable after the operation has already overflowed in a narrower intermediate type cannot recover the lost information.

## 9. Programming Language Rules

Hardware has register widths and status flags, while the programming language defines how operations are observed at the program level.

| Language / Type | Notable behavior |
|---|---|
| C unsigned | Unsigned operations are performed modulo \(2^n\) of the respective unsigned type; watch integer promotions and intermediate expression types |
| C signed | Signed integer overflow in arithmetic is undefined behavior; do not rely on wraparound |
| Java `int` / `long` | Signed two's complement integers; standard addition/multiplication wraps by type width; methods like `Math.addExact`/`multiplyExact` detect overflow |
| Rust | Provides explicit methods such as `checked_add`, `wrapping_add`, `saturating_add`, `overflowing_add`; standard operator overflow behavior depends on build overflow-check configuration |
| Python `int` | Arbitrary-precision integers semantically; still bounded by memory and execution time |

### 9.1. Integer Promotion in C

Narrow integer types such as `uint8_t` or `int16_t` can be promoted to `int` or `unsigned int` before an operation is performed. Therefore, the type of the receiving variable is not necessarily the type used for the addition.

Example:

~~~c
#include <stdint.h>

uint8_t a = 250;
uint8_t b = 10;

/* a and b are typically integer-promoted to int before addition. */
int sum = a + b;                /* 260 on platforms with sufficiently wide int */
uint8_t wrapped = (uint8_t)sum; /* converted to 8-bit unsigned: 4 */
~~~

Casting to `uint8_t` reduces the result modulo 256 per unsigned conversion rules. This differs from performing 8-bit signed addition and assuming it wraps.

### 9.2. Detecting Overflow Before Addition

For 32-bit unsigned, you can check before performing the addition:

~~~c
#include <stdint.h>
#include <stdbool.h>

bool add_u32(uint32_t a, uint32_t b, uint32_t *out) {
    if (UINT32_MAX - a < b) {
        return false; /* overflow */
    }

    *out = a + b;
    return true;
}
~~~

For 32-bit signed, check bounds before addition to avoid performing an operation that could invoke undefined behavior:

~~~c
#include <stdint.h>
#include <stdbool.h>
#include <limits.h>

bool add_i32(int32_t a, int32_t b, int32_t *out) {
    if (b > 0 && a > INT32_MAX - b) {
        return false;
    }
    if (b < 0 && a < INT32_MIN - b) {
        return false;
    }

    *out = a + b;
    return true;
}
~~~

The illustrative functions assume the pointer `out` is valid and non-null. Production libraries should validate pointers, define error reporting, and test boundary values for each type.

## 10. Strategies for Handling Overflow

Not all applications need the same behavior when results exceed the representable range. Choose a strategy based on the meaning of the data.

### 10.1. Checked Arithmetic

Checked arithmetic verifies whether an operation overflows. If it does, the function returns an error status or failure indicator so the application can decide what to do.

Suitable for:

- Monetary amounts and item quantities.
- Memory sizes.
- Counters requiring exactness.
- File indices and offsets.
- Calculations that can affect access control or memory safety.

### 10.2. Saturating Arithmetic

Saturating arithmetic clamps the result at the minimum or maximum value instead of wrapping. Example with 8-bit unsigned:

\[
\min(250+10,255)=255
\]

The result is clamped at 255. This is useful in signal processing, color channels, audio, or controllers, where out-of-threshold values should be clamped.

### 10.3. Wrapping Arithmetic

Wrapping arithmetic intentionally takes the result modulo \(2^n\). Example with 8-bit unsigned:

\[
250 + 10 \pmod{256} = 4
\]

This fits ring counters, bit manipulation, or algorithms designed around modular arithmetic. Use APIs or types with explicit wrapping semantics rather than letting overflow happen accidentally.

### 10.4. Widening Arithmetic

A wider type can be used to hold intermediate results. For instance, multiplying two 16-bit unsigned values may require a 32-bit type to retain the full product.

Widening only helps if the target type is genuinely wide enough. Summing many numbers can still exceed 64 bits; increasing width does not replace bounds checking.

### 10.5. Arbitrary-Precision Arithmetic

Some languages and libraries provide arbitrary-precision integers. They expand the number of bits as needed, within memory and resource limits. This is useful for large-number arithmetic, cryptography, and exact computation, though it carries higher time and memory overhead than fixed-width machine integers.

## 11. Overflow and Memory Safety

Integer overflow can become a security vulnerability when results are used to allocate memory, compute offsets, or check bounds.

For example, an application wants to allocate a buffer for `count` elements, each `element_size` bytes:

\[
size = count \times element\_size
\]

If the multiplication overflows, `size` can end up smaller than the actual size needed. The program allocates a buffer that is too small and then writes all `count` elements, leading to a buffer overflow.

A safe unsigned check pattern before multiplication:

\[
count \leq \left\lfloor \frac{SIZE\_MAX}{element\_size} \right\rfloor
\]

C example:

~~~c
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>

bool checked_array_size(size_t count,
                        size_t element_size,
                        size_t *result) {
    if (element_size != 0 && count > SIZE_MAX / element_size) {
        return false;
    }

    *result = count * element_size;
    return true;
}
~~~

If `element_size` equals 0, the product is 0 and division must be avoided so as not to divide by zero. Real applications should also verify `result` validity, enforce domain limits, and handle allocation failures.

Situations requiring special care:

- Computing `count + header_size` before allocation.
- Computing offset `base + length`.
- Converting lengths from a wider type to a narrower type.
- Accepting sizes from externally controlled files or network packets.
- Computing byte counts when converting between element counts and bytes.
- Computing an inclusive end index `start + count - 1`.

Checking after an operation has already overflowed is usually too late. Validate before the operation or use checked arithmetic functions.

## 12. Combined Example

Suppose a sensor sends a temperature reading as an 8-bit signed integer, while the controller processes it in 32-bit registers.

- The value `-5` is encoded in 8 bits as `11111011`.
- The controller must sign-extend it to 32 bits: `11111111...11111011`.
- If mistakenly read as unsigned and zero-extended, the same byte becomes 251.
- If storing a result back into an 8-bit field when the value falls outside -128 to 127, narrowing can alter the value.
- If summing multiple sensor samples, the intermediate sum can exceed the 8-bit range; a wider type or overflow check is required.
- If the application converts the result to a percentage or another unit, multiplying before dividing can also overflow even when the final result fits in range.

A safe processing workflow:

1. Identify the width and signedness of the source data.
2. Decode with the correct byte order and representation convention.
3. Extend using the appropriate extension before computing.
4. Use a sufficiently wide intermediate type.
5. Check whether operations can exceed the range.
6. Narrow only after confirming the value fits the destination range or choosing an explicit wrap/saturate rule.
7. Re-validate data when serializing or sending it to another system.

## 13. Common Misconceptions

**"Adding 0 bits is always the right extension."** Zero extension suits unsigned values. Negative signed numbers in two's complement require sign extension to preserve their value.

**"Truncating bits just reduces precision slightly."** For integers, discarding high bits can completely change the value or sign; 300 narrowed to 8 bits becomes 44.

**"Carry-out and signed overflow are the same flag."** Carry-out pertains to unsigned arithmetic; signed overflow pertains to signed numeric ranges. They can differ in the same addition.

**"If the CPU wraps, every language wraps too."** Hardware produces a finite bit pattern, whereas languages define or restrict how programs may observe operations. Signed overflow in C is undefined behavior.

**"Casting to a wider variable after an operation rescues an overflow."** If an operation already overflowed in a narrow type before assignment, the information is lost. Widen operands before the operation.

**"Using a 64-bit type makes overflow impossible."** Sufficiently large values or enough multiplications/sums can still exceed 64 bits. Check against real data ranges.

**"Overflow is always a bug."** Some algorithms intentionally use modular or saturating arithmetic. What matters is choosing and documenting the semantics rather than letting unintended wraparound happen.

## 14. Connection to Computer System Foundations

Value ranges, sign extension, truncation, and overflow connect multiple layers of a system:

- **Binary representation:** bit patterns only have meaning when width and signed/unsigned interpretation are known.
- **Digital logic and ALU:** adder circuits produce sum bits, carry, and overflow flags according to hardware width.
- **ISA and CPU registers:** sign/zero extension instructions, addition, and status flags govern how data flows through the datapath.
- **Compiler and language:** integer promotion, conversion, and undefined/wrapping rules govern what results a program may rely on.
- **Memory and I/O:** sizes, offsets, and indices must be checked to avoid bad allocations or out-of-bounds accesses.
- **Networking and data formats:** length fields, counters, and serialized integers must agree on width, signedness, and byte order.
- **Security:** integer overflow in size or bounds calculations can lead to buffer overflows, check bypasses, and logic bugs.

When encountering an unexpected integer result, identify the source type, intermediate type, destination type, bit width, signedness, and language rules. Then check whether the operation needed extension, discarded bits, or could exceed the range. This analysis connects bit-level representation in hardware to actual program behavior.
