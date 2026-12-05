# Why polynomially many additions do not imply polynomial time

In analyzing arithmetic algorithms, we often count operations such as addition, subtraction, multiplication, or division. An algorithm may perform polynomially many arithmetic operations in the input size, yet that **does not automatically prove polynomial running time on a bit computer**. Each operation must process the bits of its operands, and the lengths of intermediate numbers can grow during computation.

For example, adding two \(b\)-bit integers takes time proportional to \(b\) in the standard bit model. If an algorithm performs \(K\) additions and every operand has at most \(B\) bits, the addition cost can be bounded by \(O(KB)\). However, if numbers produced earlier have huge lengths, counting each addition as one unit step hides the costs of reading operands, computing results, and writing results.

Two cases must be distinguished. If an algorithm **uses only addition** on integers provided in explicit binary representation, then a polynomial number of additions in input length also bounds intermediate number lengths polynomially. Yet when an algorithm also has multiplication, exponentiation, operations on fractions, or when the model allows large integers to be processed as a single unit, addition count alone is insufficient to conclude. Every operation and the bit-length of every operand must be analyzed.

This lesson constructs the bit complexity model, analyzes the costs of addition, subtraction, multiplication, division, and GCD; explains intermediate value growth; illustrates with fast exponentiation, rational numbers, and Gaussian elimination; and gives a procedure for converting arithmetic operation counts into bit-time bounds. The goal is to know when an algorithm with polynomially many operations truly runs in polynomial time in input encoding length.

This lesson belongs to the **Bit Complexity** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; while also examining lower bounds, computational hardness, parallel algorithms, I/O costs, and empirical measurement. For arithmetic problems, one must clearly state the computation model, representation length, number encoding, intermediate value sizes, and type of resource being measured. There are no additional notes for this lesson.

## 1. Unit-Cost Arithmetic Model and Bit Model

There are two common ways to analyze algorithms on integers.

### 1.1. Unit-Cost Arithmetic Model

In the unit-cost arithmetic model, each arithmetic operation is counted as one step: addition, subtraction, multiplication, division, comparison, or another operation depending on the model.

This model is convenient when studying algorithm structure, yet implicitly assumes a large integer costs the same to process as a small number. That assumption does not directly reflect how computers store arbitrary-length integers.

For example, if an algorithm adds two 8-bit numbers and two 8-million-bit numbers, both additions are counted as one step in the unit-cost model. On an actual computer, the second addition needs to process substantially more bits.

### 1.2. Bit Model

In the bit model, time is measured by the number of operations on the bits of binary representations. A non-negative integer \(x\) has length:

\[
\ell(x)=
\begin{cases}
1,&x=0,\\
\lfloor\log_2 x\rfloor+1,&x>0.
\end{cases}
\]

For signed integers, one must add the cost of representing the sign according to the encoding convention; this does not change the main asymptotic orders.

A number with a very large value can have many bits. For example, \(x=2^b\) has a large value in \(b\), yet its binary representation needs only \(b+1\) bits. Conversely, an \(N\)-bit number can have a value near \(2^N\).

### 1.3. Input Length

If the input consists of integers \(a_1,\ldots,a_n\), the binary representation length has the form:

\[
L=\Theta\left(
n+\sum_{i=1}^{n}\ell(a_i)
\right),
\]

ignoring delimiters and formatting details.

An algorithm running in polynomial time in \(n\) does not necessarily run in polynomial time in \(L\) if it performs operations whose cost depends on integer length. Conversely, since \(n\le O(L)\) in standard explicit representations, a polynomial bound in \(L\) also bounds the number of input elements.

### 1.4. Arithmetic Complexity and Bit Complexity

- **Arithmetic complexity:** the number of arithmetic operations on objects such as integers or rational numbers.
- **Bit complexity:** the total cost of bit operations to carry out those operations, including processing intermediate data.

An algorithm with \(O(n^3)\) arithmetic operations can have bit complexity much larger than \(O(n^3)\), because each operation may work on numbers with many bits. To prove polynomial bit time, one must bound both the number of operations and operand sizes.

## 2. Cost of Addition and Subtraction

Addition and subtraction are basic operations, yet their time depends on operand length.

### 2.1. Adding Two Binary Numbers

Given two non-negative integers \(a,b\), each with at most \(B\) bits. The algorithm adds from low bit to high bit, maintaining a carry.

~~~text
ADD_BINARY(a, b):
    carry = 0
    result = empty

    for i = 0 to max(bit_length(a), bit_length(b)) - 1:
        s = bit(a, i) + bit(b, i) + carry
        result[i] = s mod 2
        carry = floor(s / 2)

    if carry != 0:
        append carry to result

    return result
~~~

Each bit position requires a constant number of operations. There are \(O(B)\) positions, so:

\[
T_{\text{add}}(B)=O(B).
\]

The result has at most \(B+1\) bits:

\[
\ell(a+b)\le \max(\ell(a),\ell(b))+1.
\]

Therefore, one addition does not increase the result length by more than one bit beyond the longest operand.

### 2.2. Subtracting Two Numbers

Binary subtraction processes bit by bit and maintains a borrow bit. For two \(B\)-bit numbers, time is also:

\[
T_{\text{sub}}(B)=O(B).
\]

If representing signed numbers, the algorithm must handle signs and operand reordering cases, yet complexity remains linear in bit count.

### 2.3. Comparing Two Numbers

To compare two non-negative integers:

1. Compare bit-lengths.
2. If lengths differ, the one with more bits is larger.
3. If lengths are equal, compare from high bit down to low bit.

Worst-case time is \(O(B)\).

Do not treat comparing two arbitrary integers as \(O(1)\) in the bit model. In word-RAM, comparison can be \(O(1)\) if each number fits in one word.

### 2.4. Adding Multiple Numbers

Suppose adding \(n\) integers, each with at most \(B\) bits:

\[
S=\sum_{i=1}^{n}a_i.
\]

The sum value has at most:

\[
B+\lceil\log_2 n\rceil
\]

bits, since \(S<n2^B\).

Sequential addition needs \(n-1\) additions. Each addition works on at most \(O(B+\log n)\) bits, so total bit cost can be bounded by:

\[
O(n(B+\log n)).
\]

If both \(B\) and \(n\) are polynomially bounded in input length, this is polynomial time.

### 2.5. An Algorithm Using Only Addition

Suppose the input consists of numbers with total length \(L\), and the algorithm performs \(K\) additions and uses no other operation to create larger numbers. Each addition increases the maximum operand length by at most one bit. Hence, intermediate number lengths do not exceed:

\[
B_{\max}+K,
\]

where \(B_{\max}\le L\) is the maximum length of an input number.

If \(K=\operatorname{poly}(L)\), intermediate number lengths are also polynomial. Each addition costs linear time in operand length, so total bit cost is polynomial.

This is an important result: **in the explicit-input model, counting additions alone can suffice if the algorithm truly uses only addition and the number of additions is polynomial**.

However, that conclusion cannot be arbitrarily extended to algorithms having multiplication, exponentiation, or other operations that grow bit counts faster.

## 3. Cost of Multiplication

Multiplying two \(B\)-bit numbers is usually more expensive than adding two numbers of the same length.

### 3.1. Schoolbook Multiplication

Multiplying two binary numbers digit by digit resembles long multiplication in decimal:

- For each bit of the first number, form a partial product row.
- Shift the product row by bit position.
- Sum the rows together.

There are \(O(B)\) rows, each \(O(B)\) bits long. The schoolbook algorithm takes time:

\[
\mathcal M(B)=O(B^2).
\]

The result of two \(B\)-bit numbers has at most \(2B\) bits.

### 3.2. Fast Multiplication Algorithms

There are multiplication algorithms faster than \(O(B^2)\), such as Karatsuba and methods based on the Fourier transform. For general analysis, denote \(\mathcal M(B)\) as the cost of multiplying two numbers of length at most \(B\) bits.

The key point is that multiplication cost grows with bit count, not always remaining constant.

### 3.3. Product of Multiple Numbers

If multiplying \(n\) integers of at most \(B\) bits, the product length can reach \(O(nB)\) bits:

\[
\ell\left(\prod_{i=1}^{n}a_i\right)
\le
\sum_{i=1}^{n}\ell(a_i).
\]

If multiplying sequentially, operand size grows at each step. Total cost must be computed from the actual length of each intermediate product.

### 3.4. Repeated Squaring

Squaring a number is a special case of multiplication. If:

\[
x_{i+1}=x_i^2,
\]

then:

\[
\ell(x_{i+1})\approx 2\ell(x_i).
\]

After \(k\) squarings, bit-length can grow as:

\[
\ell(x_k)=\Theta(2^k)
\]

when starting from a suitable number such as \(x_0=2\).

Merely \(k\) multiplications can already produce a number requiring \(\Theta(2^k)\) bits to represent. This is why counting operations without tracking operand sizes can lead to wrong conclusions.

## 4. Division, Remainder, and GCD

Integer division and the Euclidean algorithm also have costs depending on operand lengths.

### 4.1. Integer Division

Dividing two \(B\)-bit integers with long division takes polynomial time in \(B\). A common simple bound is \(O(B^2)\) with a schoolbook implementation.

Fast division algorithms can rely on fast multiplication \(\mathcal M(B)\), typically achieving bounds close to \(O(\mathcal M(B))\) ignoring logarithmic details and specific models.

Do not write arbitrary integer division as \(O(1)\) in the bit model.

### 4.2. Euclidean Algorithm

The Euclidean algorithm computes the greatest common divisor:

~~~text
GCD(a, b):
    while b != 0:
        r = a mod b
        a = b
        b = r

    return a
~~~

The iteration count of Euclid is \(O(B)\), where \(B\) is the maximum bit count of both inputs. Each division/remainder has cost depending on \(B\), so a simple bit bound is polynomial, such as \(O(B^2)\) with schoolbook division.

This is an example where one must distinguish Euclid's iteration count, the cost of each division, and total bit cost.

### 4.3. Reducing Fractions

To reduce a fraction \(a/b\), we compute:

\[
g=\gcd(|a|,|b|)
\]

and divide numerator and denominator by \(g\). Cost depends on the bit counts of numerator, denominator, and division.

If fractions have increasingly large numerators and denominators in an algorithm, one cannot just count GCD calls; those number lengths must be bounded.

## 5. Why Can Intermediate Numbers Grow Rapidly?

The bit-length of intermediate numbers is part of the algorithm state. It is not necessarily bounded by the input length.

### 5.1. Addition Only: Controlled Growth

With addition:

\[
\ell(a+b)\le \max(\ell(a),\ell(b))+1.
\]

After \(K\) chained additions, maximum length increases by at most \(K\) bits over the initial length. Thus, if \(K\) is polynomial in \(L\), intermediate number lengths are also polynomial.

### 5.2. Multiplication: Lengths Add

With multiplication:

\[
\ell(ab)\le \ell(a)+\ell(b).
\]

If both operands are \(B\) bits, the product can be nearly \(2B\) bits. If a number is squared repeatedly, length can double at each step.

### 5.3. Exponentiation

For \(x\ge2\):

\[
\ell(x^e)=\Theta(e\log x).
\]

If exponent \(e\) is binary-encoded, the representation length of \(e\) is only \(\Theta(\log e)\), while output \(x^e\) can need \(\Theta(e)\) bits.

An algorithm with few multiplications may still have to build and output a result of huge size.

### 5.4. Output Also Has a Cost

If the final result has \(B\) bits, merely writing \(B\) bits to the output already requires at least:

\[
\Omega(B)
\]

operations in the bit model.

Therefore, if an algorithm is asked to print a \(2^n\)-bit number, it cannot take polynomial time in \(n\), no matter how few internal arithmetic operations it performs.

## 6. Example: Fast Exponentiation and Output Size

Fast exponentiation computes \(a^e\) by conditional squaring and multiplying:

~~~text
POWER(a, e):
    result = 1
    base = a

    while e > 0:
        if e is odd:
            result = result * base

        base = base * base
        e = floor(e / 2)

    return result
~~~

The algorithm uses \(O(\log e)\) arithmetic multiplications. If each multiplication counts as one step, one might conclude arithmetic complexity is \(O(\log e)\).

Yet bit complexity depends on intermediate number lengths.

### 6.1. Result Size

If \(a\ge2\), the result \(a^e\) has:

\[
\ell(a^e)=\Theta(e\log a)
\]

bits.

If \(e=2^n\), the input representing the exponent needs only \(n+1\) bits, yet the result has:

\[
\Theta(2^n\log a)
\]

bits.

Merely outputting the result takes exponential time in \(n\).

### 6.2. Multiplication on Growing Operands

In the loop, the base variable is squared, causing length to grow rapidly. Therefore total cost is not simply \(O(\log e)\) times a fixed-size multiplication.

If denoting \(\mathcal M(B)\) as the cost of multiplying two \(B\)-bit numbers, total cost must be written in terms of operand length per iteration. A coarse bound can take multiplication count times the cost of the largest multiplication, yet a tighter sum analysis is often needed for a tight bound.

### 6.3. When Does Fast Exponentiation Take Polynomial Time?

If the result has bit-length polynomial in \(L\), and every multiplication is performed on numbers of polynomial length, then the algorithm can run in polynomial bit time.

For example, if \(e\) has a value polynomially bounded in \(L\), then the length of \(a^e\) can also be polynomial in \(L\), provided the length of \(a\) is included in \(L\).

If \(e\) is binary-encoded and can be exponential in \(L\), requiring output of full \(a^e\) can make the problem unsolvable in polynomial time due to output size.

## 7. Rational Numbers and Numerator/Denominator Growth

Rational numbers are represented by a pair of integers:

\[
\frac pq,
\qquad q\ne0.
\]

Representation length depends on the total bit count of numerator \(p\) and denominator \(q\), after choosing representation and reduction conventions.

### 7.1. Adding Two Fractions

We have:

\[
\frac ab+\frac cd
=
\frac{ad+bc}{bd}.
\]

Even if each initial numerator and denominator has \(B\) bits, the computation creates products \(ad\), \(bc\), \(bd\) that can have up to \(O(B)\) bits with a larger constant; after many additions, denominator length can grow.

If denominators are kept as products without reducing, representation size can grow unnecessarily.

### 7.2. Adding Many Fractions

Suppose adding \(n\) fractions with denominators of at most \(B\) bits. If taking the product of all denominators as the common denominator, denominator length can reach \(O(nB)\) bits.

This is still polynomial in \(n\) and \(B\), yet cost is not constant per addition.

### 7.3. Frequent Reduction

GCD can be used to reduce numerator and denominator after operations. Reduction curbs representation growth, yet GCD and division themselves also have bit costs.

Accurate analysis must count cross-multiplication, numerator addition, denominator construction, GCD, division to reduce, and numerator/denominator lengths before/after each step.

### 7.4. Fractions in Algorithms

Algorithms in linear algebra, computational geometry, and optimization can generate many intermediate fractions. A polynomial bound on rational operations leads to a polynomial bit bound only if intermediate numerator/denominator lengths are also polynomially bounded.

## 8. Example: Gaussian Elimination on Integer Matrices

Consider the linear system:

\[
Ax=b
\]

where matrix \(A\) and vector \(b\) have \(B\)-bit integer entries.

Gaussian elimination performs \(O(n^3)\) arithmetic operations on coefficients in the unit-cost arithmetic model. Yet if exact rational numbers are used, intermediate entries can be fractions.

### 8.1. Why Counting \(O(n^3)\) Operations Is Not Enough

An update has the form:

\[
a_{ij}\leftarrow a_{ij}-\frac{a_{ik}}{a_{kk}}a_{kj}.
\]

The computation includes division, multiplication, and subtraction on rational numbers. If numerators/denominators are \(B'\) bits long, operation cost depends on \(B'\).

Thus total bit time cannot be deduced merely by multiplying \(O(n^3)\) by a constant.

### 8.2. Coefficient Growth

Subdeterminants of an integer matrix can be bounded by Hadamard's inequality. If input entries have magnitude at most \(2^B\), the bit-length of subdeterminants can be bounded by a polynomial in \(n\) and \(B\), such as roughly \(O(nB+n\log n)\) under a simple bounding argument.

This shows that intermediate number sizes can be proved polynomial if the algorithm and representation are designed appropriately.

### 8.3. Fraction-Free Methods

Bareiss's algorithm is a fraction-free elimination method using exact divisions to curb unnecessary fraction growth.

The idea is to maintain integer values and perform exact divisions matching determinant structure. This can control intermediate number sizes better than creating unreduced fractions at every step.

### 8.4. Conclusion on Gaussian Elimination

One should not say Gaussian elimination takes \(O(n^3)\) bit time merely because it has \(O(n^3)\) arithmetic operations. One must add input coefficient bit-lengths, intermediate numerator/denominator or integer lengths, multiplication/division/GCD costs, number-growth control methods, output size, and solution representation.

With polynomial intermediate-size bounds, exact Gaussian elimination can be implemented in polynomial bit time. The exact bound depends on arithmetic algorithms and models.

## 9. Polynomial Additions: What Condition Suffices?

The lesson title stresses that polynomially many additions are insufficient to conclude in general. However, we can state a clear sufficient condition for the addition-only case.

### 9.1. Proposition for Addition-Only Algorithms

Suppose:

- Input is in explicit binary representation, with total length \(L\).
- The algorithm creates new numbers only by adding two existing integers.
- The algorithm performs \(K(L)\) additions.
- \(K(L)\) is polynomial in \(L\).
- Reading/writing and control overhead outside additions are also polynomial.

Then the maximum length of intermediate numbers does not exceed:

\[
L+K(L)+O(1).
\]

Each addition costs linear time in operand length, so total bit cost is polynomial in \(L\).

### 9.2. Proof Intuition

Initially all numbers have at most \(L\) bits. Adding two \(B\)-bit numbers produces a result with at most \(B+1\) bits.

After \(K\) additions, the longest dependency path can increase length by at most \(K\) bits. Thus intermediate numbers have at most \(L+K\) bits.

Each addition costs \(O(L+K)\) bit operations. With \(K\) additions, total cost does not exceed:

\[
O(K(L+K)).
\]

If \(K=\operatorname{poly}(L)\), this expression is also polynomial.

### 9.3. Scope of the Proposition

The proposition above does not apply if the algorithm has multiplication or exponentiation; operates on compressed representations or via oracles; output requires expanding a compressed representation into a huge bit string; costs of other operations are omitted; or the model allows a large integer to be treated as one cost unit.

Crucially, do not conclude "polynomially many additions are always insufficient" in every case. With addition-only algorithms and explicit inputs, polynomially many additions actually give a polynomial bit bound. The issue is that addition count does not describe algorithms in general.

## 10. A Counterexample: Few Additions Yet Huge Result

Consider a program receiving number \(n\) in binary and executing:

~~~text
MAKE_HUGE_NUMBER(n):
    x = 2

    repeat n times:
        x = x * x

    y = x + 1
    output y
~~~

After \(n\) squarings:

\[
x=2^{2^n}.
\]

The number \(x\) has \(2^n+1\) bits. The final addition occurs only once, yet must process an operand with \(\Theta(2^n)\) bits. Writing the result also requires \(\Omega(2^n)\) bit operations.

The program has \(n\) multiplications, one addition, and an output exponentially long in \(n\). Reporting only "one addition" or counting additions alone misses the dominant cost. Even when counting \(n+1\) arithmetic operations, the unit-cost model hides operand size growing exponentially.

This example does not say addition itself generates exponentially many bits after polynomially many steps. It is the squaring multiplications that blow up intermediate number size.

## 11. General Bound for Arithmetic Algorithms

A safe analysis views an algorithm as a sequence of operations:

\[
z_1,z_2,\ldots,z_K.
\]

For each operation \(z_i\), record operation type, operand bit-lengths, result bit-length, and bit cost of the operation.

Total time has the form:

\[
T_{\text{bit}}
=
\sum_{i=1}^{K}
C_i(B_{i,1},B_{i,2},\ldots),
\]

where \(B_{i,j}\) is the bit-length of the \(j\)-th operand, and \(C_i\) is the cost of the corresponding operation.

### 11.1. If Every Number Has at Most \(B\) Bits

If the algorithm performs \(A\) additions/subtractions, \(M\) multiplications, \(D\) divisions, and \(G\) GCD operations, a simple bound has the form:

\[
T_{\text{bit}}
=
O\left(
AB+M\mathcal M(B)+D\mathcal D(B)+G\mathcal G(B)
\right),
\]

with \(\mathcal M(B)\), \(\mathcal D(B)\), \(\mathcal G(B)\) being multiplication, division, and GCD costs on \(B\)-bit numbers respectively.

When \(A,M,D,G\) are all polynomial and \(B\) is also polynomial in \(L\), total bit time is polynomial.

### 11.2. If Operand Sizes Vary

If intermediate number lengths grow across steps, one cannot use a fixed \(B\) without proof. We must:

1. Bound the maximum length \(B_{\max}\).
2. Bound the number of operations \(K\).
3. Use the maximum-cost bound per operation, or sum costs by individual length.
4. Add costs of creating, storing, comparing, and outputting results.

If \(B_{\max}\) is exponential in \(L\), total time can be exponential even when \(K\) is polynomial.

## 12. Polynomially Many Operations and Polynomial Bit Time

A common practical conclusion is:

> If an algorithm performs polynomially many arithmetic operations in \(L\), all intermediate integers and rational numbers have bit-length polynomial in \(L\), and each operation has bit cost polynomial in operand length, then the algorithm runs in polynomial bit time in \(L\).

All three conditions must hold together.

### 12.1. Condition 1: Operation Count

We need:

\[
K(L)\le L^c
\]

for a constant \(c\).

### 12.2. Condition 2: Intermediate Size

We must prove:

\[
B_{\max}(L)\le L^d
\]

for a constant \(d\).

This bound can come from operation growth rules, algebraic inequalities, special algorithm structure, determinant or root theorems, or invariant analysis of intermediate numbers.

### 12.3. Condition 3: Operation Cost

We must know the bit cost of addition, subtraction, multiplication, division, GCD, comparison, or specialized operations. If each operation on \(B_{\max}\) bits takes polynomial time, and there are polynomially many operations, total cost is also polynomial.

### 12.4. No Condition Can Be Dropped

- Polynomially many operations yet exponential \(B_{\max}\): insufficient.
- Polynomial \(B_{\max}\) yet exponentially many operations: insufficient.
- Both polynomial yet an operation treated as an oracle with uncontrolled cost: insufficient.

This is a more accurate formulation than saying "the algorithm has polynomially many operations so it runs in polynomial time."

## 13. Comparing Arithmetic Operations

The table below describes common schoolbook bounds typically used for \(B\)-bit integers. Faster algorithms can improve several bounds.

| Operation | Schoolbook bit cost | Typical result length |
|---|---:|---:|
| Read/write number | \(\Omega(B)\) | \(B\) bits |
| Comparison | \(O(B)\) | No new number created |
| Addition | \(O(B)\) | At most \(B+1\) bits |
| Subtraction | \(O(B)\) | At most \(B\) bits by value range |
| Multiplication | \(O(B^2)\) | At most \(2B\) bits |
| Division/remainder | \(O(B^2)\) with long division | Quotient and remainder at most \(O(B)\) bits |
| GCD | Polynomial in \(B\), simple classical bound \(O(B^2)\) | Does not exceed input length |
| Exponentiation \(a^e\) | Depends on multiplication count and product sizes | \(\Theta(e\log a)\) bits when \(a\ge2\) |

The table shows illustrative bounds under schoolbook algorithms; it is not a claim that every implementation achieves these exact bounds.

## 14. Impact on Memory Analysis

Bit complexity also affects space.

If an algorithm stores \(K\) integers, each at most \(B\) bits, storage memory can be:

\[
O(KB)
\]

bits, plus data structure management overhead.

If intermediate integers grow to \(B_{\max}\) bits, memory must be measured in \(B_{\max}\), not just the number of variables.

### 14.1. A Few Variables Can Still Be Huge

A program may use only three variables x, y, z, yet each variable holds a number millions of bits long. Counting variables gives \(O(1)\) words in the unit-cost arithmetic model, yet does not mean bit memory is constant.

### 14.2. Memory and Output

If an algorithm must store a full \(B\)-bit result, output space is at least \(\Omega(B)\) bits. If analysis conventions exclude output memory, this must still be stated clearly and result-writing cost must be counted in time.

### 14.3. Compression Does Not Eliminate Expansion Cost

A large number can be held as a compressed expression like \(2^{2^n}\). If the task is only to return the compressed expression, output can be short. If the task requires printing the full binary representation, expansion cost is exponential.

Therefore, the definition of the output is part of the problem.

## 15. Other Applications

### 15.1. Modular Exponentiation

In cryptography and number theory, one often computes:

\[
a^e\bmod m.
\]

Intermediate values are reduced modulo \(m\), so retained numbers have at most \(O(\log m)\) bits. Binary exponentiation uses \(O(\log e)\) modular multiplications.

If \(e,m\) are binary-encoded, both operation count and operand sizes are polynomial in input length. Thus the algorithm runs in polynomial bit time in the lengths of \(a,e,m\), with appropriate modular multiplication cost.

The difference from non-modular exponentiation is that the result \(a^e\) can be \(\Theta(e\log a)\) bits long.

### 15.2. Extended Euclidean Algorithm

Extended Euclid computes \(g=\gcd(a,b)\) along with coefficients \(x,y\) such that:

\[
ax+by=g.
\]

Bézout coefficients can be signed and must be stored as integers. Their lengths are polynomially bounded in input length; costs of multiplications, divisions, and updates must be counted in bits.

### 15.3. Determinants and Linear Systems

Computing determinants or solving linear systems over integers/rationals requires controlling sizes of subdeterminants, numerators, denominators, and results. Analysis counting matrix operations while ignoring bit counts misses a crucial step.

### 15.4. Exact Computational Geometry

Orientation tests, segment intersection, or determinant sign checks can be executed on large integers. A sign check may require multiplying and adding products. If coordinates have \(B\) bits, intermediate expression length can exceed \(B\); it must be bounded to guarantee bit time.

## 16. Bit Complexity Analysis Procedure

When an algorithm manipulates integers or fractions, follow this procedure:

1. Identify the input encoding: binary, unary, or compressed representation.
2. Let \(L\) be the total input bit-length.
3. List every type of arithmetic operation.
4. Count how many times each operation is executed.
5. Track the bit-length of each operand.
6. Bound the bit-length of intermediate results.
7. Choose appropriate addition, multiplication, division, and GCD algorithms and record costs.
8. Sum total cost across all operations.
9. Compute memory size storing intermediate numbers.
10. Compute result-writing cost.
11. Verify all bounds are polynomial in \(L\).
12. State model assumptions such as word-RAM, bit model, or arithmetic RAM.

An analysis table can take the form:

| Phase | Operation count | Operand length | Bit cost |
|---|---:|---:|---:|
| Data creation | \(K_1\) | \(B_1\) | \(K_1C_1(B_1)\) |
| Update | \(K_2\) | \(B_2\) | \(K_2C_2(B_2)\) |
| Normalization/GCD | \(K_3\) | \(B_3\) | \(K_3C_3(B_3)\) |
| Output | — | \(B_{\text{out}}\) | \(\Omega(B_{\text{out}})\) |

## 17. Common Mistakes

- **Counting each addition as \(O(1)\) in the bit model.** Adding two \(B\)-bit numbers usually needs \(O(B)\) operations.
- **Counting operations without bounding intermediate length.** A small number of multiplications can create numbers with huge bit counts.
- **Assuming polynomially many additions are never enough.** For addition-only algorithms on explicit binary inputs, polynomially many additions also bound intermediate lengths and give polynomial bit time.
- **Generalizing addition-only results to multiplication.** Multiplication can make result length nearly the sum of operand lengths.
- **Ignoring division and GCD costs.** These operations process many bits and do not inherently have constant cost.
- **Treating large integers as a single word.** This is valid only if the model and word limit allow it.
- **Forgetting output writing cost.** A \(B\)-bit output requires at least \(\Omega(B)\) writing time.
- **Using fast exponentiation's multiplication count as a bit bound.** Operand sizes change across iterations.
- **Ignoring fraction numerators and denominators.** Rational values can grow in size even when variable count stays constant.
- **Using the \(O(n^3)\) operation bound of Gaussian elimination as a bit-time bound.** Coefficient lengths and operation costs must be analyzed.
- **Forgetting remainders and comparisons.** Euclid's loop has a bounded step count yet each step still has bit cost.
- **Confusing compressed representation with explicit representation.** Returning a short formula and printing the full number are two different problems.
- **Ignoring big-number memory.** A small number of variables can occupy huge numbers of bits.
- **Failing to state the model.** Unit-cost arithmetic and bit model answer two different questions.

## 18. Self-Check Exercises

1. Distinguish arithmetic complexity from bit complexity.
2. Asymptotically, how many bits does an integer \(x>0\) require to represent?
3. Why does adding two \(B\)-bit numbers take \(O(B)\) time in the bit model?
4. What is the maximum result length of the sum of two \(B\)-bit numbers?
5. If an algorithm only adds \(K\) times on an input of length \(L\), why does intermediate length not exceed \(L+K+O(1)\)?
6. Why does the proposition in question 5 not apply verbatim to multiplication?
7. How much time does multiplying two \(B\)-bit numbers by the schoolbook algorithm require?
8. After \(k\) squarings of \(x_0=2\), how does the bit-length of \(x_k\) grow?
9. Why can a single final addition take exponential time in the huge-number example?
10. Asymptotically, how many bits does \(a^e\) have when \(a\ge2\)?
11. Why does outputting a \(B\)-bit number require at least \(\Omega(B)\) time?
12. On what quantities does the bit cost of the Euclidean algorithm depend?
13. Why is counting \(O(n^3)\) Gaussian elimination operations insufficient?
14. What components of rational numbers must be tracked?
15. How does the fraction-free method help in Gaussian elimination?
16. State three conditions for polynomially many arithmetic operations to imply polynomial bit time.
17. Why can modular exponentiation avoid creating long intermediate numbers like exact exponentiation?
18. Can a program using three big-integer variables consume very large bit memory?
19. When does compressed representation change output cost?
20. Construct a table of operation counts, operand lengths, and bit costs for an arithmetic algorithm you know.

**Answer Hints**

1. Arithmetic complexity counts operations on numbers; bit complexity counts operations on the bits of operands and results.
2. \(\Theta(\log x)\) bits.
3. Each bit position and carry must be processed.
4. At most \(B+1\) bits.
5. Each addition increases maximum length by at most one bit; after \(K\) additions it increases by at most \(K\) bits.
6. Multiplication can make result length equal the sum of operand lengths; repeated squaring can double the bit count at each step.
7. \(O(B^2)\) with schoolbook multiplication.
8. \(\ell(x_k)=\Theta(2^k)\) for \(x_0=2\).
9. Because the final operand already has \(\Theta(2^n)\) bits; the addition and result writing must process those bits.
10. \(\Theta(e\log a)\) bits.
11. Each output bit must be written or transmitted at least once.
12. Iteration count, operand lengths at each iteration, and division/remainder cost.
13. Intermediate coefficients can be large rational numbers; multiplication, division, and normalization costs depend on bit counts.
14. Bit-lengths of numerator, denominator, and GCD reduction cost.
15. Helps control intermediate fraction growth by maintaining integer arithmetic and exact structural divisions.
16. Polynomially many operations; polynomial length of all intermediate numbers; bit cost per operation polynomial in operand length.
17. Each step takes modulo \(m\), so retained numbers have at most \(O(\log m)\) bits.
18. Yes. Variable count does not indicate the number of bits stored in each variable.
19. When the task only needs to keep/return the compressed expression, whereas if the entire bit string must be expanded and written, cost must be paid according to expanded length.
20. The answer should list each operation, count, operand length, and sum the bit costs.

## 19. Key Takeaways

Arithmetic operation count and bit time are two different quantities. Adding two \(B\)-bit numbers typically costs \(O(B)\), schoolbook multiplication costs \(O(B^2)\), and division and GCD also have costs depending on bit counts. Therefore, when an algorithm uses large integers or fractions, intermediate value sizes must be tracked.

There is an exception worth remembering: if inputs are explicitly represented and the algorithm uses only addition, \(K\) additions increase intermediate number lengths by at most \(K\) bits; thus \(K\) polynomial in input length suffices to deduce polynomial bit time. Yet an algorithm with multiplication or exponentiation can generate exponentially long numbers after only polynomially many operations. A polynomial bit-time conclusion is solid only when operation count, intermediate sizes, and per-operation costs are all polynomially bounded in input length.
