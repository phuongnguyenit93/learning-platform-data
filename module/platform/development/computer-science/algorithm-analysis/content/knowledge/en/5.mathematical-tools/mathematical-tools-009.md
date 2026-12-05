# Bounding sums using upper bounds, lower bounds, and integrals

When analyzing the running time of an algorithm, we often have to count an operation that is performed multiple times. If the \(i\)-th iteration performs \(f(i)\) operations, the total cost has the form:

\[
S(n)=\sum_{i=1}^{n} f(i).
\]

The problem is how to evaluate this sum when \(n\) is large without needing to compute every term exactly. We can use inequalities to construct **upper bounds** and **lower bounds**, and then use integrals to compare a discrete sum with the area under the graph of a continuous function.

This lesson belongs to the **Computer Science Algorithm Analysis** course, where we analyze the correctness, time, and memory of algorithms with respect to input size. Sum-bounding techniques appear in analyzing nested loops, recursive algorithms, numbers of data accesses, and many other cost models.

After this lesson, you can:
- Convert a code snippet with loops into a sum over an index.
- Use inequalities to bound a sum from above and below.
- Apply integral comparison for non-negative monotonic functions.
- Evaluate common sums such as exponential sums, harmonic sums, and \(p\)-series sums.
- Use bounds to derive \(O\), \(\Omega\), and \(\Theta\) for an algorithm.

## 1. From iteration counts to sums

A single loop may perform a constant operation \(c\) times in each iteration:

~~~text
for i = 1 to n:
    perform one constant-cost operation
~~~

The total number of operations is:

\[
S(n)=\sum_{i=1}^{n}c=cn=\Theta(n).
\]

With nested loops, the number of inner operations may depend on the outer loop index:

~~~text
for i = 1 to n:
    for j = 1 to i:
        perform one constant-cost operation
~~~

When \(i=1\), the inner loop runs once; when \(i=2\), the inner loop runs twice; and so on up to \(n\). The total number of operations is:

\[
S(n)=\sum_{i=1}^{n}i.
\]

We can compute this sum exactly using the arithmetic progression formula, but in many problems, what matters is determining the growth rate:

\[
S(n)=\frac{n(n+1)}{2}=\Theta(n^2).
\]

For a more complex algorithm, the function \(f(i)\) may be \(i^2\), \(\log i\), \(1/i\), or another expression. The general technique is:

1. Determine the number of operations in the \(i\)-th iteration.
2. Write the sum over the exact index range.
3. Find a simple expression that bounds the sum from above.
4. Find a simple expression that bounds the sum from below if a tight bound is needed.
5. Combine both sides to conclude the asymptotic order.

## 2. Upper and lower bounds using inequalities

Suppose the terms are non-negative:

\[
S(n)=\sum_{i=1}^{n}a_i,\qquad a_i\geq 0.
\]

If for all \(i\) in the range under consideration, we have:

\[
a_i\leq b_i,
\]

then summing each inequality gives:

\[
\sum_{i=1}^{n}a_i\leq \sum_{i=1}^{n}b_i.
\]

This is how to create an upper bound. Similarly, if \(a_i\geq c_i\), we have:

\[
\sum_{i=1}^{n}a_i\geq \sum_{i=1}^{n}c_i,
\]

which is a lower bound.

### 2.1. Bounding term by term

Consider the sum:

\[
S(n)=\sum_{i=1}^{n}(3i+2).
\]

For \(i\geq 1\):

\[
3i\leq 3i+2\leq 5i.
\]

Summing from \(i=1\) to \(n\):

\[
3\sum_{i=1}^{n}i
\leq S(n)\leq
5\sum_{i=1}^{n}i.
\]

Because:

\[
\sum_{i=1}^{n}i=\Theta(n^2),
\]

it follows that:

\[
S(n)=\Theta(n^2).
\]

We do not need to compute the original sum exactly to determine the growth order.

### 2.2. Bounding by the largest term

If there are \(n\) non-negative terms and each term does not exceed \(M(n)\), then:

\[
S(n)\leq nM(n).
\]

For example:

\[
S(n)=\sum_{i=1}^{n}i^2.
\]

Because \(i^2\leq n^2\), we have:

\[
S(n)\leq n\cdot n^2=n^3.
\]

This is an upper bound of \(O(n^3)\). However, using only the largest term does not tell us whether the sum is truly \(\Theta(n^3)\). We also need a lower bound.

### 2.3. Lower bound using a subrange of indices

To prove that the sum has order at least \(n^3\), consider the indices from roughly \(n/2\) to \(n\). There are at least a constant times \(n\) terms in this subrange, and each term satisfies:

\[
i^2\geq (n/2)^2.
\]

Therefore, for sufficiently large \(n\):

\[
S(n)\geq
\left(\frac{n}{2}\right)
\left(\frac{n}{2}\right)^2
=\frac{n^3}{8}
\]

(ignoring rounding differences in the number of indices). Combining with the upper bound:

\[
\frac{n^3}{8}\leq S(n)\leq n^3
\]

under an appropriate choice of bounds for sufficiently large \(n\). It follows that:

\[
\boxed{\sum_{i=1}^{n}i^2=\Theta(n^3).}
\]

The technique of taking a subrange consisting of a fixed fraction of the last indices is very useful: if the terms in that subrange are all large, that subrange alone is enough to produce a lower bound for the entire sum.

## 3. Comparing a sum with an integral

Integrals allow us to evaluate a sum of discrete values using the area under a curve. The idea is based on comparing each rectangle with the corresponding portion of area.

Consider a non-negative and monotonic function \(f(x)\). If \(f\) is increasing, the value at the right endpoint of each interval is the largest. If \(f\) is decreasing, the value at the left endpoint is the largest. From this we obtain the inequalities below.

### 3.1. Non-negative and increasing function

If \(f(x)\) is non-negative and increasing on an appropriate interval, then for all \(n\geq 1\):

\[
\boxed{
\int_{0}^{n}f(x)\,dx
\leq
\sum_{i=1}^{n}f(i)
\leq
\int_{1}^{n+1}f(x)\,dx
}
\]

provided that the integrals exist.

Explanation:

- On the interval \([i-1,i]\), because \(f\) is increasing, \(f(x)\leq f(i)\). The area under the curve does not exceed the rectangle of height \(f(i)\). Summing over the intervals gives the left inequality.
- On the interval \([i,i+1]\), because \(f\) is increasing, \(f(x)\geq f(i)\). The rectangle of height \(f(i)\) does not exceed the area under the curve. Summing over the intervals gives the right inequality.

### 3.2. Non-negative and decreasing function

If \(f(x)\) is non-negative and decreasing on \([1,n+1]\), then:

\[
\boxed{
\int_{1}^{n+1}f(x)\,dx
\leq
\sum_{i=1}^{n}f(i)
\leq
f(1)+\int_{1}^{n}f(x)\,dx
}
\]

Explanation:

- On the interval \([i,i+1]\), \(f(x)\leq f(i)\), so the area under the curve does not exceed the rectangle of height \(f(i)\). Summing from \(i=1\) to \(n\) gives the lower bound.
- For \(i\geq 2\), on the interval \([i-1,i]\), \(f(x)\geq f(i)\). Therefore, \(f(i)\leq\int_{i-1}^{i}f(x)\,dx\). Summing the terms from \(2\) to \(n\), and keeping \(f(1)\) separate, gives the upper bound.

These inequalities do not require the sum to equal the integral. They only allow using integrals to bound the sum. This is an important point when applying them to algorithm analysis.

### 3.3. Visualizing with rectangles

~~~text
Hàm tăng:                 Hàm giảm:

       /                       \
      /                         \
  ___/|                      |---\
 |   ||                      |    \
 |___||___                  _|_____\__
  1  2  3                    1  2  3
  hình chữ nhật              hình chữ nhật
  đầu trái thấp              đầu trái cao
~~~

The diagram is only for intuition. When proving, use the exact inequality for increasing or decreasing functions and check the domain of integration.

## 4. Power sums: \(\sum i^k\)

Consider:

\[
S_k(n)=\sum_{i=1}^{n}i^k,\qquad k\geq 0
\]

where \(k\) is a constant.

The function \(f(x)=x^k\) is non-decreasing on \([0,\infty)\) when \(k\geq 0\). Using integral comparison:

\[
\int_0^n x^k\,dx
\leq
S_k(n)
\leq
\int_1^{n+1}x^k\,dx.
\]

We know:

\[
\int x^k\,dx=\frac{x^{k+1}}{k+1}
\quad (k\neq -1).
\]

Therefore:

\[
\frac{n^{k+1}}{k+1}
\leq
S_k(n)
\leq
\frac{(n+1)^{k+1}-1}{k+1}.
\]

Both sides have order \(n^{k+1}\), so:

\[
\boxed{
\sum_{i=1}^{n}i^k=\Theta(n^{k+1})
}
\]

for fixed and non-negative \(k\).

Some common cases:

| Sum | Asymptotic order |
|---|---|
| \(\sum_{i=1}^{n}1\) | \(\Theta(n)\) |
| \(\sum_{i=1}^{n}i\) | \(\Theta(n^2)\) |
| \(\sum_{i=1}^{n}i^2\) | \(\Theta(n^3)\) |
| \(\sum_{i=1}^{n}i^3\) | \(\Theta(n^4)\) |

### Example: nested loops

~~~text
for i = 1 to n:
    for j = 1 to i:
        for k = 1 to j:
            perform one constant-cost operation
~~~

For each \(i\), the total number of times the inner operation is performed is:

\[
\sum_{j=1}^{i}j=\Theta(i^2).
\]

The sum over all values of \(i\) is:

\[
T(n)=\sum_{i=1}^{n}\Theta(i^2)
=\Theta\left(\sum_{i=1}^{n}i^2\right)
=\Theta(n^3).
\]

This is an example showing that nested loops cannot always be handled by immediately multiplying the loop bounds. When an inner bound depends on an outer index, write out the nested sum and simplify layer by layer.

## 5. Harmonic sum: \(\sum 1/i\)

The harmonic sum is:

\[
H_n=\sum_{i=1}^{n}\frac{1}{i}
=1+\frac12+\frac13+\cdots+\frac1n.
\]

The function \(f(x)=1/x\) is non-negative and decreasing on \([1,\infty)\). By the integral inequality for decreasing functions:

\[
\int_1^{n+1}\frac{1}{x}\,dx
\leq H_n
\leq
1+\int_1^n\frac{1}{x}\,dx.
\]

Because:

\[
\int\frac{1}{x}\,dx=\ln x,
\]

we obtain:

\[
\ln(n+1)\leq H_n\leq 1+\ln n.
\]

Both sides have order \(\log n\), so:

\[
\boxed{H_n=\Theta(\log n).}
\]

The base of the logarithm does not affect the asymptotic order because:

\[
\log_a n=\frac{\ln n}{\ln a}
\]

for a fixed \(a>1\).

### Example: loop with step size depending on \(i\)

~~~text
count = 0
for i = 1 to n:
    for j = i to n step i:
        count = count + 1
~~~

For a value of \(i\), the inner loop runs:

\[
\left\lfloor\frac{n}{i}\right\rfloor
\]

times. The total number of operations is:

\[
S(n)=\sum_{i=1}^{n}\left\lfloor\frac{n}{i}\right\rfloor.
\]

For all \(x\geq 1\), we have:

\[
\frac{x}{2}\leq\lfloor x\rfloor\leq x.
\]

Substituting \(x=n/i\), since \(1\leq i\leq n\), we obtain:

\[
\frac{n}{2i}
\leq
\left\lfloor\frac{n}{i}\right\rfloor
\leq
\frac{n}{i}.
\]

Summing over \(i\):

\[
\frac{n}{2}H_n
\leq S(n)\leq nH_n.
\]

Because \(H_n=\Theta(\log n)\), we have:

\[
\boxed{S(n)=\Theta(n\log n).}
\]

This example illustrates how to combine two techniques: bound the floor function with a simple expression, then use the harmonic sum to evaluate the remaining sum.

## 6. \(p\)-series sum: \(\sum 1/i^p\)

Consider:

\[
P_p(n)=\sum_{i=1}^{n}\frac{1}{i^p},
\qquad p>0.
\]

The function \(f(x)=x^{-p}\) is non-negative and decreasing on \([1,\infty)\). Using integral comparison:

\[
\int_1^{n+1}x^{-p}\,dx
\leq P_p(n)
\leq 1+\int_1^n x^{-p}\,dx.
\]

There are two main cases.

### Case \(p=1\)

We obtain the harmonic sum:

\[
P_1(n)=H_n=\Theta(\log n).
\]

### Case \(p\neq 1\)

The integral is:

\[
\int x^{-p}\,dx
=\frac{x^{1-p}}{1-p}.
\]

Therefore:

\[
\int_1^n x^{-p}\,dx
=\frac{n^{1-p}-1}{1-p}.
\]

From the integral bounds, it follows that:

\[
P_p(n)=
\begin{cases}
\Theta(n^{1-p}), & 0<p<1,\\
\Theta(1), & p>1.
\end{cases}
\]

When \(p>1\), the partial sum is bounded above by a constant independent of \(n\), so it does not grow without bound. Since the sum is always at least its first term \(1\), its order is \(\Theta(1)\).

Summary table:

| Value of \(p\) | Order of \(\sum_{i=1}^{n}1/i^p\) |
|---|---|
| \(0<p<1\) | \(\Theta(n^{1-p})\) |
| \(p=1\) | \(\Theta(\log n)\) |
| \(p>1\) | \(\Theta(1)\) |

### Meaning in algorithm analysis

If an algorithm performs \(1/i^p\) units of work under a corresponding continuous cost model or weighted sum, different ranges of \(p\) yield very different growth rates. In discrete algorithms, \(p\)-series sums often appear when the number of operations at level \(i\) decreases as \(1/i^p\), or in probabilistic proofs and amortized analysis.

## 7. Geometric sums

Another common form of sum is:

\[
G(n)=1+q+q^2+\cdots+q^n.
\]

If \(q\neq 1\), the geometric progression formula gives:

\[
G(n)=\frac{q^{n+1}-1}{q-1}.
\]

Cases:

- If \(q>1\) is a constant, \(G(n)=\Theta(q^n)\).
- If \(0<q<1\) is a constant, \(G(n)=\Theta(1)\).
- If \(q=1\), \(G(n)=n+1=\Theta(n)\).

A geometric sum can also be bounded without using the exact formula. For \(q>1\), the last term has order \(q^n\), and the sum does not exceed a constant times the last term:

\[
q^n\leq G(n)
\leq q^n\left(1+\frac1q+\frac1{q^2}+\cdots\right)
=O(q^n).
\]

### Example: range-doubling algorithm

~~~text
i = 1
while i <= n:
    process one item
    i = 2 * i
~~~

The values of \(i\) are \(1,2,4,8,\ldots\). After \(k\) iterations, \(i=2^k\). The loop stops when \(2^k>n\), so:

\[
k>\log_2 n.
\]

The number of iterations is \(\Theta(\log n)\). If each iteration also processes a block of size proportional to \(i\), the total work can be:

\[
1+2+4+\cdots+2^k=\Theta(2^k),
\]

and \(k\) must be determined from the stopping condition before concluding the complexity.

## 8. Sums with logarithms

Expressions containing logarithms appear in divide-and-conquer algorithms and in loops whose number of operations changes slowly.

Consider:

\[
S(n)=\sum_{i=1}^{n}\log i.
\]

The function \(f(x)=\log x\) is increasing on \([1,\infty)\), so we can use integral bounds:

\[
\int_1^n\log x\,dx
\leq S(n)
\leq \int_1^{n+1}\log x\,dx.
\]

We have:

\[
\int\ln x\,dx=x\ln x-x.
\]

Therefore:

\[
\int_1^n\ln x\,dx=n\ln n-n+1.
\]

Both the lower bound and the upper bound have order \(n\log n\), so:

\[
\boxed{\sum_{i=1}^{n}\log i=\Theta(n\log n).}
\]

If a logarithm of another base is used, the result only changes by a constant factor.

### Example: each iteration processes a decreasing number of steps

Suppose in iteration \(i\), a procedure performs \(\lfloor\log_2 i\rfloor\) operations. The total number of operations is:

\[
S(n)=\sum_{i=1}^{n}\lfloor\log_2 i\rfloor.
\]

Because for \(i\geq 2\):

\[
\log_2 i-1
\leq \lfloor\log_2 i\rfloor
\leq \log_2 i,
\]

the sum is bounded by the logarithmic sum plus or minus a linear amount. Because \(n\log n\) grows faster than \(n\), we deduce:

\[
S(n)=\Theta(n\log n).
\]

## 9. Index-range splitting technique

Not every sum requires an integral. A useful approach is to split the index range into segments so that each segment has a simple bound.

For example:

\[
S(n)=\sum_{i=1}^{n}\frac{i}{n+i}.
\]

For \(1\leq i\leq n\), we have \(n+i\leq 2n\), so:

\[
\frac{i}{n+i}\geq \frac{i}{2n}.
\]

On the other hand, \(n+i\geq n\), so:

\[
\frac{i}{n+i}\leq \frac{i}{n}.
\]

Summing the inequalities:

\[
\frac{1}{2n}\sum_{i=1}^{n}i
\leq S(n)\leq
\frac{1}{n}\sum_{i=1}^{n}i.
\]

Because \(\sum i=\Theta(n^2)\), we obtain:

\[
S(n)=\Theta(n).
\]

This technique is often simpler than finding an antiderivative. Try comparing the denominator or numerator with expressions that are easy to sum before turning to integrals.

### Splitting the range into two halves

For sums that behave differently at the beginning and the end of the range, we can write:

\[
S(n)=\sum_{i=1}^{\lfloor n/2\rfloor}a_i
+\sum_{i=\lfloor n/2\rfloor+1}^{n}a_i.
\]

Then, evaluate each part separately. For instance, if in the second half there are \(\Theta(n)\) terms and each term is at least \(c n^2\), then the second half alone gives a lower bound of \(\Omega(n^3)\).

Splitting the range is especially useful when the function is not monotonic over the entire range but can be partitioned into several monotonic segments.

## 10. Applying sum bounds to algorithm analysis

Once you have a sum, decide what kind of bound is needed.

- **Upper bound \(O(g(n))\):** sufficient when the goal is to prove the algorithm does not exceed an asymptotic cost level.
- **Lower bound \(\Omega(g(n))\):** useful when needing to prove the algorithm must spend at least a certain cost level.
- **Tight bound \(\Theta(g(n))\):** requires both sides and accurately describes the growth order.

For example, a nested loop has cost:

\[
T(n)=\sum_{i=1}^{n}(2i+5).
\]

For \(i\geq 1\):

\[
2i\leq 2i+5\leq 7i.
\]

Because the sum \(1+2+\cdots+n=\Theta(n^2)\), we have:

\[
T(n)=\Theta(n^2).
\]

If one only proves \(T(n)=O(n^2)\), the conclusion is still true, but it does not indicate whether a lower bound of the same order exists.

### A practical procedure

When analyzing a sum from pseudocode, follow these steps:

1. Explicitly write the running range of each index, including start condition, end condition, and step size.
2. Determine the cost in the loop body; do not assume every iteration has the same number of operations.
3. Write a single-layer sum or a nested sum.
4. Check whether the terms are non-negative and whether the corresponding function is increasing or decreasing.
5. Try bounding term by term or splitting the range first.
6. If the function is monotonic and its antiderivative is easy to compute, use the integral inequalities.
7. Find both an upper bound and a lower bound if you want to conclude \(\Theta\).
8. Check small values, boundary conditions, and assumptions about constants.

## 11. Common mistakes

**Treating a sum as equal to an integral.** A sum is a discrete quantity, while an integral is a continuous area. Integral comparison gives inequalities, not a general equality.

**Using the wrong inequality direction.** For an increasing function, the right endpoint is larger than the left endpoint; for a decreasing function, the comparison direction reverses. Check monotonicity before applying the formula.

**Omitting a term at the start of the sum.** The upper bound for a decreasing function usually has an extra \(f(1)\). If this term is omitted, the proof may be wrong, even though the asymptotic order sometimes remains unchanged.

**Finding only an upper bound and concluding \(\Theta\).** An upper bound \(O(n^2)\) is not enough to prove a tight bound. A lower bound \(\Omega(n^2)\) is also needed.

**Using the largest term to draw too strong a conclusion.** From \(a_i\leq n^2\) and having \(n\) terms, we only deduce that the sum does not exceed \(n^3\). To get \(\Theta(n^3)\), we need to prove that the sum is also at least a constant times \(n^3\).

**Forgetting the monotonicity condition.** The integral inequalities in this lesson require the function to be non-negative and monotonic on the range under consideration. If the function oscillates, split the range, take absolute values, or find another way to bound it.

**Failing to distinguish integer indices from continuous variables.** When using integrals, one must clearly identify the intervals \([i-1,i]\), \([i,i+1]\), and the domain of integration. Changing bounds arbitrarily can drop a term or reverse the inequality direction.

**Ignoring constants and domains of applicability.** Asymptotic bounds only need to hold from a sufficiently large threshold onward, but the inequalities used in the proof must still have clear conditions.

## 12. Self-check exercises

### Exercise 1 — Linear sum

Evaluate:

\[
S(n)=\sum_{i=1}^{n}(4i+7).
\]

Find an upper bound and a lower bound to conclude the asymptotic order.

**Hint:** For \(i\geq 1\), \(4i\leq 4i+7\leq 11i\). Compare with the sum \(1+\cdots+n\).

### Exercise 2 — Sum of squares

Use integral comparison to prove:

\[
\sum_{i=1}^{n}i^2=\Theta(n^3).
\]

**Hint:** Use the increasing function \(f(x)=x^2\), then compare with \(\int_0^n x^2dx\) and \(\int_1^{n+1}x^2dx\).

### Exercise 3 — Harmonic sum

Prove:

\[
\ln(n+1)\leq
\sum_{i=1}^{n}\frac1i
\leq 1+\ln n.
\]

From there, deduce the asymptotic order of the sum.

**Hint:** Use the decreasing function \(f(x)=1/x\).

### Exercise 4 — Index-dependent loop

~~~text
for i = 1 to n:
    for j = i to n step i:
        perform one constant-cost operation
~~~

Determine the number of times the operation in the loop body is executed and prove that the sum is \(\Theta(n\log n)\).

**Hint:** Write \(\sum_{i=1}^{n}\lfloor n/i\rfloor\), bound the floor between \(n/(2i)\) and \(n/i\), then use the harmonic sum.

### Exercise 5 — \(p\)-series sum

Given:

\[
P_p(n)=\sum_{i=1}^{n}\frac1{i^p},\qquad p>0.
\]

State the asymptotic order in the three cases \(0<p<1\), \(p=1\), and \(p>1\).

**Hint:** Compute \(\int_1^n x^{-p}dx\) and consider \(p=1\) separately.

### Exercise 6 — Logarithmic sum

Prove:

\[
\sum_{i=1}^{n}\log i=\Theta(n\log n).
\]

**Hint:** The function \(\log x\) is increasing on \([1,\infty)\). Use integral bounds and the antiderivative \(x\ln x-x\).

### Exercise 7 — Bounding a rational sum

Given:

\[
S(n)=\sum_{i=1}^{n}\frac{i}{n+i}.
\]

Find two simple expressions that bound each term from above and below to determine the order of \(S(n)\).

**Hint:** For \(1\leq i\leq n\), \(n\leq n+i\leq 2n\). Compare with \(i/n\) and \(i/(2n)\).

## 13. Lesson completion criteria

You have mastered bounding sums using upper bounds, lower bounds, and integrals when you can:

- Convert loop iteration counts into a sum over the exact index range.
- Sum term-by-term inequalities to create sum bounds.
- Use a subrange of indices to prove a lower bound.
- Distinguish integral inequalities for increasing and decreasing functions.
- Derive the order of power sums, harmonic sums, \(p\)-series sums, geometric sums, and logarithmic sums.
- Analyze nested loops with index-dependent bounds.
- Combine upper and lower bounds to conclude \(\Theta\).
- State clearly the monotonicity condition, non-negativity, and applicability threshold of the inequalities.

Bounding sums is a central step when turning pseudocode into a cost model. Upper bounds tell us the maximum amount of work to consider, lower bounds confirm that the amount of work cannot be lower, and integrals provide a systematic tool to compare discrete sums with continuous functions. When these techniques are combined properly, we can derive the growth order of many algorithms without computing every single operation exactly.
