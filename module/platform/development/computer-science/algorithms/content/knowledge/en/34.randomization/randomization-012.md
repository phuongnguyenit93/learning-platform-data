# Testing Distributions Instead of Checking Only a Single Run

**Testing randomized algorithms** cannot stop at checking whether a single run produces a valid output. An algorithm may always return a value of the right type, a valid permutation, or a sample of the right size, yet still suffer from **probability bias**, **strong dependence across calls**, or **failing its promised success probability**. Therefore, one must combine **per-output correctness checks** with **checking properties across many runs against the expected distribution**.

This lesson belongs to the **Randomization** group of Computer Science Algorithms, focusing specifically on **“Testing Distributions Instead of Checking Only a Single Run”**. We use four experiments: a fair vs. biased die, Fisher–Yates shuffle vs. a broken shuffle, a periodic sequence with uniform frequencies yet lacking independence, and continuous random variables with the Kolmogorov–Smirnov test. The lesson covers statistical hypotheses, significance levels, sample sizes, avoiding misapplied test assumptions, Java 17+ empirical tests with fixed seeds, independent analytical checks, result interpretation, and exercises.

## 1. Why is a single run not enough?

Suppose `rollDie()` returns an integer from 0 to 5.

A single check:

~~~java
int face = random.nextInt(6);
if (face < 0 || face >= 6) {
    throw new AssertionError("Invalid die face");
}
~~~

only verifies **output validity**, not that faces share equal probability. Both generators below pass range checks:

- Generator A: each face 0,1,2,3,4,5 has probability 1/6.
- Generator B: face 0 has higher probability and others lower, yet outputs always lie in 0..5.

If Generator B returns 3 in one trial, there is no clue inside that **single trial** to reveal bias. Even 100 valid outcomes do not prove exact probabilities.

Likewise, an array shuffle function can always preserve all elements yet **favor certain permutations**. A sampling algorithm can always return k distinct elements while picking some elements more frequently than specified.

**Conclusion:** structurally valid output is a **necessary condition**, not a distribution guarantee.

## 2. Three testing layers to keep separate

| Layer | Question | Example |
| --- | --- | --- |
| **Functional invariants** | Is every single output valid? | Shuffle preserves element multiset; die in 0..5 |
| **Marginal distribution** | Over many runs, does each outcome type match expected frequency? | Six faces near 1/6; six n=3 permutations near 1/6 |
| **Dependence across outputs** | Does the output sequence show abnormal correlation/patterns? | Repeating 0,1,2,3,4,5 has uniform counts yet is completely predictable |

The three layers complement each other. A balanced marginal distribution does not imply independent samples; an unpredictable sequence does not guarantee every event has the right probability; and a probabilistic test does not replace an algorithm correctness proof.

When an algorithm has other properties, such as **at least 99% success probability**, **unbiased Monte Carlo estimation**, or **random solution length**, pick tests matched to the **quantity specified by the contract**, rather than forcing every task into a uniformity test.

## 3. Distribution testing procedure

To design a meaningful test:

1. **State the expected distribution clearly:** which values can occur, with what probabilities? For shuffling n distinct elements, are all permutations required to be equiprobable at 1/n!?
2. **State the null hypothesis H₀:** e.g., `P(X=i)=1/6` for i=0..5. The alternative hypothesis H₁ is that the actual distribution **does not** match H₀.
3. **Choose the test statistic:** frequency counts, chi-square for discrete categories, KS for a known continuous distribution, or an algorithm-specific statistic.
4. **Choose sample size N and significance level α before looking at data:** e.g., α=0.01 (1%).
5. **Use samples meeting assumptions:** standard multinomial chi-square requires independent identically distributed draws under H₀; if observations are dependent, design/calibrate a different statistic.
6. **Compute the statistic and compare to the cutoff:** do not conclude merely because frequencies look “fairly even”.
7. **Analyze error rates and test power:** failing to reject H₀ can still miss small biases.
8. **Record seed, sample count, code version, and statistic:** to reproduce failures and distinguish implementation bugs from random noise.
9. **Never try many seeds and keep a passing seed:** doing so turns the test into a cherry-picking filter and invalidates the significance level.
10. **Combine with proofs and independent oracles:** when small probability spaces can be enumerated exactly, that proof is stronger than any finite experiment.

## 4. Chi-square test for discrete distributions

Suppose there are k discrete outcomes with expected probabilities `p₀,…,p_(k−1)`, where `Σpᵢ=1`.

After N sampling trials, let `Oᵢ` be the observed count of outcome i. Expected count under H₀ is:

`Eᵢ=Npᵢ`.

**Pearson chi-square statistic:**

`χ²=Σ_(i=0)^(k−1) (Oᵢ−Eᵢ)²/Eᵢ`.

The **larger** χ² is, the farther empirical frequencies deviate from the hypothesized distribution. When probabilities are known beforehand and observations are independent, for large enough N, χ² is typically compared against a chi-square distribution with **k−1 degrees of freedom**.

Uniform case over k categories:

`pᵢ=1/k`, `Eᵢ=N/k`.

For a six-sided die (k=6), degrees of freedom is 5. At significance level **α=0.01**, the upper cutoff of the χ² distribution with 5 degrees of freedom is approximately **15.086**.

- If `χ²>15.086`: **reject H₀** at the chosen test level; statistical evidence of mismatch exists.
- If `χ²≤15.086`: **insufficient evidence to reject H₀**; you **must not** claim to have proved the distribution is truly perfectly uniform.

### Conditions of applicability

Pay close attention to:

- Observations are genuinely independent or modeled closely enough to test assumptions; with a fixed PRNG, independence is only an approximate model, not absolute mathematical randomness.
- Categories must be mutually exclusive and cover all tested outcomes.
- Expected counts Eᵢ must be large enough for the chi-square approximation; a common rule of thumb is **Eᵢ≥5**. When some categories are very rare, merge categories sensibly or use exact/Monte Carlo tests.
- If `pᵢ` are **estimated from the test data itself**, degrees of freedom or the reference distribution of the statistic can change; do not blindly use k−1.
- If running **multiple tests**, a per-test α=1% is no longer the false-positive rate of the entire campaign.

### Hand-worked example

Suppose N=120 rolls of a fair die, E=20 per face. If we observe:

`O=[20,20,20,20,20,20]`,

then χ²=0.

If we observe:

`O=[60,12,12,12,12,12]`,

then:

`χ²=(60−20)²/20+5·(12−20)²/20`

`=80+16=96`.

Since 96 exceeds 15.086, we reject the hypothesis of six equiprobable faces. However, a large statistic **does not pinpoint the cause**: it could be a wrong mapping, non-independent samples, or a hypothesis not matching real requirements.

## 5. Fair die vs. biased die

Standard generator in Java:

~~~java
int face = random.nextInt(6);
~~~

Under the `Random.nextInt(bound)` model, each integer in [0,bound) is drawn uniformly per the generator’s design. Empirically, we evaluate **actual code output** under a suitable model, without turning a statistical test into a perfection proof of the PRNG source.

Deliberately flawed generator:

~~~java
int face = random.nextInt(6) == 0
        ? 0
        : random.nextInt(6);
~~~

Probability analysis:

- The first branch occurs with probability 1/6 and returns face 0 directly.
- If the first branch is nonzero (probability 5/6), the program rolls again, where each face has probability 1/6.
- Therefore:

`P(face=0)=1/6+(5/6)(1/6)=11/36≈0.30556`.

For faces i=1..5:

`P(face=i)=(5/6)(1/6)=5/36≈0.13889`.

Sum `11/36+5·5/36=1`. Outputs are **always in 0..5** yet not uniform.

### Experiment with 120,000 rolls

N=120000, each face under H₀ has expected count E=20000. Under the Java program’s illustrative seed:

~~~text
dieFair counts=[20032, 20148, 19958, 19829, 19962, 20071] chi2=3.021 decision=PASS
dieBiased counts=[36547, 16623, 16734, 16539, 16896, 16661] chi2=16431.818 decision=REJECT
~~~

PASS means **fail to reject H₀ in this test**, not a perfection certificate for the algorithm. REJECT shows a huge deviation from H₀. Looking at individual outputs one by one, both algorithms look valid.

### Deviation in probability units

For p=1/6 and N=120000, the standard error of one face’s proportion under an independent binomial model is:

`SE=√[p(1−p)/N]≈0.001076`.

The actual bias of face 0 in the flawed generator, around 0.30556−0.16667≈0.13889, dwarfs SE. On the other hand, a generator biased by only a few tenths of a percent can be hard to spot if N is small; never pick N just by “a few runs looked even”.

## 6. Testing permutation distributions after Fisher–Yates shuffle

For m **distinct** elements, a uniform shuffle algorithm must assign each permutation probability:

`1/m!`.

**Standard Fisher–Yates:**

~~~text
SHUFFLE(a):
    for i = length(a)-1 down to 1:
        j = uniform integer in [0,i]
        swap(a[i],a[j])
~~~

At each step, position i receives one of the i+1 remaining elements equiprobably; afterward that position is never changed again. Probability of **each specific permutation** is:

`(1/m)·(1/(m−1))·…·(1/2)·1=1/m!`.

The key condition is that `j` is drawn **in [0,i]**, not [0,m−1] for every i.

### Counterexample of a broken shuffle

Common wrong algorithm:

~~~text
BAD_SHUFFLE(a):
    for i = 0 to length(a)-1:
        j = uniform integer in [0,length(a)-1]
        swap(a[i],a[j])
~~~

This algorithm **still preserves all elements**, yet does not ensure equal probabilities across permutations.

For m=3, there are **3³=27 equiprobable j choice sequences**. Each sequence leads to a permutation. We can **enumerate all 27 sequences exactly**, with zero simulation, to count how often each permutation occurs:

| Permutation | Count of j sequences | True probability |
| --- | ---: | ---: |
| [0,1,2] | 4 | 4/27 |
| [0,2,1] | 5 | 5/27 |
| [1,0,2] | 5 | 5/27 |
| [1,2,0] | 5 | 5/27 |
| [2,0,1] | 4 | 4/27 |
| [2,1,0] | 4 | 4/27 |

Uniformity requires each permutation to have probability 1/6=4.5/27. Because path counts per permutation are unequal, the flawed algorithm is **refuted by exact combinatorial reasoning**, not merely by a statistical test.

### Statistics over 120,000 simulations

For m=3, there are only 6 permutations, so all six groups are easy to count. Chi-square threshold df=5, α=1% remains 15.086.

~~~text
shuffleFair counts=[19948, 19873, 20196, 20268, 19763, 19952] chi2=9.377 decision=PASS
shuffleBiased counts=[17870, 22284, 21943, 22266, 17872, 17765] chi2=1409.359 decision=REJECT
badShuffleExactPaths=[4, 5, 5, 5, 4, 4]
~~~

In this small example, each permutation can be mapped to an **index 0..5** using Lehmer rank (factoradic). For large m, never allocate m! counters: memory explodes and many bins have expected counts below 5. Instead, test structured statistics such as element-at-position frequencies, first/last position distributions, permutation property distributions, or other combinatorial statistics, paired with an algorithm proof.

**Note:** checking only whether an element appears at each position near 1/m is **insufficient to prove uniform permutations**. A non-uniform distribution over m! permutations can still have completely balanced individual position marginals.

## 7. Per-draw distribution is uniform yet the sequence is still wrong

Consider a trivially simple generator:

~~~text
0,1,2,3,4,5,0,1,2,3,4,5,0,1,2,3,4,5,...
~~~

After 120,000 items, every face appears exactly 20,000 times:

`counts=[20000,20000,20000,20000,20000,20000]`.

The frequency chi-square statistic **equals 0**, matching six-group expectations perfectly. Yet the entire sequence is **completely deterministic and predictable**. Hence “uniform frequencies” cannot be equated with “independent outcomes”.

### Testing **non-overlapping** consecutive pairs

A simple dependence check groups draws into pairs:

`(X₀,X₁),(X₂,X₃),(X₄,X₅),…`.

Classify each component by **even/odd** parity, creating four pair categories:

- `EE`: even–even.
- `EO`: even–odd.
- `OE`: odd–even.
- `OO`: odd–odd.

If each X is a fair **and independent** die roll, each category has probability 1/4. With 120,000 draws, we get **60,000 non-overlapping pairs**, E=15,000 per category, chi-square approximately df=3, α=1% cutoff around **11.345**.

**Why must pairs be non-overlapping here?** Sliding pairs `(X₀,X₁),(X₁,X₂),…` share observations and are not independent. Mechanically applying an independent multinomial critical value would miscalibrate the p-value. Non-overlapping pairs keep the i.i.d. category assumption clean when the source is truly i.i.d.

With a suitable random generator:

~~~text
serialRandom counts=[14912, 14883, 15117, 15088] chi2=2.858 decision=PASS
~~~

With the periodic generator:

~~~text
periodicMarginal counts=[20000, 20000, 20000, 20000, 20000, 20000] chi2=0.000 decision=PASS
serialPeriodic counts=[0, 60000, 0, 0] chi2=180000.000 decision=REJECT
~~~

Because every pair in that cycle is **even→odd**, all 60,000 pairs fall into one bin. This shows **a perfect marginal distribution can coexist with severe dependence**.

### Limits of pair testing

A sequence can pass frequency and even/odd pair tests while hiding anomalies elsewhere (longer cycles, higher-order dependence). Thorough testing may require multi-lag autocorrelation, runs tests, bit-pattern tests, properties tailored to the algorithm consuming the numbers, and dedicated PRNG test suites.

A handful of distribution tests **are not cryptographic certifications**. `java.util.Random` is a PRNG for routine simulation, not an unpredictable secret source; security applications need generators like `SecureRandom` and proper security design.

## 8. Kolmogorov–Smirnov test for continuous distributions

Not every randomized algorithm returns finite integers. For a real variable `U` expected to be uniform on [0,1), the theoretical cumulative distribution function is:

`F(x)=0` if x<0,

`F(x)=x` if 0≤x≤1,

`F(x)=1` if x>1.

Draw N independent continuous observations and sort ascending:

`u_(1)≤u_(2)≤…≤u_(N)`.

**Two-sided one-sample Kolmogorov–Smirnov statistic:**

`D_N = max_i { i/N−u_(i), u_(i)−(i−1)/N }`.

D_N measures the maximum gap between the **empirical distribution function** and F(x). When H₀ is a completely specified continuous distribution, a standard asymptotic cutoff at **α≈0.01** is:

`D_critical≈1.63/√N`.

For N=20,000:

`1.63/√20000≈0.01153`.

### Two real-valued generators

- Fair generator: `U=random.nextDouble()`.
- Transformed generator: `V=U²`.

V always lies in [0,1), so range checks **miss the bug**. However:

`P(V≤v)=P(U≤√v)=√v`, for v∈[0,1].

This is **not** the uniform CDF `F(v)=v`; V clusters toward 0.

Java experiment with N=20,000:

~~~text
ksUniform D=0.00520 cutoff=0.01153 decision=PASS
ksSquare D=0.24934 cutoff=0.01153 decision=REJECT
~~~

Why is D for V large? The difference `√v−v` peaks at 1/4 when v=1/4, so for large N, empirical D approaches 0.25. The experiment yields ~0.24934, matching analytical prediction.

### Do not misapply KS out of context

- Standard one-sample KS cutoffs require a **continuous, completely known** reference distribution; discrete data with many ties alters p-value calibration.
- If parameters of F are estimated from the **same data**, standard KS critical values may no longer apply.
- For time-dependent sources, the distribution of D_N also shifts.
- N=20,000 and factor 1.63 are **asymptotic approximations**. When exact testing is needed for small samples or different structure, use exact distributions or appropriate Monte Carlo calibration.
- KS tests the marginal distribution, **not** independence; a separate sequence test layer is required.

## 9. Sample size, false positives, and test power

### 9.1. False positives (Type I error)

Setting significance level α=0.01 means: **if H₀ is true and test assumptions hold**, the probability of rejecting H₀ is roughly 1% for a pre-specified test. Thus **a completely correct algorithm can still report REJECT due to sampling noise**.

Do not wire a strict probabilistic threshold as a mandatory CI gate on every build with ever-changing seeds and treat every REJECT as a definite bug. You can keep fixed seeds as **regression fixtures**, gather additional statistics when a test flags an anomaly, and design an overall test policy accounting for false positives.

### 9.2. False negatives (Type II error)

When H₀ is false yet the test fails to reject, we get a **false negative**. Detection capability depends on:

- True bias magnitude (effect size).
- Sample size N.
- Whether the test statistic is sensitive to that error type.
- Significance level α.
- Independence, distributional, and stopping assumptions.

**Power** is the probability of rejecting H₀ when a specific alternative distribution holds: `power=1−β`. Increasing N improves detection of a fixed bias, at higher runtime cost.

### 9.3. Choosing N for desired precision

For an event of probability p, the empirical proportion `p̂` across N independent trials has:

`SE(p̂)=√[p(1−p)/N]`.

A standard normal-approximation 95% interval is:

`p̂ ± 1.96·√[p̂(1−p̂)/N]`,

when N is large enough and approximation conditions hold. For tiny probabilities or small N, **Wilson** intervals or exact binomial tests are usually better than this simple symmetric interval.

To achieve proportion precision on the order of δ at a given confidence level, sample cost typically scales as:

`N=Θ(1/δ²)`,

so cutting margin of error by 10× can require roughly 100× more samples. This guides test sizing rather than guaranteeing any single sample size catches every bug.

### 9.4. Multiple testing: avoiding p-hacking

If you run m independent tests, each at α=0.01, the probability of **at least one** false rejection when all H₀ hold is:

`1−(1−0.01)^m`.

For m=10, this is roughly **9.56%**. Dependent tests have different joint probabilities, yet cumulative false-positive risk still requires control.

One method to control family-wise error rate is **Bonferroni**: use cutoff α/m per test to cap total false-positive risk by α, even when tests are dependent.

**Especially never try multiple seeds until you find one that PASSes**, as that selects results after inspecting data. Seeds used for reproducibility must be fixed and recorded in advance.

## 10. Seeds, reproducibility, and randomness sources

### Fixed seeds for regression tests

`new Random(2026L)` yields a deterministic sequence per Java’s PRNG implementation. Running the same program with the same seed and call order reproduces results, aiding bug investigation.

For a multi-draw distribution test, **initialize Random once before the sampling loop**:

~~~java
Random random = new Random(2026L);
for (int t = 0; t < 120_000; t++) {
    int face = random.nextInt(6);
    // Record face.
}
~~~

**Never instantiate `new Random(2026L)` inside each iteration**, because you repeatedly pull the first element of the **exact same sequence**, yielding identical values rather than a sampling run.

### Reproducible seed is not absolute mathematical independence

A finite-state PRNG generates a deterministic sequence. Calling outputs “iid” in testing usually refers to the **intended statistical model** of the generated stream. When an algorithm requires theoretical probability guarantees, proofs must begin from the chosen **random bits/PRNG model**, not merely from a test suite passing.

### Regression testing vs. exploratory testing

- **Regression:** fixed seed, specific output or checksum, verifying invariants and known bug scenarios.
- **Distribution test:** pre-specified seed, large enough N, reported statistic and cutoff; must tolerate Type I error possibilities.
- **Exploratory testing:** run multiple seeds to uncover execution bugs, log failing seeds, without cherry-picking only passing seeds to certify distribution quality.

Some systems run many threads concurrently. Avoid accidentally giving multiple threads the **same seed and identical operation order**, which duplicates data and breaks statistical independence assumptions.

## 11. Java 17+ code: testing discrete, permutation, independence, and continuous distributions

The demo uses reproducible checks, cleanly separating **statistics**, **combinatorial oracles**, and **threshold decisions**.

- Die: counts 120,000 draws 0..5; chi-square df=5 with cutoff 15.086.
- Fisher–Yates and wrong shuffle: encodes all six m=3 permutations; chi-square df=5.
- Independent enumeration of all **27 paths** of the wrong shuffle; this is an **exact distribution proof**, not a random test.
- Periodic sequence: tests face counts and **non-overlapping** even/odd pairs, chi-square df=3 with cutoff 11.345.
- KS: 20,000 real values on [0,1), statistic D and asymptotic cutoff.
- Functional tests: every roll in 0..5, fixed seed replays sequence, shuffle always yields a permutation.
- Verifies the chi-square formula using counts with a known exact answer.

Syntax and APIs target **JDK 17+**. Save as **`DistributionTestingDemo.java`**.

### Complete source code

~~~java
import java.util.Arrays;
import java.util.Locale;
import java.util.Random;

public class DistributionTestingDemo {
    static final int TRIALS = 120_000;
    static final int CONTINUOUS_SAMPLES = 20_000;

    // Chi-square upper 1% critical values: df=5 and df=3.
    static final double CHI6_1_PERCENT = 15.086;
    static final double CHI4_1_PERCENT = 11.345;

    @FunctionalInterface
    interface IntSampler {
        int sample(Random random);
    }

    static int fairDie(Random random) {
        return random.nextInt(6);
    }

    static int biasedDie(Random random) {
        return random.nextInt(6) == 0
                ? 0 : random.nextInt(6);
    }

    static int[] histogram(
            long seed, int draws, int categories,
            IntSampler sampler) {
        if (draws <= 0 || categories < 2) {
            throw new IllegalArgumentException(
                    "Invalid histogram dimensions");
        }
        int[] counts = new int[categories];
        Random random = new Random(seed);
        for (int t = 0; t < draws; t++) {
            int value = sampler.sample(random);
            if (value < 0 || value >= categories) {
                throw new AssertionError("Sample out of range");
            }
            counts[value]++;
        }
        return counts;
    }

    static double chiSquareUniform(int[] counts) {
        if (counts == null || counts.length < 2) {
            throw new IllegalArgumentException("Invalid categories");
        }
        long total = 0L;
        for (int v : counts) {
            if (v < 0) throw new IllegalArgumentException(
                    "Negative frequency");
            total += v;
        }
        double expected = (double) total / counts.length;
        if (expected < 5.0) {
            throw new IllegalArgumentException(
                    "Expected count too small for this test");
        }
        double statistic = 0.0;
        for (int v : counts) {
            double delta = v - expected;
            statistic += delta * delta / expected;
        }
        return statistic;
    }

    static boolean reject(double statistic, double cutoff) {
        return statistic > cutoff;
    }

    static void showChi(String name, int[] counts,
            double cutoff, boolean expectedReject) {
        double statistic = chiSquareUniform(counts);
        boolean actualReject = reject(statistic, cutoff);
        if (actualReject != expectedReject) {
            throw new AssertionError(
                    "Unexpected fixed-seed fixture: " + name);
        }
        System.out.printf(Locale.ROOT,
                "%s counts=%s chi2=%.3f decision=%s%n",
                name, Arrays.toString(counts), statistic,
                actualReject ? "REJECT" : "PASS");
    }

    static void swap(int[] a, int i, int j) {
        int t = a[i];
        a[i] = a[j];
        a[j] = t;
    }

    // Correct Fisher-Yates: each remaining position is chosen
    // exactly once with an appropriate uniform bound.
    static int[] fairShuffleThree(Random random) {
        int[] a = {0, 1, 2};
        for (int i = a.length - 1; i > 0; i--) {
            int j = random.nextInt(i + 1);
            swap(a, i, j);
        }
        return a;
    }

    // Deliberately biased: chooses j from the full range
    // at every i, even after earlier swaps.
    static int[] biasedShuffleThree(Random random) {
        int[] a = {0, 1, 2};
        for (int i = 0; i < a.length; i++) {
            int j = random.nextInt(a.length);
            swap(a, i, j);
        }
        return a;
    }

    // Lehmer rank of a permutation of 0..n-1.
    // The demo calls it only with valid n=3 permutations.
    static int permutationRank(int[] a) {
        int rank = 0;
        for (int i = 0; i < a.length; i++) {
            int smallerToRight = 0;
            for (int j = i + 1; j < a.length; j++) {
                if (a[j] < a[i]) smallerToRight++;
            }
            rank = rank * (a.length - i) + smallerToRight;
        }
        return rank;
    }

    static boolean isPermutationThree(int[] a) {
        if (a.length != 3) return false;
        int[] sorted = a.clone();
        Arrays.sort(sorted);
        return Arrays.equals(sorted, new int[]{0, 1, 2});
    }

    static int[] permutationHistogram(
            long seed, boolean biased) {
        int[] counts = new int[6]; // 3! = 6
        Random random = new Random(seed);
        for (int t = 0; t < TRIALS; t++) {
            int[] p = biased
                    ? biasedShuffleThree(random)
                    : fairShuffleThree(random);
            if (!isPermutationThree(p)) {
                throw new AssertionError(
                        "Shuffle did not preserve elements");
            }
            counts[permutationRank(p)]++;
        }
        return counts;
    }

    // Analytic oracle: enumerate 3^3=27 equally likely
    // random-choice paths for the deliberately broken code.
    static int[] exactBadShufflePaths() {
        int[] counts = new int[6];
        for (int j0 = 0; j0 < 3; j0++) {
            for (int j1 = 0; j1 < 3; j1++) {
                for (int j2 = 0; j2 < 3; j2++) {
                    int[] a = {0, 1, 2};
                    swap(a, 0, j0);
                    swap(a, 1, j1);
                    swap(a, 2, j2);
                    counts[permutationRank(a)]++;
                }
            }
        }
        return counts;
    }

    // Under iid uniform dice, non-overlapping pairs of
    // parity results form 4 equally likely categories.
    // Avoid overlapping pairs when calibrating with
    // the ordinary multinomial chi-square cutoff.
    static int[] parityPairs(long seed, boolean periodic) {
        int[] counts = new int[4];
        Random random = new Random(seed);
        for (int i = 0; i < TRIALS; i += 2) {
            int first = periodic
                    ? i % 6 : random.nextInt(6);
            int second = periodic
                    ? (i + 1) % 6 : random.nextInt(6);
            int category = (first & 1) * 2 + (second & 1);
            counts[category]++;
        }
        return counts;
    }

    static int[] periodicMarginal() {
        int[] counts = new int[6];
        for (int i = 0; i < TRIALS; i++) {
            counts[i % 6]++;
        }
        return counts;
    }

    // One-sample two-sided KS statistic for U[0,1].
    // A square transform is deliberately NOT uniform.
    static double ksUniform(long seed, int n,
            boolean squareValues) {
        if (n <= 0) throw new IllegalArgumentException("n<=0");
        Random random = new Random(seed);
        double[] values = new double[n];
        for (int i = 0; i < n; i++) {
            double u = random.nextDouble();
            values[i] = squareValues ? u * u : u;
        }
        Arrays.sort(values);
        double d = 0.0;
        for (int i = 0; i < n; i++) {
            double above = (i + 1.0) / n - values[i];
            double below = values[i] - (double) i / n;
            d = Math.max(d, Math.max(above, below));
        }
        return d;
    }

    static void showKs(String name, double statistic,
            double cutoff, boolean expectedReject) {
        boolean actualReject = reject(statistic, cutoff);
        if (actualReject != expectedReject) {
            throw new AssertionError(
                    "Unexpected KS fixed-seed fixture: " + name);
        }
        System.out.printf(Locale.ROOT,
                "%s D=%.5f cutoff=%.5f decision=%s%n",
                name, statistic, cutoff,
                actualReject ? "REJECT" : "PASS");
    }

    static void elementaryChecks() {
        // A validity check that BOTH samplers pass.
        Random fair = new Random(7L);
        Random biased = new Random(7L);
        for (int i = 0; i < 10_000; i++) {
            int a = fairDie(fair);
            int b = biasedDie(biased);
            if (a < 0 || a >= 6 || b < 0 || b >= 6) {
                throw new AssertionError("Range check failed");
            }
        }
        System.out.println(
                "rangeInvariant fair=true biased=true");

        Random first = new Random(99L);
        Random second = new Random(99L);
        for (int i = 0; i < 1_000; i++) {
            if (first.nextInt() != second.nextInt()) {
                throw new AssertionError(
                        "Same seed not reproducible");
            }
        }
        System.out.println("fixedSeedRepeat=PASS");

        int[] analytical = {60, 12, 12, 12, 12, 12};
        double expectedChi = 96.0;
        if (Math.abs(chiSquareUniform(analytical)
                - expectedChi) > 1e-12) {
            throw new AssertionError("Incorrect chi-square");
        }
        System.out.println("analyticChi2=96.000");
    }

    public static void main(String[] args) {
        elementaryChecks();

        showChi("dieFair",
                histogram(2026L, TRIALS, 6,
                        DistributionTestingDemo::fairDie),
                CHI6_1_PERCENT, false);
        showChi("dieBiased",
                histogram(2026L, TRIALS, 6,
                        DistributionTestingDemo::biasedDie),
                CHI6_1_PERCENT, true);

        showChi("shuffleFair",
                permutationHistogram(2027L, false),
                CHI6_1_PERCENT, false);
        showChi("shuffleBiased",
                permutationHistogram(2027L, true),
                CHI6_1_PERCENT, true);

        int[] exact = exactBadShufflePaths();
        if (!Arrays.equals(
                exact, new int[]{4, 5, 5, 5, 4, 4})) {
            throw new AssertionError(
                    "Incorrect exhaustive shuffle oracle");
        }
        System.out.println("badShuffleExactPaths="
                + Arrays.toString(exact));

        showChi("periodicMarginal",
                periodicMarginal(),
                CHI6_1_PERCENT, false);
        showChi("serialRandom",
                parityPairs(2028L, false),
                CHI4_1_PERCENT, false);
        showChi("serialPeriodic",
                parityPairs(2028L, true),
                CHI4_1_PERCENT, true);

        double cutoff = 1.63
                / Math.sqrt(CONTINUOUS_SAMPLES);
        showKs("ksUniform",
                ksUniform(2026L, CONTINUOUS_SAMPLES, false),
                cutoff, false);
        showKs("ksSquare",
                ksUniform(2026L, CONTINUOUS_SAMPLES, true),
                cutoff, true);
    }
}
~~~

### Compile, run, and expected output

~~~bash
javac -encoding UTF-8 DistributionTestingDemo.java
java DistributionTestingDemo
~~~

The program uses `Random` with fixed seeds, so these frequencies are **concrete reproducible results** from the same code and call sequence. PASS/REJECT lines are **per-test decisions**, not “absolute truth/bug status of the entire software”.

~~~text
rangeInvariant fair=true biased=true
fixedSeedRepeat=PASS
analyticChi2=96.000
dieFair counts=[20032, 20148, 19958, 19829, 19962, 20071] chi2=3.021 decision=PASS
dieBiased counts=[36547, 16623, 16734, 16539, 16896, 16661] chi2=16431.818 decision=REJECT
shuffleFair counts=[19948, 19873, 20196, 20268, 19763, 19952] chi2=9.377 decision=PASS
shuffleBiased counts=[17870, 22284, 21943, 22266, 17872, 17765] chi2=1409.359 decision=REJECT
badShuffleExactPaths=[4, 5, 5, 5, 4, 4]
periodicMarginal counts=[20000, 20000, 20000, 20000, 20000, 20000] chi2=0.000 decision=PASS
serialRandom counts=[14912, 14883, 15117, 15088] chi2=2.858 decision=PASS
serialPeriodic counts=[0, 60000, 0, 0] chi2=180000.000 decision=REJECT
ksUniform D=0.00520 cutoff=0.01153 decision=PASS
ksSquare D=0.24934 cutoff=0.01153 decision=REJECT
~~~

### Reading the output statistically

**rangeInvariant:** even the biased generator returns values in 0..5; per-run validity checks miss distributional bugs.

**fixedSeedRepeat:** two Java Random objects with identical seeds and call counts produce identical sequences. This is a **reproducibility** mechanism, not a proof of random independence.

**analyticChi2:** uses `[60,12,12,12,12,12]` to verify the statistic formula gives exact 96, independent of any RNG.

**dieFair / dieBiased:** compares six-face distributions. The wrong generator is caught even though every element is valid.

**shuffleFair / shuffleBiased:** compares the six three-element permutations. Both always produce valid permutations, yet only standard Fisher–Yates has the equiprobable proof.

**badShuffleExactPaths:** enumerates all 27 random-choice sequences of the broken shuffle, showing bias **deterministically**, independent of seeds or statistics.

**periodicMarginal:** a completely deterministic sequence has perfectly balanced counts with chi-square 0; hence single-frequency tests alone are insufficient.

**serialRandom / serialPeriodic:** classifies **non-overlapping pairs** by parity. The periodic generator produces 60,000 even→odd pairs with statistic 180,000, while the PRNG sample at the demo seed is not rejected.

**ksUniform / ksSquare:** KS measures CDF deviation. Squaring uniform numbers yields CDF `√x`, visibly biased even though values remain in [0,1).

### Why does the code not test all permutations for large m?

For m=3, `m!=6` bins are easy to count. For m=10 there are `10!=3,628,800` permutations, and for m=20 the bin count is astronomical. Counting every permutation becomes infeasible or leaves tiny expected counts per bin. Instead, check efficiently testable properties such as:

- Frequency of element i landing at position j.
- First or last position distributions.
- Distributions of representative permutation features.
- Independence/dependence across calls.
- Combinatorial proof of Fisher–Yates step by step.

Remember: summary statistics can **miss certain biases**, so they are supplementary sensors, not replacements for a uniformity proof.

## 12. Computational cost and limitations

### Discrete histograms

For N samples and k categories:

- **Time:** O(N+k), excluding per-sample generation cost.
- **Space:** O(k).
- **Chi-square statistic:** O(k) after counting.

### Permutation distributions

If shuffling m elements takes O(m), N trials cost O(Nm). Counting all permutations directly needs O(m!) space and fits only **very small m**. The demo uses m=3, so overall time is O(N) in N.

### Even/odd pair testing

N rolls are grouped into N/2 non-overlapping pairs; uses four counters, O(N) time, O(1) auxiliary space. Being deliberately non-overlapping avoids introducing **grouping-induced dependence** when using the simple multinomial chi-square cutoff.

### KS for N continuous samples

Requires sorting N values:

- **Time:** O(N log N) due to sorting (after O(N) draws).
- **Space:** O(N) to hold values before sorting, plus internal sort space.

For massive streaming data, histograms/quantile sketches or other CDF approximations can be used; however, error and cutoff calibration must be clearly defined rather than calling every approximation an exact KS test.

### Technical issues

- If N is huge, `int` counters can overflow; use `long` counts when exceeding 2³¹−1.
- When computing χ², convert to `double` before dividing to avoid truncating decimals via integer division.
- Avoid arbitrary `random.nextInt() % 6`: remainders on negative numbers in Java can be negative, and careless modulo mapping creates bias. Use `nextInt(6)`.
- Avoid `Math.abs(random.nextInt())` to get nonnegative numbers because `Math.abs(Integer.MIN_VALUE)` stays negative.
- If swapping in `SecureRandom` for security requirements, also evaluate entropy source/quality under specialized standards; passing chi-square/KS is not cryptographic proof.

## 13. When the target distribution is non-uniform

Not every randomized algorithm aims for a **uniform distribution**. For example, weighted item selection:

`p=[0.1,0.2,0.7]`.

Then use expected counts:

`E_i=N p_i`,

and statistic:

`χ²=Σ_i (O_i−Np_i)²/(Np_i)`.

**Do not** test a `[0.1,0.2,0.7]` generator against uniform 1/3 probabilities and conclude it is buggy upon rejection. The reference distribution must come from the **specification**.

Extended scenarios:

- **Reservoir sampling k of n elements:** each element has inclusion probability `k/n` when sampling subsets uniformly without replacement. Because “element i is picked” events are dependent (each sample contains exactly k elements), do not apply a simple multinomial model to inclusion counts as if only one outcome happened per trial. For small n, all `C(n,k)` subsets can be enumerated, or use appropriate test formulas.
- **Randomized quicksort:** sorted output must be right **on every single run**; checking comparison-count/runtime distributions helps spot pivot bias yet does not prove expected complexity across all inputs.
- **Monte Carlo algorithms with error probability:** design tests for **failure rate** over a defined class of inputs; one successful run does not confirm guarantees like 99%.
- **Las Vegas algorithms:** output must be right on every termination; the random variable is typically **running time**, so check runtime/tail distributions and expected cost alongside correctness invariants.
- **Simulating normal or Poisson distributions:** use the matching reference distribution with problem parameters, test, and calibration; never apply standard continuous KS to discrete Poisson data without adjusting calibration.

## 14. Analyzing a REJECT result properly

When a distribution test reports REJECT:

1. **Save seed, N, source code, statistic, cutoff, JDK version, and execution environment.**
2. Review H₀ and bin assignment: do they match the specification?
3. Check sample validity and whether counters overflowed or misindexed.
4. Determine whether samples are independent by design, or if the algorithm shares state across trials.
5. Isolate the RNG-to-outcome mapping and inspect logic: `nextInt` bounds, modulo bias, shuffle loop bounds, weight division.
6. Run complementary checks for corroborating evidence: marginal, serial, chi-square, KS, combinatorial analysis.
7. Check **significance level and number of tests**; one REJECT from a valid test can still be a false positive, especially across many tests.
8. Search for a **small provable counterexample**, like the 27 paths of the broken shuffle.
9. After fixing, keep the regression test that caught the bug and re-test distribution using pre-registered parameters rather than cycling seeds until PASS.
10. Report honestly: “rejected at α=1% under i.i.d. assumption”, “not rejected”, or “test uncalibrated”, avoiding extreme claims like “proven perfectly random”.

### Organizing automated tests well

- **Non-probabilistic unit tests:** values in range; permutations lose/add zero elements; constraints met; seeds passed properly; small combinatorial oracles.
- **Statistical regression tests:** test with fixed pre-registered seed/sample-size/cutoff, logging statistics and minimizing false alarms.
- **Deeper quality testing:** run multiple seeds under a statistical plan adjusting α, testing dependence models, tail distributions, and entropy quality if truly required.
- **Proofs:** for well-structured algorithms like Fisher–Yates, use the 1/m! probability proof as the primary foundation.

## 15. Common mistakes

1. Running once and claiming the generator is right.
2. Checking only range 0..k−1 without checking distribution.
3. Checking only that shuffle output is a permutation without checking equiprobability.
4. Shuffling with j in [0,m−1] at every step and thinking it equals Fisher–Yates.
5. Failing to state H₀ before collecting samples.
6. Using uniform statistics for a generator with a **non-uniform** target distribution.
7. Comparing frequency differences against arbitrary thresholds ignoring N.
8. Forgetting χ² divides squared deviations by expected counts Eᵢ.
9. Using integer division and truncating decimals.
10. Applying χ² approximation when Eᵢ is very small without adjustment.
11. Using df=k−1 when parameters were estimated from the same sample without adjustment.
12. Failing to check the sample independence assumption.
13. Feeding **overlapping** pairs into an i.i.d. multinomial test without calibration.
14. Seeing uniform face counts and concluding the sequence is independent.
15. Testing only parity or one summary metric, missing other biases.
16. Counting all permutations for large m, causing m! blowup.
17. Not knowing standard one-sample KS applies to continuous reference distributions.
18. Applying the same KS cutoff to discrete data with many ties without adjustment.
19. Estimating parameters from the sample and comparing against standard KS cutoffs.
20. Confusing p-value with the probability H₀ is true.
21. Confusing failing to reject H₀ with proving H₀ true.
22. Confusing one rejection of H₀ with absolute proof of a bug.
23. Ignoring false-positive rate across multiple tests.
24. Running many seeds and **keeping only passing seeds**.
25. Reinitializing the RNG with the same seed **inside each iteration**, repeating the initial draw.
26. Failing to log the seed when a random test fails.
27. Using `Random` as a cryptographic security source.
28. Using modulo with negative random numbers and causing out-of-range outputs.
29. Using `Math.abs(Integer.MIN_VALUE)` unaware it stays negative.
30. Skipping sample size and effect-size assumptions when choosing N.
31. Calling a frequency test a full independence test.
32. Using a fixed seed in regression and treating one PASS as general proof.
33. Failing to combine statistical tests with per-sample functional tests.
34. Using random testing instead of proving an algorithm when exact proof is possible.
35. Confusing “right distribution” with “good result on every input” for randomized algorithms.
36. Failing to report statistical conditions and limits when announcing PASS/REJECT.

## 16. Exercises with solutions

**Exercise 1.** Is a die always returning numbers in 0..5 guaranteed uniform? **Answer:** no; range checks do not check probabilities.

**Exercise 2.** Does a valid shuffle output `[0,1,2]` prove the shuffle is uniform? **Answer:** no; a valid permutation could be favored.

**Exercise 3.** What is H₀ when testing a fair die? **Answer:** `P(X=i)=1/6` for all i=0..5.

**Exercise 4.** N=120000 and k=6, what is the expected count per face? **Answer:** 20000.

**Exercise 5.** Formula for Pearson chi-square? **Answer:** `Σ(Oᵢ−Eᵢ)²/Eᵢ`.

**Exercise 6.** With six bins, normal degrees of freedom when probabilities are known? **Answer:** k−1=5.

**Exercise 7.** With `counts=[20,20,20,20,20,20]`, what is chi-square? **Answer:** 0.

**Exercise 8.** With `counts=[60,12,12,12,12,12]`, what is chi-square? **Answer:** 96.

**Exercise 9.** Does chi-square=96 exceed cutoff 15.086? **Answer:** yes, reject H₀ at α=1% under test assumptions.

**Exercise 10.** Does PASS at α=1% prove the generator is perfectly uniform? **Answer:** no, only that H₀ was not rejected.

**Exercise 11.** What is false-positive risk? **Answer:** rejecting H₀ even when H₀ is true, with probability near the significance level when assumptions hold.

**Exercise 12.** Why does increasing N help detect small biases? **Answer:** SE of proportions shrinks as `1/√N`, making the same true bias stand out more clearly from noise.

**Exercise 13.** In Fisher–Yates, what range is j drawn from at step i? **Answer:** uniform integer in [0,i].

**Exercise 14.** With m distinct elements, what is the probability of each permutation under standard Fisher–Yates? **Answer:** `1/m!`.

**Exercise 15.** For m=3, how many permutations exist? **Answer:** 3!=6.

**Exercise 16.** For m=3, how many choice paths does the broken shuffle picking j in [0,2] in all three steps have? **Answer:** 3³=27.

**Exercise 17.** Why cannot 27 equiprobable paths be split equally across six permutations in integer counts? **Answer:** 27/6=4.5 is non-integer; this signals bias if each path leads to one permutation.

**Exercise 18.** Exact distribution of the broken n=3 shuffle by rank 0..5? **Answer:** path counts `[4,5,5,5,4,4]` out of 27.

**Exercise 19.** What are the marginal frequencies of a periodic 0..5 sequence when N is divisible by 6? **Answer:** perfectly uniform.

**Exercise 20.** Is that periodic sequence independent over time? **Answer:** no; each next value is determined by the previous one.

**Exercise 21.** With 120000 rolls, how many non-overlapping pairs are formed? **Answer:** 60000.

**Exercise 22.** With independent uniform parity, what are the probabilities of EE,EO,OE,OO? **Answer:** 1/4 each.

**Exercise 23.** Why avoid directly feeding overlapping pairs into an i.i.d. multinomial cutoff? **Answer:** pairs share observations, violating independence assumed for simple cutoff calibration.

**Exercise 24.** What does KS compare? **Answer:** the empirical distribution function against the theoretical CDF.

**Exercise 25.** For uniform U on [0,1), what is the CDF of V=U² on [0,1]? **Answer:** `F_V(v)=√v`.

**Exercise 26.** Does V still lie in [0,1)? **Answer:** yes, yet it is no longer uniformly distributed.

**Exercise 27.** Maximum difference of `√v−v` on [0,1]? **Answer:** 1/4 at v=1/4.

**Exercise 28.** Approximate 1% KS cutoff for N=20000? **Answer:** `1.63/√20000≈0.01153`.

**Exercise 29.** Why are fixed seeds helpful? **Answer:** to replay PRNG call sequences and bugs in regression tests.

**Exercise 30.** Why should you avoid initializing the RNG with the same seed on every draw? **Answer:** repeats the first element of the same sequence, breaking the intended independent distribution model.

**Exercise 31.** Ten independent tests, each at α=1%, probability of at least one false positive? **Answer:** `1−0.99¹⁰≈9.56%`.

**Exercise 32.** What threshold does Bonferroni use for m tests to cap family-wise error ≤α? **Answer:** α/m for each test.

**Exercise 33.** With weighted selection p=[0.1,0.2,0.7], against what expected counts must you test? **Answer:** `[0.1N,0.2N,0.7N]`, not N/3 per bin.

**Exercise 34.** In reservoir sampling k out of n elements, what is the probability an element is selected under uniform sampling? **Answer:** k/n.

**Exercise 35.** Does passing chi-square verify an RNG is secure? **Answer:** no; cryptographic properties require other standards/assumptions, and `Random` is not a cryptographic PRNG.

**Exercise 36.** In a real project, when a statistical test REJECTs, what should you do first? **Answer:** save seed, data, cutoff, N, and verify H₀/independence assumptions before editing code or changing seeds.

## 17. End-of-lesson checklist

1. Have you clearly stated which quantity must be random, and under **which distribution**?
2. Have per-output invariants been checked **separately from distribution**?
3. Were H₀ and H₁ stated before running statistics?
4. Were α, N, seed, and binning chosen before seeing results?
5. Are expected counts per bin large enough for the chi-square approximation?
6. Were the right degrees of freedom chosen for the reference model?
7. Do trials satisfy the test’s independence/identically-distributed assumptions?
8. For serial tests, did you avoid overlapping pairs under a simple i.i.d. multinomial model?
9. For small-m shuffles, did you count all m! permutations and verify combinatorics when feasible?
10. For large m, did you choose structural statistics avoiding an m! counter explosion?
11. Did you combine marginal distribution tests with time-dependence checks when needed?
12. For continuous data, did you choose an appropriate test like KS and know its calibration conditions?
13. For non-uniform distributions, did you use expected counts `Npᵢ` matching the specification?
14. Have you distinguished “failing to reject H₀” from “proving H₀ true”?
15. Have you accounted for false positives from multiple tests and p-hacking risks?
16. Was N chosen based on the effect size to detect, not just runtime convenience?
17. Are seed, sample count, statistic, cutoff, and program version logged for replay?
18. Did you avoid recreating an RNG with the same seed inside each trial?
19. Did you avoid `nextInt()%bound` / `Math.abs(Integer.MIN_VALUE)` when generating bounded integers?
20. Have simulation PRNGs been distinguished from security RNGs and their certification standards?
21. When a test REJECTs, do you investigate with independent oracles / combinatorial analysis?
22. For Monte Carlo/Las Vegas tasks, did you test the right failure-probability/runtime quantity rather than an unrelated uniform test?

**Key takeaway:** a single right run is not enough for randomized algorithms. Check **validity**, **target distribution**, and **dependence** using tests suited to assumptions, sample size, and sensitivity. Use **fixed seeds** for replay, never choosing seeds after inspecting PASS/REJECT. A passing test only means **statistical evidence is not yet strong enough to reject the hypothesis**; whenever an algorithm like Fisher–Yates can be proved via exact probability reasoning, use the proof as your foundation and distribution testing as a tool to catch implementation bugs.
