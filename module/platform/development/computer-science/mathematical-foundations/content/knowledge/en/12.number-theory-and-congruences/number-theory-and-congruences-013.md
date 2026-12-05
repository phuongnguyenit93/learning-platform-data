# Positional base representations and base conversion

Computers store and process data using number representation systems. Decimal is familiar to humans, while binary is directly tied to the two states of digital circuits. Octal and hexadecimal are commonly used to write groups of bits concisely. To read these representations accurately, one must understand place value, base, valid digits, and how to convert between systems.

This lesson presents the principle of representing numbers in base \(b\), how to convert an integer or rational number from one base to another, how to quickly convert between binary, octal, and hexadecimal, and the limitations when representing fractional parts in computers.

## 1. Bases and digits

A **base-\(b\) numeral system** uses \(b\) digit symbols, with values from 0 to \(b-1\). In a positional system, the value of a digit depends on the position in which it stands.

For an integer base \(b\ge2\), the valid digits are:

\[
0,1,2,\ldots,b-1
\]

A number written in base \(b\) is commonly denoted:

\[
(a_na_{n-1}\ldots a_1a_0)_b
\]

where each digit \(a_i\) satisfies \(0\le a_i<b\). The value of the number is:

\[
(a_na_{n-1}\ldots a_0)_b
=\sum_{i=0}^{n}a_i b^i
\]

The rightmost digit has weight \(b^0=1\); the next position has weight \(b^1\), then \(b^2\), and so on increasing to the left.

Example:

\[
(347)_{10}=3\cdot10^2+4\cdot10^1+7\cdot10^0
=300+40+7=347
\]

The subscript indicates the base. If no base is written, in ordinary contexts a number is usually understood to be written in decimal.

### Common bases

| Numeral system | Base | Digits used | Common usage |
|---|---:|---|---|
| Binary | 2 | 0, 1 | Representing bits and logic states |
| Octal | 8 | 0 to 7 | Concisely writing groups of 3 bits |
| Decimal | 10 | 0 to 9 | Everyday number notation |
| Hexadecimal | 16 | 0 to 9, A to F | Concisely writing groups of 4 bits |

In hexadecimal, the letters represent the next values:

| Symbol | Value | Symbol | Value |
|---|---:|---|---:|
| A | 10 | D | 13 |
| B | 11 | E | 14 |
| C | 12 | F | 15 |

For example, \((2D)_{16}\) is valid because \(D\) has value 13, which is less than base 16. The representation \((29)_{8}\) is invalid because the digit 9 does not belong to the digit set of octal.

## 2. Place value and fractional parts

A number with an integer part and a fractional part is represented using a radix point:

\[
(a_na_{n-1}\ldots a_0.a_{-1}a_{-2}\ldots)_b
\]

Its value is:

\[
\sum_{i=0}^{n}a_i b^i+
\sum_{j=1}^{\infty}a_{-j}b^{-j}
\]

The first position to the right of the radix point has weight \(b^{-1}\); the next position has weight \(b^{-2}\), etc.

Example:

\[
(101.101)_2
=1\cdot2^2+0\cdot2^1+1\cdot2^0
+1\cdot2^{-1}+0\cdot2^{-2}+1\cdot2^{-3}
\]

\[
=4+1+\frac12+\frac18=5.625
\]

In decimal, \((12.34)_{10}=1\cdot10+2+3/10+4/100=12.34\).

## 3. Converting a number from any base to decimal

To convert a number from base \(b\) to base 10, multiply each digit by its positional weight and sum the results.

### Example: binary to decimal

Convert:

\[
(1101011.101)_2
\]

Integer part:

\[
1\cdot2^6+1\cdot2^5+0\cdot2^4+1\cdot2^3
+0\cdot2^2+1\cdot2^1+1\cdot2^0
=107
\]

Fractional part:

\[
1\cdot2^{-1}+0\cdot2^{-2}+1\cdot2^{-3}
=\frac12+\frac18=0.625
\]

Thus:

\[
(1101011.101)_2=(107.625)_{10}
\]

### Example: hexadecimal to decimal

Convert \((2D.A)_{16}\):

\[
2\cdot16^1+13\cdot16^0+10\cdot16^{-1}
=32+13+\frac{10}{16}
=45.625
\]

Therefore:

\[
(2D.A)_{16}=(45.625)_{10}
\]

### Checking digits before computing

Before converting, verify that every digit is smaller than the base. If an invalid digit is encountered, the original representation is not a number in that system; one should not proceed to compute as if it were valid.

## 4. Converting a decimal integer to another base

To convert a non-negative integer \(N\) from base 10 to base \(b\), use successive division by \(b\):

1. Divide \(N\) by \(b\), recording the integer quotient and remainder.
2. Take the obtained quotient and continue dividing by \(b\).
3. Stop when the quotient equals 0.
4. Read the remainders in reverse order, from the last division back to the first division.

The remainders are the digits of the base-\(b\) representation, starting from the lowest place.

### Example: converting 45 to binary

| Division | Quotient | Remainder |
|---|---:|---:|
| \(45\div2\) | 22 | 1 |
| \(22\div2\) | 11 | 0 |
| \(11\div2\) | 5 | 1 |
| \(5\div2\) | 2 | 1 |
| \(2\div2\) | 1 | 0 |
| \(1\div2\) | 0 | 1 |

Read the remainders from bottom to top:

\[
(45)_{10}=(101101)_2
\]

Check:

\[
101101_2=32+8+4+1=45
\]

### Example: converting 45 to octal and hexadecimal

Divide by 8:

\[
45=8\cdot5+5
\]

so \((45)_{10}=(55)_8\).

Divide by 16:

\[
45=16\cdot2+13
\]

Since 13 is denoted by \(D\), we have:

\[
(45)_{10}=(2D)_{16}
\]

For a negative integer, one can convert the magnitude \(|N|\) first and then attach a minus sign in the mathematical representation. This describes the value of a signed number; it is not yet a fixed-width binary encoding rule for negative numbers such as two's complement.

## 5. Converting a decimal fractional part to another base

For a fractional part \(x\) satisfying \(0\le x<1\), we use successive multiplication by the base \(b\):

1. Multiply \(x\) by \(b\).
2. The integer part of the result is the next digit after the radix point.
3. Take the remaining fractional part and continue multiplying by \(b\).
4. Stop when the fractional part equals 0 or when the desired precision is reached.

The digits are read in the order they are generated, from left to right.

### Example: converting 0.625 to binary

| Multiplication | Integer part (digit) | Remaining fractional part |
|---|---:|---:|
| \(0.625\cdot2=1.25\) | 1 | 0.25 |
| \(0.25\cdot2=0.5\) | 0 | 0.5 |
| \(0.5\cdot2=1.0\) | 1 | 0 |

Read the digits in order:

\[
(0.625)_{10}=(0.101)_2
\]

Check:

\[
0.101_2=\frac12+\frac18=0.625
\]

### Example: converting decimal 0.1 to binary

For \(x=0.1\), successive multiplication does not reach a fractional part of 0 in finitely many steps. The first digits are:

\[
(0.1)_{10}=(0.0001100110011\ldots)_2
\]

This binary representation continues infinitely and is periodic. Therefore not every terminating fraction in decimal has a terminating representation in binary.

## 6. When does a fractional part have a terminating representation?

Consider a fraction in lowest terms:

\[
\frac{p}{q},\qquad \gcd(p,q)=1,\quad q>0
\]

This fraction has a terminating representation in base \(b\) if and only if there exists an integer \(k\ge0\) such that:

\[
q\mid b^k
\]

In other words, every prime factor of the denominator \(q\) must be a prime factor of the base \(b\).

Examples:

- \(\frac58\) has a terminating representation in binary because \(8=2^3\): \((0.101)_2\).
- \(\frac1{10}\) does not have a terminating representation in binary because the denominator 10 has factor 5, whereas base 2 only has prime factor 2.
- \(\frac1{10}\) has a terminating representation in decimal because \(10\mid10^1\).
- \(\frac1{12}\) does not have a terminating representation in base 10 because the reduced denominator has factor 3, which is not a prime factor of 10.

If the representation is non-terminating, we can keep as many digits as required and round. In that case, one must distinguish the exact value from the approximate value.

## 7. Quick conversion between binary, octal, and hexadecimal

Since:

\[
8=2^3,\qquad16=2^4
\]

each octal digit corresponds to exactly 3 bits, and each hexadecimal digit corresponds to exactly 4 bits. We can convert directly by grouping bits.

### Binary to octal

Group the bits into groups of 3:

- Integer part: group from the radix point toward the left.
- Fractional part: group from the radix point toward the right.
- If the outermost group lacks bits, pad with 0s on the outside to make 3 bits.

Example:

\[
(1101011.101)_2
\]

Group the integer part from right to left and pad with a leading 0:

\[
001\quad101\quad011
\]

The fractional part has the group:

\[
101
\]

Look up the 3-bit table:

| Binary | Octal | Binary | Octal |
|---|---:|---|---:|
| 000 | 0 | 100 | 4 |
| 001 | 1 | 101 | 5 |
| 010 | 2 | 110 | 6 |
| 011 | 3 | 111 | 7 |

Therefore:

\[
(1101011.101)_2=(153.5)_8
\]

### Binary to hexadecimal

Group bits into groups of 4 by the same rule:

\[
1101011.101_2
=0110\quad1011.1010_2
\]

In the integer part, pad with 0 on the left to form 4-bit groups. In the fractional part, pad with 0 on the right. We have:

- \(0110_2=6\).
- \(1011_2=B\).
- \(1010_2=A\).

Therefore:

\[
(1101011.101)_2=(6B.A)_{16}
\]

### Hexadecimal to binary

Replace each hexadecimal digit with exactly 4 bits:

\[
(2D.A)_{16}
=(0010\ 1101.1010)_2
\]

Unnecessary 0s at the beginning of the integer part or the end of the fractional part can be dropped if doing so does not change the value:

\[
(2D.A)_{16}=(101101.101)_2
\]

## 8. Negative and signed numbers in computers

Attaching a minus sign to a number in a numeral system is a way of writing a mathematical value, for example:

\[
(-13)_{10}=-(1101)_2
\]

However, computers usually store signed integers in a fixed number of bits. A common method is **two's complement**.

With \(n\) bits, two's complement representation has the value range:

\[
-2^{n-1}\le x\le2^{n-1}-1
\]

Example with 8 bits:

- \(13\) is represented as '00001101'.
- \(-13\) is represented by inverting the bits of '00001101' to '11110010', then adding 1, obtaining '11110011'.

Therefore, the bit string '11110011' can represent \(-13\) in an 8-bit two's complement signed integer type; if read as an unsigned integer, it has value 243. The meaning depends on the data type and bit-interpretation convention.

Do not confuse ordinary base conversion with signed integer encoding. Base conversion changes how a value is written; two's complement defines how a fixed-width bit pattern is interpreted.

## 9. Floating-point representation and error

Real numbers in computers are usually represented using binary floating point. A value is stored approximately in the form of a sign, significand, and exponent. Due to a finite number of bits, many real numbers cannot be represented exactly.

For example, decimal \(0.1\) has a repeating infinite binary representation. A finite floating-point format only stores a value close to 0.1. Therefore, directly comparing floating-point numbers after many operations may encounter rounding errors.

In programs:

- Use integer types when the problem requires exact integers.
- Use floating-point numbers when an appropriate range and approximate precision are needed.
- When comparing two floating-point numbers, one can compare their difference against an error threshold chosen for the problem.
- For currency or decimals requiring exactness in specified units, consider storing integers in the smallest unit or using a suitable decimal type.

## 10. Base conversion procedure

When converting a number between two bases, follow this sequence:

1. **Check the base:** the base must be an integer \(b\ge2\).
2. **Check the digits:** every digit must have a value smaller than the base.
3. **Separate integer and fractional parts:** process the two parts using their corresponding algorithms.
4. **If converting to decimal:** expand as a sum of digits multiplied by powers of the base.
5. **If converting an integer part from decimal:** divide successively by the base and read remainders in reverse order.
6. **If converting a fractional part from decimal:** multiply successively by the base and take integer parts in order.
7. **If using bit grouping:** group 3 bits for octal or 4 bits for hexadecimal.
8. **Double-check:** convert back to the original value or recompute the weighted sum to confirm.

For large numbers, when implementing conversion algorithms, pay attention to the risk of overflow during multiplication and addition. One can use arbitrary-length integers or process digit strings directly if the value exceeds the range of ordinary integer types.

## 11. Common mistakes

- **Using invalid digits:** for example, digit 2 in binary or digit 9 in octal.
- **Reading remainders in the wrong order:** when converting an integer part by successive division, remainders must be read from the last step back to the first.
- **Reading fractional digits in the wrong order:** when converting a fractional part by successive multiplication, read the integer parts in the exact order generated.
- **Confusing weights to the right of the radix point:** the positions have weights \(b^{-1},b^{-2},\ldots\) respectively.
- **Grouping bits from the wrong side:** group the integer part from right to left; group the fractional part from left to right.
- **Padding 0s on the wrong side:** pad 0s on the left for the integer part, and on the right for the fractional part.
- **Assuming every decimal fraction terminates in binary:** only reduced denominators whose prime factors belong to base 2 have terminating binary representations.
- **Confusing negative numbers with two's complement:** a minus sign in number notation and signed integer encoding are two different concepts.
- **Ignoring floating-point error:** a finite representation may only be an approximate value of the original real number.

## 12. Self-check

**Exercise 1.** Convert \((101101)_2\) to decimal.

\[
1\cdot2^5+0\cdot2^4+1\cdot2^3+1\cdot2^2
+0\cdot2^1+1\cdot2^0
=32+8+4+1=45
\]

**Exercise 2.** Convert \((156)_8\) to decimal.

\[
1\cdot8^2+5\cdot8+6=64+40+6=110
\]

**Exercise 3.** Convert \(45_{10}\) to hexadecimal.

\[
45=16\cdot2+13
\]

Since \(13=D\), the result is \((2D)_{16}\).

**Exercise 4.** Convert \(13.625_{10}\) to binary.

Integer part \(13=8+4+1=(1101)_2\). For the fractional part:

\[
0.625\cdot2=1.25,\quad
0.25\cdot2=0.5,\quad
0.5\cdot2=1.0
\]

The fractional part is \((.101)_2\). Thus:

\[
(13.625)_{10}=(1101.101)_2
\]

**Exercise 5.** Why does \(0.1_{10}\) not have a terminating binary representation?

Because \(0.1=1/10\) is a fraction in lowest terms whose denominator 10 contains the prime factor 5, whereas powers of base 2 only have prime factor 2. There does not exist \(k\) such that \(10\mid2^k\).

**Exercise 6.** Convert \((6B.A)_{16}\) to binary.

Replace each digit with 4 bits:

\[
6=0110,\quad B=1011,\quad A=1010
\]

Therefore:

\[
(6B.A)_{16}=(01101011.1010)_2
=(1101011.101)_2
\]

Positional base representation is a way of writing a value using digits weighted by powers of the base. Understanding positional rules and conversion algorithms allows reading and checking binary, octal, decimal, and hexadecimal numbers, while recognizing the limitations of fractional and signed representations in computers.
