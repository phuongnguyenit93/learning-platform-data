# Binary, Hexadecimal, and Conversions Between Bases

> **Chapter:** Information and Representation  
> **Course:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting how programs run on operating systems, networks, databases, and real-world problems.

When opening a file in a hex viewer, you might see the sequence **4D 5A 90 00**. When reading networking documentation, you encounter **11000000** or **0xC0**. Both notations can refer to the exact same value: **192** in decimal. The difference lies in **the base used for representation**, not necessarily in the amount of information represented.

Computers store and process state using bits. Binary helps us understand bit structure; hexadecimal shortens long bit strings into readable notation; decimal helps humans interpret familiar values. Knowing how to convert between them is foundational for reading data, analyzing algorithms, performing bitwise operations, and inspecting memory, network packets, and file formats.

After this lesson, you will be able to:

1. Explain base, digits, place value, and the difference between **numeric value** and **numeric notation**.
2. Convert accurately between binary (base 2), decimal (base 10), and hexadecimal (base 16).
3. Convert directly between binary and hexadecimal by grouping **4 bits**.
4. Represent integer parts, finite fractional parts, and identify fractions without a finite binary representation.
5. Distinguish unsigned numbers, signed two's complement numbers, bit width, overflow, and byte order.
6. Apply this knowledge to read color codes, text bytes, network addresses, status flags, and values in programs.

## 1. What Is a Base? One Value, Many Notations

**Base** (or *radix*) is the number of distinct digit symbols used in a positional numeral system. In base **b**, valid digits range from **0** to **b − 1**. Each position carries a weight equal to a power of **b**.

| Numeral System | Base | Digit Symbols | Example Representing Ten |
|---|---:|---|---|
| Binary | 2 | 0, 1 | **1010₂** |
| Octal | 8 | 0–7 | **12₈** |
| Decimal | 10 | 0–9 | **10₁₀** |
| Hexadecimal | 16 | 0–9, A, B, C, D, E, F | **A₁₆** |

Without special indication, we ordinarily interpret **10** in regular text as **10₁₀**. However:

- **10₂ = 2₁₀**.
- **10₁₀ = 10₁₀**.
- **10₁₆ = 16₁₀**.

Identical symbol strings do not necessarily denote the same number. Therefore, in lessons and technical documentation, explicitly state the base whenever ambiguity might arise.

### 1.1. Positional Value Formula

For an integer with digits \(d_k d_{k-1}\dots d_1 d_0\) in base \(b\):

\[
(d_k d_{k-1}\dots d_0)_b
=\sum_{i=0}^{k}d_i b^i,
\qquad 0\leq d_i < b.
\]

Positions are counted **from right to left, starting at 0**. A familiar decimal example:

\[
472_{10}=4\times10^2+7\times10^1+2\times10^0.
\]

In binary, simply replace base 10 with base 2:

\[
101101_2=1\times2^5+0\times2^4+1\times2^3+
1\times2^2+0\times2^1+1\times2^0=45_{10}.
\]

In hexadecimal, digit **A** has value 10, **B** is 11, …, **F** is 15. For example:

\[
2D_{16}=2\times16^1+13\times16^0=45_{10}.
\]

Therefore:

\[
\boxed{45_{10}=101101_2=2D_{16}}
\]

These are **three representations of the same integer**; when converting bases, we change the **notation**, not the **value**.

### 1.2. Common Notations in Programming

| Notation | Meaning | Example for 45 |
|---|---|---|
| Base subscript in mathematics | Write base as a subscript | **101101₂**, **2D₁₆** |
| Prefix **0b** | Binary literal in many languages, including Python | **0b101101** |
| Prefix **0x** | Hexadecimal literal in many languages | **0x2D** |
| No prefix | Ordinarily decimal in Python | **45** |

These prefixes are **syntactic conventions** when humans write source code; they are not extra bits stored inside the numeric value. Other languages or formats may use different notations, so follow the exact specification in use.

## 2. Binary System: Understanding the Value of Each Bit

A **bit** (*binary digit*) takes only 0 or 1. An 8-bit sequence is commonly called **one byte** in modern computer systems. When writing a byte in standard order, the leftmost bit has the highest weight (**MSB**, *most significant bit*), and the rightmost bit has the lowest weight (**LSB**, *least significant bit*).

Example byte **00101101₂**:

| Bit position (from right) | 7 | 6 | 5 | 4 | 3 | 2 | 1 | 0 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Weight | 128 | 64 | 32 | 16 | 8 | 4 | 2 | 1 |
| Bit value | 0 | 0 | 1 | 0 | 1 | 1 | 0 | 1 |

The sum of weights where the bit is 1 is **32 + 8 + 4 + 1 = 45**.

One byte holds \(2^8=256\) distinct **bit patterns**. When interpreted as an **unsigned** integer, these bit patterns represent values from **0 to 255**. If a signed convention is used, the same eight bits can carry a different value; we will clarify this in Section 7.

### 2.1. Powers of 2 Worth Remembering

| Power | Decimal value | Usage |
|---|---:|---|
| \(2^0\) | 1 | Bit 0 |
| \(2^1\) | 2 | Bit 1 |
| \(2^2\) | 4 | Bit 2 |
| \(2^3\) | 8 | Bit 3 |
| \(2^4\) | 16 | One hex digit corresponds to 4 bits |
| \(2^5\) | 32 | Bit 5 |
| \(2^6\) | 64 | Bit 6 |
| \(2^7\) | 128 | Bit 7 in one byte |
| \(2^8\) | 256 | Number of possible bit patterns in 1 byte |
| \(2^{10}\) | 1,024 | Basis of binary units like KiB |
| \(2^{16}\) | 65,536 | Number of bit patterns in 16 bits |

Bit width matters because it **limits how many values** can be encoded. With **n unsigned bits**, the value range is \(0\) to \(2^n-1\). A program's specification must state what n is in order to understand overflow or bit-level manipulation.

## 3. Hexadecimal: Why Do 4 Bits Become 1 Hex Digit?

Because \(16=2^4\), each hex digit represents **exactly one group of 4 bits** (a *nibble*). Two hex digits represent **8 bits**, i.e., **one byte**. This correspondence makes hex well suited for reading memory addresses, bytes in memory, network data, and color codes.

| Decimal | 4-bit Binary | Hex | Decimal | 4-bit Binary | Hex |
|---:|:---:|:---:|---:|:---:|:---:|
| 0 | 0000 | 0 | 8 | 1000 | 8 |
| 1 | 0001 | 1 | 9 | 1001 | 9 |
| 2 | 0010 | 2 | 10 | 1010 | A |
| 3 | 0011 | 3 | 11 | 1011 | B |
| 4 | 0100 | 4 | 12 | 1100 | C |
| 5 | 0101 | 5 | 13 | 1101 | D |
| 6 | 0110 | 6 | 14 | 1110 | E |
| 7 | 0111 | 7 | 15 | 1111 | F |

**A–F are not six "special" characters with extra arithmetic meaning**: they are simply digits with values 10 through 15. Hex is written in either uppercase or lowercase; for example, **0x2D** and **0x2d** represent the exact same value.

Example:

~~~text
Binary: 0010 1101
           2    D
Hex:          2D
Decimal:      45
~~~

**Hex is not a data compression method.** It is a shorter way of writing the same bits: 8 bits are displayed as 2 hex digits. The amount of information bits remains unchanged; when saving the text string "2D" in a text file, the number of bytes storing **the characters** can differ from one byte holding the value **0x2D**.

## 4. Binary to Decimal: Summing Weights of 1 Bits

**Procedure:**

1. Number bit positions from right to left, starting at 0.
2. For each position with bit 1, take \(2^{\text{position}}\).
3. Sum those weights to obtain the decimal value.

Example: convert **11001010₂** to decimal.

\[
11001010_2
=1\times128+1\times64+0\times32+0\times16+
1\times8+0\times4+1\times2+0\times1
=202_{10}.
\]

**Quick check:** the rightmost bit is 0, so the number is **even**; the sum 202 is indeed even. The highest bit being 1 in an 8-bit string means the unsigned value is at least 128; 202 fits.

### 4.1. Rolling Calculation (Horner's Method)

We can also scan digits **from left to right**, at each step multiplying the running total by the base and adding the next digit:

~~~text
Bits: 1 1 0 0 1 0 1 0
Start: 0
→ 0×2+1 = 1
→ 1×2+1 = 3
→ 3×2+0 = 6
→ 6×2+0 = 12
→ 12×2+1 = 25
→ 25×2+0 = 50
→ 50×2+1 = 101
→ 101×2+0 = 202
~~~

The "**multiply by base, add next digit**" principle works in any positional numeral system; when reading hex, simply multiply by **16** instead of **2**.

## 5. Decimal to Binary: Repeated Division by 2

For **non-negative integers**, repeatedly perform integer division by 2 and record the **remainder**. Remainders can only be 0 or 1. Read the remainders **from bottom to top** to get the binary digits from left to right.

Example: convert **45₁₀**:

| Current value | Integer quotient when dividing by 2 | Remainder |
|---:|---:|:---:|
| 45 | 22 | 1 |
| 22 | 11 | 0 |
| 11 | 5 | 1 |
| 5 | 2 | 1 |
| 2 | 1 | 0 |
| 1 | 0 | 1 |

Reading remainders from bottom to top yields **1 0 1 1 0 1**, hence:

\[
45_{10}=101101_2.
\]

If **exactly 8 bits** are needed, prepend leading zeros to get **00101101₂**. Adding leading zeros **does not change the integer value**, though it can be crucial when representing bytes or fixed-length protocol fields.

### 5.1. Why Does the Division-Remainder Algorithm Work?

For a non-negative integer \(n\), division with remainder by 2 always takes the form:

\[
n=2q+r,\qquad r\in\{0,1\}.
\]

The remainder **r** is precisely the least significant bit of \(n\). The quotient **q** holds the higher bits and is further decomposed by dividing by 2. Repeating until the quotient reaches 0 extracts all bits, ordered from least significant to most significant.

**Special case:** if the input is **0**, the result must be written as **0₂**. Never return an empty string merely because the division loop runs zero times.

### 5.2. Self-Checking via Reverse Conversion

After finding **101101₂**, compute \(32+8+4+1=45\). Converting back catches common mistakes such as:

- Reading remainders **top-to-bottom**, which yields 101101 by coincidence for palindromic patterns but fails in general.
- Dropping a 0 remainder in the middle.
- Starting weights at \(2^1\) instead of \(2^0\).
- Confusing fixed bit count with numeric value, e.g., thinking **00101101₂** has a different value from **101101₂**.

## 6. Converting Between Decimal and Hexadecimal

### 6.1. Hex → Decimal: Multiply by Powers of 16

Convert **3AF₁₆** to decimal. Substitute A with 10 and F with 15:

\[
3AF_{16}=3\times16^2+10\times16^1+15\times16^0
=768+160+15=943_{10}.
\]

Or via Horner's method: \(3\rightarrow3\times16+10=58\rightarrow58\times16+15=943\).

### 6.2. Decimal → Hex: Repeated Division by 16

Convert **943₁₀**:

| Current value | Integer quotient when dividing by 16 | Decimal remainder | Hex digit |
|---:|---:|---:|:---:|
| 943 | 58 | 15 | F |
| 58 | 3 | 10 | A |
| 3 | 0 | 3 | 3 |

Read hex digits from bottom to top: **3AF₁₆**.

This technique mirrors binary conversion, differing only in divisor base and remainder digits. When a remainder is 10, 11, 12, 13, 14, or 15, write **A, B, C, D, E, F** respectively.

**Quick reference examples:**

| Decimal | Binary | Hex |
|---:|---|---|
| 0 | 0 | 0 |
| 1 | 1 | 1 |
| 10 | 1010 | A |
| 15 | 1111 | F |
| 16 | 10000 | 10 |
| 31 | 11111 | 1F |
| 45 | 101101 | 2D |
| 127 | 1111111 | 7F |
| 128 | 10000000 | 80 |
| 255 | 11111111 | FF |
| 256 | 100000000 | 100 |
| 943 | 1110101111 | 3AF |

For **943₁₀**, checking binary from the table: **1110101111₂** grouped in fours from the right becomes **0011 1010 1111₂**, matching **3AF₁₆**.

## 7. Direct Binary ↔ Hexadecimal Conversion: 4-Bit Grouping

Because \(16=2^4\), we do not need to go through decimal when converting **binary ↔ hex**.

### 7.1. Binary → Hex

1. Starting from the **right** of the **integer part**, partition bits into groups of 4.
2. If the leftmost group has fewer than 4 bits, pad with **leading 0s on the left**.
3. Convert each group using the nibble table in Section 3.

Example: convert **1101011011₂**:

~~~text
Original bits:    1101011011
Group from right: 11 0101 1011
Pad left with 0s: 0011 0101 1011
Matching hex:        3    5    B

1101011011₂ = 35B₁₆ = 859₁₀
~~~

Never group from left to right on the integer part and arbitrarily append 0s at the end; appending 0s on the right **changes the integer value**. For example, **101₂** is 5, whereas **1010₂** is 10.

### 7.2. Hex → Binary

Replace each hex digit with exactly **4 bits**, then concatenate in the original order:

~~~text
Hex:       3    A    F
Binary:   0011 1010 1111

3AF₁₆ = 001110101111₂ = 943₁₀
~~~

Leading zeros can be dropped when caring only about **integer value**: **001110101111₂ = 1110101111₂**. However, if the data is defined as **12 bits**, do not strip padding bits when presenting field layout.

### 7.3. Leading Zeros: Equal in Value, Potentially Different in Representation

| Notation | Unsigned value | What to note |
|---|---:|---|
| **1111₂** | 15 | Needs only 4 bits to represent |
| **00001111₂** | 15 | 8-bit pattern |
| **F₁₆** | 15 | One hex digit |
| **0F₁₆** | 15 | Two hex digits, commonly used to display one byte |

When reading binary records, digit count can encode **field width**; in pure arithmetic, leading zeros do not affect the result.

## 8. General Conversion Between Bases

The conversions above are two cases of a general algorithm:

- **From base b to decimal:** sum digits multiplied by powers \(b^i\), or use Horner's rule: **total = total × b + digit**.
- **From decimal to base b:** repeatedly divide by **b**, collect remainders from bottom to top, and replace each remainder with the corresponding digit.

Example for **100₁₀**:

| Base | Notation | Check |
|---|---|---|
| 2 | **1100100₂** | 64 + 32 + 4 = 100 |
| 8 | **144₈** | 1 × 64 + 4 × 8 + 4 = 100 |
| 10 | **100₁₀** | 100 |
| 16 | **64₁₆** | 6 × 16 + 4 = 100 |

To convert between two non-10 bases, you can **convert through decimal to verify**, or group bits when both bases are powers of 2. For binary ↔ hex, 4-bit grouping is usually faster and less error-prone.

### 8.1. When Does Complexity Matter?

If n is a positive integer, its number of digits in base b is approximately **\(\lfloor\log_b n\rfloor+1\)**. Thus, repeated division has a **loop iteration count** proportional to the output digit count. This observation **does not automatically equal** the exact time cost of base conversion for arbitrarily large integers: division and multiplication on big integers can cost more than fixed-width integer operations.

In basic algorithms, remember: **digit count and iteration count depend on the base**, while actual runtime also depends on number representation and operation cost in the language/environment.

## 9. Fractional Parts: Positions After the Radix Point

Positional notation also works for **fractional parts**. Positions to the right of the radix point carry weights \(b^{-1}, b^{-2}, b^{-3}, \dots\):

\[
(d_k\dots d_0.d_{-1}d_{-2}\dots)_b
=\sum_{i=0}^{k}d_i b^i+\sum_{j=1}^{\infty}d_{-j}b^{-j}.
\]

Example:

\[
10.101_2=1\times2^1+0\times2^0+
1\times2^{-1}+0\times2^{-2}+1\times2^{-3}
=2+\tfrac12+\tfrac18=2.625_{10}.
\]

**The dot in this expression is the radix point separating integer and fractional parts** in mathematical notation, not a thousands separator. In Vietnamese text, one might also write the decimal value as **2,625** if context prevents ambiguity.

### 9.1. Converting Decimal Fractions to Binary: Repeated Multiplication by 2

To convert **0.625₁₀**, multiply the fractional part by 2. Each time, the integer part of the product (0 or 1) is the **next bit**, and the remaining fractional part goes to the next step.

| Step | Fractional part × 2 | Extracted bit | Remaining fraction |
|---:|---|:---:|---|
| 1 | 0.625 × 2 = 1.25 | 1 | 0.25 |
| 2 | 0.25 × 2 = 0.5 | 0 | 0.5 |
| 3 | 0.5 × 2 = 1.0 | 1 | 0 |

Thus **0.625₁₀ = 0.101₂**. To convert **10.625₁₀**, convert the integer part separately (**10₁₀ = 1010₂**), then combine:

\[
10.625_{10}=1010.101_2=A.A_{16}.
\]

For the **integer part**, group bits right-to-left and pad 0s **on the left** if needed. For the **fractional part**, group left-to-right starting at the radix point and pad 0s **on the right of the fraction** if needed:

~~~text
1010.101₂
1010 . 1010₂  (append 0 at the end of the fraction)
   A .    A₁₆

A.A₁₆ = 10 + 10/16 = 10.625₁₀
~~~

### 9.2. Some Decimal Fractions Have No Finite Binary Representation

**0.1₁₀** has no finite binary representation:

\[
0.1_{10}=0.00011001100110011\dots_2.
\]

The bits **0011** repeat forever after an initial prefix. When storing numbers in finite-precision binary floating-point, the computer must choose an **approximation**. Consequently, arithmetic on such numbers can exhibit rounding error.

Mathematical rule: a reduced fraction \(\frac{p}{q}\) has a **terminating** representation in base b if and only if all prime factors of **q** are prime factors of **b**. In binary, the reduced denominator must be a **power of 2**. For example, **1/8** terminates as **0.001₂**, whereas **1/10** cannot terminate.

This is one reason to distinguish **mathematical value**, **stored representation**, and **computed result** when studying information representation or financial programming.

## 10. Unsigned and Signed Numbers: Same Bits, Different Interpretation

You cannot read an arbitrary bit pattern as signed or unsigned without knowing the **interpretation rule**. For example, the byte **11111111₂ = FF₁₆**:

| 8-bit Convention | Value of 11111111₂ |
|---|---:|
| Unsigned integer | 255 |
| Signed integer in **two's complement** | −1 |

Bits **do not carry built-in "negative" or "positive" labels**; meaning is determined by the data type/protocol and encoding rules.

### 10.1. Two's Complement for n Bits

In n-bit two's complement, the highest bit carries weight **\(-2^{n-1}\)**, while the remaining bits carry positive weights \(2^i\). Hence, the range of an n-bit signed two's complement integer is:

\[
-2^{n-1}\leq x\leq2^{n-1}-1.
\]

For 8 bits, the range is **−128 to 127**. To encode **−13** in 8 bits:

1. Write **+13** as **00001101₂**.
2. Invert all 8 bits to **11110010₂**.
3. Add 1 to get **11110011₂ = F3₁₆**.

To decode **11110011₂** as 8-bit two's complement, note its unsigned value is **243**. Since the sign bit is 1, compute **243 − 256 = −13**.

~~~text
 +13 (8 bits): 00001101   = 0x0D
Invert bits:   11110010
Add 1:         11110011   = 0xF3  → -13 (8-bit two's complement)
~~~

You must specify the **bit width before inverting bits**. Writing **−13** as an ordinary mathematical integer **−1101₂** (minus sign before magnitude) **is not the same** as the 8-bit two's complement bit pattern **11110011₂**.

### 10.2. Overflow and Arithmetic Contracts

For **8-bit** unsigned integers under **addition modulo 256**:

\[
250+10=260 \equiv 4 \pmod{256}.
\]

Keeping only the low 8 bits gives **00000100₂ = 0x04**. However, **not every language and every operation wraps on overflow by default**. A numeric type may raise an error, widen its bit width, or follow other rules. Nor should you infer signed overflow behavior from unsigned wrapping without consulting the language specification.

To prevent bugs, ask: **what is the bit width, is it signed or unsigned, and what is the overflow/range-checking policy?**

### 10.3. Sign, Leading Zeros, and Sign Extension

When widening a negative two's complement number, we typically need **sign extension**. For example:

~~~text
-13 in 8 bits:   11110011₂
-13 in 16 bits:  11111111 11110011₂
~~~

This is still **−13**, because 1 bits are prepended on the left to preserve the negative value in two's complement. Conversely, when widening an unsigned number, **0s** are prepended on the left. Do not confuse signed extension with zero-padding nibbles during unsigned integer conversion.

## 11. Python Practice: Reading, Converting, and Formatting Bases

In Python 3, the literals **0b101101**, **45**, and **0x2D** all represent the exact same integer:

~~~python
n = 45

print(0b101101 == 45 == 0x2D)  # True
print(bin(n))                   # 0b101101
print(hex(n))                   # 0x2d
print(format(n, "b"))           # 101101
print(format(n, "08b"))         # 00101101
print(format(n, "02X"))         # 2D
print(int("101101", 2))         # 45
print(int("2D", 16))            # 45
~~~

**Note:** the **08b** format specifies a **minimum width of 8 characters**, not truncation to 8 bits. If the number exceeds 255, the string can be longer than 8 bits. To simulate a byte value, explicitly validate the range or apply a deliberate bitmask.

### 11.1. Building a Base-Conversion Algorithm from Decimal to Bases 2–16

~~~python
DIGITS = "0123456789ABCDEF"


def to_base(n: int, base: int) -> str:
    """Convert integer n to a string in base, 2 <= base <= 16.

    Negative numbers use a leading minus sign and magnitude; not two's complement.
    """
    if not (2 <= base <= 16):
        raise ValueError("base must be between 2 and 16")
    if n == 0:
        return "0"

    sign = "-" if n < 0 else ""
    n = abs(n)
    result = []
    while n > 0:
        n, remainder = divmod(n, base)
        result.append(DIGITS[remainder])

    return sign + "".join(reversed(result))


for number in (0, 10, 45, 255, 256, 943):
    print(number, to_base(number, 2), to_base(number, 16))

assert to_base(45, 2) == "101101"
assert to_base(45, 16) == "2D"
assert to_base(943, 16) == "3AF"
assert to_base(0, 2) == "0"
assert to_base(-13, 2) == "-1101"
~~~

This algorithm works for **integers**: after each iteration, `n` is the integer quotient, `remainder` is the next least-significant digit, and we reverse the digits before returning.

**Do not use this function directly to generate two's complement bit patterns.** Negative numbers in its output carry a leading minus sign. Two's complement bit patterns require a **specific n-bit width**.

### 11.2. Viewing Negative Numbers Through an 8-Bit Pattern

~~~python
value = -13
raw_byte = value & 0xFF  # Keep only the low 8 bits.

print(format(raw_byte, "08b"))  # 11110011
print(format(raw_byte, "02X"))  # F3
print(raw_byte)                 # 243 if read as unsigned

signed_value = raw_byte if raw_byte < 128 else raw_byte - 256
print(signed_value)             # -13 if read as 8-bit two's complement
~~~

This pair of operations — **encoding into an 8-bit pattern** and **decoding by the matching 8-bit convention** — shows that negative values are not inherently fixed in a bit string; they depend on interpretation.

### 11.3. Bitwise Operations to Read Status Flags

Some systems use individual bits to toggle flags. Suppose three flags are defined:

- Bit 0 (**001₂**) permits read.
- Bit 1 (**010₂**) permits write.
- Bit 2 (**100₂**) permits execute.

The pattern **101₂** means **read and execute**, without write. Use **bitwise AND** to test flags:

~~~python
READ = 0b001
WRITE = 0b010
EXECUTE = 0b100

permissions = 0b101

print(bool(permissions & READ))     # True
print(bool(permissions & WRITE))    # False
print(bool(permissions & EXECUTE))  # True

permissions |= WRITE               # Set the write bit.
print(format(permissions, "03b"))   # 111
~~~

AND, OR, and bit shifts only become meaningful when we know **which bit position represents which property** according to the specification. A binary value alone does not say "bit 2 is execute permission."

## 12. Real-World Applications in Computer Systems

### 12.1. Text Bytes: Value vs. Encoding

In ASCII and UTF-8, the letter **A** has byte **0x41**, i.e., **01000001₂**, corresponding to **65₁₀**. That does **not** mean every character fits into a single UTF-8 byte.

For example, precomposed **á** has Unicode code point **U+00E1** (hex value E1), but when encoded in **UTF-8**, it becomes **two bytes 0xC3 0xA1**:

~~~python
print("A".encode("utf-8").hex(" "))   # 41
print("á".encode("utf-8").hex(" "))   # c3 a1
~~~

**U+00E1** is the notation for a **Unicode code point**; **C3 A1** is the byte sequence when storing that code point in **UTF-8**. These two representation layers must not be conflated. When viewing hex data, you must know which encoding, file structure, or protocol governs those bytes.

### 12.2. RGB Colors on the Web

Some color notations use three pairs of hex digits **#RRGGBB** for red, green, and blue components. For example, **#FF8800**:

| Channel | Hex | Decimal | 8-bit Binary |
|---|---|---:|---|
| Red (R) | FF | 255 | 11111111 |
| Green (G) | 88 | 136 | 10001000 |
| Blue (B) | 00 | 0 | 00000000 |

This is an example of **three component bytes** in a specific color convention. A hex code alone cannot determine the entire physical color display; factors like color space and color management also affect the rendered output.

### 12.3. IPv4: Four Octets, 8 Bits Each

The IPv4 address **192.168.1.10** consists of four decimal numbers in 0–255, commonly called **octets**:

| Decimal Octet | 8-bit Binary | Hex |
|---:|---|---|
| 192 | 11000000 | C0 |
| 168 | 10101000 | A8 |
| 1 | 00000001 | 01 |
| 10 | 00001010 | 0A |

Thus, when four octets are written in network order, we see the hex byte sequence **C0 A8 01 0A**. Recognizing each 8-bit group helps read subnet masks, network prefixes, and host portions; however, identifying a specific subnet also requires the **prefix length** or specified subnet mask.

### 12.4. Byte Order (*Endianness*): Numeric Value Alone Is Not Enough

The value **0x1234** requires 16 bits, i.e., two bytes **0x12** and **0x34**. When stored in memory:

- **Big-endian:** more significant byte first → **12 34**.
- **Little-endian:** less significant byte first → **34 12**.

~~~python
number = 0x1234
print(number.to_bytes(2, "big").hex(" "))     # 12 34
print(number.to_bytes(2, "little").hex(" "))  # 34 12
~~~

Byte order affects how **multiple bytes** are arranged when encoding a value; it does not alter the mathematical value **0x1234**. Nor does endianness mean reversing bits inside each byte.

In network protocols, binary file formats, or low-level databases, one must know **field width**, **signedness**, and **byte order** to decode accurately. None of those can be deduced completely from the hex sequence alone.

### 12.5. Diagnostic Tools, Operating Systems, and Binary Data

Memory viewers, debuggers, and file inspectors typically display data as hex byte pairs because **each pair represents one byte**, making bit patterns easier to spot than long strings of 0s and 1s.

However, the byte sequence **01 00 00 00** can be interpreted as:

- The 32-bit integer **1** if interpreted as **unsigned little-endian**.
- The 32-bit integer **16,777,216** if interpreted as **unsigned big-endian**.
- Four independent bytes belonging to four fields, if the file format specifies so.

There is no single interpretation from four bytes alone. Readers must consult the **format specification** and system context.

## 13. Common Mistakes and Self-Checking

| Mistake | Why It Is Wrong | How to Check |
|---|---|---|
| Thinking **10₂ = 10₁₀** | Confuses notation with value | Compute \(1\times2^1+0=2\) |
| Reading division remainders top-down | The first remainder extracted is the least significant digit | Read remainders bottom-up, then convert back |
| Grouping bits from the left on integer part | Can misalign groups | Group from right; pad 0s **on the left** of integer part |
| Appending 0 on the right of integer part | Scales integer by powers of the base | **101₂ = 5**, while **1010₂ = 10** |
| Thinking **F₁₆ = 16₁₀** | F is the digit for value 15 | **F = 15**, **10₁₆ = 16** |
| Thinking all hex strings are "encoded text" | Hex is just a display of bits/bytes, not a data type | Check format or character encoding before interpreting |
| Assuming high bit 1 always means negative | Only true in certain signed conventions | Check signedness, width, and encoding rule |
| Thinking 8 bits can always represent 256 | 8 unsigned bits only represent 0–255 | \(2^8-1=255\); 256 needs at least 9 unsigned bits |
| Ignoring byte order | Multiple bytes can yield different values | Check big/little-endian per spec |
| Thinking **0.1₁₀** stores exact in finite binary | Reduced denominator 10 has prime factor 5 | Check fractional conversion and rounding rules |

### 13.1. Verification Steps for Manual Base Conversion

1. **Write source and target bases explicitly.** E.g., 45₁₀ → ?₂.
2. **Separate integer/fractional parts**, negative sign, and bit width if applicable.
3. **Pick the right algorithm:** positional weights or Horner to decimal; repeated division from decimal; 4-bit grouping for binary ↔ hex.
4. **Preserve digit order.** Integer part reads remainders in reverse order; fractional part reads bits in multiplication order.
5. **Convert back to cross-check**, especially easy traps like F=15, A=10, bit 0 having weight 1.
6. **Confirm semantics when reading real data:** unsigned/signed, byte count, endianness, text encoding, or bit flag meanings.

## 14. Practice Exercises with Answers

Try calculating before looking at the solutions. Write intermediate steps rather than just the final result.

**Exercise 1 — Binary to decimal and hex.** Convert **11001010₂** to decimal and hex. Explain why nibble grouping works.

**Exercise 2 — Hex to binary and decimal.** Convert **7B₁₆** to 8-bit binary and decimal.

**Exercise 3 — Decimal to binary and hex.** Convert **73₁₀** to binary, then hex; how is it represented if one byte is required?

**Exercise 4 — Spotting a wrong conversion.** Someone claims **101011₂ = 53₁₀**. Determine the correct result and the likely error.

**Exercise 5 — Fractions.** Convert **13.625₁₀** to binary, then hex. Explain why the fractional part terminates.

**Exercise 6 — Signed numbers.** What decimal value does byte **11110011₂** correspond to if interpreted as unsigned? If interpreted as 8-bit two's complement?

**Exercise 7 — Width and overflow.** What is **FF₁₆ + 1** in unbounded integers? What is the bit-pattern result under 8-bit unsigned addition modulo 256?

**Exercise 8 — Reading real data.** A system stores two bytes **12 34**. Explain the two possible values if interpreted as a 16-bit unsigned integer in big-endian vs. little-endian. Why must the format be known before concluding?

**Exercise 9 — Checking code.** A learner uses **format(n, "08b")** and claims the output always has exactly 8 characters. Find a counterexample and propose an accurate description.

### Answers and Reference Hints

1. **11001010₂ = 202₁₀ = CA₁₆**; groups **1100 1010₂** correspond to **C A** because each hex digit represents 4 bits.
2. **7B₁₆ = 01111011₂ = 7×16 + 11 = 123₁₀**.
3. **73₁₀ = 1001001₂ = 49₁₆**; displayed as one byte: **01001001₂** or **0x49**.
4. **101011₂ = 32 + 8 + 2 + 1 = 43₁₀**. Check weights \(2^i\) assigned from the right; 53 is not the sum of the 1 bits in that string.
5. **13₁₀ = 1101₂**, **0.625₁₀ = 0.101₂**, so **13.625₁₀ = 1101.101₂ = D.A₁₆**. Because \(0.625=5/8\), the denominator is \(2^3\), so the binary representation terminates.
6. Unsigned: **243**; 8-bit two's complement: **243 − 256 = −13**.
7. In unbounded integers: **0x100 = 256**. Keeping 8 bits modulo 256: **00000000₂ = 0x00**.
8. Big-endian: **0x1234 = 4660**; little-endian: **0x3412 = 13330**. The byte sequence is identical, yet the weight order differs.
9. For **n=256**, **format(256, "08b")** returns **100000000** (9 bits). The accurate description is **minimum width 8**, not fixed length 8; if a protocol field allows only 8 bits, validate or handle the input range per spec.

## 15. Self-Assessment Checklist

- [ ] I can distinguish **numeric value** from the **symbol string** used to write that number.
- [ ] I know the positional weights \(b^0, b^1, b^2,\dots\) of integer digits.
- [ ] I can convert binary/hex to decimal by summing weights or using Horner's method.
- [ ] I can convert decimal integers to binary/hex via repeated division and read remainders in the right direction.
- [ ] I remember **4 bits ↔ 1 hex digit** and know which side to pad with zeros when grouping bits.
- [ ] I can handle zero, leading zeros, and an example with a fractional part.
- [ ] I know why some decimal fractions have no finite binary representation.
- [ ] I do not read a bit pattern as negative without knowing the **bit width** and **signed convention**.
- [ ] I distinguish **byte order** from bit order and can verify a big/little-endian example.
- [ ] I can explain how hex appears in color codes, UTF-8, network packet bytes, and memory viewers.

**Core takeaway:** binary, decimal, and hexadecimal are **positional base representations of values**. Conversions rely on **positional weights**, **repeated division with remainder**, or **bit grouping**; when bringing these representations into real computers, semantics about **bit width, sign, data type, character encoding, and byte order** must be added. That is the bridge from mathematical thinking about numbers to how information is stored, processed, and exchanged in programs, operating systems, networks, and databases.
