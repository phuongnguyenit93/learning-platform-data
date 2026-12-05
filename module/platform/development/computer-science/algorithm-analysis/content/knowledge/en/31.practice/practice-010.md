# Constructing a counterexample to a false upper or lower bound claim

In module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, we analyze correctness, time, and space of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The content also covers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions across input scales.

This lesson belongs to the **Capstone Practice** chapter. When reading an algorithm analysis solution, we often encounter claims like “running time is O(n log n)”, “every sorting algorithm requires Ω(n²)”, or “this loop always takes at least linear time.” A formula may look plausible yet be false due to undercounting loops, confusing input cases, ignoring the computation model, or misusing quantifiers in asymptotic definitions.

A systematic way to check is constructing a counterexample: a cost function, an input family, or a sequence of sizes n that makes the claim impossible. For asymptotic claims, a single finite small example is usually insufficient. We must show that the false behavior persists at arbitrarily large sizes, or prove that a ratio required to be bounded is actually unbounded.

This lesson guides how to read O and Ω claims accurately, convert definitions into negated conditions, find counterexamples from loop sums and input families, distinguish best-case from worst-case, and check bounds of a single algorithm against lower bounds for the entire problem. Each counterexample should include the model, assumptions, and sufficient reasoning for others to verify.

## 1. What is a counterexample in asymptotic analysis?

A counterexample is a specific case falsifying a general claim. In asymptotic analysis, the object is typically not just one isolated input, but a function of input size or an input family whose size grows without bound.

Suppose T(n) is the operation count of an algorithm of size n. A claim such as:

\[
T(n)=O(g(n))
\]

asserts that from a sufficiently large size onward, T(n) is always bounded above by a constant multiple of g(n).

To refute it, we must prove no valid pair of constants can establish that bound. A few values like T(10) or T(100) exceeding g(n) are insufficient, because a constant c can absorb differences at small sizes.

### 1.1. Finite counterexamples vs. asymptotic counterexamples

Consider two statements:

- “For n = 5, T(n) exceeds 10n.”
- “T(n) is not in O(n).”

The first statement can be refuted by a suitable value at n = 5. The second speaks of all sufficiently large sizes, so an asymptotic argument is required.

For example, T(n) = n + 100 exceeds n for many small values, yet still belongs to O(n), because:

\[
n+100\leq101n\quad\text{when }n\geq1
\]

Hence, “finding one n where T(n) > g(n)” is not a way to refute O(g(n)); an O-bound permits a constant c larger than 1 and ignores a finite initial prefix.

### 1.2. A counterexample must match the exact claim

Before constructing a counterexample, determine:
- Is the cost function time, space, comparison count, or I/O count?
- Does n measure element count, bit count, vertex count, or another quantity?
- Does the claim apply to all inputs, worst-case, average-case, or best-case?
- Which computation model is assumed?
- Is the bound asserted for one specific program or for all algorithms solving the problem?

A best-case counterexample does not refute a worst-case claim. A counterexample in the RAM model does not automatically apply to the I/O model or comparison model.

## 2. Writing definitions with quantifiers before searching for counterexamples

Assume f(n) and g(n) are nonnegative, and g(n) is positive from some sufficiently large size onward.

### 2.1. Definition of upper bound O

We have:

\[
f(n)=O(g(n))
\]

if there exist constants c > 0 and n₀ such that:

\[
\forall n\geq n_0:\quad f(n)\leq c\,g(n)
\]

There are three elements:
- c is a constant independent of n.
- n₀ is a fixed threshold.
- The inequality must hold for all sufficiently large n.

An O-bound permits ignoring sizes smaller than n₀. It also permits scaling g(n) by any positive constant.

### 2.2. Negation of an upper bound

The direct negation is:

\[
\forall c>0,\ \forall n_0,\ \exists n\geq n_0:
f(n)>c\,g(n)
\]

This is the criterion to refute O(g(n)). For every c and threshold n₀ chosen by someone else, we can still find a large enough n making the ratio exceed c.

A convenient way is proving:

\[
\limsup_{n\to\infty}\frac{f(n)}{g(n)}=\infty
\]

when the ratio is defined. In particular, if f(n)/g(n) tends to infinity, then f is not in O(g).

### 2.3. Definition of lower bound Ω

We have:

\[
f(n)=\Omega(g(n))
\]

if there exist c > 0 and n₀ such that:

\[
\forall n\geq n_0:\quad f(n)\geq c\,g(n)
\]

A lower bound states that f cannot fall below g by more than a constant factor, past a sufficiently large threshold.

### 2.4. Negation of a lower bound

The negation is:

\[
\forall c>0,\ \forall n_0,\ \exists n\geq n_0:
f(n)<c\,g(n)
\]

To refute Ω(g(n)), we must find arbitrarily large sizes where f is smaller than any fixed positive multiple of g.

If:

\[
\liminf_{n\to\infty}\frac{f(n)}{g(n)}=0
\]

then f is not in Ω(g), provided the ratio is defined on the domain considered.

### 2.5. Relation to Θ

We have:

\[
f(n)=\Theta(g(n))
\]

when simultaneously f(n) = O(g(n)) and f(n) = Ω(g(n)).

Therefore, to refute Θ(g):
- Either refuting the upper bound O(g) suffices, or
- Refuting the lower bound Ω(g) suffices.

One does not need to prove both sides false.

### 2.6. Quick-reasoning table

| Claim to check | What to inspect |
|---|---|
| f = O(g) | Is the ratio f/g bounded above past some threshold? |
| f = Ω(g) | Is the ratio f/g bounded below by a positive constant? |
| f = Θ(g) | Do both upper and lower bounds hold? |
| f = o(g) | Does f/g tend to 0? |
| f = ω(g) | Does f/g tend to infinity? |

This table is a guiding tool. When the ratio oscillates or hits zero, return to the quantifier definition rather than relying on a nonexistent limit.

## 3. Workflow for constructing a counterexample

A good counterexample is typically built in the following steps.

1. **Copy the exact claim.** Keep O or Ω, case type, and model intact.
2. **Identify the bounded object.** Is it T(n), comparison count, auxiliary space, or the entire problem's cost?
3. **Write the definition or negation.** Clarify c, n₀, and which quantifier must be broken.
4. **Find the failure structure.** This may be an undercounted loop, an input triggering early exit, or an algorithm faster than the claimed bound.
5. **Choose an arbitrarily growing size family n.** Do not stop at one small n example.
6. **Compute cost or ratio.** Use sums, recurrences, operation counts, or known bounds.
7. **Take limits or choose n large enough.** Prove the inequality to refute actually fails.
8. **State the correct conclusion.** When possible, replace the false claim with the true bound such as Θ(n²) or O(n log n).

A counterexample need not be long, yet must provide enough detail to verify. Phrases like “obviously grows faster” do not substitute for calculation or proof.

## 4. Constructing counterexamples to false O(g(n)) upper bounds

To refute an upper bound, find a size family where actual cost grows faster than any constant times g(n).

### 4.1. Triangular loop sum is not O(n log n)

Consider the code:

~~~text
count = 0
for i = 1 to n:
    for j = 1 to i:
        count = count + 1
~~~

The inner loop runs i times on iteration i. Total counter increments:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
=\Theta(n^2)
\]

A false conclusion might claim T(n) = O(n log n). To check, examine the ratio:

\[
\frac{T(n)}{n\log n}
=\frac{n(n+1)}{2n\log n}
=\frac{n+1}{2\log n}
\]

As n tends to infinity, this ratio tends to infinity. Thus, no constant c exists such that T(n) ≤ c n log n for all sufficiently large n.

The correct conclusion is:

\[
\boxed{T(n)=\Theta(n^2)}
\]

The counterexample here is not a special input; the program's own iteration count generates a function growing faster than the proposed bound.

### 4.2. Linear loop is not O(log n)

Consider:

~~~text
i = 0
while i < n:
    process(i)
    i = i + 1
~~~

The loop runs exactly n times, so T(n) = Θ(n). If someone concludes T(n) = O(log n), the ratio:

\[
\frac{T(n)}{\log n}\sim\frac{n}{\log n}
\]

is unbounded above. Thus the O(log n) bound is false.

Note: looking at the while statement alone is insufficient. If updated via i = 2i, the iteration count would be Θ(log n). Analyze precisely how the control variable changes.

### 4.3. Quadratic function cannot be bounded by linear

Suppose:

\[
f(n)=3n^2+5n+7
\]

A claim f(n) = O(n) is false. We have:

\[
\frac{f(n)}n=3n+5+\frac7n
\]

The ratio tends to infinity. Therefore:

\[
3n^2+5n+7\notin O(n)
\]

This is a useful algebraic counterexample when no source code is involved.

### 4.4. Exponential is not O(n^k) for fixed k

For every constant k > 0:

\[
f(n)=2^n
\]

is not in O(n^k). Intuitively, exponentials grow faster than any polynomial. This can be proved via the ratio:

\[
\frac{2^n}{n^k}\longrightarrow\infty
\]

When using this result, k must be a constant independent of n. If k = k(n) grows with n, that is a different statement.

### 4.5. A false bound from ignoring total element count

Suppose an algorithm processes n lists, each of which may hold up to n elements. If an analysis counts only one traversal over the n lists while ignoring elements inside, an O(n) bound can be false.

A counterexample input family has all n lists containing n elements each. When the algorithm traverses every element, total operations are:

\[
T(n)=n\cdot n=n^2
\]

If the actual input size is total element count N, be careful: in this family N = n², so cost is Θ(N), not Θ(N²). Choosing which size variable to use is part of the model and must be stated clearly.

### 4.6. An O-bound can still hold even if a few values exceed g(n)

Consider:

\[
f(n)=100n+1000
\]

We have f(n) = O(n), even though f(n) > n for many n. Choosing c = 1100 and n₀ = 1 gives:

\[
100n+1000\leq1100n
\]

Hence, to refute an O-bound, one must beat every constant c at arbitrarily large sizes, not merely pick c = 1.

### 4.7. Counterexample via a subsequence

Sometimes f(n)/g(n) does not tend to infinity overall yet still refutes O because the ratio grows unboundedly along a subsequence.

Example:

\[
f(n)=
\begin{cases}
n^2,& n\text{ even}\\
n,& n\text{ odd}
\end{cases}
\]

Consider g(n) = n. For every even n, f(n)/g(n) = n, and arbitrarily large even numbers make the ratio exceed every c. Thus f is not in O(n), even though on odd numbers the ratio equals 1.

This is why the limsup condition or the quantifier “there exist arbitrarily large n” matters more than checking a single ordinary limit.

## 5. Constructing counterexamples to false Ω(g(n)) lower bounds

To refute a lower bound, find large sizes where cost is smaller than any positive constant times g(n).

### 5.1. n log n is not Ω(n²)

Consider:

\[
f(n)=n\log n,\qquad g(n)=n^2
\]

Ratio:

\[
\frac{f(n)}{g(n)}=\frac{\log n}{n}
\longrightarrow0
\]

Since the ratio tends to 0, there cannot exist c > 0 and n₀ such that n log n ≥ c n² for all n ≥ n₀.

Therefore:

\[
\boxed{n\log n\notin\Omega(n^2)}
\]

This counterexample is frequently used to refute an overly strong lower bound.

### 5.2. Linear search does not have a linear lower bound on all inputs

Consider linear search in an n-element array A:

~~~text
for i = 0 to n - 1:
    if A[i] == target:
        return i
return NOT_FOUND
~~~

If target sits at the first position, the algorithm performs only one comparison regardless of how large n is. The input family:

\[
A_n=[target,a_2,\ldots,a_n]
\]

has arbitrarily growing size yet time T(A_n) = Θ(1).

Therefore, the claim “linear search requires Ω(n) comparisons on all inputs” is false.

However, the conclusion “linear search does not have worst-case Ω(n)” is also false. If target is absent from the array, the algorithm checks all n elements. Worst-case remains Θ(n).

### 5.3. Insertion sort is not Ω(n²) on all inputs

Insertion sort can run fast on already sorted data. For an ascending input, each element needs only one check against the preceding element and no long shifts.

Best-case cost is:

\[
T_{\mathrm{best}}(n)=\Theta(n)
\]

Hence, the claim “insertion sort takes Ω(n²) for all inputs” is false.

Yet for a descending input, each element must shift past most already processed elements. Worst-case:

\[
T_{\mathrm{worst}}(n)=\Theta(n^2)
\]

A best-case counterexample does not negate a worst-case lower bound.

### 5.4. Binary search refutes a linear lower bound for ordered search

In a sorted array, binary search halves the search interval after each comparison:

\[
T(n)=T(n/2)+\Theta(1)
\]

Solving gives:

\[
T(n)=\Theta(\log n)
\]

Since log n / n tends to 0, binary search is not in Ω(n). Thus, the claim “every search algorithm in a sorted array needs Ω(n) comparisons” is false under the standard random-access comparison model.

This does not mean every model permits O(log n) search. If the array is unsorted, or element access has different cost, one must reanalyze.

### 5.5. A false lower bound from confusing best-case with average-case

Suppose an algorithm has:
- Best-case Θ(n).
- Average-case Θ(n log n) under a specific input distribution.
- Worst-case Θ(n²).

If the claim says “the algorithm always takes Ω(n log n)”, the linear best-case is a counterexample. Yet if the claim states only average-case under that stated distribution, best-case is insufficient to refute it.

Keep the same case type in both the claim and the counterexample.

## 6. Distinguishing an algorithm's bound from a problem's bound

This is a common source of confusion when constructing or evaluating counterexamples.

### 6.1. Bound of an algorithm

An algorithm's bound describes the cost of one specific procedure. For example:
- Insertion sort has worst-case Θ(n²).
- Merge sort has worst-case Θ(n log n).
- Binary search on a sorted array has worst-case Θ(log n).

A counterexample to a claim about an algorithm must examine the exact program, input, and case type stated by the claim.

### 6.2. Lower bound of a problem

A problem's lower bound is a limit applying to every algorithm in a given computation model. For instance, in the comparison sorting model, every correct algorithm needs Ω(n log n) comparisons in the worst case.

Proving a problem lower bound typically requires reasoning over all algorithms in the defined class. One cannot take one slow algorithm and conclude the whole problem shares that lower bound.

### 6.3. Counterexample to the claim “sorting requires Ω(n²)”

Suppose someone claims:

“In the comparison model, every algorithm sorting n elements needs at least c n² comparisons for some positive constant c.”

Merge sort is a counterexample. It sorts using O(n log n) comparisons in the worst case.

Since:

\[
\frac{n\log n}{n^2}=\frac{\log n}{n}\longrightarrow0
\]

an algorithm costing O(n log n) cannot simultaneously be forced to cost Ω(n²) on all worst-case inputs. The Ω(n²) claim for the whole problem is therefore false.

The true lower bound in the comparison model is Ω(n log n), which can be proved via decision trees.

### 6.4. Decision-tree idea for the sorting lower bound

With n distinct elements, there are n! possible input orderings. A comparison-based sorting algorithm must distinguish all n! orderings.

Each comparison has at most two outcomes, so a binary decision tree of height h has at most \(2^h\) leaves. To have at least n! leaves:

\[
2^h\geq n!
\]

Hence:

\[
h\geq\log_2(n!)
\]

Using Stirling's approximation or an equivalent bound:

\[
\log(n!)=\Theta(n\log n)
\]

so worst-case needs Ω(n log n) comparisons.

This is a lower bound for the comparison model. If switching to the word-RAM model and exploiting bounded integer key domains, algorithms like radix or counting sort can have different running times. Do not omit the model when stating a lower bound.

### 6.5. A lower bound does not mean every input costs the same

A worst-case lower bound states that at each size n, there exists at least one hard input forcing the algorithm—or every algorithm in the model—to spend a certain amount of work.

It does not assert that all inputs of size n take that much work. For example, sorting an already ordered array can be much easier than sorting a random permutation, depending on the algorithm.

When stating “every algorithm needs Ω(g(n))”, clarify whether it is:
- Worst-case over inputs of size n.
- Average-case under a distribution.
- Best-case.
- Or cost on each individual input.

## 7. Checking bounds via loops, recurrences, and input families

Counterexamples can be built directly from code, from a recurrence relation, or from an input family.

### 7.1. Counting loop iterations accurately

Consider:

~~~text
i = 1
while i <= n:
    j = 1
    while j <= n:
        operation()
        j = j + 1
    i = 2 * i
~~~

The outer loop runs Θ(log n) times because i doubles. The inner loop runs n times per outer iteration. Thus:

\[
T(n)=\Theta(n\log n)
\]

If someone asserts T(n) = O(n), this is a counterexample: the ratio T(n)/n is of order log n and is unbounded.

### 7.2. Care with variable-dependent nested loops

Consider:

~~~text
for i = 1 to n:
    j = 1
    while j <= i:
        operation()
        j = 2 * j
~~~

For each i, the inner loop runs Θ(log i) times. Total cost:

\[
T(n)=\sum_{i=1}^{n}\Theta(\log i)
=\Theta(n\log n)
\]

A common mistake is multiplying n by log n without explaining per-iteration counts; in this example the product happens to match because summing log i has the same order n log n. For other bounds, evaluate the actual sum.

### 7.3. Constructing input families for best-case or worst-case

For data-dependent algorithms, construct a family \(I_n\) such that:
- The size of I_n equals n by definition.
- The structure of I_n is clearly specified.
- The algorithm performs the required number of operations on I_n.
- The result holds for all n in the family or all sufficiently large n.

Examples:
- Sorted array to check insertion sort best-case.
- Reverse-sorted array to check insertion sort worst-case.
- Target at first element to check linear search best-case.
- Absent target to check linear search worst-case.

Do not say “pick favorable data” without specifying what the data is and why it triggers that operation count.

### 7.4. Constructing a counterexample from a recurrence

Suppose an algorithm halves the problem and performs only constant extra work:

\[
T(n)=T(n/2)+c,\qquad T(1)=d
\]

Expanding:

\[
T(n)=T(n/2^k)+kc
\]

Stopping when n/2^k = 1, i.e., k = log₂n. Hence T(n) = Θ(log n).

If a claim states this algorithm has a lower bound Ω(n), then:

\[
\frac{T(n)}{n}=\Theta\left(\frac{\log n}{n}\right)\to0
\]

which serves as a counterexample to the linear lower bound.

### 7.5. An underestimated sum

Consider the sum:

\[
\sum_{i=1}^{n}i^2
\]

If someone mistakes this sum for O(n²), check the formula:

\[
\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}{6}
=\Theta(n^3)
\]

The ratio to n² is Θ(n), tending to infinity. The O(n²) bound is false; the true bound is Θ(n³).

### 7.6. Do not infer bounds from a few small samples

A benchmark with n = 10, 20, 40 can appear linear or quadratic. Finite data never proves an asymptotic relation. When refuting a mathematically stated bound, use a cost function or input family with a general argument. When only empirical data exists, restrict conclusions to the measured range.

## 8. Choosing an effective counterexample via ratios

The ratio f(n)/g(n) is often the most concise tool for checking bounds.

### 8.1. Refuting an upper bound

If we find an unboundedly increasing family n_k such that:

\[
\frac{f(n_k)}{g(n_k)}\to\infty
\]

then f is not in O(g). Only one such subsequence is needed; the ratio does not have to grow over every integer n.

For instance, with f(n) = n² when n is even and f(n) = n when n is odd, choosing n_k = 2k gives ratio f(n_k)/n_k = 2k → ∞.

### 8.2. Refuting a lower bound

If we find an unboundedly increasing family n_k such that:

\[
\frac{f(n_k)}{g(n_k)}\to0
\]

then f is not in Ω(g).

For instance, f(n) = n log n and g(n) = n² give ratio log n/n → 0 across all sufficiently large n.

### 8.3. When the ratio has no limit

The ratio does not have to converge. To refute O(g), the ratio must exceed every constant at arbitrarily large n. To refute Ω(g), the ratio must fall below every positive constant at arbitrarily large n.

An oscillating sequence can satisfy one of these conditions despite having no limit. Thus, when a normal limit does not exist, use limsup, liminf, or write quantifiers directly.

### 8.4. Checking the domain of definition

The ratio f/g is useful only when g(n) > 0 on a sufficiently large domain. If g equals 0 infinitely often or f, g change sign, use the general definition with absolute values or check inequalities directly.

In time and space analysis, cost functions are usually nonnegative. Even so, state this assumption rather than dividing by an expression that might be zero.

## 9. Confusions that make a counterexample invalid

A counterexample can be arithmetically sound yet fail to refute the claim because it targets the wrong case type or wrong model.

### 9.1. Confusing best-case with worst-case

Let T(I) be the cost on input I of size n.

- Best-case: \(T_{\mathrm{best}}(n)=\min_{|I|=n}T(I)\).
- Worst-case: \(T_{\mathrm{worst}}(n)=\max_{|I|=n}T(I)\).
- Average-case: expectation of T(I) under a stated input distribution.

An easy input family refutes only claims applying to all inputs or best-case. It does not refute worst-case if a hard input family still exists.

Conversely, a hard input at each n can prove a worst-case lower bound, yet cannot prove a best-case or average-case lower bound.

### 9.2. Confusing an algorithm's bound with a problem's bound

One slow algorithm does not prove a problem must be slow. To refute a lower bound for all algorithms, exhibiting a single correct algorithm with an upper bound smaller than the claimed lower bound in the same model suffices.

To prove a lower bound for a problem, one must reason over all algorithms in the model—for example using decision trees, adversaries, information that must be read, or states that must be distinguished.

### 9.3. Ignoring the computation model

An algorithm can have different complexity depending on:
- RAM with word operations.
- Bit model, where integer bit count affects cost.
- Comparison model, permitting only key comparisons.
- I/O model, where block reads/writes are the main cost.
- Parallel model, examining work, span, and processor count.

For instance, counting sort can run in O(n + k) when integer keys lie in [0,k], yet it is not a general comparison-based algorithm. It does not refute the Ω(n log n) bound of comparison sorting because the two operate in different models.

### 9.4. Confusing input size with numeric value

A binary-encoded integer N requires Θ(log N) bits. An algorithm running in O(N) in numeric value can be exponential time in input bit length.

When refuting or asserting a bound, specify whether n is numeric value, element count, or bit count. Otherwise, two statements may measure two different quantities.

### 9.5. Confusing a lower bound with a tight bound

If T(n) = O(n²), that does not say T(n) must be Ω(n²). For instance, T(n) = n log n is also in O(n²).

If T(n) = Ω(n), that does not say T(n) must be O(n). For instance, T(n) = n² is also in Ω(n).

To conclude Θ(n²), both sides are needed. A one-sided bound is not automatically tight.

### 9.6. Ignoring constants and threshold n₀

A function can exceed g(n) across thousands of small sizes yet still belong to O(g(n)) via a large enough constant c. Conversely, a function can stay below g(n) for many initial values yet fail to belong to Ω(g(n)) if the ratio keeps heading to 0.

Asymptotic bounds require the inequality to hold only from a fixed n₀ onward. One cannot pick n₀ varying with n.

### 9.7. Using empirical average to prove a worst-case bound

A random benchmark suite may omit bad inputs. Measured average time does not prove worst-case O(g(n)) or Ω(g(n)).

For worst-case analysis, prove over all inputs of size n or exhibit an extremal input. Experiments only aid exploration and testing hypotheses within the measured scope.

### 9.8. Ignoring correctness of a counterexample algorithm

A fast program that fails to solve the problem correctly cannot refute a problem's lower bound. A counterexample algorithm must:
- Return correct outputs for all inputs in the problem domain.
- Satisfy stated constraints.
- Operate within the right computation model.
- Have a proved upper bound, not merely a few timing runs.

## 10. Short proof templates for refuting O and Ω

The templates below can be used when writing solutions or critiquing an analysis.

### 10.1. Template for refuting O(g)

Suppose we must check the claim \(f(n)=O(g(n))\).

1. Assume for contradiction that there exist c > 0 and n₀ such that f(n) ≤ c g(n) for all n ≥ n₀.
2. Choose an unboundedly increasing family n_k ≥ n₀.
3. Prove f(n_k)/g(n_k) → ∞.
4. For sufficiently large k, f(n_k)/g(n_k) > c, contradicting the assumption.
5. Conclude f(n) is not in O(g(n)).

Example:

\[
f(n)=n^2,\qquad g(n)=n\log n
\]

We have:

\[
\frac{f(n)}{g(n)}=\frac{n}{\log n}\to\infty
\]

so n² is not in O(n log n).

### 10.2. Template for refuting Ω(g)

Suppose we must check the claim \(f(n)=\Omega(g(n))\).

1. Assume for contradiction that there exist c > 0 and n₀ such that f(n) ≥ c g(n) for all n ≥ n₀.
2. Choose an unboundedly increasing family n_k ≥ n₀.
3. Prove f(n_k)/g(n_k) → 0.
4. For sufficiently large k, f(n_k)/g(n_k) < c, contradiction.
5. Conclude f(n) is not in Ω(g(n)).

Example:

\[
f(n)=n\log n,\qquad g(n)=n^2
\]

We have:

\[
\frac{f(n)}{g(n)}=\frac{\log n}{n}\to0
\]

so n log n is not in Ω(n²).

### 10.3. Template for counterexample via input family

When cost depends on data, write in this form:

- Consider input family \(I_n=...\), with \(|I_n|=n\).
- On I_n, the algorithm executes exactly ... operations.
- Thus \(T(I_n)=...\).
- Family I_n exists for all sufficiently large n.
- This result contradicts the quantified claim.

Linear search example:
- \(I_n\) is an array with target at the first position.
- The algorithm terminates after one comparison.
- \(T(I_n)=\Theta(1)\) for all n.
- Hence one cannot claim cost over all inputs is Ω(n).

### 10.4. Template for refuting a problem lower bound

When a claim says every algorithm in model M requires Ω(g(n)):
- Exhibit algorithm A solving the problem correctly.
- Prove A operates within model M.
- Prove A's worst-case is O(h(n)).
- Prove h(n) = o(g(n)).
- Conclude the lower bound Ω(g(n)) cannot hold.

Ensure model M is not altered between the claim and the counterexample algorithm.

## 11. Table of common false claims and fixes

| False claim | Counterexample or argument | Fix |
|---|---|---|
| Sum 1 + 2 + ... + n is O(n log n) | Sum equals n(n+1)/2 = Θ(n²) | Use Θ(n²) |
| Loop incrementing i by 1 runs in O(log n) | Has n iterations | Use Θ(n) |
| n log n is Ω(n²) | log n/n → 0 | Correct bound is n log n = o(n²) |
| Every linear search run is Ω(n) | Target at first position gives Θ(1) | Only worst-case is Θ(n) |
| Insertion sort is always Ω(n²) | Sorted array gives Θ(n) | Worst-case Θ(n²), best-case Θ(n) |
| Every sorting algorithm needs Ω(n²) comparisons | Merge sort has O(n log n) | Comparison lower bound is Ω(n log n) |
| A small-average benchmark proves small worst-case | Sample misses all inputs | Proof or hard case needed |
| O(n²) means Θ(n²) | Smaller O(n²) functions exist, like n log n | Also prove Ω(n²) |

This table is a starting point for practice. When encountering a new claim, do not just memorize examples; reconstruct the negation from definitions and inspect the problem's assumptions.

## 12. Guided practice

This section connects the steps from false claim to counterexample and corrected conclusion.

### 12.1. Guided practice A: refuting a linear upper bound

**Claim to check:** an algorithm has two loops, the outer running n times and the inner running i times on the i-th iteration, yet time is concluded to be O(n).

**Step 1 — Count work.**

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}2
\]

**Step 2 — Compare against stated bound.**

\[
\frac{T(n)}n=\frac{n+1}{2}\to\infty
\]

**Step 3 — Conclusion.**

No constant c and threshold n₀ exist such that T(n) ≤ cn for all n ≥ n₀. The O(n) bound is false; the tight bound is Θ(n²).

### 12.2. Guided practice B: refuting an all-inputs lower bound

**Claim to check:** linear search always requires Ω(n) comparisons.

**Step 1 — Identify the quantifier.**

The word “always” means every input of size n.

**Step 2 — Construct an input family.**

For each n, create array A_n with target at the first position.

**Step 3 — Count operations.**

The algorithm compares A[0] with target and returns. Comparison count is 1, independent of n.

**Step 4 — Compare against n.**

\[
\frac{T(A_n)}n=\frac1n\to0
\]

**Step 5 — Conclusion.**

The Ω(n) claim for all inputs is false. The Ω(n) bound still holds for worst-case when target is absent or sits at the end of the array.

### 12.3. Guided practice C: refuting a problem lower bound

**Claim to check:** every sorting algorithm in the comparison model requires Ω(n²) comparisons.

**Step 1 — Identify scope.**

The claim applies to every correct algorithm in the comparison model.

**Step 2 — Present a counterexample algorithm.**

Merge sort is a correct sorting algorithm in the comparison model and has O(n log n) worst-case.

**Step 3 — Compare growth orders.**

\[
\frac{n\log n}{n^2}=\frac{\log n}{n}\to0
\]

**Step 4 — Conclusion.**

A correct algorithm costing less than order n² refutes the Ω(n²) lower bound for the entire problem. The standard lower bound in this model is Ω(n log n).

### 12.4. Guided practice D: misestimated space bound

Consider recursive DFS on a graph with V vertices and E edges. A claim might state that auxiliary space is always O(1) because only one vertex is processed at a time.

A counterexample family is a path of V vertices. DFS can reach recursion depth V before backtracking. The call stack requires Θ(V) frames in this case.

Thus, the O(1) bound for worst-case auxiliary space is false. If using iterative DFS with an explicit stack, the stack can also hold Θ(V) vertices. Total space also depends on how adjacency lists are stored; separate graph-representation memory from algorithm auxiliary space.

### 12.5. Guided practice E: a true but non-tight bound

Suppose an algorithm has T(n) = 5n + 20. All of the following claims are true:
- T(n) = O(n).
- T(n) = O(n²).
- T(n) = Ω(n).
- T(n) = Θ(n).

However, T(n) is not in Ω(n²), because T(n)/n² tends to 0.

This reminds us that a loose upper bound is still true. One cannot refute O(n²) merely because a tighter bound is Θ(n).

## 13. Checklist before submitting a counterexample

Use this checklist after critiquing an upper or lower bound conclusion.

- [ ] Copied the exact claim without changing O, Ω, or Θ.
- [ ] Clarified what quantity n measures.
- [ ] Clarified whether the bound refers to time, space, or specific operations.
- [ ] Distinguished best-case, average-case, and worst-case.
- [ ] Identified whether the bound is for one algorithm or the whole problem.
- [ ] Stated the computation model and required assumptions.
- [ ] Wrote the negation of the definition using quantifiers.
- [ ] Constructed an arbitrarily growing size or input family.
- [ ] Computed operation counts or the ratio f(n)/g(n).
- [ ] Proved the inequality fails at sufficiently large sizes.
- [ ] Verified not confusing loose bounds with tight bounds.
- [ ] Replaced the false claim with the correct conclusion when possible.
- [ ] Explained why the counterexample satisfies problem constraints.

A good counterexample does not need heavy machinery. It needs to target the right quantifier, the right case type, and the right model.

## 14. Self-check exercises

**Exercise 1.** Write the quantified negation of the claim f(n) = O(g(n)).

**Exercise 2.** Write the quantified negation of the claim f(n) = Ω(g(n)).

**Exercise 3.** Construct a counterexample refuting \(n^2=O(n\log n)\).

**Exercise 4.** Construct a counterexample refuting \(n\log n=\Omega(n^2)\).

**Exercise 5.** An outer loop runs n times; on iteration i, the inner loop runs i times. Compute total iterations and refute the conclusion O(n log n).

**Exercise 6.** Why does an array with target at the first element refute “linear search always needs Ω(n)” yet not refute worst-case Ω(n)?

**Exercise 7.** Why is a sorted array a counterexample to “insertion sort needs Ω(n²) on all inputs”?

**Exercise 8.** Name a counterexample algorithm for “every comparison sorting algorithm needs Ω(n²)” and explain the model.

**Exercise 9.** An algorithm has T(n) = n + 1000. Why does T(n) > n at many small values not prove T(n) is not in O(n)?

**Exercise 10.** A function sequence has f(n) = n² when n is even and f(n) = n when n is odd. Prove f is not in O(n).

**Exercise 11.** How much stack memory can recursive DFS use on a V-vertex path? Is an O(1) claim for worst-case stack valid?

**Exercise 12.** An algorithm has best-case Θ(n), average-case Θ(n log n), worst-case Θ(n²). Can a best-case input family refute the worst-case Ω(n²) claim? Explain.

**Exercise 13.** Distinguish a lower bound of one algorithm from a lower bound of a problem.

**Exercise 14.** Why does counting sort not automatically refute the Ω(n log n) bound of comparison sorting?

**Exercise 15.** List the steps required for an asymptotic counterexample to be sufficiently rigorous.

### Answer hints

1. For all c > 0 and all n₀, there exists n ≥ n₀ such that f(n) > c g(n).
2. For all c > 0 and all n₀, there exists n ≥ n₀ such that f(n) < c g(n).
3. \(n^2/(n\log n)=n/\log n\to\infty\), so n² is not in O(n log n).
4. \(n\log n/n^2=\log n/n\to0\), so n log n is not in Ω(n²).
5. The sum is n(n+1)/2 = Θ(n²); its ratio to n log n has order n/log n and tends to infinity.
6. That input family gives Θ(1) cost, refuting a bound claimed for all inputs. Worst-case still has inputs forcing Θ(n) element checks.
7. On an ascending array, insertion sort only checks the proper slot without long shifts; best-case Θ(n).
8. Merge sort has O(n log n) worst-case comparisons; it operates in the comparison model and therefore refutes Ω(n²) for the entire problem.
9. Choose a large enough constant c, such as c = 1001 for n ≥ 1: n + 1000 ≤ 1001n.
10. Consider even n growing unboundedly; f(n)/n = n tends to infinity, so no linear upper bound exists.
11. Depth can be Θ(V), so worst-case stack is not in O(1).
12. No. A best-case input does not refute worst-case; one must look at the hardest input at each size.
13. An algorithm bound describes one procedure; a problem bound must apply to every correct algorithm in the stated model.
14. Counting sort exploits an integer key domain and direct bucket addressing; it is not an algorithm using only key comparisons in the comparison sorting model.
15. State the claim, model, quantifiers, family n or I_n, compute cost/ratio, prove the condition fails at arbitrarily large sizes, and give the correct conclusion.

## Conclusion

To refute an asymptotic bound, first read the quantifiers accurately. O(g(n)) is refuted when arbitrarily large sizes exist where f(n)/g(n) exceeds every constant; Ω(g(n)) is refuted when arbitrarily large sizes exist where the ratio falls below every positive constant. A few small values do not suffice because the definition permits constants and threshold n₀.

Counterexamples must preserve case type, input size, computation model, and claim scope. Input families can demonstrate early termination; loop sums or recurrence relations can expose underestimated upper bounds; a faster algorithm can refute a claimed problem lower bound. After refuting, state the correct bound and its assumptions to turn the critique into a verifiable analysis.
