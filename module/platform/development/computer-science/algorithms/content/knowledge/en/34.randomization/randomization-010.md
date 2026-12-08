# Seed Selection, Reproducibility, and Risks of Biased Distributions

In **randomized algorithms**, a seed is the value used to initialize a pseudorandom number generator — a **PRNG**. Seeds let you replay a process involving random choices: pivot selection, shuffling, sampling, simulation, or Monte Carlo checks. However, **reproducibility**, **uniform distribution**, **independence under the model**, and **unpredictability** are distinct properties. A seemingly random-looking seed cannot fix biased sampling caused by a broken formula.

This lesson belongs to the **Randomization** group in **Computer Science Algorithms**. Its primary goals are choosing seeds by purpose, ensuring reproducibility, understanding distribution bias risks from reseeding, modulo division, bit selection, and flawed shuffles; managing multiple streams, interpreting output statistics, and choosing appropriate sources for security. The lesson uses **Java 17**, explains bounded draws, `Random`, `SplittableRandom`, `ThreadLocalRandom`, `SecureRandom`, and includes a complete example with **stdout cross-checked against an independent integer model**.

## 1. Seed, state, and entropy

A PRNG maintains internal state `S_t` and updates via a deterministic rule:

\[
S_{t+1}=F(S_t),\qquad R_t=G(S_t).
\]

The seed is transformed into initial state `S_0`. Given the same PRNG type, seed, data, and **same order and arguments of calls**, it typically emits the exact same output sequence.

**Entropy** measures the true uncertainty of a source. A seed stored in a 64-bit `long` **does not automatically hold 64 bits of entropy**: if the seed comes from one of 1,000 guessable timestamps, uncertainty is at most about `log₂(1000)≈9.97` bits. **Min-entropy** evaluates the probability of the single most guessable value and is one way to assess a source against an attacker.

Distinguish:

| Property | Meaning | Does not imply |
| --- | --- | --- |
| Reproducibility | Exact decision sequence can be regenerated | Unpredictability |
| Uniformity | Each choice has its target probability | Truly independent sequence |
| Independence | Subsequent choices do not violate probability assumptions about prior ones | Seed is secret |
| Seed entropy | Uncertainty of the seed source | Storage type bit width |
| CSPRNG | Designed to resist output prediction | Every algorithm mapping its output is right |
| Algorithm correctness | Decision invariants and distributions satisfy requirements | A nice-looking histogram suffices |

A physical source (TRNG) can contribute entropy, yet raw output may still be biased; a CSPRNG expands a properly seeded state into hard-to-predict output without measuring physical noise for every byte. **Picking the right API does not replace proving the algorithm correct.**

## 2. When are fixed seeds useful?

In an example or unit test:

~~~java
Random r = new Random(2026L);
int first = r.nextInt(10);
int second = r.nextInt(10);
~~~

With Java 17’s `java.util.Random`, `first=9`, `second=0`. A fresh `Random` instance with the same seed and call schedule returns those exact two results. The 12 draws in the program at the end of this lesson:

~~~text
seed=2026
sequence10=[9, 0, 7, 0, 9, 8, 3, 6, 4, 8, 9, 9]
replaySame=true
~~~

Fixed seeds are ideal for **reproducing bugs**, comparing two code versions, building examples with verifiable stdout, and controlled benchmarks. Yet recording only the seed **is insufficient** to replay if you change:
- Generator type, algorithm, or library/JDK version.
- Bounds or number of `nextInt` calls, even one call in a side branch.
- Input data or processing order.
- How streams are partitioned across tasks/workers or multithreaded call schedules.

Log **generator + seed + input + call order + stream partitioning + version**. For randomized Quicksort, the seed changes pivot paths and cost, yet **the final array must still be sorted accurately**. For Monte Carlo, the estimate itself can vary across seeds: replaying one run and generating a fresh run are two different goals.

## 3. The bug of reseeding inside a loop

Broken code trying to make six distinct draws:

~~~java
for (int i = 0; i < 6; i++) {
    int x = new Random(2026L).nextInt(6);
}
~~~

Each iteration constructs an RNG **in the exact same initial state** and pulls only its first element. Result:

~~~text
reseedEachDraw=[5, 5, 5, 5, 5, 5]
~~~

Using a single stream:

~~~java
Random rng = new Random(2026L);
for (int i = 0; i < 6; i++) {
    int x = rng.nextInt(6);
}
~~~

Yields:

~~~text
continuousDraws6=[5, 4, 1, 0, 3, 4]
~~~

Do not think those six numbers are six fresh sources of physical entropy: the PRNG remains deterministic, merely advancing its state sequentially. Using timestamps as seeds inside each iteration is also risky: two instantiations can hit the same clock tick or yield guessable seeds. This warning targets **deliberately reseeding from weak/identical values**, not claiming every default `new Random()` always collides.

## 4. `java.util.Random` has a 48-bit state

In Java 17, `Random` uses a linear congruential generator:

\[
S_0=(\text{seed}\oplus25214903917)\ \&\ (2^{48}-1)
\]

\[
\boxed{S_{t+1}=(25214903917S_t+11)\bmod2^{48}.}
\]

The seed is a `long`, yet state holds only the **low 48 bits**, so two seeds differing by a multiple of `2^{48}` share the **exact same initial state**:

~~~text
2026
2026 + 2^48 = 281474976712682
~~~

Two `Random` objects initialized with these seeds emit identical sequences given the same call schedule. This lesson verifies `seedPlus2pow48Same=true` and checks 128 seed pairs.

**Do not generalize** this 48-bit property to every PRNG. Likewise, two different non-colliding seeds **do not automatically prove statistical independence**, as streams can still exhibit correlation.

## 5. Table for choosing sources and seeds

| Purpose | Sensible approach | Avoid |
| --- | --- | --- |
| Unit tests / bug regression | `new Random(fixedSeed)` | Resetting Random every iteration |
| README examples | Fixed seed, bounds, and call order | Printing stdout from an unnamed PRNG |
| Randomized benchmarks | Multiple seeds and inputs, report all results | Publishing only the fastest seed |
| Simulation | Master seed and structured stream rules | Treating 100 runs with same seed as 100 independent samples |
| Parallel simulation | Partition streams by stable task ID, with logging | Relying on thread scheduler order to assign draws |
| Tokens / keys / secrets | SecureRandom or standard crypto APIs | Guessable Random(seed) or timestamps |
| Systems with adversarial input | Analyze threat model and worst-case | Assuming a public seed protects the algorithm |

**Seed 0** is not inherently “bad” for regression testing. A huge `long` seed also does not inherently carry high entropy or security.

## 6. Modulo bias: distribution error in the mapping step

Suppose we need to select `j∈\{0,\ldots,b-1\}` with probability `1/b`. The following is usually wrong:

~~~java
int j = rng.nextInt() % b;
~~~

Since `nextInt()` can be negative, Java’s `%` can return negative results. `Math.abs(nextInt())%b` also fails on `Integer.MIN_VALUE`, because `Math.abs(Integer.MIN_VALUE)` stays negative. `Math.floorMod` only makes the remainder nonnegative, **failing to guarantee uniformity** when the source range size is not divisible by b.

### Exact counterexample 8→6

Suppose x is drawn uniformly from 0..7; return `x%6`:

| x | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| x%6 | 0 | 1 | 2 | 3 | 4 | 5 | 0 | 1 |

Buckets 0,1 have **2 preimages**, probability **2/8=1/4** each; buckets 2,3,4,5 have **1 preimage**, probability **1/8**. Uniform target across 6 buckets is **1/6**. The first two buckets have **twice** the probability of the other four.

This bias comes from the **mapping step**, not from the seed or PRNG. Even a perfect 8-value source produces biased outcomes.

### Rejection sampling

Given a uniform source over N values and b target buckets, set `L=N-(N mod b)`. Draw x in [0,N); if `x≥L`, **reject and redraw**; otherwise return x%b. Within the acceptance range there are exactly `L/b` preimages per bucket, giving probability **1/b** for each bucket.

For N=8,b=6: accept 0..5, reject 6,7.

In Java 17, use the bounded API instead of manual modulo:

~~~java
int j = rng.nextInt(bound);  // 0 <= j < bound
~~~

For `bound>0`, `Random.nextInt(bound)` uses an appropriate mechanism (rejection when needed) to avoid this modulo bias. When passing `i+1` as bound in Fisher–Yates, ensure no int overflow.

## 7. Sample histograms: uniform vs. deliberately biased

Running 60,000 times from separate `new Random(2026L)` instances:

**Right:** `rng.nextInt(6)`.

**Deliberately wrong:** `rng.nextInt(8)%6`.

Deterministic results:

~~~text
boundedHistogram60000=[10002, 10112, 9970, 9867, 9997, 10052]
moduloHistogram60000=[15006, 14886, 7465, 7495, 7582, 7566]
~~~

In the probability model, the right method expects **10,000** per bucket; the wrong method expects **15,000** in buckets 0,1 and **7,500** in the remaining four buckets.

Do not demand every bucket hit the expectation exactly: finite sample counts fluctuate. With N independent Bernoulli trials of probability p, `E[C]=Np` and `Var(C)=Np(1-p)`; N=60,000,p=1/6 gives a standard deviation of about **91.3**. Outcomes of a specific seeded PRNG are deterministic, while the i.i.d. model is how we evaluate the distribution.

The proof that the modulo version is wrong is **counting preimages**, not that the histogram looks ugly. A pretty histogram never proves a PRNG resists prediction.

## 8. A good seed cannot fix a broken shuffle

Standard Fisher–Yates:

~~~text
for i = n-1 downto 1:
    j = uniformInt(0..i)
    swap(a[i], a[j])
~~~

At step i, uniformly pick one of the i+1 unfixed positions. Each label permutation of n distinct elements needs a unique choice sequence, giving probability:

\[
1/n\cdot1/(n-1)\cdots1/2=\boxed{1/n!}.
\]

A broken shuffle:

~~~text
for i = n-1 downto 0:
    j = uniformInt(0..n-1)
    swap(a[i], a[j])
~~~

It preserves all elements yet can re-swap already processed positions. For **n=3** and input [0,1,2]:
- Fisher–Yates: `3×2=6` paths, 6 permutations, 1 path each.
- Wrong shuffle: `3³=27` paths, same 6 permutations yet some get 4 paths and others get 5 paths.

| Permutation | Right | Wrong |
| --- | ---: | ---: |
| 012 | 1/6 | 4/27 |
| 021 | 1/6 | 5/27 |
| 102 | 1/6 | 5/27 |
| 120 | 1/6 | 4/27 |
| 201 | 1/6 | 5/27 |
| 210 | 1/6 | 4/27 |

Probabilities 4/27 and 5/27 differ, so the distribution is wrong **even with an ideal RNG**. Changing seeds or switching to SecureRandom still cannot fix the broken shuffle.

A test checking only `sort(before)==sort(after)` cannot prove uniformity: both methods preserve the multiset. When duplicate values exist, the 1/n! theorem applies to **label permutations**, and multiple label permutations can display the same value sequence.

## 9. Beware low bits of weak generators

A general LCG:

\[
s_{t+1}=(as_t+c)\bmod m.
\]

Deliberately weak toy example: `a=5,c=1,m=16`, seed 0, taking the **low bit** of the state:

~~~text
state=(5*state+1) mod 16
toyLowBits=[1, 0, 1, 0, 1, 0, 1, 0]
~~~

Since `s_{t+1}≡s_t+1 mod2`, the low bit **alternates strictly**. If used to decide a branch, the branch schedule becomes completely predictable.

**Do not infer** that `java.util.Random.nextInt(2)` also alternates like this 4-bit toy. Java’s `Random` extracts high state bits and handles bounds properly. This is a counterexample against naive bit extraction and weak generators, not a description of `Random.nextInt(2)`.

## 10. Seeds and multiple streams in parallel experiments

A classic simulation mistake: running 100 executions with the **exact same seed/input/call order** and treating them as 100 independent replications. In reality, it can just be the exact same scenario repeated 100 times.

Three situations:
- **Replay:** intentionally reusing the seed to reproduce a run.
- **Fresh run:** creating a separate stream by policy and logging configuration.
- **Paired design:** sometimes **deliberately** using the same random scenario for two algorithms to reduce variance in differences; one must then analyze **dependence/pairing**, rather than treating both outputs as i.i.d.

`SplittableRandom` offers `split()` to spawn child streams, convenient for simulations and non-cryptographic parallel processing. Two masters with the same seed and same `split` order replay identically; **that does not by itself prove absolute independence across streams**. `ThreadLocalRandom` avoids cross-thread state contention, yet is not designed for arbitrary client-supplied seeds.

For per-worker reproducibility, assign stable task IDs → stream IDs, log master seed, generator type, split scheme, and config. Do not rely on thread schedulers to hand out numbers from a shared RNG to workers. Simply adding `workerId` to a seed is no general guarantee of independence.

## 11. Source for secret data: SecureRandom

`Random` offers convenient reproducibility yet is **not a CSPRNG**, and its Java 17 state is only 48 bits. When generating tokens, keys, verification codes, or data needing unpredictability:

~~~java
byte[] token = new byte[16];
new SecureRandom().nextBytes(token);
// Do not print token to console/log.
~~~

The demo prints only length `secureTokenBytes=16`, never secret bytes. `SecureRandom` can use CSPRNG state and platform providers; **not every byte is necessarily a fresh physical noise bit**. Calling `setSeed(2026L)` has no cross-provider replay contract like `new Random(2026L)`. Never equate a 16-byte length with full certification of actual entropy, token lifecycle management, or system security.

**Even SecureRandom** cannot fix `nextInt(8)%6` or broken shuffle index bounds. Unpredictability and right distribution are two separate requirements.

If an adversary chooses inputs after learning the pivot schedule or Monte Carlo test-point schedule, expected bounds assuming **fixed input independent of randomness** may no longer hold directly. When worst-case guarantees are needed, pick an appropriate design and analysis.

## 12. Complete Java 17 program

The file **SeedReproducibilityBiasDemo.java** performs:
1. Replay of `Random(2026L)`; seed 2027 and seed+2^48.
2. Comparing per-iteration reseeding against a continuous stream.
3. Fisher–Yates and exhaustive enumeration of two n=3 shuffles.
4. 60,000-sample right/wrong histograms.
5. Toy LCG and `SplittableRandom.split()` replay.
6. Generating 16 `SecureRandom` bytes and printing only length.
7. Checking **128 seed pairs**, **272,000 bounded draws**, and **64 multiset-preserving shuffles**.

Runs on **JDK 17 or later**, with no external libraries.

~~~java
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Map;
import java.util.Random;
import java.util.SplittableRandom;
import java.util.TreeMap;

public class SeedReproducibilityBiasDemo {
    static final long SEED = 2026L;
    static final int SAMPLES = 60_000;

    static int[] firstDraws(long seed, int count, int bound) {
        if (count < 0 || bound <= 0)
            throw new IllegalArgumentException();
        Random rng = new Random(seed);
        int[] a = new int[count];
        for (int i = 0; i < count; i++)
            a[i] = rng.nextInt(bound);
        return a;
    }

    // Deliberately wrong: reset RNG every iteration.
    static int[] reseedEachTime(
            long seed, int count, int bound) {
        int[] a = new int[count];
        for (int i = 0; i < count; i++)
            a[i] = new Random(seed).nextInt(bound);
        return a;
    }

    static void swap(int[] a, int i, int j) {
        int t = a[i];
        a[i] = a[j];
        a[j] = t;
    }

    // Correct Fisher-Yates.
    static void fisherYates(int[] a, Random rng) {
        for (int i = a.length - 1; i > 0; i--) {
            int j = rng.nextInt(i + 1);
            swap(a, i, j);
        }
    }

    // EXHAUSTIVE enumeration of shuffle paths for n=3.
    static void enumerate(
            int i, int[] a, boolean wrong,
            Map<String,Integer> counts) {
        if (i < 0) {
            String key = "" + a[0] + a[1] + a[2];
            counts.merge(key, 1, Integer::sum);
            return;
        }
        int bound = wrong ? a.length : i + 1;
        for (int j = 0; j < bound; j++) {
            int[] b = a.clone();
            swap(b, i, j);
            enumerate(i - 1, b, wrong, counts);
        }
    }

    static Map<String,Integer> allOutcomes(boolean wrong) {
        Map<String,Integer> result = new TreeMap<>();
        enumerate(2, new int[]{0,1,2}, wrong, result);
        return result;
    }

    static int paths(Map<String,Integer> map) {
        return map.values().stream()
                .mapToInt(Integer::intValue).sum();
    }

    static int[] exactModuloCounts() {
        int[] a = new int[6];
        for (int x = 0; x < 8; x++)
            a[x % 6]++;
        return a;
    }

    static int[] boundedHistogram() {
        Random rng = new Random(SEED);
        int[] a = new int[6];
        for (int i = 0; i < SAMPLES; i++)
            a[rng.nextInt(6)]++;
        return a;
    }

    // Biased distribution: 8 values mapped to 6 buckets.
    static int[] moduloHistogram() {
        Random rng = new Random(SEED);
        int[] a = new int[6];
        for (int i = 0; i < SAMPLES; i++)
            a[rng.nextInt(8) % 6]++;
        return a;
    }

    static int[] toyLowBits() {
        int state = 0;
        int[] bits = new int[8];
        for (int i = 0; i < bits.length; i++) {
            state = (5 * state + 1) & 15;
            bits[i] = state & 1;
        }
        return bits;
    }

    static boolean splitReplay() {
        SplittableRandom m1 = new SplittableRandom(SEED);
        SplittableRandom m2 = new SplittableRandom(SEED);
        SplittableRandom a1 = m1.split(), a2 = m2.split();
        SplittableRandom b1 = m1.split(), b2 = m2.split();
        for (int i = 0; i < 32; i++) {
            if (a1.nextInt(1_000_000)
                    != a2.nextInt(1_000_000))
                return false;
            if (b1.nextInt(1_000_000)
                    != b2.nextInt(1_000_000))
                return false;
        }
        return true;
    }

    record Stats(int seeds, int bounded, int shuffles) {}

    static Stats verify() {
        Map<String,Integer> good = allOutcomes(false);
        Map<String,Integer> wrong = allOutcomes(true);
        if (good.size() != 6 || paths(good) != 6
                || good.values().stream().anyMatch(v -> v != 1))
            throw new AssertionError("Good shuffle");
        if (wrong.size() != 6 || paths(wrong) != 27
                || wrong.values().stream().anyMatch(
                    v -> v != 4 && v != 5))
            throw new AssertionError("Wrong shuffle");
        if (!Arrays.equals(exactModuloCounts(),
                new int[]{2,2,1,1,1,1}))
            throw new AssertionError("Modulo mapping");

        int seeds = 0;
        for (long seed = 0; seed < 128; seed++) {
            Random a = new Random(seed);
            Random b = new Random(seed);
            Random upper = new Random(seed + (1L << 48));
            for (int i = 0; i < 32; i++) {
                int x = a.nextInt(1000);
                if (x != b.nextInt(1000)
                        || x != upper.nextInt(1000))
                    throw new AssertionError("Seed mismatch");
            }
            seeds++;
        }

        int bounded = 0;
        for (int bound = 1; bound <= 17; bound++) {
            for (int seed = 0; seed < 16; seed++) {
                Random rng = new Random(seed);
                for (int i = 0; i < 1000; i++) {
                    int x = rng.nextInt(bound);
                    if (x < 0 || x >= bound)
                        throw new AssertionError("Bad bound");
                    bounded++;
                }
            }
        }

        int shuffles = 0;
        for (long seed = 0; seed < 64; seed++) {
            int[] a = {0,1,2,3,4,5,6,7,8,9};
            fisherYates(a, new Random(seed));
            Arrays.sort(a);
            if (!Arrays.equals(a,
                    new int[]{0,1,2,3,4,5,6,7,8,9}))
                throw new AssertionError("Lost element");
            shuffles++;
        }

        if (seeds != 128 || bounded != 272_000
                || shuffles != 64)
            throw new AssertionError("Test count mismatch");
        return new Stats(seeds, bounded, shuffles);
    }

    public static void main(String[] args) {
        System.out.println("seed=" + SEED);

        int[] seq = firstDraws(SEED, 12, 10);
        System.out.println("sequence10="
                + Arrays.toString(seq));
        System.out.println("replaySame="
                + Arrays.equals(
                    seq, firstDraws(SEED, 12, 10)));
        System.out.println("sequence10OtherSeed="
                + Arrays.toString(
                    firstDraws(SEED + 1, 12, 10)));
        System.out.println("seedPlus2pow48Same="
                + Arrays.equals(
                    seq, firstDraws(
                        SEED + (1L << 48), 12, 10)));

        System.out.println("reseedEachDraw="
                + Arrays.toString(
                    reseedEachTime(SEED, 6, 6)));
        System.out.println("continuousDraws6="
                + Arrays.toString(
                    firstDraws(SEED, 6, 6)));

        int[] sample = {0,1,2,3,4,5,6,7,8,9};
        fisherYates(sample, new Random(SEED));
        System.out.println("fisherYates10="
                + Arrays.toString(sample));

        System.out.println("exactMod8To6Counts="
                + Arrays.toString(exactModuloCounts()));
        System.out.println("boundedHistogram60000="
                + Arrays.toString(boundedHistogram()));
        System.out.println("moduloHistogram60000="
                + Arrays.toString(moduloHistogram()));

        Map<String,Integer> good = allOutcomes(false);
        Map<String,Integer> wrong = allOutcomes(true);
        System.out.println("good3Paths=" + paths(good));
        System.out.println("good3Counts=" + good);
        System.out.println("wrong3Paths=" + paths(wrong));
        System.out.println("wrong3Counts=" + wrong);

        System.out.println("toyLowBits="
                + Arrays.toString(toyLowBits()));
        System.out.println("absMinIntNegative="
                + (Math.abs(Integer.MIN_VALUE) < 0));
        System.out.println("splitReplay=" + splitReplay());

        byte[] secret = new byte[16];
        new SecureRandom().nextBytes(secret);
        System.out.println("secureTokenBytes=" + secret.length);

        Stats s = verify();
        System.out.println("verifiedSeedPairs=" + s.seeds());
        System.out.println("verifiedBoundedDraws=" + s.bounded());
        System.out.println("verifiedShuffleMultisets="
                + s.shuffles());
        System.out.println("verification=PASS");
    }
}
~~~

Compile/run:

~~~bash
javac SeedReproducibilityBiasDemo.java
java SeedReproducibilityBiasDemo
~~~

**Expected stdout:**

~~~text
seed=2026
sequence10=[9, 0, 7, 0, 9, 8, 3, 6, 4, 8, 9, 9]
replaySame=true
sequence10OtherSeed=[5, 8, 8, 4, 8, 7, 6, 4, 6, 0, 9, 5]
seedPlus2pow48Same=true
reseedEachDraw=[5, 5, 5, 5, 5, 5]
continuousDraws6=[5, 4, 1, 0, 3, 4]
fisherYates10=[0, 8, 1, 2, 5, 3, 7, 6, 4, 9]
exactMod8To6Counts=[2, 2, 1, 1, 1, 1]
boundedHistogram60000=[10002, 10112, 9970, 9867, 9997, 10052]
moduloHistogram60000=[15006, 14886, 7465, 7495, 7582, 7566]
good3Paths=6
good3Counts={012=1, 021=1, 102=1, 120=1, 201=1, 210=1}
wrong3Paths=27
wrong3Counts={012=4, 021=5, 102=5, 120=4, 201=5, 210=4}
toyLowBits=[1, 0, 1, 0, 1, 0, 1, 0]
absMinIntNegative=true
splitReplay=true
secureTokenBytes=16
verifiedSeedPairs=128
verifiedBoundedDraws=272000
verifiedShuffleMultisets=64
verification=PASS
~~~

**Meaning:** same seed yields identical sequence; seed+2^48 also yields identical sequence in Java `Random`; reseeding 6 times produces six 5s; a continuous stream produces 6 different numbers; modulo 8→6 makes two buckets twice as dense; broken shuffle is non-uniform; the 4-bit toy generator strictly alternates its low bit; `splitReplay=true` is only structural stream replay, not proof of absolute independence; `secureTokenBytes=16` **never prints the secret**.

## 13. Verification before drawing conclusions

**Independent PRNG model:** the 48-bit state of `Random` is modeled with exact big integers rather than using `double` to multiply `25214903917×state`, since floating-point multiplication can lose bits. The model reproduces the 12-number sequence for seeds 2026, 2027, 2026+2^48, the six bounded draws, Fisher–Yates, and both histograms. This is an independent arithmetic cross-check, **not a claim of having compiled/executed Java with javac in the authoring environment**.

**Exhaustive shuffle:** iterates every choice of j for n=3 without relying on a PRNG. Result: 6 paths→6 permutations evenly for right; 27 paths→6 permutations appearing 4 or 5 times for wrong. This proves bias **comes from the algorithm**, not bad luck with a seed.

**Bounded API:** `bound=1..17`, `seed=0..15`, 1,000 draws per configuration, totaling **272,000** checks of `0≤x<bound`. This proves no out-of-range value occurred in tested cases, **not** that all bucket probabilities are equal.

**Seed-pair:** tests seeds 0..127 and seed+2^48, 32 draws per pair, **128 pairs matching**. The 48-bit mask formula explains generally why this collision happens.

**Multiset after shuffle:** 64 seeds shuffle array 0..9, re-sort, and compare against original. All runs preserve elements, yet this test is **insufficient** to catch biased shuffles, so it is paired with exhaustive choice-path enumeration.

**Testing limitations:** a near-uniform histogram does not prove values are i.i.d. or unpredictable; a high p-value does not certify a perfect RNG. When evaluating multiple seeds, disclose selection methodology to avoid reporting only the fastest seed (**selection bias**). When two algorithms share random scenarios for comparison, analyze them as a **paired design**, not two independent samples.

## 14. Why the conclusions hold

- **Replay:** PRNGs are deterministic; identical initial state and identical calls yield identical sequences.
- **Seed collision:** adding 2^48 does not alter the low 48 bits kept in `Random`’s state.
- **Modulo bias:** buckets have unequal numbers of preimages, giving unequal probabilities.
- **Rejection sampling:** accepted domain L is divisible by b, so every bucket has exactly L/b preimages, giving conditional probability 1/b.
- **Fisher–Yates:** each step locks one position from i+1 uniform choices; every label permutation has a unique choice sequence, probability `1/n!`.
- **Broken shuffle:** n=3 has 27 equiprobable paths split across 6 permutations with counts 4 or 5, impossible to be uniform.
- **4-bit LCG:** from `s'=5s+1 mod16` follows `s'≡s+1 mod2`; low bit flips every step.

## 15. Complexity

| Operation | Time | Space |
| --- | --- | --- |
| Single `nextInt(bound)` | Typically O(1) expected, rejection may loop | O(1) |
| N draws into b buckets | O(N+b) | O(b) |
| Fisher–Yates n elements | O(n) | O(1) auxiliary |
| Exhaustive Fisher–Yates | O(n!) paths | Huge as n grows |
| Exhaustive whole-array wrong shuffle | O(n^n) paths | Huge |
| Generating L bytes with SecureRandom | Provider/algorithm dependent, typically linear in L | O(L) output |

Picking a wrong mapping algorithm may be fast yet **violates requirements**; never treat that as a valid optimization.

## 16. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating `new Random(seed)` in every loop iteration | Repeats initial value | One RNG per stream |
| Using timestamp as seed per item | Guessable / can collide | Structured stream strategy |
| Assuming distinct `long` seeds always give distinct sequences | Random has 48-bit state | Understand PRNG algorithm |
| Assuming two different seeds ⇒ independence | Can collide / correlate | Design and log streams |
| `nextInt()%bound` | Negative and modulo bias | `nextInt(bound)` |
| `abs(nextInt())%bound` | MIN_VALUE and bias | Bounded API/rejection |
| `floorMod(nextInt(),bound)` and calling it uniform | Fixes only sign | Count preimages |
| Shuffling with j over whole array each step | Biased permutations | Fisher–Yates j∈[0,i] |
| Testing only multiset preservation | Fails to catch bias | Exhaustive check on small n |
| Using low bit of weak LCG | Correlation | Proper source/bit extraction |
| Running 100 times with same seed and calling them independent | Repeated data | Distinct streams, logged |
| Sharing an RNG and expecting per-thread replay | Scheduler alters call order | Per-task-ID streams |
| Using Random for tokens | Predictable | SecureRandom |
| SecureRandom with broken mapping | Still biased | Fix sampling logic |
| Nice histogram ⇒ secure | Not a cryptographic proof | Dedicated threat model |
| Picking fastest seed without disclosing | Selection bias | Report full benchmarks |
| Changing call order while expecting old output | Breaks replay | Log version/call order |

## 17. Exercises and answers

**Exercise 1.** Does the same seed always give the same sequence?

*Answer:* Only with the same generator, state, and call sequence.

**Exercise 2.** Does a seed stored in a 64-bit `long` automatically have 64 bits of entropy?

*Answer:* No; entropy depends on the seed source’s distribution.

**Exercise 3.** How many bits of state does Java `Random` have?

*Answer:* 48 bits in this Java 17 algorithm.

**Exercise 4.** How do seed 2026 and seed 2026+2^48 behave in `Random`?

*Answer:* Identical initial state, identical sequence when called identically.

**Exercise 5.** Why does creating `Random(2026)` six times and taking the first number each time repeat the same number?

*Answer:* Each instantiation resets to the exact same seed.

**Exercise 6.** To get a reproducible sequence of six numbers, where should the RNG be placed?

*Answer:* Outside the loop, used continuously.

**Exercise 7.** x uniform in 0..7, x%6: which buckets have double probability?

*Answer:* 0 and 1.

**Exercise 8.** Rejection 8→6 must discard which x?

*Answer:* 6 and 7.

**Exercise 9.** Why does `Math.abs(Integer.MIN_VALUE)` stay negative?

*Answer:* Its magnitude 2^31 does not fit in a positive `int`.

**Exercise 10.** Does `floorMod` automatically fix modulo bias?

*Answer:* No; it only fixes negative remainders.

**Exercise 11.** From what range does Fisher–Yates draw j at step i?

*Answer:* From 0..i.

**Exercise 12.** How many Fisher–Yates paths exist for n=3?

*Answer:* 6.

**Exercise 13.** How many paths does the broken whole-array shuffle have for n=3?

*Answer:* 27, divided into 4 or 5 paths per permutation.

**Exercise 14.** Why does multiset testing fail to prove a shuffle is uniform?

*Answer:* Biased swaps still preserve the multiset.

**Exercise 15.** What sequence does the low bit of the 4-bit toy LCG produce?

*Answer:* 1,0,1,0,...

**Exercise 16.** Can you infer Java `Random.nextInt(2)` always alternates?

*Answer:* No; its bit extraction differs from the toy example.

**Exercise 17.** 60,000 uniform draws into 6 buckets: expected count per bucket?

*Answer:* 10,000.

**Exercise 18.** `nextInt(8)%6` gives what expected counts for bucket 0 and bucket 3?

*Answer:* 15,000 and 7,500.

**Exercise 19.** Does a uniform histogram prove a CSPRNG?

*Answer:* No, unpredictability does not follow from frequencies.

**Exercise 20.** Are 100 runs with the same seed/input/call schedule 100 independent replications?

*Answer:* No, they may just be the same run repeated.

**Exercise 21.** Is using the same random scenario to compare two algorithms always wrong?

*Answer:* No; a paired/common-random-numbers design can be valid, provided correlation is accounted for.

**Exercise 22.** What must be logged to replay a multi-threaded run?

*Answer:* Seed, PRNG, task→stream mapping, split/call schedule, inputs, and version.

**Exercise 23.** Why is a shared RNG hard to replay per worker?

*Answer:* Interleaving alters which worker receives which numbers.

**Exercise 24.** Does `SecureRandom.setSeed(2026)` guarantee replay across all providers?

*Answer:* No.

**Exercise 25.** Can `SecureRandom` fix a shuffle picking j from the wrong range?

*Answer:* No; the algorithm must be fixed.

**Exercise 26.** With N=60,000, p=1/6 under i.i.d., roughly what is the standard deviation of a bucket’s count?

*Answer:* \(\sqrt{Np(1-p)}\approx91.3\).

**Exercise 27.** What is wrong with reporting only the fastest seed out of 100 seeds?

*Answer:* Selection bias; selection methodology and all runs must be disclosed.

**Exercise 28.** Does a large p-value certify a perfect PRNG?

*Answer:* No, it only means no deviation was detected by that test.

**Exercise 29.** In which situations is a fixed seed appropriate?

*Answer:* Unit tests, demos with verifiable stdout, bug reproduction.

**Exercise 30.** Should you use the same `Random(2026)` for demos and login tokens?

*Answer:* No; tokens require `SecureRandom` and proper secrecy policies.

## 18. Practice checklist

1. Identify the goal: replay, sampling, Monte Carlo, security, or adversarial resilience.
2. Record RNG algorithm, seed, inputs, call schedule, bounds, version, and stream partitioning.
3. Use one RNG per stream; do not reseed identically on every draw.
4. Understand the generator’s effective state; Java 17 `Random` has only 48 bits.
5. Use `nextInt(bound)` or rejection, avoiding arbitrary `%bound`.
6. Proper shuffle draws j from 0..i at step i.
7. Do not confuse multiset preservation with uniform shuffling.
8. Use stable per-task streams for parallel reproducibility.
9. Run multiple seeds and disclose methodology, avoiding cherry-picking.
10. Use `SecureRandom` for secrets and never print to logs.
11. Define the adversarial input model and worst-case when needed.
12. Combine small exhaustive checks, probability proofs, and statistical tests.
13. Do not treat near-uniform histograms as i.i.d. or cryptographic certificates.
14. Do not equate a large numeric seed with high entropy.
15. Explain reproducibility, uniformity, independence, and unpredictability separately.

## Summary

Seeds provide **reproducible execution paths**, not automatic proof of **right distributions**. In Java 17’s `java.util.Random`, `long` seeds map down to a **48-bit** state, so seeds differing by `2^{48}` can emit identical sequences. Recreating the same RNG in every loop iteration can merely repeat a single value over and over.

Bias risks can arise **in the mapping step** rather than the seed: `nextInt(8)%6` gives two buckets double probability, and picking shuffle index j across the whole array produces permutations with probability 4/27 or 5/27 instead of 1/6. Switching to `SecureRandom` **never fixes** a broken mapping algorithm.

To design trustworthy randomized algorithms, choose generators by purpose, manage seeds/streams, prove sampling logic, exhaustively test small branches, and verify statistical assumptions. Use **SecureRandom** for secrets, and seeded PRNGs for experiments needing replay.
