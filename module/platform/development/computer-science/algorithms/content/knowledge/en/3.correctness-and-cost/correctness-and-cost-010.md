# Best, Worst, Average, and Expected Cases

**An algorithm's complexity need not be a single number.** Even for the same input size \(n\), a single algorithm may take fewer or more steps depending on the specific data; for algorithms using randomized choices, even on a **fixed single input** the step count can vary across runs. Therefore, saying "the algorithm takes \(O(n)\)" requires specifying **which case is analyzed, how inputs are distributed, where randomness comes from, and what cost is measured**.

This lesson belongs to **Correctness and Cost** in Computer Science Algorithms, covering **"Best, Worst, Average, and Expected Cases."** We distinguish **best case**, **worst case**, **average case**, **expected running time**, input distributions vs. algorithmic coin flips, worst-case expected time, comparison-based cost analysis, memory cost, using \(\Theta/O/\Omega\), examples of **linear search**, **insertion sort**, **randomized quicksort**, and how this differs from **amortized analysis**. The lesson includes a **Java 17+** program, deterministic output, independent oracles, and exercises with answers.

## 1. First: Define the Measurement

Let \(x\) be an input of size \(n\), and let \(C(x)\) be the **cost** of running the algorithm on `x`.

There are multiple ways to define cost:

- **Key comparisons:** useful when analyzing comparison-based searching and sorting.
- **Element shifts:** crucial for insertion sort.
- **Array accesses, arithmetic operations, or function calls:** depending on the cost model.
- **Wall-clock time:** affected by CPU, cache, JVM/JIT, GC, OS, and I/O.
- **Auxiliary memory cells or stack depth:** used for space analysis.

A comparison table is meaningful only when **metrics share the same definition**. For instance, insertion sort can perform a different number of comparisons than element shifts: do not lump both together as "steps" and state a single exact formula.

In the proofs below, comparisons and array operations are generally assumed to have constant cost, input resides in RAM, and integer arithmetic stays within the chosen data type's range. When moving to databases, large file processing, or multi-digit integers, the model must add I/O and big-number arithmetic costs.

## 2. Best Case and Worst Case

Let \(I_n\) be the set of all **valid inputs of size `n`**. For a **deterministic** algorithm with cost \(C(x)\):

\[
B(n)=\min_{x\in I_n} C(x),\qquad
W(n)=\max_{x\in I_n} C(x).
\]

When using infinite sets or cost functions without extrema, appropriate infimum/supremum may be written; in typical finite array problems, min/max is clearer.

- **Best case \(B(n)\):** the most favorable input among all inputs of the same size.
- **Worst case \(W(n)\):** the least favorable input among all inputs of the same size.
- **Not "smallest/largest size":** we compare **inputs of the same `n`**, not `n=1` against `n=1,000,000`.

**Example:** linear search on an `n`-element array, finding the **first** index matching the key. If `n≥1`, the best case has the key right at the start of the array, needing just one comparison: \(B(n)=1\). The worst case has the key absent or only at the last position: \(W(n)=n\).

**Important:** best case is rarely a useful guarantee for all users. An algorithm that is "best \(O(1)\)" can still be "worst \(O(n^2)\)." When a system has strict response-time limits, worst case usually matters more, regardless of how nice the best case looks.

## 3. Average-Case Analysis Must State the Distribution

"Average" has mathematical meaning only when we know **averaged over which inputs and with what probabilities**.

Let \(X\) be a random variable taking values in \(I_n\) according to a distribution \(D_n\). For a deterministic algorithm:

\[
A_{D}(n)
=\mathbb{E}_{X\sim D_n}[C(X)]
=\sum_{x\in I_n}\Pr[X=x]C(x).
\]

**Average case** is usually the expectation over a **defined input distribution**. Without a stated distribution, there is no single average-case answer. "Choosing uniformly at random from all inputs" is also an assumption that must be written explicitly; moreover, many problems have huge input spaces or no natural uniform distribution.

### Examples Under Different Distributions

Given the same `n=8` element array:

- If every query searches for the key at index 0: average comparisons equal 1.
- If queries always search for a nonexistent key: average equals 8.
- If the key is guaranteed present **exactly once** and its position is uniform across all 8 slots: average equals 4.5.
- If the probability the key is present is 1/2, and **when present** its position is uniform: average is 6.25.

You cannot say "linear search takes `n/2` comparisons on average" without specifying the hit probability, whether duplicate keys may exist, and key placement.

### Nonuniform Distributions

If keys have high probability near the front, the average can be nearly constant. If queries mostly miss, the average approaches `n`. If users search popular items first, real query distributions can differ greatly from a uniform assumption.

Good average-case analysis should clearly state the **data generation model**; benchmark results on one test set do not by themselves establish the production environment's distribution.

## 4. Expectation Is a Probability Operator, Not a Separate "Fourth Case"

Many texts use "expected time" when an algorithm makes randomized choices. Mathematically, however, **average case is also computed via expectation**. The distinction lies in **which random variable the expectation is taken over**.

### Two Sources of Randomness

1. **Randomness from input \(X\):** input is drawn from distribution \(D_n\); the algorithm itself can be completely deterministic.
2. **Internal algorithmic randomness \(R\):** choosing a pivot, shuffling indices, sampling...; input `x` can be held completely fixed.

For a randomized algorithm \(C(x,R)\), we can ask:

\[
\mathbb{E}_R[C(x,R)]
\]

for **one fixed input `x`**, or:

\[
\mathbb{E}_{X,R}[C(X,R)]
\]

when both input and random choices vary. If `X` and `R` are generated independently, nested expectation \(\mathbb{E}_X[\mathbb{E}_R[C(X,R)]]\) can be written.

**Do not equate expectation over an input distribution with expectation over random seeds**, even when their Big-O results happen to match.

## 5. Linear Search: Exact Formulas

Given an `n`-element array, `n≥1`, find the **first position** equal to `target`:

~~~text
LINEAR_SEARCH(A, target):
    for i from 0 to n-1:
        compare A[i] with target
        if equal:
            return i
    return NOT_FOUND
~~~

Convention: **cost = number of `A[i]==target` comparisons**.

### Best and Worst

- **Best case:** `target` at index 0 → 1 comparison.
- **Worst case:** `target` absent or first appears at index `n−1` → `n` comparisons.
- **Empty array:** `n=0` → zero comparisons, returns `NOT_FOUND`. The formula \(B(n)=1\) applies only when `n≥1` and inputs containing `target` exist.

### Average When Exactly One Target Is Always Present

If `target`'s position is uniform over `n` slots \(0,1,\ldots,n-1\), comparison counts are \(1,2,\ldots,n\) each with probability \(1/n\):

\[
\mathbb{E}[C\mid \text{found}]
=\frac{1+2+\cdots+n}{n}
=\frac{n+1}{2}.
\]

This is an **exact** formula in this model, not merely an approximation.

For `n=8`, the average is 4.5 comparisons.

### When Queries May Fail

Let \(p=\Pr[\text{target found}]\). Assume when found, `target` appears once at a uniform position. When absent, all `n` elements must be compared:

\[
\mathbb{E}[C]
=p\frac{n+1}{2}+(1-p)n.
\]

For `n=8, p=0.5`:

\[
0.5\cdot4.5+0.5\cdot8=6.25.
\]

If `p=1`, expectation is 4.5; if `p=0`, expectation is 8. Thus **there is no single average** when `p` is unknown.

If `target` may repeat, the distribution of its **first occurrence** governs cost. A uniform distribution over positions of a unique target does not apply verbatim when multiple copies exist.

## 6. Random-Order Search on a Fixed Input

A **randomized search** version generates a uniformly random permutation of indices `0..n−1`, then inspects elements in that permutation's order.

If `target` appears **exactly once** at an arbitrary position, there is no need to assume its position in the input is random: in a uniform permutation, `target`'s inspection rank is uniform over `1..n`. Hence:

\[
\mathbb{E}_{R}[C(x,R)]=\frac{n+1}{2}.
\]

This is the **expectation over the algorithm's randomness on a fixed `x`**. Unlike linear search above, we do **not** need to assume the input has uniformly distributed target positions.

If `target` is absent, every order compares all `n` elements. If `k≥1` positions match, the expected rank of the **first match** in a uniformly random permutation is:

\[
\mathbb{E}[C]=\frac{n+1}{k+1}.
\]

This formula uses the model of picking a uniform permutation and checking positions without replacement; it can be proven via symmetry of matching positions or combinatorics.

**Do not equate the cost of building the permutation with target comparison cost.** If an index array of length `n` must be allocated and shuffled, total runtime still includes an initial `O(n)` part. The analysis here measures **target comparisons**, without claiming index shuffling is free.

### Example `n=4` via Exhaustive Enumeration

Fix `target` at **index 0** of the input. There are \(4!=24\) inspection-order permutations. Each position 1, 2, 3, 4 for `target` occurs in exactly 6 permutations:

\[
\mathbb{E}_R[C]
=\frac{6(1+2+3+4)}{24}
=2.5.
\]

We will verify this formula by **enumerating all 24 permutations** in the Java program, rather than relying on a few random trials.

## 7. Insertion Sort: Three Very Different Scenarios

Insertion sort pseudocode for integers:

~~~text
INSERTION_SORT(A):
    for i = 1..n-1:
        key = A[i]
        j = i-1
        while j >= 0 AND A[j] > key:
            A[j+1] = A[j]
            j--
        A[j+1] = key
~~~

To obtain exact comparison formulas, we specify:

- **comparisons:** count only each actual evaluation of the key condition `A[j]>key`, **not** the check `j>=0`.
- **shifts:** count each shift of an element `A[j]` to `A[j+1]` when it exceeds `key`.
- Writing `key` into its final slot is **not** counted as a shift.
- Using `>` preserves the relative order of equal keys when implementing a stable insertion sort.

### Best Case — Nondecreasing Sequence

At every step `i`, `A[i−1]≤key`, so the condition is tested once and exits. No elements are shifted.

For `n≥1`:

\[
C_{\text{best}}(n)=n-1,\qquad
S_{\text{best}}(n)=0.
\]

Comparison cost is \(\Theta(n)\) as `n` grows; for `n=0` or `1` there are 0 comparisons. Even though the algorithm has nested loops, its best case is **not \(\Theta(n^2)\)**.

### Worst Case — Strictly Decreasing Sequence

Each new element is smaller than every preceding element, so `i` elements must shift at step `i`; all `i` comparisons succeed, with no failing key comparison when `j` runs off the array:

\[
C_{\text{worst}}(n)=S_{\text{worst}}(n)
=\sum_{i=1}^{n-1}i
=\frac{n(n-1)}{2}.
\]

Hence both comparisons and shifts are \(\Theta(n^2)\) in the worst case.

### Average Case over Uniform Permutations

Assume `n` **distinct** values, each permutation equally likely. Each pair of positions forms an **inversion** with probability 1/2; there are \(\binom n2\) pairs:

\[
\mathbb{E}[\text{shifts}]
=\mathbb{E}[\text{inversions}]
=\frac{n(n-1)}4.
\]

**Linearity of expectation does not require the inversion events to be independent.** Simply write the sum of indicator variables per pair and take the expectation of the sum.

Under our comparison counting rule, each step `i` has:

- One succeeding comparison for each preceding element larger than `key` (each shift).
- Plus **one failing comparison** if `key` is not strictly the smallest of the first `i+1` elements.

In a random permutation of distinct values, the probability `key` **is the smallest** among the first `i+1` elements equals \(1/(i+1)\). Therefore:

\[
\mathbb{E}[\text{comparisons}]
=\frac{n(n-1)}4
+\sum_{i=1}^{n-1}\left(1-\frac1{i+1}\right)
=\frac{n(n-1)}4+n-H_n,
\]

where \(H_n=1+1/2+\cdots+1/n\).

Thus **average-case comparisons and shifts are both \(\Theta(n^2)\)** under uniform permutations, even though the best case is only \(\Theta(n)\).

### Checking `n=4`

\(4!=24\) permutations. Exhaustive enumeration gives:

- Total comparisons across 24 permutations: **118**, average \(118/24=4.916666\ldots\).
- Total shifts: **72**, average \(72/24=3\).
- Theoretical comparison formula: \(4\cdot3/4+4-H_4=3+4-25/12=59/12=4.916666\ldots\).

This is an **average over input distribution**, since insertion sort here is a deterministic algorithm making no random draws at runtime.

## 8. Quicksort: Randomizing the Pivot Changes Expected Guarantees

Quicksort picks a pivot, partitions elements around the pivot, and recurses on both sides. With **distinct** keys and comparison-based partitioning:

- **Best case:** pivot splits the sequence into roughly equal halves at every level, \(T(n)=2T(n/2)+\Theta(n)\) → \(\Theta(n\log n)\).
- **Worst case:** pivot is always smallest or largest, \(T(n)=T(n-1)+\Theta(n)\) → \(\Theta(n^2)\).
- **Randomized quicksort:** each step picks a pivot **uniformly** in the current segment. On **any fixed distinct-key input**, the expected comparison count is \(\Theta(n\log n)\).

The randomness lies in **pivot selection**, requiring no assumption that the input was pre-shuffled.

### Expected Comparison Formula

Label elements by key rank \(1,\dots,n\). Two elements of ranks `i<j` are compared directly if and only if **the first pivot chosen among elements of ranks `i..j` is one of the two endpoints `i` or `j`**. With a uniform pivot:

\[
\Pr[\text{i is compared with j}]=\frac{2}{j-i+1}.
\]

Summing comparison indicators over all pairs and applying linearity of expectation:

\[
\mathbb{E}[C_n]
=\sum_{1\le i<j\le n}\frac2{j-i+1}
=2(n+1)H_n-4n.
\]

Since \(H_n=\Theta(\log n)\), the expected comparison count is \(\Theta(n\log n)\).

For `n=8`:

\[
2(9)H_8-32\approx16.9214.
\]

Of course, a **single run** cannot perform 16.9214 comparisons; expectation is the **theoretical average** across pivot outcomes. Any single run uses a specific integer number of comparisons.

### Worst Case Still Exists

Even when pivots are drawn uniformly, an extremely unlucky sequence of choices still exists: every time the pivot lands at an extreme rank. Quicksort then performs \(\Theta(n^2)\) comparisons and recursion stack depth can reach \(\Theta(n)\). Randomization makes that sequence unlikely, **not absent from the space of runs**.

### Data with Many Equal Keys

The exact formula above assumes **all keys are distinct**. With two-way Lomuto partitioning and `<=pivot`, many equal keys can produce heavily skewed partitions; if all keys are identical, even a random pivot takes \(\Theta(n^2)\) comparisons.

Practical solutions often use **three-way partition** (grouping less than, equal to, greater than pivot), handling duplicates well. Do not blindly apply \(2(n+1)H_n-4n\) to a two-way implementation on datasets with many duplicates.

## 9. Worst-Case Expected Differs from Worst Case of a Single Run

For randomized algorithms, min/max and expectation can be placed in different orders. State precisely which one is meant.

Let \(C(x,R)\) be the cost on input `x` with internal randomness `R`.

**Worst-case expected time:**

\[
W_{\mathrm{exp}}(n)
=\max_{x\in I_n}\mathbb{E}_R[C(x,R)].
\]

We choose the most adverse input `x`, **without** allowing `x` to adapt to the random draw `R`. This is typically what is meant by "randomized quicksort takes expected \(O(n\log n)\) on every distinct-key input."

**Worst over both input and random coins:**

\[
W_{\mathrm{all}}(n)
=\max_{x\in I_n,r}C(x,r).
\]

For two-way randomized quicksort, this quantity can still be \(\Theta(n^2)\).

**Worst-case per input draw:** if an input creator sees the random seed/pivot before choosing data, the adversary model differs from choosing input beforehand, and guarantees must be re-evaluated.

**Do not swap `max` and `expectation` operators arbitrarily.** Saying "worst-case expected" does not mean "every single run finishes within a fixed narrow range."

## 10. Best, Worst, Average, Expected — Side by Side

| Algorithm / condition | Best | Worst | Average / conditional expected |
| --- | --- | --- | --- |
| Linear search, `n≥1` | 1 comparison | `n` comparisons | When target unique, uniform position: `(n+1)/2` |
| Linear search, hit probability `p` | 1 if target at front | `n` | \(p(n+1)/2+(1-p)n\) with uniform position when hit |
| Random-order search, unique target | 1 comparison | `n` comparisons | Expected over random order: `(n+1)/2` |
| Insertion sort, distinct keys | `n−1` comparisons | `n(n−1)/2` | Uniform permutations: \(\Theta(n^2)\) |
| Quicksort, ideal / adversarial pivot | \(\Theta(n\log n)\) | \(\Theta(n^2)\) | Random pivot + distinct keys: expected \(\Theta(n\log n)\) |
| Binary search on sorted array | O(1) if first probe hits | O(log n) | Depends on target distribution; typically O(log n) |
| Hash table lookup | Can be O(1) | Can be O(n) on bad collisions | Expected O(1) **under suitable hashing / load factor assumptions** |

The table cannot compare rows by a single number if each row measures a different cost. Big-O notation describes asymptotic growth rates; exact comparison counts depend on code and counting rules.

### Binary Search: "Best O(1)" Does Not Mean Always O(1)

Binary search may hit `a[mid]` on its first probe, yet on other targets it needs roughly \(\log_2 n\) steps. The best case does not erase the O(log n) worst case.

### Hash Table: Expectation Is Not Magic

Expected O(1) for hash table lookup relies on assumptions about the hash function, element count, load factor, and collision handling. If every key hashes to the same separate-chaining bucket, one lookup can cost O(n). Even a popular implementation has no unconditional expected O(1) guarantee against all inputs/adversaries if hashing assumptions are violated.

## 11. O, Ω, Θ Notation and "Case" Are Two Orthogonal Axes

**Big-O:** asymptotic upper bound.

\[
f(n)=O(g(n))
\]

means there exist `c, n₀` such that \(0\le f(n)\le c g(n)\) when `n≥n₀` (for nonnegative cost functions).

**Big-Ω:** asymptotic lower bound.

**Big-Θ:** both upper and lower bounds of the same order.

We can state:

- Best-case time of insertion sort is \(\Theta(n)\).
- Worst-case time of insertion sort is \(\Theta(n^2)\).
- Average-case time of insertion sort under uniform permutations is \(\Theta(n^2)\).
- Expected time of randomized quicksort on every fixed distinct-key input is \(\Theta(n\log n)\).

**Do not** say "best case is Ω, worst case is O" as if they were the same concept. All three notations `O/Ω/Θ` can be applied **to any of best/worst/average/expected functions**, given an appropriate proof.

For example, worst-case insertion sort is \(O(n^2)\) and also \(\Omega(n^2)\), hence \(\Theta(n^2)\).

## 12. Why Expectation Does Not Guarantee Every Run Is Fast

Expectation is an average number, not a maximum cap on individual observations.

For example, an algorithm has:

- 99% probability of taking 1 step.
- 1% probability of taking 10,000 steps.

Expectation:

\[
0.99\cdot1+0.01\cdot10000=100.99.
\]

The expectation is about 101 steps, yet runs of 10,000 steps still occur.

For a nonnegative random cost `T`, **Markov's inequality** states:

\[
\Pr[T\ge a]\le\frac{\mathbb{E}[T]}{a}\quad (a>0).
\]

This bound can be quite loose. Saying "runs in O(n log n) with probability at least 1−1/n²" requires an appropriate **high-probability** analysis, not an inference from \(E[T]=O(n\log n)\) alone.

**In real-time or high-safety systems**, occasional very slow runs may be unacceptable. In those cases, look at worst-case latency, tail distributions, deadline bounds, or choose an algorithm with tighter guarantees.

## 13. Average-Case Analysis Is Not Arbitrary Benchmarking

Suppose a benchmark runs insertion sort on 100 arrays and observes an average of 10,000 comparisons. That is an **empirical sample mean**. It does not by itself prove the average case across all inputs of size `n`.

To connect theory and experiment:

1. **State how inputs are generated:** sorted, reversed, uniform permutation, heavy duplicates, Gaussian distribution, business data, or adversarial inputs?
2. **Define the metric:** key comparisons, shifts, allocations, CPU time, wall-clock time?
3. **Hold `n` fixed** when comparing scenarios; vary `n` to observe growth.
4. **Record seeds** for random generators to reproduce failures.
5. **Repeat multiple times**, separating JIT warmup, GC, CPU load, and cache effects.
6. **Do not use an empirical plot** to claim a mathematical worst-case bound.
7. **State generalization scope** from the test distribution to the production distribution.

In Java, serious benchmarks can use JMH to avoid cold/warm pitfalls, dead-code elimination, and missing warmup. The program in this lesson aims to **illustrate cost counting and correctness verification**, not serve as a production JVM benchmark.

## 14. Comparing Average-Case with Amortized Analysis

These two concepts are very easily confused.

**Average-case:** mean cost of an operation/algorithm **over an input distribution or random source**.

**Amortized:** computes the **total cost of any valid sequence of operations** divided by the operation count; does not require probability.

### Example: Resizing a Dynamic Array

A dynamic array may double its capacity when full. One `append` triggering allocation and copying `n` elements has **worst-case append** O(n). Yet across a sequence of `m` appends, the total elements copied over geometric expansions is O(m). Hence:

\[
\text{amortized cost per append}=O(1).
\]

This is a guarantee over **sequences of operations**, even when inputs are non-random. There is no assumption that "each append is chosen uniformly."

**Randomized expected O(1)**, **average-case O(1)**, and **amortized O(1)** are three statements that may coexist in one data structure, yet rest on different proofs.

## 15. Time and Space Costs Are Two Separate Functions

**Time complexity** and **space complexity** must be analyzed independently. An algorithm with worst-case time O(n²) does not necessarily use O(n²) RAM.

Examples:

- Linear search: time 1..n comparisons, auxiliary space O(1).
- In-place insertion sort: time 1..n² depending on input, auxiliary space O(1).
- Recursive in-place randomized quicksort: expected comparisons O(n log n) on distinct keys; **expected** stack O(log n) in the random-pivot model, **worst** O(n).
- **The demo version** of randomized quicksort copies the whole array to avoid mutating caller data, so **total extra memory** is O(n) for the copy even when expected stack is small.
- Random-order search demo allocates a permutation index array of length `n` → O(n) auxiliary space. To achieve O(1) space, a different design or mutating input must be accepted.

Do not deduce space complexity solely from a time recurrence. And do not treat copies or API overhead as "free" if the program actually allocates them.

## 16. A Few Traps When Computing Expectations

### Linearity of Expectation

For random variables \(X_i\):

\[
\mathbb E\left[\sum_i X_i\right]
=\sum_i\mathbb E[X_i].
\]

**The \(X_i\) need not be independent.** This is why we can count permutation inversions and pairwise comparisons in randomized quicksort using indicator variables.

### Expectation of a Product Is Not Automatically the Product of Expectations

In general:

\[
\mathbb E[XY]\ne\mathbb E[X]\mathbb E[Y]
\]

when `X, Y` are dependent. Never multiply probabilities of dependent random events as if they were independent.

### Do Not Swap `max` and `expectation`

Usually:

\[
\max_x\mathbb E_R[C(x,R)]
\ne \mathbb E_R[\max_x C(x,R)].
\]

One side may model an adversary choosing input **before seeing** random coins; the other allows choosing input **after knowing** random outcomes. Those are different models.

### Do Not Turn Expectation into an "Always" Guarantee

When documentation states expected O(n log n), specify: **for which inputs, over which random source, which cost metric, and under what assumptions on distribution/hashing/key distinctness**.

## 17. Java 17+ — Cost Measurement and Oracle Verification Program

Save the file as **`ComplexityCasesDemo.java`**. The program includes:

- `SearchResult(index,comparisons)` for linear search and random-order search.
- `InsertionStats(sorted,comparisons,shifts)`: sorts a **copy**, counting exact key comparisons and shifts.
- `QuickStats(sorted,comparisons)`: randomized quicksort picking a random pivot per segment, sorting a copy, counting partition comparisons.
- Exhaustive **24 permutations** for `n=4` to verify insertion sort averages and random-order search expectation.
- Verification of quicksort's theoretical expectation formula on **8 distinct keys** from the harmonic sum \(H_8\).
- **600 random search cases**, **600 insertion sort cases**, and **500 quicksort cases**, cross-checked against independent oracles.
- Does not mutate input arrays; checks null inputs and empty arrays.

### Full Java Code

~~~java
import java.util.Arrays;
import java.util.Locale;
import java.util.Objects;
import java.util.Random;

public class ComplexityCasesDemo {
    record SearchResult(int index, int comparisons) {}
    record InsertionStats(int[] sorted,
            long comparisons, long shifts) {}
    record QuickStats(int[] sorted, long comparisons) {}

    // Count ONLY equality comparisons to the target.
    static SearchResult linearSearch(int[] values, int key) {
        Objects.requireNonNull(values, "values");
        int comparisons = 0;
        for (int i = 0; i < values.length; i++) {
            comparisons++;
            if (values[i] == key)
                return new SearchResult(i, comparisons);
        }
        return new SearchResult(-1, comparisons);
    }

    // Fresh uniformly shuffled index order. A matching index
    // need not be the FIRST matching index if duplicates exist.
    static SearchResult randomizedSearch(
            int[] values, int key, Random random) {
        Objects.requireNonNull(values, "values");
        Objects.requireNonNull(random, "random");
        int n = values.length;
        int[] order = new int[n];
        for (int i = 0; i < n; i++) order[i] = i;

        // Fisher-Yates shuffle.
        for (int i = n - 1; i > 0; i--) {
            int j = random.nextInt(i + 1);
            int temp = order[i];
            order[i] = order[j];
            order[j] = temp;
        }
        int comparisons = 0;
        for (int position : order) {
            comparisons++;
            if (values[position] == key)
                return new SearchResult(position, comparisons);
        }
        return new SearchResult(-1, comparisons);
    }

    // Count evaluations of data[j] > key, NOT j >= 0.
    static InsertionStats insertionSortCopy(int[] input) {
        Objects.requireNonNull(input, "input");
        int[] a = input.clone();
        long comparisons = 0, shifts = 0;

        for (int i = 1; i < a.length; i++) {
            int key = a[i], j = i - 1;
            while (j >= 0) {
                comparisons++;
                if (a[j] > key) {
                    a[j + 1] = a[j];
                    shifts++;
                    j--;
                } else {
                    break;
                }
            }
            a[j + 1] = key;
        }
        return new InsertionStats(a, comparisons, shifts);
    }

    static void swap(int[] a, int i, int j) {
        int temp = a[i];
        a[i] = a[j];
        a[j] = temp;
    }

    // Lomuto partition with randomized pivot. The exact
    // harmonic expectation formula assumes DISTINCT keys.
    static QuickStats randomizedQuickSortCopy(
            int[] input, Random random) {
        Objects.requireNonNull(input, "input");
        Objects.requireNonNull(random, "random");
        int[] a = input.clone();
        long[] comparisons = {0L};
        quickSort(a, 0, a.length - 1, random, comparisons);
        return new QuickStats(a, comparisons[0]);
    }

    static void quickSort(int[] a, int lo, int hi,
            Random random, long[] comparisons) {
        if (lo >= hi) return;

        int chosen = lo + random.nextInt(hi - lo + 1);
        swap(a, chosen, hi);
        int pivot = a[hi], store = lo;

        for (int j = lo; j < hi; j++) {
            comparisons[0]++;
            if (a[j] <= pivot) {
                swap(a, store, j);
                store++;
            }
        }
        swap(a, store, hi);
        quickSort(a, lo, store - 1, random, comparisons);
        quickSort(a, store + 1, hi, random, comparisons);
    }

    // Exhaustively enumerate all 4! permutations.
    // totals: [number of permutations, insertion comparisons,
    // insertion shifts, random-search rank for fixed target 0].
    static void enumerateFour(int[] permutation,
            int offset, long[] totals) {
        if (offset == permutation.length) {
            InsertionStats stats =
                    insertionSortCopy(permutation);
            totals[0]++;
            totals[1] += stats.comparisons();
            totals[2] += stats.shifts();
            for (int i = 0; i < permutation.length; i++) {
                if (permutation[i] == 0) {
                    totals[3] += i + 1;
                    break;
                }
            }
            return;
        }

        for (int i = offset; i < permutation.length; i++) {
            swap(permutation, offset, i);
            enumerateFour(permutation, offset + 1, totals);
            swap(permutation, offset, i);
        }
    }

    static double expectedQuickSortComparisons(int n) {
        if (n < 0)
            throw new IllegalArgumentException("Negative n");
        double harmonic = 0.0;
        for (int i = 1; i <= n; i++)
            harmonic += 1.0 / i;
        return n <= 1 ? 0.0
                : 2.0 * (n + 1) * harmonic - 4.0 * n;
    }

    static void require(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static int oracleFirstIndex(int[] a, int key) {
        for (int i = 0; i < a.length; i++)
            if (a[i] == key) return i;
        return -1;
    }

    static void randomSearchTests() {
        Random random = new Random(520262L);
        for (int trial = 0; trial < 600; trial++) {
            int n = random.nextInt(81);
            int[] a = new int[n];
            for (int i = 0; i < n; i++) {
                int choice = random.nextInt(20);
                a[i] = choice == 0 ? Integer.MAX_VALUE
                        : choice == 1 ? Integer.MIN_VALUE
                        : random.nextInt(91) - 45;
            }
            int key = random.nextInt(91) - 45;
            int expected = oracleFirstIndex(a, key);
            SearchResult sequential = linearSearch(a, key);
            require(sequential.index() == expected,
                    "linear search result");
            require(sequential.comparisons() ==
                    (expected < 0 ? n : expected + 1),
                    "linear search comparison count");

            SearchResult shuffled =
                    randomizedSearch(a, key, random);
            if (expected < 0) {
                require(shuffled.index() == -1
                        && shuffled.comparisons() == n,
                        "random search absent");
            } else {
                require(shuffled.index() >= 0
                        && shuffled.index() < n
                        && a[shuffled.index()] == key,
                        "random search found");
                require(shuffled.comparisons() >= 1
                        && shuffled.comparisons() <= n,
                        "random search comparison bound");
            }
        }
        System.out.println("searchRandom=PASS (600 cases)");
    }

    // Independent O(n^2) inversion and stop-test oracles.
    static void randomInsertionTests() {
        Random random = new Random(520263L);
        for (int trial = 0; trial < 600; trial++) {
            int n = random.nextInt(76);
            int[] a = new int[n];
            for (int i = 0; i < n; i++) {
                int choice = random.nextInt(20);
                a[i] = choice == 0 ? Integer.MAX_VALUE
                        : choice == 1 ? Integer.MIN_VALUE
                        : random.nextInt(101) - 50;
            }
            int[] original = a.clone();
            int[] expected = a.clone();
            Arrays.sort(expected);
            InsertionStats got = insertionSortCopy(a);
            require(Arrays.equals(got.sorted(), expected),
                    "insertion sort output");
            require(Arrays.equals(a, original),
                    "insertion sort mutated input");

            long inversions = 0, failedComparisons = 0;
            for (int i = 1; i < n; i++) {
                boolean hasPreviousLessOrEqual = false;
                for (int j = 0; j < i; j++) {
                    if (a[j] > a[i]) inversions++;
                    else hasPreviousLessOrEqual = true;
                }
                if (hasPreviousLessOrEqual)
                    failedComparisons++;
            }
            require(got.shifts() == inversions,
                    "inversion count");
            require(got.comparisons() ==
                    inversions + failedComparisons,
                    "insertion comparison count");
        }
        System.out.println("insertionRandom=PASS (600 cases)");
    }

    static void randomQuickSortTests() {
        Random random = new Random(520264L);
        for (int trial = 0; trial < 500; trial++) {
            int n = random.nextInt(61);
            int[] a = new int[n];
            for (int i = 0; i < n; i++) {
                int choice = random.nextInt(20);
                a[i] = choice == 0 ? Integer.MIN_VALUE
                        : choice == 1 ? Integer.MAX_VALUE
                        : random.nextInt(101) - 50;
            }
            int[] original = a.clone();
            int[] expected = a.clone();
            Arrays.sort(expected);
            QuickStats got =
                    randomizedQuickSortCopy(a, random);
            require(Arrays.equals(got.sorted(), expected),
                    "quicksort wrong output");
            require(Arrays.equals(a, original),
                    "quicksort mutated input");
            require(got.comparisons() >=
                    Math.max(0, n - 1),
                    "quicksort too few comparisons");
            require(got.comparisons() <=
                    (long) n * (n - 1) / 2,
                    "quicksort too many comparisons");
        }
        System.out.println("quickSortRandom=PASS (500 cases)");
    }

    public static void main(String[] args) {
        int[] values = {4, 1, 7, 2, 8, 3, 6, 5};
        SearchResult first = linearSearch(values, 4);
        SearchResult last = linearSearch(values, 5);
        SearchResult absent = linearSearch(values, 99);
        System.out.println("linear best index="
                + first.index() + " comparisons="
                + first.comparisons());
        System.out.println("linear worstPresent index="
                + last.index() + " comparisons="
                + last.comparisons());
        System.out.println("linear absent index="
                + absent.index() + " comparisons="
                + absent.comparisons());
        System.out.printf(Locale.ROOT,
                "linear uniformPresent expected=%.2f%n",
                (values.length + 1) / 2.0);
        double p = 0.5;
        double expected = p * (values.length + 1) / 2.0
                + (1.0 - p) * values.length;
        System.out.printf(Locale.ROOT,
                "linear presentP50 expected=%.2f%n", expected);

        SearchResult randomPresent = randomizedSearch(
                values, 4, new Random(2026L));
        SearchResult randomAbsent = randomizedSearch(
                values, 99, new Random(2026L));
        System.out.println("randomSearch present index="
                + randomPresent.index());
        System.out.println("randomSearch absent index="
                + randomAbsent.index() + " comparisons="
                + randomAbsent.comparisons());

        InsertionStats sorted = insertionSortCopy(
                new int[]{1,2,3,4,5,6,7,8});
        InsertionStats reversed = insertionSortCopy(
                new int[]{8,7,6,5,4,3,2,1});
        InsertionStats sample = insertionSortCopy(
                new int[]{4,1,3,2});
        System.out.println("insertion sorted comparisons="
                + sorted.comparisons() + " shifts="
                + sorted.shifts());
        System.out.println("insertion reversed comparisons="
                + reversed.comparisons() + " shifts="
                + reversed.shifts());
        System.out.println("insertion sample sorted="
                + Arrays.toString(sample.sorted())
                + " comparisons=" + sample.comparisons()
                + " shifts=" + sample.shifts());

        long[] exhaustive = new long[4];
        enumerateFour(new int[]{0,1,2,3}, 0, exhaustive);
        System.out.printf(Locale.ROOT,
                "insertion exhaustive n=4 permutations=%d"
                + " averageComparisons=%.4f"
                + " averageShifts=%.4f%n",
                exhaustive[0],
                exhaustive[1] / (double) exhaustive[0],
                exhaustive[2] / (double) exhaustive[0]);
        System.out.printf(Locale.ROOT,
                "randomSearch exhaustive n=4 permutations=%d"
                + " averageComparisons=%.4f%n",
                exhaustive[0],
                exhaustive[3] / (double) exhaustive[0]);

        QuickStats quick = randomizedQuickSortCopy(
                new int[]{8,7,6,5,4,3,2,1},
                new Random(2026L));
        int[] expectedSorted = {1,2,3,4,5,6,7,8};
        System.out.println("quicksort randomized sorted="
                + Arrays.toString(quick.sorted())
                + " verified="
                + Arrays.equals(quick.sorted(), expectedSorted));
        System.out.printf(Locale.ROOT,
                "quicksort theoretical n=8"
                + " expectedComparisons=%.4f%n",
                expectedQuickSortComparisons(8));

        randomSearchTests();
        randomInsertionTests();
        randomQuickSortTests();

        try {
            linearSearch(null, 42);
            throw new AssertionError("Expected null rejection");
        } catch (NullPointerException expectedNull) {
            System.out.println("invalidInput=rejected");
        }
    }
}
~~~

### Run Commands

~~~bash
javac -encoding UTF-8 ComplexityCasesDemo.java
java ComplexityCasesDemo
~~~

### Exact Expected Output

~~~text
linear best index=0 comparisons=1
linear worstPresent index=7 comparisons=8
linear absent index=-1 comparisons=8
linear uniformPresent expected=4.50
linear presentP50 expected=6.25
randomSearch present index=0
randomSearch absent index=-1 comparisons=8
insertion sorted comparisons=7 shifts=0
insertion reversed comparisons=28 shifts=28
insertion sample sorted=[1, 2, 3, 4] comparisons=6 shifts=4
insertion exhaustive n=4 permutations=24 averageComparisons=4.9167 averageShifts=3.0000
randomSearch exhaustive n=4 permutations=24 averageComparisons=2.5000
quicksort randomized sorted=[1, 2, 3, 4, 5, 6, 7, 8] verified=true
quicksort theoretical n=8 expectedComparisons=16.9214
searchRandom=PASS (600 cases)
insertionRandom=PASS (600 cases)
quickSortRandom=PASS (500 cases)
invalidInput=rejected
~~~

### Explaining the Output Lines

**Linear:** input of length 8. `target=4` is at the front so only 1 comparison; `target=5` at the end and `target=99` absent both need 8 comparisons. Assuming uniform hit position gives 4.50; adding hit probability `p=0.5` gives 6.25. Those two values cannot be measured from just a single real run.

**Random search:** shuffles index order; `target=4` appears uniquely at index 0 so regardless of inspection order, the result index stays 0, yet the comparison count can vary and is not printed as a fixed constant. `target=99` is absent, so every run checks all 8 elements.

**Insertion:** a sorted array of length 8 needs 7 comparisons, 0 shifts; a reversed array needs 28 comparisons and 28 shifts. Array `[4,1,3,2]` is sorted to `[1,2,3,4]`, needing 6 comparisons and 4 shifts under our exact counting rule.

**Exhaustive:** enumerating **all** `n=4` permutations yields 24 cases; average comparisons of insertion sort is `118/24≈4.9167`, `shifts=72/24=3`. The rank of a fixed target in random scan order averages `60/24=2.5`.

**Quicksort:** pivots are chosen randomly using `Random.nextInt`, yet the sorted result must be right and match `Arrays.sort`. The theoretical line 16.9214 comes from the harmonic formula, **not** the comparison count of a single run. This formula assumes distinct keys.

**The PASS lines:** compare random inputs against independent oracles: checking search result, comparison count, and absence; insertion sort against `Arrays.sort` and direct `O(n²)` inversion counting; quicksort against `Arrays.sort` and comparison bounds. Test data includes empty arrays, duplicate keys, negative numbers, and `int` extremes.

**invalidInput:** a `null` array violates the contract; the function throws `NullPointerException` instead of silently treating it as empty.

## 18. Independent Testing for the Four Analysis Types

### 18.1. Confirming Best and Worst via Constructed Inputs

For linear search, place `target` at index 0 for best; at index `n−1` or absent for worst.

For insertion sort, use a nondecreasing sequence for best; strictly decreasing for worst. Do not just test one random sequence and guess the worst case.

### 18.2. Checking Average via Small-Input Exhaustion

For `n=4`, enumerate all permutations of four distinct values. Count comparisons and shifts accurately, then divide by 24. This verifies theoretical formulas under the **uniform permutation distribution**.

As `n` grows, `n!` becomes huge; switch to random simulation and/or indicator-variable proofs. Exhausting `n=100` permutations is infeasible in practice.

### 18.3. Checking Randomized Algorithms via Result Oracles

Randomized quicksort must sort accurately **regardless of how pivots are drawn**. The `Arrays.sort` oracle checks output by value, rather than treating "theoretical expectation" as the sorting answer.

Comparison counts vary by random seed; do not assert equality to 16.9214 when `n=8`. We can check deterministic bounds:

\[
\max(0,n-1)\le C\le n(n-1)/2
\]

for Lomuto partition on `n` elements where partitioning `k` elements uses `k−1` comparisons.

### 18.4. Checking Both Correctness and Complexity

An algorithm can **return the right answer** yet perform too many operations; conversely, it can be **very fast** yet return the wrong answer. Tests should separate:

- **Correctness:** does the output satisfy the specification?
- **Cost contract:** do comparison/operation counts lie within the specified bounds or formulas?
- **Performance benchmark:** on real hardware with large data, do latency/throughput meet the SLA?

Passing 500 seeds does not prove an upper bound for **all seeds**. Proving worst case requires algorithmic structural reasoning, not random testing alone.

## 19. Measurement Precision Issues

### Counting Comparisons in Insertion Sort

If code is written as:

~~~java
while (j >= 0 && a[j] > key) {
    a[j + 1] = a[j];
    j--;
}
~~~

you cannot count comparisons by counting successful loop iterations, because there is also the final failing `a[j]>key` check when `j≥0`. The counter must be placed **inside the controlled loop**, as done in the full code.

If you change the code structure or use a sentinel, the exact comparison formula may change even though asymptotic order remains unchanged. **Before proving an exact formula, state the exact counting rule.**

### Big-O Drops Constants but Not Semantics

Two algorithms both in `O(n log n)` can have different write counts, cache behaviors, and vastly different constant factors. Big-O is not used to predict absolute time on small inputs.

### Reproducible Random Results

To debug a bad random run, save the seed, input, algorithm version, and parameters. Java `Random(seed)` produces reproducible sequences according to its published implementation; however, a multithreaded pipeline with varying RNG consumption orders may still not be reproducible from a single seed alone.

### Evaluating Latency Averages

Latency typically has a skewed, long-tailed distribution. Reporting a 20 ms mean does not say that 99% of requests finish under 100 ms. In production systems, examine median, p95, p99, max, deadline misses, and load variation as well.

## 20. Common Misconceptions

1. Calling best case a maximum runtime guarantee.
2. Comparing best case of algorithm A with worst case of algorithm B and concluding A is always better.
3. Saying "average O(n)" without specifying an input distribution.
4. Treating average as the arithmetic mean of **a few hand-picked tests** without disclosing sampling method.
5. Thinking expected time is only for randomized algorithms; average case also uses the expectation operator.
6. Failing to distinguish random input from random pivot.
7. Assuming randomized quicksort has O(n log n) worst-case time because its expected time is O(n log n).
8. Thinking a single run's comparison count must equal a fractional expectation.
9. Applying the distinct-key quicksort formula to an array of all duplicates.
10. Counting insertion sort comparisons simply as shift count.
11. Applying the uniform-permutation insertion sort average formula to mostly sorted inputs.
12. Saying linear search averages `n/2` when targets are often absent.
13. Ignoring hit probability `p`.
14. Forgetting an empty array performs 0 comparisons.
15. Using Big-O as an equality for absolute runtime.
16. Thinking Big-Ω is only for best case and Big-O is only for worst case.
17. Confusing single-operation cost with operation-sequence cost.
18. Calling amortized O(1) the same as average-case O(1) due to random inputs.
19. Inferring from average O(1) that no O(n) input exists.
20. Inferring from \(E[T]=100\) that every run takes under 100.
21. Using linearity of expectation while imposing unnecessary independence requirements.
22. Multiplying expectations of two dependent variables as though independent.
23. Swapping `max` and `expectation` without changing the adversary model.
24. Failing to state what is counted: comparisons, shifts, allocations, I/O, or CPU time.
25. Omitting copy, permutation-creation, or data-preparation costs when comparing runtimes.
26. Using `int` for total operation counts that can overflow `int` on large inputs.
27. Skipping sorted, reversed, duplicate, absent, and empty test inputs.
28. Failing to check randomized quicksort output against an independent sorting oracle.
29. Failing to check comparison bounds in the test suite.
30. Trusting benchmark numbers blindly without accounting for JVM warmup, JIT, GC, and OS noise.
31. Assuming uniform permutations by default for every business dataset.
32. Failing to separate theoretical expected value from high-probability guarantees.
33. Concluding an O(n²) algorithm "always runs slower" than O(n log n) at all small `n`.
34. Failing to consider space complexity across best/worst/expected separately from time.
35. Omitting collision effects when calling hash lookup expected O(1).
36. Relying on 500 passing runs to claim a mathematical bound is proven.

## 21. Exercises with Answers

**Exercise 1.** What is best case? **Answer:** the minimum cost over valid inputs of the same size `n`.

**Exercise 2.** What is worst case? **Answer:** the maximum cost over valid inputs of the same size `n`.

**Exercise 3.** Can we compare best at `n=10` with worst at `n=1,000` and call them the same functions `B(n), W(n)`? **Answer:** no; the definition must hold `n` fixed.

**Exercise 4.** What information is missing from "average case" if only `n` is given? **Answer:** the input distribution and cost metric.

**Exercise 5.** What does \(\mathbb E_X[C(X)]\) take expectation over? **Answer:** the input distribution `X`.

**Exercise 6.** What does \(\mathbb E_R[C(x,R)]\) take expectation over? **Answer:** the algorithm's random source `R` for a fixed input `x`.

**Exercise 7.** Linear search `n=8`, target first, comparisons? **Answer:** 1.

**Exercise 8.** Linear search `n=8`, target absent, comparisons? **Answer:** 8.

**Exercise 9.** Linear search `n=8`, unique target at last position, comparisons? **Answer:** 8.

**Exercise 10.** Unique target uniform across 8 positions, average comparisons? **Answer:** `(8+1)/2=4.5`.

**Exercise 11.** Target present with probability 1/2 and uniform position when present, expectation for `n=8`? **Answer:** 6.25.

**Exercise 12.** If target is always absent, expectation for `n=8`? **Answer:** 8.

**Exercise 13.** If `p=1` and position is uniform, expectation for `n=8`? **Answer:** 4.5.

**Exercise 14.** With random-order search and unique target at index 0, does the input need to be random? **Answer:** no; the randomness lies in the scan order.

**Exercise 15.** Random-order search `n=4`, unique target, expected comparisons? **Answer:** 2.5.

**Exercise 16.** Random-order search `n=8`, target occurs at `k=3` positions, expectation? **Answer:** `(8+1)/(3+1)=9/4=2.25`.

**Exercise 17.** Can random-permutation creation cost be ignored when evaluating wall-clock time? **Answer:** no; it is only separated from target comparison count in the declared model.

**Exercise 18.** Insertion sort on an ascending array `n=8` takes how many comparisons by this lesson's definition? **Answer:** 7.

**Exercise 19.** Insertion sort on an ascending array `n=8` takes how many shifts? **Answer:** 0.

**Exercise 20.** Insertion sort on a strictly decreasing array `n=8` takes how many shifts? **Answer:** `8×7/2=28`.

**Exercise 21.** Best case of insertion sort belongs to which Θ? **Answer:** `Θ(n)` for large `n`.

**Exercise 22.** Worst case of insertion sort belongs to which Θ? **Answer:** `Θ(n²)`.

**Exercise 23.** Average insertion sort under uniform permutations belongs to which Θ? **Answer:** `Θ(n²)`.

**Exercise 24.** Expected inversions on `n` distinct elements under uniform permutations? **Answer:** `n(n−1)/4`.

**Exercise 25.** Must inversion indicator variables be independent to sum expectations? **Answer:** no.

**Exercise 26.** For `n=4`, average shifts of insertion sort? **Answer:** 3.

**Exercise 27.** For `n=4`, average comparisons under this lesson's counting rule? **Answer:** `59/12≈4.9167`.

**Exercise 28.** Quicksort best-case time is typically? **Answer:** `Θ(n log n)` with near-balanced partitions.

**Exercise 29.** Quicksort worst-case time? **Answer:** `Θ(n²)` when partitions are always maximally skewed.

**Exercise 30.** Randomized quicksort on distinct keys has expected comparisons of what order? **Answer:** `Θ(n log n)`.

**Exercise 31.** Does randomized quicksort completely eliminate the possibility of running in `Θ(n²)`? **Answer:** no.

**Exercise 32.** Formula for expected comparisons of quicksort on `n` distinct keys? **Answer:** \(2(n+1)H_n-4n\).

**Exercise 33.** Why does \(H_n\) appear? **Answer:** summing probabilities that elements of ranks `i, j` are compared, which equals `2/(j−i+1)`.

**Exercise 34.** At `n=8`, approximately how many comparisons does quicksort expect? **Answer:** 16.9214.

**Exercise 35.** Does Lomuto quicksort with all equal keys obey the distinct-keys formula? **Answer:** no; partitions can skew and take `Θ(n²)`.

**Exercise 36.** How is worst-case expected time written? **Answer:** \(\max_x\mathbb E_R[C(x,R)]\).

**Exercise 37.** How is worst over all random outcomes written? **Answer:** \(\max_{x,r}C(x,r)\).

**Exercise 38.** Are `O` and `Θ` other names for worst and average? **Answer:** no; they are bound notations for a chosen cost function.

**Exercise 39.** Does amortized O(1) for dynamic array append require random input? **Answer:** no, it is proven on total cost across an operation sequence.

**Exercise 40.** Does expected O(1) hash lookup require assumptions? **Answer:** yes, regarding hashing, collisions, and load factor.

**Exercise 41.** Does expected 101 steps guarantee every run takes at most 101 steps? **Answer:** no.

**Exercise 42.** What is Markov's inequality for nonnegative variable `T` and `a>0`? **Answer:** \(\Pr[T\ge a]\le\mathbb E[T]/a\).

**Exercise 43.** When examining real latency, what should be inspected besides mean? **Answer:** median, tail percentiles like `p95/p99`, max, and deadline misses.

**Exercise 44.** Why might scanning random inputs and measuring fail to reflect production? **Answer:** the production distribution may differ from the test-generation distribution.

**Exercise 45.** What does exhausting 24 permutations at `n=4` prove? **Answer:** the exact average under **uniform permutations for `n=4`**, not all `n` or all distributions.

**Exercise 46.** Does random quicksort sorting 500 inputs accurately prove an O(n log n) bound for all seeds? **Answer:** no; the expected bound requires a proof over pivot probabilities.

**Exercise 47.** With Java `int`, how do you store total comparison counts exceeding `2³¹−1`? **Answer:** use `long` for counters and check limits.

**Exercise 48.** Why count insertion sort comparisons even on the iteration exiting `while`? **Answer:** because the failing key condition check is still a real comparison.

## 22. Problem Analysis Checklist

1. Have input size `n`, valid input set \(I_n\), and cost metric been defined?
2. Have comparisons, shifts, allocations, I/O, and wall-clock time been separated?
3. Does best case have an input proving achievability?
4. Does worst case have an input proving achievability or a proven bound?
5. Does average case have a concrete **input distribution**?
6. Is it stated whether `target` may be absent, duplicated, or unique?
7. If randomized, are the random source and sampling method identified?
8. Are \(E_X\), \(E_R\), and \(E_{X,R}\) distinguished?
9. Is taking `max` over input before vs. after drawing random coins distinguished?
10. Is worst-case expected distinguished from worst random run?
11. Are `O/Ω/Θ` attached to the exact cost function under consideration?
12. When counting comparisons, is it specified whether failing checks are counted?
13. If data has duplicates, do the analytical formulas still hold?
14. Is preprocessing cost separated from the counted cost metric?
15. Are memory copies, auxiliary arrays, and stack considered?
16. Is linearity of expectation used properly without unnecessary independence assumptions?
17. Is replacing \(\mathbb E[XY]\) with \(\mathbb E[X]\mathbb E[Y]\) avoided unless independence is proven?
18. Is it clear that expectation does not automatically give a worst-case or high-probability bound?
19. Is confusing average with amortized avoided?
20. Are best, worst, random, and boundary test cases created?
21. Is there an independent oracle checking **results**, not just step counts?
22. Are formulas verified via small-input exhaustion where feasible?
23. Are seeds, sizes, and benchmark data-generation methods recorded?
24. Are empirical test results distinguished from mathematical proofs?
25. Is the real system's data distribution considered instead of assuming uniform by default?

**Conclusion:** **best case** is the minimum cost, and **worst case** is the maximum cost across inputs of the same size. **Average case** is the expectation over a **stated input distribution**; **expected cost** is the expectation over a specified random source, which may be inputs, algorithmic random choices, or both. Linear search gives intuitive formulas; insertion sort shows best `Θ(n)` yet average/worst `Θ(n²)`; randomized quicksort shows worst `Θ(n²)` still exists while expected is `Θ(n log n)` on distinct keys. Always declare the **cost model, probability assumptions, which bound is proven, data types, and verification method** before applying a complexity label.
