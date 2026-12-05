# Euclidean algorithm: iteration count versus total bit cost

The Euclidean algorithm finds the greatest common divisor (GCD) using division with remainder:

\[
\gcd(a,b)=\gcd(b,a\bmod b)
\]

If only counting loop iterations, the algorithm needs \(O(\log b)\) divisions when \(a\ge b>0\). However, for large binary-represented integers, a remainder division is not a free operation: it must process the bits of the dividend and divisor. Therefore, iteration count and total bit operations are two different measures.

With two inputs of at most B bits, classical Euclid performs \(O(B)\) divisions. Using basic binary division and summing costs by operand length at each step, the total bit cost is \(O(B^2)\). Treating each large-integer division as O(1) uses a unit-cost model for arbitrary integers; that model hides the cost of processing the representation.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we analyze correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; while also considering lower bounds, complexity, parallel algorithms, I/O costs, and empirical measurement. This lesson belongs to the **Bit Complexity** chapter and uses Euclid to move from high-level operation counts to costs on the binary representation.

After this lesson, you can:

- Describe the Euclidean algorithm and prove the GCD invariant.
- Prove that the number of remainder divisions is \(O(\log b)\) using the Fibonacci argument.
- Distinguish iteration count, division count, and bit operation count.
- Analyze division cost by the bit-lengths of both operands.
- Explain the \(O(B^2)\) bound of classical Euclid with basic division.
- Compare the unit-cost RAM model with the bit model.
- Evaluate memory, extended Euclid, binary GCD, and fast GCD.
- Design benchmarks distinguishing iteration count from actual running time.

## 1. Binary Inputs and Bit-Length

A non-negative integer x is represented as a bit string. Representation length:

\[
\ell(x)=
\begin{cases}
1,&x=0\\
\lfloor\log_2 x\rfloor+1,&x>0
\end{cases}
\]

For two inputs a and b, let:

\[
B=\max(\ell(|a|),\ell(|b|))
\]

B is the maximum bit-length of an operand; total input length does not exceed \(2B\).

### 1.1. Numerical Value Differs from Representation Length

The number 1,000,000 has a large value yet needs only about 20 bits in binary representation. A 1,000-bit number can have a value around \(2^{1000}\).

Algorithm complexity is typically measured in representation length, not directly in numerical value. An O(a) algorithm can take exponential time in the bit count of a, because \(a\) can be exponential in \(\ell(a)\).

For GCD, the iteration count depends on the logarithm of the smaller value, i.e., linearly on its bit count.

### 1.2. Operand Lengths Shrink Across Steps

At each step, the pair \((a,b)\) is replaced by \((b,r)\), with:

\[
r=a\bmod b,\qquad 0\leq r<b
\]

Therefore:

\[
\ell(r)\leq\ell(b)
\]

The larger operand of the next step is precisely the b of the current step. Operand lengths are non-increasing and eventually drop to 0. This property will help sum the division costs more accurately.

### 1.3. Negative Numbers and the Zero Case

GCD is usually defined as non-negative:

\[
\gcd(a,b)=\gcd(|a|,|b|)
\]

Thus absolute values can be taken before running the algorithm. If b = 0, return |a|. The case \(\gcd(0,0)\) must follow the convention of the application or library; many libraries return 0.

## 2. The Euclidean Algorithm and Correctness

Pseudocode:

    function gcd(a, b):
        a = abs(a)
        b = abs(b)

        while b != 0:
            r = a mod b
            a = b
            b = r

        return a

If b is positive, division with remainder gives:

\[
a=qb+r,\qquad 0\leq r<b
\]

### 2.1. Example

Compute \(\gcd(1071,462)\):

| Step | Division | Remainder |
|---:|---|---:|
| 1 | \(1071=2\cdot462+147\) | 147 |
| 2 | \(462=3\cdot147+21\) | 21 |
| 3 | \(147=7\cdot21+0\) | 0 |

When the remainder equals 0, the last divisor is the GCD:

\[
\gcd(1071,462)=21
\]

### 2.2. GCD Invariant

From:

\[
a=qb+r
\]

if d divides both a and b then d also divides r = a − qb. Conversely, if d divides both b and r then d also divides a = qb + r.

Therefore the two pairs have the same set of common divisors:

\[
\boxed{\gcd(a,b)=\gcd(b,a\bmod b)}
\]

This is the loop invariant.

### 2.3. Termination and Correctness

Each remainder satisfies \(0\le r<b\), so the second number strictly decreases while positive. The algorithm must terminate.

Upon termination, b = 0 and \(\gcd(a,0)=|a|\). By the invariant, the GCD of the final pair equals the GCD of the initial pair. Since a has been normalized to non-negative, the returned value is the correct result.

## 3. Number of Remainder Divisions: The Fibonacci Argument

Start with a ≥ b > 0. Each step produces:

\[
(a_{i+1},b_{i+1})=(b_i,a_i\bmod b_i)
\]

The iteration count is the number of remainder divisions until the remainder equals 0.

### 3.1. Slowest Case

The algorithm makes slow progress when quotients frequently equal 1. Then:

\[
a_i=b_i+r_i
\]

and the next pair is \((b_i,r_i)\). Consecutive Fibonacci pairs produce the remainder sequence that shrinks slowest in order.

Fibonacci sequence:

\[
F_0=0,\quad F_1=1,\quad F_{k+1}=F_k+F_{k-1}
\]

Example sequence:

\[
55,34,21,13,8,5,3,2,1,0
\]

### 3.2. Deriving the Step Count

If the algorithm performs k divisions before stopping, the slowest case requires the smaller initial number to be at least a Fibonacci number whose index is proportional to k. With the convention \(F_1=F_2=1\), we can write:

\[
b\geq F_{k+1}
\]

On the other hand:

\[
F_k=\Theta(\varphi^k),\qquad
\varphi=\frac{1+\sqrt5}{2}
\]

Hence:

\[
k=O(\log b)
\]

Consecutive Fibonacci pairs also show that this bound is achieved in order in the worst case:

\[
\boxed{k=\Theta(\log b)}
\]

If b has B bits then \(b<2^B\), therefore:

\[
\boxed{k=O(B)}
\]

The number of divisions grows linearly with bit-length, even though the numerical value can be very large.

### 3.3. Fibonacci Example

For \(\gcd(55,34)\):

\[
\begin{aligned}
55&=1\cdot34+21\\
34&=1\cdot21+13\\
21&=1\cdot13+8\\
13&=1\cdot8+5\\
8&=1\cdot5+3\\
5&=1\cdot3+2\\
3&=1\cdot2+1\\
2&=2\cdot1+0
\end{aligned}
\]

There are eight divisions. This is the input family that makes the step count near maximum for the bit-length.

## 4. Iteration Count Is Not Total Bit Cost

Each iteration contains the division:

\[
r=a\bmod b
\]

For large integers, division processes many bits. Dividing two 1,000-bit numbers does not have the same cost as dividing two 32-bit numbers in the bit model.

| Measure | What is counted | Euclid |
|---|---|---|
| Iteration count | Number of pair updates | \(O(B)\) |
| Integer division count | Number of remainder-division calls | \(O(B)\) |
| Bit operation count | Work on binary representation | \(O(B^2)\) with basic division |

The statement "Euclid runs in O(log b)" usually refers to the number of remainder divisions or assumes division is a unit operation. For large integers, this assumption must be stated clearly.

### 4.1. Unit-Cost RAM Model

In the simple RAM model, an arithmetic operation on one machine word is counted as O(1). If a and b fit within a w-bit word, hardware division can be viewed as a unit operation.

This model is useful for fixed-width integers. It does not describe the cost of processing arbitrary integers thousands or millions of bits long.

### 4.2. Bit Model

In the bit model, we count operations on individual bits:
- Reading and writing bits.
- Comparing bit strings.
- Binary addition or subtraction.
- Bit shifting.
- Dividing multi-bit numbers.

This model fits when integer length grows with input size.

### 4.3. Coarse O(B³) Bound and Tighter Analysis

If taking an O(B²) bound for every division and multiplying by O(B) iterations, we obtain O(B³). This is a coarse bound because it assumes every division processes two B-bit operands and a B-bit quotient.

In reality, quotient length and operand lengths change across steps. Summing costs by the actual sizes of each division yields a better bound of O(B²).

## 5. Cost of One Binary Division

Consider dividing a by b, with \(a\geq b>0\). Let:

\[
m=\ell(a),\qquad n=\ell(b)
\]

The quotient has at most:

\[
m-n+1
\]

bits.

In binary long division, we align b with each quotient bit position, compare with the temporary remainder, and subtract when appropriate.

### 5.1. Cost Bound by Quotient Length

There are at most \(m-n+1\) quotient positions to process. Each position may require comparing/subtracting over O(m) bits. Thus a bound for basic long division is:

\[
\boxed{D(m,n)=O(m(m-n+1))}
\]

This is the number of bit operations, not machine divisions.

If m and n are nearly equal, the quotient has only a few bits; division may need only a few comparisons/subtractions on O(m)-bit strings, so the cost is O(m).

If m-n is large, the quotient can be long and division is more expensive. However, after taking the remainder, the remainder is smaller than b so the next step processes shorter operands.

### 5.2. Why Expensive Divisions Do Not Repeat at the Same Size

After division:

\[
(a_{i+1},b_{i+1})=(b_i,r_i)
\]

and:

\[
\ell(a_{i+1})=\ell(b_i)
\]

The remainder r_i is smaller than b_i. Therefore a division with a long quotient significantly reduces the size of the larger operand in the next step. Conversely, when sizes are nearly equal and division is cheap, the number of iterations can be larger.

This is the relationship to exploit when summing total cost.

## 6. Total Bit Cost of Classical Euclid

Call the pair at step i \((a_i,b_i)\), with \(a_i\geq b_i>0\). Let:

\[
m_i=\ell(a_i),\qquad n_i=\ell(b_i)
\]

Under basic long division, the cost of step i is:

\[
O(m_i(m_i-n_i+1))
\]

Since the next pair is \((b_i,r_i)\), if a next step remains:

\[
m_{i+1}=n_i
\]

### 6.1. Sum of Length Differences Telescopes

Consider:

\[
\sum_{i=0}^{k-1}(m_i-n_i)
\]

Because \(m_{i+1}=n_i\), the sum telescopes:

\[
\begin{aligned}
&(m_0-n_0)+(m_1-n_1)+\cdots+(m_{k-1}-n_{k-1})\\
&=m_0-n_{k-1}
\end{aligned}
\]

This sum does not exceed B.

The step count k is also O(B) by the Fibonacci argument. Therefore:

\[
\sum_{i=0}^{k-1}(m_i-n_i+1)=O(B)
\]

### 6.2. Summing Costs Across All Steps

Since \(m_i\leq B\):

\[
m_i(m_i-n_i+1)
\leq B(m_i-n_i+1)
\]

Summing over all steps:

\[
\begin{aligned}
T_{\text{bit}}(B)
&=O\left(\sum_i m_i(m_i-n_i+1)\right)\\
&=O\left(B\sum_i(m_i-n_i+1)\right)\\
&=O(B\cdot B)\\
&=\boxed{O(B^2)}
\end{aligned}
\]

Thus with basic binary division and inputs of at most B bits:

- Number of remainder divisions: \(O(B)\).
- Total bit cost: \(O(B^2)\).
- Working memory: \(O(B)\) bits, ignoring auxiliary library buffers.

This is the bound for classical Euclid in the stated arithmetic model. A big-integer library may use a different division algorithm.

## 7. Example of Two Cost Models

Suppose two input numbers have lengths around B bits.

If each division is counted as O(1), we have:

\[
T_{\text{unit}}(B)=O(B)
\]

This is the result in terms of number of divisions.

If counting bit operations and using basic long division:

\[
T_{\text{bit}}(B)=O(B^2)
\]

The two results do not contradict each other because they measure two different types of work.

General principle: when an algorithm iterates operations on objects of changing size, sum the cost by the size at each step rather than merely counting loop iterations.

## 8. Memory

Classical Euclid only needs to keep a constant number of integers:
- current a.
- current b.
- remainder r.
- quotient or temporary division region.

Each number has at most O(B) bits, so working memory is:

\[
\boxed{S(B)=O(B)\text{ bit}}
\]

if updated in place without storing history.

Big-integer libraries usually store integers as fixed-width limbs. A B-bit number needs O(B/w) limbs if each limb holds w bits. Division may require temporary buffers for quotient, remainder, and operand copies.

If storing all (a,b) pairs across O(B) steps, memory can grow to O(B²) bits. Euclid does not need to store history to compute the GCD.

## 9. Extended Euclid and Bézout Coefficients

Extended Euclid finds the GCD along with two integers x,y such that:

\[
ax+by=\gcd(a,b)
\]

This is Bézout's identity.

If:

\[
a=qb+r
\]

and:

\[
bx_1+ry_1=g
\]

then substituting r = a − qb:

\[
ay_1+b(x_1-qy_1)=g
\]

Therefore:

\[
x=y_1,\qquad y=x_1-qy_1
\]

are the coefficients for the pair (a,b).

### 9.1. Pseudocode

    function extended_gcd(a, b):
        if b == 0:
            return (abs(a), sign(a), 0)

        (g, x1, y1) = extended_gcd(b, a mod b)
        q = floor(a / b)

        x = y1
        y = x1 - q * y1

        return (g, x, y)

This pseudocode illustrates non-negative inputs; negative numbers require sign normalization and a consistent division convention.

### 9.2. Modular Inverse

If \(\gcd(a,m)=1\), extended Euclid gives:

\[
ax+my=1
\]

Taking modulo m:

\[
ax\equiv1\pmod m
\]

Therefore x is the modular inverse of a.

### 9.3. Bit Cost

In addition to remainder division, extended Euclid multiplies q by a coefficient and subtracts coefficients. One must account for the bit cost of Bézout coefficients, which have length O(B) in standard analysis for B-bit inputs. With basic arithmetic, the classical variant still has polynomial bit cost and is typically bounded at O(B²).

## 10. Binary GCD and Fast GCD

### 10.1. Binary GCD (Stein)

Binary GCD uses parity checks, bit shifts, and subtraction instead of general division.

Rules:
- \(\gcd(0,b)=|b|\).
- If both a,b are even: \(\gcd(a,b)=2\gcd(a/2,b/2)\).
- If only a is even: \(\gcd(a,b)=\gcd(a/2,b)\).
- If only b is even: \(\gcd(a,b)=\gcd(a,b/2)\).
- If both are odd and a ≥ b: \(\gcd(a,b)=\gcd((a-b)/2,b)\).

Bit shifts on multi-limb numbers and multi-bit subtraction still have costs proportional to operand size. Thus one cannot treat every operation as O(1) in the bit model. Binary GCD can be convenient on some architectures, yet is not automatically faster in every environment.

### 10.2. Lehmer and Half-GCD

Algorithms like Lehmer or half-GCD use leading bits of operands to predict and batch multiple Euclidean transformations. The goal is to reduce the number of times the entire long bit string must be processed.

Let \(M(B)\) be the cost of multiplying two B-bit numbers. Some fast GCD algorithms achieve bounds of the form:

\[
O(M(B)\log B)
\]

under standard assumptions on the multiplication function and division algorithm. One must not assign this bound to the classical Euclidean loop using basic long division.

### 10.3. When Are Fast Variants Needed?

- Numbers of tens or hundreds of bits: classical Euclid is usually sufficient.
- Numbers of thousands or millions of bits: arithmetic cost can dominate.
- Big-integer libraries can automatically select algorithms by operand size.
- Cryptographic applications may require constant-time stability and data-independent security beyond worst-case complexity.

## 11. Upper Bounds, Lower Bounds, and Other Algorithms

The O(B²) bound is an upper bound for classical Euclid in the bit model with basic division. It does not prove that every GCD algorithm requires \(\Omega(B²)\).

One must distinguish:

- "Classical Euclid takes O(B²) bit operations" — bound for one algorithm.
- "There is a faster GCD algorithm" — result about another variant.
- "Every GCD algorithm requires at least L(B)" — lower-bound claim, requiring its own proof.

Even reading two B-bit inputs requires \(\Omega(B)\) cost in the standard bit/byte reading model. Yet the input-reading bound does not imply an \(\Omega(B²)\) bound.

## 12. Lessons for Other Large-Integer Operations

### 12.1. Modular Exponentiation

Computing \(a^e\bmod m\) by squaring and multiplying has O(log e) iterations. However, each modular multiplication on B-bit numbers has cost depending on B. With basic multiplication, multiplying two B-bit numbers takes O(B²) bit operations; modular reduction also has its own cost.

One cannot report only the multiplication count while ignoring operand lengths.

### 12.2. Fractions

When adding or multiplying fractions, numerators and denominators can grow in bit-length. Calling GCD to reduce has cost depending on the lengths of intermediate numbers.

An algorithm with O(n) fraction operations can still take more than O(n) bit operations if integers grow in size at each step.

### 12.3. Large Integer Sequences

A sequence may require O(n) additions, yet the bit count of the n-th element grows as n or faster. Analysis must track operation counts, operand lengths, result size, and total cost across steps.

### 12.4. Combinatorial Counting

Factorials, combinations, and Catalan numbers have large values. Algorithms computing them must account for result bit counts and large-integer multiplication/division costs, not just loop counts.

## 13. Empirical Measurement of the Euclidean Algorithm

Benchmarks help test implementations and understand the impact of big-integer libraries, yet do not replace bound proofs.

### 13.1. Recording Separate Metrics

Record:
- Number of remainder divisions.
- Bit-lengths of a and b at the start of each step.
- Bit-lengths of quotient and remainder.
- Total time.
- Peak memory.
- Big-integer library version.

This distinguishes many cheap iterations from few iterations with expensive divisions.

### 13.2. Input Suites

Use multiple groups:
- Two random numbers of the same bit-length.
- Two numbers with a large length disparity.
- Two consecutive Fibonacci numbers.
- One number a multiple of the other.
- One input equal to 0.
- Two numbers with a large GCD.
- Two numbers with many limbs.

Consecutive Fibonacci pairs generate near-maximum iteration counts for a given bit-length.

### 13.3. Timing

Repeat multiple times with a fixed seed and report the median or percentiles. Record hardware configuration, compiler/library versions, and system load if comparisons are needed.

Time is also affected by caches, memory allocation, input parsing, and library optimizations.

### 13.4. Do Not Overclaim

- Running fast on random numbers does not prove fewer worst-case iterations.
- Binary GCD being faster on one machine does not prove it is better on every architecture.
- Near-quadratic timing growth in a benchmark is not a proof of O(B²) or \(\Omega(B²)\).

## 14. Parallelism and I/O

A single GCD pair has sequential dependence because the next step needs the remainder of the current step:

\[
(a_{i+1},b_{i+1})=(b_i,a_i\bmod b_i)
\]

One cannot arbitrarily split the iterations of the same pair into independent tasks. Fast GCD algorithms can batch multiple steps into block transformations.

If computing GCD for many independent pairs, each pair can be distributed to a worker. Total work is the sum of costs across all pairs; wall-clock time depends on worker count, input-size distribution, memory, and coordination overhead.

If numbers are read from files or databases, separate the costs of reading, parsing, computing GCD, and writing results. A benchmark measuring only the GCD loop does not reflect full system throughput.

## 15. Procedure for Bit Complexity Analysis

When analyzing a large-integer algorithm:

1. **Identify representation.** Binary, decimal, machine words, or multi-limb?
2. **Define size.** Use bit count B or total representation length.
3. **Count high-level operations.** How many loops, divisions, multiplications, and comparisons?
4. **Track operands.** How do bit-lengths change across steps?
5. **Choose model.** Unit-cost RAM, word-RAM, or bit model?
6. **Analyze each operation.** What are the costs of addition, subtraction, multiplication, division, modulo, and comparison?
7. **Sum total cost.** Exploit shrinking sizes rather than multiplying by a coarse bound.
8. **Analyze memory.** Bits that must be kept, temporary buffers, and history.
9. **Account for I/O.** Reading, parsing, and writing data if relevant.
10. **Verify implementation.** Check whether the library uses fixed integers or big integers.
11. **Measure empirically.** Record iteration counts, operand sizes, and time.
12. **State conditional bounds.** Clearly state model, arithmetic algorithms, and assumptions.

## 16. Self-Check Exercises

### Exercise 1: Number of Divisions

Euclid starts with a ≥ b > 0. How does the worst-case number of remainder divisions grow as a function of b?

**Answer:** \(O(\log b)\), because consecutive Fibonacci pairs produce the sequence shrinking slowest in order.

### Exercise 2: Bit-Length

If b has B bits, what is the bound on the number of iterations in terms of B?

**Answer:** \(O(B)\), because \(\log b=O(B)\).

### Exercise 3: GCD Invariant

Why does \(\gcd(a,b)=\gcd(b,a\bmod b)\)?

**Answer:** From \(a=qb+r\), common divisors of a,b divide r; common divisors of b,r divide a. Both pairs have the same set of common divisors.

### Exercise 4: Quotient Length

If a has m bits, b has n bits, and a ≥ b, at most how many bits can the quotient have?

**Answer:** \(m-n+1\) bits.

### Exercise 5: Total Bit Cost

With basic long division, what is the total bit-cost bound of classical Euclid on B-bit inputs?

**Answer:** \(O(B^2)\), obtained by summing costs according to quotient length and the telescoping property of operand lengths.

### Exercise 6: Coarse O(B³) Bound

Why is multiplying O(B²) per division by O(B) iterations a coarse bound?

**Answer:** It assumes every division has two B-bit operands and a B-bit quotient. In reality, quotient and operand lengths shrink across steps.

### Exercise 7: Fibonacci

Why are consecutive Fibonacci pairs bad for iteration count?

**Answer:** Consecutive quotients mostly equal 1, so remainders shrink according to the Fibonacci sequence.

### Exercise 8: Unit-Cost Model

If treating arbitrary-integer division as O(1), what are we ignoring?

**Answer:** The cost of reading, comparing, shifting, and processing the operand bits.

### Exercise 9: Memory

Euclid keeps a constant number of B-bit integers. What is the working memory?

**Answer:** O(B) bits, excluding history.

### Exercise 10: Extended Euclid

If \(ax+my=1\), what does x mean modulo m?

**Answer:** x is the modular inverse of a because \(ax\equiv1\pmod m\).

### Exercise 11: Binary GCD

If a and b are both even, what relation holds?

**Answer:** \(\gcd(a,b)=2\gcd(a/2,b/2)\).

### Exercise 12: Parallelism

Can the Euclidean iterations of the same pair be run independently in parallel?

**Answer:** Not directly, because the next step depends on the remainder of the previous step. Multiple independent pairs can run in parallel.

### Exercise 13: Benchmark

Why use consecutive Fibonacci pairs when measuring iteration counts?

**Answer:** They produce cases with near-maximum iterations for a given bit-length.

### Exercise 14: Lower Bound

Does Euclid's O(B²) upper bound prove that every GCD algorithm requires \(\Omega(B²)\)?

**Answer:** No. That is an upper bound for one specific algorithm; fast GCD algorithms can do better.

## 17. Key Takeaways

Euclid maintains the invariant:

\[
\gcd(a,b)=\gcd(b,a\bmod b)
\]

and terminates when the remainder equals 0. The Fibonacci argument shows that the worst-case number of remainder divisions is \(\Theta(\log b)\), i.e., O(B) when the smaller operand has B bits.

Iteration count is not total bit cost. Large-integer division processes many bits and has cost depending on operand and quotient lengths. With basic long division, the cost of step i can be bounded by \(O(m_i(m_i-n_i+1))\). Because operand lengths shrink across steps and the sum of length differences telescopes, the total bit cost of classical Euclid is O(B²).

The results O(B) divisions and O(B²) bit operations do not conflict; they measure two different kinds of work. The unit-cost RAM model suits integers fitting in one machine word, whereas the bit model suits large integers whose length grows with the input.

Extended Euclid updates Bézout coefficients; binary GCD replaces division with shifts and subtraction; Lehmer or half-GCD batch multiple steps to handle very large numbers. When analyzing or benchmarking, state clearly the variant, bit-length, arithmetic model, memory, and I/O. Never turn an upper bound of one algorithm into a lower bound for the entire GCD problem.
