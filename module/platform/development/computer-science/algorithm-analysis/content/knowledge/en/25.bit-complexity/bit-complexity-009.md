# Factorials, Fibonacci numbers, and arithmetic output bit-lengths

*Chapter: Bit Complexity*

When analyzing arithmetic algorithms, counting additions or multiplications is not enough. An operation on two 32-bit integers has a very different cost from an operation on two numbers millions of bits long. The sizes of intermediate numbers and results can grow rapidly during computation, so it is necessary to analyze **bit complexity**.

Two classic examples are the factorial \(n!\) and the Fibonacci number \(F_n\). Both are defined by simple operations, yet the binary representation lengths of their results grow at different rates:

\[
\operatorname{bits}(n!)=\Theta(n\log n),
\qquad
\operatorname{bits}(F_n)=\Theta(n).
\]

These bounds directly affect the minimum time to write the result, the memory needed to hold large integers, and the cost of arithmetic operations. They also show why one must distinguish the size of the numerical value \(n\) from the number of bits used to encode the input \(n\) itself.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; while combining lower bounds, hardness, parallel algorithms, I/O costs, and empirical measurement to evaluate solutions by input scale. The length of factorials and Fibonacci numbers is a direct example of why arithmetic data size must be included in the cost model.

## 1. Bit Complexity Model

In the simple RAM model, we often assume an integer addition or multiplication costs \(O(1)\). This assumption is reasonable only when all numbers fit within a fixed-length machine word.

In the bit model, cost depends on the bit count of operands. For a positive integer \(x\), define the binary length:

\[
\ell(x)=\lfloor\log_2x\rfloor+1.
\]

We can set \(\ell(0)=1\) by convention. For negative integers, length also needs to account for the sign bit or sign encoding; in asymptotic formulas, this part does not change the order of growth.

If \(x\) has \(b\) bits, then:

\[
2^{b-1}\le x<2^b.
\]

Thus, bit-length measures the representation size of an integer, not its value. A number with a value around \(10^{1000}\) needs only a few thousand bits in binary representation.

## 2. Cost of Arithmetic Operations by Bit Count

Let \(b\) be the bit count of the operands.

| Operation | Typical bit cost |
|---|---:|
| Read or write one bit | \(O(1)\) |
| Add/subtract two \(b\)-bit numbers | \(O(b)\) |
| Compare two \(b\)-bit numbers | \(O(b)\) in the general case |
| Schoolbook multiplication | \(O(b^2)\) |
| Schoolbook integer division | \(O(b^2)\) |
| Copy a \(b\)-bit number | \(O(b)\) |

When two operands have different lengths \(b\) and \(c\), addition costs \(O(\max\{b,c\})\). Schoolbook multiplication can be performed in \(O(bc)\) bit operations using bit-by-bit multiplication and adding partial products.

Fast multiplication algorithms improve the \(O(b^2)\) bound. We often denote \(M(b)\) as the cost of multiplying two numbers of at most \(b\) bits:

- Schoolbook multiplication: \(M(b)=O(b^2)\).
- Karatsuba: \(M(b)=O(b^{\log_2 3})\).
- Algorithms based on the Fourier transform achieve near-linear bounds, such as \(M(b)=O(b\log b\log\log b)\) in an appropriate theoretical model.

When using \(M(b)\), state the assumptions on the multiplication algorithm and the growth properties used in proofs. Do not assume every large-integer multiplication has constant cost.

## 3. Binary Length of Factorials

The factorial of a non-negative integer \(n\) is defined as:

\[
n!=1\cdot2\cdot3\cdots n,
\qquad 0!=1.
\]

The bit-length of \(n!\) is:

\[
\ell(n!)=\lfloor\log_2(n!)\rfloor+1.
\]

We have:

\[
\log_2(n!)=\sum_{i=1}^{n}\log_2 i.
\]

To determine the growth rate, use Stirling's formula:

\[
n!\sim\sqrt{2\pi n}\left(\frac ne\right)^n.
\]

Taking the base-2 logarithm:

\[
\log_2(n!)
=n\log_2 n-n\log_2e
+\frac12\log_2(2\pi n)+O(1/n).
\]

Therefore:

\[
\boxed{\ell(n!)=\Theta(n\log n).}
\]

The bit count of the factorial grows faster than linearly in \(n\), even though the input is just a single integer \(n\).

## 4. Understanding Stirling's Formula via Sum of Logarithms

One can see the \(\Theta(n\log n)\) growth order without using Stirling's full formula.

Because every factor \(i\) does not exceed \(n\):

\[
\log_2(n!)\le n\log_2 n.
\]

For a lower bound, consider at least the last \(n/2\) factors:

\[
\frac n2+1,\frac n2+2,\ldots,n.
\]

Every factor in this group is at least \(n/2\), so:

\[
\log_2(n!)
\ge\frac n2\log_2(n/2).
\]

For sufficiently large \(n\):

\[
\frac n2\log_2(n/2)=\Omega(n\log n).
\]

Combining both bounds:

\[
\log_2(n!)=\Theta(n\log n).
\]

Since bit-length differs from the logarithm by a constant rounding term, we also have:

\[
\ell(n!)=\Theta(n\log n).
\]

## 5. Number of Decimal Digits of Factorials

If printing \(n!\) in base 10 is needed, the number of digits is:

\[
D_{10}(n!)=\lfloor\log_{10}(n!)\rfloor+1.
\]

From Stirling:

\[
\log_{10}(n!)
=n\log_{10}n-n\log_{10}e
+\frac12\log_{10}(2\pi n)+O(1/n).
\]

Therefore:

\[
\boxed{D_{10}(n!)=\Theta(n\log n).}
\]

The number of decimal digits and the number of binary bits have the same asymptotic order, although the constant factors differ. Converting a large integer from binary to decimal also has cost; printing the entire result cannot be treated as \(O(1)\).

## 6. Binary Length of Fibonacci Numbers

The Fibonacci sequence is defined as:

\[
F_0=0,\quad F_1=1,\quad
F_n=F_{n-1}+F_{n-2}\quad(n\ge2).
\]

The first few values:

\[
0,1,1,2,3,5,8,13,21,34,\ldots
\]

The bit-length of \(F_n\) is:

\[
\ell(F_n)=\lfloor\log_2 F_n\rfloor+1
\]

for \(n\) large enough that \(F_n>0\).

Binet's formula gives:

\[
F_n=\frac{\varphi^n-\psi^n}{\sqrt5},
\]

where:

\[
\varphi=\frac{1+\sqrt5}{2},\qquad
\psi=\frac{1-\sqrt5}{2}.
\]

We have \(|\psi|<1\), whereas \(\varphi>1\). Therefore, as \(n\) grows:

\[
F_n\sim\frac{\varphi^n}{\sqrt5}.
\]

Taking the base-2 logarithm:

\[
\log_2F_n
=n\log_2\varphi-\log_2\sqrt5+o(1).
\]

Hence:

\[
\boxed{\ell(F_n)=\Theta(n).}
\]

Unlike factorials, the bit count of Fibonacci numbers grows only linearly with the index \(n\).

## 7. Comparing the Growth Rates of Both Results

| Quantity | Approximate value | Bit-length |
|---|---|---|
| \(n!\) | \(\sqrt{2\pi n}(n/e)^n\) | \(\Theta(n\log n)\) |
| \(F_n\) | \(\varphi^n/\sqrt5\) | \(\Theta(n)\) |

Ratio of bit-lengths:

\[
\frac{\ell(n!)}{\ell(F_n)}
=\Theta(\log n).
\]

Therefore, for the same index \(n\), the binary representation of the factorial is longer than Fibonacci by an asymptotic factor around \(\log n\).

This does not mean every factorial algorithm is always slower than every Fibonacci algorithm by the same ratio. Running time also depends on computation method, multiplication/addition algorithms, and output method. Yet output size creates an unavoidable lower bound.

## 8. How Many Bits Does Input \(n\) Have?

A common point of confusion is that the index \(n\) and the encoding size of \(n\) are two different quantities.

If \(n\) is given in binary, the input bit count is:

\[
m=\lfloor\log_2 n\rfloor+1=\Theta(\log n).
\]

Yet the results have lengths:

\[
\ell(n!)=\Theta(n\log n),
\qquad
\ell(F_n)=\Theta(n).
\]

Written in terms of \(m\), since \(n\) can be around \(2^m\):

\[
\ell(n!)=\Theta(2^m m),
\qquad
\ell(F_n)=\Theta(2^m).
\]

If the entire exact result must be output, the output size alone grows exponentially in the input bit count \(m\). Thus, no algorithm can run in time polynomial in \(m\) to always output the full binary result in this case.

If \(n\) is given in unary, the input length is \(\Theta(n)\), and the output sizes of both problems are polynomial in the unary length. Input encoding changes how complexity is expressed.

## 9. Iterative Algorithm for Factorials

Direct algorithm:

~~~text
factorial(n):
    result = 1
    for i = 2 to n:
        result = result * i
    return result
~~~

The algorithm performs \(n-1\) multiplications. In the RAM model with fixed-length integers, we might call the time \(O(n)\). Yet in the bit model, the operand result grows increasingly long.

After the step computing \(i!\), the bit-length is:

\[
\ell(i!)=\Theta(i\log i).
\]

The number \(i\) has \(\Theta(\log i)\) bits. With schoolbook multiplication between \(i!\) and \(i+1\), the cost of one step has bound:

\[
O((i\log i)(\log i))
=O(i\log^2 i)
\]

bit operations.

Summing over all steps:

\[
T_{\mathrm{fact,school}}(n)
=O\left(\sum_{i=2}^{n}i\log^2 i\right)
=O(n^2\log^2 n).
\]

This is a simple upper bound for schoolbook bit-level multiplication. Actual bounds may differ if using specialized large-integer multiplication, optimized small-number multiplication, or a balanced product tree.

## 10. Lower Bound When Computing Exact Factorials

If an algorithm must output the entire \(n!\) in binary, the output has:

\[
\Theta(n\log n)\text{ bits}.
\]

Therefore:

\[
\boxed{T(n)=\Omega(n\log n)}
\]

merely from the cost of writing the result.

This bound applies regardless of whether the algorithm computes the factorial by sequential multiplication, product tree, number-theoretic formulas, or other methods. If only a property of the factorial is needed, such as parity or remainder modulo \(m\), the entire integer does not need to be output and the output bound will differ.

## 11. Computing Factorials with a Product Tree

Instead of multiplying sequentially:

\[
1\cdot2\cdot3\cdots n,
\]

one can organize multiplications as a balanced tree:

- The first level multiplies pairs of adjacent numbers.
- The next level multiplies the sub-products.
- Continue until only one product remains, which is \(n!\).

The advantage is that multiplications at the same level have relatively balanced sizes and can be executed in parallel. When using large-integer multiplication, a product tree usually exploits fast multiplication algorithms better than repeatedly multiplying a huge number by a small number.

If \(M(b)\) is the cost of multiplying two \(b\)-bit numbers and satisfies standard regularity assumptions, a conservative bound for a balanced tree organization is often expressed via the sum of level costs, such as:

\[
T_{\mathrm{product\ tree}}(n)
=O(M(n\log n)\log n).
\]

Exact bounds can be tightened by analyzing product sizes in detail at each level; this expression should not be taken as the optimal bound for every factorial algorithm.

The key point is that the bit count of the final result remains \(\Theta(n\log n)\), so no algorithm outputting full \(n!\) can avoid a cost linear in the output length.

## 12. Iterative Algorithm for Fibonacci

Iterative algorithm:

~~~text
fibonacci(n):
    if n == 0:
        return 0
    a = 0
    b = 1
    for i = 2 to n:
        a, b = b, a + b
    return b
~~~

The algorithm performs \(O(n)\) additions. However, the length of \(F_i\) is \(\Theta(i)\) bits.

Adding two \(i\)-bit numbers costs \(O(i)\) bit operations. Total time:

\[
T_{\mathrm{Fib,iter}}(n)
=O\left(\sum_{i=1}^{n}i\right)
=O(n^2).
\]

This is an analysis in the bit model. In a RAM model with fixed machine-word integers, counting \(O(n)\) additions is appropriate only when all values stay within the machine word range; that condition fails for large \(n\) if exact results are required.

## 13. Lower Bound When Outputting Exact Fibonacci

We already have:

\[
\ell(F_n)=\Theta(n).
\]

If full \(F_n\) must be output in binary, \(\Theta(n)\) bits must be written. Therefore:

\[
\boxed{T(n)=\Omega(n).}
\]

This bound is smaller than the \(O(n^2)\) upper bound of the iterative algorithm using schoolbook bit addition. That suggests the computation method can be improved, yet output time cannot be reduced below \(\Omega(n)\).

## 14. Fibonacci via Fast Doubling

We have the identities:

\[
F_{2k}=F_k(2F_{k+1}-F_k),
\]

\[
F_{2k+1}=F_k^2+F_{k+1}^2.
\]

Knowing the pair \((F_k,F_{k+1})\), we can compute the pair for double the index using a few large-integer multiplications, additions, and subtractions. Hence \(F_n\) can be computed by recursing on the halved index.

Conceptual pseudocode:

~~~text
fib_pair(n):
    if n == 0:
        return (0, 1)

    (a, b) = fib_pair(floor(n / 2))
    c = a * (2*b - a)
    d = a*a + b*b

    if n is even:
        return (c, d)
    else:
        return (d, c + d)
~~~

The recursion depth is \(O(\log n)\), yet one should not count levels alone. At levels producing large indices, operands can be \(\Theta(n)\) bits long; at smaller levels, they get shorter.

If \(M(b)\) is the cost of multiplying two \(b\)-bit numbers and satisfies common growth assumptions, the total cost across operand sizes has the form:

\[
M(n)+M(n/2)+M(n/4)+\cdots.
\]

For a sufficiently regular multiplication function shrinking no slower than linearly, this sum is bounded by \(O(M(n))\). Therefore, fast doubling typically has bit bound written as:

\[
\boxed{T_{\mathrm{Fib,fast}}(n)=O(M(n)).}
\]

With schoolbook multiplication, this is \(O(n^2)\). With near-linear fast multiplication algorithms, the bound can be near-linear in the output length. Fast doubling reduces the number of arithmetic operations, yet the exact cost still depends on the large-integer multiplication algorithm.

## 15. Comparing Computation Approaches

| Problem | Method | Typical bit bound |
|---|---|---|
| \(n!\) | Sequential schoolbook multiplication | \(O(n^2\log^2 n)\) |
| \(n!\) | Product tree with fast multiplication | Depends on \(M(n\log n)\) and tree organization |
| \(F_n\) | Sequential schoolbook addition | \(O(n^2)\) |
| \(F_n\) | Fast doubling | \(O(M(n))\) under regular multiplication assumptions |

The bounds above cannot be compared directly if one algorithm outputs results in binary while another only computes modulo something, or if one bound includes decimal conversion while another does not.

## 16. Exact Arithmetic and Modular Arithmetic

Not every application needs the full value.

If only:

\[
n!\bmod m
\]

is needed, the result always lies in \([0,m-1]\), needing at most \(O(\log m)\) bits. One can multiply sequentially and take modulo after each step, keeping intermediate numbers in a domain of size \(O(\log m)\) bits:

\[
r_i=(r_{i-1}\cdot i)\bmod m.
\]

With schoolbook multiplication, each step has cost depending on the bit-lengths of \(r_{i-1}\), \(i\), and \(m\). If \(m\) fits in one machine word, the cost can be near \(O(1)\) in word-RAM; in the bit model, operand lengths still must be counted.

Similarly, fast doubling can compute:

\[
(F_n\bmod m,\ F_{n+1}\bmod m)
\]

using \(O(\log n)\) modular multiplication/addition steps. Operands have \(O(\log m)\) bits, so the bit bound is typically:

\[
O(M(\log m)\log n).
\]

This is a different problem from outputting exact \(F_n\), because the modular output has only \(O(\log m)\) bits instead of \(\Theta(n)\) bits.

## 17. Overflow in Fixed Integer Types

A \(w\)-bit integer type represents only a finite range. If a result exceeds that range, the operation can:

- Overflow and wrap around modulo \(2^w\) in unsigned arithmetic.
- Cause undefined behavior or errors depending on the language and data type.
- Be rejected or raise an exception if the library checks for overflow.

Factorials grow very rapidly. With a fixed integer type, only a small number of \(n\) values can be represented accurately. Fibonacci numbers also exceed the limit after a finite index.

If the problem requires exact results for large \(n\), arbitrary-precision integers (big integers) or another representation must be used. If only modular results are needed, perform explicit modulo; never rely on implicit integer-type overflow as a substitute.

## 18. Conversion and Printing Costs

A program may compute a large integer in memory yet still need time to:

1. Convert the internal representation to a decimal string.
2. Format minus signs, delimiters, or layout.
3. Write digits to a file, terminal, or network.

For \(n!\), the number of decimal digits is \(\Theta(n\log n)\). For \(F_n\), the number of decimal digits is \(\Theta(n)\). Thus, writing the entire result alone has lower bounds given by these lengths.

Base conversion cost can depend on divide-and-conquer algorithms, large-integer division, and buffer structures. When reporting running time, state whether conversion and I/O steps are included.

Do not measure integer computation time alone and use it as the complete program time if the application actually must print the result.

## 19. Memory Required for Results and Intermediates

To store a \(b\)-bit integer, \(\Theta(b)\) bits of memory are required.

Therefore:

- Storing \(n!\) requires \(\Theta(n\log n)\) bits.
- Storing \(F_n\) requires \(\Theta(n)\) bits.

Iterative Fibonacci only needs to hold two consecutive numbers, so main arithmetic memory is \(O(n)\) bits besides control variables and buffers.

Sequential factorial can hold the current product and variable \(i\), so main arithmetic memory is \(O(n\log n)\) bits. A product tree may need to keep multiple intermediate products simultaneously; peak memory depends on sequential versus parallel execution.

If an algorithm creates copies of large integers in every operation, temporary memory can be substantially larger. Implementation analysis must count copies and workspace of the big-integer library.

## 20. Why Can Counting Operations Lead to Wrong Conclusions?

Suppose two algorithms both perform \(n\) arithmetic operations:

- Algorithm A adds small 32-bit numbers.
- Algorithm B multiplies integers millions of bits long.

In the bit model, the costs of the two algorithms differ vastly.

Similarly, iterative Fibonacci performs \(O(n)\) additions, yet the \(i\)-th addition operates on numbers with \(\Theta(i)\) bits. Total cost is \(O(n^2)\), not \(O(n)\) bit operations.

A proper analysis must:

1. Determine the length of each operand at each step.
2. Assign cost to the operation according to that length.
3. Sum costs across all steps.
4. Count output size and writing cost.
5. Account for memory of intermediate numbers and copies.

## 21. Input and Output in the Bit Model

Suppose the input is only the number \(n\) encoded in binary. Input size:

\[
m=\Theta(\log n).
\]

If the output is exact \(n!\) or \(F_n\), the output lengths are respectively:

\[
\Theta(n\log n),\qquad\Theta(n).
\]

This is an example of a problem whose output is far longer than its input. An algorithm can require exponential time in the input bit count simply because it must write the result.

If the requirement is only to:

- Check whether \(n!\) is divisible by a fixed number.
- Compute \(F_n\bmod m\).
- Answer a property of the result.

then constructing the entire integer is not necessary. Complexity depends on the actual output required.

## 22. Empirical Measurement with Large Integers

When benchmarking factorial or Fibonacci algorithms, record:

- Index \(n\) and input encoding.
- Bit-length of the result.
- Big-integer library and version.
- Multiplication algorithm used by the library if known.
- Time to compute the integer.
- Time to convert to a decimal string.
- Time to write to a file or output device.
- Peak memory and number of temporary copies.

Separate three measurement intervals:

1. Initialization and reading input.
2. Computing the arithmetic result.
3. Converting and outputting the result.

If measuring only total time, it is hard to know whether cost comes from arithmetic operations, memory allocation, or I/O. When comparing two algorithms, use the same output format and timing convention.

## 23. Common Mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Counting every add/multiply as \(O(1)\) | Operand bit counts grow during computation | Use bit complexity or state word-RAM explicitly |
| Concluding factorial has \(O(n)\) bits | Ignores growth rate of products | Use Stirling or log sum to derive \(\Theta(n\log n)\) |
| Concluding Fibonacci has \(\Theta(\log n)\) bits | Confuses encoding length of index \(n\) with length of \(F_n\) | Use Binet's formula, derive \(\Theta(n)\) bits |
| Calling iterative Fibonacci \(O(n)\) in the bit model | There are \(O(n)\) additions yet operand lengths grow | Sum the \(O(i)\) cost of each addition |
| Ignoring intermediate number lengths | Multiplication can be far more expensive than addition on small numbers | Track bit counts at each step |
| Ignoring result printing cost | Results can be millions of bits long | Account for output length and I/O |
| Relying on overflow for exact computation | Values alter when exceeding data type range | Use big integers or explicit modular arithmetic |
| Using exact arithmetic bounds for modular problems | Modular results are vastly smaller | Analyze modular operand sizes separately |
| Comparing algorithms with different output formats | Conversion and writing costs are not equivalent | Standardize output and measurement method |
| Reporting only time without memory | Large integers and temporary copies can consume lots of RAM | Report storage bits and workspace |

## 24. Procedure for Analyzing an Arithmetic Algorithm

When analyzing factorial, Fibonacci, or other large-integer algorithms:

1. **Identify input encoding.** Is \(n\) given in binary, unary, or a fixed integer type?
2. **Identify output requirements.** Exact integer, decimal string, modulo, or just a property?
3. **Compute result length.** Use logarithms, Stirling, Binet, or appropriate bounds.
4. **Track intermediate sizes.** How does bit-length grow after each loop iteration?
5. **Choose operation model.** What bit costs do addition, multiplication, and division use?
6. **Compute total cost.** Sum costs of individual steps, not just loop counts.
7. **Consider faster algorithms.** What costs can product trees, fast doubling, or fast multiplication reduce?
8. **Compute output lower bound.** One cannot write faster than the explicit result length.
9. **Account for memory.** Include result, intermediates, copies, and workspace.
10. **Check overflow.** Does the data type have enough bits to hold exact results?
11. **Separate conversion and I/O.** Clearly record printing and data transfer time.
12. **Report parameters.** Distinguish value \(n\), input bit count, and output bit count.

## 25. Self-Check Exercises

### Exercise 1

What order does the bit-length of \(n!\) belong to?

**Answer:**

\[
\Theta(n\log n).
\]

### Exercise 2

What order does the bit-length of \(F_n\) belong to?

**Answer:**

\[
\Theta(n).
\]

### Exercise 3

Why does iterative Fibonacci have \(O(n)\) additions yet \(O(n^2)\) bit operations?

**Answer:** Addition at step \(i\) operates on numbers with \(\Theta(i)\) bits, so the total cost is \(\sum_{i=1}^{n}O(i)=O(n^2)\).

### Exercise 4

If input \(n\) is encoded in \(m\) bits, roughly how large can the result length of \(F_n\) be in terms of \(m\)?

**Answer:** Because \(n\) can be around \(2^m\), the length of \(F_n\) can be \(\Theta(2^m)\) bits.

### Exercise 5

An algorithm must output exact \(n!\) in binary. What is the time lower bound merely from writing the result?

**Answer:**

\[
\Omega(n\log n).
\]

### Exercise 6

Why can computing \(F_n\bmod m\) be cheaper than computing exact \(F_n\)?

**Answer:** The modular result needs only \(O(\log m)\) bits; intermediate numbers can be kept within the modulus domain rather than growing to \(\Theta(n)\) bits.

### Exercise 7

If using schoolbook multiplication for two \(b\)-bit numbers, what is the typical time bound?

**Answer:** \(O(b^2)\) bit operations. Fast multiplication algorithms can improve this bound.

## 26. Conclusion

Arithmetic output length is an essential part of algorithm analysis. Stirling's formula shows factorials have \(\Theta(n\log n)\) bits, while Binet's formula shows Fibonacci numbers have \(\Theta(n)\) bits. Therefore, even when an algorithm performs only a linear number of operations, bit cost can still be higher because each operation works on increasingly long integers.

For accurate analysis, distinguish operation counts from costs by operand length; track intermediate number sizes; use \(M(b)\) for large-integer multiplication; and include memory, base conversion, and writing results. Also distinguish binary-encoded input \(n\) from numerical value \(n\), and exact results from modular results. These distinctions enable accurate evaluation of time, memory, and unavoidable limits of arithmetic algorithms.
