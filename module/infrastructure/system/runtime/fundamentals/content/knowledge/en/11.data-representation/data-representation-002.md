# Signed, Unsigned Integers and Value Representation

## 1. A Bit Sequence Can Carry Different Values

Computers store and process information as bits. However, **a bit sequence does not declare on its own whether it is a positive integer, a negative integer, or another kind of data**. Its meaning depends on how the system interprets the bit sequence, the specified width, and the contract between the components exchanging the data.

For example, the exact same 8-bit pattern:

~~~text
1111 0110
~~~

can be interpreted as:

- The **unsigned** integer 246.
- The **signed two's complement** integer -10.
- A bitmask, status code, or eight independent flags.

There is no contradiction here. The bits are identical; the interpretation differs.

In the **RUNTIME_FUNDAMENTALS** module, runtime refers to the mechanisms and services supporting the execution of **programs and software in general**, independent of a specific programming language. This lesson explains how integers are represented at the bit level, how value ranges are determined, and the consequences during conversion or computation. Specific rules regarding numeric types, overflow, and casting may differ across languages, runtimes, processors, and data formats.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish an integer's numeric value from the bit pattern used to store it.
2. Calculate the value ranges of unsigned integers and signed two's complement integers.
3. Explain how negative numbers are represented using two's complement.
4. Distinguish sign extension, zero extension, narrowing width, and value conversion.
5. Recognize integer overflow, bit shifts, and the impact of byte order when exchanging data.

## 2. Bit Width and Bit Patterns

The **width** of an integer is the number of bits dedicated to representing it in a given context. An 8-bit integer has 8 bit positions; a 16-bit integer has 16 bit positions.

Each bit has two states: 0 or 1. With n bits, there are in total:

\[
2^n
\]

distinct bit patterns.

Example with 4 bits:

| Bit pattern | Binary value when read as unsigned |
| --- | ---: |
| 0000 | 0 |
| 0001 | 1 |
| 0010 | 2 |
| 0111 | 7 |
| 1000 | 8 |
| 1111 | 15 |

If the same 4 bits are read under a signed representation, the corresponding values may differ. Therefore, when stating that a memory region holds "value 15", you need to know:

- What is the logical width in bits?
- What is the specific bit pattern?
- Is an unsigned or signed convention being used?
- Are there rules on byte order, alignment, or exchange format?

### 2.1. The Highest Bit Is Not Automatically a Sign Bit

In unsigned integer representation, every bit contributes to the value with a power-of-2 weight. In two's complement representation, the highest bit plays a special role in computing the signed value.

You should not see a leading 1 bit and immediately conclude the number is negative. That conclusion is valid only when you know the data is being interpreted under an appropriate signed convention.

### 2.2. Storage Width Differs from Mathematical Magnitude

In mathematics, integers can be arbitrarily large or small. In hardware and many data formats, integers are stored using a finite number of bits. A fixed n-bit representation can only distinguish \(2^n\) bit patterns.

Some runtimes also support **arbitrary-precision integers** (*bignum*). In that case, storage can grow according to the magnitude of the value instead of being capped at a fixed width. Even so, when writing data to a file, sending it over a network, or interacting with a binary interface, the system still needs a format with rules on width and range.

## 3. Unsigned Integers

For an n-bit unsigned integer, each bit contributes according to a power-of-2 weight. The rightmost bit has weight \(2^0\), the next bit \(2^1\), and the leftmost bit \(2^{n-1}\).

The value of a bit pattern can be written as:

\[
v = \sum_{i=0}^{n-1} b_i 2^i
\]

where \(b_i\) is the bit at position i, taking the value 0 or 1.

Since all bits are non-negative, the representable range is:

\[
0 \leq v \leq 2^n - 1
\]

### 3.1. 8-Bit Unsigned Example

Consider the pattern:

~~~text
1111 0110
~~~

Unsigned value:

\[
128 + 64 + 32 + 16 + 4 + 2 = 246
\]

Thus, this 8-bit pattern represents 246 when interpreted as an unsigned integer.

### 3.2. Value Ranges by Width

| Width | Number of bit patterns | Unsigned integer range |
| ---: | ---: | ---: |
| 4 bits | 16 | 0 to 15 |
| 8 bits | 256 | 0 to 255 |
| 16 bits | 65,536 | 0 to 65,535 |
| 32 bits | \(2^{32}\) | 0 to 4,294,967,295 |
| 64 bits | \(2^{64}\) | 0 to \(2^{64}-1\) |

When choosing a width, you must consider the maximum value that can occur. For example, an 8-bit unsigned field cannot store the number 300 while preserving its value; a larger width or a multi-byte encoding is needed.

## 4. Signed Integers: Why Is a Representation Convention Needed?

Signed integers need to represent both negative and non-negative values. With the same n bits, systems can use different conventions to map bit patterns to numbers.

Several conventions that have been used or may be encountered in different contexts:

- **Sign-magnitude:** one bit indicates the sign, and the remaining bits represent the magnitude.
- **One's complement:** negative numbers are formed by inverting every bit of the corresponding positive number's representation.
- **Two's complement:** negative numbers are formed by inverting all bits and adding 1 within a fixed width.

In almost all modern CPUs and signed integer formats, **two's complement is the prevailing convention**. This lesson uses two's complement as the primary model while introducing the other conventions to avoid treating bit interpretation as inherently fixed or unique.

### 4.1. Sign-Magnitude

With n bits, one bit is reserved for the sign and the remaining n-1 bits represent the magnitude. Under the common convention, sign bit 0 means positive or non-negative, and sign bit 1 means negative.

With 8 bits:

~~~text
0000 0101  = +5
1000 0101  = -5
~~~

This representation has two patterns for zero:

~~~text
0000 0000  = +0
1000 0000  = -0
~~~

Having two zeros complicates comparison and arithmetic, so this representation is not a common choice for signed integers in modern CPUs.

### 4.2. One's Complement

In one's complement representation, the pattern for a negative number is formed by inverting each bit of the positive number with the same magnitude.

8-bit example:

~~~text
 +5: 0000 0101
 -5: 1111 1010
~~~

One's complement also has two patterns for zero:

~~~text
 +0: 0000 0000
 -0: 1111 1111
~~~

This is one reason why one's complement is less common than two's complement in general-purpose signed integer systems.

## 5. Two's Complement Representation

In n-bit two's complement representation, bits can be interpreted by weights:

- Bits from position 0 to n-2 have positive weights \(2^i\).
- The highest bit has negative weight \(-2^{n-1}\).

Therefore:

\[
v = -b_{n-1}2^{n-1} + \sum_{i=0}^{n-2} b_i2^i
\]

Two's complement has exactly one pattern for zero and produces a slightly asymmetric value range: there is one more negative value than positive values.

### 5.1. Range of Two's Complement Integers

With n bits:

\[
-2^{n-1} \leq v \leq 2^{n-1}-1
\]

Examples:

| Width | Signed two's complement range |
| ---: | ---: |
| 4 bits | -8 to 7 |
| 8 bits | -128 to 127 |
| 16 bits | -32,768 to 32,767 |
| 32 bits | -2,147,483,648 to 2,147,483,647 |
| 64 bits | \(-2^{63}\) to \(2^{63}-1\) |

With 8 bits, there are 256 bit patterns. Half represent values from 0 to 127; the other half represent values from -128 to -1.

### 5.2. Reading a Two's Complement Bit Pattern

Consider the 8-bit pattern:

~~~text
1111 0110
~~~

The highest bit is 1, so when read in two's complement, the value is:

\[
-128 + 64 + 32 + 16 + 4 + 2 = -10
\]

Thus:

| Interpretation | Value |
| --- | ---: |
| 8-bit unsigned | 246 |
| 8-bit signed two's complement | -10 |

The bit pattern does not change. It is the signed or unsigned convention that changes the result.

## 6. Negating via Two's Complement

To form the two's complement representation of a negative number, you can:

1. Write the binary representation of the magnitude in exactly n bits.
2. Invert all bits (0 becomes 1, 1 becomes 0).
3. Add 1, keeping the result within n-bit width.

Example creating -10 in 8 bits:

~~~text
 +10: 0000 1010
Invert: 1111 0101
+  1: 1111 0110
 -10: 1111 0110
~~~

If we add the patterns of +10 and -10 within 8-bit width:

~~~text
  0000 1010
+ 1111 0110
------------
1 0000 0000
~~~

The ninth bit is discarded from the 8-bit result, leaving:

~~~text
0000 0000
~~~

That is the pattern representing 0.

### 6.1. Why Is Two's Complement Convenient?

Two's complement allows hardware to use the exact same binary adder circuit to handle both signed and unsigned addition at the bit level. The difference lies mainly in how the result is interpreted and how overflow conditions are detected.

Additionally, two's complement has only one representation of zero, which is convenient for comparisons and arithmetic operations. That is why it became the standard choice in modern computers.

### 6.2. The Minimum Negative Value Has a Magnitude Unrepresentable as Positive in the Same Width

In 8-bit two's complement, the range is -128 to 127. The value -128 exists, but +128 cannot be represented within the same width.

Therefore, if you take the absolute value of the most negative number, the mathematical result falls outside the representable range. How this is handled depends on the system's arithmetic contract: it may signal overflow, return an error, keep the bit pattern via wrap rules, or follow another defined behavior.

## 7. Interpreting Values from Bit Patterns: Do Not Confuse Numbers with Data Types

A bit pattern can be read in multiple ways. For example:

~~~text
8-bit pattern: 1111 1111

Unsigned:                255
Signed two's complement:  -1
Bitmask:                 all 8 flags enabled
~~~

When reading data from a file, shared memory, or network, the receiver must know the **field format**. If the sender writes the number 255 as an unsigned byte but the receiver interprets it as a signed two's complement number, the receiver reads -1. Not a single byte was altered; the two sides simply did not agree on the contract.

An integer representation contract must specify at least:

- Field width (8, 16, 32, 64 bits, or variable length).
- Signed or unsigned, and if signed, which convention.
- Byte order for multi-byte fields.
- Encoding rules and format version.
- How out-of-range values, missing data, or invalid fields are handled.

## 8. Widening Bit Width: Sign Extension and Zero Extension

When converting a bit pattern to a larger width, you must choose an extension method matching the value's meaning.

- **Zero extension:** pads 0 bits on the left. Typically used to preserve unsigned values.
- **Sign extension:** replicates the sign bit on the left. Typically used to preserve signed two's complement integer values.

### 8.1. Example with the Same 8-Bit Pattern

Pattern:

~~~text
1111 0110
~~~

If interpreted as unsigned 246 and widened to 16 bits:

~~~text
0000 0000 1111 0110
~~~

The value remains 246.

If interpreted as two's complement -10 and widened to 16 bits:

~~~text
1111 1111 1111 0110
~~~

The value remains -10.

| Extension method | 16-bit pattern | Corresponding interpretation |
| --- | --- | ---: |
| Zero extension | 0000 0000 1111 0110 | 246 unsigned |
| Sign extension | 1111 1111 1111 0110 | -10 two's complement |

Using the wrong extension type can significantly alter the value. Therefore, you must know whether the data is treated as signed or unsigned before extending.

## 9. Narrowing Width and Converting Between Signed/Unsigned

When converting from a larger width to a smaller width, some high-order bits may be discarded. If the value does not fit in the new width's range, the result depends on the system's conversion rules.

Two ideas must be distinguished:

- **Reinterpreting a bit pattern:** keeping the bits unchanged while reading them under a different convention.
- **Converting a numeric value:** attempting to represent the same mathematical value in the target type; if impossible, the system applies defined rules.

### 9.1. Same Pattern, Different Interpretation

~~~text
8-bit pattern: 1111 0110

Unsigned:                246
Signed two's complement: -10
~~~

This is a change of interpretation, requiring no change to the bits.

### 9.2. Narrowing Can Lose Information

For example, take 16 bits:

~~~text
0000 0001 1111 0110
~~~

and keep only the low 8 bits:

~~~text
1111 0110
~~~

The original value is 502 if read as 16-bit unsigned. The resulting 8-bit pattern is 246 if read as unsigned, or -10 if read as two's complement. Neither interpretation preserves the value 502.

Therefore, before narrowing, check whether the value lies within the target range, unless the format contract intentionally asks for the low bits.

### 9.3. Signed and Unsigned Conversions

A system can define conversions in multiple ways: preserving bit patterns, preserving mathematical values when possible, reporting errors if out of range, or applying custom rules. You cannot assume all languages and runtimes handle them identically.

When designing interfaces between components, specify clearly:

- Source type and target type.
- Whether range checks occur before conversion.
- Whether negative values are allowed to convert to unsigned.
- Whether values exceeding the target range produce errors, saturate, or truncate bits.

## 10. Integer Overflow

**Overflow** occurs when a mathematical result cannot be represented within the value range of the type or width in use.

With n-bit unsigned integers, modulo-\(2^n\) addition wraps back to 0 past the maximum value. However, not every API or language automatically specifies wraparound semantics for all operations.

With signed two's complement integers, mathematical results can also fall outside the range:

\[
-2^{n-1} \ldots 2^{n-1}-1
\]

Overflow handling can take forms such as:

- **Wraparound:** the result wraps modulo the bit width.
- **Trap/exception:** raises an error or triggers special handling.
- **Checked arithmetic:** the operation also returns a success/failure status.
- **Saturating arithmetic:** the result is clamped at the minimum or maximum value.
- **Environment-specific rules:** e.g., some language-level operations are not allowed to rely on signed overflow.

### 10.1. 8-Bit Unsigned Overflow Example

The maximum value is 255. Performing 255 + 1 modulo 256:

~~~text
  1111 1111   (255)
+ 0000 0001   (1)
------------
1 0000 0000
~~~

Keeping the low 8 bits yields `0000 0000`, which is 0.

### 10.2. 8-Bit Two's Complement Signed Overflow Example

The maximum value is 127. Adding 127 + 1:

~~~text
  0111 1111   (127)
+ 0000 0001   (1)
------------
  1000 0000
~~~

The pattern `1000 0000` is interpreted as -128 in two's complement. The mathematical result 128 lies outside the range -128 to 127, so this is signed overflow if the operation is required to preserve signed integer semantics.

### 10.3. Carry and Signed Overflow Are Not the Same

**Carry** usually describes the carry-out bit beyond the width in unsigned addition. **Signed overflow** describes a signed result falling outside the representable range.

The two concepts are not identical:

- Adding two unsigned numbers can produce a carry without implying signed overflow.
- Adding two signed numbers of the same sign can overflow even when the final carry bit does not reflect it directly.

For two's complement addition, one rule for detecting signed overflow is: two operands have the same sign, yet the result has the opposite sign. This is a way of interpreting the result state, not a substitute for the exact rules of every instruction set.

### 10.4. Overflow Can Cause Logic Bugs

For example, a program computes a buffer size via:

~~~text
byteCount = itemCount * bytesPerItem
allocate(byteCount)
~~~

If the multiplication overflows and produces a smaller size than intended, the program may under-allocate memory and subsequently write out of bounds. Therefore, always check value ranges before multiplications/additions used to calculate sizes, offsets, element counts, or durations.

## 11. Bit Shifts and Signed Interpretation

Bit shift operations shift bits left or right by a number of positions. They are commonly used in bitmasking, encoding, decoding, and low-level arithmetic.

### 11.1. Left Shift

Shifting left by k bits typically pushes bits toward the left and feeds 0s in from the right. For a fixed width, bits shifted past the left boundary may be discarded depending on operation rules.

~~~text
8-bit:
0000 0101   (5)
left shift 1
0000 1010   (10)
~~~

In this example, the result equals 5 multiplied by 2. However, if high bits are discarded or the result falls outside the signed range, you should not assume left shifting is always equivalent to mathematical multiplication by a power of 2.

### 11.2. Logical Right Shift and Arithmetic Right Shift

Two common types of right shift:

- **Logical right shift:** shifts 0s into the vacated bits on the left.
- **Arithmetic right shift:** replicates the sign bit on the left under the common convention for signed two's complement numbers.

Example with 8-bit pattern `1111 0110`:

~~~text
Logical shift right 1:
0111 1011

Arithmetic shift right 1:
1111 1011
~~~

If initially read as two's complement -10, the arithmetic right shift gives a result typically corresponding to -5 under rounding toward negative infinity in this example. Logical shift produces a different pattern, read as 123 unsigned or +123 two's complement.

Arithmetic right shift rules and handling of invalid shift counts can vary by instruction set, runtime, or language. Check the contract of the specific environment.

### 11.3. Bit Shifting Does Not Replace Range Checks

Left shifting can discard high-order bits. Right shifting can discard low-order information. If the data carries arithmetic meaning, verify range and rounding rules. If the data is a bit field, understand the position and meaning of each bit.

## 12. Byte Order (Endianness) and Multi-Byte Storage

Integers wider than 8 bits typically occupy multiple bytes. **Endianness** describes the order in which the bytes of a multi-byte value are arranged in memory or a data format.

Two common conventions:

- **Little-endian:** the least significant byte is placed first at the lower address.
- **Big-endian:** the most significant byte is placed first at the lower address.

Example with 16-bit value `0x012C`:

| Convention | Byte order in memory/stream |
| --- | --- |
| Little-endian | 2C 01 |
| Big-endian | 01 2C |

Endianness **does not determine whether a number is signed or unsigned**. It only specifies byte order; after assembling the bytes into a bit pattern, the receiver still needs to know the width and interpretation rules.

A network protocol or file format typically specifies a concrete byte order so that different machines exchange data consistently. You should not dump an in-memory integer structure directly from one machine and assume another machine shares the same endianness, type sizes, and alignment.

## 13. Integer Representation in Files and Inter-Component Communication

When an integer crosses a boundary between processes, devices, files, or networks, it becomes part of a **data contract**. Both sides must agree on:

| Property | Question |
| --- | --- |
| Width | Does the field occupy 1, 2, 4, 8 bytes, or variable length? |
| Signedness | Is the value read as signed or unsigned? |
| Signed convention | If signed, does it use two's complement or another rule? |
| Byte order | Low byte first or high byte first? |
| Encoding | Fixed binary, varint, decimal text, or another format? |
| Range | What are the minimum/maximum valid values? |
| Versioning | Do rules change across protocol versions? |
| Errors | How are missing, mis-sized, or out-of-range fields handled? |

### 13.1. Variable-Length Integers

Some formats use **varint** or variable-length encodings to save bytes for small values. In those cases, field length is not fixed and reading is not simply taking 4 or 8 bytes.

Some encodings use a continuation bit to signal whether another byte follows; some use transforms like ZigZag to map small signed numbers, both negative and positive, to small unsigned numbers before encoding. These are rules of the format, not inherent properties of signed integers.

When reading a varint, you must limit the byte count, check for overflow during assembly, and reject representations exceeding the width allowed by the format.

### 13.2. Text Values and Binary Values

The number 246 can be transmitted as the character text `"246"`, as a single byte `0xF6`, or as two bytes under a specific convention. These representations are not interchangeable without decoding rules.

Decimal text is readable and largely independent of byte order, but requires rules on encoding, signs, delimiters, and length limits. Binary representation is more compact in many cases, yet requires specifying exact width, signedness, and byte order.

## 14. Choosing the Right Representation

Selecting an integer representation should start from the value range and usage pattern:

| Need | Commonly suitable choice | What to verify |
| --- | --- | --- |
| Non-negative counters, item counts | Unsigned integer or counting type with suitable range | Maximum value, subtraction, and handling below 0. |
| Temperatures that can be negative | Signed integer or signed fixed-point | Units, resolution, extreme range. |
| Bit codes/status flags | Bitmask with defined width | Meaning of each bit and manipulation rules. |
| Monetary values in smallest unit | Integer of sufficiently large width | Transaction limits, multiplication, running totals, and overflow. |
| Sizes or offsets | Type with range wide enough for platform | Overflow on addition/multiplication, conversions across widths. |
| Exchange protocols | Field with specified width and byte order | Independence from sender's memory layout. |
| Integers beyond fixed range | Bignum or variable-length format | Memory cost, performance, and input limits. |

You should not choose a type merely because "the current machine has enough bits". Consider the maximum value that could occur, growth over time, external input, and long-term compatibility requirements.

## 15. Common Mistakes When Handling Integers

1. **Reading with the wrong signedness:** the same byte `0xFF` is meant as 255 by the sender, but read as -1 by the receiver.
2. **Wrong extension:** zero-extending a negative number changes its value; sign-extending an unsigned number whose high bit is 1 also corrupts the value.
3. **Unchecked narrowing:** dropping high bits alters the value or causes wraparound.
4. **Confusing carry with signed overflow:** checking the wrong flag can miss out-of-range results.
5. **Assuming operations always wrap:** a runtime may trap, perform checks, or have other rules.
6. **Taking the absolute value of the minimum value:** the positive result may not be representable in the same width.
7. **Shifting by an invalid bit count:** behavior may be undefined, masked, or platform-specific.
8. **Confusing endianness with signedness:** byte order and sign interpretation are two independent issues.
9. **Using internal type sizes as file formats:** widths and layouts can differ across platforms.
10. **Not validating external data:** huge values or malformed length encodings can cause overflow, over-allocation, or processing errors.

## 16. Knowledge Self-Check

### Scenario A: Same bit pattern

What is the value of the 8-bit pattern `1111 1111`?

**Hint:** 255 if unsigned; -1 if interpreted in two's complement. You must know the convention before concluding.

### Scenario B: Signed integer range

A field uses an 8-bit two's complement integer. What are the maximum and minimum values?

**Hint:** -128 to 127. The range has one more negative value than positive values.

### Scenario C: Widening width

The 8-bit pattern `1111 0110` is interpreted as two's complement -10. When widening to 16 bits to preserve the value, which method should be used?

**Hint:** sign extension, producing the pattern `1111 1111 1111 0110`.

### Scenario D: Overflow

For an 8-bit signed two's complement integer, `127 + 1` produces the pattern `1000 0000`. Why is this signed overflow?

**Hint:** the mathematical result 128 lies outside the range -128 to 127. The resulting bit pattern is interpreted as -128.

### Scenario E: Byte order

The 16-bit value `0x012C` is stored in little-endian as which two bytes?

**Hint:** `2C 01`. Endianness defines byte order, not signedness.

### Scenario F: Conversion

A 16-bit unsigned field contains 502. If only the low 8 bits are kept, the resulting pattern is `1111 0110`. Is the original value preserved?

**Hint:** no. 502 cannot be represented in 8 bits. The resulting pattern is 246 if unsigned, or -10 if read as two's complement.

## 17. Core Takeaways

**Signed and unsigned integers are not two different sets of bits; they are different interpretations of a bit pattern under a defined contract.**

- For n unsigned bits, the value range is 0 to \(2^n-1\).
- For n signed two's complement bits, the value range is \(-2^{n-1}\) to \(2^{n-1}-1\).
- Two's complement negates a number by inverting bits and adding 1 within a fixed width.
- Sign extension and zero extension serve different interpretations.
- Narrowing, conversions, and arithmetic operations can lose information or overflow the range.
- Carry, signed overflow, bit shifts, and endianness are distinct concepts that must be separated.
- When exchanging data, specify width, signedness, byte order, encoding, and valid range.

Understanding integer representation properly prevents bugs in arithmetic, memory allocation, binary communication, and data processing. This is foundational knowledge of **data representation in the runtime of programs and software in general**, independent of any specific programming language.
