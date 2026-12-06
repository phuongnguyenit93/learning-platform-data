# Comparing n^(log n), 2^n, and n!

As input size increases, cost functions can grow at very different rates. The three expressions \(n^{\log n}\), \(2^n\), and \(n!\) all grow rapidly, yet they do not belong to the same order. To compare them accurately, we need to examine their behavior as \(n\) approaches infinity, rather than merely testing a few small values.

The key result of this lesson is the growth order:

\[
\boxed{n^{\log n}\ll 2^n\ll n!}
\]

Here, the symbol \(\ll\) is understood in the sense that the function on the left is strictly smaller asymptotically than the function on the right: the ratio between the left function and the right function approaches \(0\).

This lesson belongs to the **Computer Science Algorithm Analysis** course, which studies the correctness, time, and memory of algorithms by input scale. We will use logarithms, ratios, and Stirling's formula to prove the growth order, explain the significance of each function in algorithm design, and identify common mistakes when comparing complexity.

## 1. Preparation: understanding the notation and logarithm base

In this lesson, \(n\) is a positive integer and we consider the limit as \(n\to\infty\). The notation \(\log n\) can use any fixed base greater than \(1\). To make transformations explicit, when concrete calculation is needed we choose:

\[
\log n=\log_2 n.
\]

Changing the base of the logarithm only multiplies \(\log n\) by a positive constant. However, in the expression \(n^{\log n}\), changing the logarithm base alters a constant in the exponent. That does not change the comparison order with \(2^n\) and \(n!\), provided the logarithm base is kept fixed.

A few notations we need to use:

- \(f(n)=O(g(n))\): \(f\) is asymptotically upper-bounded by a fixed multiple of \(g\).
- \(f(n)=\Omega(g(n))\): \(f\) is asymptotically lower-bounded by a fixed positive multiple of \(g\).
- \(f(n)=\Theta(g(n))\): \(f\) and \(g\) bound each other by two fixed positive multiples from some threshold onward.
- \(f(n)=o(g(n))\): \(f\) is strictly smaller than \(g\) asymptotically, meaning \(f(n)/g(n)\to 0\).

Therefore, the conclusion \(n^{\log n}\ll 2^n\ll n!\) can be written precisely as:

\[
n^{\log n}=o(2^n),
\qquad
2^n=o(n!).
\]

These are statements about growth rates, not inequalities that necessarily hold at every small value of \(n\).

## 2. Viewing the three functions in logarithmic form

For positive functions, taking the logarithm helps convert powers and factorials into expressions that are easier to compare. Because the logarithm is an increasing function, if:

\[
\ln f(n)<\ln g(n),
\]

then \(f(n)<g(n)\). When examining growth rates, we often compare the difference:

\[
\ln f(n)-\ln g(n)
=
\ln\frac{f(n)}{g(n)}.
\]

If this difference approaches \(-\infty\), the ratio \(f(n)/g(n)\) approaches \(0\). If the difference approaches \(+\infty\), the ratio approaches infinity.

The three expressions under consideration have natural logarithms:

\[
\ln(n^{\log_2 n})
=(\log_2 n)\ln n,
\]

\[
\ln(2^n)=n\ln 2,
\]

and:

\[
\ln(n!)=\sum_{i=1}^{n}\ln i.
\]

Viewed in this form, we see:

- \(n^{\log n}\) corresponds to an expression of order like \((\log n)^2\).
- \(2^n\) corresponds to an expression linear in \(n\).
- \(n!\) corresponds to a logarithmic sum of order approximately \(n\log n\).

Since:

\[
(\log n)^2\ll n\ll n\log n,
\]

we expect the growth order of the three functions to be \(n^{\log n}\), then \(2^n\), and then \(n!\). The following sections prove each relationship.

## 3. Comparing \(n^{\log n}\) with \(2^n\)

Set \(f(n)=n^{\log_2 n}\) and \(g(n)=2^n\). We examine the ratio:

\[
\frac{f(n)}{g(n)}
=
\frac{n^{\log_2 n}}{2^n}.
\]

Using the identity \(a^b=2^{b\log_2 a}\), we write:

\[
n^{\log_2 n}
=
2^{(\log_2 n)(\log_2 n)}
=
2^{(\log_2 n)^2}.
\]

Therefore:

\[
\frac{n^{\log_2 n}}{2^n}
=
2^{(\log_2 n)^2-n}.
\]

We know:

\[
\lim_{n\to\infty}\frac{(\log_2 n)^2}{n}=0.
\]

In other words, \(n\) grows faster than \((\log n)^2\). Thus:

\[
(\log_2 n)^2-n\to-\infty.
\]

It follows that:

\[
\lim_{n\to\infty}
\frac{n^{\log_2 n}}{2^n}
=
\lim_{n\to\infty}2^{(\log_2 n)^2-n}
=0.
\]

Hence:

\[
\boxed{n^{\log n}=o(2^n).}
\]

### Why is \(n\) larger than \((\log n)^2\)?

We can substitute \(x=\log_2 n\), so that \(n=2^x\). The ratio to examine becomes:

\[
\frac{(\log_2 n)^2}{n}
=
\frac{x^2}{2^x}.
\]

As \(x\to\infty\), the exponential function \(2^x\) grows faster than the polynomial \(x^2\), so the ratio approaches \(0\).

Another way is to use L'Hôpital's rule for a continuous variable:

\[
\lim_{x\to\infty}\frac{x^2}{2^x}
=
\lim_{x\to\infty}\frac{2x}{2^x\ln 2}
=
\lim_{x\to\infty}\frac{2}{2^x(\ln 2)^2}
=0.
\]

For integer \(n\), the limit conclusion remains unchanged when considering the subsequence at integer values.

### Meaning of the result

The function \(n^{\log n}\) is larger than every polynomial of fixed degree, yet still smaller than the exponential function \(2^n\). It lies between the polynomial group and the exponential group.

To see that it is larger than every \(n^k\) with fixed \(k\), examine:

\[
\frac{n^{\log_2 n}}{n^k}
=
n^{\log_2 n-k}.
\]

When \(n\) is sufficiently large, \(\log_2 n-k\) grows without bound, so the ratio approaches infinity. Therefore:

\[
n^k=o(n^{\log n})
\]

for every constant \(k>0\).

Thus, \(n^{\log n}\) is usually classified in the *quasi-polynomial* group: it grows faster than every fixed-degree polynomial yet slower than \(2^n\).

## 4. Comparing \(2^n\) with \(n!\)

The factorial is defined as:

\[
n!=1\cdot2\cdot3\cdots n.
\]

We want to prove:

\[
2^n=o(n!),
\]

or equivalently:

\[
\frac{2^n}{n!}\to 0.
\]

This can be proven by taking logarithms and using Stirling's formula.

### 4.1. Using Stirling's formula

Stirling's formula states:

\[
n!\sim \sqrt{2\pi n}\left(\frac{n}{e}\right)^n.
\]

Taking the base-\(2\) logarithm:

\[
\log_2(n!)
=
\frac12\log_2(2\pi n)
+n\log_2 n
-n\log_2 e
+o(1).
\]

Meanwhile:

\[
\log_2(2^n)=n.
\]

The difference of the two logarithms is:

\[
\begin{aligned}
\log_2(n!)-\log_2(2^n)
&=n\log_2 n
-n\log_2 e
-n\\
&\quad+\frac12\log_2(2\pi n)+o(1).
\end{aligned}
\]

Grouping the linear terms in \(n\):

\[
n(\log_2 n-\log_2 e-1)+O(\log n).
\]

Because \(\log_2 n\to\infty\), the dominant term grows as \(n\log n\) and the difference approaches \(+\infty\). Therefore:

\[
\frac{n!}{2^n}\to\infty,
\]

or:

\[
\boxed{2^n=o(n!).}
\]

### 4.2. A simple proof using the product of the last factors

Stirling's formula is not strictly required to prove this ordering. For even \(n\), in the product:

\[
n!=1\cdot2\cdots\frac n2
\cdot\left(\frac n2+1\right)\cdots n,
\]

there are \(n/2\) trailing factors, each at least \(n/2\). All remaining factors are at least \(1\). Therefore:

\[
n!\geq \left(\frac n2\right)^{n/2}.
\]

Dividing both sides by \(2^n\):

\[
\frac{n!}{2^n}
\geq
\frac{(n/2)^{n/2}}{2^n}
=
\left(\sqrt{\frac n8}\right)^n.
\]

The right-hand side approaches infinity as \(n\to\infty\). Therefore, \(n!/2^n\to\infty\), confirming:

\[
2^n=o(n!).
\]

For odd \(n\), one can take the last \(\lfloor n/2\rfloor\) factors and argue similarly; the conclusion does not change.

### Meaning of the result

\(2^n\) counts the number of binary strings of length \(n\), or the number of subsets of an \(n\)-element set. \(n!\) counts the number of permutations of \(n\) distinct elements.

Each element having two states (chosen/not chosen) produces \(2^n\) subsets. In contrast, when constructing a permutation, the number of choices decreases from \(n\), \(n-1\), ..., down to \(1\), producing \(n!\) orderings. In terms of growth, the number of permutations exceeds the number of subsets by an ever-growing ratio.

## 5. Combined growth order

From the two proven results:

\[
n^{\log n}=o(2^n)
\]

and:

\[
2^n=o(n!),
\]

we obtain the strict ordering:

\[
\boxed{
n^{\log n}\ll 2^n\ll n!
}
\]

By transitivity of the \(o\) relation, it also follows that:

\[
n^{\log n}=o(n!).
\]

We can place the three functions in a table:

| Function | Form after taking logarithm | Growth group | Position |
|---|---|---|---|
| \(n^{\log n}\) | \(\Theta((\log n)^2)\) on logarithmic scale | Quasi-polynomial | Slowest of the three functions |
| \(2^n\) | \(\Theta(n)\) on logarithmic scale | Exponential | In the middle |
| \(n!\) | \(\Theta(n\log n)\) on logarithmic scale | Factorial, faster than \(c^n\) for any fixed \(c\) | Fastest |

The "after taking logarithm" column describes the order of \(\log f(n)\), not the direct order of \(f(n)\). For example, \(\log(n!)=\Theta(n\log n)\) does not mean \(n!=\Theta(n\log n)\); the factorial is a vastly larger function.

### Growth order is not the value at one specific input

With \(\log=\log_2\), at \(n=16\):

\[
16^{\log_2 16}=16^4=2^{16}.
\]

The two functions are equal at this value. That does not contradict the conclusion:

\[
n^{\log_2 n}=o(2^n).
\]

The notation \(o\) only says that the ratio approaches \(0\) as \(n\) grows without bound. Two functions can still be equal or have the opposite ordering at some small values.

## 6. How to compare fast-growing functions

When comparing two positive functions \(f(n)\) and \(g(n)\), a useful procedure is:

1. Specify the domain of \(n\) and the logarithm base.
2. Examine the ratio \(f(n)/g(n)\).
3. If both functions involve powers or factorials, take logarithms to simplify the ratio.
4. Compare the dominant terms in \(\ln f(n)\) and \(\ln g(n)\).
5. If the logarithm difference approaches \(-\infty\), conclude \(f=o(g)\); if it approaches \(+\infty\), conclude \(f/g\to\infty\).
6. If the difference approaches a finite constant, the ratio approaches a positive constant; hence the two functions have the same \(\Theta\) order.
7. State clearly whether the conclusion is \(O\), \(\Omega\), \(\Theta\), or \(o\), without using the phrase "faster" without specifying the direction of comparison.

### Example comparing \(n^3\) and \(n^{\log n}\)

Examine:

\[
\frac{n^3}{n^{\log_2 n}}
=
n^{3-\log_2 n}.
\]

When \(n\) is sufficiently large, \(\log_2 n>3\), so the exponent is negative and its magnitude grows without bound. Therefore:

\[
\frac{n^3}{n^{\log_2 n}}\to 0.
\]

It follows that:

\[
n^3=o(n^{\log n}).
\]

This example illustrates that \(n^{\log n}\) is larger than every fixed-degree polynomial, even though it is still smaller than the exponential \(2^n\).

### Example comparing \(3^n\) and \(2^n\)

We have:

\[
\frac{2^n}{3^n}=\left(\frac23\right)^n\to 0.
\]

Therefore:

\[
2^n=o(3^n).
\]

Both functions are exponential, yet a larger base produces a larger growth rate when the base is held fixed.

## 7. Connection to algorithm analysis

Fast-growing functions often appear when an algorithm enumerates possibilities or configurations.

### 7.1. \(2^n\): enumerating all subsets

A set with \(n\) elements has \(2^n\) subsets. Therefore, the number of configurations to examine is \(2^n\). If each subset is processed at \(\Theta(1)\) cost, the total time to process the configurations is \(\Theta(2^n)\). If the cost per subset depends on \(n\), that cost must be multiplied in when forming the time function.

For example, a problem of choosing a subset satisfying a condition can use brute force: for each element, decide whether to include or exclude it. There are two choices for each element, so the total number of configurations is \(2^n\).

### 7.2. \(n!\): enumerating all permutations

A set of \(n\) distinct elements has \(n!\) permutations. An algorithm that lists all possible orderings must process:

\[
\Theta(n!)
\]

configurations, not counting the cost of generating, storing, or checking each permutation.

Problems of finding an optimal ordering, scheduling, or routing can have brute-force approaches based on permutations. This is usually an option suitable only for small \(n\).

### 7.3. \(n^{\log n}\): between polynomial and exponential

A cost of the form \(n^{\log n}\) grows faster than any fixed polynomial. Therefore, it cannot be regarded as polynomial time in \(n\). However, it is still asymptotically smaller than \(2^n\).

This growth pattern is usually called quasi-polynomial. It can appear in algorithms or analyses where the number of choices depends on a logarithmic function of the input size. When encountering this expression, do not confuse it with \(n^k\) where \(k\) is a constant.

### 7.4. Why does the difference matter in practice?

If the processing time per configuration is constant, increasing the input size by one unit has very different effects:

- For \(2^n\), the number of configurations doubles.
- For \(n!\), the ratio between two consecutive sizes is \(n+1\), since \((n+1)!=(n+1)n!\).
- For \(n^{\log_2 n}\), the growth ratio is not constant but increases gradually with \(n\), yet remains lower than the ratio of the exponential \(2^n\) in the long term.

Therefore, an algorithm with factorial complexity can usually handle only very small inputs. Exponential algorithms also scale poorly, whereas quasi-polynomial algorithms, though larger than polynomial ones, may be feasible at sizes that exponential algorithms cannot handle.

These are observations about growth trends. Actual running time also depends on constants, data structures, memory, I/O, and parallelism.

## 8. How to read and present conclusions

When comparing algorithms with complexities of the form \(n^{\log n}\), \(2^n\), and \(n!\), it is necessary to state:

- Which input size \(n\) represents.
- Which fixed base the logarithm uses if the expression contains \(n^{\log n}\).
- Whether the cost being considered is time, memory, or number of configurations.
- Whether the bound applies to the best, worst, or expected case.
- The assumptions about processing each configuration.

A clear presentation:

\[
n^{\log n}=o(2^n),\qquad
2^n=o(n!).
\]

Writing:

\[
n^{\log n}=o(2^n)=o(n!)
\]

is not an appropriate way to write transitivity, because the middle expression can cause confusion about the equals sign. One should write the two \(o\) relations separately as above, and state in words that \(n^{\log n}\) grows slower than \(2^n\), and \(2^n\) grows slower than \(n!\).

If one only needs to describe the growth order using tight-bound notation, one can write:

\[
n^{\log n}=\Theta(n^{\log n}),\quad
2^n=\Theta(2^n),\quad
n!=\Theta(n!),
\]

but these expressions do not show the ordering. To compare ordering, \(o\) notation or limit ratios are more appropriate.

## 9. Common pitfalls

**Confusing \(n^{\log n}\) with \(n^k\).** In \(n^k\), \(k\) is usually a constant. In \(n^{\log n}\), the exponent grows with \(n\), so the function is larger than every fixed-degree polynomial.

**Assuming \(n^{\log n}\) is exponential in \(n\).** Taking the logarithm shows that \(\log(n^{\log n})\) is of order \((\log n)^2\), which is smaller than linear in \(n\). Therefore, it grows slower than \(2^n\).

**Comparing \(n!\) with \(2^n\) using only a few small values.** The factorial may not initially outpace powers by much. One must use Stirling's approximation or an inequality valid for sufficiently large \(n\).

**Forgetting the logarithm base.** In \(n^{\log_b n}\), the fixed base \(b>1\) affects a constant in the exponent. State the convention, even though the major ordering among the three groups remains unchanged.

**Confusing a large value with a high growth rate.** One function can be larger than another at some small \(n\) without growing faster asymptotically. One must examine the ratio or logarithm difference as \(n\to\infty\).

**Using \(\Theta\) to express strict ordering.** If \(f=o(g)\), the two functions do not have the same \(\Theta\) order. Use the right notation to distinguish a tight bound from a strict growth relation.

**Ignoring the cost of processing each configuration.** If an algorithm enumerates \(2^n\) subsets but processing each subset takes \(O(n)\), the total time can be \(O(n2^n)\), not merely \(O(2^n)\). Similarly, enumerating permutations may incur extra costs to generate or check each permutation.

## 10. Self-check exercises

### Exercise 1 — Comparing with an exponential

Prove:

\[
n^{\log_2 n}=o(2^n).
\]

**Hint:** Write \(n^{\log_2 n}=2^{(\log_2 n)^2}\), then examine the difference \((\log_2 n)^2-n\).

### Exercise 2 — Comparing factorial and exponential

Use Stirling's formula to prove:

\[
2^n=o(n!).
\]

**Hint:** Examine \(\log_2(n!)-n\) and show that the dominant term is \(n\log_2 n\).

### Exercise 3 — Counting configurations

One algorithm tries every subset of an \(n\)-element set. Another algorithm tries every permutation of that same set. Which algorithm has the number of configurations growing faster asymptotically? Why?

**Answer:** The algorithm trying every permutation has \(n!\) configurations, which grows faster than \(2^n\) because \(2^n=o(n!)\).

### Exercise 4 — Quasi-polynomial

Prove for every constant \(k>0\):

\[
n^k=o(n^{\log_2 n}).
\]

**Hint:** Examine the ratio \(n^{k-\log_2 n}\). The exponent approaches negative infinity.

### Exercise 5 — Changing the logarithm base

Suppose the expression is \(n^{\log_3 n}\). Write it as a power of base \(2\), and explain why it is still asymptotically smaller than \(2^n\).

**Hint:**

\[
n^{\log_3 n}
=2^{(\log_2 n)^2/\log_2 3}.
\]

The exponent has order \((\log n)^2\), which is smaller than \(n\).

### Exercise 6 — Configuration processing cost

An algorithm traverses all \(2^n\) subsets and for each subset performs at most \(n\) operations. Give an upper bound on time in terms of \(n\). Compare with the case where each subset only requires constant time.

**Answer:** The upper bound is \(O(n2^n)\). If each subset is processed in \(O(1)\), the bound is \(O(2^n)\).

### Exercise 7 — Identifying asymptotic relations

Fill in the appropriate symbol in the blanks:

\[
n^{\log n}\ \_\_\ 2^n,
\qquad
2^n\ \_\_\ n!,
\]

where it must express that the left function is strictly smaller asymptotically.

**Answer:** Both blanks are \(o\).

## 11. Lesson completion criteria

You have mastered how to compare \(n^{\log n}\), \(2^n\), and \(n!\) when you can:

- Clearly state the conventions for logarithm base and input size.
- Use logarithms to convert comparisons of powers into comparisons of exponents.
- Prove \(n^{\log n}=o(2^n)\).
- Use Stirling's formula or the product-of-trailing-factors inequality to prove \(2^n=o(n!)\).
- Explain why \(n^{\log n}\) is larger than every fixed-degree polynomial yet smaller than an exponential.
- Distinguish quasi-polynomial, exponential, and factorial groups.
- Relate \(2^n\) to the number of subsets and \(n!\) to the number of permutations.
- Include the per-configuration processing cost when analyzing brute-force algorithms.
- Use \(o\), \(O\), \(\Omega\), and \(\Theta\) appropriately for the relation being described.

The ordering \(n^{\log n}\ll 2^n\ll n!\) shows the major differences among growth patterns commonly seen in algorithm analysis. Taking logarithms clarifies the structure of each function; limit ratios confirm the strict ordering; and subset- and permutation-counting examples explain why these growth rates appear in algorithms. Combining mathematical proofs with the stated cost model allows a clearer assessment of a solution's scalability as input grows.
