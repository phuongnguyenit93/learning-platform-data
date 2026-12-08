# Binary, Hexadecimal, and Base Conversion

Computers store and process data using distinguishable physical states, commonly modeled as two values: **0** and **1**. Therefore, the binary system is the foundation of data representation in computers. When reading memory addresses, instruction codes, file contents, or register values, humans often use hexadecimal to write long bit sequences concisely.

To convert between these representations, you must understand the general principle of positional number systems: each digit carries a weight depending on its position and the base. From this principle, you can convert between binary, decimal, and hexadecimal via multiplication, division, or bit grouping.

## 1. Positional Number Systems and Base

In a positional number system, a digit's value depends on both the digit itself and the position where it appears. The **base (or radix)** tells you how many times greater each position's weight is compared to the position immediately to its right.

With base `b`, valid digits range from `0` to `b - 1`. An integer with digits `d_n, d_(n-1), ..., d_1, d_0` is represented by the formula:

\[
N = d_n b^n + d_{n-1}b^{n-1} + \cdots + d_1b + d_0
\]

For example, the number `352` in decimal means:

\[
352_{10}=3\times 10^2+5\times 10^1+2\times 10^0
=300+50+2
\]

The number `1011` in binary means:

\[
1011_2=1\times 2^3+0\times 2^2+1\times 2^1+1\times 2^0
=8+0+2+1=11_{10}
\]

Common number systems in computer science:

| Number system | Base | Valid digits | Common notation |
| --- | ---: | --- | --- |
| Binary | 2 | `0`, `1` | `1011₂`, `0b1011` |
| Octal | 8 | `0` to `7` | `17₈`, `0o17` |
| Decimal | 10 | `0` to `9` | `352₁₀` |
| Hexadecimal | 16 | `0` to `9`, `A` to `F` | `2D₁₆`, `0x2D` |

Subscripts such as `1011₂` indicate the base. In source code, the prefixes `0b`, `0o`, and `0x` are commonly used to distinguish binary, octal, and hexadecimal. Exact conventions may vary across programming languages.

## 2. Binary: Bit Representation

The binary system has base 2, so each digit can only be `0` or `1`. A binary digit is called a **bit** (binary digit). Positions from right to left have weights (2^0, 2^1, 2^2, 2^3, \ldots).

For example, convert `110101₂` to decimal by summing the weights at positions where the bit is 1:

\[
\begin{aligned}
110101_2 &= 1\times 2^5+1\times 2^4+0\times 2^3\\
&\quad+1\times 2^2+0\times 2^1+1\times 2^0\\
&=32+16+0+4+0+1\\
&=53_{10}
\end{aligned}
\]

Commonly used powers of 2:

| Exponent | Value | Exponent | Value |
| ---: | ---: | ---: | ---: |
| `2^0` | 1 | `2^8` | 256 |
| `2^1` | 2 | `2^9` | 512 |
| `2^2` | 4 | `2^10` | 1,024 |
| `2^3` | 8 | `2^11` | 2,048 |
| `2^4` | 16 | `2^12` | 4,096 |
| `2^5` | 32 | `2^13` | 8,192 |
| `2^6` | 64 | `2^14` | 16,384 |
| `2^7` | 128 | `2^15` | 32,768 |

### Bit, Nibble, Byte, and Word

- **Bit:** a single binary digit, taking the value 0 or 1.
- **Nibble:** a group of 4 bits, representing 16 values from 0 to 15.
- **Byte:** typically 8 bits, representing 256 distinct bit patterns.
- **Word:** a unit of data with a natural width for a given architecture or processor; the width can be 16, 32, 64 bits, or another value depending on the platform.

Do not assume every word equals one byte or that all architectures share the same word width. When reading data, you must know the field width and the conventions of the format in use.

## 3. Hexadecimal: Concise Notation for Bit Groups

Hexadecimal has base 16. Because 16 digits are needed, in addition to `0` through `9`, this system uses six additional letters:

| Decimal | Hexadecimal | 4-bit Binary |
| ---: | :---: | :---: |
| 0 | `0` | `0000` |
| 1 | `1` | `0001` |
| 2 | `2` | `0010` |
| 3 | `3` | `0011` |
| 4 | `4` | `0100` |
| 5 | `5` | `0101` |
| 6 | `6` | `0110` |
| 7 | `7` | `0111` |
| 8 | `8` | `1000` |
| 9 | `9` | `1001` |
| 10 | `A` | `1010` |
| 11 | `B` | `1011` |
| 12 | `C` | `1100` |
| 13 | `D` | `1101` |
| 14 | `E` | `1110` |
| 15 | `F` | `1111` |

The letter `A` has value 10, `B` is 11, continuing up to `F` as 15. Uppercase and lowercase letters are generally accepted interchangeably; for example, `0xAF` and `0xaf` represent the same value.

Example:

\[
2D_{16}=2\times 16^1+13\times 16^0=32+13=45_{10}
\]

Hexadecimal is particularly useful because **one hex digit corresponds to exactly one 4-bit group**. Therefore, a byte can be written as two hex digits. The binary value `0010 1101` can be written concisely as `2D`.

## 4. Converting from Binary to Decimal

To convert an integer binary number to decimal, multiply each bit by its corresponding weight `2^i` and add the results.

For example, convert `101101₂`:

| Bit | Position from right (0-based) | Weight | Contribution |
| ---: | ---: | ---: | ---: |
| 1 | 5 | 32 | 32 |
| 0 | 4 | 16 | 0 |
| 1 | 3 | 8 | 8 |
| 1 | 2 | 4 | 4 |
| 0 | 1 | 2 | 0 |
| 1 | 0 | 1 | 1 |
| | | **Total** | **45** |

Thus:

\[
101101_2=45_{10}
\]

A quick check is to add the powers of 2 at positions where the bit is `1`. Bits equal to `0` contribute nothing to the sum.

## 5. Converting from Decimal to Binary

For non-negative integers, you can use **repeated division by 2**:

1. Divide the number to convert by 2.
2. Record the remainder (which can only be 0 or 1).
3. Divide the quotient by 2 repeatedly until the quotient becomes 0.
4. Read the remainders from bottom to top.

Example converting `45₁₀` to binary:

| Division | Quotient | Remainder |
| --- | ---: | ---: |
| 45 divided by 2 | 22 | 1 |
| 22 divided by 2 | 11 | 0 |
| 11 divided by 2 | 5 | 1 |
| 5 divided by 2 | 2 | 1 |
| 2 divided by 2 | 1 | 0 |
| 1 divided by 2 | 0 | 1 |

Reading the remainders from bottom to top gives `101101`, therefore:

\[
45_{10}=101101_2
\]

The reason you read in reverse is that the first remainder represents the least significant bit (`2^0`); subsequent remainders represent higher-weight positions.

## 6. Converting Between Binary and Hexadecimal

Because `16 = 2^4`, each hex digit matches exactly 4 bits. This is the most direct and least error-prone conversion between the two systems.

### From Binary to Hexadecimal

Group the bits into 4-bit chunks, starting from the right. If the leftmost group has fewer than 4 bits, pad with leading zeros to complete the group. Convert each group according to the hex table.

Example:

```text
Binary:          11010110
Grouped:         1101  0110
Convert groups:    D     6
Hexadecimal:     0xD6
```

If the number of bits is not divisible by 4, only add leading zeros to the integer part:

```text
Binary:          101101
Pad with zeros:  0010 1101
Grouped:         0010  1101
Convert groups:     2     D
Hexadecimal:     0x2D
```

Adding leading zeros does not change the integer value. However, when data has a fixed width, leading zeros can still carry meaning about formatting or field size.

### From Hexadecimal to Binary

Convert each hex digit into its exact 4 bits and concatenate the groups in order.

Example:

```text
Hexadecimal:    0x3A7
3       A       7
0011    1010    0111
Binary:         001110100111
```

Do not drop leading zeros inside individual groups during conversion. For example, the hex digit `3` must become `0011`, not `11`, if you want to preserve 4-bit boundaries and representation width.

## 7. Converting from Decimal to Hexadecimal and Back

### From Hexadecimal to Decimal

Apply the positional value formula using powers of 16. Example:

\[
3A7_{16}=3\times16^2+10\times16^1+7\times16^0
\]

\[
=768+160+7=935_{10}
\]

Replace letters with their corresponding numeric values before computing: `A` is 10, `B` is 11, …, `F` is 15.

### From Decimal to Hexadecimal

Repeatedly divide by 16 and record the remainders. Remainders from 0 to 9 stay as digits; remainders from 10 to 15 map to `A` through `F`. Read the remainders from bottom to top.

Example converting `935₁₀`:

| Division | Quotient | Remainder |
| --- | ---: | ---: |
| 935 divided by 16 | 58 | 7 |
| 58 divided by 16 | 3 | 10 (`A`) |
| 3 divided by 16 | 0 | 3 |

Reading from bottom to top yields `3A7`, so:

\[
935_{10}=3A7_{16}
\]

## 8. Representing Fractional Parts

Digits to the right of the radix point carry weights that are negative powers of the base. In binary, positions after the point have weights (2^{-1}, 2^{-2}, 2^{-3}, \ldots).

Example:

\[
101.101_2=1\times2^2+0\times2^1+1\times2^0
+1\times2^{-1}+0\times2^{-2}+1\times2^{-3}
\]

\[
=4+0+1+0.5+0+0.125=5.625_{10}
\]

### From Decimal Fraction to Binary

For a fractional part between 0 and 1, you can use **repeated multiplication by 2**:

1. Multiply the fractional part by 2.
2. Record the integer part of the result (0 or 1) as the next bit after the point.
3. Take the remaining fractional part and multiply it by 2.
4. Repeat until the fractional part reaches 0 or the desired precision is achieved.

Example converting `0.625₁₀`:

| Multiplication | Result | Extracted bit | Next fractional part |
| --- | ---: | ---: | ---: |
| 0.625 × 2 | 1.25 | 1 | 0.25 |
| 0.25 × 2 | 0.5 | 0 | 0.5 |
| 0.5 × 2 | 1.0 | 1 | 0 |

Reading the bits in the order obtained:

\[
0.625_{10}=0.101_2
\]

Not every terminating decimal fraction has a terminating binary representation. For instance, `0.1₁₀` has a repeating binary representation. Because computers use a finite number of bits, they must round when storing values that cannot be represented exactly; this is one source of floating-point error.

## 9. General Base Conversion

For any base `b`, the same principles apply:

- **From base `b` to decimal:** multiply each digit by the corresponding power of `b` and sum the products.
- **From decimal to base `b`:** repeatedly divide by `b`, record remainders, and read the remainders from bottom to top.
- **Between two bases without a convenient grouping relationship:** convert through an intermediate base, typically decimal.

For example, to convert `725₈` to binary, each octal digit corresponds to 3 bits because `8 = 2^3`:

```text
7       2       5
111     010     101

725₈ = 111010101₂
```

Similarly, hex and binary convert directly in 4-bit groups because `16 = 2^4`. This relationship is why hexadecimal is widely used when reading binary data.

## 10. Why Does Hexadecimal Appear So Often in Computing?

A long binary string is hard to read and easy to miscount. Hex compresses every 4 bits into a single character while maintaining a direct mapping to each group of bits.

For example, one byte can be written in three ways:

```text
Binary:       11111111
Hexadecimal:  FF
Decimal:      255
```

Common applications:

- **Memory addresses:** addresses are usually displayed in hex to make large-width values easier to read.
- **Data dumps:** hex editor tools display bytes in a file as pairs of hex digits.
- **Color codes:** several color formats represent red, green, and blue components as hex pairs, e.g., `#FF8000`.
- **Machine code and protocols:** bytes in instruction encodings, packets, or data structures are commonly written in hex.
- **Hardware registers:** technical documentation typically uses hex to describe register values and bit masks.

When reading a hex dump, pay attention to byte order (endianness). Hex shows the value of each byte, while the order of bytes in memory or on the wire depends on the format. For example, the same 32-bit number `0x12345678` can be stored as bytes `12 34 56 78` in big-endian or `78 56 34 12` in little-endian.

## 11. Representation Width, Leading Zeros, and Signed Numbers

A numeric value can be written with different numbers of bits while keeping the same value. For example, `101₂`, `0101₂`, and `00000101₂` all represent the unsigned integer 5. Leading zeros do not change an integer's value, but field width can matter when storing in memory, transmitting over a network, or decoding data structures.

You must also distinguish **how a value is written** from **how signed numbers are stored**. The bit sequence `11111111` can represent 255 if read as an 8-bit unsigned integer, but -1 if read in 8-bit two's complement. To interpret a bit sequence correctly, you must know the width and the data type or encoding convention applied.

In `n`-bit two's complement, signed values are interpreted over the range `-2^(n-1)` to `2^(n-1) - 1`. This is an essential convention when studying signed integer representation; base conversion itself only changes how a value is written and does not inherently decide signed vs. unsigned meaning.

## 12. Common Conversion Mistakes

- **Reading remainders in the wrong direction:** with repeated division, always read remainders from bottom to top, because the first remainder is the least significant digit.
- **Using invalid digits:** binary does not have the digit 2; octal does not have 8 or 9; hexadecimal has no letters beyond `F`.
- **Forgetting the values of A through F:** `A` is 10 and `F` is 15, not arbitrary symbols.
- **Grouping bits from the wrong side:** when converting binary to hex for integers, group 4 bits starting from the right; pad zeros only on the leftmost group if needed.
- **Dropping zeros inside a hex group:** each hex digit always corresponds to 4 bits. For example, `0x05` corresponds to `0000 0101`, not `101`, when preserving byte width.
- **Confusing value with width:** `F` and `0F` have the same numeric value, but represent 4-bit and 8-bit widths respectively.
- **Ignoring sign and data type:** you must know whether a bit sequence is read as an unsigned integer, two's complement number, character, or protocol bit field.

## 13. Self-Verification Process

When solving a conversion problem, clearly label the starting and ending bases, then verify independently:

1. **Check digits:** are all digits valid in the current base?
2. **Check weights:** are positions from right to left assigned (b^0, b^1, b^2, \ldots) properly?
3. **Check reading direction:** if using repeated division, were remainders read from bottom to top?
4. **Check bit grouping:** does each hex digit correspond to exactly 4 bits?
5. **Convert back:** convert the result back to the original base. If you get the original value, the calculation has an extra verification check.

For example, with the result `45₁₀ = 101101₂ = 2D₁₆`, you can check two equations:

\[
101101_2=32+8+4+1=45
\]

\[
2D_{16}=2\times16+13=45
\]

Two independent calculations yield the same result of 45.

## Key Takeaways

- Positional number systems determine value by summing digits multiplied by powers of the base.
- Binary uses two digits, 0 and 1; each bit has a weight that is a power of 2.
- Hexadecimal uses digits 0–9 and A–F; one hex digit corresponds to exactly 4 bits.
- Convert from decimal to another base using repeated division and reading remainders bottom-to-top; convert to decimal by summing positional weights.
- For fractional parts, repeated multiplication by the base can be used; some fractions require finite-bit approximation.
- When interpreting computer data, you must know the base, width, byte order, and data type to understand the meaning of the bit sequence.
