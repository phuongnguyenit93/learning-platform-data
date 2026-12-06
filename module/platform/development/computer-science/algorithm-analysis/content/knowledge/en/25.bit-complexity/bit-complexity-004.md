# Multiplication cost recurrence when splitting operands

## Multiplication cost recurrence when splitting operands

When multiplying two large integers, the cost cannot always be viewed as a single constant-time operation. If each operand has n bits, addition typically takes linear time in n, whereas multiplication depends on the algorithm used. One way to design multiplication is to split each operand into smaller blocks, perform several recursive multiplications on those blocks, and then combine the results.

This splitting creates a recurrence relation. If each call of size n spawns a subcalls of size approximately n/b and the splitting, addition, subtraction, shifting, and combining steps cost \(\Theta(n^d)\), we have the form:

\[
T(n)=aT(n/b)+\Theta(n^d)
\]

For binary-represented integer multiplication, the processing outside recursive multiplications is typically linear, i.e., \(d=1\). Halving via direct multiplication produces four sub-multiplications:

\[
T(n)=4T(n/2)+\Theta(n)
\]

This recurrence yields \(\Theta(n^2)\) time. Karatsuba uses an algebraic identity to need only three sub-multiplications:

\[
T(n)=3T(n/2)+\Theta(n)
\]

Thus the time decreases to \(\Theta(n^{\log_2 3})\), approximately \(\Theta(n^{1.585})\).

This lesson belongs to the **Bit Complexity** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module studies correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; while also incorporating lower bounds, computational hardness, parallel algorithms, I/O costs, and empirical measurement. Bit-level analysis is especially important for large integers: the number of arithmetic operations and the cost of executing each operation are two distinct quantities.

After this lesson, the learner can:

- Identify the size n as the bit-length of the operands.
- Distinguish the costs of addition, subtraction, shifting, and multiplication of large integers.
- Set up a recurrence when splitting each operand into parts.
- Explain why direct halving multiplication produces four sub-multiplications.
- Derive Karatsuba's recurrence from its algebraic identity.
- Solve recurrences using recursion trees and the Master theorem.
- Understand the impact of the number of subcalls, the size of each subcall, and the combination cost.
- Handle odd lengths, operands of unequal length, and base cases.
- Compare bit complexity with a RAM model having constant-cost arithmetic operations.
- Read and evaluate time bounds of large-integer multiplication algorithms.

## 1. Why Analyze Multiplication by Bit-Length?

In a simple RAM model, we often treat adding, multiplying, and comparing two machine numbers as O(1) operations. This assumption fits when all values fit within a fixed-length machine word.

However, arbitrary integers can be thousands or millions of bits long. Multiplying two such numbers must read and process many bits, producing a result longer than the inputs. Therefore, treating multiplication as O(1) hides the actual cost and can invalidate the analysis of a larger algorithm.

**Bit complexity** measures time in the number of bits that must be processed, typically denoting n for the bit-length of each operand.

### 1.1. Bit-Length Differs from Numerical Value

A non-negative integer x has bit-length:

\[
\ell(x)=
\begin{cases}
1,&x=0\\
\lfloor\log_2x\rfloor+1,&x>0
\end{cases}
\]

If x has n bits, then:

\[
2^{n-1}\le x<2^n
\]

The representation length is n, even though the value of x can be very large. Algorithm analysis must be based on n, not directly on the value x.

For example, the number \(2^{1000}\) has a huge value yet needs only 1001 bits in binary representation. A number with thousands of decimal digits also has a bit-length proportional to the number of digits.

### 1.2. Result Length of Multiplication

If both x and y have at most n bits, we have:

\[
0\le xy<2^{2n}
\]

Therefore, the product has at most 2n bits. Constructing and storing the result also requires processing bits on the order of n.

### 1.3. Basic Operations on n-Bit Numbers

With standard binary representation:

| Operation | Typical bit cost |
|---|---:|
| Reading or scanning n bits | \(\Theta(n)\) |
| Comparing two n-bit numbers | \(O(n)\), worst case |
| Adding two n-bit numbers | \(\Theta(n)\) |
| Subtracting two n-bit numbers | \(\Theta(n)\) |
| Left shifting by a known bit count | Can be O(1) if only changing representation offset; O(n) if a copy must be created |
| Schoolbook multiplication | \(\Theta(n^2)\) |

The exact cost depends on the representation and the operations counted. When analyzing a multiplication algorithm, we typically use a bit array or machine words and count splitting, addition, subtraction, and combination as O(n).

## 2. Integer Multiplication by the Schoolbook Method

Given two non-negative integers x and y, each with n bits. Schoolbook multiplication generates partial products and adds them together.

If:

\[
y=\sum_{i=0}^{n-1}y_i2^i
\]

with \(y_i\in\{0,1\}\), then:

\[
xy=\sum_{i=0}^{n-1}y_i(x2^i)
\]

Each bit \(y_i\) determines whether to add a shifted copy of x to the sum. There are n bit positions; each addition can process O(n) bits. Therefore:

\[
T_{\text{school}}(n)=O(n^2)
\]

An argument counting pairs of bit positions gives a \(\Theta(n^2)\) bound in the basic bit-operation model.

### 2.1. Matrix of Bit Products

Multiplication can be viewed as forming at most \(n^2\) products between a bit of x and a bit of y. These products are summed column-wise with carry handling.

The number of bit operations grows with the number of position pairs:

\[
1+2+\cdots+n=\frac{n(n+1)}2=\Theta(n^2)
\]

Hence the schoolbook algorithm has quadratic complexity in bit-length.

### 2.2. This Is the Baseline

Divide-and-conquer algorithms improve multiplication by reducing the number of sub-multiplications. They still must perform additions, subtractions, and block combinations. The goal is to reduce total recursive cost by more than the added auxiliary cost.

## 3. Splitting Operands into Two Halves

Let \(m=\lceil n/2\rceil\). We split each number into a high part and a low part:

\[
x=x_1 2^m+x_0
\]

\[
y=y_1 2^m+y_0
\]

Where \(x_0,y_0\) contain at most m low bits; \(x_1,y_1\) are the remaining parts. If n is even, each part has roughly n/2 bits.

Multiplying the two expressions:

\[
\begin{aligned}
xy
&=(x_1 2^m+x_0)(y_1 2^m+y_0)\\
&=x_1y_1 2^{2m}
 +(x_1y_0+x_0y_1)2^m
 +x_0y_0
\end{aligned}
\]

To compute the product, we need four products of the smaller parts:

\[
x_1y_1,\quad x_1y_0,\quad x_0y_1,\quad x_0y_0
\]

Each product has operands roughly n/2 bits long.

### 3.1. Work Outside the Sub-Multiplications

After obtaining the four products, the algorithm must:

- Add the two cross products \(x_1y_0\) and \(x_0y_1\).
- Left-shift the products by m or 2m bits.
- Add the three components to form the result.

Each intermediate number has O(n) bits. A constant number of additions or subtractions on O(n)-bit numbers costs O(n) time. If shift operations must create new data, the cost is also O(n). Total non-recursive work is O(n).

### 3.2. Recurrence of Direct Halving Multiplication

There are four multiplication calls of size roughly n/2 and linear combination work:

\[
\boxed{T(n)=4T(n/2)+O(n)}
\]

When n is a power of 2 and the base case is T(1)=\(\Theta(1)\), we can write:

\[
T(n)=4T(n/2)+cn
\]

where c is a positive constant.

This is the recurrence describing a specific recursive algorithm. It is not the recurrence of loop-based schoolbook multiplication, even though the asymptotic result is the same.

## 4. Solving Recurrences with a Recursion Tree

A recursion tree represents subcalls at each level.

With:

\[
T(n)=aT(n/b)+f(n)
\]

each node spawns a children, each child of size roughly n/b. At level i:

- There are \(a^i\) calls.
- Each call processes data of size \(n/b^i\).
- The cost outside child calls at each node is \(f(n/b^i)\).

If \(f(n)=\Theta(n^d)\), the total cost at level i is:

\[
a^i\Theta\left((n/b^i)^d\right)
=\Theta\left(n^d(a/b^d)^i\right)
\]

The cost of the entire tree depends on the ratio \(a/b^d\).

### 4.1. Number of Recursion Levels

We continue dividing the size by b until reaching the base size n0:

\[
\frac{n}{b^h}\approx n_0
\]

Hence:

\[
h=\Theta(\log_b n)
\]

For fixed b, the tree height is \(\Theta(\log n)\).

### 4.2. Number of Leaves

Each node spawns a children, so the number of leaves at the final level is approximately:

\[
a^h
=a^{\log_b n}
=n^{\log_b a}
\]

If each leaf has constant cost, the total leaf cost is:

\[
\Theta(n^{\log_b a})
\]

This is the origin of the exponent \(\log_b a\) in the Master theorem.

### 4.3. Applying to Four Sub-Multiplications

For direct halving multiplication:

\[
T(n)=4T(n/2)+\Theta(n)
\]

We have a=4, b=2, and d=1. The ratio is:

\[
\frac{a}{b^d}=\frac42=2>1
\]

The cost across levels increases toward the leaves; the total is dominated by the number of leaves:

\[
n^{\log_2 4}=n^2
\]

Therefore:

\[
\boxed{T(n)=\Theta(n^2)}
\]

Splitting operands makes subproblems smaller, yet four subcalls keep the total work quadratic.

## 5. Master Theorem for Divide-and-Conquer Recurrences

For the standard recurrence:

\[
T(n)=aT(n/b)+\Theta(n^d)
\]

where a≥1, b>1, and d≥0 are constants, we compare the exponent \(\log_b a\) with d.

| Condition | Asymptotic solution |
|---|---|
| \(a<b^d\) | \(\Theta(n^d)\) |
| \(a=b^d\) | \(\Theta(n^d\log n)\) |
| \(a>b^d\) | \(\Theta(n^{\log_b a})\) |

This table applies to the standard recurrence form under the corresponding regularity assumptions. When the auxiliary part is O(n) and a,b are fixed as in the multiplication examples here, the cases above can be used directly.

### 5.1. Meaning of the Three Cases

- If \(a<b^d\), the combination cost at each level dominates total time.
- If \(a=b^d\), every level has the same order of cost, and there are \(\Theta(\log n)\) levels.
- If \(a>b^d\), the number of subcalls grows faster than size shrinks; leaf cost dominates.

### 5.2. Why Does the Number of Subcalls Matter?

Reducing the size of each subproblem is not enough to guarantee a faster algorithm. One must look simultaneously at:

1. How many subcalls a are there?
2. By what factor b does each call shrink the size?
3. What order n^d does the work outside subcalls have?

Those are the three components determining the solution to the recurrence.

## 6. Reducing Sub-Multiplications: Karatsuba's Idea

Direct halving multiplication uses four sub-multiplications. Karatsuba observed that the two cross products can be recovered from a single additional product.

Still write:

\[
x=x_1 2^m+x_0,\qquad
y=y_1 2^m+y_0
\]

Define three products:

\[
z_2=x_1y_1
\]

\[
z_0=x_0y_0
\]

\[
z_1=(x_1+x_0)(y_1+y_0)
\]

Expand the third product:

\[
z_1=x_1y_1+x_1y_0+x_0y_1+x_0y_0
\]

Deduce the sum of the two cross products:

\[
x_1y_0+x_0y_1=z_1-z_2-z_0
\]

Substitute into the product formula:

\[
\boxed{
xy=z_2 2^{2m}+(z_1-z_2-z_0)2^m+z_0
}
\]

Only three recursive multiplications are needed: z2, z0, and z1.

### 6.1. Why Is This Identity True?

We have:

\[
\begin{aligned}
z_1-z_2-z_0
&=(x_1+x_0)(y_1+y_0)-x_1y_1-x_0y_0\\
&=x_1y_0+x_0y_1
\end{aligned}
\]

This is precisely the sum of the two cross products in the expansion of xy. Therefore the combination expression recovers the original product accurately.

### 6.2. Pseudocode Algorithm

    Karatsuba(x, y):
        if operand bit-length is below threshold:
            return schoolbook multiplication

        m = ceil(max(bit_length(x), bit_length(y)) / 2)
        x1, x0 = split x at bit position m
        y1, y0 = split y at bit position m

        z2 = Karatsuba(x1, y1)
        z0 = Karatsuba(x0, y0)
        z1 = Karatsuba(x1 + x0, y1 + y0)

        cross = z1 - z2 - z0
        return (z2 shifted left by 2m bits)
                 + (cross shifted left by m bits)
                 + z0

The additions, subtractions, and combination lie outside the three recursive calls. Each operation processes numbers with O(n) bits, so the auxiliary part costs O(n).

### 6.3. Operand Length in the Third Call

If x1 and x0 have m bits, the sum \(x_1+x_0\) can require m+1 bits. Similarly for \(y_1+y_0\).

If padding high parts to m bits so the three sub-multiplications use a uniform size, a tighter recurrence bound is:

\[
T(n)=2T(\lceil n/2\rceil)+T(\lceil n/2\rceil+1)+O(n)
\]

A difference of a few bits does not change the asymptotic exponent. We usually write the standard form:

\[
\boxed{T(n)=3T(n/2)+O(n)}
\]

and can prove the result by bounding the subproblem sizes within n/2+O(1).

## 7. Solving Karatsuba's Recurrence

With:

\[
T(n)=3T(n/2)+\Theta(n)
\]

we have:

- a=3.
- b=2.
- d=1.
- \(\log_2 3\approx1.585\).

Since:

\[
3>2^1
\]

we are in the third case of the Master theorem:

\[
\boxed{T(n)=\Theta(n^{\log_2 3})}
\]

And:

\[
n^{\log_2 3}\approx n^{1.585}
\]

This is a slower growth order than the n² of direct halving multiplication.

### 7.1. Karatsuba Recursion Tree

At level i:

- There are \(3^i\) calls.
- Each call has size approximately \(n/2^i\).
- The auxiliary work of each call costs O(n/2^i).

Total auxiliary work at level i:

\[
O\left(3^i\frac{n}{2^i}\right)
=O\left(n(3/2)^i\right)
\]

This cost increases with i. The depth is \(\Theta(\log_2 n)\), and the number of leaves is:

\[
3^{\log_2 n}=n^{\log_2 3}
\]

Total time is dominated by the number of leaves, giving \(\Theta(n^{\log_2 3})\).

### 7.2. Direct Comparison of the Two Recurrences

| Algorithm | Number of sub-multiplications | Size of each subproblem | Auxiliary work | Time |
|---|---:|---:|---:|---:|
| Direct halving | 4 | around n/2 | O(n) | \(\Theta(n^2)\) |
| Karatsuba | 3 | around n/2 | O(n) | \(\Theta(n^{\log_2 3})\) |

Reducing from four to three subcalls changes the time exponent, even though both halve the operands.

## 8. Generalizing the Multiplication Recurrence

Consider an algorithm splitting operands into b blocks of size around n/b. If the algorithm requires a sub-multiplications and the addition, subtraction, shifting, interpolation, or combination steps cost \(\Theta(n^d)\), the recurrence has the form:

\[
\boxed{T(n)=aT(n/b)+\Theta(n^d)}
\]

For adding and combining integer blocks, d is typically 1. Other algorithms may have higher auxiliary costs, so d must be determined from the specific combination method.

### 8.1. Do Not Count Multiplications Alone

An algorithm with fewer sub-multiplications is not necessarily faster if the combination step is too expensive. For example, if the auxiliary work grows to \(\Theta(n^2)\), it can dominate the entire running time.

When comparing two algorithms, one must record in full:

- Number of recursive multiplications.
- Bit-length of each sub-operand.
- Number of additions and subtractions.
- Shifting or copying costs.
- Result combination cost.
- Threshold to switch to the base algorithm.

### 8.2. Examples of Recurrence Forms

| Recurrence | Result | Remark |
|---|---|---|
| \(2T(n/2)+\Theta(n)\) | \(\Theta(n\log n)\) | Same-order cost per level |
| \(3T(n/2)+\Theta(n)\) | \(\Theta(n^{\log_2 3})\) | Karatsuba |
| \(4T(n/2)+\Theta(n)\) | \(\Theta(n^2)\) | Direct halving |
| \(8T(n/2)+\Theta(n^2)\) | \(\Theta(n^3)\) | Leaf cost dominates |
| \(2T(n/2)+\Theta(n^2)\) | \(\Theta(n^2)\) | Combination step dominates |

These examples illustrate how the number of calls and the auxiliary part jointly determine the result. One should not assign a complexity to an algorithm from the subcall count alone while ignoring the rest.

## 9. Odd Lengths, Unbalanced Operands, and Base Cases

Halving formulas often write n/2 for ease of analysis. In real programs, bit-lengths can be odd and the two operands can have different lengths.

### 9.1. Odd Lengths

If n is odd, choose:

\[
m=\lceil n/2\rceil
\]

One part has m bits and the remaining part has at most m bits. Leading zeros can be padded so the blocks have the same length.

The subcall size is then \(\lceil n/2\rceil+O(1)\). The number of levels remains O(log n), and the asymptotic solutions are unchanged.

### 9.2. Two Operands of Different Lengths

Suppose x has p bits and y has q bits, with p≥q. One can:

- Pad the shorter operand with leading zeros to use the same size.
- Split according to the largest length and handle zero blocks.
- Use an unbalanced algorithm if the length difference is large.

If padding increases the size from q to p, the cost must be evaluated in terms of p. In many cases, bounding by the maximum length \(n=\max(p,q)\) is a simple upper bound, yet it may not be tight if one operand is much shorter.

### 9.3. Base Case

Recursion must stop when operands are sufficiently small. A fixed threshold n0 can use schoolbook multiplication:

\[
T(n)=
\begin{cases}
\Theta(1),&n\le n_0\\
aT(n/b)+\Theta(n),&n>n_0
\end{cases}
\]

The threshold n0 affects constants and practical performance, yet does not change the asymptotic exponent when n0 is fixed.

### 9.4. Negative Numbers and Zero

Signs can be handled separately:

1. Record the sign of the product.
2. Multiply the absolute values of both operands.
3. Apply the sign to the result.

Zero can return the result immediately. Sign handling and boundary cases cost at most O(n), so they do not alter the main recurrence.

## 10. Cost of Addition, Subtraction, and Combination

To use the recurrence \(aT(n/b)+O(n)\), one must prove that the work outside sub-multiplications is truly linear.

### 10.1. Adding Two n-Bit Numbers

Binary addition scans from low bit to high bit, maintaining a carry. Each bit position performs a constant number of operations:

\[
T_{\text{add}}(n)=\Theta(n)
\]

The result may need n+1 bits.

### 10.2. Subtracting Two n-Bit Numbers

Subtraction is similar, with a borrow propagating across bit positions:

\[
T_{\text{sub}}(n)=\Theta(n)
\]

If the result can be negative, a sign representation convention is needed; this handling does not change the linear order.

### 10.3. Combining Blocks

The formula:

\[
z_2 2^{2m}+z_1 2^m+z_0
\]

can be executed via left shifts and additions. Intermediate numbers have O(n) bits. A constant number of additions on O(n)-bit numbers costs O(n).

### 10.4. Left Shifting and Representation

Shifting left by m bits in binary corresponds to multiplying by \(2^m\), i.e., appending m zero bits at the end of the representation. If using a slice representation or storing an offset, the operation may only modify metadata. If a new bit array must be created, the operation costs O(n).

In recurrence analysis, using an O(n) bound is safe for explicit data construction and combination. One should not treat left shifts as O(1) and then forget copying or output costs.

## 11. Comparing Bit Complexity with the RAM Model

The RAM model may treat multiplying two machine numbers as O(1), because each number fits in a fixed-length word. The bit model considers cost by the representation length of the integer.

The two models answer two different questions.

### 11.1. When Is O(1) Multiplication Reasonable?

If all numbers fit within a fixed machine word, hardware multiplication can be modeled as a constant-time operation. This is an appropriate assumption for many algorithms processing bounded machine numbers.

### 11.2. When Is Bit Complexity Necessary?

Bit-level analysis is needed when:

- Integers have arbitrary length.
- Algorithms use very large numbers, such as in cryptography.
- Inputs contain fractions or rational numbers with long numerators and denominators.
- Integer multiplication is the dominant component.
- Algorithms must be compared by exact encoding length.

### 11.3. Result Size Also Matters

An algorithm might perform few multiplications yet produce increasingly long intermediate numbers. Then the cost of subsequent operations grows with the intermediate bit-length.

Therefore, accurate analysis must bound both the number of operations and the operand lengths at each step.

## 12. From Integer Multiplication to Larger Algorithms

Integer multiplication is often a component inside larger arithmetic algorithms.

Examples:

- Computing fast exponentiation by squaring and multiplying.
- Modular arithmetic algorithms.
- Primality testing and cryptographic algorithms.
- Computing determinants or polynomials with large coefficients.
- Algorithms on fractions and rational numbers.

If an algorithm performs M multiplications of n-bit numbers, the multiplication cost can be bounded by:

\[
O(M\cdot \operatorname{Mult}(n))
\]

where \(\operatorname{Mult}(n)\) is the cost of the chosen multiplication algorithm.

If using schoolbook multiplication:

\[
\operatorname{Mult}(n)=\Theta(n^2)
\]

If using Karatsuba:

\[
\operatorname{Mult}(n)=\Theta(n^{\log_2 3})
\]

Replacing the multiplication algorithm can improve the complexity of the overall algorithm if multiplication is the dominant part.

### 12.1. Analyzing Fast Exponentiation

Computing \(a^e\) by squaring and multiplying takes O(log e) arithmetic multiplications. Yet if a has n bits, intermediate numbers can have bit-lengths growing with e.

One cannot conclude the bit time is O(log e) merely because the number of multiplications is O(log e). One must multiply the number of operations by the cost per multiplication and the operand lengths at each step.

### 12.2. Rational Numbers

When multiplying two fractions:

\[
\frac ab\cdot\frac cd=\frac{ac}{bd}
\]

two integer multiplications are needed. If numerators and denominators have n bits, the bit cost depends on the integer multiplication algorithm. Reduction via greatest common divisor also has its own cost that must be counted.

### 12.3. Cryptography

In public-key cryptography, modular multiplications and squarings on integers of hundreds or thousands of bits are foundational operations. The running time of large-integer multiplication directly affects the performance of cryptographic algorithms.

## 13. Choosing a Multiplication Algorithm in Practice

Karatsuba has a better exponent than schoolbook multiplication, yet is not always faster on small inputs.

Reasons:

- Karatsuba requires more additions and subtractions.
- There is overhead to create intermediate numbers.
- Recursion adds function calls and memory management.
- The constant factor of the schoolbook algorithm is usually small.
- Performance depends on the big-integer library and machine architecture.

Therefore, integer libraries usually use a threshold: small sizes use schoolbook multiplication; larger sizes switch to Karatsuba or another algorithm.

### 13.1. Switching Threshold

Suppose:

\[
T_{\text{school}}(n)\approx c_2n^2
\]

and:

\[
T_{\text{Kara}}(n)\approx c_kn^{1.585}+c_an
\]

Although Karatsuba's exponent is smaller, for small n its constants and auxiliary overhead can make it slower. The crossover point depends on implementation, hardware, and data representation.

### 13.2. Empirical Measurement

To pick a threshold, one can measure:

- Multiplication time across multiple bit-lengths.
- Temporary memory and allocation count.
- Cost for balanced and unbalanced operands.
- Performance at sizes near the algorithm crossover point.
- Stability when data has many leading zeros or special patterns.

Empirical measurement complements asymptotic analysis. It does not prove complexity, yet helps select suitable thresholds for real systems.

## 14. Procedure for Setting Up Multiplication Recurrences

When analyzing a divide-and-conquer multiplication algorithm, follow this sequence:

1. **Choose the size unit.** Use the bit-length n of the operands.
2. **Write the splitting scheme.** Express each operand using smaller blocks.
3. **Expand the product.** Identify the sub-products that must be computed.
4. **Count recursive calls.** Record the quantity a.
5. **Determine subproblem sizes.** Record the reduction factor b and O(1) offsets.
6. **Compute the auxiliary work.** Count additions, subtractions, shifts, copies, and combination.
7. **Write the recurrence.** Typical form \(T(n)=aT(n/b)+f(n)\).
8. **State the base case.** Choose a fixed threshold n0.
9. **Solve the recurrence.** Use a recursion tree or the Master theorem when conditions hold.
10. **Check the model.** Ensure every large-number operation is counted by bit-length.
11. **Evaluate intermediate lengths.** Do not let bit counts grow beyond assumed bounds.
12. **Compare practically.** Examine constants and switching thresholds if implementation is the goal.

### 14.1. Proof Presentation Template

A short yet complete analysis can be written as:

- Each operand has n bits.
- Splitting produces a sub-operands, each of at most n/b+O(1) bits.
- Each subcall solves a multiplication on the sub-operands.
- The addition, subtraction, and result combination work costs O(n) bits.
- The base case has size at most n0.
- Therefore \(T(n)=aT(n/b)+O(n)\).
- Solve the recurrence to derive the time bound.

Do not omit the step proving the combination part is O(n), as this is the hypothesis determining whether the Master theorem applies.

## 15. Common Mistakes

1. **Treating arbitrary-precision integer multiplication as O(1).** Operand bit-length must be considered.
2. **Using integer value instead of bit count.** Encoding length is the appropriate size variable.
3. **Counting only sub-multiplications.** Additions, subtractions, and combination also have costs.
4. **Writing four sub-multiplications as three.** Only Karatsuba uses the identity to reduce from four to three.
5. **Forgetting shift terms.** The combination formula must multiply high blocks by powers of the base.
6. **Ignoring carries and borrows.** Adding and subtracting n-bit numbers can require linear bit scans.
7. **Assuming blocks always have exactly n/2 bits.** Odd lengths and the sum \(x_0+x_1\) can create an extra bit.
8. **Using the standard recurrence without stating a base case.** A stopping threshold must be stated.
9. **Applying the Master theorem when the auxiliary part is not in the right form.** The theorem's conditions must be checked.
10. **Confusing operation count with bit cost.** An operation on numbers of growing length does not have fixed cost.
11. **Treating left shifts as always free.** If copying and building a result is required, the operation can cost O(n).
12. **Ignoring result size.** The product of two n-bit numbers can require 2n bits.
13. **Concluding Karatsuba is always faster in every case.** Constants and small sizes can make schoolbook multiplication faster.
14. **Using Karatsuba's complexity for every library.** Real implementations may switch between multiple algorithms.
15. **Multiplying the number of multiplications by O(1).** In the bit model, one must multiply by the multiplication cost corresponding to operand length at each level.

## 16. Self-Check Exercises

### Exercise 1: Result Length

Two non-negative integers have at most n bits. At most how many bits does their product require?

**Answer:**

Because each number is less than \(2^n\), the product is less than \(2^{2n}\). Therefore the product needs at most 2n bits.

### Exercise 2: Schoolbook Multiplication

Why does schoolbook multiplication take \(\Theta(n^2)\) time?

**Answer:**

There are n bits of one operand and at most n bits of the other operand, forming O(n²) bit pairs or partial products. The work of handling carries and summing rows also lies in the order of n².

### Exercise 3: Direct Halving Recurrence

Splitting each operand into two halves and computing all four sub-products yields what recurrence if combination is linear?

**Answer:**

\[
T(n)=4T(n/2)+\Theta(n)
\]

### Exercise 4: Solving the Four-Branch Recurrence

Solve \(T(n)=4T(n/2)+\Theta(n)\).

**Answer:**

Because \(\log_2 4=2>1\), leaf cost dominates by the Master theorem:

\[
T(n)=\Theta(n^2)
\]

### Exercise 5: Karatsuba Identity

With \(z_1=(x_1+x_0)(y_1+y_0)\), what expression gives the sum of the two cross products?

**Answer:**

\[
x_1y_0+x_0y_1=z_1-x_1y_1-x_0y_0
\]

### Exercise 6: Karatsuba Recurrence

Karatsuba uses three sub-multiplications of size around n/2 and linear auxiliary work. Write the recurrence.

**Answer:**

\[
T(n)=3T(n/2)+\Theta(n)
\]

### Exercise 7: Karatsuba Exponent

Solve Karatsuba's recurrence.

**Answer:**

\[
T(n)=\Theta(n^{\log_2 3})
\approx\Theta(n^{1.585})
\]

### Exercise 8: Combination Cost

If the combination part of a divide-and-conquer algorithm costs \(\Theta(n^2)\), can one automatically use a recurrence with O(n) auxiliary work?

**Answer:**

No. One must accurately record the combination cost as \(\Theta(n^2)\), then solve the corresponding recurrence. The combination part can dominate the result.

### Exercise 9: Odd Length

If n is odd, how many bits long can the parts be when halving an operand?

**Answer:**

One part has at most \(\lceil n/2\rceil\) bits, and the remaining part has no more than that many bits. A one-bit difference does not change the asymptotic order.

### Exercise 10: Sum of Two Blocks

Adding two m-bit numbers can require at most how many bits?

**Answer:**

At most m+1 bits because a final carry may arise.

### Exercise 11: Leaves of the Karatsuba Tree

The Karatsuba tree has three branches per node and height approximately \(\log_2 n\). What is the order of the number of leaves?

**Answer:**

\[
3^{\log_2 n}=n^{\log_2 3}
\]

### Exercise 12: Comparing Two Algorithms

Algorithm A takes \(\Theta(n^2)\) time, and algorithm B takes \(\Theta(n^{1.585})\) time. Which algorithm has a better asymptotic growth rate?

**Answer:**

B has a slower growth rate when n is sufficiently large. For small n, implementation constants may make the actual running-time order different.

### Exercise 13: RAM Model

Why can multiplication be viewed as O(1) in the RAM model yet not O(1) in the bit model?

**Answer:**

Simple RAM assumes operands fit within a fixed-length word. The bit model allows arbitrary-length integers and counts cost by the number of bits that must be processed.

### Exercise 14: Subcall Factor

For the recurrence \(T(n)=8T(n/2)+\Theta(n^2)\), what is the result by the Master theorem?

**Answer:**

We have \(\log_2 8=3>2\), so:

\[
T(n)=\Theta(n^3)
\]

### Exercise 15: Base Case

If Karatsuba stops at a fixed threshold n0 and uses schoolbook multiplication, does that change the asymptotic exponent?

**Answer:**

No. A fixed threshold affects constants and practical performance, yet does not change the order \(\Theta(n^{\log_2 3})\).

### Exercise 16: Multiplication Count Alone Is Not Enough

An algorithm uses three sub-multiplications, yet the combination part costs \(\Theta(n^2)\). From the branch count 3 alone, can one conclude the time is \(O(n^{1.585})\)?

**Answer:**

No. The recurrence is \(T(n)=3T(n/2)+\Theta(n^2)\). By the Master theorem, the combination part dominates and the time is \(\Theta(n^2)\).

## 17. Conclusion on Multiplication Cost Recurrence When Splitting Operands

Analyzing large-integer multiplication must use bit count as the input size. When splitting each operand into two halves, expanding the product creates four sub-multiplications and linear addition, shifting, and combination work:

\[
T(n)=4T(n/2)+\Theta(n)=\Theta(n^2)
\]

Karatsuba uses an algebraic identity to recover two cross products from one additional product, thereby needing only three sub-multiplications:

\[
T(n)=3T(n/2)+\Theta(n)
=\Theta(n^{\log_2 3})
\]

Recursion trees and the Master theorem show that the number of subcalls, the size of each subcall, and the combination cost jointly determine the time exponent. Reducing the number of sub-multiplications yields an improvement only when auxiliary work is kept under control.

In practical analysis, one must also account for intermediate operand lengths, carries, borrows, shifts, copies, base cases, and algorithm switching thresholds. The RAM model may treat machine-number multiplication as constant, yet bit complexity must measure cost by representation length. This is the foundation for analyzing number-theoretic algorithms, cryptography, and any program manipulating large integers.
