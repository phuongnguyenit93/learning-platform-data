# Amortized Analysis and How It Differs from Averaging over Random Data

An operation can take very little time on most calls yet do substantial work on occasional calls. For instance, appending to the end of a **dynamic array** usually takes a single write, but when the array is full, the program must allocate a larger memory region and copy every existing element. Is appending at the end `O(1)` or `O(n)`? Both statements can be right, **as long as we specify whether we are analyzing a single isolated operation or a sequence of operations**.

This lesson belongs to the **Specifications and Costs** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. When studying arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, alongside invariants and memory costs, we must recognize **amortized cost** accurately and separate it from **average-case/expected cost over random data**. Both analyses can yield `O(1)` while resting on completely different guarantees.

## 1. Three distinct questions about cost

Suppose a data structure's state changes after each operation. Let `c_i` be the **actual cost** of the `i`-th operation under a chosen cost model—for instance, assignments, copied elements, or basic processing steps.

| Perspective | Question to answer | Key assumption |
| --- | --- | --- |
| **Worst-case per operation** | How expensive can a single operation be at the current state? | Examines the most unfavorable valid state/input |
| **Amortized analysis** | What bounds the total cost of **every valid sequence** of `m` operations? | Requires no random-input assumption; individual calls may be very costly |
| **Average-case/expected analysis** | What is the expected cost when inputs or algorithmic choices follow a probability distribution? | Must specify the source of randomness and probability distribution |

Example with a capacity-doubling dynamic array:

- **Most expensive single `append`:** when the array holds `n` elements and is full, copying `n` elements plus writing one new element costs `O(n)`.
- **A sequence of `m` `append` calls starting from empty:** total work is `O(m)`; hence the amortized cost per append is `O(1)`.
- **No coin flips or random inputs are needed** for this amortized guarantee. Even if a user appends the exact same value repeatedly, total copies remain bounded by the capacity-growth rate.

The key distinction: **amortization is a guarantee on the total cost of an operation sequence**, whereas **average-case is an expectation under a probabilistic model**. Colloquial language sometimes blurs the two, yet algorithm analysis must keep them separate.

## 2. Definition and mathematical model of amortized cost

Consider a data structure starting from a specified state and undergoing a sequence of `m` valid operations:

```text
State S₀ --op₁--> S₁ --op₂--> S₂ -- ... --opₘ--> Sₘ
              c₁           c₂                 cₘ
```

The total actual cost is

\[
C(m) = \sum_{i=1}^{m} c_i.
\]

If we prove **for every valid sequence** of `m` operations that `C(m) \leq K m + B`, for constants `K, B` independent of `m` (with fixed initial state), then total cost is `O(m)` and the amortized cost per operation is `O(1)`.

More generally, if `C(m) = O(m f(m))`, the average amortized cost across the sequence is `O(f(m))`. In finer-grained proofs, different **operation types** can receive distinct amortized costs, provided the sum of amortized costs **upper-bounds** the sum of actual costs.

**What must not be inferred:** `O(1)` amortized **does not mean** every `c_i` is `O(1)`. An individual operation can still take `O(n)`, as long as expensive operations occur infrequently enough within the sequence.

### 2.1. Why can cost be "spread out"?

Some operations do extra work to **prepare for future operations**: expanding array capacity, rehashing a hash table, reorganizing a structure. Amortized analysis views that heavy expense together with cheap operations before or after it, instead of assigning peak cost to every operation.

For example, an array of capacity `8` copies `8` elements when growing to `16`. Yet to fill from `8` to `16`, many more elements must be appended first. The intervening cheap appends can "prepay" for the next copy.

## 3. Canonical example: capacity-doubling dynamic array

To analyze transparently, fix this model:

1. Initially the array is empty with `capacity = 1`.
2. Each `append(x)` writes `x` at the end and increments `size`.
3. If `size == capacity` beforehand, allocate a new buffer of double capacity and copy the `size` old elements.
4. Cost of **writing the new element** is `1`; cost of **copying each old element** is `1`. Ignore constant allocator bookkeeping overhead to focus on scaling.

Pseudocode:

```text
append(x):
    if size == capacity:
        new_storage = allocate(2 * capacity)
        for i = 0 ... size - 1:
            new_storage[i] = storage[i]
        storage = new_storage
        capacity = 2 * capacity

    storage[size] = x
    size = size + 1
```

**Invariant:** after every operation, `0 <= size <= capacity`; elements at `0 ... size-1` preserve their order. The cost of one `append` depends on whether the array is full:

\[
c_i = \begin{cases}
1, & \text{if no expansion;}\\
n+1, & \text{if }n\text{ elements must be copied.}
\end{cases}
\]

### 3.1. Tracing five consecutive appends

| Append # | `size` after | `capacity` after | Old copied | Actual cost `c_i` |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 1 | 0 | 1 |
| 2 | 2 | 2 | 1 | 2 |
| 3 | 3 | 4 | 2 | 3 |
| 4 | 4 | 4 | 0 | 1 |
| 5 | 5 | 8 | 4 | 5 |
| **Total** | | | **7** | **12** |

Expansions grow costlier, yet cheap appends of cost `1` appear between them. Expanding to `8` slots keeps subsequent appends free of copying for a while.

### 3.2. Method 1: aggregate method

Across `m` appends starting from empty:

- There are exactly `m` writes of newly appended elements.
- Copying happens only when old capacity equals `1, 2, 4, 8, ...`.
- Total elements copied across **all** expansions is the sum of powers of `2` strictly below `m`:

\[
1 + 2 + 4 + \cdots + 2^k < 2m.
\]

Therefore:

\[
C(m) = m + \underbrace{(1+2+4+\cdots+2^k)}_{\text{total copies}} < 3m.
\]

The amortized cost per append is `C(m)/m < 3 = O(1)`. This holds **for any sequence of appended values**, not as a probabilistic expectation.

> Scope note: this proof applies to a **sequence of append-only calls** under the assumed doubling rule. Changing the policy to "increase capacity by only `1` when full" makes total copies `1 + 2 + ... + (m-1) = \Theta(m^2)`, raising amortized cost per append to `\Theta(m)`.

### 3.3. Method 2: accounting method (charging and credits)

We **charge a hypothetical amortized fee** of `3` units per `append`:

- Spend `1` unit immediately to write the new element.
- Save `2` units as **credit** to pay for the next expansion.

Between the append that **triggers expansion** from `C/2` to `C` and filling the array at capacity `C` (inclusive of the triggering append), there are `C/2` appends. Together they accumulate `2 × (C/2) = C` units of credit—enough to copy all `C` elements at the next expansion to `2C`. The very first expansion from `1` to `2` is likewise covered by the first append's credit.

Because credit never goes negative and total charged fees equal `3m`, the actual cost of `m` appends cannot exceed `3m` under this model. **Credit is an analytical device**, not extra memory or variables implemented in code.

The accounting method shines when it is clear which operations build up "reserves" and which operations spend them.

### 3.4. Method 3: potential method

Assign to the state after operation `i` a **potential** `\Phi_i \geq 0`, reflecting prepaid work or stored energy in the structure.

Define the amortized cost of operation `i` as:

\[
\hat c_i = c_i + \Phi_i - \Phi_{i-1}.
\]

Summing over `m` operations, potential terms telescope:

\[
\sum_{i=1}^{m}\hat c_i
= \sum_{i=1}^{m}c_i + \Phi_m - \Phi_0.
\]

Hence whenever `\Phi_m \geq \Phi_0`:

\[
\sum_{i=1}^{m}c_i \leq \sum_{i=1}^{m}\hat c_i.
\]

**This is the invariant to check in proofs:** the chosen potential function must guarantee that total amortized cost upper-bounds total actual cost for every valid sequence, while remaining easy to compute across state transitions.

For an **append-only** dynamic array with `n` elements and capacity `C`, choose:

\[
\Phi(n,C) = \max(0,2n-C).
\]

Initially `n=0, C=1`, so `\Phi_0=0`. With at least one element after each doubling, potential grows as the array fills and drops upon expansion:

- **No expansion:** actual cost `c_i=1`, potential increases by **at most `2`**, so `\hat c_i \leq 3`.
- **Expansion occurs:** beforehand `n=C`, so potential is `C`. After copying and appending, `n'=C+1`, `C'=2C`, so potential becomes `2`. Actual cost is `c_i=C+1`, giving

\[
\hat c_i=(C+1)+(2-C)=3.
\]

Checking the same five appends from the table above:

| Append # | Actual `c_i` | `\Phi_i` after | `\hat c_i = c_i + \Phi_i - \Phi_{i-1}` |
| ---: | ---: | ---: | ---: |
| 1 | 1 | 1 | 2 |
| 2 | 2 | 2 | 3 |
| 3 | 3 | 2 | 3 |
| 4 | 1 | 4 | 3 |
| 5 | 5 | 2 | 3 |
| **Total** | **12** | | **14** |

Since `\Phi_5 - \Phi_0 = 2`, we get `14 = 12 + 2`, matching the telescoping identity. Every append has amortized cost **at most `3`**, even though the 5th append alone cost `5`.

All three methods—**aggregate, accounting, and potential**—analyze the same total cost; they differ in how the proof is structured, not in creating three different notions of complexity.

## 4. Second example: binary counter

Suppose a counter starts at `0` and supports only `increment()`. Cost is the number of bit flips in one increment.

```text
0000 → 0001     1 bit flipped
0001 → 0010     2 bits flipped
0010 → 0011     1 bit flipped
0011 → 0100     3 bits flipped
...
0111 → 1000     4 bits flipped
```

A single increment can flip many bits. Yet over `m` increments from `0`:

- The lowest bit flips `m` times.
- The next bit flips at most `\lfloor m/2 \rfloor` times.
- The `k`-th bit flips at most `\lfloor m/2^k \rfloor` times.

Total bit flips are strictly less than:

\[
m + \frac m2 + \frac m4 + \cdots < 2m.
\]

Thus each increment has amortized cost `O(1)`, even though an individual increment can flip `O(\log m)` bits on a wide enough counter.

We also get a short potential proof: let `\Phi` equal **the number of `1` bits**. When incrementing a counter ending in `t` trailing `1` bits, the operation flips `t+1` bits: `t` ones become `0`, and one `0` becomes `1`. Hence `\Delta\Phi = 1-t`, giving

\[
\hat c = (t+1) + (1-t) = 2.
\]

Potential is non-negative and starts at `0`: total cost of `m` increments is at most `2m`. This example demonstrates how amortized cheapness **arises from state constraints**, unrelated to whether inputs are random.

## 5. Third example: stack with multi-pop

Consider a stack supporting:

- `push(x)`: adds one element, cost `O(1)`;
- `pop()`: removes the top element if present, cost `O(1)`;
- `multiPop(k)`: pops up to `k` elements from the top, costing proportionally to elements actually popped.

If a stack holds `n` elements, **a single `multiPop(n)` costs `O(n)`**. Yet in any sequence of `m` operations starting from an empty stack, every element must be **pushed first** and can be popped **at most once**. Total elements removed by all `pop` and `multiPop` calls cannot exceed total elements pushed, which is at most `m`.

Therefore, total push/pop steps across the entire sequence are `O(m)`; amortized cost per operation is `O(1)` ignoring constant per-call validation/management overhead. Here an individual call can be expensive at runtime, yet **cannot repeat continuously without many prior operations creating data**.

If the stack is backed by a dynamic array, add array resizing costs. Under an appropriate allocation policy, those costs can also be analyzed amortizingly.

## 6. Average-case analysis over random data is a different problem

In **average-case analysis**, we specify the set of possible inputs and their probabilities. Let `X` be a random input drawn from distribution `D_n` over size-`n` inputs, and `T(x)` the algorithm's cost on input `x`. Then:

\[
\mathbb{E}_{X\sim D_n}[T(X)] = \sum_x \Pr[X=x]T(x).
\]

This is a **probability-weighted average**. One cannot meaningfully state `O(1)` average or `O(n\log n)` average without knowing "average over which inputs."

### 6.1. Same algorithm, different input distributions

Take **quicksort choosing the last element as pivot** on `n` distinct keys:

- On an already ascending input, each split skews completely to one side. Time becomes `\Theta(n^2)`.
- If the input is a **uniformly random permutation** of `n` distinct keys, last-element pivots split favorably enough to achieve `O(n\log n)` expected cost.

Here the distribution is an assumption on **the input**. When production inputs arrive nearly sorted, an average bound derived from uniform random permutations cannot predict similar performance.

### 6.2. Algorithms using internal randomness

Another form of expectation arises when the algorithm **makes random choices itself**, such as randomized-pivot quicksort. For a fixed input `x` and algorithmic random choices `R`, we analyze:

\[
\mathbb{E}_{R}[T(x,R)].
\]

With distinct keys and properly independent uniform random pivots, quicksort runs in `O(n\log n)` expected time **for every fixed input**, even though a single unlucky run can still hit `O(n^2)`.

Distinguish these three statements precisely:

| Statement | Quantity analyzed | Needs probability? | Guarantees each single call? |
| --- | --- | --- | --- |
| Capacity-doubling dynamic array `append`: **`O(1)` amortized** | Total cost over any append sequence divided by count | **No** | Guarantees **sequence total**; single append can be `O(n)` |
| Last-pivot quicksort: **`O(n log n)` average** on uniform permutations | Expected cost over input distribution | **Yes**, on input | **No**; sorted sequences still hit `\Theta(n^2)` |
| Randomized-pivot quicksort: **`O(n log n)` expected** | Expected cost over algorithm's random choices | **Yes**, inside algorithm | **No**; still has nonzero probability of costly runs |

**Expectation does not mean a deterministic bound on every random draw.** To say the probability of exceeding a threshold is tiny requires a **high-probability bound** and corresponding assumptions. Likewise, amortized analysis does not replace per-operation worst-case bounds when a system enforces strict maximum response latencies.

### 6.3. Can amortization and expectation be combined?

**Yes**, provided the two layers of guarantees stay separated. For a **hash table** that expands and rehashes when load factor crosses a threshold:

1. **Amortized layer from resizing:** each expansion moves many entries to a larger table, yet under geometric capacity growth, total entries moved across expansions during `m` insertions from empty are `O(m)` assuming constant work per moved entry.
2. **Expected layer from hash collisions:** bucket lookup/insertion has `O(1)` expected cost **provided** hashing and load-factor control obey the assumed model and hashing each key takes constant cost.

Thus saying "hash map insertion takes `O(1)` expected amortized cost" can make sense **when all assumptions are stated**, yet it never implies `O(1)` worst-case cost for every key or operation. If all keys collide into a single list bucket, cost can grow substantially.

## 7. Changing allowed operations can break an amortized proof

Amortized bounds depend on **update policy** and **permitted operation set**. A proof for append-only dynamic arrays does not automatically hold when deletions and shrinking are added.

### 7.1. Example: capacity "thrashing"

Suppose an array:

- Doubles capacity when full.
- **Halves capacity as soon as element count drops to or below half of capacity**.

Consider an array full at `n=C`:

```text
size=C, capacity=C
    append(x) → copies C items; size=C+1, capacity=2C
    pop()     → size=C, hits 1/2 threshold; copies C items shrinking to C
    append(x) → copies C items
    pop()     → copies C items
    ...
```

Repeating **just two operations** forces copying `\Theta(C)` elements every time. Hence operations under this policy cannot be called `O(1)` amortized across all sequences.

A standard fix for thrashing is **hysteresis** (separating thresholds): double when full, yet halve only when utilization falls to around `1/4` of capacity (keeping a minimum capacity). Then after any resize, enough appends or pops must occur before reaching the next resize threshold, enabling an `O(1)` amortized proof with a suitable potential function.

This is why you must verify **state invariants** and **supported operations** before applying a textbook or library complexity bound.

### 7.2. Amortization is not a latency bound

Consider a real-time request handler: most calls cost `1` unit, yet an occasional reallocation costs `10^6` units. Total cost stays `O(m)`, while one individual request can still miss its response deadline.

If a problem requires per-request latency guarantees, look for **worst-case per-operation** bounds, preallocate upfront, or design **incremental resizing / deamortization** with explicit invariants and costs. Structure selection depends not just on amortized Big-O, but also on memory constraints, peak latency, and workload pattern.

## 8. Reading complexity statements in practice

Whenever you hear "operation `X` is `O(1)`," ask:

1. **Worst-case, amortized, or expected?** State the qualifier—e.g., "`O(1)` amortized" rather than bare "`O(1)`."
2. **Single operation or operation sequence?** Must the structure start empty? Are deletes, shrinks, or key mutations allowed?
3. **If expected, where does randomness live?** Real input distribution or algorithmic choices? Are key, hash, distribution, or independence assumptions required?
4. **What is the cost model?** Is copying one element still `O(1)` for huge objects, long string keys, or disk-backed storage?
5. **Which invariant guarantees the proof?** E.g., geometric capacity growth, each element popped at most once after push, or non-negative potential.
6. **Is memory cost acceptable?** Doubling dynamic arrays use `O(n)` memory in element count, yet keep spare capacity above `n`; resizing may temporarily hold both old and new buffers concurrently.

### 8.1. Quick reference across data structures

| Structure or operation | What is typically analyzed | Watch out when applying |
| --- | --- | --- |
| **Dynamic array: `append`** | `O(1)` amortized under geometric growth | Single expansion still costs `O(n)`; middle inserts shift elements, usually `O(n)` |
| **Stack: `push/pop/multiPop`** | Sequences from empty total `O(m)` in fixed node/slot model | Individual `multiPop` can pop many elements |
| **Circular-buffer queue** | Back enqueue/front dequeue `O(1)` without resize; resizable variants can be `O(1)` amortized | Array queues shifting on front removal can cost `O(n)` |
| **Hash table: insert/lookup** | `O(1)` expected per bucket under hash assumptions; rehash cost can be amortized | Collisions, key length, and load threshold strongly affect guarantees |
| **Balanced BST, binary heap** | `O(log n)` bounds from tree height | Typically height-based worst-case bounds, not necessarily amortized results |
| **Graph: BFS/DFS** | `O(V+E)` for one adjacency-list traversal | Analysis of a single full traversal, not automatically termed "amortized" |

**Each guarantee answers a different question.** A binary heap typically guarantees `O(log n)` worst-case per insert or extract-min, which often suffices without amortized reasoning. Dynamic arrays require amortized analysis because occasional costly copies occur.

## 9. Common misconceptions

**Misconception 1 — "`O(1)` amortized means every operation runs fast."** False. It bounds **total cost** across a sequence, not peak cost of an isolated operation.

**Misconception 2 — "Amortization is averaging over random data."** False. Amortized proofs can apply to **every valid sequence**, even adversarial sequences chosen to maximize cost, as long as the sequence respects the modeled assumptions.

**Misconception 3 — "Expected `O(1)` guarantees never exceeding constant steps."** False. Expectation averages across weighted outcomes; rare, costly outcomes can still occur.

**Misconception 4 — "Seeing expensive operations happen rarely suffices to claim amortized `O(1)`."** Insufficient. You must **prove** it via an aggregate sum bound, non-negative credit invariant, or valid potential function.

**Misconception 5 — "Adding a new operation preserves existing amortized bounds."** Uncertain. Adding `delete`, `shrink`, `clear`, or priority updates can break the prepayment mechanism used for costly steps.

**Misconception 6 — "Ignoring memory when discussing amortization."** Leads to poor trade-offs. Doubling capacity reduces total copies at the price of spare reserved capacity, affecting RAM budgets and peak allocation during resize.

## 10. Practice exercises with solution hints

**Exercise 1.** A dynamic array starts at capacity `1` and **increases capacity by `1` only** when full. After `m` appends at the end, how many elements are copied in total?

*Hint:* expansions copy `1, 2, ..., m-1` elements respectively. Total copies are `m(m-1)/2 = \Theta(m^2)`, making amortized cost per append `\Theta(m)` (for large `m`).

**Exercise 2.** An initially empty stack executes `m` operations consisting of `push` and `multiPop(k)` for arbitrary `k`. Why can total popped elements never exceed total pushes?

*Hint:* pair every pop with **the exact `push` that placed that element**. No `push` can be paired with more than one pop, because once popped, an element cannot be popped again.

**Exercise 3.** An algorithm draws inputs from a distribution where `90%` of cases take `1` step and `10%` take `101` steps. What is the expected cost? Is it a worst-case bound?

*Hint:* `0.9 × 1 + 0.1 × 101 = 11` steps. **Expected cost is `11`**, while worst-case cost remains `101` steps. This is a probabilistic expectation, not an amortized proof.

**Exercise 4.** A binary counter increments four times starting from `0000`. List the bit-flip cost of each increment and compute the total.

*Hint:* `0000→0001` flips `1` bit; `0001→0010` flips `2`; `0010→0011` flips `1`; `0011→0100` flips `3`. Total `7` flips across `4` increments, consistent with the `< 2m = 8` bound.

## 11. Takeaways to apply

- **Worst-case per operation:** how much can a single operation cost in the worst scenario?
- **Amortized:** how is the total cost of **every valid operation sequence** bounded without needing randomness?
- **Average-case/expected:** what is the mean cost under a **specific probability distribution** over data or algorithmic choices?
- **Three amortized techniques:** aggregate total cost over the sequence, accounting with credits, or potential functions via `\hat c_i=c_i+\Phi_i-\Phi_{i-1}`.
- **Capacity-doubling dynamic array:** individual expansion is `O(n)`, yet `m` appends from empty cost `O(m)` total, giving `O(1)` amortized per append.

When choosing a data structure, always document **guarantee type, operation set, initial state, invariants, cost model, and probability assumptions (if any)**. Only then are complexity claims clear enough to compare designs and predict real performance.
