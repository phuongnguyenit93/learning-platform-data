# Schoolbook integer multiplication versus Karatsuba multiplication

When multiplying two large integers, the number of multiplications performed in an algebraic formula is not enough to describe the cost. A computer must store the numbers as bits, process individual bits, propagate carries when adding, and produce a result that can be nearly twice as long as the inputs. Therefore, the analysis must be based on the binary representation length of the operands.

The digit-by-digit multiplication learned in school generates roughly \(n^2\) partial products when each operand has \(n\) bits. Summing those products also takes quadratic time, so the time is \(\Theta(n^2)\) in the bit model. Karatsuba's algorithm uses an algebraic identity to replace four multiplications of half-numbers with three multiplications of half-numbers. In return, it performs a few additions, subtractions, and bit shifts of linear cost. Its recurrence relation is:

\[
T(n)=3T(n/2+O(1))+O(n),
\]

from which it follows that:

\[
T(n)=\Theta(n^{\log_2 3})
\approx \Theta(n^{1.585}).
\]

This lesson explains both algorithms from the bit-cost model, proves Karatsuba's formula, solves the recurrence relation, works through a binary number example, and analyzes the conditions affecting implementation performance.

## 1. Learning Objectives

After this lesson, you can:

- Explain why bit-length is the appropriate parameter for analyzing large-integer multiplication.
- Distinguish the unit-cost arithmetic operation model from the bit-cost model.
- Describe schoolbook multiplication using partial products.
- Prove that the schoolbook multiplication algorithm takes \(\Theta(n^2)\) time.
- Split a number into two halves to construct Karatsuba's formula.
- Prove the formula using three multiplications instead of four.
- Set up and solve Karatsuba's recurrence relation.
- Compute the result of a Karatsuba example using binary numbers.
- Analyze numbers with unequal bit-lengths, negative numbers, and base cases.
- Explain the effects of the algorithm switching threshold and memory cost.

## 2. Measuring Integer Size by Bit-Length

### 2.1. Representation Length

For a non-negative integer \(x>0\), the binary representation length is:

\[
\ell(x)=\lfloor\log_2 x\rfloor+1.
\]

The number 0 is defined by convention to have a representation length of 1 bit in standard encoding.

If \(x\) has \(n\) bits, then:

\[
2^{n-1}\le x<2^n.
\]

Two numbers with the same bit count can have very different values, yet they require the same order of bit positions to represent and process.

When multiplying two numbers of at most \(n\) bits, the product has at most \(2n\) bits:

\[
x<2^n,\quad y<2^n
\implies xy<2^{2n}.
\]

Therefore, merely writing the result already requires at least \(\Omega(n)\) time in a model that must output each bit.

### 2.2. Why Not Treat Multiplication as a Constant-Time Operation?

In a simple arithmetic RAM model, an integer addition or multiplication can be assumed to be a unit operation. This assumption is useful when numbers always fit within a fixed-width machine type.

However, if the input contains arbitrary integers of length \(n\) bits, a multiplication does not have constant cost. The machine must process an amount of data growing with \(n\). Bit-level analysis counts operations on bits, lengths of intermediate numbers, and carry-propagation costs.

For example:

- Multiplying two 32-bit numbers has nearly fixed cost on a specific architecture.
- Multiplying two one-million-bit numbers requires a multi-precision arithmetic algorithm of a different order of magnitude.
- When \(n\) grows with input size, complexity in \(n\) properly reflects scalability.

Therefore, in this lesson, \(n\) is the bit-length of the operands, not the numerical value of the operands.

### 2.3. Cost of Addition, Subtraction, and Bit Shifts

Adding two non-negative numbers of at most \(n\) bits scans from the least significant bit to the most significant bit and propagates carries. Each position requires a constant number of operations, so:

\[
T_{\mathrm{add}}(n)=O(n).
\]

Subtracting two non-negative numbers of length at most n, when the result is represented by magnitude with borrow handling, also costs:

\[
T_{\mathrm{sub}}(n)=O(n).
\]

If shifting left by k bits by appending k zero bits to the representation, the operation creating a new copy can take time proportional to the result length. If the representation supports offsets or views, recording a shift can be cheaper; yet when an explicit result must be constructed, the cost of writing the bits still must be counted.

These linear-time additions, subtractions, and bit shifts form the auxiliary overhead in Karatsuba.

## 3. Schoolbook Multiplication

### 3.1. Partial Products Idea

Write two binary numbers:

\[
x=\sum_{i=0}^{n-1}x_i2^i,
\qquad
y=\sum_{j=0}^{n-1}y_j2^j,
\]

where each \(x_i,y_j\) is 0 or 1.

Expanding the product:

\[
xy=
\sum_{i=0}^{n-1}
\sum_{j=0}^{n-1}
x_i y_j 2^{i+j}.
\]

Each pair of bit positions creates a partial product \(x_i y_j\). There are \(n\) choices for i and n choices for j, so the number of partial products is:

\[
n\cdot n=n^2.
\]

Each bit product only needs one AND operation or a constant-cost bit multiplication.

### 3.2. Summing the Partial-Product Rows

The algorithm can be visualized like decimal multiplication learned in school:

1. Take each digit of the second number.
2. Multiply the first number by that digit.
3. Shift the product row according to the digit's position.
4. Add all the rows together.

In binary, each row is shifted by a power of 2. Summing the rows can be performed with a multi-operand adder or sequential additions. There are n rows, each addition processes at most \(O(n)\) bits across the relevant lengths, so the addition part has an \(O(n^2)\) bound.

Combining with the n² partial products:

\[
T_{\mathrm{school}}(n)=O(n^2).
\]

A lower bound for this specific partial-product implementation is \(\Omega(n^2)\), because it generates and processes on the order of \(n^2\) partial products. Hence:

\[
\boxed{T_{\mathrm{school}}(n)=\Theta(n^2).}
\]

This is the complexity of the schoolbook multiplication algorithm. It is not an unconditional lower bound for every integer multiplication algorithm.

### 3.3. Partial Products Example

Consider:

\[
x=1101_2=13,
\qquad
y=1011_2=11.
\]

The bits of y from lowest to highest are 1, 1, 0, 1. The partial product rows are:

\[
\begin{array}{r}
1101\\
11010\\
000000\\
1101000\\
\hline
10001111
\end{array}
\]

Result:

\[
1101_2\cdot1011_2=10001111_2=143.
\]

Here there are only 4 bits per operand, so at most \(4^2=16\) bit products need to be considered.

### 3.4. Pseudocode

A conceptual description of the algorithm is:

    SCHOOL-MULTIPLY(x, y):
        result = 0
        for each bit position j of y:
            if bit j of y is 1:
                result = result + (x shifted left by j)
        return result

The loop has n iterations. Each iteration adds numbers of length at most roughly \(2n\) bits. Thus, the sequential-addition implementation has an \(O(n^2)\) upper bound. Using bit arrays and multi-row addition still yields the same order of work.

## 4. Splitting Numbers into Two Halves

Karatsuba begins by writing each number as a high part and a low part.

Choose \(k\) bits for the low part:

\[
x=a\cdot2^k+b,
\qquad
y=c\cdot2^k+d,
\]

with:

\[
0\le b,d<2^k.
\]

If x and y have roughly n bits and we choose \(k\approx n/2\), then a, b, c, d all have length approximately n/2 bits.

Direct expansion:

\[
\begin{aligned}
xy
&=(a2^k+b)(c2^k+d)\\
&=ac2^{2k}+(ad+bc)2^k+bd.
\end{aligned}
\]

If computing ac, ad, bc, and bd separately, we need four multiplications of numbers around n/2 bits long.

This creates the recurrence:

\[
T(n)=4T(n/2)+O(n),
\]

which still has solution \(\Theta(n^2)\). Merely splitting the problem into smaller halves is not enough to improve the exponent. One must reduce the number of recursive multiplications.

## 5. Karatsuba's Core Idea

### 5.1. Using One Product to Obtain the Sum of Two Cross Products

We need two cross products:

\[
ad+bc.
\]

Instead of computing ad and bc separately, compute:

\[
(a+b)(c+d).
\]

Expand:

\[
(a+b)(c+d)=ac+ad+bc+bd.
\]

Therefore:

\[
\boxed{ad+bc=(a+b)(c+d)-ac-bd.}
\]

Let:

\[
z_2=ac,
\qquad
z_0=bd,
\qquad
z_1=(a+b)(c+d)-z_2-z_0.
\]

Then:

\[
z_1=ad+bc.
\]

We only need three recursive multiplications:

1. \(z_2=ac\).
2. \(z_0=bd\).
3. \((a+b)(c+d)\).

Then use addition and subtraction to recover the cross product.

### 5.2. Recombination Formula

Substitute the three values into the expansion formula:

\[
\boxed{
xy=z_2\cdot2^{2k}+z_1\cdot2^k+z_0.
}
\]

Multiplying by \(2^k\) and \(2^{2k}\) is just a left shift by the corresponding number of bits.

Thus one n-bit multiplication is reduced to three multiplications of size around n/2 bits along with a few linear-time additions, subtractions, and bit shifts.

### 5.3. Why Is the Middle Term Non-Negative?

For non-negative parts a, b, c, d:

\[
z_1=(a+b)(c+d)-ac-bd=ad+bc\ge0.
\]

Therefore, one can perform the subtractions in the stated order using exact integer arithmetic without obtaining a negative result in z1. In an actual implementation, sufficient bits are needed for the sums \(a+b\), \(c+d\), the products, and the intermediate subtractions.

## 6. Step-by-Step Karatsuba Example

Continue multiplying:

\[
x=1101_2=13,\qquad y=1011_2=11.
\]

Each number has 4 bits. Choose \(k=2\), i.e., split each number into two 2-bit groups:

\[
1101_2=11_2\cdot2^2+01_2.
\]

Hence:

\[
a=3,\quad b=1.
\]

Similarly:

\[
1011_2=10_2\cdot2^2+11_2,
\]

so:

\[
c=2,\quad d=3.
\]

Compute the three products:

\[
z_2=ac=3\cdot2=6,
\]

\[
z_0=bd=1\cdot3=3,
\]

\[
(a+b)(c+d)=(3+1)(2+3)=4\cdot5=20.
\]

Hence:

\[
z_1=20-6-3=11.
\]

Combine the result:

\[
\begin{aligned}
xy
&=z_2\cdot2^4+z_1\cdot2^2+z_0\\
&=6\cdot16+11\cdot4+3\\
&=96+44+3\\
&=143.
\end{aligned}
\]

Therefore:

\[
1101_2\cdot1011_2=10001111_2.
\]

The result matches schoolbook multiplication.

## 7. Karatsuba Pseudocode

To present the algorithm, assume x and y are non-negative integers. The BIT-LENGTH function returns the number of bits needed to represent a number.

    KARATSUBA(x, y):
        n = max(BIT-LENGTH(x), BIT-LENGTH(y))

        if n <= threshold:
            return SCHOOL-MULTIPLY(x, y)

        k = floor(n / 2)
        B = 2^k

        a = floor(x / B)
        b = x mod B
        c = floor(y / B)
        d = y mod B

        z2 = KARATSUBA(a, c)
        z0 = KARATSUBA(b, d)
        z1 = KARATSUBA(a + b, c + d) - z2 - z0

        return z2 * 2^(2k) + z1 * 2^k + z0

In actual code, dividing by \(2^k\) is a right shift by k bits and taking the remainder is keeping the low k bits. Both operations can be implemented efficiently on binary representations.

The threshold is a bit count small enough that schoolbook multiplication is faster than continuing to make recursive calls. This threshold is chosen empirically for a specific architecture and library.

## 8. Analyzing Karatsuba's Recurrence Relation

### 8.1. Determining the Cost per Level

For two n-bit operands, Karatsuba performs:

- Three recursive multiplications of length approximately n/2.
- A few additions to compute \(a+b\) and \(c+d\).
- Two subtractions to compute z1.
- A few shifts and additions to combine the result.

The additions, subtractions, and number combination operate on length \(O(n)\), so the cost outside recursive calls is \(O(n)\).

Therefore:

\[
T(n)=3T(\lceil n/2\rceil+1)+O(n)
\]

A small detail is that \(a+b\) and \(c+d\) may need one extra bit compared to each original half. Hence, a tighter recurrence can be written with subproblem size \(\lceil n/2\rceil+1\). The additive constant does not change the asymptotic exponent; when applying the Master theorem, we write it compactly as:

When n is a power of 2, it can be written simply as:

\[
T(n)=3T(n/2)+cn
\]

where c is a constant.

### 8.2. Solving with the Master Theorem

The recurrence has the form:

\[
T(n)=aT(n/b)+f(n)
\]

with:

\[
a=3,\qquad b=2,\qquad f(n)=\Theta(n).
\]

We compute:

\[
n^{\log_b a}=n^{\log_2 3}.
\]

Since:

\[
\log_2 3\approx1.58496
\]

we have:

\[
f(n)=\Theta(n)
=
O(n^{\log_2 3-\varepsilon})
\]

for a constant \(\varepsilon>0\). By the first case of the Master theorem:

\[
\boxed{
T(n)=\Theta(n^{\log_2 3})
\approx\Theta(n^{1.585}).
}
\]

The exponent 1.585 is smaller than 2, so for sufficiently large sizes, Karatsuba has a better growth rate than schoolbook multiplication.

### 8.3. Viewing via the Recursion Tree

At level 0 there is one problem of size n.

At level 1 there are 3 problems of size approximately n/2.

At level 2 there are \(3^2\) problems of size approximately n/4.

After i levels:

- Number of problems: \(3^i\).
- Size of each problem: \(n/2^i\).
- Linear cost at each problem: \(O(n/2^i)\).

Total non-recursive cost at level i is:

\[
O\left(3^i\frac{n}{2^i}\right)
=
O\left(n(3/2)^i\right).
\]

The recursion depth is approximately \(\log_2 n\). At the final level, the number of leaves is:

\[
3^{\log_2 n}=n^{\log_2 3}.
\]

The total cost across levels has the same order as the number of leaves, giving \(O(n^{\log_2 3})\).

## 9. Comparing the Two Algorithms

| Criterion | Schoolbook multiplication | Karatsuba |
|---|---|---|
| Recursive multiplications when halving | 4 | 3 |
| Non-multiplication cost | Linear per row, quadratic total | Linear per call level |
| Recurrence relation | \(4T(n/2)+O(n)\) | \(3T(n/2)+O(n)\) |
| Time | \(\Theta(n^2)\) | \(\Theta(n^{\log_2 3})\) |
| Recursion depth | No recursion needed | \(O(\log n)\) |
| Implementation overhead | Usually low | Higher due to splitting, adding, subtracting, and allocation |
| Suitable size | Small and medium numbers | Large numbers above empirical threshold |

The improvement comes from reducing the number of subproblems from four to three. The extra additions and subtractions have only linear cost, lower than the quadratic multiplication cost of four-way splitting.

## 10. Numbers with Unequal Bit-Lengths

Simple analysis usually assumes both operands have n bits. In practice, lengths can differ.

Let:

- \(p\) be the number of bits of x.
- \(q\) be the number of bits of y.
- Assume \(p\ge q\).

Schoolbook multiplication can be analyzed as:

\[
T_{\mathrm{school}}(p,q)=O(pq)
\]

by generating partial products along the bits of the shorter operand and adding into a sufficiently long result region.

If using Karatsuba, one can pad the shorter number with 0 bits to equalize lengths. However, when the difference is very large, padding to p bits can create many recursive multiplications on halves consisting mostly of zeros.

A practical choice is to split the long number into blocks of size close to the shorter number, multiply each block, and add the shifted results. The exact analysis depends on the chunking strategy. Therefore, one should not directly apply \(\Theta(n^{1.585})\) to two operands of vastly different lengths without stating how they are handled.

## 11. Negative Numbers and Zero

### 11.1. Handling Negative Numbers

A simple approach is to separate sign from magnitude:

\[
x=s_x|x|,
\qquad
y=s_y|y|,
\]

where \(s_x,s_y\in\{-1,+1\}\).

Compute the magnitude product:

\[
p=|x|\cdot|y|
\]

using Karatsuba or the base multiplication algorithm, then assign the sign:

\[
xy=(s_xs_y)p.
\]

Sign handling requires only a constant number of operations beyond the magnitude computation. If using fixed-width or arbitrary-width two's complement representation, integer libraries may use a different implementation, yet magnitude analysis remains the core part.

### 11.2. The Zero Case

If an operand equals 0, the algorithm can return 0 immediately. This is an early-exit case whose time depends on the cost of detecting the zero representation.

When doing worst-case analysis in length n, one must still consider non-zero operands requiring all multiplications to be executed.

## 12. Base Case and Switching Threshold

Karatsuba does not need to recurse down to single bits. When the bit count is below a threshold, schoolbook multiplication is usually faster.

Suppose:

\[
T(n)=
\begin{cases}
\Theta(1), & n\le n_0,\\
3T(n/2)+cn, & n>n_0.
\end{cases}
\]

The value \(n_0\) does not affect the asymptotic exponent when treated as a constant. However, it strongly affects practical performance.

If the threshold is too small:

- There are many recursive calls.
- Time is spent allocating and managing intermediate numbers.
- Dispatching overhead increases.

If the threshold is too large:

- The algorithm falls back to quadratic multiplication on numbers that are still fairly large.
- Part of Karatsuba's benefit is lost.

Big-integer libraries typically benchmark and select the threshold based on machine type, compiler, limb layout, and memory cost.

## 13. Memory Complexity

Time is not the only resource.

The recursion tree depth of Karatsuba is:

\[
O(\log n).
\]

Thus, the call stack alone has logarithmic depth. However, each call may also create intermediate numbers whose lengths are proportional to the current problem size.

If each level keeps multiple copies of intermediate numbers until child calls finish, peak memory can exceed pure stack cost. An implementation that manages temporary storage, reuses buffers, and frees data promptly can reduce this cost substantially.

Therefore, one must distinguish:

- Stack memory: number of recursion levels.
- Memory for intermediate numbers: depends on length and deallocation timing.
- Result memory: at most about \(2n\) bits.
- Input memory: depends on how operands are stored.

One cannot conclude total memory is \(O(\log n)\) merely because recursion depth is \(O(\log n)\).

## 14. Why Can Karatsuba Be Faster Despite Doing More Auxiliary Work?

Schoolbook multiplication mainly performs bit products and row additions. Karatsuba reduces the number of recursive multiplications while adding additions, subtractions, and intermediate numbers.

For small n, the auxiliary overhead can exceed the savings. For large n, the exponent 1.585 causes total work to grow slower than quadratically.

Actual running time can be described roughly as:

\[
T_{\mathrm{school}}(n)\approx c_s n^2,
\]

\[
T_{\mathrm{K}}(n)\approx c_k n^{1.585}+d n
\]

where the constants depend on implementation and hardware. The two cost curves can intersect at a crossover point. Before the crossover, simple multiplication is faster; past the crossover, Karatsuba can win.

The crossover point cannot be deduced from the asymptotic exponent alone. It must be measured across representative bit-lengths in the same execution environment.

## 15. Meaningful Empirical Measurement

For a fair comparison, control the following factors:

- Generate operands with the exact target bit count, avoiding small numbers with many leading zeros.
- Use diverse data sets, including random bit patterns, all-1 bits, and structured patterns.
- Measure multiplication time separately, excluding data generation time if the goal is to measure the multiplier.
- Verify the results of both algorithms with an exact integer comparison.
- Repeat runs many times and use appropriate statistics such as the median.
- Gradually increase bit-length to locate the region where Karatsuba starts paying off.
- Track memory and allocation counts if the implementation creates many intermediate numbers.

Empirical timing does not replace complexity proofs. It helps select thresholds and uncover implementation costs that asymptotic models omit.

## 16. Common Mistakes

- **Measuring n by numerical value.** One must use the number of bits in the representation.
- **Treating a large-integer multiplication as \(O(1)\).** That is an assumption of the unit-cost model, not the bit model.
- **Saying schoolbook multiplication is \(O(n^2)\) without explanation.** One must count partial products and addition cost.
- **Computing four sub-products in Karatsuba.** The goal is to replace four products with three products.
- **Writing the wrong signs in z1.** The correct formula is \((a+b)(c+d)-ac-bd\).
- **Forgetting addition and subtraction costs.** These operations are linear in bit-length.
- **Confusing Karatsuba's exponent.** The exponent is \(\log_2 3\), not \(\log_3 2\).
- **Assuming Karatsuba is always faster.** For small numbers, auxiliary overhead can make it slower.
- **Ignoring unbalanced lengths.** Padding a short number with zeros can cause unnecessary work.
- **Ignoring result bits.** The product can need up to \(2n\) bits.
- **Assuming recursion depth determines total memory.** Intermediate numbers and buffers also consume memory.
- **Using negative numbers without specifying representation.** One must state how signs are separated or two's complement is handled.
- **Treating the \(\Theta(n^2)\) bound of schoolbook multiplication as a lower bound for all multiplication.** It is only a bound for that specific algorithm.

## 17. Self-Check Exercises

### Exercise 1: Bit-Length

A positive integer has 1000 bits. What range does its value lie in?

**Solution.**

\[
2^{999}\le x<2^{1000}.
\]

### Exercise 2: Counting Partial Products

Two binary numbers both have n bits. How many bit products does schoolbook multiplication create?

**Solution.** Each bit of the first number combines with each bit of the second number, so there are \(n^2\) partial products.

### Exercise 3: Schoolbook Multiplication Complexity

Why does schoolbook multiplication take \(\Theta(n^2)\) time?

**Solution.** There are \(\Theta(n^2)\) partial products and summing the product rows also has total cost \(O(n^2)\). The specific algorithm processes on the order of \(n^2\) work, so the time is \(\Theta(n^2)\).

### Exercise 4: Karatsuba Formula

Given \(x=a2^k+b\), \(y=c2^k+d\). Write \(ad+bc\) in terms of the three products \(ac\), \(bd\), \((a+b)(c+d)\).

**Solution.**

\[
ad+bc=(a+b)(c+d)-ac-bd.
\]

### Exercise 5: Computing the Three Products

With \(a=3,b=1,c=2,d=3\), compute \(z_0,z_1,z_2\).

**Solution.**

\[
z_2=ac=6,\quad z_0=bd=3,
\]

\[
z_1=(3+1)(2+3)-6-3=11.
\]

### Exercise 6: Combining the Result

With \(k=2,z_2=6,z_1=11,z_0=3\), what is the product?

**Solution.**

\[
6\cdot2^4+11\cdot2^2+3=96+44+3=143.
\]

### Exercise 7: Solving the Recurrence

Given:

\[
T(n)=3T(n/2)+O(n).
\]

Use the Master theorem to determine the time order.

**Solution.**

\[
n^{\log_2 3}\approx n^{1.585}
\]

is polynomially larger than \(n\). Therefore:

\[
T(n)=\Theta(n^{\log_2 3}).
\]

### Exercise 8: Comparing Exponents

Why does Karatsuba have a better growth order than schoolbook multiplication?

**Solution.** Because \(1.585<2\), so when n is large enough, \(n^{1.585}\) grows slower than \(n^2\), even though constants and auxiliary overhead may make Karatsuba slower at small sizes.

### Exercise 9: Switching Threshold

A library uses schoolbook multiplication below a threshold \(n_0\) and Karatsuba above it. Why is this choice reasonable?

**Solution.** Schoolbook multiplication has low implementation overhead and small constants. Karatsuba has a better exponent yet adds recursion and intermediate-number overhead. The threshold selects the faster algorithm in each size regime.

## 18. Conclusion

In the bit-cost model, large-integer multiplication must be analyzed by operand bit-length. Schoolbook multiplication creates \(n^2\) partial products and takes \(\Theta(n^2)\) time.

Karatsuba splits each number into two halves and uses the identity:

\[
ad+bc=(a+b)(c+d)-ac-bd
\]

to require only three recursive multiplications. The additions, subtractions, and bit shifts have linear cost, leading to the recurrence:

\[
T(n)=3T(n/2)+O(n)
\]

and running time:

\[
T(n)=\Theta(n^{\log_2 3})
\approx\Theta(n^{1.585}).
\]

Karatsuba improves the asymptotic exponent, yet does not necessarily win at every size. A practical implementation must choose a base case, manage intermediate numbers, handle unbalanced lengths, and measure an appropriate switching threshold. When comparing arithmetic algorithms, always state the cost model and bit-length so conclusions have precise meaning.
