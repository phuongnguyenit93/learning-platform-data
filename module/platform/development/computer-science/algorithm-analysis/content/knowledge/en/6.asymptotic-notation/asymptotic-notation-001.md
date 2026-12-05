# Definition of O using constants and a sufficiently large threshold

When analyzing an algorithm, we often express the number of operations or the amount of memory needed as a function of the input size. The \(O\) notation describes an **asymptotic upper bound** of that function: from a sufficiently large input size onward, the function is bounded by a fixed multiple of a comparison function.

The core of the definition consists of two components:

- **Constant \(c\):** limits the multiplicative factor allowed to bound the function.
- **Threshold \(n_0\):** the input size starting from which the inequality must always hold.

We do not need the inequality to hold for all small inputs. We need to find a fixed pair \(c,n_0\) such that the inequality holds for **all** inputs \(n\) from \(n_0\) onward.

After this lesson, you will be able to state the definition of \(O\) using quantifiers, prove that a function belongs to \(O(g(n))\) by choosing \(c\) and \(n_0\), recognize an invalid upper bound, and explain the meaning of that bound when evaluating the time or memory of an algorithm.

## 1. Why do we need an asymptotic upper bound?

Suppose an algorithm performs approximately \(T(n)=6n+20\) operations when the input has size \(n\). As \(n\) grows, the \(6n\) part grows with the input, while \(20\) is a fixed cost. We want to describe the main growth rate without carrying every constant into every comparison.

For \(n\geq 10\), we have \(20\leq 2n\), therefore:

\[
T(n)=6n+20\leq 6n+2n=8n.
\]

Thus, from the threshold \(n_0=10\) onward, \(T(n)\) does not exceed \(8n\). We conclude \(T(n)=O(n)\).

This conclusion does not say that the algorithm always performs exactly \(8n\) operations. Nor does it say that \(T(n)\) equals \(n\). It only says that there is a fixed factor to bound \(T(n)\) by a linear function when the input is sufficiently large.

That is how \(O\) notation helps us compare the growth rates of solutions as the input scale changes.

## 2. Formal definition

Given two functions \(f(n)\) and \(g(n)\), where \(n\) is the input size and \(g(n)\) is positive from some threshold onward. We say:

\[
f(n)=O(g(n))
\]

if there exist two constants \(c>0\) and \(n_0\geq 0\) such that:

\[
\boxed{0\leq f(n)\leq c\,g(n)\quad\text{for all }n\geq n_0}
\]

This is the form commonly used when \(f\) and \(g\) are non-negative cost functions, such as the number of operations or the number of memory cells.

For functions that can take negative values, the general form uses absolute values:

\[
f(n)=O(g(n))
\iff
\exists c>0,\ n_0\geq 0:\ \forall n\geq n_0,
\quad |f(n)|\leq c|g(n)|.
\]

In algorithm analysis, complexity functions are usually non-negative, so we mainly use the form of the inequality without absolute values.

Pay attention to the order of quantifiers in the definition:

1. **There exists** a constant \(c>0\).
2. **There exists** a threshold \(n_0\).
3. For **all** \(n\geq n_0\), the inequality must hold.

We choose \(c\) and \(n_0\) once for the function under consideration. They must not be changed for each value of \(n\). Once chosen, the inequality must hold for the entire tail of the domain.

### Meaning of each component

| Component | Meaning | What to check |
|---|---|---|
| \(f(n)\) | Function to be bounded, for example the number of operations of the algorithm | Correctly identify the quantity and input size |
| \(g(n)\) | Function used as the growth benchmark | The function must be positive from a threshold onward in standard usage |
| \(c\) | Fixed multiplicative factor | Must be a positive number, independent of \(n\) |
| \(n_0\) | Threshold where the bound begins to apply | Every \(n\geq n_0\) must satisfy the inequality |

The threshold \(n_0\) does not necessarily have to be large in a practical sense. It can be \(0\), \(1\), \(2\), or a very large number. The phrase "sufficiently large" only means that all values beyond the chosen threshold satisfy the bound.

## 3. How to prove a function belongs to \(O(g(n))\)

A direct proof usually has four steps.

**Step 1 — Identify the two functions.** Write clearly the function to be bounded \(f(n)\) and the benchmark function \(g(n)\). Do not omit the domain of \(n\); for algorithmic problems, \(n\) is usually a non-negative integer or a positive integer.

**Step 2 — Choose a threshold \(n_0\).** Choose a threshold that makes simple inequalities hold. For example, when \(n\geq 1\), we have \(1\leq n\leq n^2\leq n^3\). When \(n\geq 2\), \(\log_2 n\geq 1\).

**Step 3 — Bound the components.** Transform \(f(n)\) to bring it into a form that does not exceed a multiple of \(g(n)\). You can bound each term separately and then add them together.

**Step 4 — Choose \(c\) and conclude.** Combine the coefficients into a positive constant \(c\), then explicitly state that the inequality holds for all \(n\geq n_0\). This is the step that fully verifies the definition.

It is not necessary to find the smallest \(c\) or the smallest \(n_0\). Finding a valid pair is enough.

## 4. Examples of proofs using constants and thresholds

### Example 1: Linear function plus a constant

Consider:

\[
f(n)=6n+20.
\]

We want to prove \(f(n)=O(n)\). Choose \(n_0=10\). For all \(n\geq 10\), we have \(20\leq 2n\), so:

\[
6n+20\leq 6n+2n=8n.
\]

Choose \(c=8\). The pair \(c=8,n_0=10\) satisfies the definition, therefore:

\[
\boxed{6n+20=O(n).}
\]

We can also choose another pair, such as \(c=26,n_0=1\), because \(6n+20\leq 26n\) for all \(n\geq 1\). A function can have many valid pairs of constants and thresholds.

### Example 2: Quadratic polynomial

Consider:

\[
f(n)=5n^2+2n+9.
\]

We need to prove \(f(n)=O(n^2)\). For all \(n\geq 1\):

\[
2n\leq 2n^2,\qquad 9\leq 9n^2.
\]

Therefore:

\[
\begin{aligned}
5n^2+2n+9
&\leq 5n^2+2n^2+9n^2\\
&=16n^2.
\end{aligned}
\]

Choose \(c=16,n_0=1\). We have:

\[
\boxed{5n^2+2n+9=O(n^2).}
\]

This is a common pattern: when \(n\geq 1\), lower-order terms can be bounded by a multiple of the highest-order term.

### Example 3: Function with a logarithm

Consider:

\[
f(n)=4n\log_2 n+3n,\qquad n\geq 2.
\]

We want to prove \(f(n)=O(n\log n)\). Since \(n\geq 2\), we have \(\log_2 n\geq 1\), which implies:

\[
3n\leq 3n\log_2 n.
\]

Thus:

\[
4n\log_2 n+3n\leq 7n\log_2 n.
\]

Choose \(c=7,n_0=2\). Conclusion:

\[
\boxed{4n\log_2 n+3n=O(n\log n).}
\]

### Example 4: Very large additive constant

Consider:

\[
f(n)=1000n+10^9.
\]

Choose \(n_0=10^9\). For all \(n\geq n_0\), we have \(10^9\leq n\), so:

\[
1000n+10^9\leq 1000n+n=1001n.
\]

Choose \(c=1001\). Therefore \(f(n)=O(n)\).

This example shows that the threshold \(n_0\) can be very large. Asymptotic notation describes behavior as the input size approaches infinity; it does not guarantee that the chosen bound is useful for all input sizes commonly encountered in practice.

## 5. Connection to counting algorithm operations

Suppose a program has a nested loop and a single loop:

~~~text
for i = 1 to n:
    for j = 1 to n:
        thực hiện một thao tác có chi phí cố định

for k = 1 to n:
    thực hiện một thao tác có chi phí cố định
~~~

The nested loop executes the inner operation \(n\times n=n^2\) times. The single loop executes \(n\) times. If each operation has a fixed cost, we can express the total cost in the form:

\[
T(n)=a n^2+b n+d,
\]

where \(a,b,d\geq 0\) are constants depending on the implementation and the counting model.

For \(n\geq 1\), we have \(n\leq n^2\) and \(1\leq n^2\). Therefore:

\[
\begin{aligned}
T(n)&=a n^2+b n+d\\
&\leq a n^2+b n^2+d n^2\\
&=(a+b+d)n^2.
\end{aligned}
\]

Choose \(c=a+b+d\) (if this sum is \(0\), any \(c>0\) can be chosen) and \(n_0=1\). We conclude \(T(n)=O(n^2)\).

The same reasoning can be applied to memory. If \(S(n)\) is the maximum number of memory cells required and we can prove \(S(n)\leq c n^2\) for all \(n\geq n_0\), then \(S(n)=O(n^2)\). It is necessary to specify clearly whether time or memory is being analyzed, because the two quantities can have different growth rates.

When using \(O\) for an algorithm, also specify the type of analysis: worst-case, average-case, or best-case. The \(O\) notation by itself only describes an upper bound of the chosen function; it does not by itself determine which case we are considering.

## 6. When is an upper bound invalid?

One cannot simply pick a slightly slower-growing benchmark function and expect to find a constant \(c\) to bound the function under consideration.

Consider the claim:

\[
n^2=O(n).
\]

If the claim is true, there must exist \(c>0,n_0\) such that:

\[
n^2\leq cn\quad\text{for all }n\geq n_0.
\]

For \(n\geq 1\), dividing both sides by \(n\) yields \(n\leq c\). But \(n\) can be arbitrarily large. We can always choose an integer \(n\geq n_0\) and \(n>c\), at which point the inequality no longer holds. This contradicts the requirement that it hold for all \(n\geq n_0\).

Therefore:

\[
\boxed{n^2\notin O(n).}
\]

A useful check is to examine the ratio \(f(n)/g(n)\) when \(g(n)>0\). If the ratio grows without bound as \(n\) approaches infinity, no constant \(c\) will satisfy the definition. Conversely, if the ratio is bounded from some threshold onward, we can use an upper bound of the ratio as \(c\).

## 7. Consequences to understand properly

### A function can have many \(O\) bounds

For \(n\geq 1\), we have \(n^2\leq n^3\leq n^4\). Therefore:

\[
n^2=O(n^2),\qquad n^2=O(n^3),\qquad n^2=O(n^4).
\]

All of these are true, but they provide different levels of information. \(O(n^2)\) is a tighter growth bound than \(O(n^3)\) and \(O(n^4)\). Therefore, when reporting complexity, state the most useful and tightest upper bound that the analysis proves.

### \(O(g(n))\) does not mean "equal to \(g(n)\)"

The notation \(f(n)=O(g(n))\) does not assert that \(f(n)\) has the same growth rate as \(g(n)\). For example, \(n=O(n^2)\), but \(n^2\) is not \(O(n)\). An upper bound can be much looser than the actual growth rate.

Three notations are commonly used together:

| Notation | Intuitive meaning | Typical condition |
|---|---|---|
| \(O(g(n))\) | Asymptotic upper bound | \(f(n)\leq c g(n)\) from some threshold onward |
| \(\Omega(g(n))\) | Asymptotic lower bound | \(f(n)\geq c g(n)\) from some threshold onward, with \(c>0\) |
| \(\Theta(g(n))\) | Tight bound of the same order | There exist \(c_1,c_2>0\) such that \(c_1g(n)\leq f(n)\leq c_2g(n)\) from some threshold onward |

For example, \(3n+5=\Theta(n)\), because this function has both a linear upper bound and a linear lower bound when \(n\) is sufficiently large. Proving only \(3n+5=O(n)\) only confirms the upper bound; it is not enough to conclude \(\Theta(n)\).

### Changing the logarithm base does not change the asymptotic order

For fixed bases \(a,b>1\):

\[
\log_a n=\frac{\log_b n}{\log_b a}.
\]

The factor \(1/\log_b a\) is a positive constant. Therefore, logarithms in different fixed bases only differ by a multiplicative factor and have the same order \(O(\log n)\).

### Constants can depend on fixed parameters

In the definition, \(c\) and \(n_0\) must not depend on \(n\). However, they can depend on another parameter if the problem states that parameter is held fixed. For instance, when analyzing an algorithm in terms of \(n\) with the number of threads \(p\) held fixed, the constant can depend on \(p\). If \(p\) also grows with the input, \(p\) needs to be included in the model instead of treating it as a constant.

## 8. Common mistakes

**Checking only a few input values.** An inequality holding for \(n=1,2,3\) does not prove it holds for all \(n\geq n_0\). The proof must cover the entire tail of the domain.

**Choosing \(c\) that varies with \(n\).** If each input requires a different factor, then we have not found the constant in the definition. Find a single fixed factor that works for all \(n\geq n_0\).

**Forgetting to state the threshold.** When using an inequality that only holds from \(n\geq 2\) or \(n\geq 10\), the corresponding threshold must be explicitly stated. It must not be applied to the entire domain without checking.

**Confusing an upper bound with a tight bound.** From \(f(n)=O(n^3)\), one cannot conclude that the function actually grows cubically. To assert the same order, one also needs to prove a lower bound to obtain \(\Theta(n^3)\).

**Omitting the quantity being measured.** \(O(n^2)\) in the number of operations does not automatically mean that memory is also \(O(n^2)\). Formulate and analyze separate functions for time and memory.

**Treating \(O\) as a prediction of actual runtime.** This notation omits part of the information about constants and small sizes. Two algorithms both in \(O(n^2)\) can still have very different runtimes on a real machine due to constants, data structures, memory access, I/O, and implementation details.

## 9. Self-check exercises

### Exercise 1

Prove \(7n+15=O(n)\).

**Hint:** For \(n\geq 1\), we have \(15\leq 15n\). One can choose \(c=22,n_0=1\).

### Exercise 2

Prove \(3n^3+9n^2+2=O(n^3)\).

**Hint:** For \(n\geq 1\), both \(n^2\leq n^3\) and \(1\leq n^3\). Hence:

\[
3n^3+9n^2+2\leq 14n^3.
\]

One can choose \(c=14,n_0=1\).

### Exercise 3

A student claims \(4n^2+3n=O(n)\) because the coefficients \(4\) and \(3\) can be dropped. Is this claim true or false?

**Answer:** False. Dividing the assumed inequality \(4n^2+3n\leq cn\) by \(n>0\) gives \(4n+3\leq c\). The left-hand side grows without bound, so there exists no constant \(c\) satisfying it for all sufficiently large \(n\). This function belongs to \(O(n^2)\), not \(O(n)\).

### Exercise 4

For \(f(n)=n+100\), find a pair \(c,n_0\) to prove \(f(n)=O(n)\). Is it mandatory to find the smallest pair?

**Answer:** Choose \(n_0=1,c=101\). When \(n\geq 1\), we have \(100\leq 100n\), so \(n+100\leq 101n\). It is not necessary to find the smallest pair; any valid pair suffices.

## 10. Quick checklist for verifying an \(O\) claim

When encountering a claim \(f(n)=O(g(n))\), ask yourself:

1. Are \(f(n)\) and \(g(n)\) clearly defined? What size does \(n\) measure?
2. Is \(g(n)\) positive from some threshold onward?
3. Can a constant \(c>0\) independent of \(n\) be chosen?
4. Is there a threshold \(n_0\) such that the inequality holds for all \(n\geq n_0\)?
5. Is the stated conclusion an upper bound \(O\), or is there sufficient proof for a tight bound \(\Theta\)?

The definition using \(c\) and \(n_0\) is the foundation for analyzing asymptotic notation. When a cost expression can be turned into an inequality holding from a fixed threshold onward, we have formally proved an upper bound \(O\) and can use it to compare the growth rates of algorithms.
