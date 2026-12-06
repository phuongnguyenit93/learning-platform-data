# Exact mathematical problems vs. numerical approximations

In the **Numerical Computation** chapter, this lesson clarifies the difference between a mathematical problem and a numerical approximation solved by a computer. A mathematical problem precisely specifies the input data, the conditions to be satisfied, and the object to be found. A solution method is the procedure used to find that object. In many cases, a computer cannot or does not need to represent the exact solution as a finite expression; instead, an algorithm computes an approximate value with controllable error. Therefore, it is necessary to distinguish between the mathematical requirement, the formulated model, the numerical algorithm, the approximate result, and the evidence showing that the result is sufficiently accurate.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time, it develops the ability to reason about correctness, analyze algorithm growth, and model problems using mathematical notation and structures. Distinguishing between a problem and an approximate solution is the foundation for designing reliable scientific software, simulations, machine learning systems, and data processing programs.

After this lesson, learners can:

- Describe a mathematical problem in terms of input data, conditions, and solution set.
- Distinguish between a problem, a model, a solution method, an algorithm, and a computational result.
- Explain why an approximate result can be a valid answer to a problem.
- Distinguish between an exact solution, a symbolic solution, a numerical solution, and an approximate solution.
- Compute and interpret absolute error, relative error, and the number of significant digits.
- Distinguish between data error, model error, truncation error, discretization error, and rounding error.
- Explain the difference between problem conditioning and algorithm stability.
- Use residuals, error estimates, and stopping criteria to evaluate a numerical solution.
- Identify the limitations of floating-point arithmetic.
- Construct an approximate solution workflow that is verified, error-bounded, and reproducible.

## 1. What is a mathematical problem?

A **mathematical problem** precisely describes what needs to be determined from given data and assumptions. A problem can be represented in the form:

\[
\boxed{\text{Input data}+\text{conditions}
\longrightarrow\text{object to find}.}
\]

For example:

- Find a real number `x` satisfying `x^2=2`.
- Find the solution to the linear system `Ax=b`.
- Compute the definite integral `I=\int_a^b f(x)\,dx`.
- Find the minimum value of the function `f(x)` over the feasible domain `D`.
- Find the shortest path between two vertices in a weighted graph.

Each statement specifies a requirement. It does not yet specify which algebraic transformations, closed-form formula, iterative algorithm, or computer program we must use to solve it.

### Data, conditions, and solutions

A clear problem description usually consists of:

1. **Data domain:** the allowed inputs, such as real numbers, matrices, graphs, or functions.
2. **Assumptions:** the conditions the input must satisfy, such as an invertible square matrix or a continuous function.
3. **Relations to satisfy:** equations, inequalities, optimality conditions, or constraints.
4. **Output object:** a number, a vector, a function, a solution set, or a structure.
5. **Acceptance criterion:** the condition to confirm an output is a solution or is sufficiently close to a solution.

For example, the problem of finding a root of:

\[
f(x)=x^2-2=0
\]

has the search domain `\mathbb R` and the exact solution set:

\[
S=\{-\sqrt2,\sqrt2\}.
\]

An algorithm may be required to find a positive root, in which case the additional condition is `x>0` and the solution set under consideration is only `\{\sqrt2\}`.

## 2. A problem differs from a solution method

A **solution method** is the approach used to find a solution to a problem. A single problem may have multiple solution methods with different characteristics in:

- Accuracy.
- Computation speed.
- Required memory.
- Implementation complexity.
- Sensitivity to data errors and arithmetic errors.
- Ability to provide certificates or error bounds.

For example, to find a root of `x^2-2=0`, we can:

- Use algebraic manipulation to write the exact solution as `x=\pm\sqrt2`.
- Use the bisection method on an interval bracketing the root.
- Use Newton's method to iterate from an initial guess.
- Use an existing numerical library to compute the square root.

Different methods may produce outputs that differ in representation and accuracy, but they all address the same mathematical requirement.

A method does not change the definition of the problem. If the problem requires a positive root, an algorithm returning a negative root, even with high precision, still fails to meet the requirement.

## 3. Mathematical models, problems, and algorithms

In practical applications, three additional layers should be distinguished:

1. **Real-world issue:** the phenomenon or need to be addressed.
2. **Mathematical model:** the representation of the issue using variables, parameters, equations, probabilities, or constraints.
3. **Algorithm:** the computational procedure operating on the represented data to produce an output.

For example, to predict a server's processing time based on load:

- Real-world issue: response time changes as the number of requests increases.
- Model: `T(r)=T_0+ar+br^2` with parameters estimated from data.
- Problem: determine `T(r)` at a load level or find the maximum load such that `T(r)\le T_{\max}`.
- Algorithm: solve the equation or find the solution to the inequality using numerical methods.
- Result: an estimated load value along with its error and conditions of applicability.

A computed result can be accurate for the model yet still not completely describe the real system. That is the difference between arithmetic error and model error.

## 4. Exact solutions and approximate solutions

An **exact solution** satisfies the mathematical conditions with absolute accuracy by definition.

For example, the positive root of:

\[
x^2-2=0
\]

is:

\[
x=\sqrt2.
\]

The expression `\sqrt2` is an exact representation, even though its decimal value has infinitely many non-repeating digits.

An **approximate solution** is a computed value close to the exact solution according to an error measure:

\[
x_{\text{approx}}\approx x_{\text{exact}}.
\]

For example:

\[
\sqrt2\approx1.41421356.
\]

This finite decimal value is not equal to `\sqrt2`, but it may be sufficiently accurate for a specific application.

### When is an approximate solution acceptable?

An approximate solution can be accepted if:

- It meets the specified error criterion.
- It satisfies the important constraints of the problem.
- Its accuracy matches the accuracy of the input data.
- The algorithm has converged or has a proven error bound.
- The result is reported with units, accuracy, and conditions of applicability.

There is no single accuracy level suitable for every problem. An error of `10^{-6}` might be sufficient for a graphics simulation, but insufficient for a calculation requiring strict safety certification.

## 5. Symbolic solutions and numerical solutions

A **symbolic solution** is represented using mathematical symbols, such as:

\[
x=\frac{-b\pm\sqrt{b^2-4ac}}{2a}.
\]

A **numerical solution** is represented using numerical values, typically floating-point numbers:

\[
x_1\approx1.414213562,\qquad
x_2\approx-1.414213562.
\]

A symbolic solution does not necessarily exist in the form of a simple formula. Many equations have solutions that cannot be expressed using finitely many elementary operations. In such cases, numerical methods are a practical choice.

Conversely, having a symbolic formula does not mean it should be used directly in computation. A closed-form expression can cause numerical cancellation or produce large errors when evaluated directly. A more stable numerical algorithm sometimes yields more reliable results.

## 6. Why do computers often return approximate results?

Conventional digital computers store numbers in a finite number of bits. The set of representable floating-point numbers is finite, whereas the real numbers are infinite and uncountable.

A number such as:

\[
\frac12=0.5
\]

has a finite binary representation. However:

\[
\frac1{10}=0.1
\]

does not have a finite binary representation, so it must be rounded to a nearest floating-point number.

Beyond representation limits, an algorithm may also replace a continuous process with a finite number of steps:

- Integrals are approximated by finite sums.
- Derivatives are approximated by finite differences.
- Equation roots are found through iterations.
- Differential equations are approximated on a time or space grid.

Therefore, numerical results often suffer from multiple sources of error simultaneously.

## 7. Sources of error in computation

We should not lump every difference between a computed result and an ideal value into a single type of error. Common sources of error include:

### Input data error

Inputs may have been measured, sampled, or stored with finite precision. For example, a measured length is `2.31 m` rather than an absolute true value.

### Model error

A mathematical model is a simplification of a phenomenon. For example, assuming air resistance is 0 can make a motion model differ from reality.

### Truncation error

An infinite process or exact expression is replaced by finitely many steps. For example, replacing an infinite series with its first 10 terms.

### Discretization error

A continuous domain is partitioned into a finite grid for approximation. For example, using sample points to approximate an integral or the solution of a differential equation.

### Rounding error

Intermediate values are represented with a finite number of digits or bits. Each arithmetic operation can introduce a small discrepancy.

### Iteration error

An iterative algorithm stops before reaching the limiting solution. This error depends on the starting point, the iteration rule, the number of steps, and the stopping criterion.

A result can suffer from multiple types of error simultaneously. Properly analyzing the sources of error helps select the appropriate way to improve it.

## 8. Absolute error and relative error

Suppose the exact value is `x` and the approximate value is `\tilde x`.

**Absolute error** is defined as:

\[
\boxed{E_{\mathrm{abs}}=|x-\tilde x|.}
\]

Absolute error measures the deviation in the same units as the quantity being computed.

**Relative error**, when `x\ne0`, is:

\[
\boxed{E_{\mathrm{rel}}=\frac{|x-\tilde x|}{|x|}.}
\]

Relative error is dimensionless and indicates the deviation relative to the magnitude of the exact value.

If expressed as a percentage:

\[
E_{\mathrm{rel}}(\%)=100E_{\mathrm{rel}}.
\]

### Example

The exact value is `100`, and the computed result is `99.8`:

\[
E_{\mathrm{abs}}=|100-99.8|=0.2,
\]

\[
E_{\mathrm{rel}}=\frac{0.2}{100}=0.002=0.2\%.
\]

If the exact value is `0.01` while the absolute error remains `0.2`, the relative error will be very large. Therefore, absolute and relative errors provide two different perspectives.

When the exact value is 0 or very close to 0, relative error may be undefined or unhelpful. In that case, one should use absolute error or a measure whose denominator is chosen according to the scale of the problem.

## 9. Signed error and bounded error

Signed error can be defined as:

\[
e=\tilde x-x.
\]

- If `e>0`, the approximate result is greater than the exact value.
- If `e<0`, the approximate result is less than the exact value.

In many problems, we do not know the exact solution and thus cannot compute the error directly. Instead, an algorithm or mathematical analysis can provide an **error bound**:

\[
|x-\tilde x|\le\varepsilon.
\]

Then, we know the result lies in the interval:

\[
\boxed{x\in[\tilde x-\varepsilon,\tilde x+\varepsilon].}
\]

A proven error bound is more valuable than merely printing many decimal digits. Many displayed digits do not by themselves prove that those digits are accurate.

## 10. Significant digits and how to report results

An approximate result is often reported by its number of significant digits or by its allowable error.

For example:

\[
\sqrt2\approx1.4142
\]

can be recorded as an approximation to 5 significant digits. However, recording the number of digits must be accompanied by rounding rules and an understanding of error.

If we know:

\[
|x-\tilde x|\le 0.00005,
\]

then the number of decimal places guaranteed to be correct upon rounding can be determined, depending on the position of the value relative to rounding boundaries.

In scientific reports or software, one should record the approximate value, units, absolute or relative error, computation method, stopping criterion, and precision of the input data.

## 11. Residual is not synonymous with solution error

A common way to check an approximate solution is to compute the **residual**.

For the equation `f(x)=0` and an approximate solution `\tilde x`, the residual is:

\[
\boxed{r=f(\tilde x).}
\]

If `|r|` is small, the approximate point makes the equation nearly equal to 0. However, a small residual does not automatically guarantee a small solution error.

For example, with:

\[
f(x)=10^{-12}(x-1),
\]

choosing `\tilde x=0` gives:

\[
|f(\tilde x)|=10^{-12}
\]

which is very small, yet the solution error is 1.

To relate the residual to the solution error, additional information about the slope or conditioning of the problem is needed. If `f'` is not close to 0 in the region under consideration, the mean value theorem can help deduce:

\[
|\tilde x-x^*|
\le
\frac{|f(\tilde x)|}{\min_{\xi}|f'(\xi)|},
\]

where `x^*` is the true root and the domain over which the minimum is taken contains the segment joining `x^*` and `\tilde x`. This bound applies only when the relevant conditions are satisfied.

## 12. Forward error and backward error

In the analysis of numerical algorithms, two concepts help evaluate result quality:

**Forward error** measures the distance between the computed output and the exact answer of the original problem:

\[
\|\tilde x-x\|.
\]

**Backward error** measures the smallest change to the input data needed for the computed output to become the exact solution of a perturbed problem:

\[
\text{Find the smallest }\Delta A,\Delta b\text{ such that }
(A+\Delta A)\tilde x=b+\Delta b.
\]

An algorithm is called backward stable if the computed result is the exact solution of a problem that differs from the original problem by only a small perturbation, according to an appropriate measure.

A small backward error is a good sign for the algorithm. However, if the problem is very ill-conditioned, a small perturbation in the input can still produce a large change in the solution; hence the forward error can be large.

## 13. Problem conditioning

**Conditioning** describes how sensitive the solution is to small changes in the input data. This is a property of the problem and the data, not solely a property of the algorithm.

A problem is well-conditioned if small perturbations in the input usually produce only small changes in the output. A problem is ill-conditioned if very small perturbations can cause large changes in the output.

### Example: subtracting two nearly equal numbers

Suppose we need to compute:

\[
y=a-b
\]

where `a` and `b` are nearly equal. If both numbers are measured or stored with small errors, the difference can have a very large relative error because the true value of the difference is small.

For example:

\[
a=1.234567,\qquad b=1.234566.
\]

The difference is:

\[
y=0.000001.
\]

A tiny discrepancy in the last digit of the two inputs can significantly change the relative result.

### Condition number

For a differentiable function `y=f(x)` at point `x`, the local relative condition number can be approximately described by:

\[
\boxed{\kappa_f(x)=\left|\frac{x f'(x)}{f(x)}\right|}
\]

when `x\ne0` and `f(x)\ne0`.

This quantity approximates the ratio between the percentage change in output and the percentage change in input for small perturbations.

For a linear system `Ax=b` with an invertible matrix, the normwise condition number is typically:

\[
\boxed{\kappa(A)=\|A\|\,\|A^{-1}\|.}
\]

The larger the condition number, the more sensitive the solution is to relative perturbations in the data.

## 14. Algorithm stability

**Numerical stability** describes how an algorithm reacts to errors arising during computation, especially rounding errors.

- A stable algorithm typically does not amplify internal errors excessively relative to the inherent sensitivity of the problem.
- An unstable algorithm can produce large errors even when the original problem is well-conditioned.
- A stable algorithm cannot completely fix a problem that is inherently ill-conditioned.

| Concept | Belongs to | Question |
|---|---|---|
| Conditioning | Problem | How sensitive is the output to input perturbations? |
| Stability | Algorithm | How does the algorithm handle arithmetic errors? |
| Accuracy | Result | How close is the output to the solution? |
| Correctness | Specification and algorithm | Does the procedure solve the specified problem properly? |

## 15. Floating-point arithmetic

Computers typically represent real numbers using a floating-point format. A number is stored approximately in the form:

\[
x=(-1)^s\times m\times 2^e,
\]

where `s` is the sign bit, `m` is the significand, and `e` is the exponent according to the format.

Due to a finite number of bits, not every real number can be represented exactly. Arithmetic operations are rounded to the nearest representable value according to the rules of the computing environment.

### Representation example

In binary arithmetic, `0.5` has a finite representation, whereas `0.1` has a non-terminating repeating binary expansion. Therefore, a program expression such as:

~~~text
0.1 + 0.2 == 0.3
~~~

can evaluate to `false` in many common floating-point environments. The reason is that the three decimal numbers are represented by approximate binary values; addition and comparison operate on those stored values.

### Comparing real numbers

One should not always use exact equality comparison for two floating-point numbers. A commonly used approximate equality check is:

\[
|a-b|\le\varepsilon_{\mathrm{abs}}
+\varepsilon_{\mathrm{rel}}\max(|a|,|b|).
\]

Here `\varepsilon_{\mathrm{abs}}` is the absolute tolerance, useful when values are near 0; `\varepsilon_{\mathrm{rel}}` is the relative tolerance, scaling with the magnitude of the numbers. Both tolerances must be chosen according to the scale and requirements of the problem, rather than picking an arbitrary constant for all cases.

## 16. Approximate algorithms and stopping criteria

An iterative algorithm generates a sequence of values:

\[
x_0,x_1,x_2,\ldots
\]

Each step uses the previous value to produce the next. The algorithm usually stops when a predetermined criterion is satisfied.

Common criteria include:

- The iteration count reaches a limit.
- The difference between two consecutive iterates is small:

  \[
  \|x_{k+1}-x_k\|\le\varepsilon.
  \]

- The residual is small:

  \[
  \|F(x_k)\|\le\varepsilon.
  \]

- The bracketing interval containing the root is sufficiently narrow.
- A theoretical error estimate is smaller than the required threshold.

Using only the difference between two consecutive iterates can lead to false conclusions if the sequence changes very slowly without being close to the solution. Using only the residual is also insufficient if the problem is ill-conditioned. In practice, multiple criteria should be combined along with a step limit to prevent infinite loops.

## 17. Example: exact and approximate solutions of a square root

Consider the problem:

\[
\text{Find }x>0\text{ such that }x^2-2=0.
\]

Exact solution:

\[
x^*=\sqrt2.
\]

If a numerical algorithm is used, we may obtain:

\[
\tilde x=1.41421356.
\]

Approximate absolute error:

\[
|\sqrt2-1.41421356|
\approx3.73\times10^{-9}.
\]

Residual:

\[
|\tilde x^2-2|
\]

can be computed directly by the machine. Solution error and residual are two different quantities; to certify the number of correct digits, an error bound or a bracketing interval containing the solution is needed.

## 18. Bisection method: a certified approximate solution

Given a continuous function `f` on the interval `[a,b]` and:

\[
f(a)f(b)<0.
\]

By the intermediate value theorem, there exists at least one root in `(a,b)`.

The **bisection method** takes the midpoint:

\[
m=\frac{a+b}{2}.
\]

Then it selects the half-interval whose endpoints have opposite function signs. Repeating this process creates nested intervals containing the root.

After `n` steps, the interval length does not exceed:

\[
\frac{b-a}{2^n}.
\]

If the midpoint is taken as the approximate root, the absolute error does not exceed half the length of the final interval:

\[
\boxed{|m_n-x^*|\le\frac{b-a}{2^{n+1}}.}
\]

This is an error certificate based on the assumptions of continuity and sign change, not solely on the residual.

### Example

Find a root of `f(x)=x^2-2` in the interval `[1,2]`.

- `f(1)=-1`.
- `f(2)=2`.
- Because the function is continuous and changes sign, the interval contains at least one root.
- The first midpoint is `1.5`.
- `f(1.5)=0.25>0`, so the root lies in `[1,1.5]`.
- Continuing to bisect, each step halves the length of the interval containing the root.

After `n` steps, we have an interval of length at most `2^{-n}`. We can stop when the error bound of the midpoint is smaller than the required tolerance.

## 19. Newton's method: fast but requires conditions

For the equation `f(x)=0`, Newton's method uses the iteration formula:

\[
\boxed{x_{k+1}=x_k-\frac{f(x_k)}{f'(x_k)}}
\]

when the derivative exists and is nonzero at the iterate.

The method can converge very rapidly near a simple root if the starting point is good enough and appropriate smoothness conditions are satisfied. However:

- It can diverge if an unsuitable starting point is chosen.
- It can encounter a zero or very small derivative.
- It can jump outside the domain of definition.
- Fast local convergence does not guarantee convergence from every starting point.

For `f(x)=x^2-2`:

\[
x_{k+1}=\frac12\left(x_k+\frac2{x_k}\right).
\]

Starting from `x_0=1.5`, the iterates quickly approach `\sqrt2`. Yet to assert accuracy, one must still check the error, residual, and convergence conditions.

## 20. Numerical integration: problem and calculation

The integral:

\[
I=\int_a^b f(x)\,dx
\]

is a mathematical quantity defined by the limit of Riemann sums as the partitions become increasingly fine, if the integral exists.

A computer can approximate it using the trapezoidal rule:

\[
T_n=h\left[
\frac{f(x_0)+f(x_n)}2+
\sum_{i=1}^{n-1}f(x_i)
\right],
\]

with:

\[
h=\frac{b-a}{n},\qquad x_i=a+ih.
\]

When `f` has a continuous second derivative, the error of the composite trapezoidal rule satisfies the bound:

\[
|I-T_n|
\le\frac{(b-a)^3}{12n^2}
\max_{x\in[a,b]}|f''(x)|.
\]

This is a theoretical bound for the discretization error and does not include all rounding errors when implemented on a machine.

Increasing `n` usually reduces the discretization error quadratically under the above conditions, but also increases the number of operations. For functions with singularities or an unbounded second derivative, this bound cannot be applied directly.

## 21. Example: approximating an integral using the trapezoidal rule

Consider:

\[
I=\int_0^1x^2\,dx=\frac13.
\]

Partition the interval into `n=2` subintervals:

\[
h=\frac12,\qquad
x_0=0,\ x_1=\frac12,\ x_2=1.
\]

Trapezoidal rule:

\[
\begin{aligned}
T_2
&=\frac12\left[
\frac{f(0)+f(1)}2+f\left(\frac12\right)
\right]\\
&=\frac12\left[\frac12+\frac14\right]\\
&=\frac38=0.375.
\end{aligned}
\]

Exact value:

\[
I=\frac13\approx0.3333333.
\]

Absolute error:

\[
|T_2-I|=\frac1{24}\approx0.0416667.
\]

The result `0.375` is not the exact answer, but it is an approximation that can be evaluated. By increasing the number of subintervals and using the error bound, we can control the accuracy.

## 22. Distinguishing model accuracy from computation accuracy

Suppose a prediction model is:

\[
T(r)=T_0+ar+br^2.
\]

An algorithm can compute `T(r)` with very small floating-point error. However, if the model ignores background load, cache, network, or hardware fluctuations, the prediction may still differ significantly from the actual time.

We must distinguish:

- **Numerical accuracy:** how close the algorithm's result is to the mathematical value of the model.
- **Model accuracy:** how well the model reflects the real phenomenon.
- **Data accuracy:** how close the measured inputs are to the true values of the quantities.

Improving a numerical algorithm does not automatically improve the model. Conversely, a good model does not guarantee accurate results if the computational implementation is unstable.

## 23. Evaluating an approximate method

When comparing two methods for solving the same problem, they must be evaluated by the same criteria:

| Criterion | Question to answer |
|---|---|
| Convergence | Does the method approach the solution as the number of steps increases? |
| Convergence rate | How fast does the error decrease? |
| Stability | Are rounding errors amplified? |
| Data sensitivity | Is the problem well-conditioned? |
| Cost | How many operations and how much memory are required? |
| Certification | Is there an error bound or guaranteed solution interval? |
| Scope of applicability | Which input conditions must be satisfied? |

A fast method is not necessarily the best if it easily diverges or provides no way to assess error. A slower method with an error certificate may be more suitable in applications requiring high reliability.

## 24. Workflow for solving a problem with numerical approximation

A responsible workflow typically includes:

1. **Formulate the problem:** specify inputs, outputs, domain, and solution conditions.
2. **Inspect the model:** identify the assumptions and limitations of the mathematical model.
3. **Define accuracy requirements:** choose absolute error, relative error, or another criterion.
4. **Select a method:** weigh convergence, stability, cost, and certification capability.
5. **Prepare data:** specify units, precision, and input representation.
6. **Execute the algorithm:** record parameters, starting point, step count, and method version.
7. **Verify the result:** compute the residual, check constraints, and estimate the error.
8. **Check sensitivity:** evaluate the impact of input perturbations or parameter changes.
9. **Report:** state the approximate value, error, units, and conditions of applicability.
10. **Reproduce:** save data, configuration, and procedure so the computation can be repeated.

## 25. Common mistakes

| Mistake | Why it is wrong or insufficient | How to fix it |
|---|---|---|
| Treating a solution method as the problem itself | One problem can have many different methods | Separate the mathematical specification from the algorithm |
| Treating printed decimal numbers as exact solutions | Computers display only a finite number of digits | Clearly note that it is an approximate solution |
| Assuming more digits means higher accuracy | Digits may be affected by rounding or model error | Report an error bound or certificate |
| Using a small residual to claim a small solution error | An ill-conditioned problem can have a small residual yet a large solution deviation | Analyze conditioning or use an error bound |
| Confusing conditioning with stability | One is a property of the problem, the other of the algorithm | Evaluate both separately |
| Ignoring model error | An accurate numerical result may still not match the real phenomenon | Check assumptions and data |
| Using a stopping criterion based only on step count | The algorithm may stop before achieving sufficient accuracy | Combine residual, step difference, and error bounds |
| Using Newton's method without checking the derivative | A small or zero derivative can cause abnormal steps | Check conditions and choose a suitable starting point |
| Increasing integration points indefinitely | Cost increases and rounding errors may accumulate | Balance discretization and rounding errors |
| Comparing real numbers with exact equality | Binary representation may not be exact | Use appropriate absolute and relative tolerances |

## 26. Key takeaways

- A mathematical problem specifies data, assumptions, conditions, and the object to find; a solution method is the procedure to find that object.
- A mathematical model represents a real-world issue; an algorithm computes on the model and data.
- An exact solution satisfies the mathematical conditions; an approximate solution only needs to lie within a specified acceptable error level.
- A symbolic solution and a numerical solution are two forms of representation, not two different problems.
- Computers use a finite number of bits, so many real numbers and operations are represented only approximately.
- Errors can arise from data, modeling, truncation, discretization, rounding, and stopping iteration.
- Absolute error is `|x−x̃|`; relative error is `|x−x̃|/|x|` when the denominator is nonzero.
- A small residual does not automatically guarantee a small solution error.
- Conditioning describes the sensitivity of the problem; stability describes how the algorithm handles errors.
- Stopping criteria should combine the residual, changes between iterates, and error estimates.
- An approximate result should be accompanied by units, error, method, and conditions of applicability.
- Numerical accuracy, model accuracy, and data accuracy must be evaluated separately.
