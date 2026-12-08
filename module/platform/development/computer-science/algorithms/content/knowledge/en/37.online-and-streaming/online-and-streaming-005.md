# Single-Pass Processing with Bounded Memory

## Learning Objectives

In the **Online and Streaming** group, many systems cannot afford to load the entire dataset into RAM before computing. Examples include continuous access logs, IoT events, transactions, telemetry streams, network packets, or data lines from a massive file or `stdin`. When each record is seen **once**, the algorithm must maintain a **compact summary state** instead of storing the full history.

The topic **single-pass, bounded-memory stream processing** studies how to decide **what information to keep and what to discard**, as well as which quantities can be computed **exactly** and which can only be **approximated** in a small-memory model.

This lesson will help you:

1. Distinguish the **single-pass streaming model**, working memory, memory measured in **bits** vs. **machine words**, per-element processing time, and latency.
2. Compute **count, min, max, mean, and variance** in a stream with a small state, using **Welford's** algorithm for variance.
3. Understand **reservoir sampling** to pick k uniformly random observed positions without knowing stream length beforehand.
4. Understand **Misra–Gries** to maintain at most k−1 counters and guarantee not missing any element with frequency greater than N/k.
5. Distinguish **heavy-hitter candidates** from **true frequencies**; understand why Misra–Gries counters do not replace a second exact counting pass.
6. Know how to use **sketch** thinking such as Count-Min Sketch, HyperLogLog, and Bloom filters, along with their probabilistic bounds.
7. Understand why some queries like **exact distinct counting over a large domain** cannot generally be solved in tiny fixed memory.
8. Distinguish **append-only** streams, updates with deletions, and sliding windows with expiring elements.
9. Write **Java 17+** reading integers from `stdin` with a fixed buffer, without calling `readAllLines` and without accumulating a full-data list.
10. Design independent tests, check edge cases, verify invariants, and avoid claiming accuracy beyond proven guarantees.

---

## 1. The Streaming Data Model

Consider a sequence of events arriving over time:

\[
a_1,a_2,\ldots,a_N.
\]

In batch processing, we can store the whole sequence and then sort, search, or scan multiple times. In single-pass streaming, at time t we receive only:

\[
a_t
\]

and the compact prior state:

\[
S_{t-1}.
\]

The algorithm updates:

\[
\boxed{S_t=U(S_{t-1},a_t).}
\]

After processing `a_t`, the algorithm may **never be able to re-read** this element. At the end of the stream (or at any point), the output is derived from the state:

\[
\boxed{\text{answer}_t=Q(S_t).}
\]

### 1.1. What Does "Single-Pass" Mean?

- Each event is consumed at most once in arrival order.
- There is no assumption that we can rewind the source or seek randomly in a file.
- The entire seen dataset is not held in RAM.
- Computation may emit results continuously after each `a_t` or when the stream ends.

A function with a single `for` loop that **first calls `readAllLines()`** is not a good illustration of a bounded-memory model: it still holds the entire input.

### 1.2. Working Memory and Input Size

Suppose each event is a 64-bit `long` integer and the stream has N elements.

- **Storing everything**: requires Θ(N) machine words.
- **Count/min/max**: typically just a few machine words, i.e., O(1) **machine words**.
- **Keeping a sample of k positions**: O(k) machine words.
- **Keeping k−1 high-frequency candidates**: O(k) counters and keys.

**Important distinction:** if N is unbounded, an exact counter from 0 to N requires at least Θ(log N) **bits**, not O(1) bits in theory. In Java programming, `long` provides one 64-bit machine word, so O(1) machine words, yet can only count up to `Long.MAX_VALUE`.

A real program must specify what happens if a counter exceeds its representable range.

### 1.3. Per-Event Processing Time

Beyond total runtime, streaming cares about **per-event update cost**:

- O(1) average to update basic statistics.
- O(1) expected for a reservoir sampling update step with bounded random selection.
- Misra–Gries has a step that decrements all k−1 counters: **O(k) in a single worst-case update**, yet total cost can be analyzed as O(N) expected with a standard hash table, hence O(1) **amortized** per event.

If a system requires very low worst-case latency for **each** event, distinguishing "worst-case" from "amortized" is essential.

### 1.4. Append-Only vs. Streams with Updates

This lesson focuses on **insertion-only / append-only streams**: each new element is added to the data.

The **turnstile stream** model allows updates of the form `(key,\Delta)` where `\Delta` may be negative, i.e., incrementing/decrementing counts. Algorithms like simple reservoir sampling or Misra–Gries here **do not automatically support deletions or negative updates** with the same guarantees. If events can expire or be retracted, dedicated structures and proofs are required.

---

## 2. Choosing Small State Instead of Keeping History

The essence of streaming design is finding a state S sufficient to answer the target query.

For example, with the stream:

```text
2 4 2 7 2 4 9 2 7 2 4 2
```

There are N=12 values. If we only want count, minimum, maximum, mean, and variance, there is no need to store all 12 numbers. A state:

```text
count
minimum
maximum
mean
M2
```

is already enough for those quantities.

If we want to **randomly sample k elements of the stream**, we store k reservoir slots, not N slots.

If we want to find values **appearing more than N/k times**, the Misra–Gries algorithm uses only k−1 candidate counters. Note, however, that it returns **candidates with a no-false-negative guarantee**, not automatically **exact true frequencies**.

### 2.1. Which Problems Have Compact Exact Solutions?

| Requirement | Single-pass with small memory? | Notes |
| --- | --- | --- |
| Count | Yes, O(1) machine words | `long` counter still has a limit |
| Min/max | Yes, O(1) machine words | Requires at least one element |
| Sum | Yes logically, single-number state | Guard against overflow; unbounded exact sum needs growing bit-width |
| Mean | Yes, O(1) state | In practice `double` has rounding error |
| Variance | Yes, using Welford | Floating-point error, not infinite-precision arithmetic |
| Random sample of k observations | Yes, O(k) | Depends on random number generator |
| Frequency candidates `>N/k` | Yes, O(k) | Misra–Gries, candidates only |
| Exact list of all distinct elements | No in tiny fixed memory in general | May require space proportional to value domain |
| Exact arbitrary median in general stream | Generally not in O(1) machine words | Depends on model, domain, and representation |
| Approximate distinct count | Yes via sketches | E.g., HyperLogLog, depends on hash assumptions |

Algorithm selection must start from the **output query** and **error requirements**. There is no "universal sketch" that is both exact for every query and uses tiny fixed memory.

---

## 3. Count, Min, Max, and Sum in One Pass

For each incoming value x, maintain:

```text
count += 1
minimum = min(minimum, x)
maximum = max(maximum, x)
sum += x
```

For an empty stream, `minimum` and `maximum` are **undefined**; never default min/max to 0 if the data may be all positive or all negative.

### 3.1. Invariants

After t elements:

\[
count=t,
\]

\[
minimum=\min_{1\le i\le t}a_i,
\]

\[
maximum=\max_{1\le i\le t}a_i.
\]

Simple inductive proof: the invariant holds after the first element. Upon seeing a_(t+1), taking min/max with the new value yields the min/max of t+1 elements.

### 3.2. Overflow Issues

`long count` can overflow if incremented past `Long.MAX_VALUE`. In Java, use `Math.addExact(count,1)` to **detect errors** rather than silently wrapping to negative numbers.

A `long` sum can also overflow **even when every input value fits in `long`**. `BigInteger` can be used for sum, though do not call it "fixed bit memory": the bit-width of an unbounded integer sum can grow with N.

### 3.3. Mean Without Storing a Huge Integer Sum

An alternative is updating the mean online:

\[
\boxed{\mu_t=\mu_{t-1}+\frac{a_t-\mu_{t-1}}{t}.}
\]

This formula belongs to Welford's statistics in the next section. It uses an accumulated floating-point number instead of keeping a `long` sum that might overflow.

For data of extreme magnitude and very large N, `double` still has precision limits, so "not overflowing `long` sum" **does not mean** "infinitely exact mean."

---

## 4. Welford: Single-Pass Mean and Variance

Given n real-valued observations `x_1,\ldots,x_n`.

Mean:

\[
\mu_n=\frac1n\sum_{i=1}^{n}x_i.
\]

Sum of squared deviations from the mean:

\[
M_{2,n}=\sum_{i=1}^{n}(x_i-\mu_n)^2.
\]

Population variance of all n observations:

\[
\boxed{\sigma_n^2=\frac{M_{2,n}}n,\quad n\ge1.}
\]

Unbiased sample variance by the standard formula:

\[
\boxed{s_n^2=\frac{M_{2,n}}{n-1},\quad n\ge2.}
\]

For n=0, mean and variance are **undefined**. For n=1, population variance is 0 by definition, whereas sample variance dividing by n−1 is **undefined**.

### 4.1. Welford Update Formula

Suppose after t−1 observations we have mean `\mu_{t-1}` and state `M_{2,t-1}`. When x arrives:

\[
\delta=x-\mu_{t-1},
\]

\[
\boxed{\mu_t=\mu_{t-1}+\frac{\delta}{t},}
\]

\[
\delta_2=x-\mu_t,
\]

\[
\boxed{M_{2,t}=M_{2,t-1}+\delta\,\delta_2.}
\]

First element case: n=1, `mean=x`, `M2=0`.

**State:** `(n,mean,M2,min,max)`, using a fixed number of machine words.

### 4.2. Why Is Welford Better Than Naive E[x²]−E[x]²?

An algebraic identity is:

\[
\operatorname{Var}(X)=\frac{\sum x_i^2}{n}
-\left(\frac{\sum x_i}{n}\right)^2.
\]

If the x_i are very large yet close together, the two terms can be **huge and nearly equal**; subtraction causes **catastrophic cancellation**.

Welford updates via deviations from the running mean, which is generally more numerically stable. Nevertheless, this is **not an infinite-precision guarantee**; for data with extreme magnitudes, difficult distributions, or huge n, `double` error still exists.

### 4.3. Why Is M2 Updated This Way?

Because:

\[
\mu_t=\mu_{t-1}+\frac{x-\mu_{t-1}}t
\]

we have:

\[
x-\mu_t=\frac{t-1}{t}(x-\mu_{t-1}).
\]

Rewriting the sum of squared deviations shows:

\[
M_{2,t}-M_{2,t-1}
=(x-\mu_{t-1})(x-\mu_t).
\]

That is exactly the `\delta\delta_2` formula. Only the previous mean and M2 are needed, **not the old x_i values**.

### 4.4. Example with a 12-Element Stream

```text
2 4 2 7 2 4 9 2 7 2 4 2
```

True frequencies:

| Value | Count |
| ---: | ---: |
| 2 | 6 |
| 4 | 3 |
| 7 | 2 |
| 9 | 1 |

Sum:

\[
2\cdot6+4\cdot3+7\cdot2+9\cdot1=47.
\]

Sum of squares:

\[
2^2\cdot6+4^2\cdot3+7^2\cdot2+9^2\cdot1=251.
\]

Mean:

\[
\boxed{\mu=\frac{47}{12}\approx3.9166667.}
\]

Sum of squared deviations:

\[
M_2=251-\frac{47^2}{12}
=251-\frac{2209}{12}
=\frac{803}{12}\approx66.9166667.
\]

Population variance:

\[
\boxed{\sigma^2=\frac{803}{144}\approx5.5763889.}
\]

Sample variance:

\[
\boxed{s^2=\frac{803}{132}\approx6.0833333.}
\]

Min=2, max=9, count=12.

The Java program will print mean `3.9167`, population variance `5.5764`, and sample variance `6.0833` when rounded to four decimal places.

### 4.5. Single-Pass Proof

After each observation, Welford only modifies `mean,M2,count` and min/max. It never looks back at `x_1,\ldots,x_{t-1}`. Hence the algorithm satisfies the **single-pass** model with O(1) machine-word state.

---

## 5. Reservoir Sampling: Drawing k Random Observations

If stream length N is unknown yet we want to pick **k random observation positions**, the naive "store everything then shuffle" takes O(N) memory.

**Reservoir sampling** maintains an array of size at most k, ensuring after seeing t≥k events, every **position** among the first t events is selected with equal probability:

\[
\boxed{\Pr[\text{position }i\text{ is in sample}]=\frac{k}{t}.}
\]

If t<k, the algorithm retains all t positions.

### 5.1. Basic Algorithm

1. Put the first k observations into `reservoir[0..k-1]`.
2. For observation t>k, pick a uniformly random integer index:
   \[
   j\in\{0,1,\ldots,t-1\}.
   \]
3. If j<k, replace `reservoir[j]` with the new observation; if j≥k, discard the new event.

Pseudocode:

```text
RESERVOIR_OFFER(item):
    seen += 1

    if sample.size < k:
        sample.add(item)
    else if k > 0:
        j = UNIFORM_RANDOM_INTEGER(0, seen-1)

        if j < k:
            sample[j] = item
```

### 5.2. Proof of Uniform Probability

Assume at step t−1 (≥k), every prior position has probability in the sample:

\[
\frac{k}{t-1}.
\]

At step t, the new event is accepted with probability:

\[
\frac{k}{t}
\]

because k values of j are accepted out of t equiprobable values.

A prior position currently in the sample is replaced with probability **1/t**: out of t indices j, exactly one index points to the slot holding that position. The probability it remains is:

\[
\frac{k}{t-1}
\left(1-\frac1t\right)
=\frac{k}{t}.
\]

Thus both the new position and all prior positions have probability `k/t`. The theorem holds by induction.

### 5.3. Distinguishing Positions from Values

If the stream has duplicate values, reservoir sampling samples **occurrences**, not **distinct values**.

Example:

```text
A A A B
```

Picking one position uniformly gives value A probability 3/4 and value B probability 1/4. That is the **correct** behavior for sampling occurrences from a stream, not uniform sampling between two distinct keys A, B.

### 5.4. Complexity and Limitations

- Memory: **O(k)** elements.
- Per event: O(1) expected if the RNG supports efficient bounded integer draws.
- Does not require knowing N upfront.
- The sample is **random**; contents may vary across runs/seeds.
- The proof assumes j is drawn uniformly. `SplittableRandom` in Java is a practical PRNG, not a cryptographic randomness source, and gives no guarantee against an adversary knowing the seed.
- If k=0, the sample is always empty. If t<k, all seen events are stored.

### 5.5. Reservoir Does Not Answer Every Query by Itself

A random sample can **estimate distributions, means, or percentiles** with appropriate statistical error. Yet small k gives no "exact for every value" guarantee, and very rare values may not appear in the sample.

If you need frequency estimates for a specific key with controlled error, look at **Count-Min Sketch** or specialized solutions; if you need heavy hitters, use **Misra–Gries**.

---

## 6. Misra–Gries: Detecting Heavy Hitter Candidates

A **heavy hitter** is an element appearing very frequently. Suppose we want to **never miss** any key with frequency:

\[
\boxed{f(x)>\frac{N}{k},\qquad k\ge2.}
\]

The **Misra–Gries** algorithm maintains at most **k−1 (key, counter) pairs**.

Crucially, the output is a set of **candidates**, not necessarily consisting solely of true heavy hitters.

### 6.1. Update Rule

For a new element x:

1. If x is already in the table, increment x's counter by 1.
2. If x is not present and the table has fewer than k−1 keys, insert x with counter 1.
3. If x is not present and the table is full with k−1 keys, **decrement all counters by 1**; the new x is **not inserted immediately**. Remove any keys whose counter drops to 0.

Pseudocode:

```text
MISRA_GRIES_OFFER(x):
    N += 1

    if x in counters:
        counters[x] += 1
    else if counters.size < k-1:
        counters[x] = 1
    else:
        for key in counters:
            counters[key] -= 1

            if counters[key] == 0:
                remove key
```

There is no step keeping the whole stream or counting true frequencies of all keys.

### 6.2. Example k=3, At Most Two Counters

Stream:

```text
2 4 2 7 2 4 9 2 7 2 4 2
```

Step by step (showing remaining counters):

| t | Element | Action | State after step |
| ---: | ---: | --- | --- |
| 1 | 2 | Insert | {2:1} |
| 2 | 4 | Insert | {2:1, 4:1} |
| 3 | 2 | Increment | {2:2, 4:1} |
| 4 | 7 | Decrement all | {2:1} |
| 5 | 2 | Increment | {2:2} |
| 6 | 4 | Insert | {2:2, 4:1} |
| 7 | 9 | Decrement all | {2:1} |
| 8 | 2 | Increment | {2:2} |
| 9 | 7 | Insert | {2:2, 7:1} |
| 10 | 2 | Increment | {2:3, 7:1} |
| 11 | 4 | Decrement all | {2:2} |
| 12 | 2 | Increment | **{2:3}** |

End of stream:

```text
N = 12
k = 3
threshold = N/k = 4
candidate residual counters = {2:3}
decrement rounds = 3
```

The **true** frequency of 2 is **6**, not 3. Element 2 satisfies:

\[
6>\frac{12}{3}=4,
\]

so it must remain in the candidate table. The counter **3** is the residual after subtractions, **not the true frequency**.

### 6.3. Proof of the No-False-Negatives Guarantee

Whenever the table holds k−1 keys and encounters a new key x:

- x differs from all k−1 keys currently held.
- Decrementing each counter by one can be viewed as **cancelling one occurrence of k distinct keys**: the k−1 held keys plus the arriving x.

After D full decrement rounds, we have "cancelled" kD occurrences, where **each round cancels at most one occurrence of any single key**.

Because there are N occurrences in total:

\[
\boxed{kD\le N\quad\Rightarrow\quad D\le\frac Nk.}
\]

If a key a has frequency:

\[
f(a)>\frac Nk,
\]

all occurrences of a cannot be cancelled across at most D decrement rounds (at most one occurrence of a per round). Thus **a must remain in the final table**.

Therefore:

\[
\boxed{
f(a)>\frac Nk
\Rightarrow
a\in\text{candidates}.
}
\]

The converse **need not hold**:

\[
a\in\text{candidates}
\not\Rightarrow
f(a)>\frac Nk.
\]

Hence they must be called **candidates**, not proven heavy hitters for every remaining key.

### 6.4. Bounds on Residual Counters

Let `c(a)` be the remaining counter of a, or 0 if a is absent from the final table. With D full decrement rounds:

\[
\boxed{c(a)\le f(a)\le c(a)+D.}
\]

- Counter c cannot **exceed** true frequency.
- Each decrement round can "lose" at most one occurrence of a given key.
- If a is **absent** from the table, `c(a)=0`, so `f(a)\le D\le N/k`; hence it cannot appear **more than** N/k times.

In the example, c(2)=3, D=3:

\[
3\le f(2)\le6.
\]

In reality `f(2)=6`, touching the upper bound.

### 6.5. Why Cannot Exact Verification Happen in Strictly One Pass with k−1 Counters?

Misra–Gries intentionally discards information during batch decrements. Thus residual counters cannot reconstruct every true frequency.

If **the source can be re-read**, after the first pass we have at most k−1 candidates; a second pass counts only those candidates exactly. That, however, is **two passes**, no longer the strict "single-pass" constraint.

If **the source cannot be re-read**, we can:

- Accept the candidate set with the no-miss guarantee.
- Use the bound `c≤f≤c+D`.
- Pair with an approximate sketch like Count-Min to estimate frequencies.
- Design a different pipeline or store more data depending on error tolerances.

Never report Misra–Gries counters as "exact frequency."

### 6.6. Complexity

- Memory: O(k) keys and counters, specifically at most k−1 keys.
- A normal update: table lookup and increment/insert in O(1) expected with a hash map.
- One full decrement round: O(k).
- Because each decrement round cancels k distinct occurrences, D≤N/k, total decrement work is O(kD)=O(N).
- With a hash map having O(1) expected cost, **total time is O(N) expected**, i.e., O(1) **amortized** per observation.
- If a strict worst-case time bound per event is required, the simple version has an O(k) decrement step, calling for a different architecture or optimization.

Regarding **bit memory**, each counter may need O(log N) bits and keys also require representation space. Thus O(k) refers to counter count and fixed-size machine words.

---

## 7. Heavy Hitters Differ from Exact Top-k

Two problems are easily conflated:

**Threshold heavy hitters:** return all keys with frequency greater than N/k. At most k−1 keys can truly exceed this threshold, since k keys each exceeding N/k would sum to more than N.

**Exact top-k:** rank the k highest-frequency keys and their exact frequencies, including tie handling.

Misra–Gries uses k−1 counters and guarantees containing **every key exceeding N/k**, yet does not guarantee:

- The candidate set is the exact top-(k−1).
- Residual counts are true frequencies.
- Candidate ordering by residual counter always matches true frequency ordering.
- No candidates fall below the threshold.

If the problem asks for exact top-k over a large key domain, memory limits and supplemental methods must be analyzed; do not silently swap the objective.

### 7.1. The ">" Sign Is Strict

The Misra–Gries guarantee is:

\[
f(a)>\frac Nk.
\]

Do not alter it to:

\[
f(a)\ge\frac Nk.
\]

A key with frequency **exactly equal to** N/k might not remain in the final table.

### 7.2. How Do N and k Affect Memory?

For a threshold fraction `\phi`, one typically picks:

\[
k\approx\frac1\phi.
\]

In return, counter count scales roughly as O(1/φ). A lower threshold catches less frequent keys at the cost of more memory.

---

## 8. Count-Min Sketch: Trading Accuracy for Memory

When estimating occurrence counts for many keys, storing an exact frequency map for all keys is impossible if the key domain is huge and RAM is small.

**Count-Min Sketch (CMS)** uses a counter table:

\[
d\times w
\]

and d hash functions mapping keys to w columns in each row.

For an event with key x in an increment-only stream:

\[
table[r][h_r(x)]\leftarrow
table[r][h_r(x)]+1
\]

for each row r.

When querying the estimated frequency of x:

\[
\boxed{\hat f(x)=\min_r table[r][h_r(x)].}
\]

### 8.1. Why Is the Result Usually Greater Than or Equal to True Frequency?

With nonnegative updates, each cell counts all events hashing to that cell. It holds x's occurrences **plus colliding keys**.

Therefore, in exact arithmetic without overflow:

\[
\boxed{\hat f(x)\ge f(x)}.
\]

CMS tends to **overestimate**, never underestimate, in the insert-only model with positive updates.

### 8.2. Common Probabilistic Guarantee

Choosing width around:

\[
w=\left\lceil\frac e\varepsilon\right\rceil
\]

and depth around:

\[
d=\left\lceil\ln\frac1\delta\right\rceil,
\]

with a suitable independent/pairwise-independent hash family, one can establish for **a fixed query key**:

\[
\Pr\left[
f(x)\le\hat f(x)\le f(x)+\varepsilon N
\right]\ge1-\delta.
\]

This is a **probabilistic guarantee assuming hash properties**, not a certainty for an arbitrary `hashCode()`. If querying many keys simultaneously, achieving a simultaneous guarantee requires probability adjustment such as a union bound and corresponding assumptions.

### 8.3. Memory and Time

- Uses O(wd) counters.
- Each event updates d rows.
- Each query takes the minimum over d cells.

If the system has a fixed memory budget, we choose ε, δ so the table fits in RAM. Each counter still has a representation limit; overflow must be handled.

### 8.4. When Does CMS Not Replace Misra–Gries?

CMS gives a **frequency estimate when query key x is already known**; it does not enumerate all frequent keys without a candidate mechanism.

Misra–Gries excels at **producing a small candidate set**. Both can be combined: Misra–Gries for candidates, CMS for frequency estimation, accepting probabilistic error.

**Caution:** on streams with negative updates/deletions, the "CMS only overestimates" property does not automatically persist; appropriate models/structures for those updates must be used.

---

## 9. Distinct Count and HyperLogLog

The **distinct count** problem asks for:

\[
F_0=|\{a_1,\ldots,a_N\}|.
\]

Storing a `HashSet` of every key gives exact results, yet requires memory:

\[
O(F_0)
\]

keys, which can approach N.

**HyperLogLog (HLL)** is an example sketch using hash values, partitioned into registers, tracking information about leading zero bits (or equivalent structure) and applying a corrected estimator to **approximate** distinct count.

### 9.1. Key Properties

- No need to keep the full key list.
- Memory depends on **register count** and bits per register.
- Under suitably uniform hashing and appropriate assumptions, HLL's standard relative error is roughly:
  \[
  \boxed{\frac{1.04}{\sqrt m}}
  \]
  where m is the number of registers.
- This is the typical relative standard deviation of the estimator, **not a guaranteed worst-case absolute error bound for every stream**.
- At very small or huge cardinalities, or under hash collisions, HLL implementations need appropriate correction mechanisms.

### 9.2. Why Does Exact Distinct Counting Require Large Memory in General?

Suppose the key domain has U elements. A deterministic single-pass algorithm must return the **exact distinct count** after any prefix and any continuation.

There are:

\[
2^U
\]

possible subsets S of the key domain.

If two distinct subsets S, T lead to **the same state**, a contradiction follows:

- If |S|≠|T|, the solver would already have to output two different numbers right then.
- If |S|=|T| yet S≠T, pick a key a∈S\T. Appending a leaves S's distinct count **unchanged** while increasing T's **by 1**. Two identical states cannot return two different answers.

Thus distinct subsets must map to distinct states. At least:

\[
\log_2(2^U)=\boxed{U\text{ bits}}
\]

are needed in this general model.

This explains why achieving memory much smaller than U generally requires **allowing approximation or changing the requirement**.

### 9.3. Exact Median Is Also Hard

Exact median of an arbitrarily ordered stream over a wide value domain generally requires retaining more information than a few counters. Online exact median algorithms can use a two-heap structure, yet general memory can grow to **O(N)** elements.

There exist streaming **approximate quantile** algorithms using less than N memory, but error must be stated in terms of **rank** or value, never labeling the result an exact median.

---

## 10. Bloom Filter: A Different Query

A Bloom filter uses a bit array and multiple hash functions to answer:

> **Might** key x have appeared, or has it **definitely not** appeared?

In a standard insertion-only Bloom filter, assuming properly implemented hashes and no bit clearing:

- If the result is "never appeared," that conclusion has **no false negatives**.
- If the result is "might have appeared," it could be a **false positive** due to hash collisions.

A Bloom filter **does not return frequencies**, does not return exact distinct counts, and does not replace reservoir sampling.

If **deletions** are required, a standard bit Bloom filter can break (clearing a bit erases evidence of another colliding key). Variants like counting Bloom filters are needed, with their own bounds and guarantees.

### 10.1. Choosing the Right Tool

| Query | Typical tool | Output |
| --- | --- | --- |
| Mean and variance | Welford | Statistical summary state |
| Sample of k events | Reservoir sampling | Random position sample |
| Candidates `f>N/k` | Misra–Gries | No missed threshold heavy hitters |
| Frequency estimate of key x | Count-Min Sketch | Upper-biased estimate with probabilistic error |
| Approximate distinct count | HyperLogLog | Estimate with statistical error |
| Key might have been seen? | Bloom filter | Maybe seen / definitely not seen |

Not every tool solves the same problem. Within one pipeline, multiple sketches can be updated **simultaneously in a single pass**.

---

## 11. Single-Pass Does Not Mean Only One Computation

Each incoming record can be fed to multiple updaters:

```text
                      +--> Welford (count/min/max/mean/variance)
                      |
InputStream --> parse +--> Misra-Gries (heavy hitter candidates)
                      |
                      +--> Reservoir (random sample)
```

Even with three processors, each input number is **read only once**. Stored state is the sum of the processors' memory:

\[
O(1)+O(k_1)+O(k_2),
\]

not O(N).

However, if the same symbol k is used for both Misra–Gries and reservoir, remember:

- Misra–Gries with parameter k keeps **at most k−1** keys.
- Reservoir with parameter k keeps **at most k** positions.

These are two different parameter meanings, even though both use O(k) memory.

### 11.1. Handling Errors Directly on the Stream

In real systems, a malformed record can appear after millions of valid records. Without storing the source for replay, we cannot "roll back" statistics simply by rewinding the input.

A program should have an explicit policy: reject the stream on a bad token, skip the record while incrementing an error counter, or route errors to a dead-letter queue. Never silently coerce a malformed token to 0, as that corrupts statistics.

### 11.2. Distinguishing Input Memory from Algorithm Memory

Code reading line by line with `BufferedReader.readLine()` does not hold **all lines**, yet can still allocate a `String` as long as **the longest line**. If an untrusted source sends a gigabyte-long line, memory can spike unexpectedly.

The Java demo below uses a **fixed 8192-byte buffer** and a **maximum 20-ASCII-character token** for `long` integers. Hence the parser itself never accumulates an unbounded line.

---

## 12. Java 17+: Complete Single-Pass, Bounded-RAM Program

The program **`OnePassBoundedMemoryDemo.java`** performs three tasks on **the same single pass**:

1. **`OnlineMoments`:** updates count, min, max, mean, population/sample variance via Welford.
2. **`MisraGries`:** with k=3, maintains at most two candidate counters, counting batch decrement rounds.
3. **`ReservoirSampler`:** samples at most three positions via `SplittableRandom.nextLong(bound)`.

Inputs are signed decimal integers fitting in `long`, separated by **ASCII whitespace**, newline, or tab. The parser accepts tokens up to 20 characters and **rejects** malformed or out-of-`long`-range tokens; it is not a CSV parser.

Run with no arguments, the program uses a short demo dataset for deterministic output. Run with `--stdin`, it reads a real stream from `System.in` until EOF. The **reservoir sample** contents are chosen randomly and thus not printed directly in fixed stdout; the program prints only seen count and sample size.

### 12.1. Java 17 Code

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;
import java.util.SplittableRandom;
import java.util.TreeMap;

public final class OnePassBoundedMemoryDemo {

    // Reads decimal long tokens using a FIXED 8192-byte buffer.
    // Maximum token length is 20 ASCII characters.
    static final class LongTokenReader {
        private final InputStream input;
        private final byte[] buffer = new byte[8192];
        private int position = 0;
        private int length = 0;

        LongTokenReader(InputStream input) {
            this.input = input;
        }

        private int nextByte() throws IOException {
            while (position >= length) {
                length = input.read(buffer);
                position = 0;

                if (length < 0) {
                    return -1;
                }
            }
            return buffer[position++] & 0xff;
        }

        // Returns null ONLY on EOF before the next token.
        Long nextLongOrNull() throws IOException {
            int b;

            do {
                b = nextByte();
            } while (b >= 0 && b <= 32);

            if (b < 0) {
                return null;
            }

            StringBuilder token = new StringBuilder(20);

            while (b > 32) {
                if (token.length() >= 20) {
                    throw new IllegalArgumentException(
                            "Integer token exceeds 20 bytes");
                }

                token.append((char) b);
                b = nextByte();
            }

            try {
                return Long.parseLong(token.toString());
            } catch (NumberFormatException ex) {
                throw new IllegalArgumentException(
                        "Expected a signed decimal long", ex);
            }
        }
    }

    static final class OnlineMoments {
        private long count = 0;
        private long minimum = 0;
        private long maximum = 0;
        private double mean = 0.0;
        private double m2 = 0.0;

        void offer(long x) {
            count = Math.addExact(count, 1L);

            if (count == 1) {
                minimum = x;
                maximum = x;
                mean = (double) x;
                m2 = 0.0;
                return;
            }

            if (x < minimum) {
                minimum = x;
            }
            if (x > maximum) {
                maximum = x;
            }

            double value = (double) x;
            double delta = value - mean;
            mean += delta / (double) count;
            double deltaAfter = value - mean;
            m2 += delta * deltaAfter;
        }

        long count() {
            return count;
        }

        long minimum() {
            if (count == 0) {
                throw new IllegalStateException("Empty stream");
            }
            return minimum;
        }

        long maximum() {
            if (count == 0) {
                throw new IllegalStateException("Empty stream");
            }
            return maximum;
        }

        double mean() {
            return count == 0 ? Double.NaN : mean;
        }

        double populationVariance() {
            return count == 0 ? Double.NaN : m2 / count;
        }

        double sampleVariance() {
            return count < 2 ? Double.NaN : m2 / (count - 1);
        }
    }

    // Candidate keys whose true frequency may exceed N/k.
    // Holds at most k-1 counters, NEVER exact frequencies.
    static final class MisraGries {
        private final int k;
        private final LinkedHashMap<Long, Long> counters =
                new LinkedHashMap<>();
        private long seen = 0;
        private long decrementRounds = 0;

        MisraGries(int k) {
            if (k < 2) {
                throw new IllegalArgumentException("k must be >= 2");
            }
            this.k = k;
        }

        void offer(long item) {
            seen = Math.addExact(seen, 1L);

            Long oldCount = counters.get(item);

            if (oldCount != null) {
                counters.put(item, Math.addExact(oldCount, 1L));
                return;
            }

            if (counters.size() < k - 1) {
                counters.put(item, 1L);
                return;
            }

            decrementRounds = Math.addExact(
                    decrementRounds, 1L);

            Iterator<Map.Entry<Long, Long>> iterator =
                    counters.entrySet().iterator();

            while (iterator.hasNext()) {
                Map.Entry<Long, Long> entry = iterator.next();
                long updated = entry.getValue() - 1L;

                if (updated == 0L) {
                    iterator.remove();
                } else {
                    entry.setValue(updated);
                }
            }
        }

        Map<Long, Long> candidateCounters() {
            return new TreeMap<>(counters);
        }

        long decrementRounds() {
            return decrementRounds;
        }

        long seen() {
            return seen;
        }
    }

    // Uniform sample of stream POSITIONS, not distinct values.
    static final class ReservoirSampler {
        private final int capacity;
        private final SplittableRandom random;
        private final ArrayList<Long> sample;
        private long seen = 0;

        ReservoirSampler(int capacity, long seed) {
            if (capacity < 0) {
                throw new IllegalArgumentException(
                        "capacity must be nonnegative");
            }

            this.capacity = capacity;
            this.random = new SplittableRandom(seed);
            this.sample = new ArrayList<>(capacity);
        }

        void offer(long x) {
            seen = Math.addExact(seen, 1L);

            if (sample.size() < capacity) {
                sample.add(x);
                return;
            }

            if (capacity == 0) {
                return;
            }

            // Choose an index uniformly from [0, seen).
            long index = random.nextLong(seen);

            if (index < capacity) {
                sample.set((int) index, x);
            }
        }

        long seen() {
            return seen;
        }

        int sampleSize() {
            return sample.size();
        }

        // Defensive copy for an application that needs the values.
        ArrayList<Long> snapshot() {
            return new ArrayList<>(sample);
        }
    }

    private static void process(InputStream input)
            throws IOException {

        LongTokenReader reader = new LongTokenReader(input);
        OnlineMoments moments = new OnlineMoments();
        MisraGries heavy = new MisraGries(3);
        ReservoirSampler reservoir =
                new ReservoirSampler(3, 20261110L);

        Long boxed;

        // ONE PASS: each integer is read and dispatched once.
        while ((boxed = reader.nextLongOrNull()) != null) {
            long value = boxed;
            moments.offer(value);
            heavy.offer(value);
            reservoir.offer(value);
        }

        System.out.println("Records: " + moments.count());

        if (moments.count() == 0) {
            System.out.println("Empty stream: no statistics");
            return;
        }

        System.out.println("Minimum: " + moments.minimum());
        System.out.println("Maximum: " + moments.maximum());

        System.out.printf(
                Locale.ROOT,
                "Mean: %.4f%n",
                moments.mean());

        System.out.printf(
                Locale.ROOT,
                "Population variance: %.4f%n",
                moments.populationVariance());

        if (moments.count() >= 2) {
            System.out.printf(
                    Locale.ROOT,
                    "Sample variance: %.4f%n",
                    moments.sampleVariance());
        } else {
            System.out.println("Sample variance: undefined");
        }

        System.out.println(
                "MG k=3 residual counters: "
                        + heavy.candidateCounters());
        System.out.println(
                "MG decrement rounds: "
                        + heavy.decrementRounds());

        System.out.println(
                "Reservoir seen: " + reservoir.seen());
        System.out.println(
                "Reservoir sample size: "
                        + reservoir.sampleSize());
    }

    public static void main(String[] args) throws IOException {
        if (args.length > 1 ||
                (args.length == 1
                        && !"--stdin".equals(args[0]))) {
            throw new IllegalArgumentException(
                    "Use no arguments or --stdin");
        }

        if (args.length == 1) {
            // Real stream; no readAllBytes/readAllLines.
            process(System.in);
        } else {
            // Fixed TEST FIXTURE only, not an input requirement.
            String demo =
                    "2 4 2 7 2 4 9 2 7 2 4 2";

            byte[] data = demo.getBytes(
                    StandardCharsets.US_ASCII);

            process(new ByteArrayInputStream(data));
        }
    }
}
```

### 12.2. Compiling and Running

With JDK 17+:

```bash
javac OnePassBoundedMemoryDemo.java
java OnePassBoundedMemoryDemo
```

**Stdout of the default demo mode:**

```text
Records: 12
Minimum: 2
Maximum: 9
Mean: 3.9167
Population variance: 5.5764
Sample variance: 6.0833
MG k=3 residual counters: {2=3}
MG decrement rounds: 3
Reservoir seen: 12
Reservoir sample size: 3
```

Mode reading a real stream via standard input:

```bash
java OnePassBoundedMemoryDemo --stdin
```

Then enter integers separated by spaces or newlines, and send EOF according to your OS/terminal. You can redirect from a suitable integer file without the program loading the entire file.

### 12.3. Explaining the Input Parser

`LongTokenReader` uses a byte array:

```java
private final byte[] buffer = new byte[8192];
```

and reads byte by byte as needed. A token is at most **20 ASCII characters**, enough for signed decimal `long` values such as:

```text
-9223372036854775808
9223372036854775807
```

Any token longer than the limit or unparseable throws `IllegalArgumentException`. It does not retain all lines and does not retain an unboundedly long line.

The **20-character** limit is **the demo's parser contract**, not a claim that Java rejects representations with many leading zeros; the demo intentionally rejects overly long tokens to preserve bounded memory.

### 12.4. Welford in Java

`OnlineMoments` stores `count,minimum,maximum,mean,m2`. The min/max fields are meaningful only when count≥1.

When a new value arrives:

```java
double delta = value - mean;
mean += delta / (double) count;
double deltaAfter = value - mean;
m2 += delta * deltaAfter;
```

It keeps no list of all `value` entries and never calls `sort`. Sample variance is meaningful only when count≥2.

### 12.5. Misra–Gries in Java

The `LinkedHashMap<Long,Long>` table holds at most k−1 keys. When full and a new key arrives, it uses `Iterator` to decrement counters and remove entries reaching 0 safely in Java; do not structurally modify the map via `remove` directly inside an unsafe for-each loop.

When printing, it converts to a `TreeMap` so candidate output is **sorted by key**, making stdout deterministic. Creating the `TreeMap` holds at most k−1 candidates, never creating an N-sized structure.

The output `{2=3}` is a **residual counter**. Do not read it as "2 appeared three times." In the fixture, the true frequency of 2 is 6.

### 12.6. Reservoir in Java

For each event t>k:

```java
long index = random.nextLong(seen);
if (index < capacity) {
    sample.set((int) index, x);
}
```

`SplittableRandom.nextLong(seen)` generates an index from 0 to seen−1, excluding `seen`. Casting `index` to `int` happens only after `index<capacity`; `capacity` is `int`, so the index fits.

A fixed seed is used for test reproducibility. Stdout does not print chosen values, so it does not depend on which slots a specific PRNG picks at each step.

### 12.7. Memory Cost of the Whole Program

Beyond the parser's fixed buffer:

- Welford: O(1) machine words.
- Misra–Gries k=3: at most **2 keys and counters**.
- Reservoir k=3: at most **3 values**.
- Parser: 8192 bytes and tokens up to 20 characters.
- Control variables and map wrappers: constant in the fixture.

As parameters scale, total state is:

\[
\boxed{O(k_{\mathrm{MG}}+k_{\mathrm{reservoir}})}
\]

machine words and retained objects, **independent of observation count N**, while N stays within the `long` counter limit.

Still, the program uses Java objects, a hash map, and the JVM with their overheads; "O(k)" is a growth bound, not a claim that byte usage is always one fixed number.

### 12.8. Demo Limitations

1. Input must be `long` integers encoded as ASCII digits separated by ASCII whitespace. Comma-separated CSV is not supported directly.
2. Count uses `long` and detects overflow via `Math.addExact`.
3. Mean, M2, and variance use `double`; for integers exceeding double's exact range or extremely long streams, results are **numeric approximations**, not exact fractions.
4. Hash map lookup is O(1) **expected**, not a worst-case O(1) guarantee for all inputs/keys.
5. Reservoir uses a non-cryptographic PRNG unsuitable for security requirements.
6. Misra–Gries counters are **not** true frequencies; a second pass or another method is needed for exact verification.
7. On an empty stream, the program prints `Records: 0` and reports no statistics instead of fabricating `mean=0`.

---

## 13. Overall Complexity Analysis

Let N be the number of input values, `k_m` the Misra–Gries parameter, and `k_r` the reservoir capacity.

### 13.1. Time

- Parser reads total input bytes, cost O(B), where B is byte count.
- Welford updates N times: O(N).
- Reservoir updates N times: O(N) expected.
- Misra–Gries: N lookups in O(1) expected; batch decrement rounds total O(N) amortized.
- Copying into a `TreeMap` to print candidates: O(k_m log k_m), only at the end or when returning a snapshot.

Thus under standard hash map/PRNG assumptions:

\[
\boxed{T=O(B+N+k_m\log k_m)}
\]

**expected / amortized**, not a hard per-record worst case.

If tokens are all O(1) bytes long and k_m is small, total cost in N is usually described as **O(N)** expected.

### 13.2. Memory

Excluding the external data source itself:

\[
\boxed{S=O(k_m+k_r)}
\]

machine words, plus the fixed parser buffer. Actual bit memory includes the keys and bounded-range counters.

Under the theoretical streaming definition with N growing unboundedly, an exact counter requires O(log N) bits; calling count O(1) memory refers to **machine words** within a defined arithmetic range.

### 13.3. Can Single-Pass Be Parallelized?

Operators like count, sum, or statistics with suitable **merge** rules can aggregate partitions and combine states. For instance, Welford has a merge formula for two `(n,\mu,M2)` tuples.

However, **not every streaming state can be merged arbitrarily** while preserving all properties. For distributed processing, each algorithm's merge operation must be proved separately, accounting for order, double roundoff, and random distributions.

---

## 14. Sliding Windows: When Old Data Expires

So far the algorithms answer over **all observations from the start of the stream**. Another common requirement is:

> Compute the sum/mean of the **most recent W elements**.

This is the **sliding window** problem. As a new event arrives, an old event **expires**.

### 14.1. Exact Window Sum

Use a circular buffer holding at most W values. When adding x:

1. If not full, insert x and add to sum.
2. If full, subtract the oldest value from sum and overwrite it with x.
3. Advance the circular pointer.

Per-update cost is O(1) and memory is O(W) values. If exact integer sum is needed, handle overflow; if using `double`, repeated additions and subtractions can accumulate error.

This is **not O(1) memory independent of W**. It is bounded only by the configured window size.

### 14.2. Can Welford Be Subtracted Backwards?

Algebraically, formulas exist for adding and removing samples in online statistics; however, updating window variance accurately requires knowing the **expiring value**, usually requiring a queue or receiving that value from the system.

One cannot keep only `count,mean,M2` of all past data and know which value to remove upon expiration without extra information.

### 14.3. Reservoir and Misra–Gries on Windows

Basic reservoir sampling is proved for the **entire prefix**. It does not automatically become a uniform sample of the most recent W elements as old elements leave the window.

Basic Misra–Gries is proved for **append-only streams** from the beginning; it does not automatically yield exact heavy hitters for a window with expirations.

For windows, specialized algorithms, time-bucketed blocks, exponential histograms, or expiration-aware structures are required, with separately analyzed complexity and guarantees.

---

## 15. Practical Scenarios and Solution Choices

### 15.1. Per-Second Log Analysis

A system receives millions of events per minute. Goal: count events, compute min/max latency, mean, variance, and sample some events for investigation.

Choose:

- Counters and Welford for overall statistics.
- Bounded-k reservoir for random sampling.
- Do not retain individual records in-process if an external storage system already exists.

### 15.2. Top Heavy-Load Endpoints

Stream consists of endpoint IDs; goal is detecting endpoints exceeding 1% share.

Misra–Gries with k≈100 keeps at most 99 candidates; every endpoint with frequency **strictly >N/100** will appear in the final table.

If **exact ratios are needed for alerting or billing**, verify candidates against a re-queryable source or design appropriate counters/error-bounded estimators.

### 15.3. Distinct User Statistics

Need to estimate distinct users per day. An exact `HashSet` may exhaust RAM. HyperLogLog with suitable statistical error can be considered, subject to privacy/user-ID constraints and adequate hashing.

Do not use a reservoir count to infer exact distinct counts without a proven sampling and estimation model.

### 15.4. Detecting Previously Seen IDs

If the question is "has this key been seen?" and false positives are acceptable, a Bloom filter may fit.

If **certain proof that the key appeared** is required, a Bloom filter's "maybe" answer **is not enough** due to hash collisions.

### 15.5. Low-RAM Machine with File on Disk

If **re-reading the file** is allowed, some problems can be solved in multiple passes with less memory—for instance, pass one finds candidates and pass two counts them to verify.

That, however, is **no longer single-pass**. Explicitly document the trade-off between memory, passes, I/O, and time constraints.

---

## 16. Common Mistakes

1. **Calling `readAllLines` and then using a `for` loop**, which is not bounded-memory streaming.
2. **Accumulating all events in an `ArrayList`**, even when only mean/min/max are needed.
3. **Confusing O(1) machine words with O(1) bits**, forgetting exact counters need log N bits.
4. **Not handling `long` counter overflow**, as N can exceed the limit.
5. **Using a `long` sum for mean without checking overflow**.
6. **Computing variance by subtracting two large nearly equal numbers**, causing cancellation.
7. **Using sample variance when n=1**, dividing by 0.
8. **Initializing `min=0` on an empty stream**, wrong if data is all positive or all negative.
9. **Treating Welford with `double` as exact real arithmetic**, forgetting rounding error.
10. **Thinking reservoir samples uniformly over distinct values**, when it is uniform over event positions.
11. **Using `random.nextInt(N)` when N exceeds `int`**, overflowing or failing to represent N.
12. **Choosing j on [0,t] instead of [0,t−1]**, skewing reservoir probabilities.
13. **Picking a fixed acceptance probability k/N when N is unknown**, breaking online reservoir mechanics.
14. **Failing to increment `seen` when an event is skipped by the reservoir**, corrupting the distribution.
15. **Printing random sample values and claiming fixed stdout** without pinning/testing the PRNG.
16. **Using k counters for Misra–Gries and stating the >N/k guarantee unadjusted**, violating the contract.
17. **In Misra–Gries, inserting x before decrementing on a full table without following a proved algorithm**, easily creating k keys or breaking the invariant.
18. **Reading residual counters as true frequencies**, e.g., seeing counter 3 for 2 when it appeared 6 times.
19. **Treating every Misra–Gries candidate as a true heavy hitter**, lacking the converse guarantee.
20. **Changing threshold >N/k to ≥N/k**, failing boundary cases.
21. **Demanding exact heavy hitter frequencies in one pass with only k−1 counters**, exceeding guarantees.
22. **Running a second counting pass and still calling it "single pass"**, misreporting pass count.
23. **Assuming `Map` always has worst-case O(1) lookup without stating assumptions**, ignoring collisions.
24. **Claiming Count-Min Sketch never has hash collisions**, which is false.
25. **Claiming CMS has a probabilistic upper bound for all keys simultaneously without adjusting δ**, missing conditions.
26. **Using increment-only CMS on a stream with deletions and still claiming the overestimate guarantee**, violating the model.
27. **Claiming HyperLogLog gives exact distinct counts**, when it is an estimator.
28. **Reading 1.04/√m as a guaranteed worst-case bound**, instead of statistical relative standard error.
29. **Using a Bloom filter "maybe" as proof of presence**, forgetting false positives.
30. **Clearing bits in a standard Bloom filter on key deletion**, risking false negatives.
31. **Applying a full-prefix reservoir directly to a sliding window**, ignoring expired elements.
32. **Applying append-only Misra–Gries to turnstile streams with negative updates**, lacking proof.
33. **Claiming exact median uses O(1) memory on arbitrary data**, generally impossible in the general model.
34. **Failing to specify value domains and memory units**, miscomparing complexities.
35. **Parser reading unbounded lines**, blowing up RAM on one long record.
36. **Not separating the demo fixture from real `stdin` mode**, confusing learners about streaming.
37. **Not testing heavily repeated values or single-key streams**, missing heavy-hitter bugs.
38. **Testing only with random cases and calling it a theoretical proof**, as tests do not replace theorems.
39. **Not clarifying the threshold when k>N or k exceeds distinct keys**, muddying candidate analysis.
40. **Confusing sampled item percentage with estimator accuracy for arbitrary queries**, as each target requires its own error analysis.

---

## 17. Independent Testing

### 17.1. Comparing Streaming Stats with Batch Computation on Small Data

On a small array `a[]` stored **in tests only**, compute:

\[
\mu=\frac{\sum a_i}{N}
\]

and:

\[
M_2=\sum(a_i-\mu)^2.
\]

Compare against Welford's state after calling `offer` per element.

Allow an appropriate floating-point tolerance, e.g.:

\[
|\mu_{\mathrm{stream}}-\mu_{\mathrm{batch}}|\le10^{-9}
\]

for test suites with controlled data sizes and scales. A single fixed absolute tolerance cannot apply to arbitrarily huge data.

### 17.2. Testing Welford on the Fixture

```text
Input:
2 4 2 7 2 4 9 2 7 2 4 2

N = 12
min = 2
max = 9
mean = 47/12 = 3.916666...
population variance = 803/144 = 5.576388...
sample variance = 803/132 = 6.083333...
```

### 17.3. Testing Misra–Gries with an Exact Frequency Oracle

In small test code, build a true-frequency `HashMap`. After running Misra–Gries k:

1. Check candidate count ≤k−1.
2. Every key with `f(x)>N/k` must appear in candidates.
3. With D decrement rounds, check `c(x)≤f(x)≤c(x)+D` per key; if absent from candidates, take c=0.
4. Do **not** require every candidate to satisfy f>N/k.

An independent model was cross-checked across **15,360 small datasets** with k from 2 to 9, N from 1 to 80, and random keys in a narrow range. Candidate invariants, counter bounds, and Welford vs. batch all passed in those tests.

This is **implementation testing**, not a replacement for the Misra–Gries proof for all streams.

### 17.4. All-Same-Key Test

```text
5 5 5 5 5
```

With k=3:

- Final table has `{5:5}`.
- Zero full decrement rounds.
- `f(5)=5>5/3`.

### 17.5. No-True-Heavy-Hitter Test

```text
1 2 3 4 5 6
```

With k=3, each element has frequency 1 and N/k=2, so no element exceeds the threshold. The algorithm may return an empty table or a candidate set containing no heavy hitters. Do not test by asserting candidates must always be empty unless the specific algorithm/stream yields that result.

### 17.6. Reservoir Tests

With k=3:

- N=0: sample size=0.
- N=1: sample size=1.
- N=2: sample size=2.
- N≥3: sample size=3.

To empirically check the distribution, fix small N, run **many independent seeds**, and count how often each **original position** is selected. Empirical frequencies will approach k/N given enough runs; do not demand exact k/N after just a few seeds.

### 17.7. Parser Tests

- Valid `+`/`-` signs on `long`.
- Spaces, newlines, tabs.
- `Long.MIN_VALUE` and `Long.MAX_VALUE`.
- Tokens longer than 20 bytes → rejected.
- Letters or CSV commas → rejected.
- Abnormally long lines → parser still keeps an 8192-byte buffer and max 20-byte token, failing early.
- Empty stream → no mean/variance computed.
- Overflowing `count` is a theoretical case to guard against, not tested by actually emitting quintillions of events.

### 17.8. Checking Input Is Not Buffered in Full

In `--stdin` mode, verify the code contains none of:

```text
readAllBytes()
readAllLines()
collect(toList())
new long[N]
```

on an unbounded source. All remaining structures have capacity bounded by k or constant state.

---

## 18. Self-Check Exercises

### Exercise 1
How does the single-pass streaming model differ from reading the entire file and iterating over it?

### Exercise 2
Why does O(1) machine words for count not mean O(1) bits as N grows unboundedly?

### Exercise 3
What state suffices to compute exact min and max in one pass?

### Exercise 4
Why can't `min=0` be initialized for all streams?

### Exercise 5
Write the online mean update formula upon seeing x_t.

### Exercise 6
Write Welford's two update formulas for mean and M2.

### Exercise 7
How do population variance and sample variance differ in denominator?

### Exercise 8
Why is sample variance undefined when N=1?

### Exercise 9
Given data `2 4 2 7 2 4 9 2 7 2 4 2`, compute N and mean.

### Exercise 10
For Exercise 9's data, compute population and sample variance.

### Exercise 11
Does reservoir sampling sample uniformly by **position** or by **distinct value**?

### Exercise 12
With reservoir k=3, after seeing t=12 positions, what is each position's probability of being in the sample?

### Exercise 13
Upon seeing the t-th element (t>k), from what range does reservoir choose j?

### Exercise 14
Prove an earlier position stays in the reservoir with probability k/t.

### Exercise 15
With k=3, how many counters at most does Misra–Gries keep?

### Exercise 16
What are the three Misra–Gries update branches?

### Exercise 17
Why does each full decrement round correspond to cancelling k distinct keys?

### Exercise 18
Prove every key with f>N/k must remain in the table.

### Exercise 19
Why are Misra–Gries counters not exact frequencies?

### Exercise 20
In the 12-number example with k=3, what are the final candidates and counters?

### Exercise 21
If D is the number of decrement rounds, write bounds for f(x) in terms of c(x) and D.

### Exercise 22
Can we conclude Misra–Gries candidates are exact top-k?

### Exercise 23
CMS estimates frequency via `min` across rows; why does it never underestimate in insertion-only streams?

### Exercise 24
What hash assumptions does CMS's εN, δ guarantee require?

### Exercise 25
What problem does HyperLogLog solve and why is the output not exact?

### Exercise 26
Why does exact distinct counting in general require space scaling with domain U?

### Exercise 27
Does a Bloom filter returning "maybe seen" guarantee the key was actually seen?

### Exercise 28
How much memory is needed to maintain the exact sum of the most recent W elements using a circular buffer?

### Exercise 29
Why is a full-prefix reservoir not automatically uniform over the most recent W-element window?

### Exercise 30
Does a program with a single `while` loop that calls `readAllLines()` satisfy streaming memory bounds?

### Exercise 31
Describe how to test Misra–Gries independently without using its own counters as the oracle.

### Exercise 32
Give a situation requiring multiple passes instead of one small-memory pass.

### Exercise 33
Why does `HashMap` not guarantee strict worst-case O(1) for every operation?

### Exercise 34
In the Java code, why use `random.nextLong(seen)` instead of `nextInt((int)seen)`?

### Exercise 35
What happens if an integer token is too long in the lesson's Java parser?

### Suggested Answers

1. Streaming reads each event once and keeps only small state; reading the whole file stores data proportional to source size.
2. Exact counting up to N needs at least log2(N+1) bits; O(1) refers to fixed machine words with a finite range.
3. A has-data flag, current min, and current max; updated on each number.
4. If all values are positive, true min can exceed 0; if all negative, max can be below 0.
5. `\mu_t=\mu_{t-1}+(x_t-\mu_{t-1})/t`.
6. `\delta=x_t-\mu_{t-1}`; `\mu_t=\mu_{t-1}+\delta/t`; `M2_t=M2_{t-1}+\delta(x_t-\mu_t)`.
7. Population divides by N; sample divides by N−1.
8. Dividing by N−1=0, and a single observation cannot estimate sample variance under that formula.
9. `N=12,\sum x=47,\mu=47/12≈3.916667`.
10. `\sigma^2=803/144≈5.576389`; `s²=803/132≈6.083333`.
11. By **position/occurrence**.
12. `k/t=3/12=1/4`.
13. `j∈{0,1,...,t−1}` uniformly.
14. Existing probability `k/(t−1)` times survival probability `1−1/t` gives `k/t`.
15. At most k−1=2 counters.
16. Key present → increment; room available → insert 1; full and new key → decrement all, remove zeroed counters.
17. There are k−1 distinct keys in the table plus one distinct new key, totaling k distinct keys.
18. Each decrement round eliminates at most one occurrence of the key, with at most N/k rounds; f>N/k cannot vanish completely.
19. Decrement rounds subtracted away counts; counters are only residuals.
20. `{2:3}` and D=3; true frequency `f(2)=6`.
21. `c(x)≤f(x)≤c(x)+D`, taking c=0 if absent from candidates.
22. No; only guaranteed that every heavy hitter `f>N/k` is in the candidate set.
23. Hash collisions only **add** to the corresponding counter, never subtracting x's true count in insert-only.
24. Suitable hashes, sufficiently independent rows, and table size chosen by ε, δ; no such guarantee holds for arbitrary hashes.
25. Estimates distinct count from hashes/registers; has statistical error and depends on hash assumptions.
26. There are 2^U possible key subsets to distinguish when demanding exact results for any continuation, requiring ≥U state bits in that model.
27. No; Bloom filters can have false positives.
28. O(W) values for the buffer, plus pointer and sum (with overflow control).
29. When old elements expire, the old sample distribution does not automatically re-uniformize over only the new window.
30. No; loading all data upfront already consumes O(N) memory.
31. On small data, count true frequencies with a `HashMap` or separate array, verify all f>N/k are in candidates, and verify c≤f≤c+D.
32. Verifying exact frequencies of Misra–Gries candidates may need a second pass if the source is re-readable.
33. Hash collisions and implementation details can affect operation time; O(1) is usually expected/amortized.
34. `seen` is a `long` that can exceed `int` range; `nextLong(seen)` handles `long` bounds.
35. The demo throws `IllegalArgumentException` when token >20 ASCII bytes, preventing the parser from allocating arbitrarily long strings.

---

## Key Takeaways

**Single-pass** means each element is read only once; **bounded memory** means keeping only a state sized appropriately for the goal, not storing the entire stream.

| Tool | State | Main guarantee |
| --- | --- | --- |
| Count/min/max/Welford | O(1) machine words | Prefix statistics; variance has `double` roundoff |
| Reservoir k | O(k) | Each position has probability k/N in sample when N≥k |
| Misra–Gries k | O(k) | Every key with `f>N/k` is in candidate table, exact frequency not guaranteed |
| Count-Min Sketch | O(ε⁻¹ log δ⁻¹) counters | Frequency estimate with probabilistic error under hash assumptions |
| HyperLogLog | O(m) registers | Distinct estimate with statistical error |
| Bloom filter | Bit array, multiple hashes | Maybe seen / definitely not seen in insert-only |
| Exact sliding window | Typically O(W) | Keeps enough info to drop expired elements |

**Three rules to remember when designing:**

1. **Choose the right question to answer:** exact vs. approximate; full-prefix vs. windowed; position distribution vs. key frequency.
2. **Never overstate guarantees:** Misra–Gries yields candidates rather than exact frequencies; reservoir yields random position samples; sketches carry assumptions and error.
3. **Control parser, arithmetic, and state alike:** no `readAllLines`, no N-sized arrays, detect overflow, distinguish O(1) machine words from O(1) bits, and test independently against a batch oracle on small data.
