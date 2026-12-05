# Distinguishing computational complexity from numerical error and stability

*Chapter: Bit Complexity*

An algorithm can run fast yet return an inaccurate result; an algorithm can yield a very accurate result yet consume lots of time and memory. These two observations do not contradict each other because **computational complexity**, **numerical error**, and **numerical stability** measure three different aspects.

Complexity describes the amount of resources needed as input size grows. In the bit model, cost also depends on operand bit counts; in the arithmetic operation model, we can count additions, multiplications, or divisions. Numerical error measures the discrepancy between the computed result and the exact reference value. Stability evaluates how an algorithm controls errors arising during computation.

A calculation with \(O(n)\) operations does not necessarily have small error. Conversely, a stable algorithm does not necessarily have low complexity. When analyzing a numerical program, three questions must be answered separately:

1. How much work does the algorithm perform and how much memory does it need?
2. How far does the result deviate from the exact or reference value?
3. Does the algorithm excessively amplify input errors and rounding errors?

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; while combining lower bounds, hardness, parallel algorithms, I/O costs, and empirical measurement to evaluate solutions by input scale. For numerical algorithms, a complete analysis needs to combine the bit-cost model with error models and problem conditioning.

## 1. Three Different Questions

Consider a program receiving input \(x\) and returning result \(\widehat{y}\), while the mathematical value to compute is \(y=f(x)\).

**Computational complexity** asks:

- How many operations are there?
- How many bits long are the operands?
- How much memory does the algorithm need?
- How does running time change when input gets larger?

**Numerical error** asks:

- How far does result \(\widehat{y}\) deviate from \(y\)?
- Is the error absolute or relative?
- Does the error exceed the application's acceptable threshold?

**Numerical stability** asks:

- How are rounding errors in each operation propagated by the algorithm?
- Are errors amplified by subsequent steps?
- Can the result be viewed as the exact solution to a problem close to the original problem?

The three questions are related yet cannot replace one another. Counting operations does not prove accuracy; small error on one dataset does not prove the algorithm is stable for all inputs; a stable algorithm can also be too expensive.

## 2. Operation Complexity and Bit Complexity

In an abstract arithmetic model, an addition or multiplication is counted as one operation. For example, multiplying square matrices of size \(n\) by the standard algorithm requires:

\[
\Theta(n^3)
\]

arithmetic multiplications and additions.

This model is useful when operations on numbers are viewed as having comparable cost. However, if integers have lengths growing with the input, a multiplication no longer has constant cost.

For two \(b\)-bit integers:

- Addition or subtraction costs \(O(b)\) bit operations.
- Schoolbook multiplication costs \(O(b^2)\).
- Fast multiplication can achieve \(M(b)\) smaller than \(b^2\), depending on the algorithm.
- Copying or reading the entire number requires \(O(b)\) bit operations.

Therefore, distinguish:

| Model | Quantity counted |
|---|---|
| Arithmetic-operation model | Number of additions, subtractions, multiplications, divisions, comparisons |
| Bit-complexity model | Number of bit operations, accounting for operand lengths |
| Floating-point operation count | Number of floating-point operations (flops) |
| Numerical error analysis | Output error and how errors propagate |
| Stability analysis | Degree of control over errors introduced by the algorithm |

An algorithm can have \(O(n^3)\) arithmetic operations yet a much larger bit cost if intermediate numbers grow in length. It is also possible for the same operation count with two calculation organizations to produce vastly different errors.

## 3. Floating-Point Arithmetic Model

Computers typically represent real numbers using finite-precision floating-point numbers. An operation executed on a machine can be modeled as:

\[
\operatorname{fl}(a\circ b)
=(a\circ b)(1+\delta),
\qquad |\delta|\le u,
\]

where:

- \(\circ\) is a supported operation, such as addition, subtraction, multiplication, or division.
- \(\operatorname{fl}\) is the result after rounding.
- \(u\) is the unit roundoff of the format and rounding rule.
- \(\delta\) is the relative error arising in that operation.

This model assumes the exact result does not suffer overflow or underflow and the operation lies within the format's domain of applicability. For 0, subnormal numbers, or special operations, an absolute error model or separate analysis may be required.

In IEEE 754 binary64, significand precision is 53 bits and unit roundoff for round-to-nearest is:

\[
u=2^{-53}\approx1.11\cdot10^{-16}.
\]

The spacing from 1 to the next larger floating-point number is \(2^{-52}\), often called machine epsilon in much of the literature. Distinguish this quantity from unit roundoff \(u\), which equals half that spacing in the case under consideration.

## 4. Rounding Error and Input Error

An approximate result can be wrong due to at least two sources:

1. **Data error:** the measured or stored input already differs from the true value.
2. **Rounding error:** machine operations round results to a finite format.

For example, a temperature sensor may return \(20.1^\circ C\) even though the true physical value is \(20.13^\circ C\). Afterward, the program performs additions, multiplications, or divisions on the measured number and introduces additional rounding error.

Even if every operation is executed exactly, inaccurate input data can still make the result differ from the true physical value. Conversely, inputs can be given exactly yet floating-point calculations still create rounding error.

When reporting error, identify whether the reference value is:

- The mathematical solution from exact input data.
- The solution of the problem with already-rounded data.
- A physical measurement with uncertainty.
- A high-precision result used as an empirical reference.

These choices answer different questions.

## 5. Forward Error

Forward error measures the distance between the algorithm's result and the exact answer:

\[
E_{\mathrm{forward}}=
|\widehat{y}-y|.
\]

If \(y\ne0\), the relative forward error is:

\[
E_{\mathrm{forward,rel}}
=\frac{|\widehat{y}-y|}{|y|}.
\]

For vector problems, we typically use a norm:

\[
E_{\mathrm{forward}}
=\|\widehat{y}-y\|.
\]

Forward error is the direct measure of the accuracy level the user receives. However, knowing forward error alone does not explain whether the discrepancy comes from input data, problem conditioning, or how the algorithm executes.

## 6. Backward Error

Backward error asks: is the result returned by the algorithm the exact answer to a slightly different problem, with input data perturbed by only a small amount?

If the problem is:

\[
y=f(x),
\]

we look for a perturbation \(\Delta x\) such that:

\[
\widehat{y}=f(x+\Delta x).
\]

The smallest magnitude or a bound on \(\|\Delta x\|\) is called the backward error. An algorithm with small backward error is regarded as backward stable in the corresponding model.

For solving a linear system:

\[
Ax=b,
\]

the algorithm returns \(\widehat{x}\). Backward error can be measured by the smallest perturbations \(\Delta A,\Delta b\) such that:

\[
(A+\Delta A)\widehat{x}=b+\Delta b.
\]

If \(\Delta A,\Delta b\) are small relative to \(A,b\), the result is the exact solution to a linear system close to the original system.

Small backward error is a strong criterion of algorithm quality, yet does not automatically guarantee small forward error if the problem is sensitive to input perturbations.

## 7. Conditioning: Sensitivity of the Problem

Conditioning describes the inherent sensitivity of the mathematical problem to input perturbations. It does not depend directly on how a specific algorithm is implemented.

For a differentiable single-variable function \(y=f(x)\), the local relative condition number is commonly defined as:

\[
\boxed{
\kappa_f(x)=
\left|\frac{x f'(x)}{f(x)}\right|
}
\]

when \(x\ne0\) and \(f(x)\ne0\).

For small perturbations:

\[
\frac{|\Delta y|}{|y|}
\approx
\kappa_f(x)\frac{|\Delta x|}{|x|}.
\]

If \(\kappa_f(x)\) is large, a small relative perturbation in input can cause a large relative perturbation in output. Such a problem is called ill-conditioned in the input region under consideration.

If \(\kappa_f(x)\) is near 1 or moderately bounded, the problem is usually considered well-conditioned by that measure.

## 8. Stability: Stability of the Algorithm

Stability describes how the algorithm carries out the problem. A stable algorithm keeps errors introduced by its own finite operations under control.

Distinction:

| Concept | Depends on | Question |
|---|---|---|
| Conditioning | Problem and data | How much can a small input perturbation change the answer? |
| Stability | Algorithm and arithmetic model | Does the algorithm make computation errors grow excessively? |
| Forward error | Output result | How much does the returned result differ from the answer? |
| Backward error | Result and input data | What nearby problem is the result an exact answer to? |

An ill-conditioned problem can cause difficulty for every algorithm if the input has perturbations. A stable algorithm can still return a result with large forward error because the problem itself amplifies perturbations. Conversely, a well-conditioned problem can still be handled poorly by an unstable algorithm.

## 9. Relationship Between Conditioning, Backward Error, and Forward Error

Under suitable conditions, forward error can be bounded approximately by the product of the condition number and backward error:

\[
\text{forward error}
\ \lesssim\
\kappa\cdot\text{backward error}.
\]

This is a qualitative relationship; exact constants and higher-order terms depend on the problem, norm, and error definition.

Meaning:

- If the problem is well-conditioned (\(\kappa\) small) and the algorithm is backward stable, we usually expect small forward error.
- If the problem is ill-conditioned (\(\kappa\) large), small backward error can still yield large forward error.
- If the algorithm is not backward stable, large backward error can worsen forward error even when the problem is well-conditioned.

Therefore, evaluating numerical quality requires looking at both the problem and the algorithm.

## 10. Example: Subtracting Two Close Numbers

Consider:

\[
f(a,b)=a-b.
\]

If \(a\) and \(b\) are nearly equal, the result \(a-b\) is small relative to each operand. A tiny perturbation in \(a\) or \(b\) can make up a large fraction of the difference.

The relative condition number with respect to relative perturbations in both inputs has the form:

\[
\kappa_{\mathrm{sub}}
=\frac{|a|+|b|}{|a-b|}.
\]

When \(a\approx b\), the denominator is small and the factor can be huge.

Example:

\[
a=1.000001,\qquad b=1.000000.
\]

The exact difference is:

\[
a-b=0.000001.
\]

If each input was rounded with an absolute error around \(10^{-7}\), that deviation can account for a significant share of the \(10^{-6}\) difference.

This phenomenon is commonly called cancellation or catastrophic cancellation. Distinguish:

- Taking the difference of close numbers is inherently sensitive to input perturbations.
- An algorithm can make things even worse if it introduces unnecessary error prior to subtraction.

Not every subtraction of two close numbers is an unstable algorithm; one must examine the entire way operands are formed and the input model.

## 11. Example: Quadratic Formula

For:

\[
ax^2+bx+c=0,
\]

the familiar root formula is:

\[
x_{1,2}=\frac{-b\pm\sqrt{b^2-4ac}}{2a}.
\]

If \(b>0\) and \(\sqrt{b^2-4ac}\) is close to \(b\), the numerator:

\[
-b+\sqrt{b^2-4ac}
\]

is the difference of two close numbers. Significant digits can be lost upon subtraction.

A more stable computation in many cases is to set:

\[
q=-\frac12\left(b+\operatorname{sign}(b)
\sqrt{b^2-4ac}\right),
\]

then compute:

\[
x_1=q/a,\qquad x_2=c/q.
\]

This avoids subtracting two close numbers in one root; the remaining root is deduced from the product of the two roots \(c/a\). Special handling is needed for \(q=0\), \(a=0\), negative discriminants, or degenerate cases.

Both methods have the same order of arithmetic operations \(O(1)\), yet their error behavior can differ dramatically. This is a clear example that equal complexity does not imply equal stability.

## 12. Example: Adding Multiple Numbers in Different Orders

With exact real numbers, addition is associative:

\[
(a+b)+c=a+(b+c).
\]

With floating-point numbers, each addition can round, so two orderings can give different results.

Consider:

\[
a=10^{16},\qquad b=-10^{16},\qquad c=1.
\]

In a finite-precision format:

- Computing \((a+b)+c\) can give 1.
- Computing \(a+(b+c)\) can give 0 if \(b+c\) rounds to \(b\).

The number of additions is still two in both ways. Work and arithmetic complexity are identical, yet result error differs because the computation structure differs.

## 13. Sequential Summation and Pairwise Summation

The sum:

\[
S=\sum_{i=1}^{n}x_i
\]

can be computed sequentially with \(n-1\) additions. In the standard floating-point model, a commonly used absolute error bound is:

\[
|\widehat{S}-S|
\le\gamma_{n-1}\sum_{i=1}^{n}|x_i|,
\qquad
\gamma_k=\frac{ku}{1-ku},
\]

with \((n-1)u<1\), no overflow/underflow, and appropriate rounding assumptions.

Pairwise summation adds elements along a balanced tree. The number of additions remains \(\Theta(n)\), yet the depth of the tree is \(\Theta(\log n)\). A corresponding error bound typically has the form:

\[
|\widehat{S}-S|
\le\gamma_{\lceil\log_2 n\rceil}
\sum_{i=1}^{n}|x_i|
\]

under the corresponding tree organization and rounding assumptions.

Pairwise summation typically reduces the error growth factor from depending on \(n\) to depending on \(\log n\), while also supporting parallelization. It does not eliminate error and results can differ from sequential summation.

## 14. Kahan Summation

Kahan summation uses a correction variable to track the small part lost in the previous addition. Pseudocode:

~~~text
kahan_sum(x):
    sum = 0
    correction = 0
    for value in x:
        y = value - correction
        t = sum + y
        correction = (t - sum) - y
        sum = t
    return sum
~~~

The algorithm still performs \(O(n)\) arithmetic operations and uses \(O(1)\) auxiliary memory. In many situations, it yields more accurate results than ordinary sequential summation, especially when adding numbers of vastly different magnitudes.

Kahan summation is not an absolute accuracy guarantee for every sequence and every format. Assumptions on rounding, overflow, compiler transformations, and data must be checked. It also has sequential dependence, so it does not have logarithmic depth like a pairwise tree if keeping the basic loop.

## 15. Example: Solving Linear Systems

Consider the system:

\[
Ax=b,
\]

where \(A\) is an \(n\times n\) matrix.

Gaussian elimination with partial pivoting typically requires:

\[
\Theta(n^3)
\]

arithmetic operations and:

\[
\Theta(n^2)
\]

memory to store the matrix.

This is an arithmetic complexity analysis. If entries are integers or rationals of large bit-length, bit complexity also depends on the lengths of intermediate numbers, denominators, and numerators. Arithmetic analysis does not automatically yield a bit bound.

Regarding stability, partial pivoting usually works well in practice and has backward-error guarantees under certain assumptions. However, the growth factor of intermediate elements can be large in the worst case; one should not claim the algorithm always has small error independent of the data.

Solution sensitivity also depends on the condition number of \(A\). If \(A\) is nearly singular, a small perturbation in \(A\) or \(b\) can change the solution dramatically, even when the solving algorithm is stable.

## 16. Bit Complexity of Exact Arithmetic

Exact arithmetic avoids rounding error by representing integers or rationals exactly. Yet it is not free.

For example, adding two \(b\)-bit integers takes \(O(b)\) bit operations; multiplication costs \(M(b)\). Within an algorithm, numerators and denominators of fractions can grow in length across steps.

With rational arithmetic:

\[
\frac ab+\frac cd=\frac{ad+bc}{bd},
\]

numerators and denominators can grow in bit count. Reducing via greatest common divisor helps shrink size, yet also costs time.

Exact arithmetic can give the mathematically exact answer, yet time and memory can grow sharply due to bit growth. Therefore:

- Exact does not mean fast.
- Floating-point does not mean unstable.
- Number lengths and numerical errors must be analyzed separately.

## 17. Precision p as a Resource Parameter

In floating-point arithmetic or arbitrary-precision arithmetic, precision bit count \(p\) can be viewed as an input parameter of the model.

We can write:

\[
T(n,p)
\]

to express time in terms of problem size \(n\) and precision \(p\).

For example:

- Adding two \(p\)-bit numbers needs \(O(p)\) bit operations.
- Multiplying two \(p\)-bit numbers needs \(M(p)\).
- Storing one \(p\)-bit number needs \(O(p)\) memory.
- An algorithm performing \(k(n)\) large-number multiplications can require cost around \(k(n)M(p)\), if all operands have size \(O(p)\).

Increasing \(p\) can reduce rounding error yet increases time and memory. Choosing precision is therefore an algorithmic decision, not merely a display setting.

## 18. Estimating Required Precision

Suppose the problem is well-conditioned with condition number \(\kappa\), and a backward-stable algorithm produces backward error around unit roundoff \(u\). In a simple model:

\[
\text{relative forward error}
\approx O(\kappa u).
\]

If we want relative error not to exceed \(\tau\), we must choose precision such that:

\[
\kappa u\lesssim\tau.
\]

With a binary format having \(p\) significand bits and \(u\) approximately \(2^{-p}\), a rough estimate is:

\[
p\gtrsim\log_2\left(\frac{\kappa}{\tau}\right).
\]

Guard bits are usually needed to compensate for constants, step counts, errors from other operations, and uncertainty in estimating \(\kappa\).

This is only an intuitive sizing rule. Actual guarantees must rest on error bounds of the specific algorithm and problem; if \(\kappa\) is huge, increasing precision may still be insufficient within resource limits.

## 19. Trade-Off Between Time and Accuracy

Suppose there are two algorithms solving the same problem:

| Algorithm | Arithmetic work | Error/stability |
|---|---|---|
| Method A | \(O(n^2)\) | Faster yet can amplify errors on some inputs |
| Method B | \(O(n^2)\) | Same work order yet more backward stable |
| Method C | \(O(n^2\log p)\) or depending on \(M(p)\) | Uses higher precision to control error |

The expressions merely illustrate that complexity and stability are two evaluation axes. In practical applications, one may accept an algorithm costing an extra constant factor or higher precision if the result is more reliable.

On the other hand, a stable algorithm with excessive work may fail to meet deadlines. Good design usually seeks to achieve the required stability at the lowest possible cost.

## 20. Distinguishing Complexity from Accuracy in Benchmarks

A numerical benchmark should record separately:

- Input size \(n\).
- Bit-length or precision \(p\).
- Arithmetic operation count or estimated bit operations.
- CPU and wall-clock time.
- Peak memory.
- Absolute and relative error.
- Condition number or sensitivity indicator if available.
- Algorithm type and rounding rule.

If recording only running time, we do not know whether the result is accurate enough. If recording only error, we do not know how many resources must be paid to reach that accuracy.

When comparing two algorithms, use the same inputs, the same precision or clearly note differences, the same error criteria, and the same way of generating reference values.

## 21. Common Mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Assuming fewer operations means accurate | Operation count does not measure error | Analyze forward/backward error |
| Assuming a stable algorithm always gives small forward error | Ill-conditioned problems can amplify perturbations | Check the condition number |
| Confusing conditioning with stability | One belongs to the problem, one to the algorithm | Evaluate both factors separately |
| Treating exact arithmetic as free | Intermediates can grow in bit count | Analyze bit complexity and memory |
| Using \(O(n^3)\) arithmetic ops as a bit bound | Ignores coefficient and intermediate sizes | Add bit-length/precision parameters |
| Counting flops to conclude real time | Ignores bandwidth, cache, and big-number costs | Report appropriate models and benchmarks |
| Using error on one dataset as a guarantee | Does not represent all inputs | Prove bounds or state empirical scope |
| Confusing machine epsilon with unit roundoff | Two different quantities by convention | Clearly state definitions and formats |
| Assuming pairwise/Kahan eliminates all errors | Methods still have errors and assumptions | Report bounds, models, and limits |
| Increasing precision without checking conditioning | Overly sensitive problems may still need huge resources | Estimate \(\kappa\) and target precision |
| Ignoring overflow and underflow | Standard relative error models may cease to hold | Check representation ranges and handle separately |

## 22. Procedure for Analyzing Numerical Algorithms

When evaluating an algorithm with numerical computation:

1. **Define the mathematical problem.** State the function, solution, or quantity to compute.
2. **Define the input model.** Integers, rationals, floating-point, measured data, or noisy data?
3. **Choose the cost model.** Arithmetic operations, bit complexity, or floating-point operations?
4. **Track operand sizes.** How do bit counts or precision grow?
5. **Compute time and memory.** Include intermediate numbers and workspace.
6. **Define error.** Choose absolute, relative, mixed, forward, or backward error.
7. **Evaluate conditioning.** Is the problem sensitive to input perturbations?
8. **Evaluate stability.** Does the algorithm keep rounding errors under control?
9. **Check bad cases.** Cancellation, very large/small numbers, overflow, underflow, and degenerate data.
10. **Choose precision.** Relate error target to condition number and unit roundoff.
11. **Compare algorithms.** Consider cost, accuracy, and parallelizability.
12. **Report experiments.** Record time, memory, precision, error, and how references were generated.

## 23. Self-Check Exercises

### Exercise 1

An algorithm has \(O(n^3)\) arithmetic operations. Can one conclude it has \(O(n^3)\) bit operations?

**Answer:** No. One needs to know the bit-length of operands and intermediate numbers; operations on large numbers can take many bit operations.

### Exercise 2

What does forward error measure?

**Answer:** The deviation between the result returned by the algorithm and the exact solution, such as \(\|\widehat{y}-y\|\).

### Exercise 3

Does small backward error always guarantee small forward error?

**Answer:** No. If the problem is ill-conditioned, a large condition number can amplify backward error into large forward error.

### Exercise 4

Does conditioning belong to the problem or the algorithm?

**Answer:** It belongs to the problem and data; stability belongs to the algorithm and how arithmetic is performed.

### Exercise 5

Why can two summation methods with the same addition count give different results?

**Answer:** Different addition orders alter rounding steps; floating-point addition is not strictly associative.

### Exercise 6

If an algorithm is backward stable and the condition number is \(\kappa\), what order is the relative forward error typically expected to be in terms of unit roundoff \(u\)?

**Answer:** Typically on the order of \(O(\kappa u)\), under problem-specific assumptions and bounds.

### Exercise 7

How can increasing precision from \(p\) to \(2p\) affect things?

**Answer:** It can reduce rounding error, yet increases operand sizes, large-number operation time, and memory. The exact increase depends on the arithmetic algorithm and cost model.

## 24. Conclusion

Computational complexity, numerical error, and stability are three independent criteria that must be analyzed together. Arithmetic complexity counts operations; bit complexity includes operand lengths; forward error measures result deviation; backward error measures the input perturbation needed for the result to become an exact solution; conditioning describes problem sensitivity; stability describes how the algorithm controls computational errors.

An algorithm can be fast yet unstable, or stable yet resource-intensive. An ill-conditioned problem can amplify errors even when the algorithm is backward stable. Exact arithmetic eliminates rounding yet can create huge intermediate numbers; increasing precision reduces error yet increases bit cost and memory.

Therefore, evaluating numerical algorithms must clearly state the cost model, data lengths, error criteria, condition number, rounding assumptions, and representation limits. Only by combining this information can one select a solution that is fast enough, uses reasonable resources, and produces reliable results.
