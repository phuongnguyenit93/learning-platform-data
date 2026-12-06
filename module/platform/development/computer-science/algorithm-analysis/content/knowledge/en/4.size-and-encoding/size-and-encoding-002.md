# Numeric magnitude versus the number of bits used to encode a value

## Numeric magnitude differs from the number of bits used to encode a value

When analyzing algorithms, we often say an integer n is very large, an array has n elements, or an algorithm runs in O(n). Such statements can be misleading if we do not distinguish **the magnitude of a value** from **the representation length of the value**.

Magnitude indicates how large the numeric value is. Representation length indicates how many bits, digits, or encoding units are needed to record that value. The two quantities are closely related but not equal: an integer with a positive value N requires about log₂ N bits in standard binary representation. Therefore, the value can grow exponentially while the number of bits grows only linearly.

This distinction directly affects how we measure input size and draw complexity conclusions. A loop running N times takes O(N) time in terms of the value N, but if N is given in binary then the input length is only about log₂ N bits. When N is represented using L bits, an algorithm running N times may take time exponential in L.

This lesson belongs to the **Input Size and Encoding** chapter of the module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also combines lower bounds, hardness, parallel algorithms, I/O costs, and experimental measurement to evaluate solutions by input scale.

After this lesson, learners can:

- Distinguish numeric magnitude from the representation length of a value.
- Calculate the minimum number of bits to represent a non-negative integer and the number of digits in a base.
- Explain the logarithmic relationship between a numeric value and its encoding length.
- Distinguish binary, decimal, unary, and fixed-width representations.
- Measure input size in bits instead of looking only at numeric values.
- Analyze the effect of operand length on operation and memory costs.
- Identify pseudo-polynomial algorithms and avoid confusing polynomial in value with polynomial in input size.

## 1. Two quantities to distinguish

Consider the positive integer:

\[
N = 1\,000\,000
\]

The numeric value of N is one million. Yet to represent N, we only need:

- 20 bits in binary, since \(2^{19} \le N < 2^{20}\).
- 7 digits in decimal, since \(10^6 \le N < 10^7\).

The magnitude N and the number of symbols used to write N are two different quantities.

**Numeric magnitude** is usually represented by N itself, or by \(|N|\) when negative numbers are considered. **Representation length** is the number of symbols needed to encode a value under a specific convention, such as the number of binary bits or decimal digits.

| Quantity | Question answered | Example with N = 1,000,000 |
|---|---|---:|
| Numeric magnitude | What is the arithmetic value? | 1,000,000 |
| Number of binary bits | How many bits are needed for minimal encoding? | 20 bits |
| Number of decimal digits | How many digits are needed to write the number? | 7 digits |
| Fixed type width | How many bits does the data type allocate? | Could be 32 or 64 bits |

Fixed type width does not necessarily equal the minimum number of bits needed for the current value. A 64-bit variable still occupies 64 bits according to its storage format even when it only holds the number 3.

## 2. Number of bits needed to represent an integer

### 2.1. Non-negative integers

In standard binary representation, a positive integer N has the form:

\[
N = (b_{L-1}b_{L-2}\ldots b_1b_0)_2
\]

where the highest bit is \(b_{L-1}=1\). The length L of the binary representation is the minimum number of bits required.

For N > 0:

\[
\boxed{L = \lfloor \log_2 N \rfloor + 1}
\]

The formula comes from the inequality:

\[
2^{L-1} \le N < 2^L
\]

Taking the base-2 logarithm on both sides gives:

\[
L-1 \le \log_2 N < L
\]

Since L is an integer, it follows that \(L=\lfloor\log_2 N\rfloor+1\).

For N = 0, the standard representation is usually a single 0 bit, so L = 1 by this convention. Some formats may encode 0 differently; the convention should be stated clearly when counting.

Examples:

| Value N | Standard binary representation | Number of bits L |
|---:|---|---:|
| 1 | 1 | 1 |
| 2 | 10 | 2 |
| 3 | 11 | 2 |
| 7 | 111 | 3 |
| 8 | 1000 | 4 |
| 15 | 1111 | 4 |
| 16 | 10000 | 5 |
| 31 | 11111 | 5 |
| 32 | 100000 | 6 |

When N increases from 7 to 8, the number of bits increases from 3 to 4. But when N increases from 8 to 9, the number of bits remains 4. Representation length increases at each power-of-2 threshold, not by one bit per unit increase in value.

### 2.2. Negative integers

For negative integers, magnitude is usually examined via absolute value:

\[
L_{\text{mag}} = \lfloor \log_2 |N| \rfloor + 1
\]

when N is non-zero. However, the actual encoding length also depends on how the sign is represented.

One can use a sign bit plus a magnitude representation, or use fixed-width two's complement representation. These two approaches have different counting rules.

With two's complement representation of width w, the value range is:

\[
-2^{w-1} \le N \le 2^{w-1}-1
\]

For example, an 8-bit signed integer represents from -128 to 127. The same number 5 can be stored in 8 bits, 16 bits, or 64 bits depending on the data type, even though its minimal binary magnitude representation needs only 3 bits.

Therefore, when saying "the number N needs L bits", one must distinguish:

- L is the minimal binary length of the absolute value.
- L is the encoding length including a sign.
- L is the fixed width of the numeric type.
- L is the actual length of the storage format, which may include metadata or padding.

### 2.3. Some quick calculation examples

For N = 255:

\[
2^7 \le 255 < 2^8
\]

so 8 unsigned bits are needed.

For N = 256:

\[
2^8 \le 256 < 2^9
\]

so 9 unsigned bits are needed.

For N = 1023:

\[
2^9 \le 1023 < 2^{10}
\]

so 10 bits are needed.

For N = 1024:

\[
2^{10} \le 1024 < 2^{11}
\]

so 11 bits are needed.

These examples show that a value only needs to increase by 1 to make the encoding length grow by one bit when crossing a power of 2.

## 3. Representation length in different bases

Not all inputs are written in binary. Some are entered in decimal, hexadecimal, or another base.

For a positive integer N represented in base b, where b >= 2, the minimum number of digits is:

\[
\boxed{D_b(N) = \lfloor \log_b N \rfloor + 1}
\]

This formula also follows from:

\[
b^{D_b(N)-1} \le N < b^{D_b(N)}
\]

For the number 1,000,000:

- Decimal needs 7 digits.
- Binary needs 20 bit digits.
- Hexadecimal needs 5 digits, because each hexadecimal digit encodes 4 bits and \(16^4 \le 1,000,000 < 16^5\).

For two fixed bases b and c, the digit counts of the same value differ asymptotically only by a constant factor:

\[
D_b(N) = \Theta(\log N)
\]

Hence, the number of decimal digits and the number of binary bits both have order \(\Theta(\log N)\) when the base is constant. However, the factor and the handling of signs, delimiters, and format headers may differ.

### 3.1. Relationship between decimal digits and bits

Because:

\[
\log_2 N = \log_{10}N \cdot \log_2 10
\]

and:

\[
\log_2 10 \approx 3.322
\]

a number with d decimal digits typically requires approximately 3.322d binary bits, aside from rounding differences and boundary cases.

For example, a 100-digit decimal number needs about 333 bits. When analyzing large integers input as decimal text, one can use either the number of digits d or the number of bits L as a parameter; the two quantities have an asymptotically linear relationship.

### 3.2. Zero and signed numbers

The digit count formula above is for positive N. Zero is usually written with a single digit 0. Negative numbers usually have an added minus sign when written as text, but the minus sign is not a digit of the absolute value part.

For example, -12345 has 5 decimal digits for its absolute value plus a sign character if written as text. When estimating input length, signs and separator characters can be counted; they typically add only a cost linear in the number of elements, yet must be accounted for when exact size is needed.

## 4. Canonical representation, leading zeros, and fixed width

One value can have multiple representation strings. For example, the number 7 in binary has canonical representation 111, but the string 00000111 also represents the same value if leading zeros are allowed.

Leading zeros do not change the numeric magnitude, but they increase the representation string length.

Three situations should be distinguished:

1. **Minimal canonical representation:** strip leading zeros, except that 0 has its own convention. The length reflects the bits actually required for the value.
2. **Fixed-width representation:** every value is stored in the same number of bits, such as a 32-bit integer. Small values still occupy all 32 bits.
3. **Formatted input strings:** leading zeros may carry meaning for identifiers, account numbers, postal codes, or fixed data fields. In that case, they must not be stripped arbitrarily.

For example, the string "00042" might be the number 42 in a numeric field, or it might be a code of exactly 5 characters. If processed as an integer, leading zeros do not affect the value. If processed as an identifier, they are part of the data.

### 4.1. Encoding length is not actual allocated capacity

A big integer with canonical length L bits needs at least about L bits to represent its content. But a big-integer library may allocate extra reserve capacity to support subsequent operations. An object in a programming language may also contain information about sign, length, memory pointers, and metadata.

Therefore, there are at least three levels to distinguish:

- Theoretical encoding length of the value.
- Number of bits or words used by the storage format.
- Actual memory capacity occupied by the object in the program.

When analyzing an algorithm, state clearly which level is being measured. In the bit model, we usually count the bits of the representation. When measuring actual memory, we must also examine data-type and allocator overhead.

## 5. Same value, different encodings

An integer N can be encoded in multiple ways. The input length therefore depends on the format, not just the value.

### 5.1. Binary

In standard binary representation, a positive N requires:

\[
L_2(N)=\lfloor\log_2 N\rfloor+1
\]

bits. This is the natural representation for bit-level analysis.

### 5.2. Decimal

In standard decimal representation, a positive N requires:

\[
D_{10}(N)=\lfloor\log_{10}N\rfloor+1
\]

digits, excluding signs and delimiters. This length has the same asymptotic order as the number of binary bits.

### 5.3. Unary

In unary representation, a non-negative integer N can be encoded with N symbols 1, possibly with an added separator symbol to terminate. Ignoring the separator symbol, the length is proportional to N.

Examples:

| Value | Binary | Unary |
|---:|---|---|
| 3 | 11 | 111 |
| 5 | 101 | 11111 |
| 8 | 1000 | 11111111 |
| 16 | 10000 | 16 symbols of 1 |

With unary representation, length grows linearly with the value. With binary representation, length grows logarithmically with the value.

### 5.4. Fixed width

If a format reserves w bits for every number, the storage length of each number is always w bits within the valid representation range. For example, the numbers 3 and 200 both occupy 8 bits if stored as an 8-bit unsigned type.

Fixed width is convenient for machine access and computation, but has a value limit. If a value exceeds the representable range, the program must report an error, use a wider type, or use a multi-word representation.

## 6. Input size in algorithm analysis

In complexity analysis, the symbol n is often used for input size. But n must be defined clearly: is it the number of elements, number of characters, number of bits, or the numeric value of a parameter?

An input consisting of an integer N represented in binary has size approximately:

\[
L = \lfloor\log_2 N\rfloor+1
\]

bits when N > 0.

If an algorithm runs for N steps, the time in terms of the value is:

\[
T(N)=\Theta(N)
\]

But in terms of the input length L, since:

\[
2^{L-1}\le N < 2^L
\]

we have:

\[
T(L)=\Theta(2^L)
\]

in cases where N has magnitude comparable to \(2^L\). Thus, an algorithm linear in the value N can be exponential in the number of bits L.

### 6.1. Example of a loop running by input value

Consider the program:

    count = 0
    while N > 0:
        N = N - 1
        count = count + 1

The loop runs exactly N times if N is initially a non-negative integer. If N is encoded with L binary bits, the number of iterations in the worst case is on the order of \(2^L\).

Therefore:

- In terms of the numeric value N: time \(\Theta(N)\).
- In terms of the number of input bits L: worst-case time \(\Theta(2^L)\).

There is no contradiction between the two conclusions. They use two different measurement parameters.

### 6.2. Example of iterating over the digits of an integer

If we need to process each decimal digit of N, the number of iterations is usually proportional to the number of digits:

\[
D_{10}(N)=\Theta(\log N)
\]

For example, repeatedly dividing N by 10 to extract digits performs a number of steps proportional to the number of decimal digits, assuming each division has constant cost under the machine-integer model.

If N is a multi-word integer, dividing by 10 may no longer be O(1) in the bit model; the cost must be calculated in terms of representation length. Therefore, both the number of loop iterations and the cost of each operation must be examined.

## 7. Size of data structures

When the input contains multiple values, the overall size depends on both the number of elements and the representation length of each element.

Suppose there are n non-negative integers, each not exceeding M. The maximum binary length of one number is:

\[
B = \lfloor\log_2 M\rfloor+1
\]

for M > 0. If each number is stored using canonical representation, the total data bits are at most approximately nB, excluding delimiters, metadata, and container structures.

If each number has a fixed width w, the total numeric data capacity is nw bits, regardless of how small the actual values are.

| Data | Appropriate size parameters |
|---|---|
| Array of n small elements fitting in one word | n words or nw bits |
| n integers at most M, minimal encoding | n and B = Theta(log M) |
| One large integer N | L = Theta(log N) bits |
| String of m characters | m characters or number of encoding bits |
| n large integers, each b bits | n and b; total about nb bits |

If both the number of elements and the length of each element vary, one should not collapse everything into one variable n if doing so hides the cost. One can keep two parameters, such as n and B, and state any assumed relationship between them if applicable.

### 7.1. Sorting large integers

Suppose we need to sort n integers, each having at most B bits.

A comparison-based sorting algorithm requires O(n log n) comparisons in the typical case of efficient comparison algorithms. But if each comparison of two B-bit numbers requires O(B) bit operations in the worst case, the total bit-level time can be:

\[
O(nB\log n)
\]

If each key fits in a single word of the word-RAM and word comparison costs O(1), we usually write O(n log n) word operations.

The two results use two different cost models. One should not conclude that O(n log n) word operations means O(n log n) bit operations when keys are not bounded by a single word.

### 7.2. Searching in a sequence of numbers

Suppose the input is a sequence of n numbers, each written with at most B digits. Reading the entire input alone already takes time proportional to nB characters. If an algorithm is analyzed only in terms of n while ignoring B, one may underestimate the costs of reading, parsing, and comparing large numbers.

In many applications, B is bounded by a constant of the format or data type. In that case, the cost B can be absorbed into the constant. If B is a parameter that grows with problem size, it must be kept in the complexity expression.

## 8. Large values and pseudo-polynomial algorithms

An algorithm is called **pseudo-polynomial** when its running time is polynomial in the numeric values of the input parameters, but not necessarily polynomial in their encoding lengths.

A classic example is dynamic programming for the subset sum problem with positive integers and target W. One solution uses a state table for sums from 0 to W, taking O(nW) time for n elements.

If W is encoded in binary, the number of bits used to write W is only:

\[
L_W=\Theta(\log W)
\]

Since W can be as large as order \(2^{L_W}\), the time O(nW) can grow exponentially in L_W. Thus, O(nW) is polynomial in the value W but not polynomial in the number of bits of W.

This does not mean the algorithm is useless. If W is small or bounded by the application, the solution can be very effective. However, when classifying complexity by standard input size, one must consider the representation length of W.

### 8.1. Illustration

Suppose n = 50 and W = 1,000,000. The dynamic programming table has about 50 million updates by the O(nW) estimate. If W increases to \(2^{40}\), the number of bits representing W increases only to about 41 bits, yet the number of states along W becomes excessively large.

The bit count of the parameter grows very slowly compared to its numeric value:

\[
W \approx 2^{L_W}
\]

That is why we must distinguish polynomial in value from polynomial in encoding size.

### 8.2. When is a pseudo-polynomial algorithm still suitable?

A pseudo-polynomial algorithm can be a practical choice when:

- A numeric parameter such as W has a small bound from business requirements.
- The input is encoded in unary or in a format whose length is proportional to the value.
- The problem requires an exact solution and algorithms polynomial in bit count are unknown or unsuitable.
- Optimization, pruning, or approximation techniques reduce the range of states that must be examined.

When presenting results, state clearly which parameter is a numeric value and which is an encoding length. This avoids mislabeling an algorithm as polynomial in input size.

## 9. Cost of operations by representation length

In the machine-integer model, many single-word operations are treated as O(1). For arbitrary-length integers, the cost depends on the number of bits.

Let B be the number of bits of the operands. With basic arithmetic algorithms:

| Operation on B-bit numbers | Typical bit cost |
|---|---|
| Reading or writing the entire representation | \(\Theta(B)\) |
| Comparing two numbers | O(B) in the worst case |
| Addition or subtraction | O(B) with standard algorithms |
| Schoolbook multiplication | O(B²) |
| Schoolbook division | Typically O(B²) with basic algorithms |

Exact bounds depend on the arithmetic algorithm and the bit model. There exist multiplication algorithms faster than O(B²) when B is very large. The table only describes basic methods and emphasizes that operations on large numbers are not constant by default.

### 9.1. Adding two numbers

Adding two binary numbers must process bits from low to high and propagate carries. In the worst case, a carry can propagate across all B positions, so the cost is O(B).

Example:

    01111111
  + 00000001
  ----------
    10000000

The carry propagates across many positions. A processor can execute addition on one word in a single instruction, but for numbers larger than one word, multi-word processing must be accounted for.

### 9.2. Multiplying two numbers

The schoolbook multiplication algorithm generates partial products and then sums them. For two B-bit numbers, the number of bit pairs or partial products is proportional to B², leading to O(B²) cost in the basic bit model.

If B fits in one word and word multiplication is assumed to be O(1), the word-RAM cost can be O(1). The difference stems from the operand size assumption.

### 9.3. Base conversion

Converting a number from binary to decimal or vice versa also requires processing the representation. One cannot treat converting a big integer as a constant operation just because the numeric value is held in a variable.

For a B-bit number, a conversion algorithm must read or produce a number of characters proportional to the result length. Outputting D digits alone already requires \(\Omega(D)\) character-writing operations. Practical conversion algorithms have costs depending on multiplication, division, and the base.

## 10. Magnitude, precision, and floating-point numbers

Floating-point numbers have a different encoding than integers. A floating-point format typically splits bits into:

- A sign bit.
- An exponent field.
- A significand or fraction field.

With a fixed-width format, all valid values use the same number of storage bits, even though their numeric magnitudes differ. The exponent determines the range of representable magnitudes; the significand affects precision.

Therefore, one must distinguish:

- **Magnitude:** how large or small the real number is.
- **Precision:** how many reliable bits of information are in the significand.
- **Encoding width:** how many bits the format reserves for the value.

For example, a very small real number can be represented in a 64-bit format, just like a very large real number. However, not every real number can be represented exactly; rounding and representation error can affect algorithm correctness.

In numerical algorithm analysis, if the result depends on precision, one must consider representation length, rounding error, and the floating-point operation model.

## 11. Fractions and multi-component data

A rational fraction has the form p/q, where p is an integer and q is a positive integer. The magnitude of the fraction is the arithmetic value p/q, but the encoding size depends on the bit counts of both numerator and denominator.

We can estimate:

\[
L_{\text{fraction}}
=
L(p)+L(q)+O(1)
\]

where L(p) and L(q) are the representation lengths of the numerator and denominator, and O(1) includes signs and formatting information in a simple encoding.

For example, the fraction:

\[
\frac{1}{2^{1000}}
\]

has a very small value, yet the denominator requires about 1001 bits in standard binary form. A small numeric value does not mean a short representation.

Conversely, a fraction with very large numerator and denominator can have a value close to 1. The value of a fraction and its representation size can vary substantially independently.

When an algorithm manipulates exact fractions, one must analyze the lengths of the numerator and denominator through addition, multiplication, reduction, and comparison. These operations can cause bit counts to grow during execution, so intermediate operand sizes are also part of the analysis.

## 12. Procedure for determining input size properly

When beginning to analyze an algorithm, perform the following in order:

1. Identify whether the input is a number of objects, a numeric value, a character string, or a data structure.
2. Specify the encoding: binary, decimal, unary, fixed width, or a custom format.
3. Calculate the number of bits or symbols needed to represent each component.
4. If there are multiple elements, combine the element count with the representation length of each element.
5. Determine whether the algorithm runs in terms of element count, value magnitude, or encoding length.
6. Account for the cost of operations by operand length if numbers do not fit in one machine word.
7. Check whether the algorithm has pseudo-polynomial time.
8. Write the complexity conclusion with the exact parameters and encoding assumptions.

A useful self-check is to ask: if the input value doubles, by how much does the number of representation bits increase? For positive integers in standard binary encoding, the length increases by at most one bit when crossing a power-of-2 threshold. If the algorithm performs a number of iterations proportional to the value, the work can double even though the input only lengthens by about one bit.

## 13. Common mistakes

1. **Using the numeric value as the input size.** The size of a binary integer is its bit count, typically proportional to the logarithm of the value.
2. **Assuming a number with more digits always needs more bits in the exact same proportion.** Different bases have their own conversion factors and formatting conventions.
3. **Ignoring leading zeros in fixed formats.** They do not change the value but may be part of the string or record size.
4. **Confusing minimal length with data type width.** A small value can still occupy 32 or 64 bits if a fixed type is used.
5. **Treating every integer operation as O(1).** Large integers may require multiple words and multiple bit operations.
6. **Underestimating the size of data structures.** n elements, each B bits, have a data size proportional to nB.
7. **Calling a pseudo-polynomial algorithm polynomial in the input.** One must consider the binary length of the numeric parameter, not just its value.
8. **Ignoring the length of intermediate results.** Addition or multiplication can produce numbers larger than the operands and increase costs.
9. **Failing to distinguish numeric formats from identifiers.** Strings with leading zeros may need to be preserved if they carry meaning.
10. **Failing to state measurement units.** A conclusion of O(n) needs to clarify whether n is the number of elements, number of bits, or numeric value.

## 14. Self-check exercises

### Exercise 1: Number of bits of a value

At minimum, how many bits are needed to represent the unsigned integer N = 1000?

**Answer:**

Because:

\[
2^9=512 \le 1000 < 1024=2^{10}
\]

we have:

\[
L=\lfloor\log_2 1000\rfloor+1=10
\]

10 bits are needed.

### Exercise 2: Number of decimal digits

How many decimal digits does the positive integer N = 999,999 have, and how many binary bits does it need?

**Answer:**

N has 6 decimal digits. Because:

\[
2^{19}=524,288 \le 999,999 < 1,048,576=2^{20}
\]

20 binary bits are needed.

### Exercise 3: Time in terms of encoding length

An algorithm performs N iterations, where N is a positive integer input in standard binary representation with L bits. In the worst case, how can the time O(N) be written in terms of L?

**Answer:**

Since \(N < 2^L\), the time is bounded above by O(2^L). For values of N with magnitude around \(2^L\), the time is \(\Theta(2^L)\). This is exponential growth in the number of bits L.

### Exercise 4: Unary and binary representations

How many symbols does the value N = 32 require in unary representation, and how many bits in standard binary representation?

**Answer:**

- Unary: 32 symbols of 1.
- Binary: 100000, consisting of 6 bits.

The two representations have very different lengths even though they represent the same value.

### Exercise 5: Size of a large-integer array

An array has 200 integers, each at most 65,535. At most how many bits does each number need in minimal unsigned representation? What is the maximum total number of data bits?

**Answer:**

Because:

\[
2^{15}=32,768 \le 65,535 < 65,536=2^{16}
\]

each number needs 16 bits. The maximum total data required is:

\[
200 \times 16 = 3,200
\]

bits, excluding metadata and storage structure.

### Exercise 6: Identifying a pseudo-polynomial algorithm

An algorithm solves a problem in O(nW) time, where W is a positive integer encoded in binary. Why can we not yet conclude that the algorithm runs in polynomial time in the input size?

**Answer:**

The representation size of W is only \(\Theta(\log W)\) bits. The value W can be of order \(2^L\) when using L bits. Therefore, O(nW) can grow exponentially in the number of bits used to encode W. This is pseudo-polynomial time.

## 15. Conclusion on measuring scale

Numeric magnitude and representation length are two different aspects of the same data. For a positive integer N, minimal binary representation requires \(\lfloor\log_2 N\rfloor+1\) bits. The value N can grow exponentially while the bit count increases only one unit at a time.

When analyzing algorithms, measure the input by the amount of information actually encoded. If the input consists of many large numbers, both the number of elements and the length of each number must be considered. If an algorithm loops according to a numeric value or uses a state table whose size is proportional to a large parameter, check whether it is a pseudo-polynomial algorithm.

Clearly stating the base, format, machine word width, and measurement unit ensures that conclusions about time and memory have exact meaning. This is the foundational step to comparing algorithms fairly by input scale.
