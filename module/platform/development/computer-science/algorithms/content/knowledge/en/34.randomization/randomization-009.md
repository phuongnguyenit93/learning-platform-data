# Independent Repetition to Increase Success Probability

## 1. Idea: one run is not reliable enough, many runs can be better

In **randomized algorithms**, a single run can fail even when the algorithm is implemented correctly. For example, a procedure that searches for a candidate using random choices has probability **p** of finding a valid candidate in one run. If trials are sufficiently independent, **re-running with fresh random choices** increases the chance of obtaining at least one success.

Central question:

> Each trial succeeds with probability p. After at most k independent trials, what is the probability of getting **at least one success**? How many trials are needed to reach a desired confidence level?

For 0≤p≤1 and nonnegative integer k, the answer is:

~~~text
P(at least one success in k independent trials)
    = 1 - (1-p)^k

P(all k trials fail)
    = (1-p)^k
~~~

If each trial has success probability at least p, then whenever there is a guarantee that the **conditional** success probability **after any prior failure history** is also at least p, we obtain an upper bound for all k trials failing:

~~~text
P(all k trials fail) <= (1-p)^k
~~~

The **equality** in the basic formula applies when trials are independent and share the exact success probability p. When only a **lower bound** on probability is known, write **≤/≥** bounds rather than silently substituting equality.

### Intuitive example

A procedure generates a valid candidate with probability 20% per run. One attempt has success chance 0.2 and failure chance 0.8. Trying five times independently gives:

~~~text
P(all fail) = 0.8^5 = 0.32768
P(at least one success) = 1 - 0.32768 = 0.67232
~~~

Thus the chance of getting a result rises from **20%** to **67.232%**. However, it **does not equal 5×20%=100%**, because the events “success on trial i” can occur together; simply adding probabilities double-counts those outcomes.

### Practical significance

This technique is commonly called **amplification by repetition**, **success probability amplification**, or **restarting a randomized algorithm**. It arises when:

- Trying different random configurations to find a **verifiable** solution.
- Re-running a Monte Carlo algorithm that can fail with a bounded probability.
- Drawing multiple independent samples to reduce the chance of missing an event.
- Budgeting the number of trials so the risk of “finding no result” stays below a threshold δ.
- Repeating a Las Vegas algorithm whose time to find an answer is a random variable.
- Comparing “only need one right run” against majority voting when an algorithm has two-sided error.

**Scope:** focuses on independent repetition and probability bounds, without treating repetition as a deterministic guarantee of finite-time success when p<1.

## 2. Bernoulli model and events

A **Bernoulli trial** has two outcomes: success or failure. Notation:

~~~text
S_i = event of success on trial i
F_i = event of failure on trial i
P(S_i) = p
P(F_i) = 1-p = q
~~~

Here q=1−p is the failure probability in a **single** trial. If all trials are independent with the same p, failing every time across k trials is the intersection of k failure events:

~~~text
F_1 AND F_2 AND ... AND F_k
~~~

By independence:

~~~text
P(F_1 AND ... AND F_k)
    = P(F_1) * P(F_2) * ... * P(F_k)
    = q^k
~~~

The event “at least one success” is the **complement** of “all k trials fail”, so:

~~~text
P(S_1 OR ... OR S_k)
    = 1 - P(F_1 AND ... AND F_k)
    = 1 - q^k
    = 1 - (1-p)^k
~~~

### Why is using the complement easier?

Computing P(S1 OR ... OR Sk) directly by summing events requires inclusion–exclusion over multi-way intersections to avoid double-counting. The complement “all fail” is computed quickly as a product of probabilities when trials are independent.

### What is the independence condition?

Independence means knowing the outcomes of earlier trials **does not change the distribution** of the next trial in the model. Specifically for identical trials:

~~~text
P(S_i | history of prior trials) = p
~~~

whenever the conditional probability is defined. Calling a function multiple times **does not automatically** create independent trials: reusing the same sample, an identical initial seed, or fixed state can produce correlated results.

### Boundary cases

- **k=0:** no trials run, success probability is 0, failure probability is 1.
- **p=0:** no trial can succeed, increasing finite k does not help.
- **p=1:** a single trial is guaranteed to succeed; k=0 still performs nothing.
- **0<p<1, finite k:** success probability is **strictly less than 1**, even if very close to 1.

## 3. Probability table and amplification speed

Suppose each trial succeeds independently with p=0.2, i.e., q=0.8:

| Max trials k | P(all k fail) = 0.8^k | P(at least one success) |
| ---: | ---: | ---: |
| 0 | 1.000000 | 0.000000 |
| 1 | 0.800000 | 0.200000 |
| 2 | 0.640000 | 0.360000 |
| 3 | 0.512000 | 0.488000 |
| 4 | 0.409600 | 0.590400 |
| 5 | 0.327680 | 0.672320 |
| 10 | ≈0.107374 | ≈0.892626 |
| 14 | ≈0.043980 | ≈0.956020 |

Each extra trial **multiplies the remaining failure probability by 0.8**. Thus failure risk decays **exponentially**, not by a fixed additive amount.

### Marginal gain

Going from k trials to k+1 trials increases success probability by:

~~~text
[1-(1-p)^(k+1)] - [1-(1-p)^k]
    = p*(1-p)^k
~~~

This gain shrinks as k grows when 0<p<1: early trials boost probability much more than later ones. You must balance running time against desired confidence.

### Doubling the number of trials

If after k trials failure probability is δₖ=(1−p)^k, then after 2k independent trials:

~~~text
delta_2k = (1-p)^(2k) = delta_k^2
~~~

For example, if k trials leave a 10% failure risk, 2k trials under the same model leave 1%. This gives an intuitive view of **amplification**: repeating an independent trial budget multiplies the failure risks of the blocks together.

## 4. Choosing trial count k from allowable failure δ

Suppose the designer wants:

~~~text
P(all k trials fail) <= delta
~~~

for 0<δ<1. Given single-trial success probability at least p>0 and appropriate independence/conditional-bound assumptions, we require:

~~~text
(1-p)^k <= delta
~~~

When 0<p<1, taking logarithms on both sides:

~~~text
k * ln(1-p) <= ln(delta)
~~~

Since `ln(1-p)<0`, dividing both sides reverses the inequality direction:

~~~text
k >= ln(delta) / ln(1-p)
~~~

The smallest integer number of trials is:

~~~text
k_min = ceil(ln(delta) / ln(1-p))
~~~

If each trial only guarantees success probability **at least p**, the formula still gives a **budget guaranteeing failure bound δ** under Section 2’s conditions, while actual success probability may be higher than the bound.

### Example 1: p=0.2; wanting at least 95% success

Failure threshold δ=0.05:

~~~text
k >= ln(0.05) / ln(0.8)
  ≈ 13.425...

k_min = 14
~~~

Check:

~~~text
k=13: P(fail)=0.8^13 ≈ 0.054976 > 0.05
k=14: P(fail)=0.8^14 ≈ 0.043980 <= 0.05
~~~

Thus **14 trials** is the smallest budget in this model to reach at least 95% success chance.

### Example 2: p=0.1; wanting at least 99% success

~~~text
delta = 0.01
k >= ln(0.01)/ln(0.9)
  ≈ 43.7087...

k_min = 44
~~~

Check: `0.9^44≈0.0096977`, below 1%; while `0.9^43≈0.010775`, above 1%.

### Special boundary cases

- If p=1, k_min=1 for any 0<δ<1.
- If p=0, **no finite k exists** reaching δ<1.
- If δ=0 and 0<p<1, **no finite number of trials** guarantees zero failure probability.
- If δ≥1 is accepted, budget k=0 satisfies the inequality yet achieves no search progress; this lesson focuses on 0<δ<1.
- Must round **up** (`ceil`), not to the nearest integer.

### Caution with floating-point comparisons

When p is tiny or k is huge, computing `(1-p)^k` directly in `double` can lose precision. In Java, `Math.log1p(-p)` and `Math.expm1(...)` compute more stably when p is near 0. The demo uses **binary search over trial count** and compares logarithms to avoid certain boundary rounding errors.

## 5. True independence, dependence, and counterexample

The formula `1-(1-p)^k` **does not hold for every trial sequence sharing marginal probability p**.

### Counterexample: reusing a single outcome for every trial

Suppose you flip a random coin once; if it lands “success” then all k trials report success, otherwise all fail.

Each trial individually has success probability p, yet the trials are **completely dependent**. Then:

~~~text
P(at least one success) = p
P(all fail) = 1-p
~~~

for every k≥1. Repeating 100 times does not change success probability at all, because no fresh randomness is drawn.

Mistakenly applying the independence formula yields `1-(1-p)^100`, potentially very close to 1 and making a false promise.

### Does sharing one RNG source imply dependence?

A stateful **pseudorandom generator (PRNG)** such as `java.util.Random` emits a sequence of values across consecutive calls. In algorithm modeling, we typically assume pseudorandom choices have sufficient quality to **approximate** independent trials. However, mathematical independence **is not proved merely by calling `nextDouble()` multiple times**; a PRNG is deterministic if its seed is known.

Distinguish:

- **Probability model:** trials are assumed independent with the right distribution.
- **Practical implementation:** a concrete PRNG evaluated for statistical properties and application goals.
- **Security:** an attacker knowing the seed or predicting the RNG can predict outcomes, even if amplification was validly reasoned in the probability model.

### Bug of reinitializing the same seed

~~~java
for (int attempt = 0; attempt < k; attempt++) {
    Random rng = new Random(12345L);
    // consume exactly the same random sequence each time
}
~~~

If the inner procedure receives the same input and makes the same RNG calls, every iteration can follow the **exact same path**; repeating k times is not k fresh chances.

Instead, create an appropriate RNG source once and advance it continuously, or manage independent RNG streams as required. **Do not use current timestamps to seed consecutive trials and assume good independence**; clocks have finite resolution and can yield correlated seeds.

## 6. Stronger condition: minimum conditional success probability

The equality formula requires an i.i.d. Bernoulli model. However, there is a **stronger** and very useful result:

If at every trial i, **even when all earlier trials failed**, the success probability of trial i (conditioned on the entire relevant failure history) remains **at least p**, then:

~~~text
P(F_i | F_1 AND ... AND F_(i-1)) <= 1-p
~~~

Applying the chain rule of probability:

~~~text
P(F_1 AND ... AND F_k)
 = P(F_1)
 * P(F_2 | F_1)
 * ...
 * P(F_k | F_1,...,F_(k-1))
 <= (1-p)^k
~~~

Hence:

~~~text
P(at least one success) >= 1-(1-p)^k
~~~

This bound theorem **does not require trials to be fully independent**, but rather requires a **conditional lower bound on success probability after failure histories**. That bound must be proved for the specific procedure.

### Distinguishing three levels of guarantee

1. **Independent, exact probability p each trial:** success probability after k trials **equals** `1-(1-p)^k`.
2. **Conditional lower bound p:** success probability after k trials is **at least** `1-(1-p)^k`.
3. **Only marginal P(S_i)≥p per trial known, dependence unknown:** cannot automatically deduce this exponential bound.

The counterexample in Section 5 belongs to the third level: each trial has marginal probability p, yet after the first failure, subsequent trials have 0 success probability.

### When an algorithm adapts to history

A heuristic may learn from earlier failures and change strategy. That **does not necessarily prevent probabilistic analysis**, yet you must check `P(S_i | history)` under the adaptive mechanism itself. Do not apply the independence formula mechanically.

## 7. Early stopping after the first success

When the goal only requires **one right result**, the efficient implementation is:

~~~text
repeatUpTo(k):
    for attempt = 1..k:
        result = randomizedAttempt()
        if isVerifiedSuccess(result):
            return SUCCESS, result, attemptsUsed=attempt

    return NOT_FOUND_AFTER_BUDGET, attemptsUsed=k
~~~

The algorithm **does not need to run all k trials** once a trial succeeds. This preserves the event “at least one success within k trials”, since early stopping only skips **unnecessary** trials after success.

If k attempts finish with no result, the status means **“not found within the given budget”**. Do not equate this with **“the problem definitely has no solution”**, unless an independent proof establishes no solution exists.

### Output verification is the key

The “accept any successful result” pattern is safe when the algorithm returns a **candidate** that can be checked by a **trustworthy verifier**. If the verifier can accept wrong candidates (false positives), repeating and taking the first “success” **amplifies the risk of accepting a wrong result**.

Thus separate:

~~~text
candidate = randomizedAttempt()
if candidate is present
    AND deterministicVerifier(candidate, originalInput):
        accept(candidate)
~~~

For problems lacking a cheap verifier and having two-sided error, use a different combination rule such as **majority voting**, instead of taking an OR over “true” reports.

## 8. Trials until success: geometric distribution

If trials are independent with exact single-trial success probability p, for 0<p≤1, let T be the **index of the first success** (T∈{1,2,...}). Then:

~~~text
P(T=t) = (1-p)^(t-1)*p

P(T>k) = (1-p)^k

E[T] = 1/p
~~~

This is the **geometric distribution**. For example, with p=0.25, the average number of trials until success is:

~~~text
E[T] = 1/0.25 = 4
~~~

However, “4 trials on average” **does not mean** every run finishes within 4 trials or that failing 4 trials has probability 0. In fact:

~~~text
P(T>4) = 0.75^4 = 81/256
       = 0.31640625
~~~

After four attempts, the chance of not having succeeded yet is still over 31%.

### When capping budget at k

If you always stop at the first success or after at most k trials, the actual number of attempts is:

~~~text
N = min(T,k)
~~~

For p>0:

~~~text
E[N] = sum_{j=0..k-1} (1-p)^j
     = [1-(1-p)^k] / p
~~~

For p=0, no successes occur and E[N]=k. For k=0, E[N]=0.

Example p=1/4, k=4:

~~~text
E[N] = (1-0.75^4)/0.25
     = 0.68359375/0.25
     = 2.734375
~~~

So the max budget is four trials yet the **expected number of attempts** is only about 2.734 due to early stopping.

### Caution with expectation

Expected time is **not** a guaranteed runtime upper bound. An algorithm with E[T]=4 can still, with small probability, need very many attempts. Choosing a budget via δ controls the **tail of the distribution** rather than relying solely on the mean.

## 9. Running time, cost, and budget

If one trial takes O(C) time and trials have comparable cost:

- **Worst-case** with budget k: O(k·C).
- **Expected** with early stopping, for i.i.d. p>0: O(C·E[min(T,k)]) = O(C·[1−(1−p)^k]/p).
- Running until success with no budget limit and p>0: expected time O(C/p), yet actual runtime **has no guaranteed finite bound**.
- Storing a verified result adds space depending on candidate and verifier size; the retry loop controller alone is O(1).

### Per-trial time can vary

If a single trial is itself a randomized algorithm whose cost C_i varies with data and randomness, do not write O(k·C) with an unguaranteed constant C. Use a time budget, worst-case per-trial cost, or conditional expectation analysis. In real systems, reinitializing state can also carry substantial cost.

### Early stopping saves work without raising probability beyond budget k

Stopping after the first success leaves the probability of “finding a result within at most k trials” at `1−(1−p)^k`. Early stopping does not create extra probability; it simply **avoids spending CPU on pointless extra trials**.

### Choosing k when p is small

When p is small enough and k is not too small, we have the approximations:

~~~text
ln(1-p) ≈ -p

k ≈ ln(1/delta)/p
~~~

A widely used simple bound is `1−p≤e^(−p)`, so:

~~~text
P(all fail)=(1-p)^k <= exp(-p*k)
~~~

Choosing `k >= ln(1/delta)/p` gives a **sufficient budget** (possibly not minimal). This is a convenient form when computing probability bounds in algorithm analysis.

## 10. Example enumerating all random paths

To verify the formula independently of any RNG, suppose each trial draws an integer uniformly from:

~~~text
{0,1,2,3}
~~~

Define **success as drawing 0**, so p=1/4, q=3/4. Run **k=4 independent trials**.

Each trial has four choices, so the total number of **primitive outcome sequences** is:

~~~text
4^4 = 256
~~~

Every sequence has equal probability 1/256 under independent uniform draws. A sequence **fails completely** when all four trials land in {1,2,3}:

~~~text
3^4 = 81 all-fail sequences
~~~

Therefore:

~~~text
sequences with at least one success = 256 - 81 = 175
P(success by trial 4) = 175/256 = 0.68359375
P(all fail) = 81/256 = 0.31640625
~~~

### Distribution of the first success position

Considering all 256 sequences of length 4, the number having their first success at each step:

| First success | Sequences at that position |
| ---: | ---: |
| Trial 1 | 1×4×4×4 = 64 |
| Trial 2 | 3×1×4×4 = 48 |
| Trial 3 | 3×3×1×4 = 36 |
| Trial 4 | 3×3×3×1 = 27 |
| No success | 3×3×3×3 = 81 |

Total 64+48+36+27+81=256. The sum of the four success rows equals **175**, matching `256−3^4`.

### Why still count trials after a success occurred?

In enumeration to prove the distribution, we examine **all hypothetical 4-outcome sequences**, including values that could arise after the first success. Meanwhile, actual code can **stop early**. This does not change the probability of “at least one success within four trials”, yet reduces actual attempts executed.

### Extra check for k=6

Increasing to six trials with p=1/4:

~~~text
total paths = 4^6 = 4096
all-fail paths = 3^6 = 729
success paths = 4096 - 729 = 3367

P(at least one success) = 3367/4096
                         ≈ 0.821? (approximate value)
~~~

To avoid rounding discrepancies on example numbers, when **exact values** are needed keep the fraction `3367/4096` or use verified floating-point computation rather than hand-written decimals.

## 11. Java 17: standalone program with probability models and tests

The program `IndependentRepetitionDemo.java` compiles directly on JDK 17. It demonstrates:

- `failureAfter(p,k)`: probability all k trials fail under the independence model.
- `successAfter(p,k)`: probability of at least one success, computed more stably via `Math.expm1` for tiny p.
- `minTrials(p,delta)`: finds minimal trials for failure risk ≤δ via binary search in log space, avoiding common boundary `ceil` rounding bugs.
- `repeatUpTo(k,BooleanSupplier)`: runs at most k trials and stops immediately upon success.
- `expectedAttemptsCapped(p,k)`: expected actual attempts with early stopping or exhaustion at k.
- `enumerateFourIndependentDraws`: enumerates all 256 sequences of four uniform draws in 0..3 and counts first successes, cross-checking the formulas.
- Example of `java.util.Random` producing two identical replay runs with the same seed. **Do not** infer mathematical independence or security from that alone.
- The program prints deterministic formulas and tested properties, **not a single random sample as a fixed answer**.

**Save the file with exact name `IndependentRepetitionDemo.java`:**

~~~java
import java.util.Arrays;
import java.util.Locale;
import java.util.Objects;
import java.util.Random;
import java.util.function.BooleanSupplier;

public class IndependentRepetitionDemo {

    public record RunResult(boolean success, int attempts) {}

    private static void checkP(double p) {
        if (!Double.isFinite(p) || p < 0.0 || p > 1.0) {
            throw new IllegalArgumentException(
                    "p must be finite in [0,1]");
        }
    }

    private static void checkK(int k) {
        if (k < 0) {
            throw new IllegalArgumentException(
                    "number of attempts must be nonnegative");
        }
    }

    public static double failureAfter(double p, int k) {
        checkP(p);
        checkK(k);
        if (k == 0 || p == 0.0) {
            return 1.0;
        }
        if (p == 1.0) {
            return 0.0;
        }
        // Numerically safer than first computing 1-p for tiny p.
        return Math.exp(k * Math.log1p(-p));
    }

    public static double successAfter(double p, int k) {
        checkP(p);
        checkK(k);
        if (k == 0 || p == 0.0) {
            return 0.0;
        }
        if (p == 1.0) {
            return 1.0;
        }
        // -expm1(t) computes 1-exp(t) accurately when t is near 0.
        return -Math.expm1(k * Math.log1p(-p));
    }

    public static int minTrials(double p, double delta) {
        checkP(p);
        if (!Double.isFinite(delta)
                || delta <= 0.0 || delta >= 1.0) {
            throw new IllegalArgumentException(
                    "delta must be in (0,1)");
        }
        if (p == 0.0) {
            throw new IllegalArgumentException(
                    "cannot reach target when p=0");
        }
        if (p == 1.0) {
            return 1;
        }

        double logQ = Math.log1p(-p);
        double logDelta = Math.log(delta);

        // Exponential search to bracket minimal feasible k.
        int low = 0;
        int high = 1;
        while (high * logQ > logDelta) {
            if (high > Integer.MAX_VALUE / 2) {
                high = Integer.MAX_VALUE;
                if (high * logQ > logDelta) {
                    throw new IllegalArgumentException(
                            "required budget exceeds int range");
                }
                break;
            }
            high *= 2;
        }

        // Compare in log space to avoid exp rounding at a boundary.
        while (low + 1 < high) {
            int mid = low + (high - low) / 2;
            if (mid * logQ <= logDelta) {
                high = mid;
            } else {
                low = mid;
            }
        }
        return high;
    }

    public static RunResult repeatUpTo(
            int maxAttempts, BooleanSupplier trial) {
        checkK(maxAttempts);
        Objects.requireNonNull(trial, "trial");

        for (int i = 0; i < maxAttempts; i++) {
            if (trial.getAsBoolean()) {
                return new RunResult(true, i + 1);
            }
        }
        return new RunResult(false, maxAttempts);
    }

    public static double expectedAttemptsCapped(
            double p, int k) {
        checkP(p);
        checkK(k);
        if (k == 0) {
            return 0.0;
        }
        if (p == 0.0) {
            return k;
        }
        return successAfter(p, k) / p;
    }

    private static class Enumeration {
        int paths;
        int successful;
        int failed;
        final int[] firstSuccessAt = new int[4];
    }

    // Enumerate all 4^4 equally likely primitive outcomes.
    // A draw equal to 0 denotes success; p=1/4 each trial.
    private static void enumerateFourIndependentDraws(
            int step, int firstSuccess,
            Enumeration counts) {
        if (step == 4) {
            counts.paths++;
            if (firstSuccess < 0) {
                counts.failed++;
            } else {
                counts.successful++;
                counts.firstSuccessAt[firstSuccess]++;
            }
            return;
        }

        for (int value = 0; value < 4; value++) {
            int nextFirst = firstSuccess;
            if (nextFirst < 0 && value == 0) {
                nextFirst = step;
            }
            enumerateFourIndependentDraws(
                    step + 1, nextFirst, counts);
        }
    }

    private static void showProbability(double p, int k) {
        System.out.printf(
                Locale.ROOT,
                "p=%.2f, k=%d: success=%.6f, failure=%.6f%n",
                p, k, successAfter(p, k), failureAfter(p, k));
    }

    public static void main(String[] args) {
        showProbability(0.20, 1);
        showProbability(0.20, 5);
        showProbability(0.20, 14);
        showProbability(0.25, 4);

        System.out.println(
                "min trials p=0.20, delta=0.05: "
                + minTrials(0.20, 0.05));
        System.out.println(
                "min trials p=0.10, delta=0.01: "
                + minTrials(0.10, 0.01));
        System.out.println(
                "min trials p=0.50, delta=0.125: "
                + minTrials(0.50, 0.125));

        showProbability(0.0, 8);
        showProbability(1.0, 1);

        boolean[] script = {false, false, true, false};
        int[] cursor = {0};
        RunResult scripted = repeatUpTo(
                4, () -> script[cursor[0]++]);
        System.out.println(
                "scripted: success=" + scripted.success()
                + ", attempts=" + scripted.attempts());

        RunResult exhausted = repeatUpTo(4, () -> false);
        System.out.println(
                "exhausted: success=" + exhausted.success()
                + ", attempts=" + exhausted.attempts());

        RunResult zero = repeatUpTo(0, () -> true);
        System.out.println(
                "zero budget: success=" + zero.success()
                + ", attempts=" + zero.attempts());

        Random first = new Random(2026L);
        Random second = new Random(2026L);
        RunResult replayOne = repeatUpTo(
                12, () -> first.nextInt(4) == 0);
        RunResult replayTwo = repeatUpTo(
                12, () -> second.nextInt(4) == 0);
        System.out.println(
                "same seed replay identical="
                + replayOne.equals(replayTwo));

        Enumeration counts = new Enumeration();
        enumerateFourIndependentDraws(0, -1, counts);
        if (counts.paths != 256
                || counts.successful != 175
                || counts.failed != 81
                || !Arrays.equals(counts.firstSuccessAt,
                        new int[] {64, 48, 36, 27})) {
            throw new AssertionError(
                    "exhaustive probability mismatch");
        }

        System.out.println(
                "enumerated paths=" + counts.paths
                + ", success=" + counts.successful
                + ", failure=" + counts.failed);
        System.out.println(
                "first-success counts="
                + Arrays.toString(counts.firstSuccessAt));
        System.out.printf(
                Locale.ROOT,
                "exact-model success rate=%.6f%n",
                counts.successful / (double) counts.paths);
        System.out.printf(
                Locale.ROOT,
                "expected attempts capped=%.6f%n",
                expectedAttemptsCapped(0.25, 4));

        try {
            successAfter(Double.NaN, 4);
        } catch (IllegalArgumentException error) {
            System.out.println(
                    "invalid p: " + error.getMessage());
        }

        try {
            minTrials(0.0, 0.05);
        } catch (IllegalArgumentException error) {
            System.out.println(
                    "impossible target: " + error.getMessage());
        }
    }
}
~~~

**Compile and run:**

~~~bash
javac IndependentRepetitionDemo.java
java IndependentRepetitionDemo
~~~

**Deterministic stdout:**

~~~text
p=0.20, k=1: success=0.200000, failure=0.800000
p=0.20, k=5: success=0.672320, failure=0.327680
p=0.20, k=14: success=0.956020, failure=0.043980
p=0.25, k=4: success=0.683594, failure=0.316406
min trials p=0.20, delta=0.05: 14
min trials p=0.10, delta=0.01: 44
min trials p=0.50, delta=0.125: 3
p=0.00, k=8: success=0.000000, failure=1.000000
p=1.00, k=1: success=1.000000, failure=0.000000
scripted: success=true, attempts=3
exhausted: success=false, attempts=4
zero budget: success=false, attempts=0
same seed replay identical=true
enumerated paths=256, success=175, failure=81
first-success counts=[64, 48, 36, 27]
exact-model success rate=0.683594
expected attempts capped=2.734375
invalid p: p must be finite in [0,1]
impossible target: cannot reach target when p=0
~~~

### Why does the program not print RNG outcomes as fixed examples?

The lesson verifies **formulas and repetition conditions**, so outputs use:

- `Math.log1p/Math.expm1` formulas with concrete numbers.
- A prescribed test array proving **early stopping at trial three**.
- Exhaustive enumeration of **256 sequences** confirming exact 175 successes / 81 failures.
- Two `Random` instances with the same seed to check **reproducibility**, not claiming mathematical independence.

Output `exhausted: success=false` only means **no success within the attempted budget**. It does not mean no solution exists in a search problem.

### Correctness of boundary cases

`failureAfter(p,0)=1`, `successAfter(p,0)=0`. For p=1 and k≥1, the first attempt succeeds with certainty. For p=0, `minTrials` rejects target δ<1 because no finite k satisfies it.

The program also checks `NaN`, probabilities outside [0,1], negative attempt counts, and threshold δ outside (0,1). These checks are essential because negative probabilities or `NaN` lack mathematical meaning.

## 12. Use in one-sided Monte Carlo algorithms

A **one-sided Monte Carlo algorithm** can err in one direction yet never in the opposite direction. For example, when a solution exists, one trial has probability at least p of finding a **validly certified candidate**; if not found, it reports “not yet found”.

Procedure:

~~~text
for trial=1..k:
    candidate = randomizedSearch(input, freshRandomness)

    if candidate exists
       AND exactVerifier(input,candidate):
        return FOUND(candidate)

return NOT_FOUND_WITHIN_BUDGET
~~~

If each trial, whenever a solution truly exists, has probability at least p of finding and passing the verifier under appropriate assumptions, the probability that k trials all miss it is ≤(1−p)^k.

### Why only OR when a certificate exists?

If a single trial can return a **wrong result that looks like success** and no verifier exists, the strategy “accept whichever result claims success” can pick wrongly. When the algorithm has **false positives**, repeating multiple times increases the chance of encountering at least one false positive:

~~~text
P(at least one false positive in k
  independent trials with per-trial rate e)
= 1-(1-e)^k
~~~

That is an **undesired** event that can also be amplified if result combination is poorly designed.

### Example of candidate verification

In finding a subset matching sum and size constraints, one random trial can propose a subset. The verifier directly checks elements are valid, satisfy uniqueness rules, sum to the target, and match the required size. Only candidates passing the verifier are accepted.

In pure decision problems lacking an easy “true” certificate, use an algorithm type and amplification method proved appropriate, instead of arbitrarily applying an OR strategy.

## 13. Two-sided Monte Carlo and majority voting

If each trial is an algorithm answering **true/false**, and both answers can be wrong, accepting the first answer or taking an OR over all “true” answers does not guarantee reducing overall error.

Another technique is **majority vote**:

1. Run k trials with sufficiently independent randomness.
2. Each trial outputs a binary answer.
3. Choose the answer appearing in more than half the trials.

Suppose each trial answers **correctly with probability at least 1/2+γ**, where γ>0, and correctness indicators are independent under appropriate assumptions. For odd k, Hoeffding’s inequality yields the bound:

~~~text
P(majority answer is wrong)
    <= exp(-2*k*gamma^2)
~~~

This is **amplification for two-sided error**, not the same formula as taking OR over verifiable “successes”.

### When must majority voting not be used?

- If single-trial accuracy is **not strictly above 1/2**, majority voting cannot fix it.
- If outcomes are **completely dependent** (all return the same wrong answer), voting repeatedly does not help.
- If answers do not share the same label space or multiple valid solutions exist, “majority” must be well defined.
- If the problem has an exact verifier, picking one valid candidate is usually simpler than voting.

### Do not conflate Las Vegas and Monte Carlo

- **Las Vegas:** when returning an answer, it is correct; randomness mainly affects runtime. Can retry until found or budget runs out.
- **Monte Carlo:** time is typically bounded beforehand, yet has a probability of returning a wrong/incomplete result; repetition reduces error probability when proved.
- **Randomized heuristic:** may lack any proved bound p. Repeating multiple times can help empirically, yet does not automatically become a mathematical guarantee.

## 14. Multiple subproblems and the union bound

Sometimes an algorithm must complete **m subproblems**, each with its own failure risk. To keep the probability that **at least one subproblem fails** at most δ, a safe technique is allocating budget:

~~~text
delta_per_subproblem = delta / m
~~~

If each subproblem has failure probability after repetition at most δ/m, then by the **union bound**:

~~~text
P(any subproblem fails)
    <= sum_{i=1..m} P(subproblem i fails)
    <= m*(delta/m)
    = delta
~~~

**The union bound does not require subproblems to be independent.** Independence only relates to how you prove each subproblem’s failure probability via independent repetition.

### Example

Given 100 randomized requests that must all succeed, wanting total risk of any request failing ≤1%:

~~~text
m = 100
delta_total = 0.01
delta_each = 0.0001
~~~

With single-trial success probability for each request at least p=0.2, we can pick for each request:

~~~text
k_each >= ln(0.0001)/ln(0.8)
       ≈ 41.275...

k_each = 42
~~~

Then the union bound guarantees the probability any request still fails is ≤1%, without assuming requests are independent of one another.

### Note that bounds can be conservative

The union bound is usually not tight, yet simple and safe. When dependence/independence structure between subproblems is known, tighter bounds may exist; avoid that complexity unless runtime budgets demand it.

## 15. How to know p and choose reliable thresholds

The formula `k_min=ceil(lnδ/ln(1−p))` is only useful when **p is trustworthy**.

### Case where p is proved

Theoretical analysis may prove that on every valid input, each run with fresh randomness has success probability at least p₀. Then use **p₀** for budgeting, even if actual probability can be higher.

### Case where p is estimated empirically

If you run 100 trials and see 20 successes, the sample proportion estimate is 0.2. However, **you cannot automatically treat p≥0.2 as proved**. Sample proportions have random sampling error, and test inputs may not represent harder inputs.

To make a probabilistic commitment from data, you need a statistical model, suitable dataset, and a **confidence lower bound** for p at a chosen confidence level. Using a lower bound p_lower instead of the point estimate yields a larger budget k with stronger justification.

### p varies across inputs

On easy inputs, p may be high; on hard inputs, p may be tiny. If a problem requires a risk bound across **all inputs**, you need a p bound valid for every input in that domain, not the average p over easy data.

### p varies across trials

If the conditional probability at trial i is p_i and trials are sufficiently independent under the model:

~~~text
P(all fail) = PRODUCT_i (1-p_i)
~~~

If only conditional lower bounds p_i are known, we get:

~~~text
P(all fail) <= PRODUCT_i (1-p_i)
~~~

Do not silently replace all p_i with one constant p without a valid common lower bound.

## 16. Common reasoning and implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Computing k-trial success probability as k·p | Can exceed 1 and double-counts events | Use `1−(1−p)^k` |
| Forgetting the independence assumption | Exponential bound can be wrong | Verify independence or conditional bound |
| Creating new RNG with same seed every trial | Repeats the exact same path | Use appropriate fresh randomness |
| Renaming trial yet reusing same sample | Does not boost success chance | Draw genuinely fresh randomness |
| Assuming marginal p per trial suffices | Fails for dependent events | Check probability given failure history |
| Confusing “at least one success” with “all succeed” | Wrong event | Use proper complement event |
| Dividing logs while forgetting to flip inequality | Wrong budget k | Remember ln(1−p)<0 |
| Rounding k down | Fails to reach δ | Use ceil / check bound |
| Treating 95% as certainty | Invalid guarantee | State remaining failure probability |
| Treating NOT_FOUND_AFTER_BUDGET as no solution exists | False negative | Name status accurately |
| Accepting any “true” output without verification | Amplifies false positives | Use verifier or proper voting |
| OR-ing two-sided binary answers | Can increase overall error | Use majority vote if conditions hold |
| Majority vote over identical dependent runs | Does not reduce error | Ensure sufficiently independent randomness |
| Computing expectation 1/p and treating it as worst-case bound | Ignores tail | Use δ to pick k |
| Using average p from tests as bound for all inputs | Lacks general guarantee | Prove p_min |
| Multiplying probabilities across subproblems without proving independence | Wrong system probability | Use union bound |
| Omitting p=0, p=1, k=0 | log0/NaN errors | Handle boundaries explicitly |
| Computing `1-Math.pow(1-p,k)` for tiny p | Cancellation error | `log1p/expm1` |
| Setting δ=0 with 0<p<1 and demanding finite k | Impossible to satisfy | Accept δ>0 or p=1 |
| Unbounded retries in real-time systems | Unbounded runtime | Enforce budget k / time limit |
| Measuring probability from few samples | High estimation noise | Adequate experiments and CIs |
| Skipping remainder or candidate correctness checks | Silent wrong answers | Independent verifier |
| Ignoring per-trial setup cost | Underestimates runtime | Include full per-trial cost C_i |

## 17. Testing, cross-checking, and probabilistic verification

### Checking formulas on small cases

- p=0.2,k=1: success=0.2.
- p=0.2,k=5: success=0.67232.
- p=0.2,k=14: success≈0.9560195.
- p=0.25,k=4: success=175/256.
- p=0,k=10: success=0.
- p=1,k=1: success=1.
- k=0 for any p: success=0.
- p=0.5,k=3: failure=1/8; `minTrials` with δ=1/8 must return 3.

### Checking monotonicity

For 0≤p≤1:

~~~text
successAfter(p,k+1) >= successAfter(p,k)
failureAfter(p,k+1) <= failureAfter(p,k)
~~~

With fixed p and increasing k, success probability is nondecreasing. With fixed k>0 and increasing p, success probability is also nondecreasing.

### Checking formulas by enumeration

If each trial has 4 equiprobable outcomes and exactly one outcome counts as success, then for k=4:

~~~text
total = 4^4 = 256
all fail = 3^4 = 81
success = 175
~~~

Counting paths is **independent of floating-point code**. This is an excellent oracle for small values because it needs no random sampling and has zero statistical noise.

### Empirical testing with an RNG

When simulating many groups of k trials and counting success rates, results tend to lie near `1-(1-p)^k` yet need not match identically. Tests need an acceptance interval based on the binomial distribution or a test with clear significance level; do not assert digit-exact equality on finite random samples.

### Testing dependent scenarios

Create a single random event and reuse that success flag across k trials; results must exhibit success probability p, not the independent amplification formula. This is an important test reinforcing **applicability conditions**.

### Testing early stopping

Provide a fixed trial sequence `[false,false,true,false]`. The algorithm must return success=true after **3 attempts**, without executing the fourth attempt. Provide `[false,false,false,false]`, and it must report failure after all 4 attempts. For k=0, the callback must never be invoked.

### Testing candidate invariants

If the procedure returns a candidate answer, test the verifier on both valid and invalid candidates. The retry controller **must never** stop on an unverified success signal if the algorithm can produce false positives.

## 18. Designing retry APIs in products and services

In real systems, “retrying” can also refer to network errors, I/O operations, timeouts, and side effects. Distinguish **repetition for randomized success amplification** from **retry operations** in distributed systems.

### Differences between the two models

- In a randomized algorithm, each trial uses fresh randomness for another chance at finding a valid result.
- In networked systems, re-sending the same request can have **ambiguous execution state**, risking duplicate side effects on retry.
- An error may have a persistent cause (permissions, bad input) making every retry’s success probability near 0; retrying repeatedly wastes resources.
- Shared dependencies like a downed service make retries **strongly correlated**, violating independent Bernoulli assumptions.

### Budgets, backoff, and idempotency

In services, one typically needs **retry limits**, **backoff** (often with jitter), timeouts, rate limits, and **idempotency keys** for operations that must avoid duplicate execution. These mechanisms address safety and load control; they **do not themselves prove** `1-(1-p)^k`.

If a server returns an unrecoverable authentication error, retrying the same request does not amplify success via independent p. If a write request may have succeeded despite a client timeout, blind retries can create duplicate records. Probability theory provides only a reference model **when assumptions actually hold**.

### A safe result design

An API can return:

~~~text
SUCCESS(validatedResult, attemptsUsed)
BUDGET_EXHAUSTED(attemptsUsed)
PERMANENT_ERROR(reason)
CANCELLED(attemptsUsed)
~~~

This helps callers distinguish “result obtained”, “not found within attempted budget”, “fixed error that should not be retried”, and “cancelled”. Never conflate `BUDGET_EXHAUSTED` with a mathematical `NO_SOLUTION`.

## 19. Practice exercises

1. State the definition of a Bernoulli trial and probability p.
2. Express the event “all k trials fail” as an intersection of F_i.
3. Prove the probability all k trials fail is (1−p)^k under independence.
4. Prove the probability of at least one success is 1−(1−p)^k.
5. Compute success probability for p=0.2 and k=3.
6. Compute failure probability for p=0.2 and k=5.
7. Explain why k·p is not the right formula.
8. Compute the marginal probability gain when increasing from k to k+1.
9. Prove failure after 2k trials equals the square of failure after k trials under independence.
10. For p=0.2 and δ=0.05, find minimal k and check k−1.
11. For p=0.1 and δ=0.01, find minimal k.
12. Prove the inequality direction must flip when dividing by ln(1−p).
13. Handle p=0,k>0 and p=1,k>0.
14. Prove no finite budget exists for δ=0 when 0<p<1.
15. Construct a counterexample of trials with marginal p yet complete dependence.
16. Write the failure bound under condition `P(S_i | past failures)≥p`.
17. Explain the difference between equality for i.i.d. and ≤ for conditional bounds.
18. Describe a history-adaptive heuristic and analyze the probability condition it must preserve.
19. Compute P(T=t) for the first success time.
20. Prove E[T]=1/p in the geometric distribution.
21. Compute E[min(T,k)] and apply to p=1/4,k=4.
22. Distinguish expected time from a worst-case bound.
23. Compute the number of length-4 sequences when each step has 4 equiprobable outcomes.
24. Count 81 all-fail sequences and 175 sequences with success.
25. Count sequences with first success at trials 1,2,3,4.
26. Implement a Java method returning `successAfter(p,k)` using `log1p/expm1`.
27. Implement `minTrials` validating δ∈(0,1), p∈[0,1].
28. Write `repeatUpTo(k,trial)` stopping at the first success.
29. Test `[false,false,true,false]` and confirm only 3 trials run.
30. Test zero successes and confirm the API returns BUDGET_EXHAUSTED, not NO_SOLUTION.
31. Try creating `new Random(seed)` inside every iteration and observe the dependence.
32. Implement a verifier for a concrete candidate-search problem.
33. Give an example showing why OR-ing two-sided Monte Carlo outputs is wrong.
34. Derive a majority-vote bound via Hoeffding when accuracy >1/2.
35. For m=100 and δ=0.01, allocate δ/m and pick k when p=0.2.
36. Prove the union bound requires no independence across subproblems.
37. Discuss why p estimated from 100 trials is not automatically a reliable lower bound.
38. Compare using p_mean vs. p_min on a group of hard inputs.
39. Analyze k repetitions when each trial has variable cost and a time limit.
40. Design a retry system with backoff and idempotency, explaining how it differs from the amplification model.

## 20. Checklist and summary

Before applying independent repetition, check:

- Is **success** defined precisely and verifiably?
- Does each trial have success probability **exactly p**, **at least p**, or only estimated?
- Are trials independent, or is there a **conditional** success bound after failures?
- Does the RNG source genuinely supply fresh randomness suitable for the goal?
- Are trial count k and threshold δ chosen under 0<p≤1, 0<δ<1?
- Did you compute `1−(1−p)^k` instead of k·p?
- When taking logs, did you remember `ln(1−p)<0` and round k up?
- Did you handle p=0,p=1,k=0 before calling log1p/expm1?
- Do you stop early once the **verifier** certifies a result?
- On budget exhaustion, do you report **not yet succeeded** rather than **no solution exists**?
- Is the problem one-sided (OR-able) or two-sided (needing another combiner)?
- Across multiple subproblems, did you allocate δ and apply the union bound validly?
- Did you verify with probability tables, small enumerations, and dependent cases?
- Did you account for retry overhead, reinitialization, time limits, and memory?
- If applying to service APIs, did you consider backoff, unknown states, and idempotency?

**In summary**, for independent trials each succeeding with probability p:

~~~text
P(success in <= k attempts) = 1-(1-p)^k
P(no success in k attempts) = (1-p)^k
k_min for failure at most delta
    = ceil(ln(delta)/ln(1-p))       (0<p<1, 0<delta<1)
~~~

Independent repetition shrinks failure probability exponentially and lets you trade **runtime for confidence**. Yet the formula is meaningful only under sound probability assumptions: **outcome dependence, repeated random seeds, false positives, p-estimation errors, or shifting inputs** can all invalidate conclusions. For a solid implementation, set an explicit budget k, use an appropriate randomness source, stop once a **valid verified result** is found, and treat “budget exhausted” as its own information state rather than a proof of nonexistence.
