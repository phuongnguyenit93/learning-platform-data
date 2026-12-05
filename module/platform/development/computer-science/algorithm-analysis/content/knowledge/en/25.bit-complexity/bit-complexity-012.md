# Precision p as a parameter in numerical computation

When analyzing numerical algorithms, one must determine not only how many additions or multiplications occur, yet also how many bits each operand is represented with. A computer using floating-point numbers has finite precision; the result of an operation usually must be rounded to a representable number. If precision is fixed by hardware, we may provisionally treat an operation as constant-time. Yet in arbitrary-precision numerical computation, the bit count \(p\) is an input or configuration parameter, and the cost of each operation grows with \(p\).

Precision also affects result quality. Using fewer bits reduces time and memory, yet can cause rounding errors to accumulate, lose significant digits, or render a computation unable to distinguish two close values. Using more bits reduces certain representation errors, yet cannot by itself fix an ill-conditioned problem or an unstable algorithm.

This lesson treats \(p\) as an independent variable in the bit-cost model, describes representation and rounding, analyzes the costs of addition, multiplication, and arithmetic operations, and relates precision to error, problem conditioning, and algorithm stability. The goal is to know how to choose \(p\) from error tolerances and incorporate the cost of that choice into time and memory analysis.

## 1. Learning Objectives

After this lesson, you can:

- Explain what \(p\) represents in binary floating-point numbers.
- Distinguish significand precision from exponent range and total representation size.
- Distinguish the unit-cost operation model from the bit-cost model.
- Write addition and multiplication costs in terms of parameter \(p\).
- Describe rounding error using unit roundoff \(u\).
- Distinguish absolute error, relative error, and ULP.
- Distinguish problem conditioning from algorithm stability.
- Estimate accumulated error when performing many operations.
- Explain why subtracting two close numbers easily loses significant digits.
- Choose precision according to error tolerance and problem sensitivity.
- Analyze the effect of \(p\) on total time and memory of a numerical algorithm.

## 2. Precision p in Floating-Point Representation

### 2.1. Significand with p Bits

In binary floating point, a normalized non-zero number can be represented schematically as:

\[
x=(-1)^s(1.f)_2\,2^e,
\]

where:

- \(s\) is the sign bit.
- \(1.f\) is the binary significand.
- \(e\) is the exponent.
- \(p\) is the precision bit count of the significand under the convention in use.

With \(p\) significand bits, the relative spacing between representable numbers in the same exponent region is roughly on the order of \(2^{-p}\). As the exponent grows, the absolute spacing between consecutive representable numbers also grows.

Precision \(p\) differs from exponent range. Increasing significand bits helps distinguish closer values; increasing exponent range allows representing larger or smaller numbers. A format can have the same p yet a different exponent range.

### 2.2. Total Representation Length

A floating-point format typically requires:

- One sign bit.
- p bits or an equivalent number of bits for the significand.
- A number of bits for the exponent.
- Possibly a hidden bit, special bits, and encoding fields for infinity, NaN, and subnormal numbers.

Therefore, saying "p-bit precision" does not mean the entire number occupies only p bits. If exponent range is fixed, representation size mostly grows with p. If the exponent is also an arbitrary-length integer, exponent encoding length must be counted separately.

In algorithm analysis, state clearly whether measuring:

1. Number of significand bits.
2. Number of bits of the entire format.
3. Bit-length of an exact integer or fraction.
4. Target precision that the algorithm must maintain.

This lesson uses p to denote the number of significand bits in arbitrary-precision floating-point arithmetic, unless noted otherwise.

### 2.3. ULP and Unit Roundoff

ULP (unit in the last place) is the spacing between consecutive representable numbers in the magnitude region under consideration. ULP depends on the exponent, so there is no single absolute spacing for all numbers.

Unit roundoff \(u\) describes the maximum relative error of a standard rounding operation. For binary floating point with p significand bits and round-to-nearest, in the normalized range without overflow or underflow, one can use:

\[
u=2^{-p}.
\]

Some literature calls machine epsilon the spacing between 1 and the next representable number greater than 1, typically \(2^{1-p}\) under the p-significand-bit convention. Machine epsilon and unit roundoff differ by a factor of 2 in this convention. When using error formulas, state clearly which quantity is used.

## 3. Rounding Model for a Single Operation

### 3.1. Relative Model

Let \(\operatorname{fl}(z)\) be the rounded result of real value z into the p-bit format.

With round-to-nearest, under normalization without overflow or underflow, we use the model:

\[
\operatorname{fl}(z)=z(1+\delta),
\qquad |\delta|\le u.
\]

Therefore, for an operation \(\circ\) such as addition, subtraction, multiplication, or division:

\[
\operatorname{fl}(a\circ b)
=
(a\circ b)(1+\delta),
\qquad |\delta|\le u,
\]

if the exact result is non-zero and the model conditions hold.

This model represents local relative rounding error. It does not say the error of the entire algorithm is always smaller than u. Many consecutive operations can accumulate error.

### 3.2. When the Result Equals 0

If the exact result equals 0, a relative error expression is meaningless because one cannot divide by the magnitude of the result. Then one must use absolute error or an appropriate absolute model.

### 3.3. Overflow and Underflow

The simple relative model may cease to hold when:

- The result exceeds the exponent range and overflows to infinity.
- The result is too small, underflows, or rounds to 0.
- Subnormal numbers are handled with different relative precision.

Therefore, numerical analysis must check intermediate value ranges, not only significand bit count.

## 4. Time Cost in Terms of p

Precision p is a size parameter for each operand. Arithmetic cost must be expressed as a function of p.

### 4.1. Addition and Subtraction

Adding two p-bit significands requires scanning bits and handling carries. In the bit model:

\[
A(p)=O(p).
\]

Subtracting two numbers also costs:

\[
S(p)=O(p).
\]

If two numbers have different exponents, significands must be aligned before adding or subtracting. With fixed precision p format, alignment and rounding typically still cost \(O(p)\) in a word- or bit-operation model, provided exponent representation and processing are bounded. If exponents have arbitrary length, exponent-processing cost must be added separately.

### 4.2. Multiplication

Let \(M(p)\) be the cost of multiplying two numbers with p-bit significands.

With schoolbook multiplication:

\[
M(p)=O(p^2).
\]

If using Karatsuba:

\[
M(p)=O(p^{\log_2 3})
\approx O(p^{1.585}).
\]

Faster multiplication algorithms can be used at very high precision. When analyzing a general numerical algorithm, keep the notation \(M(p)\) instead of fixing one specific multiplication algorithm.

### 4.3. Division and Other Operations

Precision-p division usually requires a large-number division algorithm or a sequence of refinement steps. Classical division can cost on the order of \(O(p^2)\); methods using fast multiplication and reciprocal approximation can achieve bounds close to \(M(p)\) times some logarithmic factors, depending on the model and rounding requirements.

Square roots, exponentials, logarithms, and trigonometric functions are usually computed by iterative algorithms, polynomial approximations, or specialized methods. Cost depends on p, iteration count, and intermediate precision.

Therefore, one should not treat all floating-point operations as having the same cost when p grows.

### 4.4. Typical Cost Table

| Operation | Cost model in p | Notes |
|---|---|---|
| Comparing two numbers of same format | \(O(p)\) | Can stop early; must inspect sign, exponent, and significand |
| Addition/subtraction | \(O(p)\) | Includes alignment and rounding in standard models |
| Schoolbook multiplication | \(O(p^2)\) | Significand multiplication cost |
| Karatsuba multiplication | \(O(p^{1.585})\) | When p is large enough and a suitable threshold is used |
| Classical division | \(O(p^2)\) | Depends on division algorithm |
| Copying a p-bit number | \(O(p)\) | If an explicit representation must be copied |

These bounds describe bit cost or cost over words of suitable width. On CPUs with fixed-precision hardware floating-point operations, addition and multiplication can be viewed as \(O(1)\) in that machine model. The two models answer different questions.

## 5. When Is p Constant, and When Is p Variable?

### 5.1. Fixed Hardware Precision

If a program always uses a fixed format, such as a 64-bit binary format, p does not grow with input size. When analyzing in terms of element count n, one hardware floating-point addition or multiplication can be viewed as \(O(1)\).

This does not mean the operation has zero error. It only states time cost is modeled as constant.

### 5.2. Arbitrary Precision

In arbitrary-precision arithmetic libraries, users can request p to grow with problem difficulty. Then:

- Addition costs proportional to p.
- Multiplication costs \(M(p)\).
- Memory per number grows with p.
- Approximation algorithms may need iteration counts depending on p.

If a program processes n numbers, each p bits, p cannot be dropped from analysis when p varies.

### 5.3. Example of p Growing Logarithmically in n

Suppose an algorithm processes n values and needs p bits of precision, with:

\[
p=\Theta(\log n).
\]

If each value is added once using arbitrary-precision arithmetic, total addition cost is:

\[
O(np)=O(n\log n).
\]

If each value must be multiplied using Karatsuba, total multiplication cost is:

\[
O(nM(p))
=
O\left(n(\log n)^{\log_2 3}\right).
\]

If using schoolbook multiplication, total cost is:

\[
O(np^2)=O(n\log^2 n).
\]

The same logical algorithm can have different time bounds depending on the arithmetic model and how p depends on n.

## 6. Absolute Error and Relative Error

### 6.1. Absolute Error

If the exact value is x and the computed result is \(\widehat x\), absolute error is:

\[
E_{\mathrm{abs}}=|\widehat x-x|.
\]

Absolute error measures distance in the units of the quantity. For example, an error of 0.001 meters has the same absolute meaning whether the true value is 1 meter or 1 million meters.

### 6.2. Relative Error

When \(x\ne0\), relative error is:

\[
E_{\mathrm{rel}}=
\frac{|\widehat x-x|}{|x|}.
\]

Relative error indicates error relative to the magnitude of the result. It is useful when values span vastly different scales.

If x is near 0, relative error can be huge or unstable. Then absolute error or a mixed measure should be used.

### 6.3. Precision Does Not Mean Number of Correct Digits

A p-bit calculation does not guarantee every result has p accurate bits. The result also depends on:

- Error in input data.
- Number of operations.
- How operations are combined.
- Conditioning of the problem.
- Stability of the algorithm.
- Overflow, underflow, and rounding rules.

p is representational capacity; final correct digits are a property of the entire computation process.

## 7. Accumulated Error Across Multiple Operations

### 7.1. Multiple Roundings

Suppose each operation incurs relative error at most u. If performing k consecutive multiplications and each step satisfies the rounding model, the error factor has the form:

\[
\prod_{i=1}^{k}(1+\delta_i),
\qquad |\delta_i|\le u.
\]

When ku is small, this product can be bounded by:

\[
(1+u)^k\approx1+ku.
\]

A commonly used notation is:

\[
\gamma_k=\frac{ku}{1-ku},
\qquad ku<1.
\]

It helps express certain accumulated error bounds in floating-point arithmetic analysis.

Do not interpret \(\gamma_k\) as the exact error of every algorithm with k operations. Exact bounds also depend on expression structure and how errors propagate.

### 7.2. Sequential Summation of n Numbers

Consider the sum:

\[
s=x_1+x_2+\cdots+x_n.
\]

If summed sequentially in floating point, a standard absolute error bound has the form:

\[
|\widehat s-s|
\le
\gamma_{n-1}\sum_{i=1}^{n}|x_i|,
\]

with \((n-1)u<1\), under standard rounding assumptions and no overflow/underflow.

If all numbers are positive, the sum \(\sum |x_i|=|s|\), so the relative error bound is roughly \(\gamma_{n-1}\), growing nearly linearly in n when nu is small.

If there is cancellation between positive and negative numbers, \(\sum |x_i|\) can be much larger than \(|s|\), so the relative error of the sum can be large.

### 7.3. Pairwise Summation

Instead of sequential summation, one can sum along a balanced tree:

- Add pairs of elements.
- Add subsequent pair sums.
- Repeat until one value remains.

Tree depth is \(O(\log n)\). The error bound typically has factor \(\gamma_{\lceil\log_2 n\rceil}\) instead of \(\gamma_{n-1}\), multiplied by the sum of element magnitudes in a similar bound form.

Pairwise summation can reduce accumulated error and suits parallel computation because branches can run independently.

## 8. Problem Conditioning and Algorithm Stability

To understand why increasing p sometimes improves results little, distinguish two concepts.

### 8.1. Problem Conditioning

Conditioning describes how much the output changes when the input suffers a small perturbation.

For a function \(f\), a local relative condition measure can be expressed as:

\[
\kappa(x)
=
\left|
\frac{x f'(x)}{f(x)}
\right|
\]

when the expression is defined and the problem is single-variable.

If \(\kappa\) is large, a small relative perturbation in input can cause a large relative perturbation in output. This is a property of the problem, not a flaw specific to one algorithm.

### 8.2. Numerical Stability of an Algorithm

Stability describes how an algorithm reacts to rounding errors during computation.

A stable algorithm can usually be interpreted as having solved exactly a problem very close to the original problem (backward stability), or having forward error controlled in proportion to problem sensitivity.

A well-conditioned problem can still be solved by an unstable algorithm. Conversely, a stable algorithm cannot eliminate the inherent sensitivity of an ill-conditioned problem.

### 8.3. Forward Error and Backward Error

- **Forward error:** distance between the computed result and the exact result for the given input.
- **Backward error:** the smallest perturbation, or a proved perturbation level, of the input making the computed result the exact result of the perturbed problem.

An algorithm with small backward error is usually called backward stable. If the problem is also well-conditioned, forward error is usually well controlled.

## 9. Loss of Significant Digits When Subtracting Two Close Numbers

Consider:

\[
a=1.2345678,\qquad b=1.2345671.
\]

The exact difference is:

\[
a-b=0.0000007.
\]

Both initial numbers are close and share many leading digits. When representing them with finite precision, small absolute rounding errors of each number can become large relative to the tiny difference.

This is cancellation. Subtraction can be exact in the sense of executing accurately on the two rounded operands, yet the result still has large relative error compared to the difference of the two original values.

### 9.1. Conditioning of Subtraction

A sensitivity index for subtracting two numbers is:

\[
\kappa_{\mathrm{sub}}
=
\frac{|a|+|b|}{|a-b|}
\]

when \(a\ne b\).

If a and b are close, the denominator is small and \(\kappa_{\mathrm{sub}}\) is large. This shows subtraction is sensitive to operand perturbations.

### 9.2. Remedies

Depending on the problem, one can:

- Transform algebraically to avoid subtracting two close numbers.
- Use a more stable formula.
- Increase p if representation error is a major cause.
- Use compensated arithmetic or specialized algorithms.
- Check problem conditioning before trusting trailing digits.

Increasing p reduces rounding error yet does not shrink problem conditioning. If the problem is inherently sensitive, input error and algorithm error must still be analyzed.

## 10. Choosing p from Error Tolerance

### 10.1. Approximate Relationship

With one rounding, local relative error has order \(u=2^{-p}\). If an algorithm has overall error amplification factor around \(\kappa\), a rough estimate is:

\[
E_{\mathrm{rel}}\approx C\kappa 2^{-p},
\]

where C reflects operation count and algorithm structure.

To keep relative error within \(\varepsilon\), we need:

\[
C\kappa 2^{-p}\lesssim\varepsilon.
\]

Hence:

\[
\boxed{
p\gtrsim\log_2\left(\frac{C\kappa}{\varepsilon}\right).
}
\]

This is a rule-of-thumb estimate, not a substitute for an error proof for a specific algorithm. Guard bits must be added if bounds are approximate or if sensitive intermediate operations exist.

### 10.2. Precision Selection Example

Suppose a target relative error is roughly:

\[
\varepsilon=10^{-8}
\]

and the problem is well-conditioned, \(\kappa\approx1\), with factor C near 1.

We need approximately:

\[
p\gtrsim\log_2(10^8)\approx26.6.
\]

Because p must be an integer and practical bounds also include safety factors, one might start testing around 32 bits or higher and verify via error analysis and benchmarks.

If the problem has \(\kappa=10^6\), the estimate becomes:

\[
p\gtrsim\log_2(10^{14})\approx46.5.
\]

More bits are needed because the same relative input error can be amplified much more strongly in the output.

### 10.3. Do Not Choose p Solely from Output Digit Count

If printing 10 decimal digits is needed, 10 digits of significand are not always enough. Intermediate operations can amplify error, and results near rounding boundaries may need extra guard bits.

Consider:

- Input precision.
- Operation count and dependency structure.
- Problem conditioning.
- Algorithm error.
- Output tolerance.
- Final rounding rule.

## 11. Precision and Total Algorithm Cost

Suppose an algorithm performs:

- \(N_a\) additions/subtractions.
- \(N_m\) multiplications.
- \(N_d\) divisions.

A general model is:

\[
T=
O\left(
N_a A(p)+N_m M(p)+N_d D(p)
\right),
\]

where:

- \(A(p)\) is addition/subtraction cost.
- \(M(p)\) is multiplication cost.
- \(D(p)\) is division cost.

With linear addition and schoolbook multiplication:

\[
T=O(N_a p+N_m p^2+N_d p^2)
\]

if using classical division of the same order.

If using Karatsuba for multiplication:

\[
T=O(N_a p+N_m p^{\log_2 3}+N_d D(p)).
\]

Operation counts can also depend on p. For example, an iterative method may need more iterations when a smaller error is requested. Then \(N_a,N_m,N_d\) cannot be treated as constants independent of p.

### 11.1. Example: Iterating to Reach Precision

Suppose an iterative method has error shrinking as:

\[
e_k\le Cq^k,\qquad 0<q<1.
\]

To achieve \(e_k\le\varepsilon\), we need:

\[
k\ge
\frac{\log(C/\varepsilon)}{\log(1/q)}.
\]

Therefore iteration count grows with \(\log(1/\varepsilon)\). If each iteration performs a few precision-p operations, total cost has the form:

\[
T(\varepsilon,p)
=
O\left(
\log(1/\varepsilon)\cdot C_{\mathrm{iter}}(p)
\right).
\]

If p is also chosen according to \(\log(1/\varepsilon)\), p must be substituted into the cost function for the final bound.

## 12. Memory in Terms of Precision

A p-bit significand needs \(\Theta(p)\) bits to store the mantissa/significand part. If storing many intermediate numbers, memory grows with the number of live values.

Suppose an algorithm holds K numbers with p-bit significands simultaneously, ignoring exponents and object overhead; memory for the significands is:

\[
S=\Theta(Kp).
\]

If intermediate numbers have varying lengths \(p_i\), memory is:

\[
S=\Theta\left(\sum_{i=1}^{K}p_i\right).
\]

For recursive algorithms, count active calls and intermediate buffers. One cannot just count recursion depth while ignoring number lengths at each level.

If p grows with n, memory also grows with n. For example, with \(p=\Theta(\log n)\) and K=\(\Theta(n)\), significand memory is \(O(n\log n)\) bits.

## 13. Adaptive Precision Increase

Not every part of a calculation needs the same precision.

An adaptive algorithm can:

1. Start with moderate p.
2. Compute the result and estimate error.
3. If error exceeds tolerance, increase p.
4. Recompute or continue at higher precision.
5. Stop when an error certificate is small enough.

For instance, a root-finding method can approximate at low precision to locate intervals containing roots, then increase p when needing to separate two close roots.

### 13.1. Analyzing Adaptive Cost

If the precision levels are:

\[
p_0,p_1,\ldots,p_r
\]

and each recomputation costs \(C(p_i)\), total cost is:

\[
T=\sum_{i=0}^{r}C(p_i).
\]

One should not report only the cost at the final p level if the algorithm already executed multiple recomputations. However, if computations can reuse state or update only unknown parts, total cost can be lower than the sum of independent runs; that must be proved from the implementation.

### 13.2. Stopping with an Error Certificate

An approximate value does not by itself tell how many digits are correct. To stop reliably, an error bound may be needed:

\[
|\widehat x-x|\le\varepsilon
\]

or an enclosing interval containing the exact value:

\[
x\in[L,U],
\qquad U-L\le 2\varepsilon.
\]

Then the algorithm has a basis to certify that the result meets tolerance. Merely observing two consecutive iterations being close does not necessarily prove actual error is small.

## 14. Combined Example: Summation with p Bits

Suppose we need to compute:

\[
s=\sum_{i=1}^{n}x_i
\]

with each \(x_i\) represented using p significand bits.

### 14.1. Cost

Sequential summation performs \(n-1\) additions:

\[
T(n,p)=O(np)
\]

if each addition costs \(O(p)\).

Auxiliary memory can be \(O(p)\) if holding only the temporary sum and a few variables, besides input memory.

### 14.2. Error

With standard rounding and no overflow/underflow:

\[
|\widehat s-s|
\le
\gamma_{n-1}\sum_{i=1}^{n}|x_i|.
\]

If the \(x_i\) are positive, the relative bound is on the order of \(\gamma_{n-1}\approx(n-1)u\) when \((n-1)u\) is small.

If values have opposite signs and nearly cancel, relative error can be much larger. Then one must examine the condition number of the sum:

\[
\kappa_{\mathrm{sum}}
=
\frac{\sum_i|x_i|}{|\sum_i x_i|}.
\]

An approximate relative bound has the form:

\[
E_{\mathrm{rel}}
\lesssim
\gamma_{n-1}\kappa_{\mathrm{sum}}.
\]

### 14.3. Choosing p

To keep relative error at most \(\varepsilon\), one can use the estimate:

\[
\gamma_{n-1}\kappa_{\mathrm{sum}}\lesssim\varepsilon.
\]

With \(nu\ll1\), we have \(\gamma_{n-1}\approx(n-1)2^{-p}\), so:

\[
p\gtrsim
\log_2\left(
\frac{(n-1)\kappa_{\mathrm{sum}}}{\varepsilon}
\right).
\]

This formula shows p may have to increase when element count n increases or when the sum is sensitive to cancellation.

## 15. Common Mistakes

- **Treating p as the bit count of the entire number.** p usually denotes significand bit count; exponents and encoding fields have separate costs.
- **Treating floating-point operations as exact.** Results are typically rounded.
- **Confusing machine epsilon with unit roundoff.** State conventions; with p significand bits, the two quantities typically differ by a factor of 2.
- **Treating every operation as O(1).** That is appropriate only when p is fixed in a hardware model.
- **Using O(p²) for every multiplication.** This is the schoolbook multiplication bound; fast algorithms can do better.
- **Ignoring exponent alignment cost.** Adding two numbers with different exponents requires alignment and rounding.
- **Adding local errors mechanically.** Errors can amplify or cancel depending on calculation structure.
- **Confusing ill-conditioning with an unstable algorithm.** A sensitive problem can still be solved by a stable algorithm, yet the output remains sensitive to data.
- **Increasing p without examining conditioning.** Adding bits may be insufficient if the problem is very sensitive or input data already has error.
- **Choosing p solely from printed digit count.** Intermediate errors and tolerances must be accounted for.
- **Ignoring epsilon-dependent iteration counts.** Target accuracy can increase both p and iteration counts.
- **Ignoring intermediate number memory.** Many live p-bit numbers increase memory in proportion to p.

## 16. Self-Check Exercises

### Exercise 1: Unit Roundoff

A binary format uses p=24 significand bits and round-to-nearest. By the convention in this lesson, what is unit roundoff u?

**Solution.**

\[
u=2^{-24}.
\]

### Exercise 2: Addition Cost

Adding two integers of length p bits using a bit-by-bit addition algorithm has what order of cost?

**Solution.**

Each bit is processed with a constant number of operations, so:

\[
O(p).
\]

### Exercise 3: Multiplication Cost

Use schoolbook multiplication to multiply two p-bit numbers. What is the cost?

**Solution.**

There are p² partial products and addition cost of the same order, so:

\[
\Theta(p^2).
\]

### Exercise 4: Relative Error

The exact value is 200, and the computed result is 199.8. What are the absolute and relative errors?

**Solution.**

\[
E_{\mathrm{abs}}=0.2,
\qquad
E_{\mathrm{rel}}=\frac{0.2}{200}=0.001.
\]

That is, the relative error is 0.1%.

### Exercise 5: Sequential Addition Error

For n positive numbers, what is the order of the relative error bound of sequential summation when \(nu\) is small?

**Solution.**

Since \(\gamma_{n-1}\approx(n-1)u\), the relative error bound has order \(O(nu)\).

### Exercise 6: Sum Conditioning

Why can a sum of positive and negative numbers that nearly cancel have large relative error?

**Solution.**

The true sum \(|s|\) can be tiny compared to \(\sum_i|x_i|\). The condition number \(\kappa_{\mathrm{sum}}=\sum_i|x_i|/|s|\) is large, amplifying small perturbations in relative error.

### Exercise 7: Choosing p

A computation has condition number roughly \(\kappa=10^4\), requiring relative error \(10^{-6}\), assuming factor C near 1. What is the minimum p estimated by the preliminary formula?

**Solution.**

\[
p\gtrsim\log_2\left(\frac{10^4}{10^{-6}}\right)
=\log_2(10^{10})
\approx33.22.
\]

One must choose at least around 34 bits under the ideal estimate and usually add guard bits per practical analysis.

### Exercise 8: p Depending on n

An algorithm adds n numbers, each having p=\(\Theta(\log n)\) bits. What is the total addition cost?

**Solution.**

Each addition costs \(O(\log n)\), and there are \(O(n)\) additions, so the total is:

\[
O(n\log n).
\]

### Exercise 9: Conditioning and Stability

A problem has a very large condition number. Can one assert that the algorithm being used is unstable?

**Solution.**

No. Condition number is a property of the problem; stability is a property of the algorithm. An ill-conditioned problem can be solved by a stable algorithm, yet the output remains sensitive to input perturbations.

## 17. Conclusion

Precision p must be treated as a parameter in arbitrary-precision numerical computation. It determines significand bit count, addition cost \(O(p)\), multiplication cost \(M(p)\), memory for intermediate numbers, and per-operation rounding error. If p is fixed by hardware, the unit-cost operation model can be used for some analyses; if p grows with size or tolerance, p must be included in time and memory bounds.

The error of an entire computation depends on the number of roundings, operation combinations, problem conditioning, and algorithm stability. The formula \(u=2^{-p}\) helps model local error, while bounds like \(\gamma_k\) describe certain forms of accumulation. To choose p, combine output tolerance with problem sensitivity and the algorithm's error factor.

A good analysis always states what p measures, which rounding model is assumed, how much operations cost in terms of p, and how error requirements are guaranteed. Increasing p is only part of the solution; one must simultaneously use stable algorithms, control intermediate value ranges, and verify output error.
