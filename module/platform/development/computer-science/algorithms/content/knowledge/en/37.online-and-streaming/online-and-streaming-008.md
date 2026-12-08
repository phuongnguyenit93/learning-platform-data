# Misra–Gries and the Frequency Verification Pass

> **Topic:** Computer Science Algorithms → **Online and Streaming**.  
> **Objective:** Find every element appearing **more than n/k times** in a long stream while the first pass stores at most **k−1 counters**. Explains the **Misra–Gries** algorithm, the k-distinct-element cancellation invariant, proofs of **never missing a heavy hitter** while allowing **false-positive candidates**, **exact recounting in a second pass**, counter error bounds, complexity, merging per-partition sketches, edge cases, and common pitfalls. Includes **three standalone Java 17 programs**, stdout, oracle checks, and exercises.

## 1. Problem: Heavy Hitters in Flowing Data

An ordered stream of elements:

`a1, a2, ..., an`.

Each element can be a user ID, product ID, network packet, system event, keyword, integer, or any key supporting equality comparison.

Define true frequency:

`f(x)=|{i : ai=x}|`.

Given an integer parameter `k≥2`, we want to return the set:

`H_k={x : f(x)>n/k}`.

The **strict greater-than** sign is critical. If n=12 and k=3, elements with frequency 5 or more are heavy hitters; frequency exactly 4 is **not** a heavy hitter under this definition.

**Example applications:**

- Monitoring a small set of IDs causing unusually high traffic.
- Detecting popular log events without storing the full histogram.
- Producing a candidate list of frequent keys to re-read data and compute exact statistics.
- Aggregating data partitions in distributed systems.

In a stream with many distinct keys, a full counting table can take O(U) memory, where U is the number of distinct keys. Misra–Gries replaces that table with **O(k) memory** regardless of how large U is.

### 1.1. Never k Elements Simultaneously Exceeding n/k

Suppose there were at least k distinct elements each appearing **more than n/k** times. Their combined frequency would exceed `k·n/k=n`, impossible since the stream has only n positions.

Therefore:

`|H_k|≤k−1`.

That is why a method keeping only k−1 candidates has a chance of capturing all heavy hitters.

### 1.2. Candidate Finding vs. Exact Counting

Two questions must be kept separate:

1. **Who might** have frequency >n/k?
2. **Who actually** has frequency >n/k?

Misra–Gries's first pass answers question 1 deterministically with no false negatives. The second pass counts true frequencies of those candidates and answers question 2. With only one pass, MG counters are **lower estimates**, not a true histogram.

## 2. Three Rules of Misra–Gries

Maintain a map `counters` from keys to **positive integer counts**, holding at most `k−1` keys.

When reading an element x:

1. **x is present:** increment `counters[x]` by 1.
2. **x is absent, slot available:** insert x with count 1.
3. **x is absent, already at k−1 keys:** decrement **all** existing counters by 1; current x is **not inserted**; remove every counter that reaches 0.

All three cases process **exactly one stream element**. No backtracking to previously read elements is needed.

Pseudocode:

```text
MisraGries(stream, k):
    require k >= 2
    counters := empty map
    deletedGroups := 0

    for each x in stream:
        if counters contains x:
            counters[x] := counters[x] + 1
        else if size(counters) < k - 1:
            counters[x] := 1
        else:
            for each key y in counters:
                counters[y] := counters[y] - 1
                if counters[y] == 0:
                    remove y
            deletedGroups := deletedGroups + 1

    return counters, deletedGroups
```

**Do not replace step 3 with "evict the key with smallest count"**: that is a different policy and does not share the k-key cancellation proof. Step 3 must decrement all counters simultaneously and **must not insert x** in that round.

### 2.1. Why k−1 Instead of k Counters?

When the table is full, `k−1` distinct keys are stored and x is a k-th key **distinct from all of them**. Batch decrementing plus dropping x corresponds to cancelling **one occurrence each of k distinct keys**. That is the fundamental unit of the proof.

Keeping k counters changes the natural guaranteed threshold. Do not use a k-counter structure while still claiming the k−1 formula without re-analyzing it.

### 2.2. Counters Are Not True Occurrence Counts

A key may have appeared many times yet been decremented or evicted from the table. If it reappears later, the algorithm may re-insert it with count 1. Hence final counts reflect only occurrences **not yet cancelled** under the algorithm's accounting, not all historical occurrences.

## 3. Cancellation Invariant: Basis of the Guarantee

Let:

- `N`: number of elements processed;
- `C`: sum of current counters, `C=Σ_y counters[y]`;
- `D`: number of times case 3 occurred, i.e., group cancellations;
- `k`: algorithm parameter.

**Exact invariant of unit-weight Misra–Gries:**

`N = C + k·D`.

### 3.1. Proof by Induction

Initially N=C=D=0, so the equation holds.

When hitting an existing key or inserting into a free slot:

- N increases by 1;
- C increases by 1;
- D stays unchanged.

So the equality continues to hold.

When seeing a new key while the table is full:

- N increases by 1;
- `k−1` positive counters each drop by 1 ⇒ C decreases by `k−1`;
- D increases by 1.

The difference `N−C` increases by `1+(k−1)=k`, matching the increase in `kD`.

At all times:

`D=(N−C)/k≤floor(N/k)`.

In code, use `long` for N, C, D when streams can be long; when storing an entire stream in `int[]`, demo N does not exceed Java array length.

### 3.2. Group-Cancellation Interpretation

Each time case 3 occurs, we conceptually delete one occurrence of **k distinct keys**:

- k−1 keys in the table lose 1;
- newly arriving element x is consumed without insertion.

After D such rounds, at most **D occurrences of any single key** can be deleted, because no cancelled group contains the same key twice.

The remaining "surviving" elements have per-key counts equal to the final counters. This is a **conceptual proof device**, requiring no list of cancelled elements in code.

### 3.3. Per-Key Error Bound

Let `m(x)` be x's final counter if x remains in the table; if absent, define `m(x)=0`.

Because occurrences are only removed and each key is deleted at most D times:

`m(x) ≤ f(x) ≤ m(x)+D`.

Since `D≤floor(N/k)`:

`0≤f(x)−m(x)≤floor(N/k)`.

This is a **deterministic additive error bound**, not a probabilistic estimate.

### 3.4. Never Missing Heavy Elements

Suppose a key x has:

`f(x)>N/k`.

If x were **absent** from the table, `m(x)=0`, so by the upper bound:

`f(x)≤D≤N/k`,

a contradiction. Hence:

`f(x)>N/k ⇒ x is in counters`.

Misra–Gries has **no false negatives** for the strict threshold `>N/k`, when implemented properly and run over the whole stream. However, it **can have false positives**.

### 3.5. Why Does the Converse Fail?

The formula states only **if heavy, then definitely a candidate**. A candidate may appear very rarely yet sit in the table because free slots remained near the end of the stream or prior groups were cancelled.

Thus:

`x is in counters` **does not imply** `f(x)>N/k`.

Confirmation requires a **frequency verification pass**.

## 4. 20-Element Example with k=3

Stream:

```text
1, 2, 1, 3, 1, 4, 1, 2, 2, 1,
5, 2, 2, 1, 6, 2, 1, 7, 2, 2
```

With `k=3`, the table holds **at most two keys**. Key steps:

| Step | Element | Action | Counters after step | D |
|---:|---:|---|---|---:|
| 1 | 1 | Insert 1 | `{1:1}` | 0 |
| 2 | 2 | Insert 2 | `{1:1,2:1}` | 0 |
| 3 | 1 | Inc 1 | `{1:2,2:1}` | 0 |
| 4 | 3 | Full, cancel | `{1:1}` | 1 |
| 5 | 1 | Inc 1 | `{1:2}` | 1 |
| 6 | 4 | Insert 4 | `{1:2,4:1}` | 1 |
| 7 | 1 | Inc 1 | `{1:3,4:1}` | 1 |
| 8 | 2 | Full, cancel | `{1:2}` | 2 |
| 9 | 2 | Insert 2 | `{1:2,2:1}` | 2 |
| 10 | 1 | Inc 1 | `{1:3,2:1}` | 2 |
| 11 | 5 | Full, cancel | `{1:2}` | 3 |
| 14 | 1 | After increments at steps 12–14 | `{1:3,2:2}` | 3 |
| 15 | 6 | Full, cancel | `{1:2,2:1}` | 4 |
| 18 | 7 | Full, cancel | `{1:2,2:1}` | 5 |
| 20 | 2 | Inc 2 | `{1:2,2:3}` | 5 |

Pass-one output:

`counters={1:2,2:3}`.

Counter sum `C=2+3=5`; D=5; N=20:

`C+kD=5+3·5=20`.

True frequencies on verification:

`f(1)=7`, `f(2)=8`.

Threshold:

`N/k=20/3≈6.6667`.

So both 1 and 2 are heavy hitters, since 7 and 8 are **greater than** 20/3.

Error bounds:

- x=1: `m(1)=2`, `2≤f(1)=7≤2+5=7`.
- x=2: `m(2)=3`, `3≤f(2)=8≤3+5=8`.

The example shows pass-one counters can be **much lower than true frequencies**, yet still identify the **exact candidate list to recheck**.

### 4.1. What If x Is Deleted from the Table?

A key x absent at table end has `m(x)=0`, so:

`f(x)≤D=5`.

Because the heavy-hitter threshold is `>20/3`, any absent key is guaranteed not heavy. That is why rechecking at most k−1 candidates suffices.

## 5. False Positives: Never Skip Verification

With `k=3`, consider the stream:

`1,2,3,4,5,6,7,8,9,10,11`.

N=11, every key appears **once**. There are no heavy hitters because:

`1≤11/3≈3.667`.

Yet pass-one Misra–Gries:

- Cancels groups `{1,2,3}`, `{4,5,6}`, `{7,8,9}`;
- Inserts the last two elements into the free slots.

Finally:

`counters={10:1,11:1}`,

with D=3 and `C+kD=2+3·3=11`.

**Both candidates are false positives**. Pass two measures true frequencies of 10 and 11 as 1 and rejects both; the true heavy-hitter output is the empty set.

### 5.1. Boundary Exactly Equal to N/k

With `k=3` and:

`1,2,3,1,2,3`,

N=6, every key appears **exactly twice**:

`f(x)=2=N/k`.

No key belongs to `H_3`, because the definition requires **`>`**, not **`≥`**. Misra–Gries may return an empty table, which **violates no guarantee**.

### 5.2. Why Not Filter Using m(x)>N/k?

In the N=20 example, m(1)=2 and m(2)=3, both below 6.667 even though both keys' true frequencies exceed the threshold. Filtering by **MG counters** at this stage can wrongly drop heavy hitters. Filter only after obtaining **exact counts in pass two**.

### 5.3. Case with No Heavy Hitters

The algorithm is not required to return at least one key. A nearly uniform stream may have no element exceeding N/k; the correct output must be **the empty set**.

## 6. Pass Two: Exact Frequency Verification

After pass one, the table holds ≤k−1 candidate keys. Create `exactCounts` initialized to 0 **for those keys only**, then re-read the entire stream:

```text
candidates := keys(MisraGries(stream, k).counters)
exactCounts := map(candidate -> 0)

for each x in the replayed stream:
    if x is in exactCounts:
        exactCounts[x] := exactCounts[x] + 1

heavyHitters := {
    (x, exactCounts[x])
    for x in candidates
    if exactCounts[x] > n / k
}
```

Pass two returns:

- **The exact set** of elements with frequency `>n/k`.
- **Exact frequencies** of those returned elements.
- Without needing a counting table for all U keys.

### 6.1. Proof of Exact Output

**No omissions:** Every heavy hitter is proved to appear in pass one's candidate list. Pass two counts all occurrences of candidates accurately, so every heavy hitter clears the threshold and is kept.

**No false inclusions:** Each candidate is kept only if its true frequency measured in pass two is `>n/k`. Thus no false positives remain.

Combining both directions proves the output set is **exact**.

### 6.2. Requires a Re-Readable Source

If the input is a log file or database table that can be rescanned, the extra pass cost is often acceptable.

If the input is a stream passing **once without storage/replay**, you cannot label an MG-derived `exactCount` variable as "exact." Another mechanism is needed: storing events, a replayable log pipeline, a batched second pass, or accepting approximate results and error intervals.

### 6.3. Do Not Verify Against Different Data

Both passes must inspect **the exact same multiset of events** from a single snapshot:

- If a log receives additions/deletions between passes, N, candidates, and exact frequencies may diverge.
- A checkpoint/snapshot, start–end offsets, or a fixed batch boundary is required.
- If order changes **without adding/removing** events, exact frequencies remain unchanged; MG counters and candidate lists **may change**, while the no-miss guarantee still holds.

### 6.4. Accumulating Exact Counts

In the Java `int[]` demo, each key's frequency is ≤ array length; `long` is still used to model long-stream APIs. In real systems, prevent counter overflow and ensure threshold comparisons use exact integer arithmetic rather than unnecessary floating-point division.

## 7. Java 17 — Full Two-Pass Misra–Gries

Save as **MisraGriesTwoPassDemo.java**:

```java
import java.util.Iterator;
import java.util.Map;
import java.util.TreeMap;

public class MisraGriesTwoPassDemo {
    record Summary(int k, long length, long cancellations,
                   TreeMap<Integer, Long> counters) {}

    static Summary firstPass(int[] stream, int k) {
        if (stream == null || k < 2) {
            throw new IllegalArgumentException("k must be >= 2");
        }
        TreeMap<Integer, Long> counters = new TreeMap<>();
        long deletedGroups = 0;

        for (int x : stream) {
            if (counters.containsKey(x)) {
                counters.put(x, counters.get(x) + 1);
            } else if (counters.size() < k - 1) {
                counters.put(x, 1L);
            } else {
                Iterator<Map.Entry<Integer, Long>> it =
                        counters.entrySet().iterator();
                while (it.hasNext()) {
                    Map.Entry<Integer, Long> item = it.next();
                    long updated = item.getValue() - 1;
                    if (updated == 0) it.remove();
                    else item.setValue(updated);
                }
                deletedGroups++;
            }
        }
        return new Summary(k, stream.length, deletedGroups, counters);
    }

    static TreeMap<Integer, Long> exactCandidateCounts(
            int[] stream, Summary summary) {
        TreeMap<Integer, Long> exact = new TreeMap<>();
        for (int key : summary.counters().keySet()) {
            exact.put(key, 0L);
        }
        for (int x : stream) {
            if (exact.containsKey(x)) {
                exact.put(x, exact.get(x) + 1);
            }
        }
        return exact;
    }

    static TreeMap<Integer, Long> verifiedHeavyHitters(
            int[] stream, Summary summary) {
        TreeMap<Integer, Long> exact =
                exactCandidateCounts(stream, summary);
        long threshold = summary.length() / summary.k();
        exact.entrySet().removeIf(e -> e.getValue() <= threshold);
        return exact;
    }

    static boolean massInvariant(Summary summary) {
        long stored = 0;
        for (long count : summary.counters().values()) stored += count;
        return summary.length()
                == stored + (long) summary.k() * summary.cancellations();
    }

    public static void main(String[] args) {
        int[] stream = {
            1, 2, 1, 3, 1, 4, 1, 2, 2, 1,
            5, 2, 2, 1, 6, 2, 1, 7, 2, 2
        };
        Summary s = firstPass(stream, 3);

        System.out.println("length=" + s.length() + ", k=" + s.k());
        System.out.println("first pass counters=" + s.counters());
        System.out.println("cancellations=" + s.cancellations());
        System.out.println("mass invariant=" + massInvariant(s));
        System.out.println("exact candidate counts="
                + exactCandidateCounts(stream, s));
        System.out.println("verified heavy hitters="
                + verifiedHeavyHitters(stream, s));

        int[] allDistinct = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11};
        Summary falsePositive = firstPass(allDistinct, 3);
        System.out.println("false-positive candidates="
                + falsePositive.counters());
        System.out.println("false-positive verified="
                + verifiedHeavyHitters(allDistinct, falsePositive));

        int[] boundary = {1, 2, 3, 1, 2, 3};
        System.out.println("strict threshold boundary="
                + verifiedHeavyHitters(boundary, firstPass(boundary, 3)));
        System.out.println("empty stream candidates="
                + firstPass(new int[0], 3).counters());

        boolean invalidKRejected = false;
        try {
            firstPass(stream, 1);
        } catch (IllegalArgumentException ex) {
            invalidKRejected = true;
        }
        System.out.println("invalid k rejected=" + invalidKRejected);
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 MisraGriesTwoPassDemo.java
java MisraGriesTwoPassDemo
```

Expected stdout:

```text
length=20, k=3
first pass counters={1=2, 2=3}
cancellations=5
mass invariant=true
exact candidate counts={1=7, 2=8}
verified heavy hitters={1=7, 2=8}
false-positive candidates={10=1, 11=1}
false-positive verified={}
strict threshold boundary={}
empty stream candidates={}
invalid k rejected=true
```

### 7.1. Why Use TreeMap?

The example prints in ascending ID order so stdout is deterministic across runs. MG needs only a key→count map; in production a `HashMap` can give O(1) average access, keeping in mind the cost of iterating all counters during cancellation.

### 7.2. Threshold Formula in Code

Exact count `f(x)` is an integer. Condition:

`f(x)>N/k`,

is equivalent to:

`f(x)>floor(N/k)`.

Java `long threshold=N/k` performs integer division when N≥0, k≥2, so filtering `count>threshold` matches the strict definition.

### 7.3. Never Derive N from Counter Counts

N is the **original stream element count**, not the sum of remaining counters and not the number of distinct keys. In the example N=20 whereas counters sum to only 5.

## 8. Algorithm Edge Cases

### 8.1. k=2: Strict Majority

With k=2, only one counter is maintained. MG becomes a Boyer–Moore-style majority vote variant to **find a candidate** appearing >N/2 times.

Example:

`9,2,9,3,9,9,5`.

N=7, key 9 appears 4 times (>3.5). Pass one keeps candidate 9, yet pass two still needs to count **exact 4** to verify majority.

A majority candidate does not mean data truly has a majority; if no key appears >N/2, pass one may still leave a candidate.

### 8.2. k>N

When k>N, the table has at least N available slots, so no cancellation ever occurs, D=0. Every appearing key is stored with its **exact frequency**.

Since `N/k<1`, every key appearing at least once satisfies `f(x)>N/k`. Pass two is mathematically unnecessary in this case, though the two-pass API still yields the right answer.

### 8.3. N=0

An empty stream has no heavy hitters. D=0, counters empty, pass-two result empty. Do not divide by N to compute frequency ratios and cause division by 0.

### 8.4. Invalid k

The standard implementation here requires k≥2. `k=1` would give a 0-counter budget and threshold >N; there are no heavy hitters, yet it clashes with normal full-table logic. Reject `k<2` rather than silently altering semantics.

### 8.5. Negative Keys, 0, and Strings

MG does not require keys to be positive or numeric. Negative numbers, 0, strings, and arbitrary IDs are all valid, provided equality and key storage behave consistently. Whether `null` is supported is a decision of the map structure and API contract.

### 8.6. Highly Skewed Data or All Distinct Keys

A very frequent element will not be evicted from the final table if f>N/k. Conversely, if all keys are distinct, the exact result is empty (unless k>N), yet pass one's table may hold up to k−1 trailing keys — false-positive candidates.

## 9. Time and Space Complexity

Let N be stream length and k≥2.

**Memory:** at most k−1 keys/counters, O(k) stored entries. Second-pass table is also O(k). If keys are variable-length strings, also account for memory storing the **keys themselves**, not just counter counts.

**Time with HashMap:** increment/insert is normally O(1) expected; when full on a new key, decrementing all k−1 counters takes O(k). Yet each cancellation requires k contributing elements per invariant `D≤N/k`, so total cost across **all decrement rounds** is O(kD)=O(N). Thus it can be analyzed as **amortized O(N) expected** given suitable hashing and unit counter updates.

**Time with TreeMap in Java demo:** each lookup/insert/delete costs O(log k), plus O(k) scan per cancellation. Total O(N log k+N) typical operations assuming O(1) key comparison. Do not call it `O(1)` worst-case per event because cancellation events can scan the whole table.

**Pass two:** O(N) expected lookups with `HashMap`, or O(N log k) with `TreeMap`; plus O(k) to filter. If reading from disk, two-pass I/O throughput may dominate cost.

### 9.1. Two Passes Does Not Mean Holding the Whole Stream in Memory

A true streaming implementation scans a file or replayable source twice without loading all events into an array. The Java demos use `int[]` for reproducible stdout and test oracles; the **algorithm** itself holds only O(k) memory, though the **demo if counting the input array** naturally occupies O(N).

### 9.2. If k Is Very Large

When k approaches N, the table can store many keys, approaching a histogram. Choosing k is a trade-off between memory and detection threshold; there is no single "right" k for every application.

### 9.3. Cost of Non-Integer Keys

With long string keys, hashing/comparison can depend on key length; keeping keys in a map allocates memory and adds GC pressure. An algorithm guarantee on **counter count** does not prove string processing time is O(1).

## 10. Using Parameter k to Set the Target Threshold

From the guarantee:

`f(x)>N/k ⇒ x is a candidate`.

To capture every key accounting for **more than fraction φ** of the stream, with 0<φ<1, choose k so that:

`1/k≤φ`.

A safe choice is `k=ceil(1/φ)` (and at least 2). Whenever `f(x)>φN`, we have `f(x)>N/k`, so MG misses none.

### 10.1. When ≥ Is Required Instead of >

If a problem wants keys with:

`f(x)≥φN`,

keys sitting right on the threshold could be dropped when `1/k=φ`. Choose a larger k so `1/k<φ`, or express the integer threshold `T` explicitly and ensure:

`T>N/k`.

The second-pass filter must apply **the condition the application actually needs**, never defaulting to `>N/k` if the target changed.

### 10.2. Must n Be Known in Advance?

MG does not need to know N before running pass one. Just increment `N` on each element. Only at stream end is N used for thresholding and filtering.

If the source runs infinitely with no boundary, "frequency >N/k" must define N over a specific epoch, batch, prefix, or window.

### 10.3. Confidence Level: Deterministic, Not Probabilistic

Misra–Gries needs no random seed and no random hash to prove no false negatives. Final counters depend on order, yet the inclusion guarantee holds for **every permutation** of the same multiset.

## 11. Merging Partitions: Misra–Gries Forms a Mergeable Sketch

In distributed systems, streams are often split into contiguous chunks or disjoint partitions:

`S=S_A ⧺ S_B`.

Each worker can run MG with the **same k** and emit a sketch consisting of:

- `(key, counter)` list of at most k−1 items.
- Event count `N_A` or `N_B` for that shard.
- Error budget `D_A` or `D_B`.

To build a combined sketch:

1. Sum counters for matching keys across both tables.
2. While the remaining key count is **≥k**, choose `δ` as the smallest positive counter currently present.
3. Subtract δ from **all currently present keys** and remove keys hitting 0.
4. Add δ to cancellation budget D.
5. Repeat until at most k−1 keys remain.

**Note:** With this merge version, a step may decrement **m≥k keys** simultaneously rather than exactly k keys; equality `N=C+kD` need not hold anymore. However, the deterministic bounds remain valid.

### 11.1. Why Does Merging Never Miss Heavy Hitters?

Each shard's sketch satisfies:

`m_A(x)≤f_A(x)≤m_A(x)+D_A`,

`m_B(x)≤f_B(x)≤m_B(x)+D_B`.

After adding both maps:

`m_A(x)+m_B(x) ≤ f_A(x)+f_B(x) ≤ m_A(x)+m_B(x)+D_A+D_B`.

Each subtraction of δ across m≥k distinct keys reduces **each key's** counter by at most δ, while reducing the **sum of counters** by at least `kδ`. Adding δ to budget D preserves:

`m(x)≤f(x)≤m(x)+D`,

and always maintains:

`kD≤N`.

Thus every key with `f(x)>N/k` must still appear in the merged sketch. This is why proper merging can select **global candidates**.

### 11.2. Equality N=C+kD Relaxes to an Inequality

In a sketch produced by single-stream MG:

`N=C+kD`.

After merging, only:

`C+kD≤N`

is guaranteed, because subtracting δ across m>k keys removes **mδ** counter units, more than kδ. Do not use the single-stream equality test to reject a valid merged sketch.

### 11.3. Merged Results Need Not Match Sequential Results

Running single-pass MG on `S_A ⧺ S_B` vs. merging two sketches can yield **different counters**. Both can be valid as long as error bounds hold and no heavy hitter is missed.

Never assert `mergedCounters.equals(directCounters)` as a general correctness test. The right tests are:

- Key count ≤k−1.
- `kD≤N`.
- For all keys: `m(x)≤f(x)≤m(x)+D`.
- Every true key with `f(x)>N/k` remains in the table.
- After global verification, the heavy-hitter set is **identical**.

### 11.4. Requires Disjoint Partitions and Replay Source

If two workers process **overlapping** regions without deduplicating events, total N and frequencies get double-counted. If regions omit events, results no longer reflect the original stream. Sketch merging cannot fix partitioning or snapshot bugs.

### 11.5. Merging Many Partitions

Merging can be arranged in a tree. Each internal node receives sketches `(N,D,counters)` from two children and produces a new sketch. Because each step preserves the bounds, the whole tree retains the guarantee, given the same k and no double-counted data. The second pass must recount candidates across **all partitions** and sum exact counts.

## 12. Java 17 — Sketch Merging and Global Verification

Save **MisraGriesMergeDemo.java**:

```java
import java.util.Iterator;
import java.util.Map;
import java.util.TreeMap;

public class MisraGriesMergeDemo {
    record Summary(int k, long n, long budget,
                   TreeMap<Integer, Long> counters) {}

    static Summary sketch(int[] stream, int k) {
        if (stream == null || k < 2) {
            throw new IllegalArgumentException("Invalid input");
        }
        TreeMap<Integer, Long> c = new TreeMap<>();
        long d = 0;

        for (int x : stream) {
            if (c.containsKey(x)) {
                c.put(x, c.get(x) + 1);
            } else if (c.size() < k - 1) {
                c.put(x, 1L);
            } else {
                Iterator<Map.Entry<Integer, Long>> it =
                        c.entrySet().iterator();
                while (it.hasNext()) {
                    Map.Entry<Integer, Long> e = it.next();
                    long next = e.getValue() - 1;
                    if (next == 0) it.remove();
                    else e.setValue(next);
                }
                d++;
            }
        }
        return new Summary(k, stream.length, d, c);
    }

    static Summary merge(Summary a, Summary b) {
        if (a.k() != b.k()) {
            throw new IllegalArgumentException("Different k");
        }

        TreeMap<Integer, Long> c = new TreeMap<>(a.counters());
        for (Map.Entry<Integer, Long> e : b.counters().entrySet()) {
            c.merge(e.getKey(), e.getValue(), Long::sum);
        }
        long budget = a.budget() + b.budget();

        while (c.size() >= a.k()) {
            long minimum = Long.MAX_VALUE;
            for (long count : c.values()) {
                minimum = Math.min(minimum, count);
            }

            Iterator<Map.Entry<Integer, Long>> it =
                    c.entrySet().iterator();
            while (it.hasNext()) {
                Map.Entry<Integer, Long> e = it.next();
                long next = e.getValue() - minimum;
                if (next == 0) it.remove();
                else e.setValue(next);
            }
            budget += minimum;
        }
        return new Summary(a.k(), a.n() + b.n(), budget, c);
    }

    static TreeMap<Integer, Long> verify(
            int[] replay, Summary s) {
        TreeMap<Integer, Long> exact = new TreeMap<>();
        for (int x : s.counters().keySet()) exact.put(x, 0L);
        for (int x : replay) {
            if (exact.containsKey(x)) {
                exact.put(x, exact.get(x) + 1);
            }
        }
        exact.entrySet().removeIf(
                e -> e.getValue() <= s.n() / s.k());
        return exact;
    }

    static boolean boundsHold(int[] all, Summary s) {
        TreeMap<Integer, Long> truth = new TreeMap<>();
        for (int x : all) truth.merge(x, 1L, Long::sum);

        long sum = 0;
        for (long count : s.counters().values()) sum += count;
        if (s.counters().size() >= s.k()
                || sum + (long) s.k() * s.budget() > s.n()) {
            return false;
        }
        for (Map.Entry<Integer, Long> e : truth.entrySet()) {
            long estimate = s.counters()
                    .getOrDefault(e.getKey(), 0L);
            if (estimate > e.getValue()
                    || e.getValue() > estimate + s.budget()) {
                return false;
            }
        }
        return true;
    }

    static int[] concat(int[] a, int[] b) {
        int[] all = new int[a.length + b.length];
        System.arraycopy(a, 0, all, 0, a.length);
        System.arraycopy(b, 0, all, a.length, b.length);
        return all;
    }

    public static void main(String[] args) {
        int[] left = {1, 2, 1, 3, 1, 2, 1, 4, 1, 2};
        int[] right = {2, 2, 5, 1, 2, 2, 1, 6, 2, 2};
        int[] all = concat(left, right);

        Summary a = sketch(left, 3);
        Summary b = sketch(right, 3);
        Summary merged = merge(a, b);
        Summary direct = sketch(all, 3);

        System.out.println("left counters=" + a.counters());
        System.out.println("right counters=" + b.counters());
        System.out.println("merged counters=" + merged.counters());
        System.out.println("merged error budget=" + merged.budget());
        System.out.println("merged exact heavy=" + verify(all, merged));
        System.out.println("direct exact heavy=" + verify(all, direct));
        System.out.println("merged bounds hold=" + boundsHold(all, merged));

        int[] p = {1, 1, 2, 2};
        int[] q = {3, 3, 4, 4};
        Summary pruned = merge(sketch(p, 3), sketch(q, 3));
        System.out.println("pruned merged counters=" + pruned.counters());
        System.out.println("pruned merge budget=" + pruned.budget());
        System.out.println("pruned heavy="
                + verify(concat(p, q), pruned));

        boolean mismatchRejected = false;
        try {
            merge(a, sketch(right, 4));
        } catch (IllegalArgumentException ex) {
            mismatchRejected = true;
        }
        System.out.println("different k rejected=" + mismatchRejected);
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 MisraGriesMergeDemo.java
java MisraGriesMergeDemo
```

Expected stdout:

```text
left counters={1=3, 2=1}
right counters={2=4}
merged counters={1=3, 2=5}
merged error budget=4
merged exact heavy={1=7, 2=9}
direct exact heavy={1=7, 2=9}
merged bounds hold=true
pruned merged counters={}
pruned merge budget=2
pruned heavy={}
different k rejected=true
```

### 12.1. Reduction Example When Union Has Four Keys

The first sketch keeps `{1:2,2:2}`, the second `{3:2,4:2}`; their union has four keys when k=3. Taking min=2 and subtracting from all four keys empties the table; budget D increases by 2.

Across the 8-element total stream, each key appears 2 times. Threshold `8/3≈2.667`, so there truly are **no heavy hitters**. Empty sketch and budget 2 are valid: `f(x)=2≤D`.

Here `N=8`, `C=0`, `kD=3·2=6`, so `C+kD=6<8`; this is why merged sketches use an **inequality** rather than unit MG's equality invariant.

### 12.2. What the Demo Does Not Promise

Merging applies only for matching k and **non-overlapping** data partitions. If using `long` with totals exceeding representable range, check overflow or use big integers. The sample code is a didactic implementation, not a production streaming engine checking partition metadata, snapshot transactions, or deduplication.

## 13. Independent Testing: Against True Histogram on Small Streams

A strong way to test MG is generating exhaustively enumerable streams and building a `truth` histogram. Never use MG's own counters as the oracle.

For each stream check:

1. `counters.size()≤k−1`.
2. Every remaining counter is positive.
3. For direct MG: `N=sumCounters+kD`.
4. For merged: `sumCounters+kD≤N`.
5. For every true key x: `m(x)≤f(x)≤m(x)+D`.
6. If `f(x)>N/k`, x must be in the table.
7. After recount, the heavy hitters set **equals** the histogram filtered by `f(x)>N/k`.
8. Test streams with no heavy hitters, k=2, k>N, N=0, negative keys, streams with popular items at start/middle/end, and random shuffles.
9. For merge, test split points 0 and N, and multiple disjoint segments.
10. For immutable data, compare exact results between direct and merged — even though counters may differ.

A test checking only "counters smaller than N" is very weak; it misses soundness, completeness, and second-pass verification bugs.

## 14. Java 17 — Randomized Oracle Verification Suite

The program below generates **2,500 seeded deterministic streams**, each with N from 0 to 74, k from 2 to 10, negative/positive keys, and skewed occurrences. For each stream, it builds the **exact histogram** and cross-checks:

- Direct MG.
- MG on two halves followed by merge.
- Recounting candidates over the whole stream.
- All error bounds and strict thresholds.

Save **MisraGriesOracleDemo.java**:

```java
import java.util.Arrays;
import java.util.Iterator;
import java.util.Map;
import java.util.Random;
import java.util.TreeMap;

public class MisraGriesOracleDemo {
    record Sketch(int k, long n, long budget,
                  TreeMap<Integer, Long> counts) {}

    static Sketch direct(int[] input, int k) {
        if (input == null || k < 2) {
            throw new IllegalArgumentException("Invalid input");
        }
        TreeMap<Integer, Long> counts = new TreeMap<>();
        long d = 0;

        for (int x : input) {
            if (counts.containsKey(x)) {
                counts.put(x, counts.get(x) + 1);
            } else if (counts.size() < k - 1) {
                counts.put(x, 1L);
            } else {
                Iterator<Map.Entry<Integer, Long>> it =
                        counts.entrySet().iterator();
                while (it.hasNext()) {
                    Map.Entry<Integer, Long> e = it.next();
                    long next = e.getValue() - 1;
                    if (next == 0) it.remove();
                    else e.setValue(next);
                }
                d++;
            }
        }
        return new Sketch(k, input.length, d, counts);
    }

    static Sketch merge(Sketch a, Sketch b) {
        if (a.k() != b.k()) {
            throw new IllegalArgumentException("Different k");
        }
        TreeMap<Integer, Long> counts = new TreeMap<>(a.counts());
        for (Map.Entry<Integer, Long> e : b.counts().entrySet()) {
            counts.merge(e.getKey(), e.getValue(), Long::sum);
        }
        long d = a.budget() + b.budget();

        while (counts.size() >= a.k()) {
            long min = Long.MAX_VALUE;
            for (long v : counts.values()) min = Math.min(min, v);

            Iterator<Map.Entry<Integer, Long>> it =
                    counts.entrySet().iterator();
            while (it.hasNext()) {
                Map.Entry<Integer, Long> e = it.next();
                long next = e.getValue() - min;
                if (next == 0) it.remove();
                else e.setValue(next);
            }
            d += min;
        }
        return new Sketch(a.k(), a.n() + b.n(), d, counts);
    }

    static TreeMap<Integer, Long> histogram(int[] input) {
        TreeMap<Integer, Long> truth = new TreeMap<>();
        for (int x : input) truth.merge(x, 1L, Long::sum);
        return truth;
    }

    static TreeMap<Integer, Long> expectedHeavy(
            TreeMap<Integer, Long> truth, int n, int k) {
        TreeMap<Integer, Long> hits = new TreeMap<>();
        for (Map.Entry<Integer, Long> e : truth.entrySet()) {
            if (e.getValue() > n / k) {
                hits.put(e.getKey(), e.getValue());
            }
        }
        return hits;
    }

    static TreeMap<Integer, Long> replayHeavy(
            int[] input, Sketch sketch) {
        TreeMap<Integer, Long> exactCandidates = new TreeMap<>();
        for (int key : sketch.counts().keySet()) {
            exactCandidates.put(key, 0L);
        }
        for (int x : input) {
            if (exactCandidates.containsKey(x)) {
                exactCandidates.put(x, exactCandidates.get(x) + 1);
            }
        }
        exactCandidates.entrySet().removeIf(
                e -> e.getValue() <= sketch.n() / sketch.k());
        return exactCandidates;
    }

    static void check(int[] input, Sketch sketch,
                      boolean shouldHaveEquality) {
        if (sketch.counts().size() >= sketch.k()
                || sketch.n() != input.length) {
            throw new AssertionError("Sketch shape/length");
        }

        long mass = 0;
        for (long value : sketch.counts().values()) {
            if (value <= 0) throw new AssertionError("Nonpositive count");
            mass += value;
        }
        long represented = mass + (long) sketch.k() * sketch.budget();
        if (represented > sketch.n()) {
            throw new AssertionError("Invalid error budget");
        }
        if (shouldHaveEquality && represented != sketch.n()) {
            throw new AssertionError("Direct mass invariant");
        }

        TreeMap<Integer, Long> truth = histogram(input);
        for (Map.Entry<Integer, Long> e : truth.entrySet()) {
            long estimate = sketch.counts()
                    .getOrDefault(e.getKey(), 0L);
            long exact = e.getValue();
            if (estimate > exact
                    || exact > estimate + sketch.budget()) {
                throw new AssertionError("Frequency error bound");
            }
            if (exact > input.length / sketch.k()
                    && !sketch.counts().containsKey(e.getKey())) {
                throw new AssertionError("Missed heavy hitter");
            }
        }

        if (!replayHeavy(input, sketch).equals(
                expectedHeavy(truth, input.length, sketch.k()))) {
            throw new AssertionError("Wrong verified hitters");
        }
    }

    public static void main(String[] args) {
        Random random = new Random(4902026L);
        final int tests = 2500;

        for (int t = 0; t < tests; t++) {
            int n = random.nextInt(75);
            int k = 2 + random.nextInt(9);
            int[] input = new int[n];

            for (int i = 0; i < n; i++) {
                // Some streams have a strongly repeated key.
                input[i] = random.nextInt(5) == 0
                        ? 42 : random.nextInt(31) - 15;
            }

            Sketch one = direct(input, k);
            check(input, one, true);

            int cut = random.nextInt(n + 1);
            int[] left = Arrays.copyOfRange(input, 0, cut);
            int[] right = Arrays.copyOfRange(input, cut, n);
            Sketch combined = merge(direct(left, k), direct(right, k));
            check(input, combined, false);
        }

        int[] noisy = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11};
        Sketch spurious = direct(noisy, 3);
        if (spurious.counts().isEmpty()
                || !replayHeavy(noisy, spurious).isEmpty()) {
            throw new AssertionError("False-positive example");
        }

        int[] boundary = {1, 2, 3, 1, 2, 3};
        if (!replayHeavy(boundary, direct(boundary, 3)).isEmpty()) {
            throw new AssertionError("Strict threshold");
        }

        int[] tiny = {7, 8, 7};
        if (direct(tiny, 9).budget() != 0) {
            throw new AssertionError("k > n");
        }

        System.out.println("random cases passed=" + tests);
        System.out.println("direct bounds passed=true");
        System.out.println("merge bounds passed=true");
        System.out.println("verified frequencies passed=true");
        System.out.println("false-positive example passed=true");
        System.out.println("strict boundary passed=true");
        System.out.println("k greater than n passed=true");
    }
}
```

Run:

```bash
javac -encoding UTF-8 MisraGriesOracleDemo.java
java MisraGriesOracleDemo
```

Stdout when all invariants hold:

```text
random cases passed=2500
direct bounds passed=true
merge bounds passed=true
verified frequencies passed=true
false-positive example passed=true
strict boundary passed=true
k greater than n passed=true
```

If any check detects a counterexample, the program throws `AssertionError` instead of printing `passed=true`.

### 14.1. Tests Catch Implementation Bugs, Not Replace Theorems

Testing 2,500 small streams cannot prove the algorithm correct for **all streams**. The invariant and error-bound proofs in Sections 3 and 11 provide the mathematical guarantee. The oracle catches coding bugs such as wrong threshold signs, forgetting to consume x during cancellation, deleting counters prematurely, or losing candidates during merges.

### 14.2. Note the Oracle's Cost

Building the full histogram and storing the input array takes O(U+N) memory in the **test harness**, not the memory MG needs in production. Do not add brute-force/ground-truth harness space to the sketch's main memory requirement.

## 15. How Can Second-Pass Cost Be Reduced?

### 15.1. Replayable Source

The most direct and verifiable way:

1. Scan file pass 1 with MG.
2. Retain ≤k−1 candidates.
3. Scan file pass 2, counting exact candidate frequencies.
4. Return `(key, exactCount)` exceeding the threshold.

This is a two-pass algorithm with O(k) auxiliary memory and linear/amortized time in N.

### 15.2. Checkpointed Log Storage

An online service can write an event log with offsets; to compute epoch statistics, fix `[offsetStart,offsetEnd)` and replay that range. Duplicate-event and data-mutation policies must be specified clearly.

### 15.3. Parallel Exact Counting by Partition

In a distributed stream, after receiving the **global** candidate set, each worker can count candidates exactly within its own partition; a reducer sums results. The requirement is that partitions are **disjoint** and cover the exact snapshot.

### 15.4. Without Replay

If there is no replay mechanism or extra memory for exact histograms, a suitable output is:

`(key, estimatedCount, lowerBound, upperBound)`,

with:

`lowerBound=m(x)`, `upperBound=m(x)+D`.

Do not name a field `exactCount` for an MG estimate. If only candidate detection is needed, one pass suffices; if the contract requires **exact** frequencies, the data architecture must support it.

## 16. Weighted Streams, Event Aggregation, and Negative Updates

### 16.1. Positive Weighted Events

An event `(x,w)` with positive integer w can be viewed as **w occurrences of x**. Expanding the stream by repeating x w times and running MG is valid by definition yet too slow when w is large.

**Weighted Misra–Gries** algorithms process positive mass on a key in batches and subtract an appropriate minimum. To preserve guarantees, weighted update rules and budget D must be designed consistently, rather than simply adding `w` to an existing counter and skipping the full-table case.

### 16.2. Distinguishing Event-Count Frequency from Total-Weight Frequency

If a stream consists of `(x,w)`, one can ask for:

- Number of **events** with key x.
- Total **weight** of events with key x.

These two notions of heavy hitters **differ**. State explicitly whether the denominator is `N` or total weight `W`.

### 16.3. Deletions Not Supported in Insertion-Only MG

Standard MG here handles **insertion-only** streams where each update is one occurrence. With negative updates, event retractions, or sliding windows where old events expire, one cannot simply do `counter[x]--` and preserve the old proof. Previously cancelled events are no longer stored to invert accurately.

Other structures for turnstile streams or bucketed/epoch window management with sketch rebuilding can be used, depending on required guarantees.

### 16.4. Sliding Window

"Heavy hitters in the **most recent W events**" differs from heavy hitters over the **entire prefix**. If a key was once popular yet hasn't appeared for a long time, a cumulative sketch does not automatically evict its old influence.

Sliding-window algorithms, window replay, or appropriately analyzed segmentation/compaction are required. Never call full-stream MG a sliding-window MG.

## 17. Misra–Gries vs. Related Algorithms

| Algorithm | Typical goal | Counter meaning |
|---|---|---|
| **Boyer–Moore majority vote** | Candidate >N/2 | k=2, needs verification pass |
| **Misra–Gries** | All candidates >N/k | ≤k−1 counters, **lower estimate** with additive error ≤N/k |
| **Space-Saving** | Approximate heavy hitters/top-k | Usually replaces smallest-counter key, distinct error structure |
| **Count-Min Sketch** | Point-frequency estimates for many keys | Usually **overestimate** guarantee with probability depending on width/depth and update model |
| **Full histogram** | Exact frequency of every key | O(U) memory |
| **Reservoir sampling** | Representative stream sample | Does not guarantee finding all >N/k keys |
| **Lossy Counting** | Frequent items within preset error | Buckets and pruning with distinct bounds |

Never swap proofs across these algorithms. In particular, MG does not use Space-Saving's "replace smallest counter and set to min+1"; Count-Min does not automatically give **exact frequencies** even with large counters.

### 17.1. Heavy Hitters Differ from Largest Top-k

The `f(x)>N/k` problem uses an **absolute threshold relative to N**. The **top-k keys** problem asks for the k most popular keys even when all frequencies are very low and close. MG with k−1 counters does not guarantee returning **k top-k keys** by rank, especially if keys all have frequency ≤N/k.

### 17.2. Event Frequency Is Not an IID Probability Rate

MG assumes no IID events, needs no stationary distribution, and needs no random data. It gives a worst-case guarantee for an **arbitrary sequence**.

## 18. Common Implementation and Reasoning Mistakes

### Mistake 1 — Keeping k counters while claiming the k−1 guarantee

Thresholds and proofs depend on counter budget; stay consistent.

### Mistake 2 — Treating MG counters as exact frequencies

Counters were reduced by group cancellations; usually smaller than f(x).

### Mistake 3 — Filtering by `m(x)>N/k` before recounting

Can discard true heavy hitters whose m(x) is lower than f(x).

### Mistake 4 — Skipping pass two while calling output the exact heavy-hitter list

Pass one gives only a **candidate superset**.

### Mistake 5 — Forgetting to check false-positive candidates

In stream 1..11 with k=3, both final candidates are non-heavy.

### Mistake 6 — Using `>=N/k` for definition `>N/k`

Keys sitting right on the threshold do not qualify as heavy.

### Mistake 7 — Misunderstanding integer division

For integer frequencies, `f>N/k` equals `f>floor(N/k)`; not `f>=floor(N/k)`.

### Mistake 8 — Using counter sum instead of stream length N

In the 20-event example, counters sum to only 5; 5 cannot be used as the denominator.

### Mistake 9 — Inserting x with counter 1 before decrementing when full

Breaks the valid k-key cancellation rule and can exceed the counter limit.

### Mistake 10 — Decrementing only one counter in case 3

Breaks the k-distinct-key cancellation proof.

### Mistake 11 — Not removing counters hitting 0

Leaving zero keys occupies slots, distorting capacity and leaving dead candidates.

### Mistake 12 — Allowing negative counters

The invariant of surviving counters is **nonnegative**; stored keys must have positive counts.

### Mistake 13 — Incrementing D wrongly

Each time a full table meets an absent key, D increments only **once** in unit MG, even though k−1 counters are decremented.

### Mistake 14 — Claiming m(x)=f(x)−D for every key

The true bound is `f(x)−D≤m(x)≤f(x)`; a key need not be cancelled in **every** group.

### Mistake 15 — Forgetting the proof that evicted keys have f(x)≤D

This is the core guaranteeing no false negatives.

### Mistake 16 — Concluding no heavy hitters exist because the table emptied mid-stream

Heavy keys appearing later can still enter and stay in the final table.

### Mistake 17 — Testing only one data ordering

Candidates/counters depend on order; the guarantee must hold over all permutations.

### Mistake 18 — Forgetting k=2

That is the majority vote case; still requires recounting.

### Mistake 19 — Forgetting k>N

When the table is wide enough, D=0 and counts are exact; code must not hit division by 0 or absurd allocations.

### Mistake 20 — Not handling N=0

Empty streams must return empty, without dividing occurrence counts by 0.

### Mistake 21 — Allowing k=1 without clear semantics

The standard version takes k≥2; validate to prevent negative/zero-capacity tables.

### Mistake 22 — Ignoring memory for variable-length keys

O(k) entries does not guarantee O(k) bytes if keys are arbitrarily long strings.

### Mistake 23 — Claiming O(1) worst-case for every update

Full+unseen scans O(k) counters; total/amortized analysis explains good overall speed.

### Mistake 24 — Claiming `HashMap` is deterministic O(1) worst-case in all cases

Hashing relies on hash-function and data assumptions; avoid overstating guarantees.

### Mistake 25 — Forgetting recount must read the **exact same snapshot**

Two passes over two different data versions yield wrong answers.

### Mistake 26 — Merging sketches by combining key lists without reducing back to k−1

Table can exceed memory limits and lack error analysis.

### Mistake 27 — Merging counters while dropping each partition's budget D

Breaks `f≤m+D` for the combined stream.

### Mistake 28 — Enforcing `N=C+kD` on merged sketches where m>k keys were decremented

After merging, only `C+kD≤N` is guaranteed.

### Mistake 29 — Requiring merged counters to equal direct counters

Two sketches can differ yet both satisfy the bounds and yield the same exact heavy set after recounting.

### Mistake 30 — Merging overlapping partitions

Double-counts data and corrupts global frequencies.

### Mistake 31 — Merging sketches with different k without adapting guarantees

The demo merge requires identical k; do not merge arbitrarily.

### Mistake 32 — Ignoring counter/N overflow

Long streams should use sufficiently wide integers and safe addition checks.

### Mistake 33 — Mixing weighted frequency with event count

One occurrence of weight 100 is not 100 events if the query counts **events**.

### Mistake 34 — Using insertion-only MG for deletion events

Past cancellations cannot be inverted by decrementing current counters.

### Mistake 35 — Calling full-history heavy hitters sliding-window heavy hitters

Windows must be explicitly defined and maintained.

### Mistake 36 — Calling heavy-hitter detection exact top-k ranking

Threshold >N/k does not guarantee returning top-k keys below the threshold.

### Mistake 37 — Taking random tests as a worst-case proof

Oracles catch bugs; the cancellation invariant proves the guarantee for all streams.

### Mistake 38 — Not testing boundary cases exactly equal to threshold

Wrongly using `>=` accepts keys of frequency N/k, violating the definition.

### Mistake 39 — Relying on `HashMap` iteration order for expected stdout

`HashMap` order is not a stable API; the demo uses `TreeMap` for deterministic output.

### Mistake 40 — Storing the entire stream in a "sketch" variable

A demo keeping `int[]` for test/replay is clear, yet real streaming implementations read from an iterator/file without holding every element in RAM.

## 19. Exercises with Solutions

### Exercise 1 — Threshold

N=100, k=5. Is a key appearing 20 times a heavy hitter?

**Answer:** No, because `f>20` is required; at least 21.

### Exercise 2 — Number of Heavy Hitters

With threshold `>N/k`, can there be k heavy hitters?

**Answer:** No, at most k−1 keys.

### Exercise 3 — Capacity

For k=7, at most how many counters must be stored?

**Answer:** 6.

### Exercise 4 — Updating Present Key

Table `{A:3,B:2}`, k=3, x=A. New table?

**Answer:** `{A:4,B:2}`.

### Exercise 5 — Free Slot Available

Table `{A:3}`, k=3, x=C. New table?

**Answer:** `{A:3,C:1}`.

### Exercise 6 — Table Full

Table `{A:3,B:1}`, k=3, x=C. New table?

**Answer:** `{A:2}`; C is not inserted in that cancellation step.

### Exercise 7 — D in Exercise 6

How much does D increase?

**Answer:** 1, not 2.

### Exercise 8 — Mass Invariant

N=20, k=3, sumCounters=5. What is D?

**Answer:** `(20−5)/3=5`.

### Exercise 9 — Error Bounds

k=3, N=20, D=5, m(A)=2. In what range does A's true frequency lie?

**Answer:** `2≤f(A)≤7`.

### Exercise 10 — Dropped Key

N=20, k=3, D=5, key B not in table. Maximum f(B)?

**Answer:** 5, so it cannot exceed 20/3.

### Exercise 11 — Guaranteed Surviving Heavy Hitter

N=20, k=3, f(X)=8. Is X guaranteed to be a candidate?

**Answer:** Yes, because `8>20/3`.

### Exercise 12 — Unconfirmed Heavy Hitter

A candidate has m(X)=1. Can f(X)=1?

**Answer:** Yes; the candidate can still be a false positive.

### Exercise 13 — Verify Step

Candidate X has `exactCount=5`, N=20, k=3. Keep X?

**Answer:** No, 5 is not greater than 20/3.

### Exercise 14 — Why a Second Pass?

**Answer:** MG counters were reduced during group cancellations and do not equal `exactCount`; pass two filters false positives and yields true frequencies.

### Exercise 15 — Exactly Equal to Threshold

N=6, k=3, each of keys 1, 2, 3 appears 2 times. Heavy hitters?

**Answer:** Empty, because `2=N/k`, not greater.

### Exercise 16 — The k=2 Case

What threshold does k=2 search for?

**Answer:** Strict majority `f>N/2`, Boyer–Moore-style candidate.

### Exercise 17 — No Majority

Does a candidate from pass one prove a majority exists?

**Answer:** No, a recount is required.

### Exercise 18 — k>N

N=3, k=8, are counters ever decremented?

**Answer:** No, D=0, every appearing key is stored with exact count.

### Exercise 19 — Empty Stream

N=0, what are the heavy hitters?

**Answer:** Empty set.

### Exercise 20 — Frequencies in Map

Does final map `{1:2,2:3}` for stream N=20 mean exact counts are 2 and 3?

**Answer:** No, actual counts in the example are 7 and 8.

### Exercise 21 — Memory Cost

If U=10^9 yet k=100, how many counters are needed?

**Answer:** At most 99, independent of U directly (aside from key representation size).

### Exercise 22 — Amortized Scan

Why can total scan work be analyzed as O(N) even though one cancellation scans O(k)?

**Answer:** Each cancellation corresponds to k eliminated elements so D≤N/k; total O(kD)=O(N).

### Exercise 23 — HashMap vs. TreeMap

What advantage does `TreeMap` have in the demo?

**Answer:** Deterministic key print order; O(log k) lookup instead of O(1) expected hashing.

### Exercise 24 — Duplicated Events

If the same event enters two partitions and is then merged, is frequency accurate?

**Answer:** No; it gets double-counted without deduplication.

### Exercise 25 — Merge Budget

D_A=2, D_B=3, merge subtracts an additional δ=4. Final budget?

**Answer:** 9.

### Exercise 26 — Merge Mass

After merging, does `N=C+kD` always hold?

**Answer:** No, when decrementing m>k keys only `C+kD≤N` is guaranteed.

### Exercise 27 — Merge Candidates

If direct and merged runs produce different counters, is merge buggy?

**Answer:** Not necessarily; check error bounds, no-miss heavy property, and recount output.

### Exercise 28 — Merging Many Partitions

Does a merge tree preserve bounds if partitions are disjoint with the same k?

**Answer:** Yes, since every merge preserves `m≤f≤m+D` and `kD≤N`.

### Exercise 29 — Choosing k from φ

To catch every key appearing more than 5% of N, which k can be chosen?

**Answer:** k=20 (for strict >5%) or larger, since N/k≤0.05N.

### Exercise 30 — Target ≥5%

To catch keys appearing **at least** 5%, is k=20 guaranteed?

**Answer:** No; set `1/k<0.05` (e.g., k=21) and verify using the ≥5% N condition.

### Exercise 31 — Recount on a Different Snapshot

Does a stream mutating between the two passes matter?

**Answer:** Yes; a consistent snapshot/offset is needed so N and exact frequencies refer to the same event set.

### Exercise 32 — Weighted Counting

Are 100 events of weight 1 and one event of weight 100 equivalent when computing **event frequency**?

**Answer:** No; they are equivalent only if the problem defines frequency by total weight.

### Exercise 33 — Window

Can full-history MG be called MG for the last 1,000 events?

**Answer:** No, a suitable sliding-window algorithm/process is needed.

### Exercise 34 — Another Algorithm

Does Space-Saving replace the smallest-counter key just like step 3 of MG?

**Answer:** Space-Saving has its own replacement/min rule; it is not identical to MG's decrementing **all** counters.

### Exercise 35 — Comparing True vs. Estimate

N=100, k=5, D=12, m(X)=3. Can we conclude f(X)=3?

**Answer:** No; we know `3≤f(X)≤15`.

### Exercise 36 — No-False-Negatives Guarantee

Which implication holds: "x heavy ⇒ x candidate" or "x candidate ⇒ x heavy"?

**Answer:** Only the first implication is guaranteed by MG.

## 20. Checklist for Implementing Misra–Gries + Verification

1. Defined **event unit** and key x?
2. Defined N as the event count of a single consistent snapshot?
3. Stated strict condition `f(x)>N/k`?
4. Validated k≥2?
5. Capped table at k−1 keys?
6. When x is present, incremented x's counter only?
7. When space remains, inserted x with 1?
8. When full and x is new, **decremented all** counters?
9. Dropped element x during cancellation instead of inserting it?
10. Removed every counter hitting 0?
11. Kept remaining counters **positive**?
12. Counted D accurately per cancellation?
13. Checked invariant `N=sumCounters+kD` for direct runs?
14. Checked `m(x)≤f(x)≤m(x)+D` against an oracle in tests?
15. Understood keys **absent from table** satisfy f(x)≤D?
16. Proved no key with f>N/k is missed?
17. Understood **false positives** can still occur?
18. Avoided filtering candidates by m(x)>N/k before recounting?
19. Pass two initializes `exactCounts` of all candidates from 0?
20. Re-scanned the **entire** stream used in pass one?
21. Checked threshold using exact count, not MG estimate?
22. Synchronized snapshot/offsets across both passes?
23. Addressed the non-replayable case?
24. Handled N=0 / k>N / k=2?
25. Tested f=N/k exclusion under strict `>`?
26. Used `long`/overflow-safe counting?
27. Weighed `HashMap` vs. `TreeMap` and key memory costs?
28. Distinguished O(k) **sketch memory** from the demo's data array?
29. Tested all-distinct streams and heavily skewed streams?
30. Tested permutations of input order?
31. If merging, ensured partitions are disjoint and sum to N?
32. If merging, ensured both sketches share the same k?
33. Summed matching-key counters then reduced back to k−1?
34. Summed partition D values plus merge D?
35. Checked `sumCounters+kD≤N` after merge?
36. Accepted merged counters differing from direct counters if guarantees hold?
37. Checked exact heavy set after merge via global replay?
38. Distinguished event-count frequency from weight-based frequency?
39. Avoided using full-history MG for sliding-window/turnstile streams?
40. Separated heavy hitters from exact top-k ranking?
41. Built a histogram oracle independent of MG code?
42. Tested at least one case with **false-positive candidates yet empty verified output**?
43. Stated guarantee level clearly: deterministic candidates vs. exact after verification?
44. Able to explain the k-distinct-key cancellation proof?

**Conclusion:** Misra–Gries is not a single-pass exact frequency counter. It holds at most **k−1 counters**, cancels groups of **k distinct elements**, and guarantees that **every key with true frequency >N/k remains in the table**. The direct-run invariant `N=sumCounters+kD` yields the deterministic error interval `m(x)≤f(x)≤m(x)+D`, with `D≤N/k`. Yet **candidates may be false positives**; only a second recount pass **over the exact same data** removes false positives and returns true frequencies. When merging sketches, track the error budget and bound `sumCounters+kD≤N` rather than enforcing equality. A reliable implementation always distinguishes **candidates**, **counter estimates**, **verified frequencies**, and the limitations of non-replayable sources.
