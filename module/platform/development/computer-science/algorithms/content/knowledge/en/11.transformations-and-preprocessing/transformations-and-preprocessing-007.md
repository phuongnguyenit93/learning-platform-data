# Separating Static Data from Mutable Data

**Separating static data from mutable data** is an algorithm design technique that identifies the portion of data remaining constant over a phase, preprocesses it once, and manages changes in separate state. When queried, we use the preprocessed result of the static part and combine the effect of the dynamic part, **provided the operation permits it**. This idea is especially important in transformation, preprocessing, and problems interleaving many queries with updates.

A system may consist of a **base snapshot** (a point-in-time snapshot of data), **deltas** (changes since that snapshot), and **derived indices** (prefix sums, frequencies, search structures, etc.). What must be ensured is not merely storing those parts in separate variables: there must be a **linking invariant** connecting current data, the snapshot, deltas, and query outputs.

**Objectives:** distinguish what is truly invariant from what can mutate; construct a `base + delta` model; evaluate preprocessing, update, and query costs; choose between rebuilding and dynamic structures; avoid stale caches and double-counted updates; implement Java 17+ combining static prefix sums with a Fenwick tree for deltas; and recognize when simple additive adjustments do not apply.

## 1. Motivation: When Preprocessing Meets Updates

Given an array `a=[5,-2,7,1,-3,4]` of `n=6` elements. If the array **never changes**, we can build prefix sums:

`prefix=[0,5,3,10,11,8,12]`.

The sum of the half-open range `[1,5)` is:

`prefix[5]-prefix[1] = 8-5 = 3`,

corresponding to `(-2)+7+1+(-3)=3`.

After updating `a[2]` from `7` to `10`, that range sum becomes **6**, yet the old prefix array **still returns 3**. This is not a bug in the prefix sum formula; the bug is **using derived data from an old version for a new version**.

Several approaches exist:

1. **No preprocessing:** keep the current array, `O(1)` updates, `O(n)` worst-case per query by summing elements directly.
2. **Rebuild after updates:** update the array, recompute prefixes in `O(n)`, `O(1)` queries until the next change.
3. **Use a dynamic structure:** Fenwick tree or segment tree supporting point updates and range sums in `O(log n)` per operation.
4. **Separate base from changes:** keep `basePrefix` valid for the initial snapshot, represent changes as `delta`, and answer as base sum plus adjustment sum. Deltas can reside in a Fenwick tree or an event log.

No single approach is always best; **`n`, update count `u`, query count `q`, memory, and operation type** determine the choice.

## 2. Properly Understanding Static, Dynamic, and Derived Data

"Static" and "dynamic" describe an operational contract over a phase, not permanent properties of a variable.

- **Static:** data guaranteed not to change during the usage phase. Examples: array index set, record snapshot, pre-known key dictionary.
- **Dynamic:** data allowed to mutate via valid operations, such as changing a value, incrementing a counter, or appending an event.
- **Derived:** data computed from a source, such as prefix sums, sorted order, count tables, search indices, or cached results. Derived data can go stale whenever relevant inputs change.
- **Invariant:** a proposition remaining true across all allowed updates, serving as the basis for proving query correctness.

For example, a product catalog has fixed **category codes** while **stock quantities** fluctuate. Codes are the static part, quantities are dynamic. If a new category code is added, the code dictionary is **no longer static** under the old contract, and the system needs an expansion or re-preprocessing mechanism.

A graph can also keep **vertices and edges** constant while **weights** change. Adjacency lists remain reusable, yet shortest-path results computed under old weights may become invalid. **Separating input data does not automatically mean all derived results stay reusable.**

### Classification by Operation Pattern

| Operation contract | Typically suitable approach | Key condition |
|---|---|---|
| Many queries, no data changes | Prefix sums, static frequency tables, search on sorted arrays | Preprocessed table valid for all queries |
| Point updates interleaved with range sums | Fenwick / segment tree | Structure updated on every change |
| Few update batches, many queries between batches | Batch rebuild of preprocessed tables | Never read old tables with unmerged changes |
| Range additions, final array needed only at the end | Difference array, final cumulative scan | Queries need not interleave with updates |
| Rarely changing base, few mutated records | Snapshot + delta | Correct merge operation and no double counting |
| Continuous key-set or order mutations | Dynamic index or search structure | Never rely on stale mappings/sort orders |

Before choosing a split, answer: **do queries ask for sum, min/max, search, count, or another operation?** The exact same snapshot + delta model can work seamlessly for **sum**, yet fail for **min** or **order position**.

## 3. Mathematical Model: `base + delta`

Suppose `base[0..n-1]` is an immutable snapshot. Array `current` holds the current state. Define:

**`delta[i] = current[i] - base[i]`.**

The invariant preserved after every operation is:

**`current[i] = base[i] + delta[i]`**, for all valid positions `i`.

Initially `current=base` and all `delta[i]=0`. When position `i` changes from `old` to `new`, add to `delta` the increment:

**`change = new - old`**.

Then set `current[i]=new`. Since:

`old = base[i]+delta[i]`,

we get:

`new = base[i]+delta[i]+change`.

Hence the invariant holds. Note that `change` must be computed from the **current value right before the update**, not always from the snapshot.

### Repeated Updates to One Position

Suppose `base[2]=7`.

| Operation | Value of `current[2]` | Operation `change` | Net `delta` |
|---|---:|---:|---:|
| Initial | 7 | — | 0 |
| `set(2,10)` | 10 | +3 | +3 |
| `set(2,6)` | 6 | -4 | -1 |
| `set(2,7)` | 7 | +1 | 0 |

If instead of accumulating increments, we keep a per-index `delta` array and **overwrite** `delta[i]`, we can set `delta[i]=new-base[i]`. Both representations are valid **as long as the rules are never mixed**. Doing `delta[i]+=new-base[i]` on every event breaks whenever the same index is edited multiple times.

### Splitting a Range Sum

For a half-open range `[l,r)`, `0≤l≤r≤n`:

`sumCurrent(l,r) = Σ(current[i]) = Σ(base[i]+delta[i])`,

so:

**`sumCurrent(l,r) = sumBase(l,r) + sumDelta(l,r)`.**

Build `basePrefix[0]=0`, `basePrefix[k+1]=basePrefix[k]+base[k]`. Then:

**`sumCurrent(l,r) = (basePrefix[r]-basePrefix[l]) + sumDelta(l,r)`.**

The static part is computed in **`O(1)`** after preprocessing. `sumDelta` can be computed from a short change log or a structure supporting dynamic sums.

This split is valid because **addition is associative** and the sum of adjustments matches the difference of the two sequences. You cannot arbitrarily replace `sum` with every other query function.

## 4. Indices and Data Types Must Be Consistent

This lesson uses 0-based Java indices and **half-open `[l,r)`** ranges:

- Range length is `r-l`.
- Empty range `[i,i)` has sum `0`.
- Full array is `[0,n)`.
- 0-based closed range `[l,r]` corresponds to `[l,r+1)`.
- 1-based closed range `[L,R]` corresponds to `[L-1,R)`.

With a prefix array of size `n+1`, `prefix[r]-prefix[l]` yields the exact sum of `[l,r)`, including when `l=0` or `l=r`. Common mistakes include subtracting `prefix[l+1]` or forgetting to add 1 to the right endpoint of a closed range.

Regarding numeric types, individual elements may fit in `int` while sums of many elements exceed `Integer.MAX_VALUE`. Use `long` for sums. In particular, changing from `Integer.MIN_VALUE` to `Integer.MAX_VALUE` gives a difference of **4,294,967,295**, exceeding `int`; subtraction must happen in `long`:

~~~java
// Illustrative snippet: newValue and oldValue are ints.
long change = (long) newValue - oldValue;
~~~

Casting **after** subtracting fails to fix an `int` overflow.

## 5. Fenwick Tree for Storing Changes

A **Fenwick tree (Binary Indexed Tree)** supports adding a value at an index and computing prefix sums in `O(log(n+1))` time using `O(n)` space. In this model, the Fenwick tree stores **the sum of deltas** rather than `current` values directly.

Using 1-based Fenwick indexing, `bit[p]` stores the sum of a block of elements of length `lowbit(p)=p & (-p)`, ending at `p`.

### Updating a position

To add `change` to `delta[index]` (0-based `index`):

~~~java
// Illustrative snippet inside a class holding long[] bit.
for (long p = index + 1L; p < bit.length; p += p & -p) {
    bit[(int) p] += change;
}
~~~

Starting at `index+1`, `p += lowbit(p)` steps through the blocks covering the modified position. Each block receives the adjustment once. Using `long` for `p` prevents `int` overflow when advancing indices on huge sizes. Step count is `O(log(n+1))`.

### Querying a delta prefix sum

~~~java
// Illustrative snippet, endExclusive in [0,n].
long total = 0;
for (int p = endExclusive; p > 0; p -= p & -p) {
    total += bit[p];
}
~~~

Each Fenwick block is added once, blocks do not overlap, and together they partition `[0,endExclusive)`. Thus:

`sumDelta(l,r)=deltaPrefix(r)-deltaPrefix(l)`.

The two snippets above are **illustrative fragments**, not a standalone Java class. A runnable program appears in Section 9.

### Why not use a Fenwick tree directly on `current`?

You certainly can. If only **point updates + range sums** are needed, a Fenwick tree over `current` suffices and is usually simpler than a hybrid model. Keeping `basePrefix + Fenwick(delta)` **does not improve asymptotic complexity**: updates and queries remain `O(log n)`, space remains `O(n)`, and it even adds a snapshot array.

The hybrid model's value lies in **separation of concerns**: sharing static preprocessed results, isolating the impact of updates, managing versions, and rebasing snapshots at chosen checkpoints. Never claim the hybrid model is always faster than a plain Fenwick tree.

## 6. Rebuilding (`rebase`) and Consistency

After many updates, the old snapshot remains valid for the **original version**, not for `current` if used alone. You can choose a point to **rebase**:

1. Set `newBase=current.clone()`.
2. Rebuild `newBasePrefix` from `newBase`.
3. Reset the Fenwick delta tree to all zeros.
4. Continue accepting new updates relative to the new snapshot.

Before rebasing, `current=oldBase+oldDelta`. After rebasing, `newBase=current` and `newDelta=0`. No range sum of `current` **may change** solely due to a rebase.

**Double-counting trap:** if the new snapshot already incorporates old updates and old deltas are still added on top, results exceed reality. **Dropped-update trap:** if deltas are cleared first while queries still read the old snapshot, changes vanish. Hence snapshot and delta must belong to the **same logical version**.

In a **single-threaded** program, you can swap fields sequentially and serve queries once rebase finishes. In a multithreaded application, updating multiple independent fields **is not automatically atomic**. You need locking, publishing an immutable snapshot-plus-delta pair, or versioning/synchronization mechanisms. The Java code below is designed for **single-threaded** use and makes no thread-safety claim.

**Rebasing is not required based on update count when using a Fenwick tree:** the Fenwick tree continues answering in `O(log n)` regardless of how many events were processed. Rebasing may serve fresh snapshot requirements or business logic. Conversely, with an **unmerged change log**, accumulating unmerged log entries slows every query down, necessitating periodic merging or rebasing.

## 7. Cost Analysis Across Approaches

Let `n` be array length, `u` be point updates, and `q` be range-sum queries. Assume each `long` arithmetic operation takes `O(1)`.

| Approach | Init / preprocessing | Update | Range sum query | Auxiliary space |
|---|---:|---:|---:|---:|
| Scan `current` directly | `O(1)` besides array | `O(1)` | `O(n)` worst-case | `O(1)` |
| Prefix, rebuild after **every** update | `O(n)` | `O(n)` | `O(1)` | `O(n)` |
| Fenwick on `current` | `O(n)` with linear build | `O(log(n+1))` | `O(log(n+1))` | `O(n)` |
| Sum segment tree | `O(n)` | `O(log(n+1))` | `O(log(n+1))` | `O(n)` |
| Static prefix + Fenwick(delta) | `O(n)` | `O(log(n+1))` | `O(log(n+1))` | `O(n)` |
| Static prefix + list of `≤B` unmerged events | `O(n)` | `O(1)` log append, plus rebuild cost | `O(B)` | `O(n+B)` |

If we rebuild the prefix array in `O(n)` every `B` events, rebuilding only after full batches of `B` updates, total complexity of the last approach is:

**`O(n + u + ⌊u/B⌋·n + qB)`**.

Each query computes `sumBase` in `O(1)`, scans at most `B` unmerged events, and sums `change` values whose indices fall in the range. When an index is updated repeatedly, the log must store **increments between consecutive states**, never adding `new-base` multiple times. This is a cost model; real implementations must also manage log storage, bounds checks, and versioning.

### When does rebuilding usually make sense?

- If `u=0` and `q` is large, **plain prefix sums** give `O(n+q)` with no update machinery.
- If `u` is tiny and `q` is huge between edits, **batch rebuilding** can be simple and effective.
- If `u` and `q` interleave continuously, **Fenwick or segment trees** avoid `O(n)` per update.
- If `q` is tiny while `u` is large, updating directly and scanning on demand can be cheaper than maintaining extra structures.
- If min/max, range assignments, or complex merges are needed, consider **segment trees** or structures tailored to those operations.

Never pick an approach solely because `O(log n)` looks smaller than `O(n)`: include preprocessing, memory, update frequency, query count, and real constant factors.

## 8. Two Ways to Store Deltas: Net Values vs. Events

### 8.1. Net per-position delta

You can store `delta[i]` per position, or use `Map<index,delta>` if very few positions differ from `base`. When replacing a value with `new`, **assign**:

`delta[i]=new-base[i]`.

When using a Fenwick tree that supports **additive increments**, call update with `change=new-current[i]`. In a sparse map, indices returning to their `base` value have net `delta` 0 and can be removed from the map.

The distinction between **number of positions with nonzero delta** and **number of update events** is crucial. A thousand events might modify the same index yet leave net `delta` equal to 0.

### 8.2. Change log

If auditing is needed, store events `(index,change,time)`. Changes `7→10→6→7` produce `change` values `+3,-4,+1`, summing to `0`. When querying a snapshot at a version, apply only events **after the active snapshot's version** and **at or before the queried version**.

Never take a snapshot already incorporating `U1` and apply `U1` a second time. If a log serves both auditing and live deltas, clearly mark the boundary between the **merged** portion and the **unmerged** portion.

### 8.3. When is additive adjustment invalid?

For sums, `sum(base+delta)=sum(base)+sum(delta)`. Not all queries decompose this way.

Counterexample:

`base=[1,100]`, `delta=[100,-100]`, so `current=[101,0]`.

`min(current)=0`, whereas `min(base)+min(delta)=1-100=-99`. Hence **current `min` does not equal base `min` plus delta `min`**.

Similarly, changing one value in a sorted array can break sortedness; binary search on a snapshot cannot be patched with simple arithmetic to deduce current results without additional mechanisms. Check the mathematical properties of the operation, not merely the data layout.

## 9. Complete Java 17+: Static Prefix + Fenwick Delta

The program below uses **half-open ranges `[l,r)`**, assigns via **`update(index,newValue)`**, and provides `rebase()`. It uses `.clone()` to isolate caller inputs from internal state.

- `baseSnapshot`: current snapshot, untouched by `update`.
- `current`: logical data after all updates.
- `basePrefix`: prefix sums of the snapshot, constant between rebases.
- `deltaTree`: Fenwick tree storing the sum of changes **relative to the snapshot**.
- `staticPart` and `deltaPart`: the two components of a range sum.
- `sum`: true sum of `current` over a range.
- For an empty array, `sum(0,0)=0` and any `update` is invalid.

Save as **`StaticDeltaRangeSumDemo.java`**:

~~~java
import java.util.Arrays;

public final class StaticDeltaRangeSumDemo {
    static final class Index {
        private int[] baseSnapshot;
        private final int[] current;
        private long[] basePrefix;
        private long[] deltaTree;

        Index(int[] initial) {
            if (initial == null) {
                throw new IllegalArgumentException("Null input");
            }
            current = initial.clone();
            rebase();
        }

        // Snapshot current as the new base; logical values stay unchanged.
        void rebase() {
            baseSnapshot = current.clone();
            basePrefix = new long[baseSnapshot.length + 1];
            for (int i = 0; i < baseSnapshot.length; i++) {
                basePrefix[i + 1] = basePrefix[i] + baseSnapshot[i];
            }
            deltaTree = new long[baseSnapshot.length + 1];
        }

        // Assign a new value at one position.
        void update(int index, int newValue) {
            if (index < 0 || index >= current.length) {
                throw new IndexOutOfBoundsException("Invalid index");
            }
            long change = (long) newValue - current[index];
            if (change == 0L) {
                return;
            }
            current[index] = newValue;

            // 1-based Fenwick tree storing delta values.
            for (long p = index + 1L;
                    p <= current.length; p += p & -p) {
                deltaTree[(int) p] += change;
            }
        }

        private void checkRange(int left, int rightExclusive) {
            if (left < 0 || left > rightExclusive
                    || rightExclusive > current.length) {
                throw new IndexOutOfBoundsException("Invalid range");
            }
        }

        private long deltaPrefix(int endExclusive) {
            long total = 0;
            for (int p = endExclusive; p > 0; p -= p & -p) {
                total += deltaTree[p];
            }
            return total;
        }

        long staticPart(int left, int rightExclusive) {
            checkRange(left, rightExclusive);
            return basePrefix[rightExclusive] - basePrefix[left];
        }

        long deltaPart(int left, int rightExclusive) {
            checkRange(left, rightExclusive);
            return deltaPrefix(rightExclusive) - deltaPrefix(left);
        }

        long sum(int left, int rightExclusive) {
            checkRange(left, rightExclusive);
            long base = basePrefix[rightExclusive] - basePrefix[left];
            long delta = deltaPrefix(rightExclusive)
                    - deltaPrefix(left);
            return base + delta;
        }
    }

    public static void main(String[] args) {
        int[] initial = {5, -2, 7, 1, -3, 4};
        Index index = new Index(initial);

        System.out.println("Initial [1,5): " + index.sum(1, 5));

        index.update(2, 10); // 7 -> 10, delta +3
        index.update(4, 2);  // -3 -> 2, delta +5

        System.out.println("After updates [1,5): "
                + index.sum(1, 5));
        System.out.println("Static part [1,5): "
                + index.staticPart(1, 5));
        System.out.println("Delta part [1,5): "
                + index.deltaPart(1, 5));
        System.out.println("All [0,6): " + index.sum(0, 6));

        index.rebase();
        System.out.println("After rebuild [1,5): "
                + index.sum(1, 5));
        System.out.println("Delta after rebuild [1,5): "
                + index.deltaPart(1, 5));

        index.update(0, -1); // 5 -> -1, delta -6
        System.out.println("After update [0,3): "
                + index.sum(0, 3));
        System.out.println("All [0,6): " + index.sum(0, 6));
        System.out.println("Input unchanged: "
                + Arrays.toString(initial));
    }
}
~~~

Compile and run with JDK 17 or higher:

~~~bash
javac StaticDeltaRangeSumDemo.java
java StaticDeltaRangeSumDemo
~~~

**Exact output:**

~~~text
Initial [1,5): 3
After updates [1,5): 11
Static part [1,5): 3
Delta part [1,5): 8
All [0,6): 20
After rebuild [1,5): 11
Delta after rebuild [1,5): 0
After update [0,3): 7
All [0,6): 14
Input unchanged: [5, -2, 7, 1, -3, 4]
~~~

### Verifying the Calculations

Initially `[1,5)` holds `[-2,7,1,-3]`, summing to `3`. Two updates increase index 2 by `3` and index 4 by `5`, raising the range sum to **`3+3+5=11`**. The static part stays `3`, the delta part is `8`; the total array sum starts at `12` and rises to **`20`**.

Rebasing snapshots `[5,-2,10,1,2,4]`, so the sum of `[1,5)` remains `11` while its delta resets to `0`. Next, changing index 0 from `5` to `-1` reduces the total array sum by `6` down to **`14`**; range `[0,3)` holds `[-1,-2,10]`, summing to **`7`**. The caller's `initial` array remains unchanged.

### Proving the Code Invariant

**Initialization:** `current` is cloned from `initial`; `baseSnapshot` is cloned from `current`, `basePrefix` matches the snapshot, and the Fenwick delta tree is all zeros. Every query returns the exact sum of `current`.

**Update:** `change=new-old` is added to the Fenwick tree at one logical index. Every range sum containing that index increases by `change`, while others stay unchanged; `current` is assigned `new`. The relation `current=base+delta` continues to hold.

**Rebase:** `baseSnapshot` clones `current`, prefixes are recomputed from `baseSnapshot`, and the delta tree is zeroed. `current` does not change; thus every query immediately after rebase returns the exact same value as immediately before, provided no new updates intervene.

**Query:** the base sum comes from two `basePrefix` lookups; the adjustment sum comes from the difference of two Fenwick prefixes. By the additive identity `base+delta`, the returned sum equals the sum of `current` over the requested range.

### Java Complexity Analysis

- Initialization and `rebase()`: **`Θ(n)`** time, allocating `O(n)` memory for snapshot, prefix, and Fenwick tree.
- `update`: **`O(log(n+1))`** time; assigning the same value again takes `O(1)`.
- `sum` or `deltaPart`: **`O(log(n+1))`** from two Fenwick queries, `O(1)` temporary state.
- `staticPart`: `O(1)` after preprocessing.
- Total retained space: **`Θ(n)`** across `baseSnapshot`, `current`, `basePrefix`, and `deltaTree`.

Sums use `long`. With `int` elements and practical Java array lengths, sums of `current` fit in `long`; extending to unbounded `long` elements requires overflow analysis or a wider numeric type. This code **does not support concurrent access from multiple threads**.

## 10. Other Examples of Separating Static and Dynamic Data

### 10.1. Coordinate compression

If the set of possible keys is **known upfront**, sort distinct keys and map each to index `0..k−1`. The mapping table is static; counters or a Fenwick tree indexed by compressed ranks are dynamic.

**Offline:** all keys in updates/queries are known beforehand, allowing one-time compression including keys appearing in future events.

**Online:** if a key absent from the table arrives unexpectedly, a static compressed index may fail. Inserting a key into the middle of a sorted sequence shifts indices and invalidates old derived tables. You need a dynamic structure, auxiliary indices, or controlled re-compression.

### 10.2. Sorted sequences and searching

Array `[1,3,5,7]` supports binary search. Changing the second element to `9` produces `[1,9,5,7]`, which is no longer sorted. Only one position changed, yet **the invariant required for binary search broke**. Keeping a sorted snapshot does not automatically guarantee search queries over `current` remain right.

You must maintain order on updates, re-sort, or use a dynamic search structure. This shows that the same range-sum adjustment trick cannot be applied blindly to every query type.

### 10.3. Graphs with static topology

Fixed vertices and edges can be stored in static adjacency lists, while edge weights reside separately. Yet when weights change, previously computed shortest paths may become invalid. We reuse **connectivity topology**, not automatically **all weight-dependent algorithmic results**.

### 10.4. Batch update processing

Given thousands of **range-add** operations where only the final array is output afterward, a difference array performs each update in `O(1)` and produces the final array in a single `O(n)` cumulative pass. However, if range sums must be answered **between updates**, merely recording a difference array until the end is insufficient. Distinguish **offline** from **online**, especially which data version each query must observe.

## 11. Versioning and Derived Data

A snapshot typically carries a version tag, e.g. `V0`, `V1`. A delta must be understood as **changes occurring after a specific snapshot**. Queries must combine parts belonging to the **same logical point**.

~~~text
V0: snapshot=[5,-2,7], delta=[]
U1: set(2,10)  -> delta +3 at index 2
Q1: sum[0,3)   -> 13
Rebase: snapshot=[5,-2,10], delta=[]
Q1 if queried again -> still 13
U2: set(0,-1)  -> delta -6 at index 0
Q2: sum[0,3)   -> 7
~~~

If a snapshot has already folded in `U1`, never add `U1` again. If an event log is kept for auditing, separate the **historical audit log** from **active deltas**. To query data as of an older point in time, keep snapshots or sufficient history to reconstruct that version; a model holding only current state does not automatically support historical queries.

A system with concurrent writers must ensure queries never read half new state and half old state. That is a data consistency problem not solved merely by splitting variables into `base` and `delta`.

## 12. Common Mistakes

1. **Serving stale prefixes as current results:** mutating `current` without adding deltas or rebuilding.
2. **Re-applying events already merged into a new snapshot:** double-counting updates after rebasing.
3. **Clearing deltas before the snapshot is updated:** losing changes from queries.
4. **Using `new-base` as an additive increment on every edit:** fails when the same index is updated repeatedly. Use `new-current` for additive increments, or **assign** `delta` as `new-base`.
5. **Using `int` for `new-old`:** can overflow before assigning to `long`; cast before subtracting.
6. **Confusing closed and half-open ranges:** `prefix[r]-prefix[l]` is the sum of `[l,r)`, not closed `[l,r]`.
7. **Forgetting `n=0`:** no valid indices exist to update; `sum(0,0)` can return `0` per contract.
8. **Exposing mutable references to the snapshot:** external code mutating `base` invalidates `prefix`.
9. **Confusing event count with changed-position count:** updates can cancel each other out.
10. **Assuming min/max behaves linearly with deltas:** `min(base+delta)` generally does not equal `min(base)+min(delta)`.
11. **Failing to update sorted/compressed indices:** order or mappings break when new keys arrive.
12. **Rebuilding after every update without counting cost:** can degrade to `O(un)` across `u` edits.
13. **Assuming Fenwick-on-deltas is faster than direct Fenwick:** same `O(log n)` bound; its main benefits are architecture and snapshot reuse.
14. **Neglecting multi-threaded consistency:** a query could read mismatched versions of `prefix` and `delta`.

## 13. Invariant-Based Testing

Maintain a directly updated reference array and compare every query result of the structure against a loop sum. On short arrays, test all endpoint pairs `0≤l≤r≤n`.

| Case | Operations | Outcome to verify |
|---|---|---|
| Empty array | `sum(0,0)` | `0` |
| Single element | `[7]` then `update(0,-2)` | Sum `-2` |
| Repeated edits to same index | `7→10→6→7` | Net delta `= 0` |
| Update outside range | Edit index 0, query `[2,5)` | Sum unchanged |
| Update inside range | Edit index 2 from 7 to 10 | Sums of ranges containing 2 increase by 3 |
| Empty range | `sum(3,3)` | `0` |
| Rebase | Re-query all ranges right after rebase | Sums unchanged; delta part `= 0` |
| Extreme values | `MIN_VALUE→MAX_VALUE` | Increment must be computed in `long` |
| Invalid indices | `update(-1,x)` or `sum(3,2)` | Error per contract |
| Defensive input copy | Mutate caller array after constructing `Index` | Internal state unaffected |

**Randomized testing suggestion:**

1. Generate short arrays containing negative numbers, zeros, and positive numbers.
2. Execute interleaved sequences of updates, range queries, and rebases.
3. After each step, check multiple ranges by comparing `sum(l,r)` against a direct scan of the reference array.
4. Always assert `sum(l,r)=staticPart(l,r)+deltaPart(l,r)`.
5. Immediately after rebase, every `deltaPart(l,r)` must equal `0`.
6. Include repeated updates, rollbacks, empty arrays, single elements, and `int` boundary values.

This test suite catches wrong-sign updates, double additions, Fenwick boundary bugs, and post-rebase bugs. Testing does not replace proofs, yet confirms the implementation preserves invariants across many intermediate states.

## 14. Pre-Design Checklist

- Which part of the data is genuinely **immutable** during the query phase?
- Are allowed updates **point** edits, **range** additions, insertions/deletions, key-set changes, or order changes?
- Does preprocessed data depend on the dynamic part? If so, what must be updated or rebuilt?
- Does the query operation mathematically allow splitting into **base result + adjustment**?
- Are repeated updates to one index represented as **increments** or **net deltas**?
- Which **data version** must a query observe? Does the log contain events already merged into the snapshot?
- Do element count `n`, update count `u`, query count `q`, and RAM budget favor preprocessing?
- Is periodic rebasing needed, and is rebuild cost included in total runtime?
- Have empty arrays, empty ranges, repeated updates, rollbacks, and `int` overflow been tested?
- Is there concurrent access? If so, how are `base`/`prefix`/`delta`/`current` synchronized?

**Conclusion:** separating static data from mutable data only works when **snapshot, delta, and derived results are governed by a consistent invariant**. For range sums, static prefixes plus dynamic adjustments work cleanly; for operations lacking a matching decomposition, choose another dynamic structure or re-preprocess. The right choice always rests on **the update contract, query semantics, and total actual cost**.