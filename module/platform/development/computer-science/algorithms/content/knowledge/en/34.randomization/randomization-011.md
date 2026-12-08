# Distinguishing Random Input from a Randomized Algorithm

The two phrases **“random input”** and **“randomized algorithm”** can appear side by side in complexity analysis, yet they refer to **two different sources of probability**:

- **Random input:** Data `X` is drawn from a probability distribution `D`. The processing algorithm can be **completely deterministic**: given the same input, it executes the exact same steps.
- **Randomized algorithm:** The input `x` is **held fixed**, while the algorithm itself makes internal random choices `R`: choosing a pivot, sampling, shuffling, picking a hash function, etc. For the same `x` under different `R`, running time or output can vary.

The two situations sometimes yield the **same expectation in a special model**, yet that is a theorem to be proved, **not a reason to equate the two models**. This lesson belongs to the **Randomization** group and uses quicksort as its primary example: first-pivot quicksort on a **uniformly random input permutation**, versus quicksort **choosing pivots randomly inside the algorithm** on a fixed input. All code examples use **Java 17+**.

After this lesson, you will know how to assign random variables properly, write expectations and quantifiers accurately, identify input-distribution assumptions, analyze adversarial inputs, separate empirical testing from mathematical proofs, understand seeds, and avoid confusing “random-looking data” with an algorithm’s randomization guarantees.

## 1. Pinning down the model: data X and choices R

Let:

- `X`: the **input random variable**, taking as its value a concrete dataset `x`.
- `D`: the **distribution of X**, e.g., uniform distribution over all permutations of n distinct keys.
- `R`: the **random coins** or sequence of internal random choices made by the algorithm, e.g., pivot indices.
- `A(x,r)`: an execution of the algorithm on input `x` with choices `r`.
- `T_A(x,r)`: the cost of that execution, such as comparison count.
- `f(x)`: the mathematically right answer.

A deterministic algorithm `A_det` makes no use of R. A randomized algorithm `A_rand` can follow different execution paths on the same `x` when R varies.

### 1.1. Expectation over the input

For a deterministic algorithm with data drawn from distribution D:

```text
E_{X~D}[ T_det(X) ].
```

This is **average-case complexity** relative to the **given distribution D**. For example:

```text
X = a uniformly random permutation of 40 distinct keys
A_det = quicksort always choosing the first element as pivot.
```

Some inputs make `A_det` slow, yet they may be **rare** under D. Replacing D with a different distribution can alter the expectation dramatically. **There is no single “average input”** until D is defined.

### 1.2. Expectation over the algorithm’s coins

For a given fixed input `x` and an algorithm that picks pivots randomly itself:

```text
E_R[ T_rand(x,R) ].
```

This is the **expected runtime of a randomized algorithm on a fixed input**. If we prove:

```text
For EVERY valid fixed x with n distinct keys:
    E_R[T_rand(x,R)] <= c*n*log(n)
```

then the guarantee holds even when `x` is ascending, descending, or a nasty permutation deliberately supplied by an adversary, provided **choices R still follow the proved model**.

### 1.3. What if both X and R are random?

When a system actually receives data `X~D` and the algorithm also uses R independent of X, we have:

```text
E_X E_R[T_rand(X,R)].
```

By the law of iterated expectations, this is the overall expected cost across both randomness sources. However:

```text
E_X E_R[T_rand(X,R)] = O(n log n)
```

**does not automatically imply** a guarantee for **every specific x**. It might only be good on average because D rarely generates hard inputs. To guarantee per-input behavior, one must prove `E_R[T_rand(x,R)]` separately for **every x**.

### 1.4. Table of three easily confused statements

| Statement | Proper notation | What is guaranteed |
| --- | --- | --- |
| Deterministic algorithm is fast on random data | `E_{X~D}[T_det(X)]` | Average under **distribution D** |
| Randomized algorithm is fast on any input | `forall x: E_R[T_rand(x,R)] <= g(n)` | Average over **R for each x** |
| System receives random input and runs randomized algorithm | `E_X E_R[T_rand(X,R)]` | Average over **both X and R** |

Swapping `E_X E_R` is usually permitted when variables and costs satisfy integrability/expectation conditions, yet even after computing overall expectation, the **quantifier “for every x” does not appear automatically**.

## 2. Deterministic algorithm on random input

A **deterministic** algorithm always processes the same input with the exact same steps. If run many times on **different** data produced by a data generator, observed runtimes can still vary.

For instance, **first-pivot quicksort**:

```text
partition(A[l..r]):
    pivot = A[l]
    partition elements smaller/greater than pivot
    quicksort both sides
```

There is no `Random`, `nextInt`, seed, coin flip, or sampling inside this algorithm. Yet if the input is a random permutation, **the rank of the first element can be random** under model D.

### 2.1. Ascending input is a bad case

For `n` distinct keys:

```text
A = [0,1,2,...,n-1]
```

Choosing the first element as pivot makes the pivot always the smallest element in the unprocessed range; partitioning creates one empty side and another side with `n−1` elements.

Number of pivot comparisons:

```text
C(n) = (n-1) + C(n-1)
C(1) = 0

C(n) = n(n-1)/2 = Theta(n^2).
```

With `n=40`:

```text
C(40) = 40*39/2 = 780.
```

**There is zero probability in this calculation**: the input is fixed, the algorithm is deterministic, and cost is guaranteed to be 780 for this exact implementation and counter.

### 2.2. Input as a uniformly random permutation

Now **change the input model** without changing a line of quicksort:

```text
X ~ Uniform(all n! permutations of n distinct keys)
A_det uses first pivot, without any internal random draws.
```

At each step, the pivot takes varying ranks due to the input’s ordering distribution. First-pivot quicksort in this model has expected comparison count:

```text
E_X[C_det(X)] = 2(n+1)H_n - 4n
```

where:

```text
H_n = 1 + 1/2 + 1/3 + ... + 1/n.
```

Since `H_n=Theta(log n)`, the expectation is **Theta(n log n)**.

However, that **holds only for the stated distribution D**: uniformly random permutations of distinct keys. If D always emits an ascending array, expectation reverts to `n(n−1)/2`.

### 2.3. “Messy-looking data” is not a proof of uniformity

Data from an external source may look unsorted yet fail to be a **uniform permutation**. Data can be biased, contain many duplicate keys, be nearly sorted, or carry hidden correlations.

A sample benchmark across a few “random-looking” inputs does not let you claim `E_X[T(X)] = O(n log n)` for arbitrary distributions D. You must know D or state clearly that it is only an **empirical result on a sample set**.

## 3. Algorithm using randomness internally on a fixed input

Keep:

```text
x = [0,1,2,...,39].
```

Now change the pivot rule:

```text
partition(A[l..r]):
    i = uniformly random index in [l,r]
    swap(A[l],A[i])
    pivot = A[l]
    two-way partition
    recursive quicksort
```

The algorithm **draws a random choice internally** for each subarray. Users can send a fixed input x, while pivots are redrawn according to R.

### 3.1. Expectation per fixed x

For any x consisting of **n distinct keys**, each pivot rank in a subarray appears with uniform probability. Then:

```text
For every fixed x with n distinct keys:
    E_R[C_rand(x,R)]
      = 2(n+1)H_n - 4n
      = Theta(n log n).
```

This is a **stronger guarantee over input scope** than the average-case of first-pivot quicksort on a single distribution D. It covers fixed ascending and descending inputs alike.

### 3.2. Worst-case can still be large

Random pivot selection does not delete bad choice sequences: one can still repeatedly draw the smallest or largest element in the active segment, driving cost to `Theta(n^2)`.

```text
E_R[T(x,R)] = O(n log n)
```

**is not** equivalent to:

```text
for every R, T(x,R) = O(n log n).
```

The former is an **average over R**, whereas the latter is a **worst-case over all tapes R**. They are two different guarantees.

### 3.3. Randomization does not mean error probability

Randomized quicksort still obeys the partition invariant: upon normal termination, the result is the sorted array. Unlucky pivots increase cost rather than creating wrong answers. Under the mathematical algorithm model and a bug-free implementation:

```text
Pr_R[output incorrect | fixed x] = 0.
```

This is a **Las Vegas** example (correct output, varying cost). Monte Carlo, by contrast, can have a wrong-output probability, such as an equality check via random fingerprinting risking collisions. **Error probability** is a different event from **probability of running slowly**, and different from both runtime expectations in this lesson.

## 4. When do the two models produce the same result?

For **first-pivot** quicksort on a **uniformly random permutation** of n distinct keys, and quicksort **picking pivots uniformly at random** on **any fixed ordering** of those same keys, both models produce the exact same **pivot rank distribution at every step**.

Here is the mechanism behind the equivalence:

- In the **random X** model, the first pivot of a subarray has uniform rank because the relative order of keys in the subarray is random under the uniform permutation assumption.
- In the **random R** model, the pivot is chosen via a uniform index in the subarray, so pivot rank is likewise uniform even though initial input order is fixed.
- Both ways of generating pivot ranks lead to the exact same **distribution of comparison counts** in standard distinct-key quicksort analysis.

Hence both satisfy:

```text
2(n+1)H_n - 4n.
```

**Never invert the conclusion:** “in the quicksort example both yield the same expectation” **does not** mean **every algorithm** on random input is equivalent to a randomized algorithm on arbitrary input. The input model D, how the algorithm consumes R, and quantifier order still differ.

### 4.1. Proof of expectation via key pairs

Order the n distinct keys by rank `1,...,n`. Let `I_ij` be the indicator variable for whether keys of ranks i<j are compared in standard quicksort.

They are compared if and only if the first pivot chosen within the **rank group i through j** is one of the two endpoints. In both random models above, every rank in that group has an equal chance of being picked first, so:

```text
Pr[I_ij = 1] = 2/(j-i+1).
```

Total comparisons:

```text
C = SUM_{1<=i<j<=n} I_ij.
```

Using **linearity of expectation**, which does not require the `I_ij` to be independent:

```text
E[C]
  = SUM_{1<=i<j<=n} E[I_ij]
  = SUM_{1<=i<j<=n} 2/(j-i+1)
  = 2(n+1)H_n - 4n.
```

The `Theta(n log n)` bound follows from `H_n=Theta(log n)`. This theorem assumes **distinct keys** and comparison counts of the pivot-partitioning quicksort scheme implemented in the program. With many equal keys, a two-way partition variant can degrade; **three-way partitioning `<,=,>`** or re-analysis is needed.

## 5. An example of flawed reasoning and how to fix it

**Flawed reasoning:**

> “First-pivot quicksort runs in O(n log n) on random input, so it will run in expected O(n log n) on whatever data users pass in.”

Missing the core assumption: **does user input follow a uniform permutation distribution?** If users pass an ascending array, the cost is `Theta(n²)`.

**Valid statement 1:**

> “If input X is drawn uniformly from all permutations of n distinct keys, first-pivot quicksort has `E_X[T_det(X)]=Theta(n log n)`.”

**Valid statement 2:**

> “For every fixed input x of n distinct keys, quicksort choosing pivots uniformly at random within each subarray has `E_R[T_rand(x,R)]=Theta(n log n)`.”

The second statement still depends on **R genuinely being drawn per the assumed distribution**, rather than being guessed/controlled by an adversary prior to fixing input.

## 6. Who controls randomness, and when?

Randomness can come from:

| Source | Chosen by | Example | Which expectation? |
| --- | --- | --- | --- |
| Input distribution X | Problem / data environment | Data genuinely drawn uniformly over n! permutations | `E_X[T_det(X)]` |
| Random coins R | Algorithm itself | Pivot via `rng.nextInt(...)` | `E_R[T_rand(x,R)]` |
| Test generator | External test harness | Generating arrays and calling deterministic sort | Measuring **empirically** on sample X |
| Pre-processing shuffle step | A pipeline component | Shuffling before calling sort | Count randomness of the **whole pipeline**, not sort alone |
| Both X and R | Two sources in the same system | Random input and random pivot | `E_X E_R[T_rand(X,R)]` |

### 6.1. Shuffling before calling a function: a common source of confusion

If original data x is fixed, yet the program itself runs **Fisher–Yates shuffle** before calling first-pivot quicksort, then the sort step after shuffling remains **deterministic**. However, the **pipeline of shuffle + sort** is a **randomized algorithm on fixed x**, because the shuffle uses R.

Separate the levels:

```text
pipeline(x):
    y = randomShuffle(x)  // uses R
    deterministicSort(y)  // uses no R itself
```

When analyzing the pipeline, you must **include the O(n) cost of shuffling** and prove Fisher–Yates produces a uniform permutation distribution under uniform draws. Do not push the randomness onto “random input” and then forget preprocessing cost or who controls the shuffle.

### 6.2. A random test suite does not turn code into a randomized algorithm

Example:

```java
int[] data = generateRandomPermutation();
deterministicSort(data);
```

The generator lives only in the **harness**. If a user calls `deterministicSort(sortedArray)` directly, the function cannot magically pick random pivots. **Random test inputs** describe how testing is done, not an API guarantee.

### 6.3. Fixed seeds and reproducibility

In Java, a PRNG can be created with:

```java
new SplittableRandom(20261110L)
```

With the same seed and same call sequence, experimental outputs are reproducible. This is a **property aiding debugging/QA**, not turning empirical averages over pseudorandom draws into a mathematical proof. Mathematically, randomness resides in the seed distribution and intended random coins; once a seed is fixed, **any single concrete run** is deterministic.

**Adversarial note:** If an adversary sees the seed or all random choices **before choosing x**, they can pick an input depending on R. Proving `forall x fixed before R: E_R[T(x,R)]<=g(n)` does not automatically guarantee the same bound for `x=x(R)` constructed after observing R. Adversarial models and input/randomness timing must be stated explicitly. `SplittableRandom` is not designed to resist cryptographic prediction.

## 7. Changing the input distribution changes average-case

Take first-pivot quicksort `A_det` and n=40:

**Distribution D1:** Always picks array `[0,1,...,39]`.

```text
Pr_D1[X=sorted] = 1.
E_{X~D1}[C_det(X)] = 780.
```

**Distribution D2:** Picks uniformly over 40! permutations.

```text
E_{X~D2}[C_det(X)]
  = 2*41*H_40 - 160
  ≈ 190.841.
```

Both expectations are true because **D1 and D2 differ**. There is no contradiction. Sorted input is ultra-rare under D2 (probability `1/40!`) yet certain under D1.

The **random-pivot algorithm**, holding the sorted input fixed, has:

```text
E_R[C_rand(sorted,R)] ≈ 190.841.
```

This is the core idea of **insulating the analysis from input shape** via internal pivot selection (on distinct keys). However, inputs with many equal keys can still cause **two-way** partitioning to hit `Theta(n²)` regardless of pivots; random pivots do not automatically fix every partitioning design.

## 8. Testing and proving: neither replaces the other

We can run quicksort 5,000 times on shuffled inputs and take the mean, then run 5,000 times with random pivots on sorted input and take the mean. Both numbers can lie close to theoretical expectation.

Yet we must separate:

1. **Mathematical proof:** Uses uniform pivot rank distribution and linearity of expectation to derive `2(n+1)H_n−4n`.
2. **Testing / benchmarking:** Runs multiple seeds to catch programming bugs, compare stdout, track sample means, and test boundary cases.
3. **Reliability of the random source:** PRNGs produce seed-deterministic values, whereas theoretical analysis usually assumes ideal uniform independent choices.
4. **Measured cost:** Counting comparisons differs from measuring wall-clock time; wall-clock time also depends on JVM, GC, memory, OS, and hardware.

You cannot prove `E[T]=190.841` from an empirical result `mean=190.864`. Conversely, a valid mathematical formula does not guarantee the Java code is bug-free; that is why the program includes tests too.

## 9. Adversarial inputs: is x chosen before or after R?

### 9.1. Adversary fixes input before the algorithm draws R

Standard model of a randomized algorithm:

```text
Adversary chooses fixed x.
Algorithm privately samples R.
Algorithm runs on (x,R).
```

If we prove `forall x, E_R[T(x,R)]<=g(n)`, an adversary can pick a terrible input for the deterministic algorithm, yet cannot defeat the expected guarantee when R is drawn afterward and independently of x.

### 9.2. Adversary sees R before choosing input

If:

```text
Algorithm's random seed/pivot choices are revealed.
Adversary chooses x based on R.
```

then R and x are **no longer independent**. Analysis for a fixed x may no longer apply. For instance, if pivot order is predictable, an adversary can deliberately craft a key ordering making pivots repeatedly maximally skewed.

Never claim a randomized algorithm is “unbeatable” without describing the adversarial model, privacy of randomness, and timing of input selection.

### 9.3. Real-world inputs differing from assumed distributions

Real applications encounter data changing over time, generated by user behavior, containing many duplicate keys, or intentionally crafted to break partitioning. Saying “quicksort is fast on normal data” is an empirical observation, **not a defined expected bound** without a model D.

If you do not want to assume D, design with **randomized pivots** or use a **worst-case O(n log n)** algorithm like heapsort; for duplicate-heavy data, prefer three-way partitioning when appropriate.

## 10. Java 17+ demonstrating two distinct experiments

File: **RandomInputVsRandomAlgorithmDemo.java**.

The program uses **the exact same two-way partition** for a fair comparison:

- `deterministicSort(a)`: always chooses the **start of the segment** as pivot; takes no `Random`.
- `randomizedSort(a,rng)`: draws a pivot index internally at each partition.
- `shuffle(a,rng)`: Fisher–Yates used **solely to generate inputs for the first experiment**, outside `deterministicSort`.
- `ascending(n)`: generates a **fixed ascending** input.
- `Stats`: records mean, min, and max comparisons across trials.
- `enumerate`: iterates **all 7! = 5040 input permutations**, calling the **deterministic algorithm** on each, checking correctness and comparing exact empirical mean against the formula.
- An **all-equal-keys** case showing the two-way partition’s weakness unfixed by random pivots.

**Important boundary:** The code never uses `Arrays.sort` inside the algorithms; it uses expected arrays only to check correctness. Comparisons are counted **every time an element is compared against the pivot** in the partition loop, excluding harness overhead.

```java
import java.util.*;

public class RandomInputVsRandomAlgorithmDemo {
    static void swap(int[] a, int i, int j) {
        int t = a[i]; a[i] = a[j]; a[j] = t;
    }

    static int[] ascending(int n) {
        int[] a = new int[n];
        for (int i = 0; i < n; i++) a[i] = i;
        return a;
    }

    // Same partition algorithm for both variants.
    // rng == null means deterministic first-pivot quicksort.
    // rng != null means a random pivot for every recursive subarray.
    static long quicksort(
            int[] a, int left, int right, SplittableRandom rng) {
        if (left >= right) return 0L;
        int pivotIndex = (rng == null) ? left
                : left + rng.nextInt(right - left + 1);
        swap(a, left, pivotIndex);
        int pivot = a[left];
        int split = left;

        long comparisons = 0;
        for (int j = left + 1; j <= right; j++) {
            comparisons++;
            if (a[j] < pivot) {
                split++;
                swap(a, split, j);
            }
        }
        swap(a, left, split);
        return comparisons
                + quicksort(a, left, split - 1, rng)
                + quicksort(a, split + 1, right, rng);
    }

    static long deterministicSort(int[] a) {
        Objects.requireNonNull(a);
        return quicksort(a, 0, a.length - 1, null);
    }

    static long randomizedSort(int[] a, SplittableRandom rng) {
        Objects.requireNonNull(a);
        Objects.requireNonNull(rng);
        return quicksort(a, 0, a.length - 1, rng);
    }

    // This is an INPUT GENERATOR, not part of deterministicSort.
    static void shuffle(int[] a, SplittableRandom rng) {
        for (int i = a.length - 1; i > 0; i--) {
            swap(a, i, rng.nextInt(i + 1));
        }
    }

    static double harmonic(int n) {
        double sum = 0;
        for (int i = 1; i <= n; i++) sum += 1.0 / i;
        return sum;
    }

    // Expected number of pivot comparisons for distinct keys
    // with a uniformly random rank pivot on every subproblem.
    static double theoreticalExpectedComparisons(int n) {
        if (n <= 1) return 0.0;
        return 2.0 * (n + 1) * harmonic(n) - 4.0 * n;
    }

    static class Stats {
        long total;
        long count;
        long min = Long.MAX_VALUE;
        long max;

        void add(long comparisons) {
            total += comparisons;
            count++;
            min = Math.min(min, comparisons);
            max = Math.max(max, comparisons);
        }
        double mean() {
            return (double) total / count;
        }
    }

    // Exhaustively enumerate ALL input permutations, with
    // the deterministic algorithm fixed and no internal RNG.
    static void enumerate(
            int[] a, int index, int[] expected, Stats out) {
        if (index == a.length) {
            int[] copy = a.clone();
            long comparisons = deterministicSort(copy);
            if (!Arrays.equals(copy, expected)) {
                throw new AssertionError(
                        "bad deterministic sort");
            }
            out.add(comparisons);
            return;
        }
        for (int i = index; i < a.length; i++) {
            swap(a, index, i);
            enumerate(a, index + 1, expected, out);
            swap(a, index, i);
        }
    }

    public static void main(String[] args) {
        final int n = 40;
        int[] adversarial = ascending(n);
        long worst = deterministicSort(adversarial);
        System.out.println(
                "Fixed sorted input, first pivot: comparisons="
                + worst + ", correct=" + Arrays.equals(
                        adversarial, ascending(n)));

        int[] example = {7, 1, 6, 2, 5, 3, 4};
        int[] detExample = example.clone();
        int[] rndExample = example.clone();
        long detExampleCost = deterministicSort(detExample);
        long rndExampleCost = randomizedSort(
                rndExample, new SplittableRandom(20261110L));
        System.out.println(
                "Same fixed input: deterministic comparisons="
                + detExampleCost
                + ", randomized comparisons=" + rndExampleCost);
        System.out.println(
                "Both outputs: " + Arrays.toString(detExample)
                + " / " + Arrays.toString(rndExample));

        SplittableRandom inputRandom = new SplittableRandom(987654321L);
        SplittableRandom internalRandom = new SplittableRandom(123456789L);
        Stats averageRandomInput = new Stats();
        Stats averageRandomPivot = new Stats();

        // Two DIFFERENT experiments:
        // A: random input X, deterministic algorithm.
        // B: fixed sorted input x, randomized algorithm coins R.
        for (int trial = 0; trial < 5000; trial++) {
            int[] randomInput = ascending(n);
            shuffle(randomInput, inputRandom);
            long costInput = deterministicSort(randomInput);
            if (!Arrays.equals(randomInput, ascending(n))) {
                throw new AssertionError(
                        "bad sort on random input");
            }
            averageRandomInput.add(costInput);

            int[] fixedInput = ascending(n);
            long costPivot = randomizedSort(fixedInput, internalRandom);
            if (!Arrays.equals(fixedInput, ascending(n))) {
                throw new AssertionError(
                        "bad sort on fixed input");
            }
            averageRandomPivot.add(costPivot);
        }

        System.out.printf(Locale.ROOT,
                "Random INPUT, deterministic algorithm: "
                + "mean=%.3f, min=%d, max=%d%n",
                averageRandomInput.mean(),
                averageRandomInput.min, averageRandomInput.max);
        System.out.printf(Locale.ROOT,
                "Fixed INPUT, randomized algorithm: "
                + "mean=%.3f, min=%d, max=%d%n",
                averageRandomPivot.mean(),
                averageRandomPivot.min, averageRandomPivot.max);
        System.out.printf(Locale.ROOT,
                "Distinct-key theoretical E[comparisons] "
                + "for n=40: %.3f%n",
                theoreticalExpectedComparisons(n));

        Stats exhaustive = new Stats();
        enumerate(ascending(7), 0, ascending(7), exhaustive);
        System.out.printf(Locale.ROOT,
                "All 7! input permutations: count=%d, "
                + "exact mean=%.6f, theory=%.6f%n",
                exhaustive.count, exhaustive.mean(),
                theoreticalExpectedComparisons(7));

        int[] repeated = {5, 5, 5, 5, 5};
        long repeatedCost = randomizedSort(
                repeated, new SplittableRandom(8888L));
        System.out.println(
                "All-equal keys, 2-way quicksort: comparisons="
                + repeatedCost + ", correct="
                + Arrays.equals(repeated,
                        new int[] {5, 5, 5, 5, 5}));

        if (worst != (long) n * (n - 1) / 2
                || exhaustive.count != 5040) {
            throw new AssertionError(
                    "expected complexity counters mismatch");
        }
        System.out.println(
                "QA: PASS (5000 trials each, all 5040 permutations)");
    }
}
```

### 10.1. Compile and run commands

Use JDK 17 or later:

```bash
javac RandomInputVsRandomAlgorithmDemo.java
java RandomInputVsRandomAlgorithmDemo
```

**Exact stdout with the seeds in the code:**

```text
Fixed sorted input, first pivot: comparisons=780, correct=true
Same fixed input: deterministic comparisons=15, randomized comparisons=11
Both outputs: [1, 2, 3, 4, 5, 6, 7] / [1, 2, 3, 4, 5, 6, 7]
Random INPUT, deterministic algorithm: mean=190.864, min=151, max=299
Fixed INPUT, randomized algorithm: mean=190.837, min=150, max=304
Distinct-key theoretical E[comparisons] for n=40: 190.841
All 7! input permutations: count=5040, exact mean=13.485714, theory=13.485714
All-equal keys, 2-way quicksort: comparisons=10, correct=true
QA: PASS (5000 trials each, all 5040 permutations)
```

### 10.2. Reading each line under the right model

**Fixed sorted input, first pivot:** Fixed ascending sequence and deterministic algorithm → exact **780 comparisons**, zero sampling.

**Same fixed input:** Same 7-element array, two pivot strategies yield differing comparison counts (15 and 11). Both sort accurately, so **cost difference is not an answer error**.

**Random INPUT, deterministic algorithm:** Each trial creates a **new permutation** via Fisher–Yates in the **harness**, passing it to the **same RNG-free deterministicSort**. Mean of 5,000 trials is **190.864**.

**Fixed INPUT, randomized algorithm:** Each trial starts from the same ascending `[0..39]`, and the algorithm **draws pivots internally**. Mean of 5,000 trials is **190.837**.

**Theoretical E[comparisons]:** The theorem gives about **190.841**, sitting close to both measured means. Slight differences between sample means are normal; they are **not two different mathematical expectations**.

**All 7! input permutations:** For n=7, the program checks **all 5,040 permutations**, comparing the exact average `13.485714` with the formula also giving `13.485714` to 6 decimal places. This is a useful cross-check catching formula/implementation bugs, while the proof for general n still relies on the key-pair argument.

**All-equal keys:** An all-5 array still sorts properly, yet the code’s two-way partition incurs `5*4/2=10` comparisons. As n grows, all-equal inputs produce `Theta(n²)` even with random pivots; the **n log n guarantee stated earlier requires distinct keys**. For duplicates, consider 3-way partitioning.

**QA PASS:** 5,000 trials per model and all 7! permutations ran with zero bugs, and every output array was sorted properly.

## 11. Proving quicksort correctness and the expectation formula

### 11.1. Correctness does not depend on how the pivot is picked

In one partition pass, the algorithm takes the pivot and scans remaining elements; those smaller than the pivot move left, those not smaller move right. The pivot is then placed between the two groups.

Post-partition invariant:

```text
a[left..split-1] < pivot
a[split] == pivot
a[split+1..right] >= pivot.
```

Both branches are smaller than the original range, so by induction on segment length: sorting both branches leaves the entire segment sorted. Picking the pivot from the start or from a random index has **no effect** on the final ordering conclusion.

### 11.2. Worst-case of first-pivot on ascending sequences

For n distinct ascending keys, the first pivot is always minimal; each pass must compare against n−1 remaining elements. Total:

```text
C(n) = SUM_{k=1..n} (k-1)
     = n(n-1)/2
     = Theta(n^2).
```

In the code n=40 gives `C=780`, a **deterministic** value for sorted input.

### 11.3. Expectation with uniform pivot rank

Label keys by rank 1 through n. Two keys of ranks i<j are compared in standard quicksort when the first key chosen as pivot in rank set `[i..j]` is one of the two endpoints; probability:

```text
p_ij = 2/(j-i+1).
```

Let `I_ij` be 1 if the two keys are compared, 0 otherwise. Total comparisons:

```text
C = SUM_{i<j} I_ij.
```

Linearity of expectation:

```text
E[C]
  = SUM_{i<j} E[I_ij]
  = SUM_{i<j} p_ij
  = 2(n+1)H_n - 4n.
```

**Indicator variables need not be independent** to apply linearity of expectation. Uniformity of pivot rank can come from a **uniformly permuted input** when a deterministic algorithm takes the first pivot, or from **R** when the algorithm picks pivots uniformly per subarray on a fixed input. That is where the two models meet **in this problem**.

## 12. Analysis guarantees: write the quantifiers properly

Compare three statements:

**A. Average-case depending on D:**

```text
Given D = uniform permutations:
    E_{X~D}[T_det(X)] = Theta(n log n).
```

**B. Randomized expected per input:**

```text
For every fixed x with n distinct keys:
    E_R[T_rand(x,R)] = Theta(n log n).
```

**C. Worst-case over all random choices:**

```text
For every fixed x and every random tape R:
    T_rand(x,R) <= O(n log n).
```

In standard quicksort, A and B hold under their stated assumptions; C is false because maximally skewed pivot sequences exist.

**A does not imply B:** A deterministic algorithm can perform great under D yet horribly on a specific x outside D’s typical region.

**B does not imply C:** Good expectation still allows some choices of R to be very slow.

**B holds per x; C is a stronger worst-case:** They differ not only in the word “expected” but also in the quantifiers `E_R` and `for every R`.

### 12.1. Runtime tail bounds are a third question

For a nonnegative cost variable `T`, Markov’s inequality gives:

```text
Pr[T >= a] <= E[T]/a, a>0.
```

For instance, if `E[T]=200`, then:

```text
Pr[T >= 2000] <= 0.1.
```

This is an **upper bound**, not an exact exceedance probability. When deadlines matter, study **tail probabilities** or worst-case bounds, rather than treating expectation as a hard limit. Exceeding a deadline remains **distinct from returning a wrong result**.

## 13. Common mistakes

1. Treating a **random input generator** in tests as part of a **deterministic sort** function.
2. Assuming data follows a uniform permutation distribution merely because it “looks random”.
3. Omitting distribution D when stating average-case complexity.
4. Taking an average over input X and converting it directly into an average over random coins R.
5. Writing `E_X[T_det(X)]` yet concluding a guarantee for **every x**.
6. Feeding sorted input to first-pivot quicksort and expecting n log n simply because it is named quicksort.
7. Thinking random pivots completely eliminate the quadratic worst case.
8. Treating a bad pivot as a **wrong-answer** case.
9. Calling pre-shuffled data fed to an RNG-free sort a “self-randomizing sort function”.
10. Treating a pipeline that shuffles before sorting as completely deterministic; the pipeline contains randomness.
11. Forgetting the `O(n)` shuffle cost when analyzing such a pipeline.
12. Repeating tests with the same seed and call sequence and calling them independent trials.
13. Using a fixed seed to prove a runtime distribution rather than to replay test cases.
14. Assuming a standard PRNG is a cryptographic source of randomness.
15. Failing to specify whether an adversary picks x before or after learning R.
16. Applying `forall fixed x` to an x depending on R without re-proving.
17. Omitting the distinct-keys assumption in the standard quicksort formula.
18. Thinking random pivots automatically solve inputs with many duplicate keys.
19. Failing to distinguish two-way from three-way partitioning when analyzing duplicates.
20. Confusing expected O(n log n) complexity with a per-run time bound.
21. Using one fast run to claim the mean runtime of the whole distribution.
22. Using one slow run to refute a valid expected bound.
23. Comparing two slightly different sample means and claiming two different mathematical expectations.
24. Assuming `E_X E_R[T(X,R)]` always implies `forall x E_R[T(x,R)]`.
25. Forgetting to distinguish expected comparison counts from actual wall-clock time.
26. Using `Math.random()` outside a function to build test cases and concluding the function itself is randomized.
27. Failing to verify output stays right when pivots change.
28. Omitting sorted, reversed, empty, single-element, and duplicate cases in tests.
29. Assuming an environment input distribution without supporting data.
30. Claiming an algorithm’s error probability solely from its runtime distribution.
31. Using an exposed seed against adversarial inputs and citing theorems requiring secret R.
32. Ignoring deep-recursion/stack-overflow cost of quicksort on very large data.
33. Assuming linearity of expectation requires independent indicator variables; it does not.
34. Reusing standard quicksort’s expected comparisons formula for every partition variant without checking.
35. Omitting the quantifier “for every fixed input” in randomized algorithm solutions.

## 14. Exercises with answers

**Exercise 1.** Input X is drawn from D, and the processing function uses no randomness. Expectation is over which variable?

**Answer:** `E_{X~D}[T_det(X)]`.

**Exercise 2.** Input x is fixed, while the algorithm picks pivots randomly. Expectation is over which variable?

**Answer:** `E_R[T_rand(x,R)]`.

**Exercise 3.** Both X and R are random and independent; to express the system-wide average, what do you write?

**Answer:** `E_X E_R[T_rand(X,R)]`.

**Exercise 4.** Does “fast on random input” mean fast on every input?

**Answer:** No; the conclusion depends on input distribution D.

**Exercise 5.** How many comparisons does first-pivot quicksort take on n ascending distinct keys?

**Answer:** `n(n−1)/2` under the implementation counting each pivot comparison.

**Exercise 6.** For n=40, what is the comparison count in Exercise 5?

**Answer:** `40*39/2=780`.

**Exercise 7.** What order of expected comparisons does first-pivot quicksort have on uniform permutations?

**Answer:** `Theta(n log n)` for distinct keys.

**Exercise 8.** State the exact expected comparisons formula of standard quicksort with uniform pivot ranks.

**Answer:** `2(n+1)H_n−4n`.

**Exercise 9.** What order of expected comparisons does random-pivot quicksort have on a fixed sorted input?

**Answer:** `Theta(n log n)` if keys are distinct and pivot rank is uniform per subarray.

**Exercise 10.** Does a random pivot eliminate the quadratic worst-case across all random tapes?

**Answer:** No; maximally skewed pivot sequences can still occur.

**Exercise 11.** Does a bad pivot choice make quicksort return an unsorted array?

**Answer:** No, if implemented correctly and terminating normally; it only increases cost.

**Exercise 12.** The random permutation generator lives outside `deterministicSort`. Is the sort function a randomized algorithm?

**Answer:** No; the function itself remains deterministic, even though the harness supplies random data.

**Exercise 13.** A system shuffles input itself before calling `deterministicSort`. Is the full pipeline randomized?

**Answer:** Yes, because the shuffle step draws R; cost analysis must include the shuffle.

**Exercise 14.** If D always emits a sorted n=40 array, what is expected first-pivot comparisons?

**Answer:** 780, because the distribution concentrates on one input.

**Exercise 15.** If D is uniform over n! permutations, what is expected comparisons under D?

**Answer:** `2(n+1)H_n−4n`.

**Exercise 16.** Why do the two quicksort models share the same expectation in this example?

**Answer:** Because pivot rank in every subarray is uniformly distributed in both models under their respective assumptions.

**Exercise 17.** For two keys of ranks i<j, what is the probability they are compared under uniform pivot ranks?

**Answer:** `2/(j−i+1)`.

**Exercise 18.** Do key-pair indicator variables need to be independent to sum their expectations?

**Answer:** No, linearity of expectation applies regardless.

**Exercise 19.** Does sampling random INPUT 5,000 times and getting mean=190.864 prove the exact theoretical value is 190.864?

**Answer:** No; that is a sample mean, while theory for n=40 is around 190.841.

**Exercise 20.** Does sampling random PIVOT 5,000 times on fixed x and getting mean=190.837 prove every run takes fewer than 300 comparisons?

**Answer:** No; max=304 in the sample, and even slower choices of R remain possible.

**Exercise 21.** Why does 7! = 5040 permutations help QA the n=7 example?

**Answer:** The entire permutation domain can be checked and its exact empirical mean compared to the formula for n=7.

**Exercise 22.** What cost order can two-way quicksort reach on n equal keys?

**Answer:** `Theta(n²)`, even with random pivots, since balanced splits fail when equal keys all go to one side.

**Exercise 23.** How do you improve partitioning when many duplicate keys exist?

**Answer:** Use three-way partitioning `<pivot`, `=pivot`, `>pivot`, or another algorithm with suitable guarantees.

**Exercise 24.** Does a fixed seed help reproduce bugs?

**Answer:** Yes, given the same seed and PRNG call sequence.

**Exercise 25.** Does a fixed seed prove probabilistic independence of choices?

**Answer:** No; it generates a deterministic pseudorandom sequence and only aids reproducible testing.

**Exercise 26.** If an adversary observes R and then picks x depending on R, can you directly apply the fixed-x theorem?

**Answer:** No; you must re-analyze the adversarial/choice-order model.

**Exercise 27.** If `E[T]=200`, what upper bound does Markov give for `Pr[T>=2000]`?

**Answer:** `<=0.1` because T is nonnegative.

**Exercise 28.** Is Markov’s bound above an exact exceedance probability or a bound?

**Answer:** Only an upper bound, possibly loose.

**Exercise 29.** If sort results are accurate yet occasionally slow, is wrong-answer probability equal to slow-run probability?

**Answer:** No; those are two distinct events. For correct quicksort, error probability is 0.

**Exercise 30.** State how to present both models concisely in a report.

**Answer:** For average-case write `X~D` and `E_X[T_det(X)]`; for randomized runtime write `for every fixed x` and `E_R[T_rand(x,R)]`, with randomness assumptions on R.

## 15. Checklist before using probability analysis

- [ ] Have you identified whether the random variable is **input X**, **algorithm’s R**, or both?
- [ ] If X is random, have you stated distribution D and its plausibility?
- [ ] If R is random, is input x fixed before drawing R?
- [ ] Have you distinguished `E_X` and `E_R` in formulas?
- [ ] Do claims use the right quantifier: **average under D** vs. **every fixed x**?
- [ ] If preprocessing shuffles, have you counted its cost and permutation distribution?
- [ ] If using quicksort, are keys distinct or can duplicates occur?
- [ ] Have worst-case bounds over x and over R been checked separately from expectations?
- [ ] Have you separated slow-run probability from wrong-output probability?
- [ ] Have you verified correctness independent of pivot choices?
- [ ] Are fixed seeds used solely for experiment replay, not as proofs?
- [ ] Do benchmarks state sample count, size n, generator source, and cost unit?
- [ ] Are sorted, reversed, all-equal, empty, and single-element cases tested?
- [ ] In adversarial settings, is it clear whether the adversary observes random coins?
- [ ] If citing equal expectations across models, have you stated the conditions making them equivalent?

## Conclusion

**Random input** puts probability in the **data X**:

```text
E_{X~D}[T_det(X)].
```

A **randomized algorithm** puts probability in the **algorithm’s own choices R** while **x is fixed**:

```text
E_R[T_rand(x,R)].
```

They can yield the exact same `2(n+1)H_n−4n` formula in two quicksort variants with distinct keys, yet their **scopes of guarantee differ**: the deterministic algorithm needs an **input distribution assumption**, whereas random pivots provide an expected bound on **every fixed input** under a suitable random-coin model.

Always specify **who generates the randomness**, **whether randomness occurs before or after the input is chosen**, and **which variable expectations are taken over**. Those three questions prevent confusing average-case with randomized expected-case, conflating slow runs with wrong answers, and help write verifiable randomized algorithm analyses.
