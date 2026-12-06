# Bit-length of an integer and effects of sign or encoding

## Learning Objectives

After this lesson, you can:

- Compute the number of bits needed to represent non-negative and signed integers.
- Explain why 0 and powers of 2 require clear length conventions.
- Compare sign-magnitude, one's complement, two's complement, and variable-length integer encodings.
- Distinguish the bit-length from the numerical value of an integer.
- Compute the encoding length of a sequence of numbers and identify the overhead of signs, delimiters, and headers.
- Distinguish the word-RAM model from the bit complexity model.
- Estimate the cost of addition, comparison, multiplication, and division for large integers.
- Identify pseudo-polynomial algorithms when running time depends on numerical value rather than bit-length.
- Analyze examples of exponentiation, factorials, and Subset Sum from the perspective of input and output length.
- State encoding assumptions when expressing time or memory bounds.

## 1. Why Count Bits?

In algorithm analysis, input size is typically measured by the number of symbols that must be read. For integer data, this number of symbols depends on the encoding.

For example, the positive integer:

\[
N=1024
\]

has the binary representation:

\[
1024=(10000000000)_2.
\]

This representation requires 11 bits, even though the numerical value of \(N\) is 1024.

A much larger number can still have a short representation. For instance, \(2^{1000}\) needs only 1001 bits in unsigned binary form. Conversely, if the same number is written in unary, the number of symbols required is proportional to \(2^{1000}\).

Therefore, when saying an algorithm runs in polynomial time in the input size, we must ask whether that size is measured in bits or in numerical value. This difference determines whether an algorithm is truly polynomial or merely pseudo-polynomial.

Bit complexity counts operations on bits or on machine words converted into bits. It is especially important for large integers, exact fractions, arbitrary-precision arithmetic, and number-theoretic algorithms.

## 2. Binary Length of Non-Negative Integers

For a positive integer \(x\), the unsigned binary representation length is:

\[
\boxed{
\ell(x)=\lfloor\log_2 x\rfloor+1
}
\]

The reason is that a \(b\)-bit number lies in the range:

\[
2^{b-1}\leq x\leq2^b-1.
\]

Therefore, the number of bits increases by one whenever the value crosses a power of 2.

Examples:

| Value \(x\) | Binary | Number of bits |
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

For \(x=0\), the standard representation is a single 0 bit, so it is commonly defined as:

\[
\ell(0)=1.
\]

The logarithmic formula above applies directly only for \(x\geq1\).

An equivalent way to determine the length is to find the smallest integer \(b\) such that:

\[
x<2^b.
\]

For \(x>0\), that number is precisely \(\lfloor\log_2x\rfloor+1\).

## 3. Powers of 2 and Bit-Length Boundaries

Powers of 2 are the points where binary length changes:

\[
2^k-1
\]

has exactly \(k\) bits, whereas:

\[
2^k
\]

has \(k+1\) bits.

For example:

\[
2^{10}-1=1023=(1111111111)_2
\]

requires 10 bits, while:

\[
2^{10}=1024=(10000000000)_2
\]

requires 11 bits.

Therefore, the approximation is:

\[
\ell(x)=\Theta(\log(x+1)).
\]

This asymptotic formula is useful in algorithm analysis, but in implementation one must handle \(x=0\) and powers of 2 exactly.

## 4. Negative Integers Require Sign Encoding

A signed integer must distinguish sign and magnitude. There are several ways to represent it, and the exact number of bits depends on the convention.

Three classic representations are:

- Sign-magnitude: one sign bit and a magnitude part.
- One's complement: negative numbers are formed by inverting the bits of the positive number.
- Two's complement: negative numbers are formed by taking one's complement and adding 1.

In modern computer systems, two's complement is the most common signed integer representation.

One should not simply take the binary length of the absolute value and claim it is the number of bits required in every signed representation. The sign bit, representation range, and encoding rules all affect the bit-width.

## 5. Sign-Magnitude

In sign-magnitude, a separate bit indicates the sign:

- 0 indicates non-negative.
- 1 indicates negative.
- The remaining bits represent the absolute value.

Example with a 5-bit width:

| Value | Sign-magnitude representation |
|---:|---|
| +5 | 00101 |
| -5 | 10101 |
| +3 | 00011 |
| -3 | 10011 |

If a separate sign bit is used and the magnitude part has \(b\) bits, the total width is \(b+1\) bits.

This representation has two codes for 0 in fixed-width form:

- +0: sign bit 0, magnitude 0.
- -0: sign bit 1, magnitude 0.

Both codes have the same mathematical value, so arithmetic processing must have normalization rules. This is a drawback of sign-magnitude.

## 6. One's Complement and Two's Complement

### 6.1. One's Complement

In one's complement, a negative number is obtained by inverting every bit of the positive number representation of the same width.

Example with 4 bits:

\[
+5=0101.
\]

Invert bits:

\[
-5=1010.
\]

One's complement also has two representations of 0: all 0 bits and all 1 bits.

### 6.2. Two's Complement

In two's complement, a negative number is formed by inverting the bits and adding 1.

With 4 bits:

\[
+5=0101.
\]

Invert bits:

\[
1010.
\]

Add 1:

\[
-5=1011.
\]

With width \(w\), the signed integer range of two's complement is:

\[
\boxed{
-2^{w-1}\leq x\leq2^{w-1}-1.
}
\]

The negative range has one more value than the positive range. For example, a 4-bit signed integer represents from \(-8\) to \(7\).

This is why the minimum width for positive and negative numbers can differ.

## 7. Minimum Two's Complement Width

For an integer \(x\geq0\), the minimum two's complement width \(w\) must satisfy:

\[
x\leq2^{w-1}-1.
\]

Therefore:

\[
\boxed{
w=\lceil\log_2(x+1)\rceil+1
}
\]

for \(x\geq0\).

For an integer \(x<0\), we need:

\[
|x|\leq2^{w-1}.
\]

Thus:

\[
\boxed{
w=\lceil\log_2|x|\rceil+1
}
\]

for \(x<0\).

These formulas assume we choose the smallest width in two's complement and do not include headers or padding of a storage format.

Examples:

| Value | Minimum two's complement width | Reason |
|---:|---:|---|
| 0 | 1 bit | 1-bit range contains 0 |
| 1 | 2 bits | 1 bit only contains 0 and -1 |
| 7 | 4 bits | 4-bit range is -8 to 7 |
| 8 | 5 bits | 8 is not in the 4-bit range |
| -1 | 1 bit | 1-bit code can represent -1 |
| -7 | 4 bits | 4-bit range contains -7 |
| -8 | 4 bits | Smallest value of the 4-bit range |
| -9 | 5 bits | -9 is not in the 4-bit range |

We see that:

- \(+8\) requires 5 bits.
- \(-8\) requires only 4 bits.

This is the characteristic asymmetry of two's complement.

## 8. Fixed-Width and Arbitrary-Precision Integers

In hardware, an integer type usually has a fixed width, such as 8, 16, 32, or 64 bits.

If using a 32-bit signed two's complement integer, the representable range is:

\[
-2^{31}\leq x\leq2^{31}-1.
\]

If an operation exceeds the range, the language or runtime environment may:

- Report an overflow error.
- Perform wraparound according to defined rules.
- Exhibit unspecified behavior, depending on the language and data type.

Conversely, an arbitrary-precision integer library can increase the number of bits when the result exceeds the current width.

When analyzing algorithms on arbitrary-precision integers, the operation cost depends on the bit-length of the operands. One cannot assume every addition or multiplication has constant cost.

## 9. Variable-Length Integer Encoding

Some formats do not reserve the same number of bits for every number. They use variable-length encoding so smaller numbers occupy fewer bytes.

For example, unsigned LEB128 splits the number representation into 7-bit data groups per byte. The remaining bit indicates whether there is a next group.

If a number has binary length \(b\), the number of data bytes in unsigned LEB128 is:

\[
\left\lceil\frac b7\right\rceil
\]

with the convention that 0 requires at least one byte.

For example:

- Numbers less than \(2^7\) require 1 byte.
- Numbers from \(2^7\) to \(2^{14}-1\) require 2 bytes.
- Numbers from \(2^{14}\) to \(2^{21}-1\) require 3 bytes.

Signed LEB128 requires additionally considering sign-extension rules. Another approach is to use ZigZag to map negative and positive numbers to the non-negative range before variable-length encoding. For an integer \(x\), a commonly used ZigZag mapping is:

\[
z(x)=
\begin{cases}
2x,&x\geq0,\\
-2x-1,&x<0.
\end{cases}
\]

This mapping places numbers of small magnitude, both negative and positive, close together in the non-negative range; thus small negative numbers do not necessarily occupy more code groups just because of the sign bit.

The actual length therefore depends on the numerical value, sign, and format.

## 10. Unary and Binary Encoding

Unary encoding represents a positive integer \(x\) by a string whose length is proportional to \(x\), such as \(x\) symbols of 1 and a terminator.

The unary length is:

\[
\ell_{\text{unary}}(x)=\Theta(x).
\]

The binary length is:

\[
\ell_{\text{binary}}(x)=\Theta(\log(x+1)).
\]

Example with \(x=1000\):

- Unary requires about 1000 symbols.
- Unsigned binary requires 10 bits.

The two encodings are not polynomially equivalent in length when numerical values are unbounded. Converting from unary to binary can shorten greatly, but converting from binary to unary can blow up the input exponentially in the initial number of bits.

This is why an algorithm that is polynomial in unary may only be pseudo-polynomial in binary.

## 11. Length of an Integer Sequence

If the input consists of multiple integers, the input size is not just the number of elements.

Suppose the sequence has \(n\) non-negative integers:

\[
a_1,a_2,\ldots,a_n.
\]

If binary encoded, the total number of data bits is approximately:

\[
L=
\sum_{i=1}^{n}\ell(a_i)
\]

plus the overhead of delimiters, headers, length fields, and format metadata.

If every number has at most \(b\) bits, we have:

\[
L=O(nb).
\]

If an algorithm runs in \(O(n^2)\) in the number of elements but each step performs operations on \(b\)-bit integers, the bit bound can be significantly larger.

For signed data, one must add the cost of representing the sign or use the two's complement width that already includes the sign bit. Do not double-count the sign bit.

## 12. Bit Complexity and the Word-RAM Model

In the word-RAM model, a machine word has width \(w\) bits and certain operations on one word are counted as \(O(1)\), assuming operands fit within one word.

This model suits many programs processing fixed-width machine integers.

In the bit model, we count operations on individual bits. A \(b\)-bit integer may require multiple machine words to store and process if \(b>w\).

If each word has \(w\) bits, the number of words needed to store a \(b\)-bit number is:

\[
\left\lceil\frac bw\right\rceil.
\]

Adding two \(b\)-bit numbers is no longer a constant-time operation in bits; carries must be propagated across bit positions.

Therefore, when a problem involves large integers, it is necessary to state clearly whether the word-RAM model with machine integers or the bit model with arbitrary-precision integers is being used.

## 13. Cost of Basic Arithmetic Operations

Suppose two integers have length at most \(b\) bits. With classical arithmetic algorithms:

| Operation | Typical bit cost |
|---|---:|
| Comparison | \(O(b)\) |
| Addition | \(O(b)\) |
| Subtraction | \(O(b)\) |
| Bit shift and explicit result construction | \(O(b)\) |
| Schoolbook multiplication | \(O(b^2)\) |
| Schoolbook long division | \(O(b^2)\) |
| Remainder via long division | \(O(b^2)\) |

These bounds assume operands of comparable length and basic algorithms. For different lengths, the cost must be written in terms of each operand's bit-length. There are faster sub-quadratic multiplication algorithms for very large numbers, but they are not needed to understand the basic model.

The key point is that arithmetic operations do not all have the same cost. An algorithm performing \(n\) large-integer multiplications can cost vastly more than \(n\) additions on machine integers.

## 14. Adding and Comparing Large Integers

To compare two unsigned numbers of the same length:

1. Compare the number of bits; the one with more bits is larger.
2. If lengths are equal, scan from the most significant bit down to the least significant bit.
3. Stop at the first differing position.

In the worst case, \(O(b)\) bits must be inspected.

To add two \(b\)-bit numbers, we add from the least significant bit to the most significant bit and propagate the carry:

~~~text
addBinary(A, B):
    carry = 0
    result = empty bit array

    for i from least significant bit to most significant bit:
        s = A[i] + B[i] + carry
        result[i] = s mod 2
        carry = floor(s / 2)

    if carry == 1:
        append carry

    return result
~~~

Each position uses a constant number of operations, and there are \(b\) positions, so:

\[
T_{\text{add}}(b)=O(b).
\]

The result may require \(b+1\) bits if a carry overflows into a new bit.

## 15. Multiplying and Dividing Large Integers

Schoolbook multiplication uses digit-by-digit binary multiplication and adds shifted partial products.

With two \(b\)-bit numbers, there are roughly \(b^2\) bit pairs to consider. Therefore:

\[
T_{\text{multiply}}(b)=O(b^2).
\]

Long division also processes bit positions of the quotient and remainder. With the basic algorithm and two \(b\)-bit operands, the typical bound is:

\[
T_{\text{divide}}(b)=O(b^2).
\]

Faster algorithms can improve the multiplication bound and consequently improve some related operations. However, when comparing algorithms, one must state clearly which multiplication algorithm is assumed.

A program performing \(O(n)\) multiplications does not automatically run in \(O(n)\) time in the bit model. If each multiplication processes \(b(n)\)-bit numbers, one must multiply the number of operations by the corresponding bit cost.

## 16. Example: Computing Factorials

Consider computing:

\[
n!=1\cdot2\cdot3\cdots n.
\]

The factorial value grows very rapidly. By Stirling's formula:

\[
\log_2(n!)
=
n\log_2 n-(\log_2e)n+O(\log n).
\]

Therefore, the number of bits required to represent the result is:

\[
\boxed{
\ell(n!)=\Theta(n\log n).
}
\]

Even if an algorithm could compute the result very quickly, it still must output \(\Theta(n\log n)\) bits. Writing the result alone creates a lower bound of:

\[
\Omega(n\log n)
\]

output bit operations.

If sequential multiplication and schoolbook multiplication are used, at the step multiplying by \(i\), the accumulator has \(O(i\log i)\) bits while \(i\) has only \(O(\log i)\) bits. Multiplying two operands of lengths \(p\) and \(q\) bits using the schoolbook method takes \(O(pq)\), so this step takes \(O(i\log^2 i)\). Summing the costs:

\[
\sum_{i=1}^{n}O(i\log^2 i)
=
O(n^2\log^2 n).
\]

This is the bound for naive sequential multiplication under the schoolbook multiplication model; product-tree strategies or fast multiplication algorithms can improve it.

## 17. Example: Exponentiation and Output Size

Consider computing:

\[
y=2^e.
\]

If \(e\) is binary-encoded with \(b\) bits, then:

\[
2^{b-1}\leq e<2^b
\]

for \(e>0\).

The result \(2^e\) has exactly:

\[
e+1
\]

bits in binary form.

Because \(e\) can be near \(2^b\), the output size can grow exponentially in the number of input bits.

Therefore, if required to output the full binary representation of \(2^e\), no algorithm can run in polynomial time in \(b\) on all inputs, because the output itself can be exponential in length in \(b\).

This is an important example of an output-size lower bound. One cannot evaluate an algorithm solely by the number of arithmetic operations while ignoring the number of bits that must be output.

If only a property of \(2^e\) needs to be answered, such as whether it is a power of 2, it can be answered with a short result without constructing the entire number.

## 18. Bit-Length of Negative Numbers and Operations

With negative numbers, many operations must consider both sign and magnitude.

For example:

- Comparing two negative numbers reverses the order of comparing absolute magnitudes.
- Adding two numbers of opposite signs may require magnitude subtraction.
- Subtracting two negative numbers can become magnitude addition.
- Multiplying signed numbers can separate the result sign and multiply absolute values.
- Dividing signed numbers must specify how the quotient is rounded and the sign of the remainder.

In two's complement representation, addition and subtraction can use the same binary adder circuit, but fixed width requires rules for handling overflow.

In big-integer libraries, negative numbers are often stored using a sign plus limbs representing magnitude, or another internal representation. One should not assume every library uses the exact same bit layout as machine integers.

## 19. Overflow Is a Width Problem

For a \(w\)-bit two's complement signed integer, the value range is:

\[
[-2^{w-1},2^{w-1}-1].
\]

If two numbers are added and the result falls outside the range, the operation cannot be represented accurately within the same width.

Example with 8-bit signed integers:

\[
127+1=128
\]

falls outside the range \([-128,127]\).

Depending on the language and data type, the result may wrap around, raise an error, or exhibit unspecified behavior.

In algorithm analysis, one must check:

- Upper bounds on intermediate values.
- The bit-width of numeric types.
- Whether multiplication can produce a double-length result.
- Whether type conversions lose bits.
- Whether signs and value ranges are preserved.

An algorithm may be mathematically correct yet fail in implementation due to integer overflow.

## 20. From Numerical Value to Pseudo-Polynomial Complexity

Consider Subset Sum with \(n\) positive integers and target \(T\). Familiar dynamic programming has:

\[
O(nT)
\]

time and:

\[
O(T)
\]

memory.

If \(T\) is binary-encoded, the number of bits required is only:

\[
\Theta(\log T).
\]

Therefore, \(O(nT)\) is polynomial in the value \(T\), but not necessarily polynomial in the encoding length of the input. Such an algorithm is called pseudo-polynomial.

If \(T\) is unary-encoded, the input length is already proportional to \(T\), so the same \(O(nT)\) bound is polynomial in the unary size.

For example:

\[
T=2^{40}
\]

needs about 41 bits in binary, whereas DP over sums requires about \(2^{40}\) states. This is a vast gap between numerical value and encoding length.

## 21. Counting Bit Cost in the Euclidean Algorithm

The Euclidean algorithm finds the greatest common divisor using remainder division:

~~~text
gcd(a, b):
    while b != 0:
        r = a mod b
        a = b
        b = r

    return a
~~~

The number of loop iterations of the algorithm is a separate quantity from the bit cost of each division.

If \(a,b\) have at most \(B\) bits, the classical Euclidean step count is \(O(B)\). However, each step must compute the remainder on integers of varying bit-lengths.

Therefore, a bit analysis must sum the cost of divisions according to operand lengths across steps. One should not conclude the bit time is \(O(B)\) merely from having \(O(B)\) loop iterations.

With division algorithms and multiple-precision arithmetic, the total cost remains polynomial in \(B\). The exact bound depends on the division algorithm used and how operand lengths accumulate.

## 22. Data Formats and Storage Cost

The number of bits of an integer in an algorithm does not necessarily equal the number of bits occupied on disk or in memory.

A format may add:

- Sign bits.
- Headers indicating data types.
- Length fields.
- Delimiters.
- Padding for byte or word alignment.
- Checksums or metadata.
- Variable-length encoding.

For example, the number 5 needs 3 bits in minimal unsigned binary, yet a typical byte field still occupies at least 8 bits. A fixed 64-bit integer always occupies 8 bytes even if the value is just 1.

When analyzing I/O, actual record sizes must be used. When analyzing arbitrary-precision arithmetic, meaningful operand bit-lengths must be used. These two models answer different questions.

## 23. Encoding Can Change Polynomial Conclusions

Suppose an algorithm runs in \(O(x)\) steps in the value of a positive integer \(x\).

- If \(x\) is unary-encoded, the input length is \(\Theta(x)\), so the time is linear in length.
- If \(x\) is binary-encoded, the input length is \(\Theta(\log x)\), so \(O(x)\) can be exponential in the input length.

Example \(x=2^b\):

- Binary uses about \(b+1\) bits.
- Unary requires \(2^b\) symbols.
- An \(O(x)\) algorithm takes \(O(2^b)\) time in binary length but \(O(x)\) in unary length.

This is not a contradiction. Two representations produce two different input sizes.

In complexity theory, the standard encoding must be stated clearly. For many integer problems, binary encoding is the default.

## 24. Procedure for Bit Complexity Analysis

When analyzing an algorithm that processes integers, follow these steps:

1. Identify which integers make up the input.
2. Specify whether each number is binary, unary, fixed-width, or variable-length encoded.
3. Compute the bit-length of each number, including necessary signs and headers.
4. Determine the total input length \(L\).
5. State whether the word-RAM model or bit model is used.
6. List the arithmetic operations used.
7. Estimate the maximum operand length at each step.
8. Assign bit costs to comparison, addition, multiplication, division, and remainder.
9. Sum the costs of all operations, not just count the number of calls.
10. Check the output size and lower bounds imposed by writing the result.
11. Check for overflow if fixed-width integers are used.
12. Distinguish polynomial time from pseudo-polynomial time in numerical value.
13. If there are parameters, state their bit-lengths and numerical values separately.
14. Document assumptions on arithmetic algorithms such as schoolbook versus fast multiplication.

## 25. Common Mistakes

- **Using \(\log_2x\) and forgetting to add 1 bit.** For \(x>0\), the binary length is \(\lfloor\log_2x\rfloor+1\).
- **Failing to handle 0 separately.** Standard representation conventions usually require one 0 bit.
- **Assuming negative numbers only need the same number of bits as their absolute value.** Sign bits and two's complement representation can make widths differ.
- **Forgetting the asymmetric range of two's complement.** With \(w\) bits, the range is from \(-2^{w-1}\) to \(2^{w-1}-1\).
- **Treating large-integer addition and multiplication as constant cost.** Cost depends on bit-length.
- **Counting loop iterations while ignoring arithmetic cost.** A single loop iteration can process numbers thousands of bits long.
- **Calling \(O(nT)\) polynomial without considering the encoding of \(T\).** In binary, this is typically a pseudo-polynomial bound.
- **Ignoring output size.** Outputting a \(B\)-bit number requires at least \(\Omega(B)\) bit-writing operations.
- **Confusing storage width with meaningful length.** The number 1 in a 64-bit type still occupies 64 bits in fixed-width format.
- **Ignoring overflow.** Intermediate results can exceed the type's range.
- **Failing to state word-RAM or bit model.** The two models can yield different bounds.
- **Using one length formula for all variable-length encodings.** Signed LEB128, ZigZag, and other formats have their own rules.

## 26. Self-Check

### Question 1

How many bits does a positive integer \(x\) require in unsigned binary form?

**Answer:**

\[
\ell(x)=\lfloor\log_2x\rfloor+1.
\]

### Question 2

Why does \(2^k-1\) require \(k\) bits while \(2^k\) requires \(k+1\) bits?

**Answer:** \(2^k-1\) is the largest number representable in \(k\) bits; \(2^k\) exceeds that range and requires one additional bit.

### Question 3

In 4-bit two's complement, is \(+8\) representable? What about \(-8\)?

**Answer:** The 4-bit range is \([-8,7]\). Thus \(-8\) is representable, while \(+8\) is not.

### Question 4

Why does adding two \(b\)-bit integers cost \(O(b)\) in the bit model?

**Answer:** The addition algorithm must process at most \(b\) bit positions and propagate carries across positions; each position takes a constant number of operations.

### Question 5

Why can the \(O(nT)\) Subset Sum algorithm be merely pseudo-polynomial?

**Answer:** Because \(T\) can have a value exponential in the number of bits of its binary representation. The running time depends on the value \(T\), not just on \(\log T\).

### Question 6

If \(e\) is represented in \(b\) bits, why can we not always output \(2^e\) explicitly in time polynomial in \(b\)?

**Answer:** The result \(2^e\) has \(e+1\) bits. The value \(e\) can be close to \(2^b\), so the output size can be exponential in \(b\). Writing the output alone requires corresponding time.

## Conclusion

The bit-length of an integer depends on its value, sign, and encoding. A positive number \(x\) needs \(\lfloor\log_2x\rfloor+1\) bits in unsigned binary; signed numbers must account for sign bits and representation ranges, especially the asymmetry of two's complement. For arbitrary-precision integers, addition and comparison typically take linear time in the number of bits, while schoolbook multiplication and division take quadratic time. Therefore, analyzing arithmetic algorithms must count operand lengths, per-operation costs, and output size. An algorithm polynomial in numerical value such as \(O(nT)\) may only be pseudo-polynomial when \(T\) is binary-encoded. When stating complexity, always specify the encoding, computation model, number width, and rules for handling sign or overflow.
