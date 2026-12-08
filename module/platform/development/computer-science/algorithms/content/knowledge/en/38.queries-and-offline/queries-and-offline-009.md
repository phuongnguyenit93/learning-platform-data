# Mo's Algorithm and Two-Boundary Movement Cost

**Mo's algorithm** is an **offline range-query processing technique** on arrays, especially useful when queries ask for a range statistic that lacks a simple prefix formula to answer immediately. Instead of recomputing from scratch for every range, Mo's **reorders queries** so the two endpoints of an active window move less, maintaining the answer via **single-element add/remove** operations.

For example: given an array with negative numbers, duplicates, and q queries **counting distinct values** in `[l,r)`. Counting each range directly can take O(qn). Mo's can use a frequency array, allowing O(1) element addition or removal, and sort queries by blocks of the left endpoint to reduce total window updates. With block size `B≈√n` and O(1) add/remove, a typical time bound is:

**O(n log n + q log q + qB + n⌈n/B⌉ + n)**,

where **`n log n`** appears in examples needing sorting for value compression; if inputs already lie in a small domain, that step can be omitted. When `B≈√n`, the movement term is typically written **O((n+q)√n)**; query sorting costs **O(q log q)**.

Crucially: **Mo's does not make an isolated query O(1)**. Once the window is in position, **reading the current answer can be O(1)**, yet **moving the window from the previous query to the next has a cost**. That total two-boundary movement cost is the core of the algorithm.

This lesson belongs to **Queries and Offline**. It covers static query specification, the `[L,R)` window invariant, the four add/remove loops, block partitioning and odd–even sorting, left/right movement bound proofs, the role of block size B, empty queries, coordinate compression, compatible aggregate functions, comparison with prefix sums / Fenwick / other offline algorithms, a **standalone Java 17+ program** with **exact sample output**, and verification via brute-force oracles.

## 1. Problem specification and offline requirement

Given a static array **`a[0..n−1]`** and q queries. The i-th query evaluates a function on the range:

**`[lᵢ,rᵢ)`**, with **`0≤lᵢ≤rᵢ≤n`**.

In the example problem, the question is:

**`distinct(l,r)` = number of distinct values appearing in `a[l],...,a[r−1]`**.

Queries can be **provided upfront before processing**, and answers are returned in **original order**. This is the essential condition for offline processing.

Example:

~~~text
a = [4, -1, 4, 2, 2, -1, 3, 4, -5, 3, 0, 0]

Q0 = [0,12) -> 6 distinct values
Q1 = [0, 4) -> 3 distinct values
Q2 = [2, 9) -> 5 distinct values
Q3 = [4, 8) -> 4 distinct values
Q4 = [5, 5) -> 0 (empty range)
~~~

Output must correspond to **`Q0,Q1,...`**, even if Mo's **executes Q1 before Q0** or in some other order.

### Why require a static array?

Basic Mo's assumes every query reads **the same array version**. If updates interleave with queries, reordering queries can alter the data state a query ought to see. In that case, use another algorithm or **Mo's with modifications** tracking an added time dimension.

### Mo's is a sorting strategy, not a standalone data structure

Mo's does not predefine solutions for every range function. The implementer must supply:

- **`add(pos)`:** add `a[pos]` into the window.
- **`remove(pos)`:** remove `a[pos]` from the window.
- **`answer()`:** read the maintained metric.

Actual complexity depends on the **cost of these three operations**.

## 2. Why is direct scanning usually too slow?

For a single query `[l,r)`, you can insert `a[l..r−1]` into a `HashSet` to count distinct values:

~~~text
distinct_naive(a,l,r):
    seen = empty set
    for i = l .. r-1:
        seen.add(a[i])
    return seen.size()
~~~

Assuming expected O(1) hash operations:

**`T_query=O(r−l)`**.

With q queries of length near n, total cost can reach:

**`O(qn)`**.

For `n=q=100000`, rescanning nearly 100,000 elements per query can take billions of steps.

### Cannot subtract two distinct prefixes

For sums, we have:

**`sum(l,r)=P[r]−P[l]`**.

Yet if we define **`D[k]` = distinct values in `[0,k)`**, then:

**`distinct(l,r) ≠ D[r]−D[l]`** in general.

Example:

~~~text
a = [7, 7, 8]

D = [0, 1, 1, 2]
distinct([1,3)) = 2
D[3] - D[1] = 2 - 1 = 1
~~~

When stripping off the prefix, values appearing in both the stripped prefix and the remaining suffix cannot be handled by plain subtraction. That is why we maintain frequencies or use another offline structure.

## 3. Current window as a half-open range `[L,R)`

Mo's maintains two integer variables:

**`L`** = current left boundary.

**`R`** = current **exclusive** right boundary.

Elements currently inside the window are:

**`a[L],a[L+1],...,a[R−1]`**.

Index invariant:

**`0≤L≤R≤n`**.

Initialization:

**`L=0, R=0`**,

an empty window.

After processing query `[l,r)`, the algorithm must reach:

**`L=l, R=r`**,

with the maintained state representing **exactly** the elements of that range.

### Why use `[L,R)` instead of `[L,R]`?

- Empty ranges are naturally represented by `L=R`.
- Window size is `R−L`.
- A single element at `i` is `[i,i+1)`.
- Advancing `R++` adds the exact old `a[R]`.
- Decrementing `--R` then removing `a[R]` removes the exact previous last element.

Closed intervals also work if implemented consistently; in Java, however, `[L,R)` typically reduces off-by-one mistakes.

## 4. The four boundary movement loops

To transform window `[L,R)` into `[l,r)`, a safe order is:

~~~text
while L > l:
    L = L - 1
    add(L)

while R < r:
    add(R)
    R = R + 1

while L < l:
    remove(L)
    L = L + 1

while R > r:
    R = R - 1
    remove(R)
~~~

After all four loops:

**`L=l` and `R=r`**.

### Why does this order matter?

Expanding left and expanding right **first**, and shrinking left/right afterward, keeps the window valid across empty queries and distant disjoint segments.

Suppose the current window is `[0,2)` and the next query is `[5,5)`. Shrinking left first from `L=0` to 5 while `R` is still 2 would call `remove` on `a[2],a[3],a[4]`, which are not in the window. The safe order **expands `R` to 5 first**, then removes `a[0..4]`.

**Changing `L`/`R` without calling the matching `add`/`remove` is wrong.** The maintained statistic would no longer reflect the current window.

## 5. Invariant of `add`/`remove` operations

For distinct counting, after every step, maintain:

**`freq[v]` = number of occurrences of value `v` in window `[L,R)`**.

And:

**`distinct` = number of values `v` with `freq[v]>0`**.

When adding element `x`:

~~~text
if freq[x] == 0:
    distinct++
freq[x]++
~~~

When removing element `x`:

~~~text
freq[x]--
if freq[x] == 0:
    distinct--
~~~

Precondition for `remove`:

**`freq[x]>0` before decrementing**,

because only an element currently inside the window may be removed.

### Example with duplicates

With window `[4,−1,4]`:

- `freq[4]=2`.
- `freq[−1]=1`.
- `distinct=2`.

Removing one 4 leaves `freq[4]=1`; **`distinct` remains 2**.

Removing the second 4 sets `freq[4]=0`; now **`distinct` drops to 1**.

**Never increment `distinct` on every `add` or decrement `distinct` on every `remove`**, because operations can add or remove copies of an already-present value.

## 6. When data is negative or huge: coordinate compression

A simple frequency array:

~~~text
freq[value]
~~~

only makes sense if `value` lies in a small, nonnegative, known index range.

Yet `a[i]` can be:

- `−1` or `Integer.MIN_VALUE`.
- `Integer.MAX_VALUE`.
- Billions of distinct values with huge gaps.

You cannot allocate a `freq` array indexed directly from `−2³¹` to `2³¹−1`.

### Coordinate compression

1. Copy and sort the values of `a`.
2. Deduplicate to build a sorted array **`unique`** of distinct values.
3. Map each `a[i]` to its **rank** from 0 to `d−1`, where `d` is the total distinct count.
4. Use **`freq[rank]`**, needing only `d` slots.

Example:

~~~text
a      = [4, -1, 4, 2, -1]
unique = [-1, 2, 4]
rank   = [ 2, 0, 2, 1,  0]
~~~

Equal elements share the same rank; distinct elements have different ranks. Hence counting ranks with positive frequency is **equivalent** to counting distinct original values.

### Cost

For `n` `int`s:

- Sorting: O(n log n).
- Building `unique`: O(n).
- Binary search for each element's rank: O(n log n).
- Memory O(n).

If input values already lie in a small range, skip compression and index `freq` directly. Using a `HashMap` for frequencies avoids compression sorting at the cost of different overhead, hashing, and memory characteristics.

## 7. Why does reordering queries save work?

If queries are answered strictly in input order, `L` and `R` can sweep back and forth across nearly the whole array repeatedly.

Example alternating queries:

~~~text
[0,n)
[n-1,n)
[0,n)
[n-1,n)
...
~~~

Each transition can shift the left endpoint nearly `n` steps. With `q` queries, **movement cost can be Θ(qn)**.

Mo's sorts queries into an order that shrinks total distance. Classic idea:

1. Partition left indices into **contiguous blocks of size B**.
2. Sort queries by the block containing `l`.
3. Within the same block, sort by `r`.

Thus `L` stays confined within a narrow block region, while `R` moves in a controlled sweep across that block's queries.

### Crucial: sorting does not alter the problem

Mo's only **reorders computation**. After evaluating each query, its result is written to **`answer[originalId]`**.

Callers still receive results in the exact order they submitted.

## 8. Left-boundary block partitioning

Choose block size **`B≥1`**.

For query `[l,r)`, define:

**`block(l)=floor(l/B)`**.

Positions:

- `0..B−1` belong to block 0.
- `B..2B−1` belong to block 1.
- `2B..3B−1` belong to block 2.
- And so on up to `n`.

We usually pick:

**`B≈floor(√n)`**

to balance both types of boundary moves when `q` is comparable to `n`.

### Empty queries at the end of the array

Under `[l,r)`, `[n,n)` is a **valid** empty range. Then `l=n` gets assigned to a trailing boundary block via `floor(n/B)`. No `a[n]` access occurs because loops only call `add`/`remove` on elements actually inside the window.

### Case `n=0`

`B` must stay **at least 1** to prevent division by `B=0`. Any valid query on an empty array must be `[0,0)`.

A safe choice:

**`B=max(1,floor(sqrt(max(1,n))))`**.

## 9. Standard sorting and the odd–even variant

Standard order:

~~~text
Compare queries A,B:
    blockA = A.l / B
    blockB = B.l / B

    if blockA != blockB:
        sort by block increasing
    else:
        sort by r increasing
~~~

In pseudocode, `B` could collide between **query B** and **block size B**; in real code, name variables clearly like `q1,q2,blockSize` to avoid ambiguity.

### Odd–even variant

A common optimization:

- **Even** left block: sort `r` **ascending**.
- **Odd** left block: sort `r` **descending**.

Example:

~~~text
Block 0: r small -> large
Block 1: r large -> small
Block 2: r small -> large
Block 3: r large -> small
~~~

When stepping from one block to the next, `R` resumes near its current position, typically reducing large jumps of `R`.

### Does not change the basic asymptotic bound

Odd–even sorting typically improves **practical constant factors** rather than turning Mo's into O(q) queries. In worst-case analysis, `R` can still sweep O(n) within each block plus cross-block transitions.

### Tie-breaking

If two queries share the same block and `r`, break ties by **original id** for deterministic ordering. This keeps debug logs and sample outputs reproducible across runs.

## 10. Example sorting 11 queries with `B=3`

Consider array of length `n=12`:

~~~text
a = [4, -1, 4, 2, 2, -1, 3, 4, -5, 3, 0, 0]
B = 3
~~~

Queries in original order:

| ID | Range `[l,r)` | True distinct |
| --- | --- | ---: |
| Q0 | `[0,12)` | 6 |
| Q1 | `[0,4)` | 3 |
| Q2 | `[2,9)` | 5 |
| Q3 | `[4,8)` | 4 |
| Q4 | `[5,5)` | 0 |
| Q5 | `[8,12)` | 3 |
| Q6 | `[10,12)` | 1 |
| Q7 | `[12,12)` | 0 |
| Q8 | `[1,11)` | 6 |
| Q9 | `[3,7)` | 3 |
| Q10 | `[7,11)` | 4 |

Sorted by **increasing left block, `r` ascending in even blocks and descending in odd blocks**, the processing order is:

**`Q1, Q2, Q8, Q0, Q3, Q9, Q4, Q10, Q5, Q6, Q7`**.

Sorted ID array:

~~~text
[1, 2, 8, 0, 3, 9, 4, 10, 5, 6, 7]
~~~

Answers returned to the user remain in **`Q0..Q10`** order:

~~~text
[6, 3, 5, 4, 0, 3, 1, 0, 6, 3, 4]
~~~

### Why not print in sorted order?

Printing immediately while iterating sorted queries outputs **`Q1`**'s answer first instead of **`Q0`**'s. An API taking a query list and returning an answer array must write to **`answer[id]`** to preserve semantics.

## 11. Detailed table of two-boundary movement costs

Start at `L=0,R=0`. Each row moves the current window to the next query's range. Under the four-loop order in Section 4, step counts for `L` and `R` equal the absolute boundary shifts between consecutive queries.

| Query processed | Target range | L after | R after | L steps | R steps | Distinct |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Q1 | `[0,4)` | 0 | 4 | 0 | 4 | 3 |
| Q2 | `[2,9)` | 2 | 9 | 2 | 5 | 5 |
| Q8 | `[1,11)` | 1 | 11 | 1 | 2 | 6 |
| Q0 | `[0,12)` | 0 | 12 | 1 | 1 | 6 |
| Q3 | `[4,8)` | 4 | 8 | 4 | 4 | 4 |
| Q9 | `[3,7)` | 3 | 7 | 1 | 1 | 3 |
| Q4 | `[5,5)` | 5 | 5 | 2 | 2 | 0 |
| Q10 | `[7,11)` | 7 | 11 | 2 | 6 | 4 |
| Q5 | `[8,12)` | 8 | 12 | 1 | 1 | 3 |
| Q6 | `[10,12)` | 10 | 12 | 2 | 0 | 1 |
| Q7 | `[12,12)` | 12 | 12 | 2 | 0 | 0 |
| **Total** | | | | **18** | **26** | |

Thus:

**Total L moves = 18**.

**Total R moves = 26**.

**Total two-boundary moves = 44**.

Starting empty and ending empty, the program makes:

**22 `add` calls and 22 `remove` calls**.

We have the accounting invariant:

**`addCalls + removeCalls = leftMoves + rightMoves = 44`**.

### `add` count need not equal `remove` count

In the example they match because both initial and final windows are empty. If the final query leaves `t` elements in the window:

**`addCalls−removeCalls=t`**,

assuming each `add`/`remove` updates one position and the initial window is empty.

Do not assume `add=remove` always holds. The universal invariant is that `add+remove` equals total boundary steps.

## 12. Proof of left-boundary movement bound

With block size B, every `l` in one block satisfies:

**`bB ≤ l < min((b+1)B,n+1)`**.

Because queries are sorted by increasing block index, split `L` movements into:

1. **Within the same block:** any two `l` values differ by less than B (or O(B)); each intra-block `L` transition costs O(B). Across q queries, total is O(qB).
2. **Moving to a new block:** block index increases. Long-term forward progress across blocks sums to at most O(n); intra-block oscillations are already covered by O(qB).

Hence:

**`Moves_L = O(qB+n)`**.

This is a **total distance upper bound**, not a per-query bound. A single query in a new block can jump `L` far; what matters is that cross-block jumps never bounce back and forth arbitrarily because block index increases monotonically.

### What without block sorting?

If `l` alternates between 0 and `n−1`, total distance can be **Θ(qn)**. Block sorting eliminates repeated long jumps.

## 13. Proof of right-boundary movement bound

Consider queries whose `l` falls in **one fixed block**.

When sorted ascending by `r`, `R` moves **monotonically in one direction** inside that block. With odd–even sorting, direction is descending on odd blocks. Within one block, total `R` travel across that block's queries is at most **O(n)**, aside from entering the block.

The number of left blocks containing queries is at most:

**`O(⌈(n+1)/B⌉)`**.

Moving `R` from the previous block to the next also costs at most O(n) each time. Combining:

**`Moves_R=O(n⌈(n+1)/B⌉)`**.

Usually written concisely as:

**`O(n²/B+n)`**.

### Meaning of the two terms

- Smaller `B` ⇒ more blocks ⇒ `R` can sweep the `n`-element range more times.
- Larger `B` ⇒ fewer blocks ⇒ `R` moves less, yet `L` can oscillate wider inside each block.

This is the **trade-off to balance**.

### Odd–even is not required for the `O(n²/B)` proof

Sorting `r` ascending in every block still achieves O(n²/B). The odd–even variant mainly trims `R` jumps at block transitions, often helping benchmarks without altering the asymptotic theorem.

## 14. Total movement cost formula

Let:

**`M_L` = number of single-step increments/decrements of `L`**.

**`M_R` = number of single-step increments/decrements of `R`**.

If `add`/`remove` cost O(1) each, window update time is proportional to:

**`M = M_L + M_R`**.

From the two upper bounds:

**`M=O(qB+n²/B+n)`**

for `1≤B≤n` when `n>0`.

When `B≈√n`:

- `qB=O(q√n)`.
- `n²/B=O(n√n)`.

Therefore:

**`M=O((n+q)√n)`**.

### Don't forget other costs

The full program must also:

- Compress values if needed: **O(n log n)**.
- Construct query records: **O(q)**.
- Sort queries: **O(q log q)**.
- Store answers: **O(q)**.

A complete bound for the Java program with compression is:

**`O(n log n + q log q + qB + n²/B + n)`**.

If `add`/`remove` cost **`T_update`**, the movement part becomes:

**`O((qB+n²/B+n)·T_update)`**,

while reading answers costs O(q·T_answer).

Do not look solely at `M` while ignoring window aggregate operation costs.

## 15. Choosing block size `B` when `q` differs from `n`

`B≈√n` is an easy-to-remember default and usually reasonable when **`q` is on the order of `n`**.

Looking at the leading movement terms:

**`f(B)=qB+n²/B`**.

Treating `B` temporarily as a positive real number and dropping constants:

**`f'(B)=q−n²/B²`**.

Setting to 0:

**`B≈n/√q`**.

Since `B` must be a positive integer and no larger than the meaningful input size, clamp to an appropriate range. This formula gives an **approximate asymptotic balance**, not guaranteed optimal wall-clock runtime.

### Case `q≪n`

With just a handful of queries, running compression, sorting queries, and setting up Mo's can cost more than scanning the `q` ranges directly. Use larger `B` or simply **skip Mo's**.

### Case `q≫n`

Smaller block sizes shrink `qB`. However, huge `q` makes sorting `q log q` and writing answers large as well.

### Choosing via benchmarking

Benchmark candidates like:

**`max(1,√n/2), √n, 2√n, n/√max(1,q)`**

on real workloads. Count `L`/`R` moves to see how `B` changes traversal behavior, rather than watching total runtime alone (which includes cache/JVM/GC noise).

## 16. Why is Mo's offline and unable to answer queries immediately?

We need the full query set to **sort before executing**. If an application receives one query and must reply immediately before knowing the next query, full-batch sorting cannot be used directly.

Key distinction:

- **Offline:** full query batch known; can reorder and return by original ID.
- **Online:** must answer at the moment a query arrives; needs maintained structures like segment trees, Fenwick trees, persistent structures, or another index depending on the function.

### Not every offline algorithm is Mo's

- Prefix sums answer static range sums in O(1) without reordering.
- Sorting queries by `r` and using a Fenwick tree on **last occurrence** also answers distinct count offline.
- Coordinate sweep line uses problem-specific data structures.
- Parallel binary search, CDQ divide-and-conquer, and offline dynamic connectivity are other techniques.

Mo's is especially attractive when **cheap `add`/`remove` exist** yet no simple static query formula exists.

## 17. When is Mo's a poor choice?

**Plain range sum:** Prefix sum builds in O(n), queries in O(1), usually outperforming Mo's.

**Plain range XOR:** Prefix XOR also answers in O(1).

**Static distinct count:** Mo's is easy to learn and flexible; however, offline **last occurrence + Fenwick tree** runs in O((n+q) log n) after suitable preprocessing/compression. Never claim Mo's is strictly optimal for all distinct query batches.

**Static range min:** Sparse table preprocesses in O(n log n) and answers min in O(1) for idempotent operations with overlapping blocks. Compare memory budgets and query types.

**A single query:** Scanning `[l,r)` directly beats Mo's setup cost.

### Selection rule

Prefer Mo's only when:

1. Queries run on the same static data.
2. Offline processing is allowed.
3. Adding/removing one element at window boundaries updates the aggregate **cheaply**.
4. Query count is large enough to amortize sorting and compression.
5. No clearly superior specialized structure exists for that exact operation.

## 18. Which window functions maintain in O(1)?

Mo's does not prescribe the statistic formula; each problem must design its own state.

| Range function | Add `a[pos]` | Remove `a[pos]` | Notes |
| --- | --- | --- | --- |
| Sum | `sum+=x` | `sum−=x` | Static prefix sum is usually faster |
| XOR | `xor^=x` | `xor^=x` | Prefix XOR is faster |
| Distinct count | If `freq[x]==0` then `distinct++` | If `freq[x]` becomes 0 then `distinct--` | Needs `freq` and compression |
| Count equal to fixed `v` | Increment counter if `x==v` | Decrement counter if `x==v` | Can use prefix indicator |
| Frequency-weighted sum of squares | Update via `freq[x]` before increment | Update via `freq[x]` before decrement | E.g., "powerful array" |
| Median / k-th element | Not always O(1) | Not always O(1) | May need BIT/tree O(log n) |
| Mode (most frequent value) | Not automatically O(1) | Not automatically O(1) | Needs extra tracking / update cost |

An operation with **cheap `add` but hard `remove`** may not fit standard Mo's, because boundaries generally move **in both directions**.

### Associativity and commutativity alone are insufficient

Many think "any associative merge works in O(1) with Mo's." False: removing an element from an aggregate requires **inverting its contribution**.

For instance, the minimum of a multiset cannot update in O(1) from just the old minimum if you remove the current minimum element without knowing the second smallest.

## 19. Extended example: powerful array

A classic problem asks:

**`F(l,r)=Σ_v v·freq_v([l,r))²`**,

where `v` is the element value and `freq_v` is its count in the range.

Adding an element with value `x` whose prior frequency is `freq[x]=f` changes F by:

**`ΔF = x·((f+1)²−f²)=x·(2f+1)`**.

Removing an element `x` with prior frequency `f≥1` changes F by:

**`ΔF = x·((f−1)²−f²)=−x·(2f−1)`**.

Thus:

~~~text
add(x):
    answer += x * (2*freq[x] + 1)
    freq[x]++

remove(x):
    answer -= x * (2*freq[x] - 1)
    freq[x]--
~~~

Each add/remove takes only O(1) arithmetic on `freq[x]`, making Mo's a natural fit.

### Overflow warning

If `|x|` or `n` is large, `F` can exceed `long`. Analyze mathematical bounds of the objective, choose `long`/`BigInteger` or checked math, and never assume products and sums fit in `int`.

### Distinguish value and rank

If coordinate-compressed, **`freq` uses `rank`**, yet computing `F` still requires the **original value `x`**—do not substitute `rank` for `x` and alter the objective function.

## 20. Empty queries, duplicates, boundary `n`, and negative data

Mo's must cleanly handle:

**Empty array `n=0`:** only query `[0,0)` is valid, with `distinct=0`.

**Empty range `[l,l)`:** `distinct=0`, whether `l=0`, `l=n`, or in the middle.

**Full range `[0,n)`:** distinct count of the entire array.

**Single-element query `[i,i+1)`:** `distinct=1`.

**Duplicate queries:** each query has its own `id`; answers may match yet every `answer[id]` must be filled.

**Negative or extreme `int` values:** compression handles frequencies without indexing arrays by raw values.

**Invalid queries:** `l<0`, `r>n`, or `l>r` must be explicitly rejected; never silently swap `[l,r)` to `[r,l)` or clamp bounds.

### An empty range does not always cost 0 to transition to

If the current window is `[0,n)` and the next query is `[n,n)`, the algorithm must remove `n` elements. The final answer is 0, yet the **state transition cost** can still be Θ(n).

Conversely, moving from `[n,n)` to `[n,n)` costs 0 moves.

## 21. Why must the order of the four loops be checked carefully?

Mo's variants may adjust `R` before `L` or `L` before `R`, yet **not every ordering of the four loops** keeps intermediate states valid.

Consider window `[0,2)` moving to `[5,5)`:

- Running **`while L<5: remove(a[L++])`** before expanding `R` tries to remove `a[2],a[3],a[4]` while they are not resident.
- Expanding `R` to 5 before shrinking `L` to 5 keeps every `remove` valid.

The code here uses:

1. Expand left.
2. Expand right.
3. Shrink left.
4. Shrink right.

This is easy to verify for arbitrary half-open ranges, including empty ranges far from the current window.

### Double-check half-open increments in code

- Expand left: **`add(--L)`**.
- Expand right: **`add(R++)`**.
- Shrink left: **`remove(L++)`**.
- Shrink right: **`remove(--R)`**.

Mistakenly writing **`remove(R--)`** removes `a[R]`, which lies **outside** `[L,R)` and may access `a[n]`.

## 22. Proof of Mo's correctness via invariants

Two independent parts must be proven.

### Part A — Window state is always accurate

Invariant:

**After every `add`/`remove` at a boundary, `freq` holds the exact multiset counts of values in `[L,R)`.**

Base case: `[0,0)` is empty, all `freq=0`, `distinct=0`.

Inductive step:

- When expanding left/right, adds the single element entering the window; `freq` and `distinct` update accurately.
- When shrinking left/right, removes the single element leaving the window; `freq` and `distinct` update accurately.
- No step adds or removes a position outside the window under the chosen loop ordering.

Hence when `L=l,R=r`, `distinct` equals the exact distinct count in `[l,r)`.

### Part B — Every query is returned at its right slot

Each query gets `id` from 0 to `q−1`. Sorting reorders only **record copies**, leaving `l,r,id` untouched.

When the window matches query `id=i`, we record:

**`answer[i]=distinct`**.

Because every query executes once, every `answer[i]` holds the right answer for the i-th original query.

### Correctness does not depend on sort order

Provided `add`/`remove` and the window invariant hold, Mo's computes **accurate answers** under any query ordering. Block sorting is for **reducing cost**, not a logical prerequisite for answer correctness.

## 23. Difference between pointer move count and runtime

Suppose a run reports:

**`M_L=18, M_R=26, M=44`**.

This means boundaries crossed an index 44 times, and if each step triggers one `add`/`remove`, there were 44 aggregate updates.

Actual runtime also includes:

- Compressing 12 initial values.
- Allocating and sorting 11 query objects.
- Accessing `freq`/`rank` arrays.
- Checking `while` conditions.
- Memory layout, cache, and JVM JIT effects.
- Writing results and stdout.

Thus **44 is not a nanosecond count or exact CPU op count**. It is a **logical metric for comparing sorting policies** within the same model.

### When `add`/`remove` cost O(log n)

If each boundary move updates a Fenwick tree or balanced tree, those 44 moves perform 44 updates costing up to O(log n) each, no longer O(44) unit operations.

When analyzing Mo's for a complex function, write:

**`O(sortCost + M·updateCost + q·answerCost)`**,

and plug in the true complexity of each piece.

## 24. Complete Java 17+: Mo's counting distinct values

The following program is designed to compile as a single file **`MoTwoBoundaryMovesDemo.java`**.

It contains:

1. **`Range(left,right)`:** half-open query `[l,r)`.
2. **`Query(left,right,id)`:** record with original id for offline sorting.
3. **`Compressed`:** compresses `int` values, supporting negatives and both 32-bit extremes.
4. **`Window`:** maintains `freq`, `distinct`, and `add`/`remove` counters; throws if removing a nonresident element.
5. **`solve`:** sorts by block and odd–even `r`; runs the exact four `while` loops and counts `L`/`R` moves.
6. **`bruteDistinct`:** independent `HashSet` oracle to verify small examples.
7. **`show`:** prints answers in original order, processing order, and move counts.

**No array updates occur in this algorithm.** Input is treated as static throughout the entire query batch.

~~~java
import java.util.Arrays;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

public class MoTwoBoundaryMovesDemo {

    record Range(int left, int right) {}

    record Query(int left, int right, int id) {}

    record Compressed(int[] ranks, int distinctValues) {}

    record Result(
            int[] answers,
            int[] processingOrder,
            long leftMoves,
            long rightMoves,
            long addCalls,
            long removeCalls,
            int blockSize) {}

    static final class Window {
        private final int[] ranks;
        private final int[] freq;
        private int distinct;
        private long adds;
        private long removes;

        Window(Compressed compressed) {
            ranks = compressed.ranks();
            freq = new int[compressed.distinctValues()];
        }

        void add(int pos) {
            int x = ranks[pos];

            if (freq[x] == 0) {
                distinct++;
            }

            freq[x]++;
            adds++;
        }

        void remove(int pos) {
            int x = ranks[pos];

            if (freq[x] <= 0) {
                throw new AssertionError(
                        "Removing a nonresident element");
            }

            freq[x]--;

            if (freq[x] == 0) {
                distinct--;
            }

            removes++;
        }

        int distinctCount() {
            return distinct;
        }

        long adds() {
            return adds;
        }

        long removes() {
            return removes;
        }
    }

    static Compressed compress(int[] values) {
        int[] sorted = values.clone();
        Arrays.sort(sorted);

        // Keep unique values at the front of sorted.
        int distinctValues = 0;

        for (int value : sorted) {
            if (distinctValues == 0
                    || sorted[distinctValues - 1] != value) {
                sorted[distinctValues++] = value;
            }
        }

        int[] unique =
                Arrays.copyOf(sorted, distinctValues);

        int[] ranks = new int[values.length];

        for (int i = 0; i < values.length; i++) {
            int rank = Arrays.binarySearch(
                    unique, values[i]);

            if (rank < 0) {
                throw new AssertionError(
                        "Compression lookup failed");
            }

            ranks[i] = rank;
        }

        return new Compressed(ranks, distinctValues);
    }

    static Result solve(
            int[] values, Range[] ranges, int blockSize) {

        Objects.requireNonNull(values, "values");
        Objects.requireNonNull(ranges, "ranges");

        if (blockSize <= 0) {
            throw new IllegalArgumentException(
                    "blockSize must be positive");
        }

        int n = values.length;
        Query[] ordered = new Query[ranges.length];

        for (int i = 0; i < ranges.length; i++) {
            Range range = Objects.requireNonNull(
                    ranges[i], "range");

            if (range.left() < 0
                    || range.right() < range.left()
                    || range.right() > n) {
                throw new IllegalArgumentException(
                        "invalid half-open query: " + range);
            }

            ordered[i] = new Query(
                    range.left(), range.right(), i);
        }

        Arrays.sort(ordered, (a, b) -> {
            int blockA = a.left() / blockSize;
            int blockB = b.left() / blockSize;

            if (blockA != blockB) {
                return Integer.compare(blockA, blockB);
            }

            // Even block: ascending right.
            // Odd block: descending right.
            int byRight = (blockA & 1) == 0
                    ? Integer.compare(a.right(), b.right())
                    : Integer.compare(b.right(), a.right());

            return byRight != 0
                    ? byRight
                    : Integer.compare(a.id(), b.id());
        });

        int[] answers = new int[ranges.length];
        int[] processingOrder = new int[ranges.length];

        // q=0: skip compression and all pointer work.
        if (ranges.length == 0) {
            return new Result(
                    answers, processingOrder,
                    0L, 0L, 0L, 0L, blockSize);
        }

        Compressed compressed = compress(values);
        Window window = new Window(compressed);

        int left = 0;
        int right = 0;
        long leftMoves = 0L;
        long rightMoves = 0L;

        for (int step = 0; step < ordered.length; step++) {
            Query query = ordered[step];
            processingOrder[step] = query.id();

            // Expand first, then shrink.
            while (left > query.left()) {
                window.add(--left);
                leftMoves++;
            }

            while (right < query.right()) {
                window.add(right++);
                rightMoves++;
            }

            while (left < query.left()) {
                window.remove(left++);
                leftMoves++;
            }

            while (right > query.right()) {
                window.remove(--right);
                rightMoves++;
            }

            if (left != query.left()
                    || right != query.right()) {
                throw new AssertionError(
                        "Window bounds do not match query");
            }

            answers[query.id()] =
                    window.distinctCount();
        }

        if (window.adds() + window.removes()
                != leftMoves + rightMoves) {
            throw new AssertionError(
                    "Pointer-movement accounting failed");
        }

        return new Result(
                answers,
                processingOrder,
                leftMoves,
                rightMoves,
                window.adds(),
                window.removes(),
                blockSize);
    }

    static int bruteDistinct(
            int[] values, Range range) {

        Set<Integer> unique = new HashSet<>();

        for (int i = range.left(); i < range.right(); i++) {
            unique.add(values[i]);
        }

        return unique.size();
    }

    static void show(
            String label, int[] values,
            Range[] queries, int blockSize) {

        int[] original = values.clone();
        Result result = solve(values, queries, blockSize);

        for (int i = 0; i < queries.length; i++) {
            int brute = bruteDistinct(values, queries[i]);

            if (result.answers()[i] != brute) {
                throw new AssertionError(
                        "Mo and brute disagree: " + label);
            }
        }

        if (!Arrays.equals(values, original)) {
            throw new AssertionError(
                    "Input array was modified");
        }

        long totalMoves =
                result.leftMoves() + result.rightMoves();

        System.out.println(
                label + " answers: "
                + Arrays.toString(result.answers()));

        System.out.println(
                label + " order: "
                + Arrays.toString(result.processingOrder()));

        System.out.println(
                label + " moves: L=" + result.leftMoves()
                + ", R=" + result.rightMoves()
                + ", add=" + result.addCalls()
                + ", remove=" + result.removeCalls()
                + ", total=" + totalMoves
                + ", block=" + result.blockSize());
    }

    public static void main(String[] args) {

        int[] mixed = {
                4, -1, 4, 2, 2, -1, 3, 4, -5, 3, 0, 0
        };

        Range[] mixedQueries = {
                new Range(0, 12),
                new Range(0, 4),
                new Range(2, 9),
                new Range(4, 8),
                new Range(5, 5),
                new Range(8, 12),
                new Range(10, 12),
                new Range(12, 12),
                new Range(1, 11),
                new Range(3, 7),
                new Range(7, 11)
        };

        show("Mixed", mixed, mixedQueries, 3);

        show("Repeated",
                new int[] {7, 7, 7, 7},
                new Range[] {
                        new Range(0, 4),
                        new Range(1, 3),
                        new Range(2, 2),
                        new Range(0, 1)
                },
                2);

        show("Extremes",
                new int[] {
                        Integer.MIN_VALUE,
                        Integer.MAX_VALUE,
                        Integer.MIN_VALUE,
                        0,
                        Integer.MAX_VALUE
                },
                new Range[] {
                        new Range(0, 5),
                        new Range(1, 4),
                        new Range(0, 3),
                        new Range(4, 4),
                        new Range(2, 5)
                },
                2);

        show("Empty array",
                new int[] {},
                new Range[] {
                        new Range(0, 0),
                        new Range(0, 0)
                },
                1);

        show("No queries",
                new int[] {4, -1, 4},
                new Range[] {},
                2);

        show("Single query",
                mixed,
                new Range[] {new Range(2, 7)},
                3);
    }
}
~~~

Compile and run with **JDK 17 or newer**:

~~~bash
javac -encoding UTF-8 MoTwoBoundaryMovesDemo.java
java MoTwoBoundaryMovesDemo
~~~

**Standard output, consisting of 18 lines:**

~~~text
Mixed answers: [6, 3, 5, 4, 0, 3, 1, 0, 6, 3, 4]
Mixed order: [1, 2, 8, 0, 3, 9, 4, 10, 5, 6, 7]
Mixed moves: L=18, R=26, add=22, remove=22, total=44, block=3
Repeated answers: [1, 1, 0, 1]
Repeated order: [3, 1, 0, 2]
Repeated moves: L=4, R=6, add=5, remove=5, total=10, block=2
Extremes answers: [3, 3, 2, 0, 3]
Extremes order: [2, 1, 0, 4, 3]
Extremes moves: L=6, R=6, add=6, remove=6, total=12, block=2
Empty array answers: [0, 0]
Empty array order: [0, 1]
Empty array moves: L=0, R=0, add=0, remove=0, total=0, block=1
No queries answers: []
No queries order: []
No queries moves: L=0, R=0, add=0, remove=0, total=0, block=2
Single query answers: [4]
Single query order: [0]
Single query moves: L=2, R=7, add=7, remove=2, total=9, block=3
~~~

### Reading the output lines

**`Mixed`:** `B=3`; Mo's processes the 11 sorted IDs yet returns 11 answers in original order. Two-boundary move cost is `18+26=44`.

**`Repeated`:** one value repeated many times, yet distinct stays 1 for nonempty ranges. Query `[2,2)` equals 0.

**`Extremes`:** data includes `Integer.MIN_VALUE` and `Integer.MAX_VALUE`; compression works cleanly because raw values are not used as `freq` indices.

**`Empty array`:** two valid empty queries execute zero adds/removes.

**`No queries`:** `q=0`, skipping compression and boundary moves; both answers and order are empty arrays.

**`Single query`:** Mo's still computes accurately, moving boundaries to `[2,7)` in 9 steps; scanning the 5 elements directly makes more sense for a single query.

## 25. What makes Java code more trustworthy than an abbreviated sketch?

A short sketch usually has only a comparator and four `while` loops. Production-grade educational code adds:

**Index contract:** check `0≤l≤r≤n` before sorting to reject invalid queries.

**Negative and extreme value compression:** use `Arrays.sort` + distinct + `binarySearch` to build ranks. Never use `abs(value)` or raw `value` as an index.

**Zero length:** when `n=0` and `q>0`, all valid queries must be `[0,0)` with zero array accesses.

**Immutable input:** `compress` works on a clone of the array without sorting `original`.

**Original ID:** comparator reorders only records; results store by original `id`, preventing swapped outputs.

**Explicit tie-breaking:** comparator checks `id`, keeping sample ordering reproducible.

**Valid removal guard:** if `freq[x]≤0` before removing, throw `AssertionError` rather than letting frequencies go negative and silently corrupting distinct counts.

**Logical cost accounting:** track `leftMoves`, `rightMoves`, `adds`, `removes` independently and assert consistency.

**Scoped problem:** `solve` handles batches on static arrays without pretending to support interleaved updates.

### On code complexity

Compression O(n log n), sorting `q` queries O(q log q), moves per total bound. Memory O(n+q), covering `ranks`, sorted clone, `freq`, query records, order IDs, and answers.

When `q=0`, the code returns right after validating queries and sorting an empty array, **skipping compression**. When `n=0` and `q>0`, compression produces an empty array and performs no adds/removes, completely safe.

## 26. Independent QA: verifying against a direct oracle

One way to test Mo's is a simple, unoptimized oracle:

~~~text
BRUTE_DISTINCT(a,l,r):
    s = empty set
    for index = l .. r-1:
        s.add(a[index])
    return size(s)
~~~

Generate thousands of random arrays and valid `[l,r)` queries. For each batch, verify:

**`answerMo[i] == BRUTE_DISTINCT(a,query[i])`**.

The oracle uses no block sorting, no `L`/`R` window, and no Mo's `freq`, catching off-by-one bugs, duplicate bugs, and wrong answer ordering.

### Test cases to include

1. `n=0, q=0`.
2. `n=0`, multiple `[0,0)`.
3. `n=1`, queries `[0,0),[0,1),[1,1)`.
4. Constant array.
5. All-distinct array.
6. Arrays with negatives, 0, and `Integer.MIN_VALUE`/`Integer.MAX_VALUE`.
7. Queries `[0,n)` and `[n,n)`.
8. Query `l=r` in the middle of the array.
9. Identical duplicate queries.
10. Queries whose `l` shares one block while `r` varies wildly.
11. Queries in consecutive and distant blocks.
12. Small `q`, large `q`; `B=1`, `B≈√n`, `B=n`, and `B>n`.
13. Reversing input query order: answers must permute identically while each segment's value stays unchanged.
14. Bijective renaming of `a` values: distinct answers stay unchanged.
15. Total boundary moves and total `add+remove` calls must match.
16. Invalid queries must be rejected without silently clamping bounds.

### Testing cost differs from testing answers

A buggy comparator can still return **accurate distinct counts** because the four movement loops still converge to `[l,r)`, yet step counts can blow up to Θ(qn).

Therefore QA has **two distinct goals**:

- Answer correctness via oracle.
- Sort logic, move counters, and cost checks on adversarial traces.

## 27. Useful invariants / metamorphic properties

For `distinct`:

**`0≤distinct(l,r)≤r−l`**.

**`distinct(l,l)=0`**.

**If `r=l+1`, `distinct=1`**.

**Extending a segment by one element:** `distinct` increases by at most 1 and never decreases.

**Shrinking a segment by removing one element:** `distinct` decreases by at most 1 and never increases.

**Bijective relabeling of values:** `distinct` stays unchanged.

**Reordering queries:** the multiset/mapping of query→answer stays unchanged; only output array slots move with the new order.

**Repeating a query multiple times:** all copies receive the exact same answer.

### State invariants

**`addCalls+removeCalls = leftMoves+rightMoves`**.

If the window starts empty:

**`addCalls−removeCalls = final window length`**.

After each processed query:

**`L=query.left` and `R=query.right`**.

Every frequency **`freq[x]≥0`**, and the sum of frequencies equals **`R−L`**.

These checks catch window-update bugs even before inspecting answers.

## 28. Why doesn't range sum need Mo's?

If the goal is:

**`sum(l,r)=Σ_{i=l}^{r−1}a[i]`**,

build a prefix array:

**`P[0]=0`, `P[i+1]=P[i]+a[i]`**.

Then:

**`sum(l,r)=P[r]−P[l]`**.

Complexity:

**O(n)** preprocessing, **O(1)** per query.

For `q` queries:

**O(n+q)** total, besides reading and outputting data.

This asymptotically dominates Mo's on **static** range sums. Mo's can maintain sums via add/remove, yet that is merely a **pedagogical illustration**, not the solution to choose.

### Distinct counting has another offline solution

You can sort queries by increasing `r` and use a Fenwick tree storing an indicator at the **last occurrence** of each value:

1. Upon visiting `a[r]`, remove the indicator at `a[r]`'s previous occurrence, if any.
2. Set `indicator=1` at `r`.
3. Query the indicator sum on `[l,r+1)` for queries ending at `r`.

Using compression/HashMap for last occurrence and a Fenwick tree, typical cost is O((n+q)log n) plus preprocessing depending on implementation.

**Takeaway:** learn Mo's for **flexible aggregates with cheap add/remove**, while always comparing against methods exploiting special problem structure.

## 29. Mo's with updates: adding a time dimension

In problems with **point modifications** interleaved with queries:

~~~text
Query [0,5) at time t0
Set a[2] = 100
Query [0,5) at time t1
~~~

Both queries share `[l,r)` yet must produce different answers if the `set` alters distinct values in the range.

Original Mo's has only two coordinates `l,r` and breaks if queries reorder ignoring `t`.

### Mo's with modifications

A variant extends each query to:

**`(l,r,t)`**,

where `t` is the **number of updates already executed** before that query.

When advancing to a new query:

- Move `L` to `l`.
- Move `R` to `r`.
- Move **`T`** to `t` by applying or rolling back updates.
- If an update touches an index currently inside `[L,R)`, update the aggregate via `remove(old)` and `add(new)`.
- If an update lies outside the window, only update the state array.

### Must re-analyze complexity

Moving `T` has a cost, and sorting becomes **3D point ordering** `(l,r,t)`. A block size of roughly `n^(2/3)` is a familiar pattern when query and update counts are comparable, though never apply 2D Mo's `O((n+q)√n)` bound directly to this variant.

Someone learning basic Mo's should **master correctness on static arrays first**, before extending to modifications.

## 30. Odd–even, Hilbert order, and ordering choices

**Classic Mo's:** sort `(block(l), r ascending)`.

**Odd–even Mo's:** sort by `block(l)`, alternating ascending/descending `r`.

**Hilbert order:** maps `(l,r)` along a space-filling curve to cluster nearby points in the query plane.

Hilbert order can lower total pointer moves across many workloads, yet:

- Computing the Hilbert key must match bit-width, coordinate bounds, and comparison order.
- Sorting still has a cost.
- There is no guarantee it is "always faster" than odd–even Mo's on all inputs.
- Specific worst-case bounds and assumptions must be analyzed separately.

### Where to optimize first?

1. Verify `add`/`remove` are correct on all cases.
2. Count `M_L`/`M_R` on realistic inputs.
3. Tune `B`.
4. Compare classic vs. odd–even.
5. Only then consider Hilbert order or deep micro-optimizations if benchmarks show gains.

Before tuning constants, ensure the problem **does not have a markedly faster prefix or offline BIT solution**.

## 31. Fair experiments and bottleneck signs

To benchmark Mo's:

- Feed identical query sets to all variants; never give algorithm A a different batch than B.
- Use identical data, `n,q`, and negative/duplicate patterns.
- Time compression preprocessing, query sorting, and window walking separately if needed.
- Count **`L` moves, `R` moves, and total add/remove** as a cost sanity check.
- In Java, account for JIT warm-up and GC; never conclude from a single run.
- Exclude per-query printing time when measuring core algorithm speed.
- Test `q≪n`, `q≈n`, and `q≫n`.
- Test short, long, duplicate, empty, and cross-block interleaved queries.
- Verify correctness via a brute oracle before comparing speed.
- Measure memory, especially for `Query` objects and sorted clones.

### Two separate QA levels

**Analytical QA:** total movement bound `O(qB+n²/B+n)` and invariant proofs.

**Empirical QA:** on a batch, record exact move counts and timings. Both forms of evidence complement each other and are not interchangeable.

## 32. Common mistakes

1. **Mistaking Mo's for an online algorithm**, even though the full query batch must be known to sort.
2. **Omitting original `id`**, returning answers in sorted order.
3. **Treating `[l,r]` input as `[l,r)`**, off-by-one at the right endpoint.
4. **Initializing `R=−1` while using `[L,R)` logic**, shifting all loops by one.
5. **Calling `add(R++)` before checking `R<n`**, accessing `a[n]`.
6. **Calling `remove(R--)` instead of `remove(--R)`**, removing outside the window.
7. **Shrinking `L` before expanding `R` on disjoint segments**, removing nonexistent elements.
8. **Forgetting to update `freq` on hits or removals**, corrupting state.
9. **Incrementing `distinct` on every `add`**, overcounting duplicates.
10. **Decrementing `distinct` on every `remove`**, losing values that still have remaining copies.
11. **Skipping `freq[x]>0` checks on `remove`**, silently going negative.
12. **Using raw `value` as `freq` index on negative/huge data**, memory or index failure.
13. **Compressing values yet substituting `rank` for raw value in powerful array**, altering the objective.
14. **Thinking sorting queries by `r` alone gives Mo's bounds**, losing `L` control.
15. **Using `block(r)` instead of `block(l)`** in the comparator.
16. **Setting block size 0 when `n=0`**, division by zero.
17. **Sorting `r` ascending in odd blocks while commenting descending odd–even**, mismatching test logs.
18. **Omitting tie-breakers while expecting deterministic stdout order**, making samples unreproducible.
19. **Claiming total moves are `O(q√n)` while forgetting `n√n`**, omitting `R` scans.
20. **Calling every query O(1)** just because reading `distinct` is O(1), ignoring window migration.
21. **Forgetting `q log q` sorting cost**, under-analyzing complexity.
22. **Forgetting `n log n` compression cost**, under-analyzing complexity.
23. **Calling HashMap operations unconditionally worst-case O(1)** without stating assumptions.
24. **Treating `O((n+q)√n)` as optimal for all `q`**, ignoring `B` tuning and better alternatives.
25. **Treating `B=√n` as mandatory**, when tuning `B` by `q`/workload can help.
26. **Running Mo's for static range sums instead of O(n+q) prefix sums** for no reason.
27. **Assuming an associative merge suffices for O(1) `remove`**, wrong for min/median/mode.
28. **Applying basic Mo's to arrays with interleaved updates**, reading wrong versions.
29. **Using a Hilbert order with wrong bit-width and calling it an improvement**, risking broken comparators or worse cost.
30. **Not testing `[n,n)`**, missing trailing empty segments.
31. **Not testing duplicate queries**, dropping or overwriting answers at wrong IDs.
32. **Not handling `q=0`**, allocating or reading nonexistent queries.
33. **Not handling `n=0`**, attempting to add/remove from an empty array.
34. **Forgetting to clone input before sorting to compress**, scrambling original array order.
35. **Counting `totalMoves` wrong when boundaries move both ways**, must count every step rather than `|L_final−L_start|`.
36. **Comparing `totalMoves` of two algorithms on different query batches**, unfair benchmarks.
37. **Treating random tests as worst-case bound proofs**, instead of block-based analysis.
38. **Claiming the algorithm preserves input while sorting `a` in place**, violating the contract.
39. **Omitting the initial window state**, making movement traces unreproducible.
40. **Counting `distinct` as segment length**, ignoring multiplicity.
41. **Handling invalid `[l,r)` by swapping `l,r`**, altering input meaning.
42. **Using `int` for total move counters when `q` is huge**, risking overflow; use `long`.
43. **Assuming Hilbert always beats odd–even**, without evidence.
44. **Using O(1) `updateCount` in Mo's with modifications while omitting the time axis**, under-estimating cost.
45. **Confusing the modification variant with purely static queries**, picking the wrong model.
46. **Testing only answers without checking processing order/moves**, missing performance bugs.
47. **Testing only moves without oracle verification**, fast yet wrong.
48. **Failing to preserve `answer[id]` when multiple queries share the same range**, losing original outputs.

## 33. Self-study exercises with answers

**Ex 1.** Does Mo's require online or offline query input?  
**Answer:** Offline — batch must be known up front to sort.

**Ex 2.** How many positions does `[L,R)` contain?  
**Answer:** `R−L` positions.

**Ex 3.** How should `L,R` initialize for an empty window?  
**Answer:** `L=R=0`.

**Ex 4.** When expanding the right boundary, which `add` call is right?  
**Answer:** `add(R++)`, using the old `R` index.

**Ex 5.** When shrinking the right boundary, which `remove` is right?  
**Answer:** `remove(--R)`, using the new `R` index.

**Ex 6.** Why expand before shrinking when two ranges are far apart?  
**Answer:** To avoid removing elements not currently inside the window.

**Ex 7.** For `[4,−1,4]`, what is `distinct`?  
**Answer:** 2.

**Ex 8.** Does adding a third `4` increase `distinct`?  
**Answer:** No.

**Ex 9.** Does removing one `4` when `freq[4]=3` decrease `distinct`?  
**Answer:** No, copies remain.

**Ex 10.** What happens when removing `4` while `freq[4]=1`?  
**Answer:** Decreases by 1.

**Ex 11.** With `n=12,B=3`, which block holds `l=7`?  
**Answer:** `floor(7/3)=2`.

**Ex 12.** How do odd blocks sort `r` in odd–even Mo's?  
**Answer:** Descending.

**Ex 13.** Total moves in the Mixed example?  
**Answer:** `L=18,R=26`, total 44.

**Ex 14.** How many `add` and `remove` calls in the Mixed example?  
**Answer:** 22 adds and 22 removes.

**Ex 15.** Dropping `R`-sweeps from analysis misses which term?  
**Answer:** `O(n²/B)`.

**Ex 16.** Cost of `L` across `q` block-sorted queries?  
**Answer:** `O(qB+n)`.

**Ex 17.** Cost of `R` across blocks?  
**Answer:** `O(n²/B+n)`.

**Ex 18.** With `B≈√n`, total movement cost?  
**Answer:** `O((n+q)√n)`.

**Ex 19.** If `add`/`remove` cost O(log n), what is window-walking cost?  
**Answer:** `O((qB+n²/B+n)log n)`.

**Ex 20.** Use Mo's or prefix for static sum queries?  
**Answer:** Prefix is usually better: `O(n+q)` total.

**Ex 21.** With `n=0` and query `[0,0)`, what is `distinct`?  
**Answer:** 0.

**Ex 22.** Is query `[n,n)` valid?  
**Answer:** Yes under `[l,r)`; it is the trailing empty segment.

**Ex 23.** Why is coordinate compression needed for extreme `int` values?  
**Answer:** Cannot allocate `freq` across a huge value domain; compression maps to ranks `0..d−1`.

**Ex 24.** Which coordinate does Mo's with point modifications add?  
**Answer:** Time `t`, the number of updates preceding the query.

**Ex 25.** In powerful array, what is the delta when adding `x` with old frequency `f`?  
**Answer:** `x(2f+1)`.

**Ex 26.** With `q=1` on huge `n`, is Mo's guaranteed faster than brute force?  
**Answer:** No, sort/compression overhead can outweigh scanning one range once.

**Ex 27.** If a query sorts to the front of the batch, where is its answer stored?  
**Answer:** `answer[originalId]`, not `answer[processingStep]`.

**Ex 28.** Does a bijective relabeling of values change `distinct` counts?  
**Answer:** No.

**Ex 29.** Must counting boundary moves track every step?  
**Answer:** Yes; do not take just the net difference between batch end and start.

**Ex 30.** Can basic Mo's answer queries across multiple versions of `a`?  
**Answer:** No; use the time-dimension variant or another structure.

## 34. Implementation checklist and conclusion

Before using Mo's:

1. **Verify data is static** and queries can run offline.
2. **Check that the aggregate has cheap `add`/`remove`** at both boundaries.
3. **Standardize `[l,r)`** and validate `0≤l≤r≤n`.
4. **Save original ID** for every query.
5. **Choose `B≥1`**, referencing `B≈√n` or `n/√q` depending on workload.
6. **Sort by `block(l)` and `r`**, considering odd–even.
7. **Define window invariant `[L,R)`** and statistic state.
8. **Initialize `L=R=0`** and empty state.
9. **Use exact `add(--L),add(R++),remove(L++),remove(--R)`**.
10. **Expand before shrinking** if using the illustrated four-loop order.
11. **On `add`/`remove`, update `freq` and `distinct` on `0↔1` transitions**, not every duplicate.
12. **Coordinate-compress if values are negative or huge**, never indexing directly by raw values.
13. **Return `answer[originalId]`**, even though processing reordered queries.
14. **Track `L`/`R` move counts separately**, verifying their sum matches `add+remove`.
15. **Prove `L` moves `O(qB+n)` and `R` moves `O(n²/B+n)`** under the chosen sort.
16. **Include `n log n` compression and `q log q` sorting**.
17. **Do not claim O(1) per query**; only answer extraction may be O(1).
18. **If temporal updates exist, use the proper model** instead of invalid query reordering.
19. **Test `q=0`, `n=0`, empty ranges, extreme values, and duplicate queries**.
20. **Cross-check with a brute-force oracle** on small inputs.
21. **Benchmark performance separately**, without conflating correctness with move counts.
22. **Compare against prefixes, offline BIT, and sparse tables before choosing**.
23. **Measure memory, GC, and cache locality** when deploying Java at scale.
24. **Never confuse theoretical upper bounds with single-trace benchmarks**.

**Conclusion:** Mo's turns many static range queries into **a controlled journey of two boundaries `L,R`**. Total cost stems from `add`/`remove` calls when shifting the window, not merely reading the answer. Sorting queries by left-endpoint block bounds `L` oscillation by **`O(qB+n)`**; ordering right endpoints within each block bounds `R` by **`O(n²/B+n)`**. With `B≈√n` and O(1) `add`/`remove`, this gives an offline strategy typically bounded by **`O((n+q)√n)`** moves alongside sort/preprocessing costs. Its core value is **reusing one window state across queries**, while solution quality hinges on picking the right problem, maintaining state accurately, and accounting for all movement costs.
