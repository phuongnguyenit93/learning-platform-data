# O, Ω, Θ Notation in Describing an Algorithm

## 1. What Are We Describing When Calling an Algorithm "Fast" or "Slow"?

When evaluating an algorithm's cost, we care about the resources required **as input size grows**, usually computation time or memory. Given input size \(n\), let \(T(n)\) be the number of processing steps under a chosen cost model and \(S(n)\) be the required memory. These quantities are **functions of input size**; exact operation counts may differ across machines, yet the growth rate usually matters more than a single number measured at one fixed size.

For example, scanning an `n`-element array with one loop doing constant work per iteration typically takes steps of the form \(T(n)=an+b\), where \(a,b\) are constants independent of `n`. We call this **linear growth**, written \(\Theta(n)\). An algorithm taking \(3n^2+5n+7\) steps grows quadratically, written \(\Theta(n^2)\).

The three common asymptotic notations are **Big O** \(O\) — upper bound, **Big Omega** \(\Omega\) — lower bound, and **Big Theta** \(\Theta\) — tight two-sided bound. They describe relationships between functions for sufficiently large `n`, not exact runtime in seconds, nor do they automatically certify functional correctness.

**Input size must be defined:** for arrays it is element count `n`; for graphs it may be vertex count `V` and edge count `E`; for very large integers it may be bit length. When data has two independent sizes `n` and `m`, an expression like \(O(nm)\) can be more accurate than forcing everything into one variable `n`.

## 2. Mathematical Definitions of O, Ω, Θ

Assume \(f(n)\) and \(g(n)\) are nonnegative from some threshold onward, with \(g(n)>0\) for sufficiently large `n`. We consider nonnegative integers `n`.

### Big O: Asymptotic Upper Bound

We write \(f(n)\in O(g(n))\) if there exist constants \(c>0\) and \(n_0\) such that:

\[
0\le f(n)\le c\,g(n)\quad\text{for all }n\ge n_0.
\]

In other words, from a sufficiently large size onward, `f` **grows no faster than `g` up to a constant factor**. Big O expresses an **upper bound**, not necessarily the tightest possible bound.

### Big Omega: Asymptotic Lower Bound

We write \(f(n)\in\Omega(g(n))\) if there exist \(c>0\) and \(n_0\) such that:

\[
0\le c\,g(n)\le f(n)\quad\text{for all }n\ge n_0.
\]

That means from a sufficiently large threshold onward, `f` **grows at least as fast as `g` up to a constant factor**.

### Big Theta: Asymptotic Tight Bound

We write \(f(n)\in\Theta(g(n))\) if there exist \(c_1,c_2>0\) and \(n_0\) such that:

\[
0\le c_1g(n)\le f(n)\le c_2g(n)
\quad\text{for all }n\ge n_0.
\]

Hence, \(\Theta(g)=O(g)\cap\Omega(g)\): `f` has both an upper and a lower bound of the same order `g`. **Theta states the tight growth order**, whereas `O` or `Ω` alone can be loose.

In algorithm literature, writing \(T(n)=O(n^2)\) is very common and understood as "`T` belongs to the class `O(n²)`"; set notation \(T(n)\in O(n^2)\) expresses the relation more explicitly.

| Notation | Question answered | Example with \(f(n)=n^2+3n+2\) | Tight bound required? |
|---|---|---|---|
| \(O(g)\) | `f` grows **no faster than** what order? | \(f\in O(n^2)\), also in \(O(n^3)\) | Not required |
| \(\Omega(g)\) | `f` grows **no slower than** what order? | \(f\in\Omega(n^2)\), also in \(\Omega(n)\) | Not required |
| \(\Theta(g)\) | What is the **two-sided** growth order? | \(f\in\Theta(n^2)\) | Yes |

**Key point:** \(O(n^3)\) can be true for an algorithm that actually runs in \(\Theta(n^2)\), yet it is a loose upper bound. Likewise, \(\Omega(n)\) is a valid lower bound for a \(\Theta(n^2)\) function, even though it does not capture the full growth rate.

## 3. Proving with Constants: Do Not Just "Drop Small Terms"

Consider:

\[
f(n)=n^2+3n+2,\qquad n\ge1.
\]

Because \(3n\le3n^2\) and \(2\le2n^2\) when \(n\ge1\):

\[
n^2\le n^2+3n+2\le6n^2.
\]

Choose \(c_1=1\), \(c_2=6\), \(n_0=1\). By definition, \(f(n)\in\Theta(n^2)\); hence both \(f\in O(n^2)\) and \(f\in\Omega(n^2)\).

To see \(f\notin O(n)\), examine \(f(n)/n=n+3+2/n\), which grows unboundedly as `n` increases. No fixed constant `c` exists such that \(f(n)\le cn\) for **all sufficiently large `n`**.

Practical method is usually identifying the dominant term for large `n`; however, to **prove** a bound, you must show why the inequality holds for all `n` from a threshold \(n_0\) onward. Constants may depend on the algorithm, yet **must not depend on `n`**.

Some standard examples, for sufficiently large `n`:

| Cost function | Tight order |
|---|---|
| \(7n+30\) | \(\Theta(n)\) |
| \(4n^2+2n+9\) | \(\Theta(n^2)\) |
| \(n\log_2 n+5n\) | \(\Theta(n\log n)\) |
| \(3\log_2 n+8\) | \(\Theta(\log n)\) |
| \(2^n+n^4\) | \(\Theta(2^n)\) |

For fixed bases \(a,b>1\), the change-of-base formula \(\log_a n=\log_b n/\log_b a\) shows \(\Theta(\log_a n)=\Theta(\log_b n)\). Logarithm base does not alter asymptotic order when differing only by a constant factor.

## 4. O, Ω, Θ Are **Not Synonymous** with Worst Case, Best Case, Average Case

Two **different choices** must be kept separate:

1. **Which input case is measured?** Best time, worst time, average under a specific input distribution, expected time from algorithmic randomness, or amortized cost over an operation sequence.
2. **Which asymptotic relation is used?** Upper bound `O`, lower bound `Ω`, or tight bound `Θ` for the **chosen cost function**.

Let \(T_{\mathrm{best}}(n)\) be the smallest step count over all valid inputs of size `n`; \(T_{\mathrm{worst}}(n)\) the largest; \(T_{\mathrm{avg}}(n)\) requires an input probability distribution model.

Example: **linear search** in an `n`-element array, returning the target element's index or `−1`:
- If the element is at the first position: only one comparison is needed, so \(T_{\mathrm{best}}(n)\in\Theta(1)\) for `n≥1`.
- If the element is at the end or absent: `n` comparisons are needed, so \(T_{\mathrm{worst}}(n)\in\Theta(n)\).
- If the target is guaranteed present and each position is equally likely, the expected comparison count is \((1+2+\cdots+n)/n=(n+1)/2\), so \(T_{\mathrm{avg}}(n)\in\Theta(n)\) **under that distribution assumption**. If the assumption changes, it must be recalculated.

The claim "Big O is worst case, Big Omega is best case" is **false**. We can state \(T_{\mathrm{best}}\in O(1)\), \(T_{\mathrm{best}}\in\Omega(1)\), \(T_{\mathrm{best}}\in\Theta(1)\); or all three relations for \(T_{\mathrm{worst}}\). Likewise, an algorithm can be described by a lower bound on its **worst-case** time. `O/Ω/Θ` answers **relations between functions**, while best/worst/average answers **how the input set and cost aggregation are chosen**.

We must also distinguish a **lower bound for one algorithm** from a **lower bound for the whole problem**. Proving one specific algorithm takes \(\Omega(n^2)\) worst-case steps does not mean every algorithm solving that problem must take \(\Omega(n^2)\).

## 5. Deriving Time Order from Code

### Pattern A — One Linear Loop

If a program inspects `n` elements and does constant work at each step, total steps take the form \(an+b\), so time is \(\Theta(n)\). If each step can end the search early, best and worst cases must be analyzed separately.

### Pattern B — Two Triangular Nested Loops

Consider index pairs \(0\le i<j<n\):

~~~text
for i = 0, 1, ..., n-1:
    for j = i+1, i+2, ..., n-1:
        process pair (i, j) in constant time
~~~

For fixed `i`, the inner loop runs \(n-i-1\) times. Total iterations:

\[
(n-1)+(n-2)+\cdots+1+0
=\frac{n(n-1)}2.
\]

When \(n\ge2\), we have \(n^2/4\le n(n-1)/2\le n^2/2\). Thus loop body execution count belongs to **\(\Theta(n^2)\)**. These two loops do not run exactly `n²` times: **counting the iteration domain** yields the right argument.

You cannot assert "two nested loops always mean \(\Theta(n^2)\)": if the inner loop runs only up to \(\log n\), or bounds depend differently on input, the execution count must be recalculated.

### Pattern C — Halving the Size

~~~text
m = n
while m > 1:
    m = floor(m / 2)
~~~

For `n≥1`, the loop runs \(\lfloor\log_2 n\rfloor\) times. Each iteration does constant work, so time is **\(\Theta(\log n)\)** for `n≥2`. This growth pattern commonly arises when repeatedly halving a search space.

**Reasoning note:** for sequential stages, sum stage costs; for loops, sum over iteration count and per-iteration cost; for branches, identify the exact input case under analysis; for recursion, set up a recurrence for call count and per-call work. Do not multiply or add expressions merely because you see multiple lines of code.

## 6. Java 17+: Measuring Illustrative Operation Counts, Then Inferring O/Ω/Θ

The program below **counts loop-body executions**, not milliseconds. This reveals the algorithm's growth structure without confounding effects from the JVM, JIT, CPU, or OS tasks.

Save as **AsymptoticNotationDemo.java**:

~~~java
public final class AsymptoticNotationDemo {
    private AsymptoticNotationDemo() {
    }

    // Examine all index pairs i < j.
    public static long pairIterations(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be >= 0");
        }

        long count = 0;
        for (int i = 0; i < n; i++) {
            for (int j = i + 1; j < n; j++) {
                count++;
            }
        }
        return count;
    }

    // Count halvings until reaching 1.
    public static int halvingIterations(int n) {
        if (n <= 0) {
            throw new IllegalArgumentException("n must be > 0");
        }

        int count = 0;
        while (n > 1) {
            n /= 2;
            count++;
        }
        return count;
    }

    // Return the first index containing target, or -1 if not found.
    public static int linearSearch(int[] values, int target) {
        if (values == null) {
            throw new IllegalArgumentException("values must not be null");
        }

        for (int i = 0; i < values.length; i++) {
            if (values[i] == target) {
                return i;
            }
        }
        return -1;
    }

    public static void main(String[] args) {
        int[] values = {7, 4, 9, 2};

        System.out.println("pairIterations(5) = " + pairIterations(5));
        System.out.println("halvingIterations(8) = " + halvingIterations(8));
        System.out.println("linearSearch(7) = " + linearSearch(values, 7));
        System.out.println("linearSearch(2) = " + linearSearch(values, 2));
        System.out.println("linearSearch(5) = " + linearSearch(values, 5));
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac AsymptoticNotationDemo.java
java AsymptoticNotationDemo
~~~

Exact stdout:

~~~text
pairIterations(5) = 10
halvingIterations(8) = 3
linearSearch(7) = 0
linearSearch(2) = 3
linearSearch(5) = -1
~~~

**Output and complexity analysis:**

- **`pairIterations(n)`** traverses \(n(n-1)/2\) pairs, so the loop body runs \(\Theta(n^2)\) times; overall time is \(\Theta(n^2)\) under the model where each arithmetic op, comparison, and increment has constant cost. It also has upper bound \(O(n^2)\) and lower bound \(\Omega(n^2)\). Auxiliary space is \(\Theta(1)\), since only counter variables are kept.
- **`halvingIterations(n)`** runs \(\lfloor\log_2 n\rfloor\) iterations, hence \(\Theta(\log n)\) time for `n≥2` and \(\Theta(1)\) auxiliary space.
- **`linearSearch(values, target)`** has best case \(\Theta(1)\), worst case \(\Theta(n)\), and auxiliary space \(\Theta(1)\). Results `0, 3, −1` illustrate early hit, late hit, and miss. On the fixed data in `main`, searching `7` checks one element; searching `2` or `5` checks four elements.

Notice that **`pairIterations`** is written to **actually traverse the pairs**. If the requirement were merely computing the **pair count**, one could use the arithmetic formula \(n(n-1)/2\) instead of loops to achieve constant operations in the machine-integer model, after handling data-type bounds properly. Complexity belongs to the **implemented algorithm**, not merely the value expression of the output.

## 7. Distinguishing Asymptotic Bounds from Actual Cost

`O/Ω/Θ` notations ignore constant factors and lower-order terms **in growth analysis**. They do not guarantee an algorithm with a lower asymptotic order always runs faster on every real input.

For example:
- \(1000n\) and \(2n\) are both \(\Theta(n)\), yet actual runtime can differ substantially.
- \(100n\) and \(n^2\): for small `n`, \(n^2\) may be smaller than \(100n\), even though for sufficiently large `n`, quadratic grows faster than linear.
- Runtime also depends on specific operations, caches, object allocations, compiler/JIT optimizations, I/O mechanisms, data representation, and hardware.

Therefore, **complexity proofs** and **empirical benchmarks** serve two complementary goals: theory predicts how cost scales at large sizes; experiments verify performance in a concrete environment and dataset.

### Time and Space Are Two Separate Questions

An algorithm may need \(\Theta(n)\) time yet only \(\Theta(1)\) auxiliary space, such as scanning an array in place. If it creates an `n`-element copy, auxiliary space can rise to \(\Theta(n)\). State clearly whether **memory includes input, output, or only auxiliary workspace**. For instance, when an algorithm must print `k` solutions, outputting `k` items alone creates an \(\Omega(k)\) output-operation lower bound in the constant-cost-per-item model.

## 8. Common Growth Orders

For large `n` and the same computation model, the typical order from slowest-growing to fastest-growing is:

\[
1,\ \log n,\ n,\ n\log n,\ n^2,\ n^3,\ 2^n,\ n!.
\]

| Order | Common pattern | Meaning as `n` grows |
|---|---|---|
| \(\Theta(1)\) | Accessing an array element by index | Independent of `n` in the chosen model |
| \(\Theta(\log n)\) | Repeatedly halving size | Grows very slowly |
| \(\Theta(n)\) | Scanning all `n` elements once | Grows proportionally with `n` |
| \(\Theta(n\log n)\) | Some divide-and-conquer / sorting algorithms | Faster than quadratic, slower than linear |
| \(\Theta(n^2)\) | Traversing all pairs of elements | Grows rapidly when `n` is large |
| \(\Theta(2^n)\) | Enumerating all subsets of `n` elements | Case count grows exponentially |
| \(\Theta(n!)\) | Enumerating all permutations | Case count grows extremely fast |

The table describes **common patterns**, not claiming every algorithm in an example group always has that order in all cases. For example, binary search on a **sorted** array has worst-case time \(\Theta(\log n)\) with constant-time indexing; if the array must be sorted first, preparation cost must be added to the total workflow cost.

For graphs represented by adjacency lists, a full BFS traversal typically has time bound \(O(V+E)\). Using two variables `V, E` avoids hiding the effect of edge density and avoids arbitrarily replacing it with \(O(n)\) when `n` is undefined.

## 9. Phrasing and Reasoning Mistakes to Avoid

1. **"`O(n²)` means running exactly `n²` times."** False: it is an upper bound up to a constant factor for sufficiently large `n`. To state exact order, also prove a lower bound to reach \(\Theta(n^2)\).
2. **"`O` is worst case, `Ω` is best case."** False: case and bound type are two independent analytical dimensions.
3. **"Because it is `O(n²)`, it certainly cannot be `O(n)`."** Does not follow. A \(\Theta(n)\) function also belongs to \(O(n^2)\); check tight bounds or prove it is not in the smaller class.
4. **"Drop all constants and lower-order terms in every situation."** Appropriate only when stating asymptotic order; coefficients, memory, and constants can decide practical performance.
5. **"Two nested loops are always `O(n²)`."** Not necessarily: count actual executions, including whether inner loop bounds depend on the outer loop or input.
6. **"Average case is obviously `Θ(n)`."** Without an input distribution, no unique expected value can be deduced.
7. **"Proving algorithm A takes `Ω(n²)` proves the problem cannot be solved faster."** Incorrect: a lower bound for one implementation differs from a lower bound for all valid algorithms.
8. **"An asymptotically optimal algorithm is automatically correct and fits all inputs."** Complexity does not replace correctness proofs; cost can also depend on data structures, value ranges, and computational assumptions.
9. **"A function is in `Θ(g)` without needing a two-sided proof."** Using Theta strictly requires both an upper and a lower bound of the same order.
10. **"Use a generic variable `n` for every kind of input."** For graphs, matrices, multi-variable strings, or bit-encoded integers, specify true sizes and data read/write costs.

## 10. Presenting Analysis Results in Algorithm Documentation

A verifiable description typically includes:

1. **Input and size:** what `n` is; if `m, V, E, k` appear, what they denote.
2. **Cost quantity:** time step count \(T(n)\), auxiliary space \(S(n)\), or output cost.
3. **Case and assumptions:** best, worst, average under which distribution; whether sorted data is required.
4. **Argument:** how many times each loop executes; work per iteration; what summations or recurrences appear.
5. **Proven bounds:** clearly state \(O\), \(\Omega\), or \(\Theta\), avoiding Theta when only one side was proven.
6. **Limitations:** large constants, memory limits, special inputs, I/O, and output size if they alter cost interpretation.

Example complete description: "For an `n`-element array, linear search uses \(\Theta(1)\) auxiliary space. If the element is at the first position, time is \(\Theta(1)\); in the worst case, when absent or at the end, time is \(\Theta(n)\). This conclusion assumes constant-cost per-element comparisons."

## 11. Quick Self-Check

**Question 1.** Given \(T(n)=5n^2+100n+2\), find an upper bound, a lower bound, and a tight bound.

**Answer:** \(T\in O(n^2)\), \(T\in\Omega(n^2)\), and \(T\in\Theta(n^2)\). Loose bounds such as \(O(n^3)\) or \(\Omega(n)\) are also true yet less informative.

**Question 2.** A loop reduces `m` from `n` to \(\lfloor m/2\rfloor\) until `m≤1`, doing one constant operation per iteration. What is the time order?

**Answer:** \(\Theta(\log n)\) for `n≥2`, since after `k` iterations size drops to roughly \(n/2^k\), requiring `k` proportional to \(\log_2 n\) to reach 1.

**Question 3.** An algorithm has worst-case time \(\Theta(n)\). Is writing "worst-case time is `O(n²)`" false?

**Answer:** As an upper bound it is **true**, yet loose information. Writing \(\Theta(n)\) expresses the exact proven growth order; or at least write \(O(n)\) if stating only an upper bound.

**Question 4.** If linear search finds the element right at the start of the array, can we claim worst-case time `O(1)`?

**Answer:** **No.** That observation only illustrates a best-case input. To prove worst case, you must examine inputs requiring `n` comparisons.

**Question 5.** Why do \(T(n)\in O(n^2)\) and \(T(n)\in\Omega(n)\) not imply \(T(n)\in\Theta(n^2)\)?

**Answer:** The upper bound \(n^2\) and lower bound `n` are not of the same order. For instance, \(T(n)=n\) satisfies both yet belongs to \(\Theta(n)\), not \(\Theta(n^2)\).

**Key takeaway:** First specify the **cost function and case under analysis**; only then use **`O` for upper bound, `Ω` for lower bound, and `Θ` for tight order**. A sound conclusion always comes with an operation-count or inequality argument.
