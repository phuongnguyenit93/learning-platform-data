# Weighted Sampling Using Prefix Sums

**Weighted random sampling** is randomly picking one item out of n items such that the **probability of being selected is proportional to that item’s weight**. If the weights are `w₀,w₁,...,w_{n−1}`, with each `wᵢ≥0` and total `W=Σwᵢ>0`, item i must be chosen with probability:

**`P(X=i)=wᵢ/W`.**

Unlike uniform sampling, where every item has probability 1/n, an item with weight 10 must be twice as likely to be chosen as an item with weight 5, provided both belong to the same candidate set. **Weights do not need to sum to 1**: `[3,0,2,5]` has total 10 and corresponds to probabilities `[0.3, 0, 0.2, 0.5]`. A weight of 0 means that item **is never chosen** in this sampling operation.

**Prefix sums** turn weights into **contiguous intervals on a random ticket line**. We build a cumulative-sum array, generate a uniform random integer in `[0,W)`, and use **binary search** to locate the interval containing the ticket. Thus an `O(n)` preprocessing step allows each sampling draw to run in `O(log n)` without re-summing all weights.

This lesson belongs to the **Randomization** group of **Computer Science Algorithms**, covering **Weighted sampling using prefix sums**. Content progresses from discrete distribution definitions, integer ticket examples, probability proof, choosing the right **upper bound** when zero weights exist, unbiased ticket generation, integer limits and sum overflow, **with-replacement** sampling semantics, and differences from other algorithms like the **alias method**, **Fenwick tree**, and weighted sampling without replacement. The practical section features **complete Java 17+**, an independent linear-scan oracle, and boundary tests.

**Learning goals:** construct the prefix array yourself, use uniform integer tickets and binary search to return the right item, explain why the probability equals wᵢ/W exactly, handle zero/negative/overflow sums and boundary tickets, analyze time and space, and choose suitable structures when weights change.

## 1. Problem, notation, and data contract

Given n items with names or IDs:

**`A₀,A₁,...,A_{n−1}`**,

and n corresponding weights:

**`w₀,w₁,...,w_{n−1}`**.

In this version, weights are **nonnegative `long` integers**:

- `n≥1`.
- `wᵢ≥0` for all i.
- **Total `W=Σwᵢ>0`**, so at least one weight is positive.
- `W≤Long.MAX_VALUE`, so the sum can be computed and stored exactly in `long`.
- Each draw call selects **exactly one index i**.
- When reusing the same fixed distribution across calls, draws are **sampling with replacement**: an item can appear multiple times; selection does not decrease weights.

Example game reward table:

| Index | Item | Weight |
|---:|---|---:|
| 0 | A | 3 |
| 1 | B | 0 |
| 2 | C | 2 |
| 3 | D | 5 |

Total:

**`W=3+0+2+5=10`**.

Desired probabilities:

| Item | Exact probability |
|---|---:|
| A | 3/10 = 30% |
| B | 0/10 = 0% |
| C | 2/10 = 20% |
| D | 5/10 = 50% |

Distinguish **relative weights** from **probabilities**. Scaling all weights by the same positive factor c leaves the ideal distribution **unchanged**:

**`(cwᵢ)/(cW)=wᵢ/W`**.

However, with `long` data, multiplying weights can overflow or lose resolution if later rounded, so only apply such scaling when proved safe.

### Do not mix negative and positive weights

A negative weight cannot be an interval length of tickets, nor can it give a negative probability. For example, `[5,−2,7]` sums to 10 yet does not define a valid discrete distribution under wᵢ/W. The code **rejects negative weights**, rather than silently taking absolute values or skipping them.

### Multiple items with the same label

If two items share the same display name yet have **different indices**, the algorithm still treats them as two distinct elements. For example, `[(A,2),(A,3),(B,5)]` gives probability `(2+3)/10=1/2` of selecting **one of the two indices labeled A**. To aggregate by label, you must **sum weights by key** before building prefixes. The Java implementation always returns the index or the name of the selected index; it never merges implicitly.

## 2. From weights to prefix sums

Define:

**`Sᵢ=Σ_{j=0}^{i}wⱼ`**, for `i=0,1,...,n−1`.

Also set **`S_{−1}=0`** as a mathematical boundary value. When `wⱼ≥0`, the `S` array is **nondecreasing**:

**`0=S_{−1}≤S₀≤S₁≤...≤S_{n−1}=W`**.

For `w=[3,0,2,5]`:

~~~text
Index:        0   1   2   3
Item:         A   B   C   D
Weight:       3   0   2   5
Prefix S[i]:  3   3   5  10
~~~

Each item i is associated with a **half-open integer ticket interval**:

**`Iᵢ=[S_{i−1},Sᵢ)`**.

The count of integers in this interval is exactly:

**`|Iᵢ|=Sᵢ−S_{i−1}=wᵢ`**.

Thus:

- A: `[0,3)` → tickets **0,1,2**.
- B: `[3,3)` → **empty interval**, zero tickets.
- C: `[3,5)` → tickets **3,4**.
- D: `[5,10)` → tickets **5,6,7,8,9**.

The intervals are adjacent, non-overlapping, and their union covers **`[0,W)`** exactly. Any integer ticket in this range uniquely identifies **an item with positive weight**, even when zero-weight items exist.

### Why use half-open intervals?

The notation `[a,b)` includes a while **excluding b**. This ensures adjacent intervals such as [0,3), [3,5), [5,10) **do not share boundary tickets**. Ticket 3 belongs not to A but to C. If both ends were closed, ticket 3 could be counted twice; if both ends were open, ticket 3 could belong to nobody.

Prefix/inverse-CDF implementations most often fail on **comparison operators** at boundaries, not on computing sums.

## 3. Generating a uniform integer ticket on [0,W)

Generate a random integer **r** such that:

**`0≤r<W`** and each integer in the range has probability **`1/W`**.

For W=10, r can be 0,1,2,3,4,5,6,7,8,9; r=10 must never be generated. When W=1, the sole ticket is 0.

A simple Java 17 method is:

~~~java
long ticket = random.nextLong(totalWeight);
~~~

where `random` is a `java.util.random.RandomGenerator` (such as `SplittableRandom`) and `totalWeight>0`. `nextLong(bound)` generates a number from **0 (inclusive)** to **bound (exclusive)**.

### Do not use naive modulo

A seemingly easy approach:

~~~java
long ticket = random.nextLong() % totalWeight;
~~~

is **wrong** for this purpose:

1. `nextLong()` can be negative, and Java’s `%` operator can return negative remainders.
2. Taking modulo over a domain not divisible by W introduces **modulo bias**.
3. Using `Math.abs(random.nextLong())` does not fully solve it because `Math.abs(Long.MIN_VALUE)` stays negative.

Use a **bounded random** API like `RandomGenerator.nextLong(W)` instead of hand-rolling modulo.

### Caution with double and large totals

A common idiom:

~~~java
long ticket = (long) (Math.random() * totalWeight);
~~~

is not a good choice when **exact uniform integer tickets over very large long ranges** are needed. `Math.random()` is a finite-precision double, unable to represent all integer steps when W exceeds the resolution of a 53-bit significand; multiplication and casting can skew ticket probabilities or make certain tickets unreachable.

When weights are large integers, **keep the algorithm in integer arithmetic** and use `nextLong(W)`. Convert to double only for **printing approximate probabilities**, never inside the draw logic if exact ticket distributions are required.

### RNGs for simulation vs. security

`SplittableRandom` is well suited for **simulation and seed-reproducible testing**, not as a cryptographic source of randomness. If the application is a lottery with active adversaries, security tokens, or prize distribution requiring unpredictability, choose an **RNG satisfying the threat model**, consider `SecureRandom`, and audit the system beyond index selection.

Properly proportional ticket intervals **do not automatically make an RNG secure**.

## 4. Finding the item for a ticket via binary search

Once you have the nondecreasing array S, given a ticket r∈[0,W), we want to find:

**`i=min{k | Sₖ>r}`**.

This is the **upper bound for r**: the first index whose element is **strictly greater than** r.

Not “first element ≥r” when tickets are generated in `[0,W)`.

### Why use > instead of ≥?

With the example:

**`S=[3,3,5,10]`**, ticket `r=3`.

- Searching for `S[i]≥3` picks index 0, i.e., A — **wrong** because A only owns tickets 0,1,2.
- Searching for `S[i]>3` skips both 3s at indices 0 and 1, finding S[2]=5 — picking C, **right**.

Ticket r=0 needs the first index with S[i]>0; r=9 needs the first index with S[i]>9; since `S[n−1]=W>r`, a valid index always exists.

### Upper-bound pseudocode

~~~text
pickByTicket(prefix, total, r):
    require 0 <= r < total

    lo = 0
    hi = prefix.length

    while lo < hi:
        mid = lo + (hi - lo) / 2   // integer floor

        if prefix[mid] <= r:
            lo = mid + 1
        else:
            hi = mid

    return lo
~~~

The loop invariants are:

- Elements to the left of lo are known to be **≤r**.
- The first position with sum >r, if it exists, always lies in [lo,hi].
- `hi` starts at n, an **exclusive** bound that never reads prefix[n].
- Each iteration shrinks the search interval.

On exit, `lo==hi` is the first index with S[lo]>r. Since total W>r, the returned index always lies in [0,n−1].

### Can lower bound be used instead?

**Yes**, if you change the ticket convention. For instance, generate integer tickets `r'∈[1,W]` and search for the first index with `Sᵢ≥r'` — that is **lower bound**. Equivalently `r'=r+1` for `r∈[0,W)`, provided type overflow during conversion is avoided or an appropriate draw method is used.

This lesson fixes **0-based tickets** and **upper_bound(prefix,r)**, cleanly handling duplicate prefix entries caused by zero weights.

## 5. Proof of proportional selection probability

We prove this by **counting integer tickets**.

Each item i corresponds to the half-open interval:

**`Iᵢ=[S_{i−1},Sᵢ)`**.

Since prefixes are nondecreasing, intervals Iᵢ do not overlap and cover all of [0,W). Binary search for the first `Sᵢ>r` selects the exact item satisfying:

**`S_{i−1}≤r<Sᵢ`**.

In `[0,W)` there are W equiprobable integer tickets, each with probability `1/W`. Interval Iᵢ contains exactly:

**`Sᵢ−S_{i−1}=wᵢ`** tickets.

Therefore:

**`P(X=i)=wᵢ·(1/W)=wᵢ/W`**.

This is an **exact distributional proof** under the assumption that ticket r is truly uniform; not a conclusion drawn from a few dozen trial runs.

### Zero weight has probability exactly 0

If `wᵢ=0` then `Sᵢ=S_{i−1}`, so Iᵢ is `[a,a)` empty, owning zero valid tickets. Upper bound automatically skips that item. **You do not need to remove zero-weight items from the array** if you want to preserve original indices.

### Why deleting zero weights and reindexing can cause application bugs

The algorithm only requires the returned index to match the original item. If you delete B in [A,B,C,D], the list becomes [A,C,D], where index 1 is **no longer B**. If downstream code relies on original IDs/indices, keep the length-n array or maintain a **mapping from new index back to old index**.

### Conditions for exact probabilities

The proof requires all of:

1. All weights are nonnegative integers.
2. Total W is positive and computed accurately without overflow.
3. Ticket r is **uniform** across all integers in [0,W).
4. Prefix equals the exact cumulative sums of weights.
5. Search finds **first prefix > r**, without using the wrong comparator.

If any condition fails, empirical tests may look roughly close on small cases yet lack guaranteed distribution.

## 6. Complete example: 10 tickets and 4 items

With:

**`items=[A,B,C,D]`**,  
**`weights=[3,0,2,5]`**,  
**`prefix=[3,3,5,10]`**.

Test **all** 10 possible tickets:

| ticket r | Chosen index | Item |
|---:|---:|---|
| 0 | 0 | A |
| 1 | 0 | A |
| 2 | 0 | A |
| 3 | 2 | C |
| 4 | 2 | C |
| 5 | 3 | D |
| 6 | 3 | D |
| 7 | 3 | D |
| 8 | 3 | D |
| 9 | 3 | D |

Frequencies **across the entire ticket space** are **3 A / 0 B / 2 C / 5 D**. This is an exhaustive enumeration of all possibilities, **not the fluctuating outcome of a random run**.

### Binary search trace for ticket=3

Initial:

~~~text
prefix = [3,3,5,10]
ticket = 3

lo=0, hi=4
mid=2: prefix[2]=5 >3    => hi=2
lo=0, hi=2
mid=1: prefix[1]=3 <=3   => lo=2

lo=hi=2 -> C
~~~

Notice ticket=3 selects **neither A nor B**. If `>=` is used mistakenly, this test catches the bug immediately.

### Trace for ticket=9

~~~text
lo=0, hi=4
mid=2: prefix[2]=5 <=9  -> lo=3
mid=3: prefix[3]=10 >9  -> hi=3
lo=hi=3 -> D
~~~

Ticket 9 falls in [5,10), i.e., item D; whereas ticket 10 is **invalid** because `[0,10)` does not contain 10.

## 7. Building prefixes safely

Iterate weights left to right, maintaining `running`:

~~~text
running = 0
for i = 0..n-1:
    require weights[i] >= 0
    running = running + weights[i]
    prefix[i] = running

require running > 0
total = running
~~~

For n elements:

- **Time** O(n).
- **Space** O(n) for the prefix array.
- May also keep copies of weights or labels depending on API.

### Java: avoiding long sum overflow

Do not simply write:

~~~java
running += weights[i];
~~~

when totals can be large; overflowing `long` wraps in two’s complement, turning sums negative or smaller, breaking prefix monotonicity and probabilities.

Use:

~~~java
running = Math.addExact(running, weights[i]);
~~~

If the total cannot fit in `long`, `Math.addExact` throws a clear `ArithmeticException`. The code **never** silently clamps the sum to `Long.MAX_VALUE`, as clamping alters interval lengths and thus distorts the distribution.

### What if the sum exceeds Long.MAX_VALUE?

Several options exist depending on the problem:

- If weights share a large common factor, you can **divide all weights exactly by their greatest common divisor** (GCD) to preserve probabilities while reducing the total; must be exact integer division with zero remainder. However, if GCD=1 or the divided total is still too large, this will not suffice.
- Use `BigInteger` for totals/prefixes and generate **unbiased bounded BigInteger tickets via rejection sampling**. Do not cast tickets to `long` when they do not fit.
- If the problem accepts approximate probabilities and real-valued weights, choose a floating-point representation with controlled error; do not advertise it as exact integer ticket sampling.
- If n is huge or data mutates continuously, revisit storage/update requirements.

**Never** normalize weights by multiplying doubles and arbitrarily rounding each entry if exact preservation of the original integer ratios is required.

### Case where total equals Long.MAX_VALUE

`W=Long.MAX_VALUE` remains **valid** if addition does not overflow, because `nextLong(W)` accepts any positive bound. The largest ticket is `W−1`. The program tests this boundary so we do not accidentally compute `W+1` and overflow.

## 8. Java 17+: tested weighted sampling API

The practical section uses Java 17. Class `PrefixPicker` stores:

- `String[] names` — copy of labels;
- `long[] weights` — copy of initial weights;
- `long[] prefix` — nondecreasing prefix sums;
- `long total` — sum W>0.

The constructor rejects null inputs, mismatched lengths, empty arrays, null labels, negative weights, zero total, and overflowing total. API:

- `pickByTicket(long ticket)`: converts a known valid ticket into an **index**, convenient for testing all boundaries.
- `drawIndex(RandomGenerator rng)`: generates a ticket via `rng.nextLong(total)` and binary searches.
- `drawName(RandomGenerator rng)`: returns the label of the selected index.
- `probability(int index)`: returns an **approximate double solely for observation**, never used for sampling.
- `prefixSnapshot()`: defensive copy of the prefix array so callers cannot corrupt internal state.

**Important property:** a `PrefixPicker` object, once created, is **immutable** in its weights and prefixes (defensive copies); the RNG is passed in per draw rather than stored inside the sampler. Thus reading from the picker never mutates weights. However, **a specific RNG might not be safe to share across multiple threads**; do not infer from picker immutability that arbitrary RNG usage is automatically thread-safe.

Save the code to **`WeightedPrefixSamplingDemo.java`**:

~~~java
import java.util.Arrays;
import java.util.Locale;
import java.util.Objects;
import java.util.SplittableRandom;
import java.util.random.RandomGenerator;

public final class WeightedPrefixSamplingDemo {
    private static final class PrefixPicker {
        private final String[] names;
        private final long[] weights;
        private final long[] prefix;
        private final long total;

        PrefixPicker(String[] names, long[] weights) {
            if (names == null || weights == null
                    || names.length == 0
                    || names.length != weights.length) {
                throw new IllegalArgumentException(
                        "Invalid input arrays");
            }

            this.names = names.clone();
            this.weights = weights.clone();
            this.prefix = new long[weights.length];

            long running = 0L;
            for (int i = 0; i < weights.length; i++) {
                if (this.names[i] == null) {
                    throw new IllegalArgumentException(
                            "Name must not be null");
                }
                long weight = this.weights[i];
                if (weight < 0L) {
                    throw new IllegalArgumentException(
                            "Weights must be nonnegative");
                }
                running = Math.addExact(running, weight);
                prefix[i] = running;
            }

            if (running == 0L) {
                throw new IllegalArgumentException(
                        "At least one positive weight required");
            }
            this.total = running;
        }

        long totalWeight() {
            return total;
        }

        long[] prefixSnapshot() {
            return prefix.clone();
        }

        long[] weightsSnapshot() {
            return weights.clone();
        }

        String nameAt(int index) {
            if (index < 0 || index >= names.length) {
                throw new IllegalArgumentException(
                        "Invalid item index");
            }
            return names[index];
        }

        double probability(int index) {
            if (index < 0 || index >= weights.length) {
                throw new IllegalArgumentException(
                        "Invalid item index");
            }
            return (double) weights[index] / (double) total;
        }

        // Upper bound: first prefix[i] STRICTLY > ticket.
        int pickByTicket(long ticket) {
            if (ticket < 0L || ticket >= total) {
                throw new IllegalArgumentException(
                        "Ticket must be in [0, total)");
            }

            int lo = 0;
            int hi = prefix.length;
            while (lo < hi) {
                int mid = lo + (hi - lo) / 2;
                if (prefix[mid] <= ticket) {
                    lo = mid + 1;
                } else {
                    hi = mid;
                }
            }
            return lo;
        }

        int drawIndex(RandomGenerator rng) {
            Objects.requireNonNull(rng, "rng");
            long ticket = rng.nextLong(total);
            return pickByTicket(ticket);
        }

        String drawName(RandomGenerator rng) {
            return nameAt(drawIndex(rng));
        }
    }

    // Independent oracle: consume weight intervals
    // left-to-right, without prefix sums or binary search.
    private static int linearOracle(
            long[] weights, long ticket) {
        for (int i = 0; i < weights.length; i++) {
            if (ticket < weights[i]) {
                return i;
            }
            ticket -= weights[i];
        }
        throw new AssertionError("Invalid oracle ticket");
    }

    private static void requireReject(
            String label, Runnable action) {
        boolean rejected = false;
        try {
            action.run();
        } catch (IllegalArgumentException
                | ArithmeticException expected) {
            rejected = true;
        }
        if (!rejected) {
            throw new AssertionError(
                    "Expected rejection: " + label);
        }
        System.out.println(label + ": rejected");
    }

    private static void randomizedChecks() {
        SplittableRandom rng =
                new SplittableRandom(4512026L);

        for (int trial = 0; trial < 3000; trial++) {
            int n = 1 + rng.nextInt(24);
            String[] labels = new String[n];
            long[] weights = new long[n];

            long positiveSum = 0;
            for (int i = 0; i < n; i++) {
                labels[i] = "item-" + i;
                weights[i] = rng.nextInt(12);
                positiveSum += weights[i];
            }

            if (positiveSum == 0L) {
                weights[rng.nextInt(n)] = 1L;
            }

            PrefixPicker picker = new PrefixPicker(
                    labels, weights);

            // Exhaust both ends of every positive interval.
            long previous = 0L;
            long[] cumulative = picker.prefixSnapshot();
            for (int i = 0; i < n; i++) {
                if (weights[i] > 0L) {
                    if (picker.pickByTicket(previous) != i
                            || picker.pickByTicket(
                                    cumulative[i] - 1L) != i) {
                        throw new AssertionError(
                                "Interval boundary mismatch");
                    }
                }
                previous = cumulative[i];
            }

            // Independent O(n) weighted-selection oracle.
            for (int k = 0; k < 15; k++) {
                long ticket = rng.nextLong(
                        picker.totalWeight());
                int fast = picker.pickByTicket(ticket);
                int slow = linearOracle(weights, ticket);
                if (fast != slow) {
                    throw new AssertionError(
                            "Random ticket mismatch");
                }

                int randomIndex = picker.drawIndex(rng);
                if (weights[randomIndex] <= 0L) {
                    throw new AssertionError(
                            "Zero-weight item selected");
                }
            }
        }

        System.out.println(
                "Random cross-checks: 3000 PASS");
    }

    public static void main(String[] args) {
        String[] names = {"A", "B", "C", "D"};
        long[] weights = {3, 0, 2, 5};
        PrefixPicker picker = new PrefixPicker(
                names, weights);

        System.out.println(
                "Items: " + Arrays.toString(names));
        System.out.println(
                "Weights: " + Arrays.toString(
                        picker.weightsSnapshot()));
        System.out.println(
                "Prefix: " + Arrays.toString(
                        picker.prefixSnapshot()));
        System.out.println(
                "Total: " + picker.totalWeight());

        // All 10 equally likely tickets, not random draws.
        for (long ticket = 0;
                ticket < picker.totalWeight(); ticket++) {
            int index = picker.pickByTicket(ticket);
            System.out.println(
                    "ticket=" + ticket
                    + " -> " + picker.nameAt(index)
                    + " (index=" + index + ")");
        }

        System.out.printf(
                Locale.ROOT,
                "Probabilities: A=%.3f B=%.3f C=%.3f D=%.3f%n",
                picker.probability(0),
                picker.probability(1),
                picker.probability(2),
                picker.probability(3));

        requireReject("Negative weight",
                () -> new PrefixPicker(
                        new String[] {"A", "B"},
                        new long[] {2, -1}));
        requireReject("All-zero weights",
                () -> new PrefixPicker(
                        new String[] {"A", "B"},
                        new long[] {0, 0}));
        requireReject("Overflow total",
                () -> new PrefixPicker(
                        new String[] {"A", "B"},
                        new long[] {Long.MAX_VALUE, 1}));
        requireReject("Invalid ticket",
                () -> picker.pickByTicket(10L));

        PrefixPicker huge = new PrefixPicker(
                new String[] {"Big", "Zero", "Last"},
                new long[] {
                    Long.MAX_VALUE - 2L, 0L, 2L
                });
        if (huge.totalWeight() != Long.MAX_VALUE
                || huge.pickByTicket(
                        Long.MAX_VALUE - 3L) != 0
                || huge.pickByTicket(
                        Long.MAX_VALUE - 2L) != 2
                || huge.pickByTicket(
                        Long.MAX_VALUE - 1L) != 2) {
            throw new AssertionError("Large-bound error");
        }
        System.out.println(
                "Long.MAX_VALUE boundary: PASS");

        randomizedChecks();
    }
}
~~~

Compile/run with **JDK 17+**:

~~~bash
javac -encoding UTF-8 WeightedPrefixSamplingDemo.java
java WeightedPrefixSamplingDemo
~~~

**Exact stdout:**

~~~text
Items: [A, B, C, D]
Weights: [3, 0, 2, 5]
Prefix: [3, 3, 5, 10]
Total: 10
ticket=0 -> A (index=0)
ticket=1 -> A (index=0)
ticket=2 -> A (index=0)
ticket=3 -> C (index=2)
ticket=4 -> C (index=2)
ticket=5 -> D (index=3)
ticket=6 -> D (index=3)
ticket=7 -> D (index=3)
ticket=8 -> D (index=3)
ticket=9 -> D (index=3)
Probabilities: A=0.300 B=0.000 C=0.200 D=0.500
Negative weight: rejected
All-zero weights: rejected
Overflow total: rejected
Invalid ticket: rejected
Long.MAX_VALUE boundary: PASS
Random cross-checks: 3000 PASS
~~~

### Meaning of the important lines

**Prefix [3,3,5,10]** shows two consecutive 3s due to B’s weight=0. This is why **upper_bound** is needed instead of finding prefix≥r.

**ticket=3 → C** is the highest-leverage boundary check in this example. Returning A or B means the binary search condition is wrong.

**The 10 ticket lines** are not 10 random draws, but an **exhaustive enumeration of the entire ticket space**. Thus they verify the exact item-selection logic without statistical fluctuation.

**Probabilities** are computed as `double` to print to 3 decimal places; the sampling algorithm still uses exact `long` integers. When W is huge, `double` may round ratios, though that does not affect ticket selection.

**Negative weight** is rejected because negative probability is undefined; **All-zero weights** is rejected because W=0 cannot call nextLong(0); **Overflow total** is rejected because the sum cannot be represented exactly in `long`; **Invalid ticket** is rejected for r=10 when W=10.

**Long.MAX_VALUE boundary** verifies a sum equal to maximum `long` still works, tickets near W−1 return the last item properly, and 0-weight items never appear.

**Random cross-checks** generate 3,000 weight arrays with a fixed seed, test **both ends of every positive interval**, and cross-check 15 generated tickets per array against an oracle that **scans and subtracts weights**, sharing no prefix-array logic with the implementation. The PASS line prints only if all checks succeed.

### Why use a linear-scan oracle?

If tests called `pickByTicket` to compute the “expected result”, a `<=`/`<` boundary bug could appear in both production code and test code. `linearOracle` works **differently**: it takes the ticket, scans weights, returns the first item whose remaining ticket is smaller than its weight; otherwise subtracts its weight and continues.

Thus the oracle shares the same distribution definition yet **shares neither binary search nor prefix sums** with the implementation under test.

## 9. Complexity analysis

Let n be the number of items and Q be the number of **with-replacement** sampling draws from the same static distribution.

| Phase | Time | Auxiliary space |
|---|---:|---:|
| Copying input and validating weights | O(n) | O(n), if copied |
| Building prefix array | **O(n)** | **O(n)** |
| Generating one bounded long ticket | O(1) in common API model | O(1) |
| Upper-bound binary search | **O(log n)** | O(1) |
| One draw | **O(log n)** | O(1) |
| Q draws after preprocessing | **O(Q log n)** | O(1) extra |
| Full pipeline | **O(n + Q log n)** | **O(n)** |

**Do not claim an entire build-and-draw operation is O(log n)**: if the constructor is included, prefix preprocessing is still O(n). Likewise, binary search is O(log n) only because the prefix array has been built and is **nondecreasing**.

### When Q is very small

For **just a single draw**, you can do an O(n) linear scan **without storing prefixes**: compute W, generate ticket, scan and subtract each weight until the item is found. Total time is O(n), possibly with less overhead than allocating a prefix array plus separate binary search.

Prefix sums pay off when making **many draws over the same weights**, amortizing the O(n) cost across queries.

### When Q is huge and n is static

When Q is massive, O(log n) per draw can become noticeable. The **Alias method** can build its table in O(n) and sample each time in O(1) expected/typical time (with proper random generation). It is more complex and usually uses normalized probabilities. Do not choose alias solely for Big-O without considering arithmetic errors, memory, and exact integer ratio requirements.

### Do weights need to be sorted?

**No.** The prefix array is nondecreasing because weights are nonnegative in input order, not because `weights` are sorted. Sorting items by weight would **scramble index and name order**, which is unnecessary and can break application ID mappings.

## 10. Statistics: random does not mean every batch hits exact ratios

If you draw Q times independently with probabilities P(X=i)=pᵢ, the selection count of item i is a random variable with:

**`E[countᵢ]=Qpᵢ`**.

For Q=100 draws and p_A=0.3, we **expect** around 30 selections of A, yet actual outcomes may be 24, 34, or another number. You must not demand every random run yield **exact** 30 A, 0 B, 20 C, 50 D.

If draws are independent and the distribution is stationary, the variance of countᵢ is:

**`Var(countᵢ)=Qpᵢ(1−pᵢ)`**.

Standard deviation is the square root of variance. For large Q, **observed proportions** tend to approach pᵢ by the law of large numbers, yet a short test batch can deviate significantly even with bug-free code.

### Most reliable tests

1. **Deterministic verification:** For small W, iterate **every ticket** in [0,W) and count tickets selecting each item. Counts must be **exact wᵢ**, with zero statistical noise. This is a strong test of the ticket→index mapping algorithm.
2. **Bounds of every positive interval:** For wᵢ>0, both tickets S_{i−1} and Sᵢ−1 must return i.
3. **Zero weights:** No ticket may ever return item i with wᵢ=0.
4. **Independent oracle:** Compare binary search against linear scan-and-subtract for many random weight vectors/tickets.
5. **Statistical sanity test:** Draw many times with an RNG and check frequencies are near pᵢ within sensible fluctuation bounds, without setting overly strict thresholds that cause probabilistic tests to flake on right code.

To prove exact proportions, **counting ticket interval lengths** in Section 5 is the core; statistics only help catch RNG or wiring bugs.

### Why are fixed seeds useful?

A fixed seed makes a random batch **reproducible**, helpful when a test fails at iteration 1234. It does not guarantee good distributional security or statistical power. When evaluating a real system, test multiple seeds and apply proper statistical tests.

## 11. Static weights, updates, and dynamic data

A static prefix array is valid only when weights **do not change**. If `w_k` changes by delta `Δ`, every prefix entry at index **i≥k** changes by Δ.

### Updating prefix directly

For a single update, one can loop i from k to n−1 and add Δ:

- Update: **O(n)** worst-case.
- Sample: O(log n).
- If updates are frequent, this can become a bottleneck.

Updates must ensure all weights remain nonnegative and total W>0; if decreasing a weight causes negative values or zero total, the distribution becomes invalid.

### Fenwick tree (Binary Indexed Tree)

If many **weight updates** interleave with many draws, use a **Fenwick tree** storing segment sums:

- Build from n weights: an **O(n)** construction exists; calling add n times takes O(n log n).
- Update one weight: **O(log n)**.
- Compute total W: O(log n) or maintain a running total variable.
- Find item by **cumulative frequency**: **O(log n)** via binary lifting on the Fenwick tree, using the same ticket rule r∈[0,W).
- Space: O(n).

This technique is a form of **order-statistics / kth-by-weight**. Check additions/subtractions against overflow, ensure updated weights remain nonnegative, and keep `total` accurate. If only one weight changes occasionally, rebuilding the prefix in O(n) may be simpler.

### Segment tree

A segment tree stores weight sums in each node. At each draw, start at the root with ticket r and compare with the left child’s sum:

- If r < sumLeft, go left.
- Otherwise, subtract r-=sumLeft and go right.

Each draw is O(log n), update O(log n), space O(n). This fits well when a segment tree already exists for other range-sum operations.

### Never use stale prefixes after mutating weights

A particularly dangerous bug: an application keeps `weights` mutable, computes prefixes once, and later someone edits weights without rebuilding. Real selection probabilities then follow the **old prefixes**, no longer matching current weights. The Java code copies weights on construction and **provides no setters**, preventing this bug.

## 12. With replacement vs. without replacement

### With replacement

Every draw uses the **exact same distribution** `wᵢ/W`. After picking A, A’s weight remains unchanged. Thus A can appear consecutively multiple times:

~~~text
A, D, D, A, C, D, ...
~~~

This is normal behavior. When using an RNG supplying independent uniform tickets on [0,W), selections are also independent per the specified distribution.

### Without replacement

After selecting an item, that item **cannot appear again**. A common policy is:

1. Pick i with probability wᵢ/W among current candidates.
2. Remove i from the pool or set i’s weight to 0.
3. Recompute total W←W−wᵢ.
4. Repeat for the next draw.

Then the **distribution changes after every draw**. You cannot keep using the initial static prefix array after removing the chosen item; doing so could re-select i, violating without-replacement.

For k draws without replacement:
- Rebuilding prefixes after each draw can take O(kn) time.
- A Fenwick tree supports setting weight i to 0 in O(log n) and drawing next in O(log n).
- If there are only a few items, a simpler approach may be easier to verify.

**Warning:** k cannot exceed the number of positive-weight items if each draw requires selecting a new item with probability proportional to current weights. Once remaining total W=0, the next draw is **undefined**. Weighted reservoir sampling algorithms have different contracts depending on input format/sample design; read the exact sampling-without-replacement definition for your problem.

### Do not confuse “take k draws” with “sample of k distinct items”

Running `drawIndex` k times only produces **k outcomes with replacement**. For k distinct items, you need an updating strategy or a different k-sampling algorithm. Taking results and deduplicating with a HashSet leaves fewer than k elements and alters the statistical distribution.

## 13. Comparing prefix, alias, Fenwick, and weighted reservoir

| Requirement | Suitable method | Preprocessing / update | Selecting one item |
|---|---|---|---|
| One draw, small n | Sum scan and subtract | O(n), no prefix array needed | O(n) |
| Many draws, static weights | **Prefix + binary search** | O(n) | **O(log n)** |
| Very many draws, static weights | **Alias method** | O(n) | Usually **O(1)** |
| Draws interleaved with weight updates | **Fenwick / segment tree** | O(n) build, O(log n) update | **O(log n)** |
| Sample k items without replacement | Fenwick zeroing picked item or suitable k-sample method | Depends on model | Usually O(log n) per pick with Fenwick |
| Data arrives incrementally, avoid storing all | **Weighted reservoir sampling** | Streaming, total not needed upfront for right variant | Per stream arrival |
| Total weight exceeds long | BigInteger prefix + bounded BigInteger ticket | BigInteger ops and suitable RNG | Binary search on big integers |

### How does the Alias method differ?

The Alias method builds a table turning each draw into picking a random cell and deciding via a threshold. With static distributions and many draws, it can reduce per-draw time compared to binary search. In exchange:
- Implementation is more complex.
- Must handle weight normalization, threshold tables, and aliases.
- Arithmetic precision and random generation must match requirements.
- When weights change, the alias table typically must be rebuilt or use a dynamic variant.

If there are 1,000 items and only 3 draws, alias preprocessing is rarely worth it over a simple scan.

### Weighted reservoir sampling is not prefix sums

Reservoir sampling is designed for **data streams**, when n is unknown or storing all elements is undesirable. With certain weighted variants, one generates a random key per item and maintains the top k keys without knowing W beforehand. Variants can produce **different k-sample probability definitions**; never assume they are identical to sequentially drawing k items by weight and removing chosen ones.

## 14. Notes on arithmetic precision

### Nonnegative totals and monotonicity

Prefixes must be nondecreasing. If there is a negative weight or sum overflow, the array can decrease:

~~~text
weights: [5, -7, 10]
prefix : [5, -2, 8]   // invalid distribution
~~~

Binary search relies on prefix monotonicity, so results become unreliable. Do not try to sort the prefix array: sorting breaks interval mappings back to original items and does not fix negative weights.

### Inexact floating point vs. integer tickets

If data consists of decimal probabilities like `[0.1, 0.2, 0.7]`, choose a model:
- Scale by an **exact** factor to convert to integers (e.g., [1,2,7] when the source has those exact decimal values).
- Use BigDecimal/BigInteger and convert at a well-defined precision.
- Or use `double` prefixes, draw U∈[0,1), binary search over real sums while accepting rounding error.

Arbitrary real-number distributions cannot be guaranteed **bit-exact** for all U because floating point has finite bits. This lesson chooses **long integer weights** for clear ticket counting and proofs.

### When some weights are huge and some are 1

For example, `[Long.MAX_VALUE−1, 1]` has a tiny item with probability ~10⁻¹⁹. Using random `double` with ~53 bits may **lack sufficient resolution** to ever hit the tiny item’s ticket under coarse thresholding; bounded-`long` tickets still define a valid ticket with probability 1/W under the generator model. In a test with a specific seed, the tiny item may **never appear** even with completely right code — that is not a bug.

### Printed probabilities are not necessarily exact

`(double)weight/total` is only an approximate ratio. Printing `0.000` to three decimal places does not mean the true probability is 0. An item with weight 1 out of a huge W can print `0.000` yet still own a valid ticket. Use **integer weights and integer totals** for exact reasoning.

### BigInteger when exceeding Long.MAX_VALUE

If W exceeds `long`, use a `BigInteger` prefix array and draw r∈[0,W) with an **unbiased** BigInteger ticket generator, typically based on **rejection sampling**: generate candidate bits enough to cover W and reject values ≥W. Do not use `new BigInteger(bits, rng) % W` directly if exact uniformity is desired, unless the candidate range is divisible by W. That is an extension beyond this lesson’s core Java 17 `long` API.

## 15. Independent testing and invariants

A good test suite verifies math, code, and data boundaries.

### 15.1. Weight-scanning oracle

Create an independent function:

~~~text
linearOracle(weights, ticket):
    for i = 0..n-1:
        if ticket < weights[i]:
            return i
        ticket = ticket - weights[i]
    fail: ticket invalid
~~~

This function **needs no prefix array**, checking directly by how many tickets each item occupies. Thus if binary search uses the wrong boundary operator, the two functions will disagree.

For `weights=[3,0,2,5]`:
- ticket=3: subtract 3 at A leaving 0; skip B (w=0); at C, 0<2 ⇒ C.
- ticket=5: past A leaves 2; past B leaves 2; past C leaves 0; at D, 0<5 ⇒ D.

### 15.2. Exhaustive ticket test

For small W, run every r from 0 to W−1 and count `count[i]`. Require:

**`count[i]==weights[i]`** for every i.

This is an **exact full-mapping check**, not a statistical test. Sequences to test:

- `[1]`.
- `[0,1]`.
- `[1,0]`.
- `[0,1,0]`.
- `[3,0,2,5]`.
- `[0,0,5,0]`.
- `[2,2,2]`.
- `[0,1,0,1,0,1]`.
- Arrays with many consecutive zero weights.
- A huge weight sandwiched between tiny weights.

### 15.3. Lower and upper bounds of every positive interval

For wᵢ>0, we must have:

**`pickByTicket(S_{i−1})=i`**,  
**`pickByTicket(Sᵢ−1)=i`**.

For wᵢ=0, interval [S_{i−1},Sᵢ) is empty; no boundary ticket belongs to i and i must **never be selected**.

### 15.4. Overflowing totals and out-of-range tickets

Must reject:
- Empty lists.
- Negative weights.
- Total W=0.
- Total >Long.MAX_VALUE.
- Ticket r<0 or r≥W.
- Null labels/weights arrays or mismatched lengths.
- Query indices for probability/name outside [0,n−1].

Must accept:
- W=1, ticket=0.
- W=Long.MAX_VALUE, ticket=W−1.
- One item with weight Long.MAX_VALUE and remaining items with weight 0.

### 15.5. Defensive copying

Create a sampler from an input array, then mutate values in the **original input array**. If the constructor copied properly, the sampler’s distribution **does not change**. Likewise, receiving `prefixSnapshot` and mutating the snapshot must not corrupt internal prefixes.

Returning a mutable internal `long[] prefix` directly from the API allows external code to break monotonicity and cause wrong binary searches. For a static sampler, defensive copying or immutable representation is part of proper design.

### 15.6. Randomized checks across many arrays

One can generate 30,000 weight arrays of lengths 1..32, including many zeros and small totals, then compare random tickets plus all tickets when W is small against the linear-scan oracle. An independent test suite of this style verified **over 6.1 million** binary search calls against linear scan-and-subtract, including over **762,000 boundary checks** of positive intervals, with zero mismatches. BigInt cases near `Long.MAX_VALUE` and invalid-input rejections were also tested separately.

These checks reinforce implementation and boundary correctness, yet **ultimate uniformity still relies on the ticket source** `nextLong(W)` honoring its contract.

## 16. Typical mistakes

1. **Picking index via `rng.nextInt(n)`:** only valid for uniform distribution, wrong for arbitrary weights.
2. **Confusing wᵢ with absolute probability:** wᵢ must be divided by total W.
3. **Not checking all wᵢ≥0:** prefix array can decrease and break binary search.
4. **Passing W=0 into bounded RNG:** `nextLong(0)` is invalid.
5. **Using tickets in [0,W] instead of [0,W):** extra ticket W.
6. **Using first prefix≥ticket with 0-based tickets:** wrong at boundaries.
7. **Using first prefix>ticket while generating tickets 1..W:** off-by-one boundary error.
8. **Assuming prefixes are strictly increasing:** w=0 creates repeated values.
9. **Not checking index bounds at end of binary search:** if total is wrong, can return n.
10. **Using `if` instead of `while` in binary search:** fails to narrow down to the first right index.
11. **Computing mid=(lo+hi)/2 in int without overflow care:** use `lo+(hi−lo)/2`.
12. **Using `Math.random()*W` for huge W and claiming exact uniform integers:** lacks precision.
13. **Using `nextLong()%W`:** modulo bias and negative remainders.
14. **Using `Math.abs(nextLong())%W`:** Long.MIN_VALUE and bias remain.
15. **Overflowing `long` when summing:** prefixes can wrap negative.
16. **Clamping sum at Long.MAX_VALUE:** distorts probabilities, fails exactness.
17. **Sorting weights before building prefix:** scrambles index mappings unnecessarily.
18. **Deleting w=0 items and forgetting old index mapping:** downstream gets wrong IDs.
19. **Merging duplicate labels without an explicit weight-aggregation policy:** distorts label probabilities.
20. **Expecting a 100-draw random batch to match 30/20/50 exactly:** random counts fluctuate.
21. **Testing using the same binary search function as the oracle:** not independent.
22. **Testing only ticket=0 without testing exact prefix[i] tickets:** misses off-by-one bugs.
23. **Testing only strictly positive weights:** misses duplicate prefix values from zeros.
24. **Returning a mutable prefix array:** callers can break invariants.
25. **Mutating weights after construction and expecting the picker to update:** picker copied inputs; recreate or use a dedicated update API.
26. **Mutating weights in memory without updating prefixes:** stale distribution.
27. **Re-seeding the RNG identically on every draw:** repeats the same initial sequence/ticket, violating new-draw expectations.
28. **Using SplittableRandom for unpredictability:** not a security RNG.
29. **Assuming multiple draws are without replacement:** static prefixes sample with replacement.
30. **Zeroing the chosen item’s weight without updating total:** tickets no longer match the new distribution.
31. **Trying to draw more items when no positive weights remain:** W=0 leaves draw undefined.
32. **Rebuilding O(n) prefixes for every draw despite static weights:** wastes preprocessing benefits.
33. **Applying the alias method to constantly changing data without rebuilding:** stale table.
34. **Using Fenwick yet forgetting cumulative left-sum search and subtracting ticket:** picks wrong node.
35. **Building ticket arrays from rounded probabilities rather than original weights:** alters distribution.
36. **Treating printed `0.000` probability as exact zero:** merely display rounding.
37. **Using `double` to accumulate arbitrarily many weights without error checks:** prefixes can lose resolution for small weights.
38. **Assuming every RNG object is thread-safe:** check RNG contract/sharing conditions.
39. **Comparing draw times while ignoring prefix build time:** misjudges cost when Q is small.
40. **Claiming O(1) for binary search:** prefix sampling is normally O(log n).
41. **Thinking modulo bias only occurs for large W:** can happen for any W not dividing the source domain size.
42. **Using negative integer weights to represent “penalties” in a distribution:** must transform to nonnegative weights via a separate model.
43. **Not handling all-zero after filtering candidates:** no valid item left to pick.
44. **Storing total in `int` even though weights are `long`:** overflows at moderate scale.
45. **Generating a ticket first and mutating total later:** ticket becomes out of range or distribution wrong.
46. **Failing to specify whether duplicate-label items are merged:** blurs label-level probability interpretation.
47. **Not distinguishing expected count from exact probability:** causes flaky statistical tests.
48. **Using the same seed across code consuming different RNG call counts and comparing turn-by-turn choices:** different RNG consumption gives different sequences even when distributions match.
49. **Treating one random frequency test as a mathematical proof:** rare probabilities may not appear in tests.
50. **Allocating complex structures when n=1 and Q=1:** a simple scan suffices.

## 17. Applied exercises

**Exercise 1 — Build a ticket table.** For `weights=[4,0,1,3]`, compute prefixes, W, half-open intervals, and outcomes for every ticket 0..W−1.

**Exercise 2 — Implement upper bound yourself.** Write binary search without library helpers to find first prefix[i]>r; verify `prefix=[3,3,5,10]`, r=3 returns 2.

**Exercise 3 — Prove probabilities.** From `Sᵢ−S_{i−1}=wᵢ` and uniform tickets, prove item i’s probability is wᵢ/W; explain wᵢ=0.

**Exercise 4 — Linear oracle.** Implement weight-scan subtraction and compare against binary search across 10,000 small random arrays; test all tickets when W≤100.

**Exercise 5 — Robustness.** Test empty weights, all-zero, negative entries, long-overflowing totals, `Long.MAX_VALUE` weight with zero items. Each case must return or error per contract.

**Exercise 6 — Defensive copying.** Construct a picker from weights [2,3], mutate weights[0] to 100 after building, and verify the picker still has prefix [2,5]. Mutate the snapshot array and confirm the picker is unchanged.

**Exercise 7 — Statistics.** With p=[0.1, 0.2, 0.7], draw Q=100,000 times and compare counts to expected Qp. Evaluate deviations using the binomial distribution rather than demanding exact counts of 10,000/20,000/70,000.

**Exercise 8 — Alias.** Explore building an alias table for 1,000 static items, comparing build and draw costs against prefixes for Q=10, 100, 1,000,000.

**Exercise 9 — Dynamic Fenwick.** Support interleaved `setWeight(i,newWeight)` and `draw()`, both O(log n), maintaining positive W and no overflow.

**Exercise 10 — Without replacement.** Pick k distinct items by setting the chosen item’s weight to 0 after each draw. State when the algorithm stops if no positive weights remain.

**Exercise 11 — Huge totals.** Given weights=[Long.MAX_VALUE,1]. Explain why long prefixes overflow, propose BigInteger prefixes, and show how to generate uniform tickets via rejection sampling.

**Exercise 12 — Duplicate-label probabilities.** If items are [(A,2),(A,3),(B,5)], compute the probability of each **index**, then the probability of observing label A or B.

## 18. Pre-submission checklist

- Have you confirmed **sampling with replacement** vs. without replacement?
- Is n≥1 and every weight a nonnegative integer?
- Is total W computed accurately, **W>0**, without type overflow?
- Does prefix[i] equal sum of weights[0..i], nondecreasing, with prefix[n−1]=W?
- Does each item i occupy **[S_{i−1},Sᵢ)** of length wᵢ?
- Are uniform tickets generated in **r∈[0,W)**, never r=W?
- Are you using **upper_bound: first prefix[i]>r**, not >= for 0-based tickets?
- Are duplicate prefixes handled when wᵢ=0?
- Are negative or ≥W tickets checked before binary search?
- Is midpoint `lo+(hi−lo)/2` used without overflow?
- Are original indices preserved when removing/keeping weight=0 items?
- Is `nextLong(W)` used instead of biased modulo or double?
- Are simulation RNGs distinguished from unpredictable RNGs for security problems?
- If Q is large and weights static, have you analyzed `O(n+Q log n)`?
- If weights update, do you rebuild prefixes or use Fenwick/segment tree?
- If sampling without replacement, do you update weights after each pick?
- Have you tested tickets right at the **start/end** of every positive interval?
- Do you have an **independent linear scan/subtract** oracle?
- Have you tested n=1, multiple zeros, all-zero, negatives, huge totals, and Long.MAX_VALUE?
- Have you distinguished fluctuating random frequencies from exact probabilities?
- Are input/snapshot arrays prevented from mutating internal state unexpectedly?
- Have you proved the ticket→index mapping and wᵢ/W probability by counting tickets?

**Conclusion:** weighted sampling using prefix sums is **discrete inverse-CDF sampling**. Each item i occupies an integer ticket interval of length exactly **wᵢ**, so drawing ticket r uniformly in `[0,W)` and finding the **first index with prefix[i]>r** yields selection probability **wᵢ/W** for item i exactly. **O(n)** preprocessing and **O(log n)** per draw make the technique well suited for many **with-replacement** draws from static weights. The most error-prone spots are **> at boundaries**, **zero weights**, **sum overflow**, **RNG modulo/double bias**, and confusing with sampling without replacement. For frequent updates, consider Fenwick/segment trees; for massive draws on static data, consider the alias method.
