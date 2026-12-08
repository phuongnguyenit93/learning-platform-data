# Distinguishing Expected Running Time from Error Probability

In **randomized algorithms**, the following two statements are by no means synonymous:

- “The algorithm runs fast **in expectation**.”
- “The algorithm has a small **probability of returning a wrong answer**.”

The first statement describes **execution cost**, whereas the second describes **output reliability**. An algorithm can have running time that varies with random choices yet **never answer incorrectly**; conversely, an algorithm can always run in fixed time yet sometimes **return a wrong result**. Some algorithms have both random running time and an error probability. To design and read proofs properly, each quantity must be defined and analyzed independently.

This lesson belongs to the **Randomization** topic and uses three recurring examples:

1. **Randomized quicksort**: picks pivots randomly, always sorts correctly; **expected time** is good, though slow execution paths still exist.
2. **Comparing two sequences via polynomial fingerprinting**: can run with a fixed number of rounds, yet two distinct sequences sometimes yield the same fingerprint; this is a **one-sided error probability**.
3. **Retry-until-verifiable-success model**: never returns a wrong result, with a random number of attempts following a **geometric distribution**, illustrating Las Vegas.

The lesson includes a complete Java 17+ program, proofs that the two probabilities are completely distinct, hand-worked examples, reducing error probability via independent trials, probability formulas, and common reasoning mistakes.

## 1. Two different questions about the same algorithm

Let:

- `x` be the **fixed input** to the problem;
- `R` be the random choices used by the algorithm;
- `T(x,R)` be the **running time/execution cost**, e.g., number of steps or comparisons;
- `A(x,R)` be the output returned by the algorithm;
- `f(x)` be the mathematically correct answer.

Then the **expected running time** is:

```text
E_R[T(x,R)].
```

The **error probability** is:

```text
Pr_R[A(x,R) != f(x)].
```

Both measure probability **over the algorithm’s random choices R for a fixed input x**, yet they are two different variables/events:

| Quantity | What it measures | Example claim |
| --- | --- | --- |
| `E[T(x,R)]` | Average cost over choices R | `E[T(x,R)] = O(n log n)` |
| `Pr[A(x,R) != f(x)]` | Fraction of choices R leading to a **wrong answer** | `Pr[error] <= 0.01` |
| `Pr[T(x,R)>t]` | Probability of exceeding **time budget t** | `Pr[T>100n] <= 0.001` |
| `max_R T(x,R)` | Worst-case time over all random outcomes | Can be `Theta(n^2)` |

**Do not infer from one row to another** without additional reasoning. For instance, `E[T]=100` does not mean the error probability is 1/100. Likewise, an error probability of 1/100 does not prove the expected time equals 100.

### 1.1. Expectation is a weighted average

If `T` takes values `t1,t2,...` with probabilities `p1,p2,...`, then:

```text
E[T] = SUM_i (pi * ti)
```

For example, an algorithm **always returns the right answer**, yet:

```text
T = 1 step     with probability 99/100
T = 1000 steps with probability 1/100

E[T] = 0.99*1 + 0.01*1000
     = 10.99 steps.

Pr[wrong answer] = 0.
```

Some very slow runs can still occur even when the expectation is low. That is about the **tail of the runtime distribution**, not about a wrong answer.

### 1.2. Error probability is the probability of an event

In another example, an algorithm always uses exact `n` steps, yet chooses the wrong answer with probability 0.1:

```text
T = n always
E[T] = n

Pr[error] = 0.1
```

Running time is non-random, yet the answer can be wrong. This is a direct counterexample to the inference “stable running time means the algorithm is accurate”.

### 1.3. Random input is not the same as a randomized algorithm

**Average-case analysis** may take expectation over an input distribution `X`:

```text
E_X[T(X)].
```

A **randomized algorithm** typically takes expectation over random coins `R` **for each fixed input x**:

```text
E_R[T(x,R)].
```

If both the input and the algorithm are random, we must state explicitly that we are analyzing `E_X E_R[T(X,R)]` under appropriate assumptions. Do not automatically replace “fast on an average input” with “fast in expectation on every input” — a fixed input chosen by an adversary can change the guarantee.

## 2. Two algorithm families: Las Vegas and Monte Carlo

### 2.1. Las Vegas: correct result, running time can be random

**Las Vegas algorithm**: whenever it returns a result, the algorithm **guarantees the result is correct** per specification; the number of trials/running time may be random.

In the standard modeling, the algorithm terminates with probability 1 (*almost surely*) and has finite expected time when proved. Do not interpret “probability 1” as “every execution path has a common finite time bound”. An extremely unlucky sequence of choices can lead to too many steps; with an unbounded retry loop, no finite time budget guarantees termination for every sequence of random outcomes.

A classic example is **randomized quicksort** with random pivots: if execution completes, the sorted array is always right. Bad pivot picks can increase cost, but do not turn the sorted array into a wrong answer.

**Properties to prove:**

```text
For every valid fixed input x:
  Pr_R[algorithm returns an incorrect result] = 0.

Then analyze separately:
  E_R[T(x,R)] <= g(n).
```

Note that a concrete implementation can still suffer programming bugs like integer overflow, memory errors, or stack overflow; a Las Vegas claim concerns the **correctly implemented mathematical algorithm**, without denying software bugs.

### 2.2. Monte Carlo: bounded cost, can return wrong answers

**Monte Carlo algorithm**: typically spends a specified finite time or round budget, returning an answer quickly while permitting a controlled error probability.

```text
For every valid fixed input x:
  T(x,R) <= g(n,k)  (if designed with bounded rounds)

And:
  Pr_R[incorrect result] <= epsilon(n,k).
```

Here `k` is the number of independent iterations and `epsilon` is the error bound. The result can be wrong even when the program finishes within budget.

There are two common error types:

- **One-sided error:** One type of answer is guaranteed correct; the other can be wrong with bounded probability. For example, differing fingerprints definitely imply differing sequences; equal fingerprints **may be a collision**.
- **Two-sided error:** Both types of answers can be wrong, though total error probability is bounded for each input.

**The name Las Vegas or Monte Carlo does not specify the O(n) magnitude**: operation counts and error probabilities must be analyzed separately for each algorithm.

### 2.3. Core comparison table

| Question | Las Vegas | Monte Carlo |
| --- | --- | --- |
| Can it return a wrong result? | No, if it returns a result | Yes, per probability bound |
| Is running time random? | Usually yes | Can be random or fixed |
| Guarantees a fixed finite round count? | Not necessarily | Usually designed to have one |
| Primary guarantee | **Correctness** + `E[T]` | **Error** bound + work bound |
| Examples | Random-pivot Quicksort, verifiable retries | Polynomial fingerprinting, probabilistic equality testing |

One problem can have both types of solutions; the nature depends on the **return condition** and **how the answer is verified**, not solely on the label “randomized”.

## 3. Randomized quicksort: expected time, not error probability

Quicksort partitions an array around a pivot, then recursively processes the smaller/larger parts. In the **3-way partition** variant of the Java code, each element is placed into one of three groups:

```text
< pivot
= pivot
> pivot
```

The pivot is drawn randomly, yet the **partition invariant** holds regardless of which pivot is chosen. By induction on array length, both recursive branches sort properly and the entire array ends up sorted accurately. Arrays with many equal elements are also handled well thanks to the `= pivot` group.

### 3.1. Time analysis

With distinct keys and pivots chosen uniformly in the current range, the **expected** number of comparisons of classic quicksort is `O(n log n)` on each input of n elements, without assuming the input was randomly shuffled.

For n distinct keys in standard quicksort analysis, if keys are ranked from 1 to n, a pair of ranks i<j is compared with probability:

```text
Pr[key i and key j compared] = 2/(j-i+1).
```

Because each pair can be compared at most once:

```text
E[#comparisons]
  = SUM_{1<=i<j<=n} 2/(j-i+1)
  = O(n log n).
```

This is an expectation proof using **indicator variables + linearity of expectation**. The Java code uses **3-way** quicksort, which has the same `O(n log n)` expected order and handles duplicate keys well; the pair comparison formula above is for standard quicksort analysis, not the exact counter formula for every 3-way implementation.

**Worst-case** can still be `Theta(n^2)` if extremely skewed pivots are repeatedly chosen on distinct-key data. This does not contradict `E[T]=O(n log n)`: the probability of a terrible pivot sequence may be small, yet it is nonzero for finite n.

### 3.2. Error probability

```text
Pr_R[sorted output is incorrect] = 0.
```

A “bad” pivot makes work expensive, **not** the result wrong. Do not write “randomized quicksort has a low error probability” when you mean “it has a low probability of bad pivots”. That is the **probability of a cost event**, not an answer error.

### 3.3. Expected time is not a deadline

A single run is not guaranteed to finish within `c*n*log(n)` operations. To get practical deadline guarantees, one must analyze the **tail distribution** or use a fallback (e.g., introsort limiting depth and switching to heapsort) to cap the worst case. An expected guarantee does not replace a worst-case guarantee.

## 4. Polynomial fingerprinting: fixed time possible, yet can answer wrongly

Consider two digit sequences `a` and `b` of the same length `n`, each element in `{0,...,9}`. Pick prime `p=101` and a random element `r` **uniformly** from the finite field `F_101={0,1,...,100}`.

Define the fingerprint:

```text
H_r(a) =
  (a0*r^(n-1) + a1*r^(n-2) + ... + a(n-1)) mod 101.
```

Evaluated via Horner’s rule in `O(n)`:

```text
hash=0
for each digit from left to right:
    hash=(hash*r+digit) mod 101
```

### 4.1. When the two sequences are equal

If `a=b`, all coefficients match, so:

```text
H_r(a) = H_r(b) for EVERY r.
```

Therefore, if fingerprints differ, the two sequences are **definitely different**. In this equality test, the `DIFFERENT` conclusion is **absolutely right**, with no false negatives for equal inputs.

### 4.2. When the two sequences differ

Consider the difference polynomial:

```text
D(X) = H_X(a) - H_X(b)  over F_101.
```

If the sequences have the same length and digits in 0..9, when `a!=b` at least one difference coefficient is nonzero modulo 101 (since each digit difference lies in -9..9). Thus `D(X)` is a **nonzero polynomial** of degree at most `n-1`.

A nonzero polynomial of degree `d` over a field has **at most d roots**. Since `r` is chosen uniformly from 101 elements:

```text
Pr_R[H_r(a) == H_r(b) | a!=b] <= min(1,(n-1)/101).
```

For this bound to be strong, we must **choose a field sufficiently large relative to the sequence length**. When `n-1 >= 101`, the upper bound becomes useless (>=1); for large n, the modulus/numeric type/design must change rather than claiming a small guarantee. This example intentionally uses `n=3`, making the guarantee clear.

### 4.3. Concrete example with two roots

```text
a = [1,0,1] -> P(X)=X^2+1
b = [0,0,2] -> Q(X)=2

D(X)=X^2-1 = (X-1)(X+1).
```

In `F_101`, the roots are:

```text
r=1
r=100  (i.e. -1 mod 101).
```

Thus with a uniformly random `r`:

```text
Pr[false EQUAL for this unequal pair] = 2/101.
```

Here the error probability **equals** the polynomial-degree bound `2/101`, not an estimated guess. The program exhaustively checks all **101 values of r**, finding the exact two roots `[1,100]`.

### 4.4. Why is this Monte Carlo?

The single-round algorithm evaluates two polynomials in `O(n)` and returns right after checking. Time is **bounded** regardless of r, yet if the two sequences differ and r hits a root of D, it **falsely** returns `EQUAL`. This is **one-sided error**: equal sequences are never concluded `DIFFERENT`.

**Never say “error probability equals 1/(number of steps)”**. Error probability comes from **number of polynomial roots divided by number of choices of r**, while running time comes from **sequence length** and round count — two independent analyses.

## 5. Reducing error probability via independent random repetition

With `a!=b` as in the example, one round has collision probability:

```text
epsilon = 2/101.
```

Draw `k` values `r1,...,rk` **independently and uniformly**, returning `EQUAL` only if **all k rounds** produce matching fingerprints. Equal sequences still always yield `EQUAL`. Unequal sequences are falsely reported `EQUAL` only when **all k trials collide**:

```text
Pr[false EQUAL after k independent rounds]
   = (2/101)^k        (for the concrete pair a,b)

For any unequal length-3 decimal arrays:
   Pr[false EQUAL] <= (2/101)^k.
```

Examples:

| k | Error probability bound |
| ---: | --- |
| 1 | `2/101`, about 1.98% |
| 2 | `4/10201`, about 0.0392% |
| 3 | `8/1030301`, about 0.000776% |
| 5 | `(2/101)^5` |

Worst-case total time becomes **`O(k*n)`**, no longer just `O(n)` when k is treated as a parameter. Increasing k is a **cost trade-off to reduce error**, not turning “expected time” into “correctness probability” by renaming.

### 5.1. How important is the independence condition?

If all k rounds use the **same r**, the collision event repeats identically:

```text
Pr[all k repeats collide] = 2/101,
NOT (2/101)^k.
```

Fresh independent choices of r (or a model providing a sufficiently strong conditional probability bound) are required. Re-running with the **same PRNG seed** and same sequence of r values is also not independent trials.

### 5.2. One-sided error and two-sided error amplify differently

The fingerprint in the example has a strong property:

```text
a=b => every round is GUARANTEED EQUAL.
```

Hence we can use the rule “**any round with differing fingerprints means DIFFERENT**”, causing an error only if **all** rounds collide.

For a **two-sided error** algorithm, one cannot arbitrarily combine with “AND” or “OR” and always reduce both error types. A common approach is running k **independent** times, with odd k, and taking the **majority** if each round’s error probability is at most `1/3` for each input. Concentration inequalities such as Hoeffding give:

```text
Pr[majority wrong] <= exp(-k/18)
```

under the assumption of independent round error variables and `Pr[round wrong] <= 1/3`. This is an upper bound; the constant can be improved with sharper analysis. The key point is that error probability decreases **exponentially in k**, while work grows linearly in k.

### 5.3. Choosing k from a target error threshold

If each independent round has error at most `epsilon<1`, and we want error at most `delta`, we need:

```text
epsilon^k <= delta

k >= ln(delta)/ln(epsilon).
```

Because `ln(epsilon)<0`, dividing the inequality must keep the direction shown above. Choose:

```text
k = ceil(ln(delta)/ln(epsilon)).
```

If k is not large enough or `epsilon>=1`, the expression gives no useful guarantee. In real applications, calculations must match arithmetic and security requirements, rather than treating `Math.random()` as a cryptographically secure source.

## 6. Las Vegas model: retrying until a verifiable success is found

Suppose each independent trial has probability `q=1/4` of finding a solution **verifiably completely correct**. If it fails verification, try again; only return a result when verification succeeds.

Let `N` be the number of attempts, including the successful one. This follows a **geometric distribution**:

```text
Pr[N=k] = (3/4)^(k-1)*(1/4), k=1,2,...

E[N] = 1/q = 4.
```

Guarantee on **correctness**:

```text
Pr[returned answer is incorrect] = 0
```

if the verification step is completely sound and the algorithm only returns verified solutions. With independent trials and q>0, the algorithm terminates with probability 1, although **there is no fixed finite trial limit** guaranteeing success for every outcome sequence.

### 6.1. Runtime tail differs from error probability

Probability of **not yet succeeding after t attempts**:

```text
Pr[N>t]=(3/4)^t.
```

For example t=8:

```text
Pr[N>8]=(3/4)^8=6561/65536 ≈ 10.01%.
```

This is the probability of **running long**, not the probability of **returning a wrong answer**. Do not treat `(3/4)^8` as an “error probability” if the algorithm never returns an answer prior to verification. If the system must stop after t attempts and return `UNKNOWN`, that is **not giving an answer**, different from **giving a wrong answer**. If the system guesses an answer upon timeout, it has altered its contract and needs a new error analysis.

### 6.2. An illustrative model differs from an algorithm solving a real problem

In the Java code, `verifiedGeometricTrials` simulates each trial succeeding when a draw hits 0 out of four values. It is **only a runtime model** and does not itself solve a real data problem. The true Las Vegas example in the same code is **random-pivot quicksort**, whose sorting invariant is always right. Do not treat drawing a 0 as a proof of correctness for a real algorithm lacking a candidate verification step.

## 7. Expectation, tail bounds, and worst-case

Three common statements:

```text
E[T] <= m
Pr[T > t] <= delta
T <= w for all random choices
```

have different strengths.

### 7.1. Markov’s inequality

For a non-negative time variable `T>=0` and `a>0`:

```text
Pr[T >= a] <= E[T]/a.
```

Setting `a=lambda*E[T]` when `E[T]>0`:

```text
Pr[T >= lambda*E[T]] <= 1/lambda.
```

For example, if `E[T]=100`, then:

```text
Pr[T >= 1000] <= 0.1.
```

This is only a **weak yet valid upper bound** from expectation alone. Exact exceedance probabilities cannot be deduced from E[T] alone. With distributional structure or independence, stronger tail bounds can be proved.

### 7.2. Good expectation does not eliminate a slow worst-case

For randomized quicksort, repeated poor pivot picks can still lead to `Theta(n^2)` on distinct inputs. That event is rare under uniform pivot distributions, yet the **worst-case scenario** still exists. To achieve `O(n log n)` worst-case time, use another algorithm or a proved fallback mechanism, rather than relying solely on “expected O(n log n)”.

### 7.3. A time bound does not guarantee correctness probability

An algorithm can always finish before a deadline and still have positive error probability. For example, k-round fingerprinting has worst-case work `O(k*n)` yet has error up to `(2/101)^k` for distinct 3-digit sequences. Conversely, quicksort has 0 error probability yet lacks `O(n log n)` worst-case time from random pivot choice alone.

## 8. Multiple queries, independence, and aggregate error probability

Suppose a system executes m queries, each having error probability at most `delta`, **for that query’s fixed input**. The probability that **at least one** query errs satisfies the union bound:

```text
Pr[at least one error] <= m*delta.
```

More precisely `min(1,m*delta)`. This is the **union bound**, which does not require queries to be independent. For instance, with 1,000 queries, to keep the probability of at least one error ≤0.01, it suffices to choose **per-query bound ≤0.00001**.

**Do not mix up:**

- Repeating k times to **reduce error of one answer**: typically uses a product of probabilities when trials are independent.
- Running m problems and asking **whether any answer is wrong**: uses union bound; total error probability can **grow** with m.

If a new query is **adaptively chosen based on previously observed public hashes**, the conditional probability guarantee must be re-proved; do not blindly apply the “each input fixed before r is chosen” model in a setting where an adversary knows prior random coins.

## 9. When can Monte Carlo be converted to Las Vegas?

Only when there is a **way to verify a returned candidate with certainty** that is cheap enough and has a positive probability of finding a valid candidate:

```text
loop:
    candidate = randomizedCandidate()
    if verify(candidate) is CERTAIN:
        return candidate
```

When `verify` is completely trustworthy, the algorithm **never returns a wrong answer**; however, retry time may be random, requiring proofs of `E[T]` and termination.

**Not every Monte Carlo algorithm converts easily.** With fingerprinting, when two polynomials have the same value at r, checking just **one more fingerprint** is still not an absolute proof of sequence equality. Replacing it with full element-by-element comparison gives exact verification, but we must also account for the `O(n)` comparison cost; properties/complexity of the new algorithm require separate analysis.

If time runs out and `UNKNOWN` is returned, that is **failing to resolve the query** within budget rather than necessarily “wrong”. The system must clearly define which error category refusing to answer falls into.

## 10. Runnable Java 17+ program

The file **RandomnessExpectationVsErrorDemo.java** simultaneously demonstrates:

- **Las Vegas randomized 3-way quicksort:** picks pivots via `SplittableRandom`, sorts accurately for any pivot, counts comparisons.
- **Monte Carlo fingerprint:** digit arrays 0..9, prime field 101, evaluated via Horner and repeated k times with fresh `r`.
- **Exhaustive check of all 101 values of r** to find exact collision roots `[1,100]` for `[1,0,1]` and `[0,0,2]`.
- **Geometric runtime model:** retries until drawing 0, each trial having success probability 1/4.
- **Self-test:** 3,000 random arrays cross-checked with `Arrays.sort`; 101 field values checking fingerprint root counts; verifying equal arrays are not flagged different and differing-length arrays are handled accurately.

In the example, `SplittableRandom` with a fixed seed is used to reproduce **stdout**, not to guarantee cryptographic randomness. Probability formulas assume ideal **uniform and independent** choices. To handle adversarially controlled inputs, consider the randomness source and exposure of seeds/r values.

```java
import java.util.*;

public class RandomnessExpectationVsErrorDemo {
    static final int PRIME = 101;
    static class Counter {
        long comparisons;
    }

    static void swap(int[] a, int i, int j) {
        int tmp = a[i];
        a[i] = a[j];
        a[j] = tmp;
    }

    static void quicksort3(
            int[] a, int left, int right,
            SplittableRandom rng, Counter counter) {
        if (left >= right) return;
        int pivot = a[left + rng.nextInt(right - left + 1)];
        int lt = left, i = left, gt = right;
        while (i <= gt) {
            counter.comparisons++;
            if (a[i] < pivot) {
                swap(a, lt++, i++);
            } else if (a[i] > pivot) {
                swap(a, i, gt--);
            } else {
                i++;
            }
        }
        quicksort3(a, left, lt - 1, rng, counter);
        quicksort3(a, gt + 1, right, rng, counter);
    }

    // Las Vegas: randomness changes execution cost, not correctness.
    static long randomizedSort(
            int[] a, SplittableRandom rng) {
        Objects.requireNonNull(a, "array");
        Objects.requireNonNull(rng, "random");
        Counter counter = new Counter();
        quicksort3(a, 0, a.length - 1, rng, counter);
        return counter.comparisons;
    }

    static void validateDigits(int[] a) {
        Objects.requireNonNull(a, "array");
        for (int d : a) {
            if (d < 0 || d > 9) {
                throw new IllegalArgumentException(
                        "digits must be in [0,9]");
            }
        }
    }

    // Horner evaluation of polynomial coefficients modulo PRIME.
    static int fingerprint(int[] a, int r) {
        int hash = 0;
        for (int digit : a) {
            hash = (hash * r + digit) % PRIME;
        }
        return hash;
    }

    // Monte Carlo, one-sided error: equal arrays always return true;
    // different arrays may collide at all sampled field elements.
    static boolean probablyEqual(
            int[] a, int[] b, int rounds,
            SplittableRandom rng) {
        validateDigits(a);
        validateDigits(b);
        Objects.requireNonNull(rng, "random");
        if (rounds < 1) {
            throw new IllegalArgumentException(
                    "rounds must be positive");
        }
        if (a.length != b.length) return false;
        for (int i = 0; i < rounds; i++) {
            int r = rng.nextInt(PRIME); // uniform 0,...,100
            if (fingerprint(a, r) != fingerprint(b, r)) {
                return false; // definitely different
            }
        }
        return true; // possible false equality
    }

    // Stylized Las Vegas waiting time:
    // each independent trial has verifiable success probability 1/4.
    static int verifiedGeometricTrials(SplittableRandom rng) {
        int count = 0;
        do {
            count++;
        } while (rng.nextInt(4) != 0);
        return count;
    }

    static void selfTest() {
        SplittableRandom inputRng = new SplittableRandom(77231);
        SplittableRandom pivotRng = new SplittableRandom(41123);
        for (int t = 0; t < 3000; t++) {
            int n = inputRng.nextInt(50);
            int[] a = new int[n];
            for (int i = 0; i < n; i++) {
                a[i] = inputRng.nextInt(-12, 13);
            }
            int[] expected = a.clone();
            Arrays.sort(expected);
            randomizedSort(a, pivotRng);
            if (!Arrays.equals(a, expected)) {
                throw new AssertionError("randomized sort mismatch");
            }
        }

        int[] a = {1, 0, 1};
        int[] b = {0, 0, 2};
        int matches = 0;
        for (int r = 0; r < PRIME; r++) {
            boolean equal = fingerprint(a, r)
                    == fingerprint(b, r);
            boolean expected = (r == 1 || r == 100);
            if (equal != expected) {
                throw new AssertionError(
                        "fingerprint root mismatch at r=" + r);
            }
            if (equal) matches++;
        }
        if (matches != 2) {
            throw new AssertionError("expected 2 roots");
        }
        if (!probablyEqual(a, a, 20,
                new SplittableRandom(24))) {
            throw new AssertionError("false different result");
        }
        if (probablyEqual(a, new int[] {1, 0}, 20,
                new SplittableRandom(24))) {
            throw new AssertionError("length mismatch");
        }
        System.out.println(
                "Self-test: PASS (3000 quicksort arrays, 101 field values)");
    }

    public static void main(String[] args) {
        int[] numbers = {5, 1, 5, 3, 2, 1, 4};
        long comparisons = randomizedSort(
                numbers, new SplittableRandom(20261110L));
        System.out.println(
                "Las Vegas sorted: " + Arrays.toString(numbers)
                + ", comparisons=" + comparisons);

        int[] a = {1, 0, 1};
        int[] b = {0, 0, 2};
        List<Integer> roots = new ArrayList<>();
        for (int r = 0; r < PRIME; r++) {
            if (fingerprint(a, r) == fingerprint(b, r)) {
                roots.add(r);
            }
        }
        System.out.println(
                "Monte Carlo collision roots: " + roots);
        System.out.println("One-round error: 2/101");
        System.out.println("Three-round error: 8/1030301");
        System.out.println(
                "Equal arrays: "
                + probablyEqual(a, a, 3,
                        new SplittableRandom(20261110L)));
        System.out.println(
                "Unequal arrays, three rounds: "
                + probablyEqual(a, b, 3,
                        new SplittableRandom(20261110L)));
        System.out.println(
                "Different lengths: "
                + probablyEqual(a, new int[] {1, 0}, 3,
                        new SplittableRandom(20261110L)));

        SplittableRandom rng = new SplittableRandom(789123L);
        long total = 0;
        for (int i = 0; i < 10000; i++) {
            total += verifiedGeometricTrials(rng);
        }
        System.out.printf(Locale.ROOT,
                "Geometric theoretical E[trials]=4, sample mean=%.3f%n",
                total / 10000.0);
        selfTest();
    }
}
```

### 10.1. Compile and run

Using JDK 17 or later:

```bash
javac RandomnessExpectationVsErrorDemo.java
java RandomnessExpectationVsErrorDemo
```

**Exact stdout:**

```text
Las Vegas sorted: [1, 1, 2, 3, 4, 5, 5], comparisons=15
Monte Carlo collision roots: [1, 100]
One-round error: 2/101
Three-round error: 8/1030301
Equal arrays: true
Unequal arrays, three rounds: false
Different lengths: false
Geometric theoretical E[trials]=4, sample mean=3.964
Self-test: PASS (3000 quicksort arrays, 101 field values)
```

### 10.2. Explaining the results

**Las Vegas sorted:** After pivot choices per the seed, the array is accurately sorted to `[1,1,2,3,4,5,5]`, and in that run the counter recorded **15 comparisons against pivots**. The number 15 is the **cost of one run**, not the general expected value and certainly not an error probability.

**Monte Carlo collision roots:** Enumerating all 101 field elements shows exactly two r values, 1 and 100, cause a collision for this unequal pair. Thus one uniform draw has error **2/101**.

**One-round/Three-round error:** With **three independent rounds**, the probability all three collide is `(2/101)^3=8/1030301`. This is an analysis of the specific pair of sequences, **not** a statistical estimate from a single run.

**Equal arrays=true:** Equal sequences always have equal fingerprints; no r produces a false `DIFFERENT`.

**Unequal arrays, three rounds=false:** With the shown test seed, the program picks r values leading to at least one round with differing fingerprints, so it returns `false` (different). A single run returning the right answer **is not proof** that the error probability is 0.

**Different lengths=false:** Two arrays of different lengths are determined unequal by comparing lengths, without needing a probabilistic guess.

**Geometric sample mean=3.964:** The observed average over 10,000 trial runs is 3.964 attempts, close to the theoretical expectation of **4 attempts**. It only illustrates the law of large numbers and a runtime distribution; **it is not a 3.964% error probability**.

**Self-test=PASS:** 3,000 arrays cross-checked sorting against `Arrays.sort` and all 101 field values matched the collision roots. Tests help uncover implementation bugs; the probabilistic proof in the theory section rests on a **degree-2 polynomial** and independence of random choices, not on running small or large numbers of tests.

## 11. Complexity and reliability analysis table

| Algorithm | Time or cost | Wrong-answer probability |
| --- | --- | --- |
| Random-pivot 3-way Quicksort | Expected `O(n log n)`; worst-case can be `O(n²)` | **0**, if run properly to completion |
| Single-round fingerprint | `O(n)` | One-sided, for length-n sequences: `<=min(1,(n−1)/101)` when digit range fits |
| k-round fingerprint | Worst-case `O(k*n)`; can stop early on difference | `<=((n−1)/101)^k` if `(n−1)/101<1`, independent r |
| Fingerprint example n=3, k=3 | Worst-case `O(3n)` | Exact `8/1030301` for pair `[1,0,1]`, `[0,0,2]` |
| Retry model q=1/4 | Expected 4 attempts; no fixed attempt bound across all paths | **0** if returning only certainly verified candidates |

**Must state the probability distribution**: if `r` is non-uniform, exposed before the adversary chooses the input, or reused across rounds, the `epsilon^k` bound above no longer automatically applies.

## 12. Common mistakes

1. Treating “expected `O(n log n)`” as “every run executes in `O(n log n)`”.
2. Treating the probability of running slowly as the probability of returning a wrong answer.
3. Treating the probability of returning a wrong answer as the expected number of steps.
4. Failing to specify whether probabilities are over choices R or input distribution X.
5. Using average results on random inputs to claim guarantees for every fixed input.
6. Claiming randomized quicksort can return an unsorted array simply due to unlucky pivots.
7. Forgetting randomized quicksort still has pivot sequences causing a slow worst-case.
8. Treating one benchmark run as sufficient to estimate theoretical expectation.
9. Measuring only E[T] and deducing tight tail exceedance bounds without knowing the distribution.
10. Using Markov as an equality for exceedance probability rather than an **upper bound**.
11. Grouping every algorithm using randomness under Monte Carlo.
12. Grouping every algorithm using randomness under Las Vegas.
13. Failing to distinguish a wrong result from returning `UNKNOWN` or a timeout.
14. Assuming Las Vegas always has a common maximum step count across all random strings.
15. Treating equal fingerprints as proof that two sequences are definitely equal.
16. Treating differing fingerprints as possibly wrong in an example with only one-sided error.
17. Forgetting to prove the difference polynomial is not the zero polynomial modulo p.
18. Failing to bound digit ranges with a small prime, allowing coefficients that differ as integers to coincide in the field.
19. Applying the `(n−1)/p` bound as a small probability even when it is >=1.
20. Repeating k times with the same r and multiplying error probability to `epsilon^k`.
21. Repeating with the same seed and same random sequence and calling them independent.
22. Equating repetition for error reduction with shortening runtime; k rounds actually increase cost.
23. Combining two-sided error algorithms with AND without analyzing both error types.
24. Using majority vote while forgetting the independence assumption.
25. Confusing a single-query probability bound with a system-wide bound over m queries.
26. Using the union bound on a single query repeated k rounds and concluding it shrinks error.
27. Using zero empirical error across several tests to claim error probability equals 0.
28. Assuming a seeded pseudorandom source in a demo is cryptographically secure.
29. Letting an adversary observe r before choosing input while still applying the fixed-input guarantee.
30. Testing only equal sequences without testing unequal pairs that have collisions.
31. Testing only normal inputs without validating formats and data boundary conditions.
32. Forgetting to account for candidate verification cost in retry-until-correct algorithms.
33. Claiming an algorithm can fix errors via retries without an absolute candidate verification method.
34. Using an average bound without specifying whether the cost variable measures steps, comparisons, I/O, or wall-clock time.
35. Failing to state whether expectations and probabilities are taken over a **fixed input** or an input distribution.

## 13. Practice exercises with solutions

**Exercise 1.** Given T=1 with probability 0.99, T=1000 with probability 0.01. Compute E[T].

**Solution:** `0.99*1+0.01*1000=10.99`. Does not imply anything about error probability.

**Exercise 2.** An algorithm is always right, yet its running time is random. Can it be Las Vegas?

**Solution:** Yes, if whenever it returns a result it is always right; termination and expectation still must be analyzed separately.

**Exercise 3.** An algorithm always takes n steps yet errs with probability 0.1; what type is it?

**Solution:** Monte Carlo with error probability 0.1; E[T]=n.

**Exercise 4.** Does an unlucky pivot choice in randomized quicksort make the sorted array wrong?

**Solution:** No if implemented properly; it only increases the number of comparisons.

**Exercise 5.** Does quicksort having E[T]=O(nlogn) guarantee worst-case O(nlogn)?

**Solution:** No; consecutive skewed pivots can create Theta(n²).

**Exercise 6.** Can fingerprints of two equal sequences differ when r changes?

**Solution:** No, polynomials with identical coefficients yield the same value at every r.

**Exercise 7.** When two fingerprints differ, are the sequences definitely different?

**Solution:** Yes, under the exact encoding defined.

**Exercise 8.** For a=[1,0,1], b=[0,0,2], what is the difference polynomial?

**Solution:** `D(r)=r²−1`.

**Exercise 9.** Over F101, what are the two roots of D(r)?

**Solution:** `r=1` and `r=100`.

**Exercise 10.** One round with uniform random r from F101 has what false-equality probability?

**Solution:** Exactly `2/101`.

**Exercise 11.** What is the error probability for three independent rounds?

**Solution:** `(2/101)^3=8/1030301`.

**Exercise 12.** Does repeating three rounds with the same r reduce the error to its cube?

**Solution:** No, it stays `2/101` in the example because the collision event repeats.

**Exercise 13.** An algorithm has error <=0.01/round and is repeated 4 independent times with the rule “all rounds must err together”; what is the bound?

**Solution:** `0.01^4=10^-8`, assuming corresponding error events are independent and the aggregation rule is valid.

**Exercise 14.** Why does fingerprinting with p=101 fail to give a useful error bound for a very long sequence n=1000?

**Solution:** The degree bound `(n−1)/101=999/101 >1` is useless; a larger field or different design is required.

**Exercise 15.** In the geometric model, success probability per trial is 1/4. What is E[N]?

**Solution:** `E[N]=1/(1/4)=4`.

**Exercise 16.** What is the probability of not succeeding after 8 attempts?

**Solution:** `(3/4)^8=6561/65536 ≈ 10.01%`. This is tail runtime, not answer error.

**Exercise 17.** An algorithm only returns when verified certainly correct; it times out and reports UNKNOWN. Is that a wrong answer?

**Solution:** No, if UNKNOWN is defined as refusing to return a conclusion, not one of the true/false answers.

**Exercise 18.** Markov gives E[T]=100; what is the maximum P[T>=1000]?

**Solution:** `<=100/1000=0.1`.

**Exercise 19.** Can you deduce P[T>=1000] exactly from E[T]=100?

**Solution:** No, many distributions share the same expectation yet have different tails.

**Exercise 20.** There are 1,000 queries, each with error <=10^-5. Bound on having at least one error?

**Solution:** Union bound `<=1000*10^-5=0.01`.

**Exercise 21.** Does the union bound require queries to be independent?

**Solution:** No; it only needs an upper bound on the probability of each individual error event under the appropriate model.

**Exercise 22.** To reduce two-sided error from <=1/3 via independent repetition, what is a common strategy?

**Solution:** Use an odd number of rounds and take the majority, analyzed via concentration bounds like Hoeffding.

**Exercise 23.** If each round errs with 1/3, after k independent odd rounds, what is a simple Hoeffding bound?

**Solution:** `Pr[majority wrong] <= exp(-k/18)`.

**Exercise 24.** Does a report stating “expected runtime <=n²” contain information about answer error?

**Solution:** No, because it only describes cost T; correctness/error requires a separate proof.

**Exercise 25.** When can a Monte Carlo candidate generator be converted into a Las Vegas retry algorithm?

**Solution:** When there is a certainly correct candidate verifier, only verified candidates are returned, and the probability of finding a valid candidate is positive so expectation is finite.

**Exercise 26.** If r was secret but then revealed before an adversary chooses sequences, do collision guarantees still hold as for fixed input pairs?

**Solution:** Not automatically; the adversary can pick a pair depending on r. A new model and proof are needed.

**Exercise 27.** In the quicksort code, what is `comparisons=15`?

**Solution:** The counter of **a single run** with a specific array/seed, not E[T] and not a probability of error.

**Exercise 28.** Does a measured mean of 3.964 attempts prove E[N]=3.964?

**Solution:** No; theory gives E[N]=4, and 3.964 is just the sample mean of 10,000 simulated runs.

**Exercise 29.** Why is a fixed input important in stating the Monte Carlo error probability?

**Solution:** Because the algorithm’s randomness R is drawn for each x, and the bound must hold per x; if x depends on R, proof conditions can fail.

**Exercise 30.** State the two independent statements that must be presented for a randomized algorithm.

**Solution:** `E_R[T(x,R)] <= g(n)` (cost) and `Pr_R[A(x,R) != f(x)] <= epsilon` (correctness), along with clear input domain and distribution of R.

## 14. Checklist when reading a randomized algorithm proof

- [ ] Is input x fixed or drawn from a random distribution?
- [ ] Are random coins R drawn uniformly and independently?
- [ ] What unit does the time variable T measure?
- [ ] Does it state `E[T]`, a tail bound `Pr[T>t]`, or worst-case?
- [ ] What specifically is the error event, and how does it differ from timeout/UNKNOWN?
- [ ] Is the algorithm Las Vegas or Monte Carlo by its output contract?
- [ ] If Monte Carlo, is error one-sided or two-sided?
- [ ] If repeating k rounds, does the error-reduction formula satisfy independence assumptions?
- [ ] Have time/memory costs after repetition been recalculated?
- [ ] If using hashing or fingerprinting, is the difference polynomial proved nonzero over the input domain?
- [ ] If applied across multiple queries, has the probability of **at least one error** been calculated?
- [ ] If an adversary knows the seed, is the probability model still valid?
- [ ] Are test run results treated only as empirical evidence, not a substitute for a probabilistic proof?
- [ ] Are correctness and runtime distribution clearly separated in the final solution?

## Conclusion

**Expected running time** and **error probability** are two independent properties:

```text
E_R[T(x,R)]               = average cost over random coins
Pr_R[A(x,R) != f(x)]      = probability of returning a wrong answer
Pr_R[T(x,R)>t]            = probability of exceeding threshold t
```

**Randomized quicksort** illustrates good expected time, able to run slowly on some pivots yet **never wrong in output**. **Polynomial fingerprinting** illustrates an algorithm finishing within budget and having one-sided error computed from **polynomial root counts**, reducible exponentially via independent rounds. **Las Vegas retry loops** illustrate finite expected trials without a guaranteed hard deadline.

When designing a randomized algorithm, always write **two separate proofs**: one for *time/cost*, and one for *wrong-result probability*, and only then trade off trial count, reliability, and system budget.
