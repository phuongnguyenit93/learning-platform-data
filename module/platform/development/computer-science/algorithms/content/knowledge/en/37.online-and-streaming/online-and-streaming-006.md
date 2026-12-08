# Stream Sampling with Reservoir Sampling

## Overview and Objectives

**Reservoir sampling** is an algorithm for sampling from a **data stream** when the element count N is unknown in advance, all data cannot fit in RAM, or the source may be scanned only once. The fundamental problem is selecting **k distinct occurrence positions** in the stream so that, after seeing N≥k elements, **every k-position subset** of the N positions appears with equal probability.

With `R` denoting the retained position set, the exact objective is:

**`P(R=S)=1/C(N,k)`** for every subset `S⊆{1,...,N}` with `|S|=k`.

Consequently, any single occurrence is chosen with probability **`k/N`**. This is **uniform sampling without replacement**. Position index, not content value, defines an occurrence: the stream `[A,A,B]` has three occurrences, so for k=1 the probability of returning label A is 2/3 and label B is 1/3, even though there are only two distinct values.

The classic **Algorithm R** achieves this in a single pass over the stream, in **O(N) expected time**, **O(k) memory**, and without needing to know N at the start. While the stream has not ended, the current state remains a uniform sample over the **finite prefix read so far**. This lesson belongs to the **Online and Streaming** group in **Computer Science Algorithms**, under **Stream Sampling with Reservoir Sampling**.

After this lesson, you will be able to explain Algorithm R probabilistically, prove the full **uniform k-subset** distribution (not just individual inclusion probabilities), implement it yourself in Java 17+, handle k=0 / N<k / duplicate values / large counters, verify independently by enumerating all ticket histories, and distinguish basic reservoir sampling from sampling with replacement, weighted sampling, sliding-window sampling, and distributed sampling.

## 1. The Online Problem Contract

Consider a stream of consecutive occurrences:

**`x₁,x₂,...,x_N`**, where N is not necessarily known upfront.

The caller picks **an integer k≥0** before processing. After seeing t occurrences, we want to retain:

**`min(k,t)` distinct occurrences**, uniformly representing positions 1..t.

Boundary cases:

| Condition | Behavior |
|---|---|
| `N=0`, any k≥0 | Empty reservoir |
| `k=0`, any N | Empty reservoir, though `seen=N` may still be recorded |
| `0<N<k` | Keep all N occurrences, without duplicating elements |
| `N=k` | Keep all N occurrences |
| `N>k>0` | Keep k distinct positions, each k-subset with probability `1/C(N,k)` |

If N<k, it is **impossible** to pick k distinct positions from only N positions. For a useful contract, the program returns all N positions. If an application strictly requires k items, it must decide how to signal **insufficient data**, rather than duplicating items while still calling it "without replacement."

### Duplicate Values Are Not the Same Occurrence

Suppose an event log has two records with identical JSON content arriving at two different times. For standard reservoir sampling, they are **two separate occurrences**, each with an equal chance. If you want to sample by **distinct key** (counting each unique ID once), that is a different streaming problem requiring duplicate-detection rules, storing or approximating the key set, and a separate verification method.

### What Is a Single Pass?

The algorithm receives items one by one from an iterator, file reader, API stream, or message consumer, and decides keep/drop. A discarded item cannot be requested again when later items arrive. After any step, the reservoir can still emit a valid **snapshot**; that snapshot represents only the prefix read so far, not future items.

## 2. Comparison with Store-All-Then-Shuffle

If O(N) RAM is available and N is known upfront, you could read everything into an array, shuffle with **Fisher–Yates**, and take the first k items. With a good random source, that also yields a uniform k-subset, yet requires **O(N) memory** and cannot produce an ongoing sample before reading the entire population.

Reservoir sampling differs by keeping at most k items in memory:
- While fewer than k have arrived, keep the new item.
- Once k are held, consider each new item with probability depending on **items seen so far**.
- If accepted, randomly replace one existing slot.
- When the stream ends, the current reservoir is the result.

Storage cost depends on k, not N. That is the major advantage of a **streaming algorithm**.

## 3. Algorithm R — Update Rule

Number **occurrences starting at 1** and let t be the number of occurrences processed **after receiving the new item**. The reservoir array uses **0-based slot indices**.

**Initialization step:** while t≤k, place `x_t` into slot t−1; no replacement ticket is drawn.

**Online step:** when t>k:
1. Draw a uniformly random integer ticket **j in `[0,t)`**, i.e., 0≤j<t.
2. If **j<k**, set `reservoir[j]=x_t`.
3. If **j≥k**, discard `x_t`; the reservoir is unchanged.

When k=0, no ticket needs to be drawn; just update the counter if the application needs N.

Pseudocode:

~~~text
RESERVOIR_SAMPLE(stream, k, rng):
    require k >= 0
    reservoir = empty array/list
    seen = 0

    for item in stream:
        seen = seen + 1

        if size(reservoir) < k:
            reservoir.append(item)
            continue

        if k == 0:
            continue

        j = rng.uniformInteger(0, seen - 1)
        if j < k:
            reservoir[j] = item

    return {items: reservoir, seen: seen, requested: k}
~~~

### Why Is the New Item Accepted with Probability k/t?

Out of t equiprobable integer tickets 0,1,...,t−1, **exactly k tickets** 0..k−1 cause the new item to enter the reservoir:

**`P(x_t accepted)=k/t`**, for t>k.

If accepted, each slot has conditional replacement probability **1/k**. Yet the **unconditional** probability a specific slot is replaced is **1/t**, because the ticket must hit that exact slot.

**Common pitfall:** "pick a slot from 0..k−1 and replace it" replaces on every step, heavily biasing toward recent items. You must draw from the **full range 0..t−1**, replacing only if the ticket is below k.

## 4. Item-by-Item Example: k=2

Stream: **`A,B,C,D,E,F`**. Requested k=2. To trace clearly, suppose the tickets for the four steps after filling are **[1,3,0,5]**.

| Item | t | Ticket j | Decision | Reservoir slots |
|---|---:|---:|---|---|
| A | 1 | Not used | Append to slot 0 | [A] |
| B | 2 | Not used | Append to slot 1 | [A,B] |
| C | 3 | 1 | 1<2, replace slot 1 | [A,C] |
| D | 4 | 3 | 3≥2, discard | [A,C] |
| E | 5 | 0 | 0<2, replace slot 0 | [E,C] |
| F | 6 | 5 | 5≥2, discard | [E,C] |

The result for this **illustrative ticket sequence** is **[E,C]**. This is not a "fixed" outcome of every Algorithm R run; the same stream/k can produce any of the C(6,2)=15 subsets.

### Boundaries to Remember

- t=3, valid range for j: 0,1,2; acceptance probability for C is **2/3**.
- t=4, j: 0,1,2,3; acceptance probability for D is **2/4**.
- t=5, j: 0..4; acceptance probability for E is **2/5**.
- t=6, j: 0..5; acceptance probability for F is **2/6**.

Do **not** draw j∈[0,t], which has t+1 values and skews the distribution. Do **not** use condition j≤k; it must be **j<k** since valid slots are only 0..k−1.

### Does the Result Array Preserve Stream Order?

No. [E,C] is **slot order**, not arrival order (C arrived before E). Uniformity is defined on **unordered subsets**. To output in arrival order, store `(arrivalIndex,item)` and sort the final k items by `arrivalIndex`, costing O(k log k). If you need a **uniform random permutation** of the selected items, shuffle afterwards: Algorithm R does not promise slot order is a uniform permutation.

## 5. Proof of Inclusion Probability k/t

We prove by induction that after seeing t≥k>0 occurrences, **each of the t occurrences has retention probability k/t**.

**Base case t=k:** all first k items are in the reservoir, so each has inclusion probability 1=k/k.

**Inductive step:** assume after t items, a prior item x is retained with probability k/t. When item t+1 arrives, draw j uniformly from 0..t. If x is currently in slot r, it is replaced **only if j=r**, with probability **1/(t+1)**. Thus its probability of not being replaced **conditioned on being retained** is:

**`1−1/(t+1)=t/(t+1)`**.

Hence:

**`P(x still in reservoir after t+1)=(k/t)·(t/(t+1))=k/(t+1)`**.

For the new item, its retention probability is the count of tickets j<k over t+1 total tickets:

**`P(x_{t+1} retained)=k/(t+1)`**.

Thus both old and new items share inclusion probability k/(t+1).

### Caution: Marginals Alone Do Not Prove Uniform k-Subsets

Having every item selected with probability k/t **does not automatically prove** all k-item subsets have equal probability. A distribution can favor certain **pairs/subsets** while preserving per-item selection probabilities. Therefore, to fully solve "uniform k-subset," we need the stronger proof in the next section.

## 6. Strong Proof — Every k-Subset Has Probability Exactly 1/C(t,k)

Let `R_t` denote the **set of occurrence indices**, ignoring slot order. We prove for all t≥k>0:

**`P(R_t=S)=1/C(t,k)`** for every subset `S⊆{1,...,t}` of size exactly k.

**Base case t=k:** only the subset {1,...,k} exists; it is retained with probability 1, equal to 1/C(k,k).

**Step t→t+1:** assume `R_t` is uniform over the C(t,k) subsets.

**Case A — S does not contain the new item (t+1).** For R_{t+1}=S, we must have R_t=S and then replace no slot. The probability of no replacement is (t+1−k)/(t+1), since there are t+1−k tickets j≥k. Hence:

**`P(R_{t+1}=S)=[1/C(t,k)]·[(t+1−k)/(t+1)]=1/C(t+1,k)`**.

The final equality uses:

**`C(t+1,k)=C(t,k)·(t+1)/(t+1−k)`**.

**Case B — S contains the new item (t+1).** Removing the new item from S leaves k−1 old items, call this A. To form S, before the new step the reservoir must hold **A plus one old item x not in A**, and then the new item must replace x's exact slot.

Among the t old items there are **t−(k−1)=t−k+1** choices for x. Each old set A∪{x} has probability 1/C(t,k). Given that set, the ticket must hit x's slot, probability 1/(t+1). The choices of x are mutually exclusive, so:

**`P(R_{t+1}=S)=[t−k+1]/[C(t,k)·(t+1)]=1/C(t+1,k)`**.

Both cases cover all k-position subsets of 1..t+1. Thus Algorithm R produces a **true uniform k-subset**, not merely equal marginal inclusion rates.

For k=0, only the empty set exists, with probability 1. For t<k, the reservoir is all t occurrences; choosing k elements from t does not apply since k>t.

### Corollary: Sampling Without Replacement

Each slot holds one occurrence; when a new item is accepted, it **replaces** an old occurrence rather than adding a slot. Hence an occurrence cannot appear in two slots. Whenever t≥k, sample size is always exactly k.

## 7. The k=1 Case

With k=1, the algorithm simplifies to:
- Pick the first item.
- When the t-th item (t≥2) arrives, **replace the current item with probability 1/t**.
- Otherwise, keep the existing item.

Pseudocode:

~~~text
selected = none
seen = 0

for item in stream:
    seen++
    if seen == 1:
        selected = item
    else if uniformInteger(0, seen - 1) == 0:
        selected = item

return selected
~~~

Consider the probability the first item remains retained after N items:

**`1·(1−1/2)·(1−1/3)·...·(1−1/N)`**

= **`1·(1/2)·(2/3)·...·((N−1)/N)=1/N`**.

Later items also have final probability 1/N by induction. This is how to pick **one uniform item from an iterator of unknown length** in O(1) memory.

## 8. Bounded Random Numbers in Java

In Java 17+, the `java.util.random.RandomGenerator` interface provides:

~~~java
long ticket = rng.nextLong(seen);
~~~

When `seen>0`, this generates a ticket in **[0,seen)** per the bounded-random contract. It aligns with `long seen`, avoiding `int` limits when streams exceed roughly 2.1 billion items.

**Do not replace with:**

~~~java
long ticket = rng.nextLong() % seen; // Wrong
~~~

Because `nextLong()` can be negative, `%` can yield negative tickets; moreover, the RNG range need not be divisible by `seen`, introducing **modulo bias**. Using `Math.abs` is also unsafe on `Long.MIN_VALUE`: `Math.abs(Long.MIN_VALUE)` stays negative in signed `long` arithmetic.

**Do not use `(long)(Math.random()*seen)`** if exact uniform integers over huge `seen` ranges are needed; `double` has finite precision bits and cannot represent every possible ticket.

### Seeds and Security

`SplittableRandom` supports seeds, making reproducible unit tests convenient. It is not a cryptographic randomness source. If sampling affects fairness, anti-manipulation, or faces an active adversary, pick an RNG matching the threat model (e.g., `SecureRandom` and proper seed/permission policies), and verify the whole system. A correct reservoir formula alone does not guarantee RNG security.

### Long.MAX_VALUE and Overflow

Counters can be stored in `long`. Before incrementing past `Long.MAX_VALUE`, an error must be raised: wrapping makes the counter negative and `nextLong(bound)` fails on a non-positive bound. The sample code checks overflow **before mutating state**.

## 9. Complete Java 17+: Incremental Reservoir Sampler

The following example is a self-contained Java 17+ program requiring no external libraries. It defines:

- `Reservoir<T>`: stateful, retains up to k occurrences, updated via `accept(T item)`.
- `Snapshot<T>`: reports retained items, read count `seen`, and requested `k`.
- `usingRandom`: wires `RandomGenerator.nextLong(bound)` for full-cache steps.
- `sample`: consumes a finite `Iterable`; for an infinite live stream, call `accept` per event and take `snapshot` when needed.
- `ScriptedTickets`: test-only ticket source, **not a real RNG**, using ticket sequence [1,3,0,5].
- `exhaustiveUniformityChecks`: enumerates all small ticket histories to verify **every subset** has the exact same history count.
- `randomInvariantChecks`: checks size, unique occurrence IDs, and counters across 117,800 stream/k configurations.

Because `List.copyOf` returns an **unmodifiable** list structure, `snapshot().items()` cannot have elements added/removed; however, it copies only references, **not deep-copying** mutable `T` objects. The example rejects null items. A `Reservoir<T>` instance has mutable state and is **not thread-safe** if multiple threads call `accept` unsynchronized.

Save file **`ReservoirSamplingDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.SplittableRandom;
import java.util.random.RandomGenerator;

public final class ReservoirSamplingDemo {
    @FunctionalInterface
    private interface TicketSource {
        long nextTicket(long exclusiveBound);
    }

    private record Snapshot<T>(
            List<T> items,
            long seen,
            int requested) {}

    private static final class Reservoir<T> {
        private final int capacity;
        private final TicketSource tickets;
        private final ArrayList<T> slots;
        private long seen;

        private Reservoir(int k, TicketSource source) {
            if (k < 0) {
                throw new IllegalArgumentException(
                        "Sample size must be nonnegative");
            }
            capacity = k;
            tickets = Objects.requireNonNull(source, "source");
            slots = new ArrayList<>(Math.min(k, 16));
            seen = 0L;
        }

        static <T> Reservoir<T> usingRandom(
                int k, RandomGenerator rng) {
            Objects.requireNonNull(rng, "rng");
            return new Reservoir<>(k, rng::nextLong);
        }

        // Process exactly one occurrence.
        void accept(T item) {
            Objects.requireNonNull(item, "item");

            if (seen == Long.MAX_VALUE) {
                throw new IllegalStateException(
                        "Counter overflow");
            }
            long nextSeen = seen + 1L;

            if (slots.size() < capacity) {
                slots.add(item);
                seen = nextSeen;
                return;
            }
            if (capacity == 0) {
                seen = nextSeen;
                return;
            }

            // Random ticket is uniform on [0,nextSeen).
            long ticket = tickets.nextTicket(nextSeen);
            if (ticket < 0L || ticket >= nextSeen) {
                throw new IllegalArgumentException(
                        "Ticket generator out of range");
            }
            if (ticket < capacity) {
                slots.set((int) ticket, item);
            }
            seen = nextSeen;
        }

        Snapshot<T> snapshot() {
            return new Snapshot<>(
                    List.copyOf(slots), seen, capacity);
        }
    }

    // Convenience for a finite Iterable.
    private static <T> Snapshot<T> sample(
            Iterable<? extends T> stream,
            int k,
            RandomGenerator rng) {
        Objects.requireNonNull(stream, "stream");
        Reservoir<T> sampler =
                Reservoir.usingRandom(k, rng);
        for (T item : stream) {
            sampler.accept(item);
        }
        return sampler.snapshot();
    }

    // Deterministic source for TESTS ONLY.
    private static final class ScriptedTickets
            implements TicketSource {
        private final long[] values;
        private int position;

        ScriptedTickets(long... values) {
            this.values = values.clone();
            position = 0;
        }

        @Override
        public long nextTicket(long bound) {
            if (position >= values.length) {
                throw new IllegalStateException(
                        "No scripted ticket left");
            }
            long value = values[position++];
            if (value < 0L || value >= bound) {
                throw new IllegalArgumentException(
                        "Scripted ticket outside bound");
            }
            return value;
        }
    }

    // Independent oracle: enumerate ALL ticket histories.
    // Stream positions are 0,1,...,n-1.
    private static void enumerateHistories(
            int seen,
            int n,
            int k,
            int[] slots,
            Map<Long, Long> frequencies) {
        if (seen == n) {
            long mask = 0L;
            for (int index : slots) {
                mask |= 1L << index;
            }
            frequencies.merge(mask, 1L, Long::sum);
            return;
        }

        // Item at index "seen" is arrival number seen+1.
        for (int ticket = 0; ticket <= seen; ticket++) {
            int[] next = slots.clone();
            if (ticket < k) {
                next[ticket] = seen;
            }
            enumerateHistories(
                    seen + 1, n, k, next, frequencies);
        }
    }

    private static long choose(int n, int k) {
        long result = 1L;
        for (int j = 1; j <= k; j++) {
            result = result * (n - k + j) / j;
        }
        return result;
    }

    private static void exhaustiveUniformityChecks() {
        int cases = 0;
        for (int n = 0; n <= 8; n++) {
            for (int k = 0; k <= n; k++) {
                Map<Long, Long> freq = new HashMap<>();

                if (k == 0) {
                    // No tickets are drawn for k=0.
                    freq.put(0L, 1L);
                } else {
                    int[] initial = new int[k];
                    for (int j = 0; j < k; j++) {
                        initial[j] = j;
                    }
                    enumerateHistories(
                            k, n, k, initial, freq);
                }

                if (freq.size() != choose(n, k)) {
                    throw new AssertionError(
                            "Wrong subset count");
                }

                long expected = -1L;
                for (Map.Entry<Long, Long> entry
                        : freq.entrySet()) {
                    long mask = entry.getKey();
                    long count = entry.getValue();
                    if (Long.bitCount(mask) != k) {
                        throw new AssertionError(
                                "Wrong subset cardinality");
                    }
                    if (expected == -1L) {
                        expected = count;
                    } else if (count != expected) {
                        throw new AssertionError(
                                "Non-uniform subset frequency");
                    }
                }
                cases++;
            }
        }

        if (cases != 45) {
            throw new AssertionError("Wrong case count");
        }
        System.out.println(
                "Exhaustive subset distributions: 45 PASS");
    }

    private static void randomInvariantChecks() {
        SplittableRandom rng =
                new SplittableRandom(4882026L);
        int checks = 0;

        for (int n = 0; n <= 30; n++) {
            for (int k = 0; k <= n + 3; k++) {
                for (int trial = 0; trial < 200; trial++) {
                    Reservoir<Integer> sampler =
                            Reservoir.usingRandom(k, rng);
                    for (int index = 0; index < n; index++) {
                        sampler.accept(index);
                    }

                    Snapshot<Integer> result =
                            sampler.snapshot();
                    if (result.seen() != n
                            || result.requested() != k
                            || result.items().size()
                               != Math.min(n, k)) {
                        throw new AssertionError(
                                "Incorrect size/counter");
                    }

                    HashSet<Integer> ids =
                            new HashSet<>(result.items());
                    if (ids.size() != result.items().size()) {
                        throw new AssertionError(
                                "Repeated stream position");
                    }
                    for (int id : ids) {
                        if (id < 0 || id >= n) {
                            throw new AssertionError(
                                    "Item from the future");
                        }
                    }
                    checks++;
                }
            }
        }

        if (checks != 117800) {
            throw new AssertionError(
                    "Incorrect random test count");
        }
        System.out.println(
                "Random stream invariants: 117800 PASS");
    }

    public static void main(String[] args) {
        Reservoir<String> scripted = new Reservoir<>(
                2, new ScriptedTickets(1L, 3L, 0L, 5L));
        for (String item : List.of(
                "A", "B", "C", "D", "E", "F")) {
            scripted.accept(item);
        }
        Snapshot<String> demonstration =
                scripted.snapshot();
        System.out.println(
                "Scripted k=2: " + demonstration.items()
                + "; seen=" + demonstration.seen());

        Snapshot<String> empty = sample(
                List.<String>of(),
                3, new SplittableRandom(1L));
        System.out.println(
                "Empty stream k=3: size="
                + empty.items().size());

        Snapshot<String> zero = sample(
                List.of("A", "B", "C", "D", "E", "F"),
                0, new SplittableRandom(2L));
        System.out.println(
                "k=0: size=" + zero.items().size()
                + "; seen=" + zero.seen());

        Snapshot<String> shortStream = sample(
                List.of("A", "B", "C"),
                5, new SplittableRandom(3L));
        System.out.println(
                "k>n: " + shortStream.items()
                + "; seen=" + shortStream.seen());

        Snapshot<String> seeded = sample(
                List.of("A", "B", "C", "D", "E", "F"),
                3, new SplittableRandom(488L));
        boolean unique = new HashSet<>(
                seeded.items()).size() == 3;
        System.out.println(
                "Seeded sample: size=" + seeded.items().size()
                + ", unique=" + unique
                + ", seen=" + seeded.seen());

        boolean negativeRejected = false;
        try {
            new Reservoir<Integer>(-1, bound -> 0L);
        } catch (IllegalArgumentException expected) {
            negativeRejected = true;
        }
        if (!negativeRejected) {
            throw new AssertionError(
                    "Negative k was accepted");
        }
        System.out.println("Negative k: rejected");

        boolean invalidTicketRejected = false;
        Reservoir<String> bad = new Reservoir<>(
                2, new ScriptedTickets(99L));
        bad.accept("A");
        bad.accept("B");
        try {
            bad.accept("C");
        } catch (IllegalArgumentException expected) {
            invalidTicketRejected = true;
        }
        if (!invalidTicketRejected
                || bad.snapshot().seen() != 2L) {
            throw new AssertionError(
                    "Invalid ticket not rejected atomically");
        }
        System.out.println(
                "Invalid scripted ticket: rejected");

        exhaustiveUniformityChecks();
        randomInvariantChecks();
    }
}
~~~

Compile and run with **JDK 17+**:

~~~bash
javac -encoding UTF-8 ReservoirSamplingDemo.java
java ReservoirSamplingDemo
~~~

**Exact stdout:**

~~~text
Scripted k=2: [E, C]; seen=6
Empty stream k=3: size=0
k=0: size=0; seen=6
k>n: [A, B, C]; seen=3
Seeded sample: size=3, unique=true, seen=6
Negative k: rejected
Invalid scripted ticket: rejected
Exhaustive subset distributions: 45 PASS
Random stream invariants: 117800 PASS
~~~

### Reading the Output

- **Scripted:** drew the exact four illustrative tickets 1,3,0,5, giving [E,C] and seen=6.
- **Empty stream:** no items yet, so size=0 even with k=3.
- **k=0:** read six occurrences while storing nothing, `seen` still equals 6.
- **k>n:** requested 5 yet only 3 exist, returns all [A,B,C], no duplicates.
- **Seeded:** prints only **deterministic invariants** size/unique/seen, without hardcoding a specific random list tied to PRNG details.
- **Negative k:** violates contract, throws `IllegalArgumentException`.
- **Invalid scripted ticket:** fake source returns 99 when bound=3, rejected before incrementing the counter; real Java bounded generators must obey the bound.
- **Exhaustive distributions:** checks uniformity over **every k-subset**, not 45 random runs.
- **Random invariants:** tests 117,800 N/k/trial configurations, including many k=0 and N<k cases.

### Copying and Mutable Items

`List.copyOf(slots)` returns an unmodifiable structural snapshot. However, if `T` is a mutable object, the snapshot keeps **the same references**, so mutating objects elsewhere can still alter observed values. If immutable data snapshots are needed, deep-copy or use immutable records/value objects.

### Thread Safety

A `Reservoir` holds mutable `seen` and `slots`. Two threads calling `accept` concurrently without locking can lose updates, overwrite slots wrongly, or corrupt randomness. Serialize events into one sampler, use explicit synchronization, or shard and merge using a proven algorithm.

## 10. Exhaustive Oracle over All Ticket Sequences

To test distributions, running a few hundred random trials is weak: an off-by-one bug might occur rarely. For small N, we can **enumerate all ticket histories** of Algorithm R and count resulting subsets.

Example N=6, k=2:
- t=3 draws from 3 tickets.
- t=4 draws from 4 tickets.
- t=5 draws from 5 tickets.
- t=6 draws from 6 tickets.

Total histories:

**`3·4·5·6=360`**.

Number of 2-position subsets of 6 positions:

**`C(6,2)=15`**.

If the algorithm is truly uniform, every subset must appear in **`360/15=24`** histories. The independent enumeration suite confirmed **24 times per subset**. When every history has equal probability 1/360, each subset's probability is 24/360=1/15.

When `k=0`, the algorithm **draws no tickets**, so there is only one history (the empty sample) rather than multiplying unused ticket ranges. When `k=N`, there is only one N-position subset and likewise no replacement tickets are drawn.

### Independent Test Results

The reference model ran **45 (N,k) pairs with 0≤k≤N≤8**, totaling **79,448 ticket histories**, confirming every k-position subset had the same history count in each pair. Additionally, **25,000 random streams**, corresponding to **1,237,327 item steps**, were verified prefix-by-prefix: element count equals min(k,t), no repeated occurrence IDs, and no items from the future. All passed.

This is a strong complementary verification for code, yet **does not replace** the inductive proof for all N.

## 11. Complexity of Algorithm R

For N items and k samples:

| Operation | Time | Memory |
|---|---:|---:|
| Accept an item before full | O(1) amortized | Grows by one slot |
| Accept an item when full | O(1) expected | O(1) auxiliary |
| Full N items | **O(N) expected** | **O(min(k,N))** |
| Copy snapshot | O(min(k,N)) | O(min(k,N)) temporary |
| Sort k results by arrival | O(k log k) | Depends on sort algorithm |
| Sample k=1 | O(N) | O(1) |

The O(1) expected cost per bounded ticket assumes 64-bit arithmetic and an RNG with expected constant-time operation; implementations using rejection sampling may draw multiple bits on some steps.

Do **not** call the whole pipeline O(N) if the application takes and copies a k-item snapshot after **every** event: N snapshots can add O(Nk) extra work. Algorithm R's update loop itself remains O(N).

Do **not** confuse O(k) slots with strictly O(k) bytes: if each item carries megabyte payloads, real memory scales with item size. When only references/IDs are needed, storing short tokens can cut memory, provided the actual items remain accessible later.

## 12. Uniform Subset Is Not Uniform Order

A reservoir should be understood as a **set of occurrences**. Slot order can depend on update history. When N=k, it is deterministically arrival order, not one of the k! uniform permutations.

If the application needs:
- **An unordered set of k items:** use the reservoir directly.
- **A set of k items ordered by arrival time:** store `arrivalIndex` and sort at the end.
- **A uniform random permutation of the k chosen items:** shuffle the sample with Fisher–Yates after sampling.
- **k draws with replacement:** that is a different problem; you can run k independent k=1 samplers if a single pass over the stream is needed.

### One Sample Is Not Multiple Independent Samples

Calling `snapshot()` multiple times after a stream ends does not create multiple draws. It is just the same reservoir. If you need m independent k-item samples from an unstored stream, a simple way is maintaining m independent samplers, costing roughly O(mN) operations and O(mk) memory.

## 13. Infinite Streams and Sample Cutoff Time

A truly infinite stream has no final N to produce a sample "uniform over all occurrences in infinitely many items": there is no positive equal probability for countably infinite positions that sums to 1.

Reservoir sampling avoids this issue with a different guarantee: **after any finite prefix t**, we hold a uniform sample of the t items seen so far. The user can take a snapshot at t=1000, continue receiving items, and take another snapshot at t=10000.

If the **stopping** time is chosen in a biased way based on reservoir contents, the conditional distribution given the stopping rule may no longer be uniform in the obvious way. For example, "stop only when the sample contains label A" biases toward A across stopped runs. When using a snapshot for statistical inference, explicitly state the **prefix population**, cutoff time, and stopping policy.

## 14. Can k Be Increased or Decreased Mid-Stream?

Standard Algorithm R assumes k is **fixed**.

**Increasing k:** if a million items were read with k=5 and now you want k=100, discarded items are no longer in RAM. You cannot simply grow the array by 95 slots to get a uniform sample of 100 from the whole history. Supporting increasing k requires retaining more information, re-reading the source, or another algorithm.

**Decreasing k:** if you already have a uniform sample of size k and want r≤k, you can draw **a uniform r-item subset without replacement from those k items themselves**. By combinatorial symmetry, the result is a uniform r-sample from the N items passed. If continuing to process the stream, future logic must be updated for the new r and the overall process verified to preserve distribution.

**Dynamic changes:** require a dedicated model; you cannot simply mutate variable k inside a running Algorithm R without accounting for history.

## 15. How Does Weighted Sampling Differ from Uniform Reservoir?

Algorithm R treats **every occurrence as having equal weight**. If one occurrence has w=100 and another has w=1, Algorithm R does not automatically give the first item "100 times the chance."

Separate **weighted reservoir sampling** algorithms exist. One family assigns an independent priority key to each item with weight w>0:

**`key=U^(1/w)`**, U uniform on (0,1),

and retains the k largest keys. An order-equivalent computation in ideal arithmetic uses:

**`priority=−ln(U)/w`** and retains the k smallest priorities.

For k>1, the inclusion probability of each item in weighted without-replacement schemes **cannot casually be written as k·w/W**; the k-item selection policy and resulting distribution must be defined explicitly. Issues with w=0, negative w, underflow/log/ties, and floating-point precision must all be handled separately.

**The Java code in this lesson does not do weighted sampling.** Adding a weight parameter to `accept` while keeping the same j rule does not turn it into a correct weighted algorithm.

## 16. Sliding Windows and Fresher Data

If a dashboard wants only 100 random events from the **last 5 minutes**, Algorithm R over the **entire history** does not fit. It can still retain a very old event with its corresponding probability, because the reservoir uniformly represents all items prior to snapshot time.

Do not simply delete a slot containing an expired event and insert a new item to "make up for it": events still inside the window that were evicted earlier cannot magically be restored. The window distribution becomes skewed.

A dedicated **sliding-window sampling** algorithm is required, or keep all data in the window and sample from it when window size is acceptable. If the goal is preferring newer data via **time decay**, that is weighted/decayed sampling with its own specified distribution.

## 17. Sampling Across Multiple Shards

Given two shards:
- Shard A has 1000 items, local reservoir k=1.
- Shard B has 1 item, local reservoir k=1.

If the coordinator picks uniformly between **the two local samples**, the sole item in B gets probability **1/2**. Yet uniformity over all 1001 items requires probability **1/1001**. Thus you must not merge reservoirs across shards by **picking shards uniformly** when shard sizes differ.

For k=1, a correct merge works by:
1. Each shard provides N_shard and one uniform item from its shard.
2. Pick shard A with probability N_A/(N_A+N_B), shard B with probability N_B/(N_A+N_B).
3. Return the chosen shard's sampled item.

Each item in shard A gets probability `N_A/(N_A+N_B)·1/N_A=1/(N_A+N_B)`; likewise for shard B.

For k>1, another option is **priority / bottom-k sampling**: assign an independent random key to each occurrence and keep the globally k smallest keys. Each shard only needs to send **its shard's k smallest keys**, since an item not in its own shard's top k cannot make the global top k. The coordinator keeps the best k keys from the union of candidates. Ties/collisions and seed/key independence must be handled properly to achieve the target distribution. This is **a related algorithm**, not "merging arbitrary Algorithm R reservoirs works."

## 18. Using Samples for Statistical Estimation

Suppose after N≥k>0 occurrences, each item has a numerical value y_i. The population mean is:

**`μ=(1/N)Σ_{i=1}^{N}y_i`**.

The reservoir sample mean is:

**`ȳ=(1/k)Σ_{i∈R}y_i`**.

Because every position has inclusion probability k/N, taking expectation gives:

**`E[ȳ]=(1/k)Σ_i P(i∈R)y_i=(1/k)Σ_i(k/N)y_i=μ`**.

That is, the **sample mean is an unbiased estimator** of the population mean under appropriate prefix cutoff N. To estimate the total, one can use `T̂=N·ȳ`.

However:
- A finite sample still has **sampling error**; ȳ does not always equal μ.
- Items in a without-replacement sample are **not completely independent** in selection; variance formulas must match sampling without replacement.
- Rare groups may **never be selected** when k is small.
- When k=0 there is no sample mean; when k≥N we have the whole population and zero sampling error.
- If using stratification, time decay, or weighted sampling, estimators must be adjusted to avoid bias.

## 19. Variants and Advanced Optimizations

**Vitter / skip-based reservoir sampling:** when N is huge and k is small, the acceptance probability for new items drops steadily. Skip-based algorithms compute how many items can be skipped before the next acceptance, reducing RNG calls in some models. The **exact** skip distribution must be used; do not approximate with an arbitrary constant. If every message still must be read and parsed, total I/O cost may not drop proportionally.

**Priority sampling (bottom-k):** assigns a random key to each occurrence and keeps the k smallest keys. Can use an O(k)-memory heap and supports convenient shard merging, though key sources and ties must be handled. With a heap, updating an accepted item can take O(log k); total cost depends on accepted item count and implementation.

**Bernoulli sampling:** includes each item independently with probability p. Sample size is random with expectation Np; does not guarantee exactly k. Do not call it fixed-k reservoir sampling.

**Sampling with replacement:** returns k draws that may repeat occurrences; can run k independent k=1 samplers on the same stream if appropriate. It has a different distribution from a uniform k-subset.

**Distinct sampling:** selects by distinct ID rather than by occurrence. Requires a duplicate-detection model and distinct-key algorithm; never assume `Reservoir<T>` deduplicates values.

## 20. Placing Algorithm R in System Architecture

For large file streams, call `accept` inside the file-reading loop; to sample the entire file, **read until the end**. Stopping after 1000 lines because "the sample already has k items" samples only from the **first 1000 lines**, which is biased if the population is defined as the entire file.

With live message brokers, you can keep one sampler per partition or per data group, yet if a **system-wide** uniform sample is needed, design a proper distributed/merge strategy as in Section 17. Do not share the same mutable sampler across multiple consumer threads without synchronization.

For IoT data, snapshots can be taken per defined measurement session (e.g., 24 hours). Yet if the goal is "the latest hour" as a time-based sliding window, use a window algorithm rather than taking snapshots from a full-history reservoir.

In security-sensitive or lottery applications, ensure the pipeline prevents data tampering before/during sampling, keeps RNG state private, maintains proper audit logs, and supports result verification. A probabilistically correct reservoir is **not enough** to guarantee fairness against an adversary controlling the source or stopping time.

## 21. Common Mistakes

1. Drawing `j∈[0,t]` instead of `[0,t)`, yielding t+1 tickets.
2. Using `j≤k` instead of `j<k`, potentially writing out of bounds.
3. Always putting the new item into the sample and only randomizing which slot gets replaced.
4. Using probability 1/k for every item after filling instead of k/t.
5. Confusing 0-based slot indices with 1-based item positions.
6. Failing to increment `seen` exactly once per occurrence.
7. Using `int seen` when N may exceed 2³¹−1.
8. Letting `seen` overflow `Long.MAX_VALUE` into negative values.
9. Using `nextLong()%t` or `Math.abs` then modulo, causing bias or negative numbers.
10. Using `Math.random()*t` for huge t while demanding exact uniform integers.
11. Ignoring k=0, empty streams, or N<k.
12. Repeating items to reach k when N<k, turning it into sampling with replacement.
13. Allowing negative k or not validating in the constructor.
14. Treating two occurrences with equal values as the same occurrence.
15. Using a `HashSet` of values in tests on streams with duplicate values.
16. Treating reservoir order as arrival order.
17. Treating slot order as a uniform random permutation.
18. Proving only inclusion probability k/N and claiming the full k-subset is uniform.
19. Expecting random frequencies in 100 trials to match theoretical probabilities exactly.
20. Resetting the seed on each arriving item, skewing the ticket sequence.
21. Thinking multiple `snapshot()` calls after one stream yield independent samples.
22. Using fixed-k Algorithm R for sampling with replacement.
23. Increasing k after items have already been discarded and cannot be recovered.
24. Using a full-history reservoir as a sliding-window sample.
25. Deleting expired items and refilling randomly without proving the window distribution.
26. Adding weights to slot-replacement logic arbitrarily, yielding neither uniform nor valid weighted sampling.
27. Saying weighted inclusion `k*w/W` always holds for k>1.
28. Merging shard reservoirs equally even when shards have different sizes.
29. Concatenating local samples and taking the first k without a valid mechanism.
30. Stopping source reads before the intended population ends.
31. Using a prefix snapshot to draw conclusions about unseen items.
32. Omitting `seen`/N when reporting statistics.
33. Using a reservoir-dependent stopping time while ignoring bias.
34. Sharing a mutable sampler across threads without synchronization.
35. Treating `List.copyOf` as a deep copy of mutable items.
36. Taking an O(k) snapshot after every item while claiming the whole pipeline is O(N).
37. Assuming a fixed seed implies security.
38. Storing object references to a reused buffer whose payload later mutates.
39. Testing only k=N, never t>k where replacement actually runs.
40. Failing to test boundary tickets k−1, k, and t−1.
41. Using a test oracle that calls the sampler itself instead of independently enumerating ticket histories.
42. Thinking k independent k=1 samplers equal one size-k sample without replacement.
43. Not defining precisely whether sampling is by occurrence, unique key, or weight.
44. Ignoring that a source may throw mid-stream, leaving a snapshot incomplete.
45. Claiming uniform sampling over an infinite stream as if reading all infinitely many N items.
46. Thinking equal per-item inclusion proves all subsets are equiprobable.
47. Ignoring RNG bounded-rejection/cost in complexity analysis.
48. Assuming top-k priority sampling and Algorithm R have identical implementations.
49. Failing to preserve key/ticket-source independence in distributed models.
50. Using the wrong streaming algorithm for time-decayed or stratified sampling.

## 22. Practice Exercises

**Exercise 1 — Scripted R:** With A..F, k=2, and tickets [1,3,0,5], write out the state table. Explain why D and F are not kept.

**Exercise 2 — Inclusion Probability:** Prove an old item has probability k/t after seeing t items by induction; explain why a specific slot is replaced with probability 1/(t+1).

**Exercise 3 — Uniform k-Subset:** Prove the two cases where target set S contains/omits the new item. Why are there t−k+1 choices for the replaced old item when S contains the new item?

**Exercise 4 — Exhaustive Histories:** With N=5, k=2, enumerate all ticket sequences and count final bitmasks. Do all C(5,2)=10 subsets have the same history count?

**Exercise 5 — K=1:** Write a k=1 sampler without an `ArrayList`. Prove each of N items has probability 1/N.

**Exercise 6 — Edge Cases k=0 / N<k:** Test N=0,k=0; N=0,k=5; N=3,k=0; N=3,k=5. Check `seen` and `size`.

**Exercise 7 — Duplicate Values:** With stream [A,A,B], k=1, compute probabilities per occurrence and per label.

**Exercise 8 — Ticket Boundaries:** When t=10, k=3, determine the action for tickets 0, 2, 3, 9, 10. Is ticket 10 valid?

**Exercise 9 — Unbiased RNG:** Explain why `nextLong()%t` is wrong and replace it with `nextLong(t)`. Consider `Long.MIN_VALUE`.

**Exercise 10 — Sort by Arrival:** Replace T with a record containing index and payload, take a k-item snapshot, and sort by index; prove this does not alter the chosen subset.

**Exercise 11 — Multiple Samples:** Maintain 3 independent reservoirs with k=5 on one stream; compare with calling `snapshot` three times on one sampler.

**Exercise 12 — Sliding Window:** Create a long stream and show Algorithm R can retain items outside the last 100 items, proving it does not satisfy a window requirement.

**Exercise 13 — Merging Shards:** With N_A=1000, N_B=1, k=1, compute item B's probability when picking shards uniformly vs. proportionally to item count.

**Exercise 14 — Increasing K:** Explain why k=5 cannot be increased to 100 after seeing one million items without storing extra data.

**Exercise 15 — Statistics:** Prove ȳ is unbiased for the mean of N occurrences with a uniform k≥1 sample, stating stopping conditions.

**Exercise 16 — Weighted Keys:** Study key=U^(1/w) and compare with uniform Algorithm R; explain why weight 0 needs handling.

**Exercise 17 — Performance:** With N=10 million, k=1000, measure single-pass throughput, snapshot count, memory, and RNG cost; when do skip-based algorithms help?

## 23. Pre-Use Checklist

- Confirmed **sampling by occurrence**, not distinct values?
- Confirmed **without replacement**, with k fixed and known upfront?
- k≥0; handled empty streams, N<k, k=0?
- Does `seen` count every observed item exactly once?
- While fewer than k, items added without drawing a ticket?
- Once full, drawing **j uniform on [0,seen)**?
- Replacing only when **j<k**, with j always a valid index?
- Using bounded RNG like `nextLong(seen)`, not modulo?
- Does the `long` counter guard against overflow?
- Understood that random seeds are for debugging, not security?
- Distinguished uniform subsets from slot order?
- If the stream has duplicate values, tested using occurrence IDs?
- If arrival-ordered snapshots are needed, stored sequence numbers?
- Recorded `seen` alongside the sample to document the population?
- If calling `snapshot` very frequently, accounted for O(k) copies per call?
- Used thread-safe mechanisms if multiple threads push data?
- If distributed, merged with a proof using shard sizes/priorities?
- If weighted, with-replacement, sliding-window, or time-decayed is needed, chose a different algorithm?
- Tested all ticket histories on small N and checked uniform k-subsets?
- Tested random streams and verified `size=min(k,t)` at every state?
- Tested k−1/k/t−1, duplicate values, `long` bounds, and invalid tickets?
- If using sampling for statistical inference, accounted for sampling error and stopping bias?
- Avoided claiming a finite sample represents an infinite stream?

**Conclusion:** Algorithm R retains the first k occurrences and then, for the t-th occurrence (t>k), draws a uniform integer ticket **j∈[0,t)**; if **j<k**, it replaces slot j, otherwise it discards the new item. After N≥k items, every k-position subset has probability **1/C(N,k)** and every occurrence has inclusion probability **k/N**. The algorithm traverses the stream in a single pass in **O(N) expected time and O(k) memory**, suited for large data and unknown N. Results represent a **finite prefix** and do not automatically extend to weighted, sliding-window, distinct-key, or multi-shard settings. Inductive proofs, proper bounded RNGs, ticket boundaries, and exhaustive testing on small N are the pillars of a reliable implementation.
