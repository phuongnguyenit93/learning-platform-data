# Sources of Randomness and Their Role in Algorithm Design

**Randomization** is the practice of allowing an algorithm to make non-fixed choices — for example, choosing a pivot, shuffling input, sampling from a data stream, choosing a point to check an identity, or choosing a hash function. When designed properly, these choices can improve **expected performance**, reduce dependence on input order, handle unknown-size data, or trade part of certainty for an **analyzed error probability bound**.

However, an algorithm is only trustworthy when you can distinguish: where the **source of randomness** comes from, whether the **sampling distribution** is correct, how the **seed** affects reproducibility, the difference between **unpredictability and statistical quality**, and whether **incorrect results are permitted or not**. There is no universal rule that “adding a few `random` calls makes an algorithm faster/more correct/safer” in every case.

This lesson belongs to the **Randomization** group of Computer Science Algorithms. The content progresses from probability foundations, entropy, and pseudorandom number generators to **Fisher–Yates shuffle**, **reservoir sampling**, **randomized pivot Quicksort**, **probabilistic polynomial identity testing (PIT)**, distinguishing **Las Vegas/Monte Carlo**, testing and experimental reproducibility, and choosing randomness APIs in **Java 17**. The program runs standalone, has deterministic sample outputs with `Random(2026L)`, and cross-checks using exhaustive enumeration.

**Scope:** This is a lesson on the role of randomness in **algorithm design**, not a guide to writing your own cryptographic generator, does not guarantee `java.util.Random` resists an adversary, and does not treat a few “random-looking” runs as a proof of distribution.

## 1. True randomness, pseudorandomness, and entropy

A **physical random source** (*physical/true random source*, TRNG) harvests noise from phenomena that are not fully deterministic upon observation: thermal noise, electronic noise, hardware number generators, or the operating system’s entropy source. Raw data can still be **biased in distribution**, time-dependent, or subject to hardware faults; “from hardware” does not automatically certify a uniform and secure bit sequence.

A **pseudorandom number generator** (PRNG) starts from a **state/seed** and uses a deterministic rule to generate a sequence of numbers:

\[
S_{t+1}=F(S_t),\qquad R_t=G(S_t).
\]

With the **same algorithm, seed, and call sequence**, a deterministic PRNG typically produces the **same sequence**. This is very useful for debugging, benchmarking, and reproducing bugs. However, a chaotic-looking sequence is **not synonymous** with unpredictable.

A **CSPRNG** (*cryptographically secure PRNG*) is designed so that its output is **computationally hard to predict** when properly initialized/maintained with appropriate entropy. A CSPRNG can expand a finite amount of entropy into many pseudorandom bytes; it does not need to emit “new physical random numbers” for every byte.

**Entropy** is the amount of uncertainty about a variable/source under a probability model. If a bit is always 0, it has zero entropy even across millions of bits. If a variable is chosen uniformly among M possibilities, its Shannon entropy is `log₂ M` bits; in security, one may also need to consider **min-entropy** to evaluate the chance of guessing the most likely value.

For example: choosing one day out of 365 using the system clock **does not automatically provide 128 bits of secrecy** just because you store the seed in a 64-bit `long` variable. The number of seed storage bits, true entropy, and unpredictability are **three different concepts**.

### Three criteria often conflated

| Property | Right question | Example |
| --- | --- | --- |
| Distribution | Do choices have the exact required probabilities? | Each pivot index is chosen with probability 1/n |
| Independence under the model | Do subsequent rounds continue to satisfy the assumptions needed for the proof? | k fresh Miller–Rabin bases rather than repeating the same base |
| Unpredictability | Can an observer of the output predict the next outcome or the seed? | Authentication tokens need a CSPRNG, not Random with a guessable seed |

A PRNG may have a **useful statistical distribution** for simulation/quicksort yet **not be cryptographically secure**. Conversely, a byte stream produced by a CSPRNG still requires **proper range sampling** if you want to choose an integer uniformly in 0..n−1.

## 2. Model of a randomized algorithm

A randomized algorithm can be viewed as:

\[
A(x;R),
\]

where `x` is the input and `R` is the sequence of random choices. For the same `x` and `R`, execution remains deterministic.

When analyzing, one must distinguish:

1. **Fixed input, random bits R:** running time/output is a random variable. This is the common model when talking about the expected time of randomized Quicksort.
2. **Input also drawn from a distribution:** average-case over the input distribution. This is **different** from expected time due to the algorithm actively randomizing.
3. **Adversary chooses the input** before or while observing choices: guarantees can change; a predictable source can be exploited.

For example, quicksort **with a fixed pivot choice** can hit the worst case on already-sorted input. Quicksort **choosing a pivot uniformly in the current subarray** typically has `O(n\log n)` **expected time over internal choices**, for **a fixed input**. Yet adversarial pivot sequences causing `O(n^2)` still exist.

**No promise that “random means always fast”:** randomization changes the **distribution of execution paths**, rather than eliminating all slow cases.

## 3. Uniform sampling and the modulo bias bug

Suppose you need to choose an integer `j\in\{0,1,\ldots,b-1\}` uniformly. A common mistake:

~~~text
j = random.nextInt() % b
~~~

In Java, `nextInt()` can be negative and the remainder `%` can be negative. Even if you fix the sign with `Math.abs`, you can still hit `Integer.MIN_VALUE` and **skew probabilities** if the input domain size is not divisible by b.

### Small example showing the bias

Suppose x is chosen **uniformly** in `\{0,1,2,3,4,5,6,7\}` and then you take `x%6`:

~~~text
x:     0 1 2 3 4 5 6 7
x%6:   0 1 2 3 4 5 0 1
~~~

Outcomes 0 and 1 appear **2/8** each; 2,3,4,5 appear **1/8** each. Thus `%6` **does not produce a uniform distribution on 6 numbers** from a uniform 8-element domain.

### The right way: bounded generation with rejection

In Java 17, to choose an index uniformly:

~~~text
rng.nextInt(bound)      // 0 <= j < bound, bound > 0
~~~

`Random.nextInt(int bound)` uses an appropriate mechanism to avoid modulo bias (including rejection when needed) according to the pseudorandom source specification. `SecureRandom` has a corresponding bounded API. For larger ranges or BigInteger objects, one can draw a value in a power-of-two range and **reject** if it falls outside the target interval (*rejection sampling*).

**Condition:** proofs that “each branch has equal probability” assume the source of choices is drawn **uniformly and under the appropriate independence model**. A practical seeded PRNG is deterministic and periodic; its purpose is to efficiently simulate those choices, not to create an infinite mathematical entropy source.

## 4. Seeds and reproducibility

A **seed** is the initial state value of a PRNG. In Java:

~~~text
new Random(2026L)
~~~

Produces a repeatable sequence according to the `java.util.Random` specification given the same seed and call order. Using the same seed is beneficial for:
- Reproducing a quicksort or sampling bug.
- Comparing two versions of an algorithm with the same sequence of choices.
- Creating examples with stable expected output in learning materials.
- Regression testing.

However, **call order** is part of the outcome: if one version makes one extra `nextInt` call, all subsequent choices can change. Sharing **one Random object across multiple threads** also makes the call schedule non-reproducible due to interleaving. For parallel simulations, you should clearly define how streams are partitioned and record the seed/algorithm/partition configuration of each worker.

A good experimental record includes:
- Specific **seed** and PRNG algorithm;
- JDK/library version and input data;
- Number of rounds, sample sizes, constraints;
- How streams are split when running in parallel;
- Success criteria, metrics, machine environment, and outliers.

**Do not use a fixed seed to protect secrets.** If the seed or PRNG rule is guessed, an attacker can predict upcoming values; `java.util.Random` is unsuitable for login tokens, temporary passwords, cryptographic nonces with specific requirements, keys, or salts in systems needing real security.

## 5. Randomness APIs in Java 17

| API / source | Common role | Reproducibility | Use for security? |
| --- | --- | --- | --- |
| `java.util.Random` | Lessons, tests, small simulations, pivot selection | Same seed and call sequence typically reproduce identically | **No** |
| `java.util.SplittableRandom` | Splitting streams in parallel simulations/computation, non-crypto algorithms | Can be seeded; splitting scheme must be managed | **No** |
| `java.util.concurrent.ThreadLocalRandom` | Convenient per-thread randomness, reduces contention | Not designed for user-specified arbitrary seeds | **No** |
| `java.util.random.RandomGenerator` and `RandomGeneratorFactory` | Interface/factory for PRNG algorithms in JDK 17 | Depends on specific algorithm, seed, and call order | Not by default |
| `java.security.SecureRandom` | Generating unpredictable bytes for tokens/secrets when used properly | Do not assume a fixed seed reproduces across providers | **Yes, more appropriate** |
| OS/hardware entropy source | Entropy input for RNG systems | Not designed for replay | Depends on quality/architecture and conditioning |

**Choose the API by goal.** For educational examples and repeatable output, `Random(seed)` is convenient enough. For parallel experiments, `SplittableRandom` or `RandomGenerator` instances with stream splitting can be better than sharing one stateful RNG. For **secret** data, `SecureRandom` is more appropriate; do not roll your own CSPRNG with just a few XORs and bit shifts.

`SecureRandom` is a cryptographic generator backed by the environment’s mechanism/provider; one should not claim every call directly reads “physical random” bits. Do not assume `setSeed` guarantees reproducibility like `Random(seed)` or identical output across JDKs/providers. `SecureRandom.getInstanceStrong()` can also vary by platform; the default `new SecureRandom()` is usually sufficient for random token generation examples, though production environments still need secret management policies.

### Note on tokens

Use `SecureRandom.nextBytes(byte[])` for a byte array generated more securely than a predictable PRNG. Never print real secret tokens to the console/logs just for debugging. The demo at the end generates **16 bytes**, but only prints the **array length**, keeping stdout reproducible without leaking values.

A 16-byte token holds **128 storage bits**, which does not by itself prove every deployed system has exactly 128 bits of min-entropy. Source quality and security context still need evaluation.

## 6. Fisher–Yates: uniform shuffling

**Fisher–Yates shuffle** shuffles n elements in **O(n)** time, using O(1) auxiliary memory if done in-place:

~~~text
for i = n-1 downto 1:
    j = uniformInt(0..i)
    swap(a[i], a[j])
~~~

### Why is this the right shuffle?

At step i, the algorithm uniformly selects one of the i+1 “unfixed” positions to place into a[i]. After locking a[i], the algorithm never touches that position again.

With **n distinct elements** and uniform/independent choices under the model, any specific permutation has probability:

\[
\frac1n\cdot\frac1{n-1}\cdots\frac11=\boxed{\frac1{n!}}.
\]

Each choice sequence `j_{n-1},\ldots,j_1` produces one permutation; conversely, every permutation uniquely determines the corresponding choice sequence.

**Common counterexample:** picking j randomly in `[0,n-1]` for every i and swapping is not standard Fisher–Yates; this approach does not produce all permutations with equal probability in general. Or using `Math.random()*n` and rounding to the nearest integer; boundaries and probabilities are uneven.

### What if there are equal elements?

The `1/n!` theorem applies to **distinctly labeled positions/elements**. When an array has duplicate values, multiple labeled permutations yield **the same displayed value sequence**. This is not a shuffle bug; you must not count value permutations as label permutations and conclude bias.

### Exhaustive test for n=4

With four elements 0,1,2,3, there are `4×3×2×1=24` valid choice sequences. Simulating **all choices** (without relying on a PRNG) yields **24 distinct permutations**, each appearing exactly once. This is a structural check of the Fisher–Yates algorithm, not a statistical test of `Random`.

## 7. Reservoir sampling: choosing k elements from a stream of unknown n

For a data stream traversed in **a single pass**, whose length n may be unknown in advance, **reservoir sampling** maintains exactly k sampled elements using only **O(k)** memory:

~~~text
reservoir = first k elements
for i = k .. n-1:           // i is 0-based index
    j = uniformInt(0..i)
    if j < k:
        reservoir[j] = item[i]
~~~

Condition to specify: `0≤k≤n` once the stream ends. If n<k, k distinct elements cannot be returned; an API may return fewer than k or **throw an error**. The code in this lesson chooses to **throw an error if k>n** for a clear contract.

**If k=0**, the result is an empty array; no random draws are needed.

### Why does each element have probability k/n?

- After receiving the first k elements, each initial element is in the reservoir with probability 1.
- When the `(i+1)`-th element (0-based index i≥k) arrives, we pick j uniformly in [0,i]. It enters the reservoir when j<k, probability `k/(i+1)`.
- An existing element currently held is replaced only if its exact slot j is picked: survival probability through this round is `1−1/(i+1)=i/(i+1)`.
- An element that entered at time t has final survival probability equal to the product of survival probabilities, yielding `k/n`.
- In fact, the algorithm even produces **a uniform k-element subset among all \(\binom nk\) subsets**, under the model of uniform independent choices.

### Exhaustive verification for n=5, k=2

Initialize reservoir as [0,1]. Consider all choices when reading the three elements at indices 2,3,4:
- round i=2 has 3 choices;
- i=3 has 4 choices;
- i=4 has 5 choices.

There are `3×4×5=60` total choice paths. When sorting the two indices in each reservoir to represent an unordered subset, exactly \(\binom52=10\) subsets appear, each with **6 paths**, meaning probability `6/60=1/10`. This is a distribution correctness test on a small case, not a substitute for an inductive proof for arbitrary n,k.

**Do not confuse with “pick a number in [0,n) k times”**: that approach can pick duplicates, and deduplicating via retries requires additional analysis of cost/fairness.

## 8. Randomized Quicksort: randomizing time, not correctness

Quicksort partitions around a pivot and recurses on the subarrays. If the pivot is always chosen as the first/last element, certain input structures can repeatedly cause `0` and `n−1` partitions, leading to `O(n^2)`.

**Randomized Quicksort** draws the pivot **uniformly** from positions in the current subarray. For a fixed input, the expected number of comparisons under the random-pivot model is **O(n log n)**; the `O(n²)` worst case can still occur, though with small probability for many input configurations.

This lesson uses **3-way partition (Dutch national flag)** to handle duplicate keys:
- `a[lo..lt−1]<pivot`;
- `a[lt..i−1]=pivot`;
- `a[i..gt]` unprocessed;
- `a[gt+1..hi]>pivot`.

Each step places an element into the appropriate region. When the loop ends, **the =pivot region does not need recursion**, reducing the penalty when many elements are equal.

### What does Las Vegas mean here?

When the partition/sort code is correct, **regardless of which pivot is drawn, the result is always the sorted array**. Randomness only changes the **time/partitioning path**. This is the essence of a **Las Vegas** algorithm: correctness does not depend on luck, while runtime can vary.

If the seed is guessed by an adversary, they can craft/choose inputs to trigger worse pivot paths in a real system; `java.util.Random` does not protect the pivot schedule against an attacker. If security or stability on adversarial inputs is a primary concern, consider algorithms with controlled worst-case behavior such as introsort or an appropriate deterministic strategy, rather than relying solely on a predictable PRNG.

### Sample output

Input:

~~~text
[9,1,4,1,5,9,2,6,5,3,5]
~~~

After randomized 3-way Quicksort, for any **valid** pivot sequence:

~~~text
[1,1,2,3,4,5,5,5,6,9,9]
~~~

Because the sort result is **deterministic**, you do not need to know the seed to determine stdout. The seed only helps replay the execution path for debugging.

## 9. Monte Carlo and Las Vegas: difference in guarantees

Randomized algorithms are commonly categorized by their guarantees:

| Type | Can result be wrong? | Is runtime random? | Example |
| --- | --- | --- | --- |
| **Las Vegas** | **No** (if implemented correctly and terminates) | Possibly | Randomized Quicksort |
| **Monte Carlo** | **Yes**, but with bounded error probability | Usually has bounded rounds / runtime | Polynomial identity testing via random evaluation |
| Deterministic | Uses no internal random choices | Independent of RNG | Fixed-choice sort |

Not every randomized algorithm has a “99% accuracy rate”: you must know the **error type, sampling distribution, and mathematical bound**.

For example, for a **one-sided** Monte Carlo algorithm:
- If counter-evidence is found, conclude **with certainty**;
- If no counter-evidence is seen yet, only say **probably**;
- Running multiple independent trials can reduce the miss probability.

For Las Vegas, drawing more samples is not meant to fix wrong results (since the result is always right), but rather to affect **execution cost**, avoid bad partitions, or improve expectation.

## 10. Monte Carlo example: Polynomial Identity Testing (PIT)

Consider two polynomials `A(x)`, `B(x)` with coefficients over the **finite field** \(\mathbb F_{101}\) (arithmetic modulo prime 101). We want to know whether they are equal **as polynomials over the field**.

A random test:
1. Choose `x` **uniformly** from elements `0,1,\ldots,100`.
2. Evaluate A(x) and B(x) modulo 101 using **Horner’s method**.
3. If `A(x)\ne B(x)`, the two polynomials are **definitely different**.
4. If they are equal at x, they may be **the same polynomial** or **two different polynomials taking the same value at x**.

If `D(x)=A(x)-B(x)` is a **nonzero polynomial** of degree d over the field, D has **at most d roots**. Therefore:

\[
\Pr[A(x)=B(x)\mid A\ne B]\le \min(1,d/101).
\]

With k points x chosen independently and uniformly with replacement:

\[
\Pr[\text{falsely miss difference over k rounds}]
\le \left(\min(1,d/101)\right)^k.
\]

**This is a bound over the algorithm’s randomness for a fixed pair of polynomials**, not a posterior probability that “two polynomials are 99.9% likely to be equal” once they pass the test.

### Concrete example with exact known error probability

Choose:

\[
A(x)=x^2-x=x(x-1),\qquad B(x)=0
\quad\text{in }\mathbb F_{101}.
\]

The two polynomials are **different**, yet `A(x)=B(x)` at exactly **two** points `x=0` and `x=1`. In one uniform draw:
- Probability of **falsely reporting “probably equal”**: `2/101`.
- Probability of **detecting the difference**: `99/101`.

Five independent rounds give the **exact miss probability in this example**:

\[
(2/101)^5\approx 3.04\times10^{-9}.
\]

If you repeat the **same x** five times, you cannot multiply the probability to `(2/101)^5`; checking it only yields **one point of information**.

### Watch out for the field domain

This PIT verifies **equality modulo 101**, and does not directly prove two integer-coefficient polynomials are equal over `\mathbb Z`.

For example, `A(x)=101`, `B(x)=0` are two **different polynomials over the integers**, yet **both are the zero polynomial** over `\mathbb F_{101}`. To verify integer polynomials exactly, you must use coefficient bounds, multiple moduli, or an appropriate proof.

If d≥101, the bound `d/101` can be ≥1 and becomes useless. For example, the nonzero polynomial `x^{101}-x` over `\mathbb F_{101}` evaluates to 0 at **every point x in the field**. Choose a field sufficiently large relative to the degree or add another verification mechanism if a small error probability is required.

### One-sided Monte Carlo

In PIT:
- If an x with `A(x)≠B(x)` is found → **definitely different**.
- If all tested x give equality → only **probably equal**.
- If A and B are truly the same polynomial over the field → **never falsely reports different**.

This is **one-sided error**. The error lies solely in the branch “reporting probably equal despite being different”, not in both directions.

## 11. Randomness in other data structures and algorithms

Beyond the fully implemented examples, randomness plays a role in:

**Randomized hashing:** selecting a random hash function parameter to reduce dependence on key structure. The **universal hashing** property typically guarantees a collision probability bound per pair of keys under an appropriate function-selection distribution; it does not mean every seeded hash function resists an adversary or is a cryptographic hash.

**Treap:** each node has a key in BST order and a randomly drawn priority; independent, suitably distributed priorities yield **expected** O(log n) height, though bad cases exist. Requires policies for duplicate priorities, source, and seed.

**Randomized selection / Quickselect:** choosing a random pivot finds the k-th element in linear expected time under standard models; worst-case can still be `O(n²)`. If a theoretical worst-case O(n) guarantee is needed, median-of-medians can be used instead of relying solely on randomness.

**Miller–Rabin:** each base is a test that can prove compositeness; a composite number can pass some bases. Under a model of **uniform, independent, and appropriate** random bases, the probability a composite passes k rounds decreases with k. A **fixed set of bases certified for a domain** (such as 64-bit) can give a deterministic verdict within that domain; that is a different justification from the probabilistic bound.

**Monte Carlo simulation:** sampling many scenarios of a process to estimate an expectation/probability. Accuracy usually relates to variance, sample count, and independence, not just the seed. Correlated data invalidates standard i.i.d. error formulas.

**Streaming algorithms:** reservoir sampling is useful when n is unknown beforehand and only O(k) memory is available; weighted sampling, sliding windows, or infinite streams require different variants/analysis.

### Important boundaries

“Randomized” is an **algorithm design technique**; “cryptographically secure” is a **level of protection against prediction/attack**; “statistically uniform” is a **distributional property**. The three criteria are related but not equivalent.

## 12. Standalone Java 17 program

The file **RandomnessInAlgorithmsDemo.java** demonstrates:
1. Fisher–Yates with `Random(2026L)`.
2. Reservoir sampling k=3 out of 8 numbers in a single pass.
3. Randomized 3-way Quicksort, always right regardless of pivot.
4. PIT over the field `\mathbb F_{101}`, example `x²−x` against 0.
5. Frequencies of 10,000 draws of `nextInt(4)` as **diagnostic statistics**, not as proof of security or independence testing.
6. Generating a 16-byte token with `SecureRandom` and **printing only the length**, without outputting secret content.
7. Exhaustively enumerating 24 shuffle paths, 60 reservoir paths, 364 quicksort arrays, and 624 nonzero polynomials with coefficients in −2..2 over F101 to cross-check the property “a nonzero polynomial of degree d has at most d roots”.

**How seeds are organized:** each deterministic example creates a fresh `Random(2026L)` instance so that adding an RNG call in one section of code **does not affect** the output of another section. This reduces coupling between demos, and is not a recommendation to set the same seed for all streams in a statistical simulation requiring independence.

~~~java
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Random;

public class RandomnessInAlgorithmsDemo {
    static final long SEED = 2026L;
    static final int FIELD = 101;

    // Fisher-Yates: each step j uniform in [0, i].
    static void shuffle(int[] a, Random rng) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(rng, "rng");
        for (int i = a.length - 1; i > 0; i--) {
            int j = rng.nextInt(i + 1);
            swap(a, i, j);
        }
    }

    static void swap(int[] a, int i, int j) {
        int temp = a[i];
        a[i] = a[j];
        a[j] = temp;
    }

    // Single pass; store only k elements.
    // Reject if k > number of input elements.
    static int[] reservoir(int[] stream, int k, Random rng) {
        Objects.requireNonNull(stream, "stream");
        Objects.requireNonNull(rng, "rng");
        if (k < 0 || k > stream.length)
            throw new IllegalArgumentException(
                    "Require 0 <= k <= stream length");
        if (k == 0) return new int[0];

        int[] result = Arrays.copyOf(stream, k);
        for (int i = k; i < stream.length; i++) {
            int j = rng.nextInt(i + 1);
            if (j < k) result[j] = stream[i];
        }
        return result;
    }

    // 3-way randomized Quicksort: Las Vegas.
    static void quickSort(int[] a, Random rng) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(rng, "rng");
        quickSort3(a, 0, a.length - 1, rng);
    }

    static void quickSort3(
            int[] a, int low, int high, Random rng) {
        if (low >= high) return;
        int pivot = a[low + rng.nextInt(high - low + 1)];

        int lt = low, i = low, gt = high;
        while (i <= gt) {
            if (a[i] < pivot) {
                swap(a, lt, i);
                lt++;
                i++;
            } else if (a[i] > pivot) {
                swap(a, i, gt);
                gt--;
            } else {
                i++;
            }
        }

        quickSort3(a, low, lt - 1, rng);
        quickSort3(a, gt + 1, high, rng);
    }

    // Horner: polynomial evaluation modulo FIELD.
    // Coefficients stored in ascending degree: coeff[0] is the constant term.
    static int evaluate(int[] coeff, int x) {
        long value = 0L;
        for (int i = coeff.length - 1; i >= 0; i--) {
            long c = Math.floorMod(coeff[i], FIELD);
            value = (value * x + c) % FIELD;
        }
        return (int) value;
    }

    // Monte Carlo PIT over F_101.
    // true = probably equal; false = DEFINITELY DIFFERENT
    // as polynomials modulo 101.
    static boolean probablyEqual(
            int[] a, int[] b, int rounds, Random rng) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        Objects.requireNonNull(rng, "rng");
        if (rounds <= 0)
            throw new IllegalArgumentException(
                    "rounds must be positive");

        for (int r = 0; r < rounds; r++) {
            int x = rng.nextInt(FIELD);
            if (evaluate(a, x) != evaluate(b, x))
                return false;
        }
        return true;
    }

    // Count root points: ONLY for use as a small oracle.
    static int countRoots(int[] coeff) {
        int count = 0;
        for (int x = 0; x < FIELD; x++)
            if (evaluate(coeff, x) == 0) count++;
        return count;
    }

    // Polynomial degree over F_101, -1 if zero polynomial.
    static int degreeModField(int[] coeff) {
        for (int i = coeff.length - 1; i >= 0; i--)
            if (Math.floorMod(coeff[i], FIELD) != 0)
                return i;
        return -1;
    }

    static int[] histogram(int count, int bound, Random rng) {
        if (count < 0 || bound <= 0)
            throw new IllegalArgumentException();
        int[] freq = new int[bound];
        for (int i = 0; i < count; i++) {
            freq[rng.nextInt(bound)]++;
        }
        return freq;
    }

    // ----- EXHAUSTIVE ENUMERATION OF FISHER-YATES CHOICES N=4 -----
    static void enumerateShuffle(
            int i, int[] current, Map<String,Integer> seen) {
        if (i == 0) {
            String key = Arrays.toString(current);
            seen.merge(key, 1, Integer::sum);
            return;
        }
        for (int j = 0; j <= i; j++) {
            int[] next = current.clone();
            swap(next, i, j);
            enumerateShuffle(i - 1, next, seen);
        }
    }

    // ----- EXHAUSTIVE RESERVOIR N=5,K=2 -----
    // Initially current={0,1}; index starts from 2.
    static void enumerateReservoir(
            int index, int[] current,
            Map<String,Integer> subsets) {
        if (index == 5) {
            int[] sorted = current.clone();
            Arrays.sort(sorted);
            subsets.merge(
                    Arrays.toString(sorted), 1, Integer::sum);
            return;
        }
        for (int j = 0; j <= index; j++) {
            int[] next = current.clone();
            if (j < 2) next[j] = index;
            enumerateReservoir(index + 1, next, subsets);
        }
    }

    // Test every array of length n over {-1,0,1} and compare with Arrays.sort.
    static int enumerateQuickSort(int[] current, int at) {
        if (at == current.length) {
            int[] actual = current.clone();
            int[] expected = current.clone();
            Arrays.sort(expected);
            quickSort(actual, new Random(SEED));
            if (!Arrays.equals(actual, expected))
                throw new AssertionError(
                        "Quicksort mismatch");
            return 1;
        }
        int checked = 0;
        for (int v = -1; v <= 1; v++) {
            current[at] = v;
            checked += enumerateQuickSort(current, at + 1);
        }
        return checked;
    }

    // Test root bound of every polynomial of degree <= 3
    // with coefficients in {-2,-1,0,1,2}.
    static int verifyPolynomials() {
        int count = 0;
        for (int a0 = -2; a0 <= 2; a0++)
            for (int a1 = -2; a1 <= 2; a1++)
                for (int a2 = -2; a2 <= 2; a2++)
                    for (int a3 = -2; a3 <= 2; a3++) {
                        int[] c = {a0, a1, a2, a3};
                        int degree = degreeModField(c);
                        if (degree < 0) continue;
                        if (countRoots(c) > degree)
                            throw new AssertionError(
                                    "Root bound mismatch");
                        count++;
                    }
        return count;
    }

    record Stats(
            int shufflePaths, int permutations,
            int reservoirPaths, int subsets,
            int pathsPerSubset, int quickInputs,
            int nonzeroPolynomials) {}

    static Stats verify() {
        Map<String,Integer> perms = new HashMap<>();
        enumerateShuffle(3, new int[]{0,1,2,3}, perms);
        int shufflePaths = perms.values()
                .stream().mapToInt(Integer::intValue).sum();
        if (shufflePaths != 24 || perms.size() != 24
                || perms.values().stream().anyMatch(v -> v != 1))
            throw new AssertionError(
                    "Fisher-Yates distribution");

        Map<String,Integer> subsets = new HashMap<>();
        enumerateReservoir(2, new int[]{0,1}, subsets);
        int reservoirPaths = subsets.values()
                .stream().mapToInt(Integer::intValue).sum();
        if (reservoirPaths != 60 || subsets.size() != 10
                || subsets.values().stream().anyMatch(v -> v != 6))
            throw new AssertionError(
                    "Reservoir distribution");

        int quickInputs = 0;
        for (int n = 0; n <= 5; n++)
            quickInputs += enumerateQuickSort(new int[n], 0);
        if (quickInputs != 364)
            throw new AssertionError(
                    "Unexpected Quicksort test count");

        int nonzeroPolynomials = verifyPolynomials();
        if (nonzeroPolynomials != 624)
            throw new AssertionError(
                    "Unexpected polynomial count");

        return new Stats(
                shufflePaths, perms.size(),
                reservoirPaths, subsets.size(), 6,
                quickInputs, nonzeroPolynomials);
    }

    public static void main(String[] args) {
        System.out.println("seed=" + SEED);

        int[] shuffled = {1,2,3,4,5,6,7,8,9,10};
        shuffle(shuffled, new Random(SEED));
        System.out.println("shuffle="
                + Arrays.toString(shuffled));

        int[] sample = reservoir(
                new int[]{10,20,30,40,50,60,70,80},
                3, new Random(SEED));
        System.out.println("reservoir="
                + Arrays.toString(sample));

        int[] toSort = {9,1,4,1,5,9,2,6,5,3,5};
        quickSort(toSort, new Random(SEED));
        System.out.println("quicksort="
                + Arrays.toString(toSort));

        int[] polynomial = {0,-1,1};  // x^2-x
        int[] zero = {0};
        System.out.println("polynomial.rootCount="
                + countRoots(polynomial));
        System.out.println("polynomial.probablyEqual5="
                + probablyEqual(
                    polynomial,zero,5,new Random(SEED)));

        int[] freq = histogram(
                10_000, 4, new Random(SEED));
        System.out.println("histogram4="
                + Arrays.toString(freq));

        // Do not print token value to console/log.
        byte[] token = new byte[16];
        new SecureRandom().nextBytes(token);
        System.out.println("secureTokenBytes=" + token.length);

        Stats stats = verify();
        System.out.println("verified.shufflePaths="
                + stats.shufflePaths());
        System.out.println("verified.uniquePermutations="
                + stats.permutations());
        System.out.println("verified.reservoirPaths="
                + stats.reservoirPaths());
        System.out.println("verified.reservoirSubsets="
                + stats.subsets());
        System.out.println("verified.reservoirPerSubset="
                + stats.pathsPerSubset());
        System.out.println("verified.quicksortInputs="
                + stats.quickInputs());
        System.out.println("verified.polynomials="
                + stats.nonzeroPolynomials());
        System.out.println("verification=PASS");
    }
}
~~~

Save the file as **RandomnessInAlgorithmsDemo.java**, and run with **JDK 17 or later**:

~~~bash
javac RandomnessInAlgorithmsDemo.java
java RandomnessInAlgorithmsDemo
~~~

**Expected output:**

~~~text
seed=2026
shuffle=[1, 9, 2, 3, 6, 4, 8, 7, 5, 10]
reservoir=[50, 60, 40]
quicksort=[1, 1, 2, 3, 4, 5, 5, 5, 6, 9, 9]
polynomial.rootCount=2
polynomial.probablyEqual5=false
histogram4=[2486, 2480, 2548, 2486]
secureTokenBytes=16
verified.shufflePaths=24
verified.uniquePermutations=24
verified.reservoirPaths=60
verified.reservoirSubsets=10
verified.reservoirPerSubset=6
verified.quicksortInputs=364
verified.polynomials=624
verification=PASS
~~~

**Why is stdout reproducible?** Each deterministic output section uses an independent `Random(SEED)` and a fixed call schedule. `Random(2026L)` produces deterministic index choices per Java’s specification. `SecureRandom` generates **different values across runs**, but only `token.length=16` is printed, so stdout contains no secret or unpredictable data.

### Explaining the sample lines

- `shuffle` starts with 10 elements, preserving the value multiset while changing order via Fisher–Yates. **A single concrete permutation does not prove fairness**; the exhaustive n=4 enumeration is what confirms the uniform choice structure.
- `reservoir=[50,60,40]` is three values from the eight input elements; the order in the reservoir reflects **sample slot positions**, not necessarily the stream’s arrival order.
- `quicksort` sorts properly even with duplicate values 1,5,9. The seed affects the **partitioning path**, and must not affect the correctness of the final output.
- `polynomial.rootCount=2` confirms x²−x has exactly two roots over F101: 0 and 1.
- `polynomial.probablyEqual5=false` means at least one x gave different results, so the two polynomials are **definitely different over F101**. Do not translate `false` as “possibly different”.
- `histogram4` is the number of times each value 0..3 was observed out of 10,000 draws. Counts not being strictly equal is **normal**; the expectation for each bucket is 2,500, not a requirement of exactly 2,500. Close counts in a sample are not sufficient to prove a PRNG is cryptographically secure.
- `verified.*` are **test case counts**, not production algorithm round counts, nor a proof of full independence of the RNG source.
- `verification=PASS` only appears if all assertions in the exhaustive verification suite pass.

## 13. Testing: do not confuse the RNG with algorithm logic

### A. Exhaustive Fisher–Yates without using Random

`enumerateShuffle` walks through all valid choices of j without calling a PRNG. For n=4:
- Number of choice paths: 24.
- Number of distinct final permutations: 24.
- Number of paths reaching each permutation: 1.

If the swap code is wrong or j is chosen from the wrong range, this property easily breaks. Yet even when this property holds, a real Fisher–Yates run still needs an appropriate source of choices to achieve a uniform distribution in practice.

### B. Exhaustive reservoir choice paths

For n=5,k=2, `enumerateReservoir` has 60 choice paths. Converting the two final indices to an unordered subset gives 10 subsets, each produced by exactly 6 paths. Result:

\[
P(\text{a specific 2-element subset})=6/60=1/10.
\]

This is an exact test for n=5,k=2, including cases where the sample retains early elements or gets replaced consecutively.

### C. Quicksort compared against Arrays.sort

Generate all arrays of length 0..5 with values from `{-1,0,1}`. Number of arrays:

\[
1+3+9+27+81+243=\boxed{364}.
\]

Run randomized 3-way quicksort with a fixed seed on each array and compare with `Arrays.sort`. This suite covers empty arrays, single-element arrays, all-equal values, already-sorted arrays, reversed arrays, and many duplicates.

This checks **correctness of sort outputs on small samples**, not the O(n log n) expected running time. Expected running time relies on probabilistic pivot analysis.

### D. Polynomial root bound over F101

Consider every four-coefficient vector `[a₀,a₁,a₂,a₃]` with each coefficient in `{-2,-1,0,1,2}`: there are `5^4=625` vectors. Excluding [0,0,0,0] (the zero polynomial) leaves **624 nonzero polynomials** of degree ≤3.

For each polynomial:
- Compute the highest degree with a nonzero coefficient modulo 101.
- Count exactly how many values x in `0..100` make the polynomial 0.
- Verify **the root count does not exceed the degree**.

All 624 polynomials in the test set obey the bound. This is an illustrative check of the finite-field theorem, not a proof of the theorem via just 624 examples.

### E. Using statistics for the right purpose

A frequency table of 10,000 draws is not enough to prove independence, min-entropy, or unpredictability. This lesson tests the **algorithm** via exhaustive branch enumeration and an oracle, rather than treating “looks uniform” as sufficient.

If evaluating RNG quality for scientific simulations, one needs proper test suites, multiple independent seeds, an understanding of the simulated phenomenon, and correlation checks; for security, specialized cryptographic evaluation and trusted entropy sources are required. No short statistical test certifies “truly random” or “unpredictable”.

## 14. Proofs and probability analysis

### Fisher–Yates: 1/n! for every permutation

Assume each j in `0..i` is chosen uniformly and steps have the appropriate independent distribution. To obtain a specific target permutation, the algorithm must choose a specific position at each step. The probability is the product `1/n·1/(n−1)·...·1/2=1/n!`. Invariant: every position from i+1 to n−1 holds its final correct value and will not be touched again.

### Reservoir sampling: probability k/n

For the t-th element (1-indexed), if t≤k, it starts in the reservoir with probability 1; over subsequent rounds it survives with probability `(t/(t+1))·...·((n−1)/n)=t/n` when t=k, and for an element arriving later than k, its acceptance probability upon arrival is `k/t` followed by survival `t/n`, yielding `k/n`. A unified inductive argument on the number of elements seen: after i elements, each k-element subset has probability `1/\binom ik`.

### Quicksort: correctness without probability

The 3-way partition invariant guarantees after the loop: left <pivot, middle =pivot, right >pivot. Recursively sorting the two smaller segments (possibly empty) yields a sorted final array. Any pivot choice preserves these invariants; hence upon termination, the result is **correct**. Probability is needed only to analyze comparison count/recursion depth.

### PIT: error probability bound

A nonzero polynomial D=A−B of degree d over a field of q elements has at most d roots. One uniformly chosen x gives a “miss” probability of at most d/q (for d<q). If rounds choose x independently, the probability of missing across all rounds is at most `(d/q)^k`. For x²−x modulo 101 there are **exactly two roots**, so the single-round probability is **exact** at 2/101; five independent rounds have an exact miss probability of `(2/101)^5`.

**Common error:** using `k` **fixed and public** evaluation points while still citing the bound for independent randomness, or treating equal evaluations at k points as a proof of equality for all coefficients over the field.

## 15. Performance and memory

| Algorithm | Time | Auxiliary memory | Result quality |
| --- | --- | --- | --- |
| `Random.nextInt(bound)` | Typically expected constant time on a PRNG, with bounded mechanism | O(1) | Uniform per API contract under PRNG model |
| Fisher–Yates n elements | O(n) | O(1) if in-place | Uniform permutation if j are uniform/independent |
| Reservoir k of n elements | O(n) | O(k) | Uniform k-subset sample under assumptions |
| Randomized 3-way Quicksort | O(n log n) **expected**, O(n²) worst-case | Stack O(log n) expected, O(n) worst-case | Sorts correctly if implemented properly |
| PIT degree ≤d, k rounds | O(kd) field operations via Horner | O(1) beyond coefficients | One-sided, miss ≤(d/q)^k if d<q |
| Generating L-byte token | O(L) generation/write work depending on implementation | O(L) output array | Requires CSPRNG, not educational PRNG |

For big-integer algorithms, a field or BigInteger operation is not necessarily O(1) in **bit complexity**. The bounds in the table are in terms of element/coefficient operations with the small field 101.

**Randomization does not automatically make an algorithm faster on all inputs.** Reservoir sampling optimizes for the **streaming/memory model**, not to be faster than reading all data when an array of size n is already in memory. Randomized Quicksort improves the expected guarantee, without eliminating the worst case. PIT reduces an equality question to a few evaluations, trading off for a bounded miss probability.

## 16. Safety in adversarial environments

If someone can **choose inputs to slow down the algorithm**, **guess the seed**, or **predict tokens**, distinguish three situations:

- **Algorithm performance:** a public Random seed can produce predictable pivot paths. Mathematical expectation applies when the pivot distribution is valid and not adaptively manipulated after learning the choice schedule. Use worst-case bounded mechanisms when needed.
- **Monte Carlo algorithm against an adversary:** if the PIT evaluation point schedule is public/fixed and known to an adversary beforehand, they can deliberately pick a polynomial that matches at those points. The `(d/q)^k` bound applies to a fixed polynomial independent of the chosen samples; the adversarial model must be specified.
- **Secrets/keys/tokens:** use `SecureRandom` and standard cryptographic APIs; do not use `Random`, time seeds, or a homemade hash formula to generate hard-to-predict data. Do not log secret values; enforce token lifecycle, seed protection, and secret storage requirements.

Do not treat **cryptographic security** as a consequence of a statistical test p-value. A sequence that appears uniformly distributed can still be **completely predictable** if the generator algorithm/seed is exposed.

## 17. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `nextInt()%bound` | Can be negative and suffers modulo bias | `nextInt(bound)` |
| `Math.abs(nextInt())%bound` | `Integer.MIN_VALUE` remains negative, bias remains | Bounded API / rejection |
| Each shuffle round picks j from [0,n) | Not uniform Fisher–Yates | Pick j from [0,i] |
| Different seed in every loop iteration | Hard to reproduce; seeds may collide/lack entropy | One intentionally seeded RNG for experiments |
| Sharing one RNG across threads and expecting identical stdout | Different call schedules | Manage streams/partitions and parallel scheduling |
| Using `Random(2026)` for tokens | Predictable if seed is leaked | `SecureRandom` |
| Thinking `SecureRandom` gets independent physical bits per byte | Confuses CSPRNG with TRNG | Understand entropy, providers, state |
| Repeating the same PIT point k times | Does not reduce miss by `(d/q)^k` | Pick fresh independent samples |
| Calling PIT with a small prime an integer identity check | Two distinct polynomials can match modulo p | State field Fp or use multiple primes/bounds |
| Choosing d≥q and still claiming d/q is small | Useless error bound | Field larger than degree |
| Treating Monte Carlo as always two-sided error | **One-sided** algorithms exist | Analyze specific error branch |
| Treating Las Vegas as always fast | Worst-case can still be large | Distinguish correctness from runtime |
| Two-way Quicksort on many duplicate keys | Can partition poorly | 3-way partition |
| Reservoir re-samples from scratch after each item | Loses O(k) memory/one-pass | Update reservoir in-place |
| k>n yet still returning an array of zeros | Sample lacks k elements | Clear error contract |
| Checking stats on a few thousand samples and claiming RNG is secure | Does not prove unpredictability | Proper source analysis/evaluation |
| Comparing two algorithms with different seeds/call schedules | Noisy benchmarks, hard to debug | Log seed, algorithm, data, test multiple seeds |
| Treating matching results on 1 seed as proof of correctness | Can miss other cases | Oracles, exhaustive tests, invariant proofs |

## 18. Exercises with answers

**Exercise 1.** What property does a PRNG have with the same seed and call sequence?

*Answer:* The generated sequence is reproducible according to the PRNG algorithm; that is not proof that the sequence is unpredictable.

**Exercise 2.** Why does a 64-bit seed not automatically have 64 bits of entropy?

*Answer:* Entropy depends on the distribution and true uncertainty. A seed might be drawn from only a few guessable values even though it is stored in a long.

**Exercise 3.** Draw x uniformly in 0..7, use x%6. Which outcomes are chosen twice as often?

*Answer:* 0 and 1, each appearing twice; values 2..5 appear once.

**Exercise 4.** In Java, to draw a number 0..i uniformly, what should you use?

*Answer:* `rng.nextInt(i+1)` with i≥0 and i+1 fitting in int.

**Exercise 5.** How many positional permutations does Fisher–Yates have for n=4?

*Answer:* `4!=24`. With uniform/independent choices, each permutation has probability 1/24.

**Exercise 6.** Should you choose j from 0..n−1 at every step of Fisher–Yates?

*Answer:* No. At step i, j must be chosen from 0..i so that each unfixed position is selected appropriately.

**Exercise 7.** How much memory does reservoir sampling need for a sample of size k?

*Answer:* O(k), without storing all n elements.

**Exercise 8.** What is the probability a fixed element is retained after reservoir sampling k of n?

*Answer:* k/n when k≤n and choices are uniform under the algorithm’s model.

**Exercise 9.** For n=5,k=2, how many unordered subsets are there?

*Answer:* \(\binom52=10\). In the exhaustive 60-path check in this lesson, each subset appears on 6 paths.

**Exercise 10.** What does reservoir k=0 return?

*Answer:* An empty sample, without drawing any random numbers.

**Exercise 11.** Why is randomized Quicksort an example of Las Vegas?

*Answer:* With correct partition/sort logic, the result is always accurately sorted; pivot choice only affects runtime.

**Exercise 12.** Expected and worst-case complexity of randomized Quicksort?

*Answer:* O(n log n) expected in the standard model, O(n²) worst-case.

**Exercise 13.** What does 3-way partition help with?

*Answer:* Groups elements equal to the pivot into a region requiring no recursion, which is more efficient when there are many duplicate keys.

**Exercise 14.** PIT over F101 for A=x²−x, B=0. Where do the two polynomials differ?

*Answer:* They differ over the field; they only match at x=0 and x=1. A single uniform point has miss probability 2/101.

**Exercise 15.** Five uniformly and independently chosen PIT points give what miss probability in the above example?

*Answer:* `(2/101)^5`, approximately 3.04×10^−9.

**Exercise 16.** If the **same x** is used five times in PIT, can you use the `(2/101)^5` bound?

*Answer:* No. There is only one point of information, not five independent choices.

**Exercise 17.** PIT returns false immediately when a point x with A(x)≠B(x) is found. What is this conclusion?

*Answer:* **Definitely different over the field F101**.

**Exercise 18.** Are integer polynomials A=101 and B=0 different, and what about modulo 101?

*Answer:* Different over `\mathbb Z`; yet equal as polynomials over `\mathbb F_{101}`. Do not confuse domains.

**Exercise 19.** Why is testing by picking random x from F101 not useful for all polynomials of degree ≥101?

*Answer:* The bound d/101≥1 can be useless; a polynomial like `x^{101}-x` is nonzero yet equals 0 at every element of F101.

**Exercise 20.** Does a nearly uniform histogram prove an RNG is a CSPRNG?

*Answer:* No. Unpredictability is a cryptographic property and does not follow from nearly uniform frequencies.

**Exercise 21.** Should `Random(seed)` be replaced with `SecureRandom` in every Quicksort task?

*Answer:* Not by default. For study/debugging, a seeded PRNG is appropriate; for adversarial inputs or unpredictability requirements, evaluate the threat model and algorithm strategy.

**Exercise 22.** When generating a 16-byte login token, which source should you use?

*Answer:* `SecureRandom.nextBytes` without logging the token; a secure system also requires proper token management/storage/lifecycle.

**Exercise 23.** Why is the same seed not enough to reproduce a multi-threaded simulation?

*Answer:* Call order, stream partitioning, execution scheduling, and PRNG version also matter. The same seed with different interleaving can produce different results.

**Exercise 24.** What type is an algorithm that picks pivots randomly, is always right, yet is occasionally very slow?

*Answer:* Las Vegas, because randomness affects runtime rather than creating an incorrect output branch.

**Exercise 25.** What type is an algorithm with fixed runtime and wrong conclusion probability at most ε?

*Answer:* Monte Carlo (error type and distribution assumptions must be stated).

**Exercise 26.** There are 625 coefficient vectors in {-2,-1,0,1,2}^4. Excluding the zero polynomial, how many remain?

*Answer:* 624 nonzero polynomials, each of degree ≤3 over F101 and having at most its degree in roots.

**Exercise 27.** Why does using a “random-looking” RNG not replace a correctness proof of the algorithm?

*Answer:* The RNG only supplies choices; correctness comes from invariants, required distributions, and error-bound proofs. A few runs do not prove all cases.

## 19. Randomized algorithm design checklist

1. State the **purpose of randomness**: improve expected time, sample, avoid adversarial orderings, or accept probabilistic error.
2. Distinguish **entropy sources, PRNG, CSPRNG, TRNG**; do not use one API for every purpose.
3. Describe the **choice domain** and required distribution: uniform, with or without replacement, independent or not.
4. Avoid direct `%bound`; use bounded APIs/rejection sampling.
5. Fix **seed, RNG algorithm, and call sequence** for reproducible debugging/benchmarking.
6. For shuffle, ensure j∈[0,i], keeping in mind duplicate elements can yield the same value sequence.
7. For reservoir, ensure one pass, O(k) memory, and n≥k or a clear error contract.
8. For Quicksort, prove partition correctness regardless of pivot; separate expected runtime from worst-case.
9. For Monte Carlo, identify **which branch can err**, the error magnitude, and how to reduce error via independent choices.
10. For PIT, verify the polynomial is **nonzero over the right field**, and check degree d and field size q.
11. For adversarial data, examine predictability of seed/PRNG and whether an adversary can adapt after learning randomness.
12. For tokens/secrets, use **SecureRandom/standard crypto APIs**, protect secret values, and do not log them.
13. Use oracles, exhaustive branch tests, and edge cases; **a histogram is not a security proof**.
14. Measure performance and error across multiple seeds/datasets; do not report a single run as expected average.
15. Document applicability conditions: length n, size k, rounds, modulus, and error type.

## Summary

Randomness sources in algorithm design are not merely for creating surprise. They can produce a **uniform permutation distribution** in Fisher–Yates, a **uniform k-element sample** in reservoir sampling, **good expected time** for randomized Quicksort, or a **bounded miss probability** in Monte Carlo polynomial identity testing. Every benefit relies on proper assumptions about the **distribution and independence of choices**.

`java.util.Random(seed)` is useful for learning, debugging, and reproducibility; `SplittableRandom` and `RandomGenerator` play a role in managing streams efficiently; **SecureRandom** is appropriate for data requiring unpredictability. Uniformity, reproducibility, and cryptographic security are **not synonymous**. Use `nextInt(bound)` instead of arbitrary modulo division; do not use statistical EPS or a few runs to certify correctness/independence.

The Java 17 program uses a fixed seed for easy-to-check demos, while the SecureRandom token is kept private. The test suite of **24 Fisher–Yates paths**, **60 reservoir paths**, **364 Quicksort inputs**, and **624 nonzero polynomials** confirms invariants on the tested scopes; general probabilistic bounds still rest on **mathematical proofs**, not solely on test counts.
