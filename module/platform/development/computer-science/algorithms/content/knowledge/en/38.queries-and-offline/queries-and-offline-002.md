# Prefix Sums for Static Data and Limitations Under Updates

**Prefix sum** is a powerful preprocessing technique when there are **many sum queries on the same unchanging sequence**. Instead of summing each range repeatedly for every query, we accumulate totals once beforehand and answer each range using the **difference of two prefix sums**.

However, **O(1) per query does not mean O(1) for every operation**. When an element is modified, all prefixes containing that element change; if you maintain a plain prefix array directly, you may have to update **Θ(n)** cells. That is the critical boundary between **static** and **dynamic** problems.

This lesson belongs to **Queries and Offline**, clarifying four situations:

1. **No updates:** build prefix in O(n), answer range sum queries in O(1).
2. **Many range updates, only final result needed:** use a **difference array**, adding each range in O(1) and reconstructing all data in O(n).
3. **Queries interleaved with point updates:** use a **Fenwick tree / Binary Indexed Tree** or segment tree to support O(log n) per operation in the standard model.
4. **Interleaved range updates and range sum queries:** consider a lazy segment tree, two Fenwick trees with an appropriate transformation, or other techniques.

The lesson covers 1D/2D formulas, correctness proofs, indexing choices, overflow, data snapshots, empty queries, arrays with negative numbers, monotonicity holding only for nonnegative data, time–memory trade-offs, worked examples with answers, standalone **Java 17+** code, testing with slow-but-verifiable oracles, and common mistakes.

## 1. Base problem: many range sums on one sequence

Given an integer sequence:

**a[0], a[1], ..., a[n−1]**.

Queries ask for the sum of elements in a range, for example:

**sum(l,r)=a[l]+a[l+1]+...+a[r−1]**.

This lesson uses the **half-open range convention [l,r)**:

**0≤l≤r≤n**.

This range has **r−l elements**. When l=r, the empty range sum is 0.

Example:

~~~text
a = [3, -2, 5, 7, 0, -4]
n = 6

sum[1,5) = -2 + 5 + 7 + 0 = 10
sum[2,5) = 5 + 7 + 0 = 12
sum[0,6) = 3 - 2 + 5 + 7 + 0 - 4 = 9
sum[3,3) = 0
~~~

If each query loops from l to r−1, the cost is **O(r−l)**, worst case **O(n)**. With q queries, this can take **O(qn)** time.

If the data has **no updates**, we can preprocess a prefix array and reduce every query to **O(1)**.

## 2. Defining prefix sums with a dummy 0 element

The least error-prone implementation is typically an **array P of n+1 elements**:

**P[0]=0**.

**P[i+1]=P[i]+a[i]**, for **0≤i<n**.

Meaning:

**P[k] = sum of the first k elements**, i.e., **a[0]+...+a[k−1]**.

Sample array:

~~~text
Index i:       0   1   2   3   4   5
a[i]:          3  -2   5   7   0  -4

Index k:   0   1   2   3   4   5   6
P[k]:      0   3   1   6  13  13   9
~~~

From the definition, the range sum [l,r) is:

**sum(l,r)=P[r]−P[l]**.

Examples:

- [1,5): P[5]−P[1]=13−3=**10**.
- [2,5): P[5]−P[2]=13−1=**12**.
- [0,6): P[6]−P[0]=9−0=**9**.
- [3,3): P[3]−P[3]=**0**.

### Why have P[0]=0?

The dummy 0 element is the **sum of the empty prefix**. Thanks to it, ranges starting at index 0 use the exact same formula without a special-case branch.

This fits Java well because array indices start at 0 while the count of leading elements can be represented by P's index k.

## 3. Proving the range formula by cancellation

We write:

**P[r]=a[0]+...+a[l−1]+a[l]+...+a[r−1]**.

While:

**P[l]=a[0]+...+a[l−1]**.

Subtracting both sides:

**P[r]−P[l]=a[l]+...+a[r−1]**.

This is precisely the sum of `[l,r)`.

When l=r, the two sums are identical, so the difference is 0. When l=0, P[0]=0 so the formula still holds.

### Prefix construction invariant

After computing P[i], its value must equal the sum of **exactly the first i elements**.

Base case: P[0]=0 is the sum of 0 elements.

Inductive step: assume P[i] is the sum of the first i elements; adding a[i] yields P[i+1], the sum of the first i+1 elements.

Hence every P[k] is correct; the range cancellation formula is also correct.

**Essential condition:** the data `a` that P represents **is not modified between construction and querying**, or P must be updated synchronously with those modifications.

## 4. Closed ranges [l,r] and half-open ranges [l,r)

Both indexing styles commonly appear in problem statements:

**Half-open [l,r):** includes l,l+1,...,r−1.

**Closed [l,r]:** includes l,l+1,...,r.

With our n+1 prefix array P:

**sumHalfOpen(l,r)=P[r]−P[l]**, 0≤l≤r≤n.

**sumInclusive(l,r)=P[r+1]−P[l]**, 0≤l≤r<n.

Example:

- [2,4] contains elements at indices 2,3,4.
- Sum =5+7+0=12.
- Written half-open as **[2,5)**.

### Off-by-one bugs

- Using P[r]−P[l] for a **[l,r]** request drops a[r].
- Using P[r+1]−P[l] for a **[l,r)** request over-adds a[r] (and may go past n).
- When r=n−1, a closed query needs P[n], which is completely valid because P has n+1 slots.
- For half-open [n,n), the empty sum is 0; for closed [n,n], the element index is invalid.

**Standardize all internal APIs to [l,r)**, and convert only at the problem-input boundary if needed.

## 5. Complexity of static prefix sum arrays

Suppose n elements and q queries:

| Approach | Preprocessing | One query [l,r) | Extra memory | Total for q queries |
| --- | ---: | ---: | ---: | ---: |
| Direct summation | O(1) | O(r−l), worst O(n) | O(1) | O(qn) worst case |
| Prefix sum | **O(n)** | **O(1)** | **O(n)** | **O(n+q)** |

Computing P[i+1]=P[i]+a[i] runs a single loop of n steps. Each query requires only two reads from P and one subtraction.

### O(1) depends on the arithmetic model

If sums are stored in **`long`** and `long` additions/subtractions are treated as O(1) on word-RAM, the formula costs O(1).

If values are arbitrary-precision integers with millions of bits, `BigInteger.add`/`subtract` operations cost proportional to **bit length**, so do not claim unconditional O(1) without stating the model.

### Is the setup cost worth it?

With just one query on a 3-element range, direct summation is usually simpler than building an O(n) prefix. Prefix sums shine when **repeatedly querying different range sums on the same static data**.

## 6. Why don't negative numbers break prefix sums?

Prefix sums rely on the **associativity of addition** and subtraction to cancel the leading segment. They **do not require a[i]≥0**.

Example:

~~~text
a = [3, -2, 5, 7, 0, -4]
P = [0, 3, 1, 6, 13, 13, 9]
~~~

P is not monotone: it drops from 3 to 1, and from 13 to 9. Yet every query P[r]−P[l] remains exact.

**Distinguish two facts:**

- **Correctness of range sums:** works with both negative and positive numbers.
- **Binary searching on P:** is only valid when **monotonicity** of P is assumed/guaranteed, e.g., every a[i] is nonnegative.

Do not infer from "prefix sums always compute sums correctly" that you can apply `lower_bound` on prefixes of an arbitrary array with negative numbers.

## 7. Overflow: use `long` when elements are `int`

If elements are 32-bit `int`, the sum of many elements can exceed **Integer.MIN_VALUE..Integer.MAX_VALUE**.

Example:

**a=[2_000_000_000,2_000_000_000]**.

The mathematical sum is:

**4_000_000_000**, exceeding `Integer.MAX_VALUE`.

If an `int` prefix array is used, addition overflow can flip the sign. Even if some modulo-2³² subtractions happen by chance to yield the right residue, they do not satisfy the exact integer sum contract.

### Java rule

Use:

~~~java
long[] prefix = new long[n + 1];

for (int i = 0; i < n; i++) {
    prefix[i + 1] = prefix[i] + (long) a[i];
}
~~~

With only n `int` elements and a valid Java array size, the sum of n `int` values fits within `long` for feasible sizes; however, problems starting with `long` values or performing many large `long` updates can still overflow `long`.

When unbounded integers are required, consider **`BigInteger`**, while explicitly noting bit-length operation costs.

### Overflowing before casting

Wrong:

~~~java
long sum = a[i] + a[j];
~~~

Both `int` operands are added in `int` **first**, and only then is the (possibly overflowed) result converted to `long`.

Right:

~~~java
long sum = (long) a[i] + a[j];
~~~

In the prefix code, `prefix[i]+a[i]` already has `prefix[i]` of type `long`, so Java automatically widens `a[i]` to `long` before adding.

## 8. A prefix sum is a snapshot, not an auto-updating view

Suppose we build:

~~~text
a = [3, -2, 5, 7, 0, -4]
P = [0, 3, 1, 6, 13, 13, 9]
~~~

Then change `a[2]` from 5 to 10.

New data:

~~~text
a' = [3, -2, 10, 7, 0, -4]
~~~

The new range [1,5) has sum:

**−2+10+7+0=15**.

But the old P still gives:

**P[5]−P[1]=13−3=10**.

This is not a formula bug. **P is the prefix of a different data version**.

### Safe design

There are two interface styles:

- **Immutable snapshot:** the prefix object is built from original data and does not change. When data updates, create a new object.
- **Mutable index:** actively maintain a data structure on every change, such as a Fenwick tree or segment tree.

Never build P, allow external code to mutate `a`, and still claim P reflects the new state.

## 9. Which prefixes does a point update affect?

Suppose `a[p]` increases by Δ:

**a'[p]=a[p]+Δ**.

For k≤p, the sum of the first k elements does not contain a[p], so:

**P'[k]=P[k]**.

For k≥p+1, the prefix sum includes a[p], so:

**P'[k]=P[k]+Δ**.

Hence **all cells P[p+1],...,P[n]** must change.

Number of affected cells:

**n−p**.

If p=0, n cells must change. If p=n−1, only P[n] changes.

### Cost consequences

- **One point update p on a plain prefix array:** O(n−p), worst case Θ(n).
- **One range query after all of P is properly updated:** O(1).
- **Rebuilding all of P from a:** O(n), easy to implement though potentially doing unnecessary work compared to updating the suffix.

**Trade-off:** a fixed prefix sum prioritizes queries, not interleaved modifications.

### When is O(n) update still acceptable?

If data is modified rarely—say once a day—yet must serve millions of queries between modifications, rebuilding the prefix once in O(n) can be a sensible architecture.

Switching to a dynamic structure is not always faster in practice.

## 10. Cost with q queries and u updates

With n elements, q range sum queries, and u point updates:

**Approach 1 — Materialized prefix, suffix update:**

- Initial build O(n).
- Each update O(n) worst-case.
- Each query O(1).
- Worst-case total **O(n+un+q)**.

**Approach 2 — Fenwick tree:**

- Build in O(n) via linear construction or O(n log n) via individual adds.
- Each point update O(log n).
- Each range sum query O(log n).
- Total **O(n+(u+q)log n)** with linear build.

**Approach 3 — Direct summation after each edit:**

- Update `a[p]` in O(1).
- Range sum query in O(n) worst-case.
- Total **O(u+qn)**.

These are **upper bounds** for the three implementations, not a proof that the dynamic problem necessarily has an Ω(log n) lower bound in every machine model.

### Choosing by operation ratio

If q≫u, prefixes can be very attractive. If both q and u are large, a Fenwick tree is usually a simple, efficient choice. If q is tiny and u is huge, keeping the original array and summing on query may suffice.

The analysis also depends on array sparsity, element counts, CPU cache, memory limits, and latency requirements.

## 11. Many edits before querying: distinguishing offline processing

**Offline** here means **edits can be batched and processed in a single pass**, without needing to answer every query immediately as it arrives.

For instance, a user submits:

~~~text
Initial: [3, -2, 5, 7, 0, -4]

Add +3 on [1,4)
Add -2 on [3,6)
Add +1 on [0,2)

Finally query sum on [1,5).
~~~

If all range adds can be processed first before querying, we can use a **difference array**, reconstruct one final version of the data, and then build a prefix sum for that version.

If the user queries after **each update**, you cannot simply batch everything and return final answers. That is an **online/dynamic queries** problem and needs an immediate update strategy or a query representation fast enough to compute on the fly.

### Offline does not have to be slow

Offline often lets us **reorder/batch** operations to reduce cost. However, if event order has logical meaning (e.g., a query needs the state before an update), you must not move a query across an update and break semantics.

## 12. 1D difference array: O(1) range updates when batched

Given initial array `a` of length n. Create **D of n+1 elements**, initially all 0. A request to add Δ to every element in `[l,r)` is represented by:

**D[l] += Δ**.

**D[r] -= Δ**.

After accumulating all updates, sweep left to right:

**running=Σ_{j=0}^i D[j]**.

**result[i]=a[i]+running**.

Thus each range add modifies only **two boundary markers**, instead of touching every element inside the range.

### Why have D[n]?

If a range update ends at r=n, we write to D[n] to mark the end of its effect. During reconstruction of `result[0..n−1]`, D[n] does not contribute to any element, yet it keeps boundary logic uniform.

An alternative implementation uses a `diff` of length n and skips updating `D[n]` when r=n. The n+1 version here is uniform with fewer special branches.

### Empty range

If l=r, adding to an empty range must **leave the data unchanged**. You can return immediately; avoid writing `D[l]+=Δ` and `D[l]−=Δ` if you want to avoid intermediate overflow events for huge Δ.

## 13. Proof that the difference array is correct

Consider a single update `[l,r)` with value Δ.

After modifying D:

- For i<l: the sum `D[0..i]` contains neither marker, so it equals 0.
- For l≤i<r: the sum contains +Δ at l but not yet −Δ at r, so it equals Δ.
- For i≥r: the sum contains both +Δ and −Δ, so it equals 0.

Therefore upon reconstruction, precisely the positions:

**l,l+1,...,r−1**

have Δ added.

With multiple updates, addition is linear; the effects of all updates add up at each position. Thus the algorithm returns the exact array after **all range updates**.

### Limitations

Reconstructing the entire array takes **O(n)**; a difference array does not make range sum queries **O(1) at arbitrary moments between updates**.

If interleaved queries must be answered, you would need to evaluate pending unmaterialized updates, rebuild periodically in blocks, or use a dynamic structure like a lazy segment tree / two Fenwick trees.

## 14. Difference array range update example

Initial array:

~~~text
a = [3, -2, 5, 7, 0, -4]
~~~

Apply three updates, half-open ranges:

1. Add **+3** to [1,4): indices 1,2,3.
2. Add **−2** to [3,6): indices 3,4,5.
3. Add **+1** to [0,2): indices 0,1.

Step by step:

~~~text
Initial:             [ 3, -2,  5,  7,  0, -4]
After +3 on [1,4):   [ 3,  1,  8, 10,  0, -4]
After -2 on [3,6):   [ 3,  1,  8,  8, -2, -6]
After +1 on [0,2):   [ 4,  2,  8,  8, -2, -6]
~~~

Final result:

**[4,2,8,8,−2,−6]**.

If we build a prefix sum for the new version:

~~~text
P_final = [0, 4, 6, 14, 22, 20, 14]
~~~

Then:

**sum_final[1,5)=P_final[5]−P_final[1]=20−4=16**.

### Total cost

With u range updates and q final queries:

- Record each update in `diff`: O(1).
- Reconstruct array: O(n).
- Build prefix on reconstructed array: O(n).
- Answer each query: O(1).

Total **O(u+n+q)**, O(n) memory, compared to adding directly over each range which can take O(un).

**Scope:** all queries must ask about the **final state**, or be grouped around appropriate rebuild points; never move queries across updates arbitrarily.

## 15. Original difference array form and inverse relation to prefix

Given an array `a`, we can also form differences of the data itself:

**d[0]=a[0]**.

**d[i]=a[i]−a[i−1]**, for i≥1.

Taking the prefix of d:

**a[i]=d[0]+d[1]+...+d[i]**.

These are inverse transforms in the sense:

- **Difference:** turns positional values into boundary changes.
- **Prefix scan:** accumulates changes from left to right.

In the demonstration, D starts at 0 because it stores only **deltas to be added onto a**, rather than the difference representation of `a` itself. Distinguish these two uses of D to avoid adding the original data twice.

### A range update as two boundary events

A range add `[l,r)` creates an "on event" at l and an "off event" at r. Prefix-scanning the events reveals the effect on each element.

This way of thinking extends broadly to interval coverage counting, simple sweep-line algorithms, and many offline query problems.

## 16. 2D prefix sums for static matrices

Given a matrix of **R rows, C columns** with elements `a[r][c]`, define P of dimensions:

**(R+1)×(C+1)**.

`P[i][j]` is the sum of the rectangle:

**[0,i)×[0,j)**.

Row 0 and column 0 of P are all 0.

Build formula:

**P[r+1][c+1] = a[r][c] + P[r][c+1] + P[r+1][c] − P[r][c]**.

This can be understood as:

- Sum of the region above.
- Plus the region to the left.
- Minus the overlapping region counted twice.
- Plus the current cell.

### Alternative build via row running sums

For each row r, maintain `rowRunning` as the sum of `a[r][0..c]`, then:

**P[r+1][c+1]=P[r][c+1]+rowRunning**.

Both methods are equivalent in exact integer arithmetic. The `rowRunning` approach is sometimes cleaner in code and avoids a few intermediate additions/subtractions, though it does not change the O(RC) complexity.

## 17. Rectangle queries via four corners

For a half-open rectangle:

**[top,bottom)×[left,right)**,

with:

**0≤top≤bottom≤R** and **0≤left≤right≤C**.

Rectangle sum:

**sumRect = P[bottom][right] − P[top][right] − P[bottom][left] + P[top][left]**.

Inclusion–exclusion formula:

1. Take the whole rectangle from origin to `(bottom,right)`.
2. Subtract the strip above `top`.
3. Subtract the strip to the left of `left`.
4. Add back the top-left region subtracted twice.

### 3×3 example

~~~text
1 2 3
4 5 6
7 8 9
~~~

Query `[0,2)×[1,3)`:

~~~text
2 + 3
5 + 6 = 16
~~~

Query `[1,3)×[0,2)`:

~~~text
4 + 5
7 + 8 = 24
~~~

Full `[0,3)×[0,3)=45`.

A rectangle with `top=bottom` or `left=right` is empty, with sum 0.

### Complexity

- Build P: **O(RC)**.
- Query: **O(1)**.
- Memory: **O(RC)**.

If the matrix is huge yet sparse, allocating all `(R+1)(C+1)` cells may consume too much RAM. In that case, evaluate coordinate compression, sparse structures, or other offline query methods.

## 18. Updates in 2D also invalidate the global prefix

If `a[r][c]` changes by Δ, every `P[i][j]` with:

**i≥r+1 and j≥c+1**

must add Δ.

That is a **suffix rectangle** of the prefix table, potentially containing **Θ(RC)** cells.

Therefore, 2D prefix sums are typically suitable when the matrix is static or only rebuilt in batches.

### If there are point updates and rectangle queries

Consider:

- **2D Fenwick tree:** point add and rectangle sum in O(log R·log C) with an appropriate implementation.
- **2D Segment tree:** supports dynamic operations, though typically heavy in memory/implementation.
- **Offline updates:** batch updates and then materialize or coordinate-compress when allowed.

### 2D difference array for offline range adds

For an update adding Δ to rectangle `[r1,r2)×[c1,c2)`, on a difference table D of size `(R+1)×(C+1)`:

**D[r1][c1]+=Δ**.

**D[r2][c1]−=Δ**.

**D[r1][c2]−=Δ**.

**D[r2][c2]+=Δ**.

After batching updates, take the 2D prefix sum of D to recover the delta at each cell, then add to the original matrix.

This is the natural extension of **two boundary markers** to **four corners**, yet still takes O(RC) to materialize completely.

## 19. Why does a Fenwick tree fit point updates?

A **Fenwick tree (Binary Indexed Tree — BIT)** stores sums of power-of-two sized ranges in a 1-based indexing structure.

An index i in `bit` (`1≤i≤n`) holds the sum of the range:

**[i−lowbit(i),i)**

in `a`'s 0-based half-open indexing, where:

**lowbit(i)=i & (−i)**.

Examples:

- `bit[1]` sums `a[0]`.
- `bit[2]` sums `a[0..1]`.
- `bit[4]` sums `a[0..3]`.
- `bit[6]` sums `a[4..5]`.

### Prefix query

To sum `[0,end)`:

1. Start at `i=end`.
2. Add `bit[i]`.
3. Subtract `lowbit(i)` from i.
4. Repeat until `i=0`.

Each step clears one set bit in the index's binary representation, so there are **O(log n)** iterations.

### Point update

If `a[index]` increases by Δ:

1. Start at `i=index+1`.
2. Add Δ to `bit[i]`.
3. Increase i by `lowbit(i)`.
4. Repeat while `i<=n`.

Each step moves to an ancestor node whose responsibility range covers the updated index, **O(log n)** steps in total.

### Range query

**sum(l,r)=prefix(r)−prefix(l)**.

Since each prefix takes O(log n), range queries also take O(log n).

This is the fundamental difference: Fenwick **trades the O(1) query speed** of a static prefix array for **O(log n) point updates**.

## 20. Does Fenwick support `set` or `add`?

Two update types are easily confused:

**Point add:** increase `a[index]` by Δ.

**Point set:** replace `a[index]` with `newValue`.

A basic Fenwick tree supports **add Δ**. To implement `set`, you must know the old value:

**Δ=newValue−oldValue**.

Then call `pointAdd(index,Δ)`, and store `oldValue=newValue` in separate storage.

### Why not add `newValue` directly to `bit`?

If `a[index]` is currently 5 and the user sets it to 10:

- The actual change is **+5**.
- Adding +10 straight into Fenwick increases the sum by 5 too much.

### Building a Fenwick tree in O(n)

Two common methods:

- Initialize `bit=0`, call `add` for every element: **O(n log n)**.
- Propagate values from node i to parent `i+lowbit(i)`: **O(n)**.

The Java program below uses the O(n) method; do not confuse the O(n log n) build cost with the linear option.

## 21. Segment tree and lazy propagation

A **segment tree** stores aggregate information for subranges in a binary tree. Typically:

- Build O(n).
- Range sum query O(log n).
- Point update O(log n).
- Memory O(n).

Fenwick trees are usually shorter and have smaller constants when only cumulative sums and point updates are needed.

### When range add and range sum are interleaved

A single basic Fenwick tree for **point add + prefix/range sum** does not directly give O(log n) range add + range sum.

Common choices:

- **Lazy segment tree:** stores pending range adds and propagates when needed, supporting O(log n) range add/sum query.
- **Two Fenwick trees:** algebraic transformation supporting range add + prefix sum, and thus range sum, in O(log n) with appropriate index multipliers.
- **Sqrt decomposition:** splits into blocks, balancing update/query times around √n.
- **Periodic rebuild:** keeps a static prefix and a short pending update list, merging/rebuilding at appropriate intervals.

### Why isn't a difference array enough?

A difference array records a range update in O(1), yet after each update, answering an arbitrary range sum query may still require accumulating all changes affecting the range. If queries are continually interleaved, query cost must be re-analyzed.

## 22. Choosing a data structure by operations

| Data and operations | Suitable structure | Update | Range sum query |
| --- | --- | --- | --- |
| Static, many sum queries | 1D Prefix sum | No updates | O(1) |
| Static matrix, rectangle queries | 2D Prefix sum | No updates | O(1) |
| Very rare point updates | Rebuild prefix | O(n) each time | O(1) |
| Interleaved point updates and sum queries | Fenwick | O(log n) | O(log n) |
| Point updates, diverse aggregate types | Segment tree | O(log n) | O(log n) with appropriate merge |
| Many range adds, only final result needed | Difference array | O(1) per range add | After materializing and prefix: O(1) |
| Interleaved range add + range sum | Lazy segment tree / two BITs | O(log n) | O(log n) |
| Very sparse data, large coordinates | Compression / sparse index | Depends on structure | Depends on structure |

Costs in the table assume the standard RAM model with O(1) fixed-width integer addition/comparison. When data involves huge `BigInteger` values or external memory, arithmetic and I/O costs must also be factored in.

### Prefix sums cannot replace every structure

Cumulative prefixes only work directly for operations that can extract a "range" from two accumulated values.

Sums have an inverse (subtraction), making `P[r]−P[l]` easy.

For **minimum**, there is no general formula to obtain `min(a[l..r))` from just two prefix minimums via a "min subtraction." If static range minimum queries are needed, consider a sparse table or suitable RMQ structure.

## 23. Frequency counting and element count queries

Prefix sums do not have to sum the original values themselves. Each element can be mapped to an indicator:

**b[i]=1 if a[i] satisfies a condition; 0 otherwise**.

Building the prefix of `b`, we can answer how many elements satisfy the condition in `[l,r)` via:

**P_b[r]−P_b[l]**.

For example, with `a=[3,−2,5,7,0,−4]`, to count positive numbers:

~~~text
b = [1, 0, 1, 1, 0, 0]
P_b = [0, 1, 1, 2, 3, 3, 3]
~~~

Number of positive elements in `[1,5)`:

**P_b[5]−P_b[1]=3−1=2**.

### Counting characters, states, or conditions

For character strings, you can build one prefix per character of interest; memory cost can grow to O(σn) if there are σ character types.

When conditions vary per query—e.g., "count elements ≤x" for varying x—a single fixed prefix on one condition may not suffice. Other structures, offline query sorting, or advanced techniques are then needed.

## 24. Using prefixes for subarrays and counting qualifying ranges

Every range sum `[l,r)` equals:

**P[r]−P[l]**.

Thus many subarray problems reduce to problems on **pairs of prefix values**.

### Counting subarrays with sum equal to K

To get `P[r]−P[l]=K`, we need:

**P[l]=P[r]−K**.

Sweep from left to right, storing how many times each prefix value has appeared in a HashMap:

1. Initialize `count[0]=1`.
2. For each element, update running prefix.
3. Add `count[running−K]` to the answer.
4. Increment `count[running]` by 1.

This can achieve expected O(n) with a HashMap under standard hash operation assumptions, even when `a` has negative numbers.

### Key distinction

This is an algorithm for **counting subarrays** using prefixes plus hashing, not just answering a single O(1) sum query. Distinguish the complexity of the full problem from the complexity of taking one difference `P[r]−P[l]`.

## 25. Binary search on prefixes only under monotonicity

If **a[i]≥0 for all i**, P is nondecreasing:

**P[0]≤P[1]≤...≤P[n]**.

Then `lower_bound` can be used on P to find the first position with prefix sum at least X. Complexity is O(log n) after O(n) preprocessing.

If **all a[i]>0**, P is strictly increasing, with no flat segments from zeros.

However, if there are negative numbers, P can decrease:

~~~text
a = [3, -2, 5]
P = [0, 3, 1, 6]
~~~

This is **not** a sorted array. Do not binary search `lower_bound` with an ascending-order requirement and trust the result.

### Another variant: sliding window

If all elements are nonnegative, many threshold-sum subarray problems can use two pointers / sliding window.

When negative numbers exist, window sums are no longer monotone with length; different methods like prefix+hash, prefix+deque, or ordered structures are needed depending on the problem.

## 26. How are offline queries different from offline updates?

There are two common styles of offline processing:

**Offline updates:** batch many range adds, use a difference array, and build the final data.

**Offline queries:** know all queries up front so you can **reorder processing** to cut cost, while still returning results in the original requested order.

For example, Mo's algorithm sorts range queries to minimize window boundary movement for aggregates with suitable add/remove operations.

### Prefix sums do not need query sorting

For sum queries on a static array, prefixes already answer in O(1), so Mo's algorithm is unnecessary. Using Mo's algorithm for plain range sums is usually more complex with no benefit.

### If queries and updates interleave

In problems with timestamps, sorting queries by boundaries while ignoring update order produces wrong answers. Offline algorithms with updates (such as Mo's algorithm with modifications) must also track the time dimension.

**Offline does not grant permission to alter a query's point-in-time meaning.**

## 27. Standalone Java 17+ program

The program contains four separate components:

- **Prefix1D:** `int` array snapshot, `long` prefix; O(1) `[l,r)` and `[l,r]` queries; updates by **creating a new snapshot** in O(n).
- **Prefix2D:** `long` prefix on a rectangular `int` matrix; O(1) rectangle queries.
- **DiffOffline:** batches `[l,r)` range-add updates into `diff long[]`, then materializes the final data array in O(n).
- **Fenwick:** O(n) linear build, O(log n) `set` point update, O(log n) range sum query.

Original inputs are **not mutated** when building prefixes; methods validate indices; `long` is used for sums.

**Filename: StaticPrefixAndUpdatesDemo.java**

~~~java
import java.util.Arrays;
import java.util.Objects;

public class StaticPrefixAndUpdatesDemo {

    static final class Prefix1D {
        private final int[] values;
        private final long[] prefix;

        Prefix1D(int[] input) {
            Objects.requireNonNull(input, "input");
            values = input.clone();
            prefix = new long[values.length + 1];

            for (int i = 0; i < values.length; i++) {
                prefix[i + 1] = prefix[i] + values[i];
            }
        }

        private void checkRange(int left, int right) {
            if (left < 0 || right < left
                    || right > values.length) {
                throw new IndexOutOfBoundsException(
                        "invalid half-open range");
            }
        }

        long sumRange(int left, int right) {
            checkRange(left, right);
            return prefix[right] - prefix[left];
        }

        long sumInclusive(int left, int right) {
            if (left < 0 || right < left
                    || right >= values.length) {
                throw new IndexOutOfBoundsException(
                        "invalid inclusive range");
            }

            return sumRange(left, right + 1);
        }

        long[] prefixCopy() {
            return prefix.clone();
        }

        // Rebuilds an independent snapshot in O(n).
        Prefix1D withSet(int index, int newValue) {
            if (index < 0 || index >= values.length) {
                throw new IndexOutOfBoundsException(index);
            }

            int[] next = values.clone();
            next[index] = newValue;
            return new Prefix1D(next);
        }
    }

    static final class Prefix2D {
        private final int rows;
        private final int cols;
        private final long[][] prefix;

        Prefix2D(int[][] grid) {
            Objects.requireNonNull(grid, "grid");
            rows = grid.length;
            cols = rows == 0
                    ? 0 : Objects.requireNonNull(
                            grid[0], "grid row").length;

            for (int r = 0; r < rows; r++) {
                Objects.requireNonNull(grid[r], "grid row");
                if (grid[r].length != cols) {
                    throw new IllegalArgumentException(
                            "ragged grid is not supported");
                }
            }

            prefix = new long[rows + 1][cols + 1];

            for (int r = 0; r < rows; r++) {
                long rowRunning = 0L;

                for (int c = 0; c < cols; c++) {
                    rowRunning += grid[r][c];
                    prefix[r + 1][c + 1] =
                            prefix[r][c + 1] + rowRunning;
                }
            }
        }

        long sumRect(
                int top, int bottom,
                int left, int right) {

            if (top < 0 || bottom < top
                    || bottom > rows
                    || left < 0 || right < left
                    || right > cols) {
                throw new IndexOutOfBoundsException(
                        "invalid rectangle");
            }

            return prefix[bottom][right]
                    - prefix[top][right]
                    - prefix[bottom][left]
                    + prefix[top][left];
        }
    }

    static final class DiffOffline {
        private final int[] original;
        private final long[] diff;

        DiffOffline(int[] input) {
            Objects.requireNonNull(input, "input");
            original = input.clone();
            diff = new long[original.length + 1];
        }

        // O(1) per range addition, materialize later.
        void addRange(int left, int right, long delta) {
            if (left < 0 || right < left
                    || right > original.length) {
                throw new IndexOutOfBoundsException(
                        "invalid update range");
            }

            if (left == right || delta == 0L) {
                return;
            }

            // Calculate both before committing them.
            // ArithmeticException prevents silent overflow.
            long newLeft = Math.addExact(diff[left], delta);
            long newRight = Math.subtractExact(
                    diff[right], delta);

            diff[left] = newLeft;
            diff[right] = newRight;
        }

        // O(n): apply every range update to a fresh result.
        long[] materialize() {
            long[] out = new long[original.length];
            long running = 0L;

            for (int i = 0; i < original.length; i++) {
                running = Math.addExact(running, diff[i]);
                out[i] = Math.addExact(
                        (long) original[i], running);
            }

            return out;
        }
    }

    static final class Fenwick {
        private final int[] values;
        private final long[] tree;

        Fenwick(int[] input) {
            Objects.requireNonNull(input, "input");
            values = input.clone();
            tree = new long[values.length + 1];

            // Linear-time Fenwick construction.
            for (int i = 1; i < tree.length; i++) {
                tree[i] += values[i - 1];
                long parent = (long) i + (i & -i);

                if (parent <= values.length) {
                    tree[(int) parent] += tree[i];
                }
            }
        }

        // A point assignment converted to a point delta.
        void set(int index, int newValue) {
            if (index < 0 || index >= values.length) {
                throw new IndexOutOfBoundsException(index);
            }

            long delta = (long) newValue - values[index];
            values[index] = newValue;

            for (long i = (long) index + 1;
                    i <= values.length;
                    i += i & -i) {

                tree[(int) i] += delta;
            }
        }

        long prefixExclusive(int end) {
            if (end < 0 || end > values.length) {
                throw new IndexOutOfBoundsException(end);
            }

            long sum = 0L;

            for (int i = end; i > 0; i -= i & -i) {
                sum += tree[i];
            }

            return sum;
        }

        long sumRange(int left, int right) {
            if (left < 0 || right < left
                    || right > values.length) {
                throw new IndexOutOfBoundsException(
                        "invalid Fenwick range");
            }

            return prefixExclusive(right)
                    - prefixExclusive(left);
        }
    }

    public static void main(String[] args) {
        int[] data = {3, -2, 5, 7, 0, -4};

        Prefix1D snapshot = new Prefix1D(data);

        System.out.println("Base: "
                + Arrays.toString(data));
        System.out.println("Prefix: "
                + Arrays.toString(snapshot.prefixCopy()));

        System.out.println("Static sum [1,5): "
                + snapshot.sumRange(1, 5));

        System.out.println("Static inclusive [2,4]: "
                + snapshot.sumInclusive(2, 4));

        System.out.println("Empty [3,3): "
                + snapshot.sumRange(3, 3));

        System.out.println("Full [0,6): "
                + snapshot.sumRange(0, 6));

        // Mutating input must not mutate an old snapshot.
        data[0] = 999;
        System.out.println("Snapshot after external edit: "
                + snapshot.sumRange(0, 6));
        data[0] = 3;

        Prefix1D revised = snapshot.withSet(2, 10);

        System.out.println("Old snapshot [1,5): "
                + snapshot.sumRange(1, 5));
        System.out.println("Rebuilt snapshot [1,5): "
                + revised.sumRange(1, 5));

        int[][] grid = {
                {1, 2, 3},
                {4, 5, 6},
                {7, 8, 9}
        };

        Prefix2D rectangle = new Prefix2D(grid);

        System.out.println("2D [0,2)x[1,3): "
                + rectangle.sumRect(0, 2, 1, 3));

        System.out.println("2D [1,3)x[0,2): "
                + rectangle.sumRect(1, 3, 0, 2));

        System.out.println("2D full: "
                + rectangle.sumRect(0, 3, 0, 3));

        System.out.println("2D empty: "
                + rectangle.sumRect(2, 2, 0, 3));

        DiffOffline offline = new DiffOffline(data);

        offline.addRange(1, 4, 3L);
        offline.addRange(3, 6, -2L);
        offline.addRange(0, 2, 1L);

        long[] afterBatch = offline.materialize();

        System.out.println("Offline range adds: "
                + Arrays.toString(afterBatch));

        long offlineSubrange = 0L;
        for (int i = 1; i < 5; i++) {
            offlineSubrange += afterBatch[i];
        }

        System.out.println("Offline sum [1,5): "
                + offlineSubrange);

        Fenwick dynamic = new Fenwick(data);

        System.out.println("Fenwick initial [1,5): "
                + dynamic.sumRange(1, 5));

        dynamic.set(2, 10);
        System.out.println("Fenwick after set(2,10) [1,5): "
                + dynamic.sumRange(1, 5));

        dynamic.set(0, -1);
        System.out.println("Fenwick after set(0,-1) full: "
                + dynamic.sumRange(0, 6));

        System.out.println("Fenwick prefix [0,3): "
                + dynamic.prefixExclusive(3));

        System.out.println("Original snapshot still [1,5): "
                + snapshot.sumRange(1, 5));
    }
}
~~~

Compile and run with **JDK 17 or newer**:

~~~bash
javac -encoding UTF-8 StaticPrefixAndUpdatesDemo.java
java StaticPrefixAndUpdatesDemo
~~~

**Expected stdout:**

~~~text
Base: [3, -2, 5, 7, 0, -4]
Prefix: [0, 3, 1, 6, 13, 13, 9]
Static sum [1,5): 10
Static inclusive [2,4]: 12
Empty [3,3): 0
Full [0,6): 9
Snapshot after external edit: 9
Old snapshot [1,5): 10
Rebuilt snapshot [1,5): 15
2D [0,2)x[1,3): 16
2D [1,3)x[0,2): 24
2D full: 45
2D empty: 0
Offline range adds: [4, 2, 8, 8, -2, -6]
Offline sum [1,5): 16
Fenwick initial [1,5): 10
Fenwick after set(2,10) [1,5): 15
Fenwick after set(0,-1) full: 10
Fenwick prefix [0,3): 7
Original snapshot still [1,5): 10
~~~

### Why four separate classes

**Prefix1D** has no update mutation; with `withSet` it creates a new object in O(n). The code illustrates a **snapshot** that clients can read safely even if the external input array is modified after construction.

**Prefix2D** stores the cumulative table without keeping a reference to the original matrix to depend on mutable data; input is verified to be rectangular.

**DiffOffline** only stores updates and returns the **final result array** upon `materialize`. It does not pretend to answer sums in O(1) at arbitrary times between updates. `Math.addExact`/`subtractExact` are used on `diff` to reject additions exceeding `long` instead of wrapping silently.

**Fenwick** keeps its own copy of values; for `set`, it computes `delta=(long)new−old`. The `set` method dynamically mutates state in O(log n), and every subsequent `sumRange` reflects the new state.

### Notes on overflow handling in the example

- For `int` arrays, sums over practical element counts fit in `long`; additions in the example are safe.
- `DiffOffline` accepts `long` deltas; excessively large values causing overflow throw `ArithmeticException`, avoiding wrapped results. Checking both boundary endpoints before assigning prevents an update from being half-written if either endpoint overflows.
- If a problem operates on `long[]` with very many large `long` values, using `long` for sums can still overflow; additional checks or `BigInteger` are needed.

### Java code demonstrates the methods, not every variant automatically

The code uses half-open intervals and does not automatically support min/max queries or online range updates with a single Fenwick tree. To solve other problems, choose the right combining operation and structure class rather than merely renaming methods.

## 28. Testing 1D prefixes with a direct-summation oracle

A simple oracle:

~~~text
BRUTE_SUM(a,l,r):
    answer = 0
    for i from l to r-1:
        answer += a[i]
    return answer
~~~

Generate many random arrays with negative numbers, zero, and positive numbers; for each array, choose many valid ranges `[l,r)` and verify:

**prefix.sumRange(l,r)=BRUTE_SUM(a,l,r)**.

### Cases to include

1. Empty array n=0, querying `[0,0)` only.
2. Single-element array.
3. All-zero array.
4. All-negative array.
5. Increasing/decreasing array.
6. Full range `[0,n)` covering the whole array.
7. Empty range `[l,l)`.
8. Single element `[i,i+1)`.
9. `Integer.MIN_VALUE` and `Integer.MAX_VALUE` values.
10. External data edit after building prefix: snapshot must retain old sums.
11. Creating new snapshot after `set`: sum must change by exact delta in ranges containing `index`.
12. For closed queries `[l,r]`, compare against an oracle looping i from l to r inclusive.

**No need to compare two identical prefix implementations.** A loop oracle is an independent computation that easily catches off-by-one bugs.

## 29. Testing 2D prefixes with a nested-loop oracle

On a small R×C matrix, randomly generate four indices:

**0≤top≤bottom≤R**.

**0≤left≤right≤C**.

Oracle:

~~~text
BRUTE_RECT(grid,top,bottom,left,right):
    sum = 0
    for r from top to bottom-1:
        for c from left to right-1:
            sum += grid[r][c]
    return sum
~~~

Compare with the four-corner formula in `Prefix2D`.

### Important tests

- 0-row matrix.
- Matrix with rows but 0 columns.
- Single-row or single-column matrix.
- Rectangle empty along rows or columns.
- Rectangle covering the entire matrix.
- Matrix containing negative values.
- Jagged matrix (rows of different lengths) must be rejected if the contract requires rectangular.
- Matrix modified after building prefix: old prefix snapshot still represents build-time data.

Common bugs are forgetting `P[top][left]` or swapping r/c order.

## 30. Testing difference arrays and Fenwick with dynamic oracles

### Difference array

Generate an original array and a naive copy. For each update `[l,r)`, Δ:

- On `diff`: call `addRange(l,r,Δ)` in O(1).
- On `naive`: directly add Δ to all i from l to r−1.

After all updates:

**`diff.materialize()` must equal `naive` at every index**.

Specifically test ranges:

- `[0,n)` full update.
- `[l,l)` unchanged.
- `[n,n)` empty.
- `[n−1,n)` updating the last element.
- Multiple overlapping updates and negative Δ.

### Fenwick

Generate a mutable `naive` array and a Fenwick tree built from the same data. Repeat operations:

- **`set(index,newValue)`:** update both.
- **`sumRange(l,r)`:** compare Fenwick against naive loop.
- **`prefixExclusive(end)`:** compare against sum of `a[0..end)`.

You must test **queries after every update**, not only after all updates. That is the essential difference between Fenwick and a difference array.

### Self-check invariants

- `prefix[0]=0`.
- `prefix[i+1]−prefix[i]=a[i]` on a snapshot.
- `sumRange(l,l)=0`.
- `sumRange(l,r)+sumRange(r,t)=sumRange(l,t)`, for l≤r≤t.
- Fenwick point set to the same existing value leaves sum unchanged.
- Materializing a difference array does not mutate the original array.
- Querying sums of an old snapshot still reflects the old version.

## 31. Query count lower bounds and locality

If there is only one query, elements in the range must be read to compute the sum unless prior preprocessing or extra knowledge exists. With q static queries, prefixes amortize reading once and store cumulative totals.

**Optimizing total work** and **optimizing single-query latency** differ:

- Prefix takes O(n) initialization time, then O(1) queries.
- Direct scan has no prefix setup cost, yet long queries.
- Fenwick balances updates and queries.
- A system with massive data outside RAM may favor block prefixes or sparse indices to cut disk reads.

### CPU cache and memory

A `long` prefix array of size n+1 typically occupies about `8(n+1)` bytes of raw primitive payload, excluding Java array overhead. For n=10^7, the payload alone is roughly 80 MB. If `int` data is kept separately, add about 40 MB payload.

These numbers are based on Java `int`/`long` sizes, excluding alignment, headers, compressed references, and JVM heap headroom.

### Practical stopping point

Do not turn every problem into a Fenwick tree. If data is immutable and queries are purely range sums, prefix sums are simple, easy to verify, and often faster due to contiguous memory access.

## 32. Common mistakes

1. **Confusing `[l,r)` with `[l,r]`**, under- or over-counting the right boundary element.
2. **Omitting `P[0]=0`**, forcing a special branch for ranges starting at 0.
3. **Using `int` for sums of many large `int`s**, causing overflow.
4. **Casting to `long` after an `int+int` that already overflowed**, failing to fix the result.
5. **Skipping the `l≤r` check**, allowing reversed ranges as valid queries.
6. **Forgetting empty range `[l,l)` must return 0**.
7. **Assuming negative numbers break prefix sums**, when they only break monotonicity.
8. **Binary searching prefixes with negative numbers**, violating the sorted assumption.
9. **Assuming prefixes auto-update when modifying the original array**, breaking snapshot semantics.
10. **Updating `a[p]` without updating `P[p+1..n]`**, returning stale query results.
11. **Calling prefix point update O(1)** just because one cell `a[p]` changed, forgetting all trailing prefixes.
12. **Rebuilding in O(n) after every update without analyzing total `u·n`**, unsuitable for update-heavy workloads.
13. **Using a difference array for interleaved updates/queries and calling every query O(1)**, ignoring materialization cost.
14. **Writing `D[r]` when `diff` has length n and r=n**, out-of-bounds access.
15. **Not handling `[l,l)` or `delta=0`**, doing unnecessary work.
16. **Adding `D[r]` instead of subtracting `D[r]`**, leaking the effect past the range.
17. **Reconstructing `diff` while forgetting to add the base array**, losing original data.
18. **Adding original data twice** when using the difference representation of `a` itself.
19. **Using an old prefix after offline range updates**, returning answers for the wrong version.
20. **Moving a query across an update during offline processing**, breaking point-in-time semantics.
21. **Forgetting row 0 / column 0 in 2D prefixes**, failing boundary queries.
22. **Missing the `+P[top][left]` corner**, breaking inclusion–exclusion.
23. **Swapping row and column in 2D prefixes**, causing out-of-bounds indexing.
24. **Not validating jagged matrices**, causing 2D code to access invalid indices.
25. **Calling 2D prefix memory O(R+C)** when it is O(RC).
26. **Using one point-update Fenwick tree and claiming O(log n) range-add/range-sum**, missing the transformation.
27. **Implementing `set(index,value)` as adding `value`**, instead of using delta.
28. **Not storing current values for Fenwick point set**, making delta uncomputable.
29. **Using `lowbit(i)` at index 0**, causing the update loop to stall because `lowbit(0)=0`.
30. **Building BIT via n adds while claiming O(n) build**, when that method is O(n log n).
31. **Claiming every aggregate supports prefix subtraction**, false for `min`.
32. **Assuming binary search on prefixes is always valid**, missing the nonnegative invariant.
33. **Ignoring `BigInteger` operation cost**, implicitly assuming O(1) for arbitrary-size numbers.
34. **Treating an immutable snapshot as real-time data**, violating its contract.
35. **Skipping concurrency/snapshot versioning** in multithreaded systems, reading sums from inconsistent versions.
36. **Benchmarking q=1 yet building an O(n) prefix**, ignoring setup overhead.
37. **Not using a simple oracle for testing**, easily missing off-by-one bugs.
38. **Testing only positive arrays**, missing sign issues or false monotonicity assumptions.
39. **Not testing n=0 or empty update ranges**, risking index bugs.
40. **Comparing two identical prefix build implementations** and calling it independent testing.
41. **Updating `diff` with huge `long` deltas allowing silent overflow**, producing wrapped results.
42. **Allocating a dense 2D prefix array for very sparse data**, wasting RAM.
43. **Not specifying final-only vs. interleaved queries**, picking the wrong structure.
44. **Confusing O(1) query with O(1) overall**, omitting O(n) preprocessing and memory.
45. **Saying prefix queries "don't need original data" while the API references a mutable array**, causing lifecycle bugs.
46. **Using prefix sums on floating-point values assuming exact associativity**, wrong because roundoff can make `P[r]−P[l]` sensitive to cancellation.

## 33. Self-study exercises

**Exercise 1.** Given `a=[3,−2,5,7,0,−4]`, compute P.  
**Answer:** `[0,3,1,6,13,13,9]`.

**Exercise 2.** Compute `sum[1,5)`.  
**Answer:** `P[5]−P[1]=13−3=10`.

**Exercise 3.** Compute the sum of closed range `[2,4]`.  
**Answer:** `5+7+0=12`, equivalent to half-open `[2,5)`.

**Exercise 4.** Compute `sum[3,3)`.  
**Answer:** `0`.

**Exercise 5.** Building prefix takes O(n). What is the cost of q sum queries?  
**Answer:** `O(n+q)`.

**Exercise 6.** If `a[2]` increases by 5, which P entries change?  
**Answer:** `P[3]..P[n]`, each increasing by 5.

**Exercise 7.** With u point updates interleaved with q queries, what is the worst-case cost of rebuilding the prefix each time?  
**Answer:** `O(n+un+q)`.

**Exercise 8.** With many interleaved point edits and queries, which structure is simpler?  
**Answer:** Fenwick for sums, O(log n) per update/query.

**Exercise 9.** With negative numbers in the array, is `sumRange` via prefix difference still accurate?  
**Answer:** Yes.

**Exercise 10.** With negative numbers in the array, is P always increasing?  
**Answer:** No, so do not binary search automatically.

**Exercise 11.** On a 3×3 grid containing 1..9 row-wise, what is `[0,2)×[1,3)`?  
**Answer:** `16`.

**Exercise 12.** What is `[1,3)×[0,2)` on that grid?  
**Answer:** `24`.

**Exercise 13.** Write the 2D rectangle sum formula.  
**Answer:** `P[bottom][right]−P[top][right]−P[bottom][left]+P[top][left]`.

**Exercise 14.** How does range add +3 on `[1,4)` change `diff`?  
**Answer:** `D[1]+=3, D[4]−=3`.

**Exercise 15.** After the three sample updates, what is the final array?  
**Answer:** `[4,2,8,8,−2,−6]`.

**Exercise 16.** What is the sum `[1,5)` after the three updates?  
**Answer:** `16`.

**Exercise 17.** Why doesn't a difference array immediately answer interleaved queries in O(1) each?  
**Answer:** Accumulated recorded updates must be materialized or maintained via an auxiliary structure.

**Exercise 18.** Fenwick sets `a[2]` from 5 to 10; what is delta?  
**Answer:** `+5`.

**Exercise 19.** Fenwick sets `a[0]` from 3 to −1; what is delta?  
**Answer:** `−4`.

**Exercise 20.** After both point sets in the example, what is the full sum?  
**Answer:** `10`.

**Exercise 21.** Given an array of `int`s equal to 2 billion, what type should the prefix use?  
**Answer:** `long`, provided the sum bound fits in `long`.

**Exercise 22.** Why can't prefix subtraction replace range minimum queries?  
**Answer:** `min` has no suitable inverse to recover a range's minimum from two prefix minimums.

**Exercise 23.** When is `lower_bound` on P useful?  
**Answer:** When P is guaranteed nondecreasing, e.g., all `a[i]≥0`.

**Exercise 24.** Given a static R×C matrix, how much does processing q rectangle sum queries cost?  
**Answer:** O(RC+q) time, O(RC) memory.

**Exercise 25.** What should you consider for interleaved range add and range sum?  
**Answer:** Lazy segment tree or two Fenwick trees with the right transformation, O(log n) per operation.

**Exercise 26.** What if a sum query occurs after data changed outside the prefix object?  
**Answer:** Must create a new snapshot or actively maintain a dynamic structure.

## 34. Checklist and conclusion

Before choosing prefix sums in a query system:

1. **Confirm whether data is truly static.**
2. **Clearly define `[l,r)` vs. `[l,r]`.**
3. **Use `P[0]=0` and `P[i+1]=P[i]+a[i]`.**
4. **Check bounds `0≤l≤r≤n`.**
5. **Choose `long`/`BigInteger` appropriate for large sums**, avoiding overflow.
6. **If negative numbers exist, do not assume prefixes increase.**
7. **If queries are frequent and updates rare, consider snapshot/rebuild.**
8. **If point updates interleave with queries, consider Fenwick/segment tree.**
9. **If all range updates occur before queries, consider a difference array.**
10. **If range adds and range sums interleave, use a suitable dynamic structure.**
11. **For 2D, include row/column 0 and apply inclusion–exclusion accurately.**
12. **Check O(n) or O(RC) memory before allocating.**
13. **Keep data versions immutable when snapshots are used concurrently**, avoiding stale index reads.
14. **Separate preprocessing cost from per-query cost** in analysis.
15. **Count updates and queries accurately**, rather than looking only at query Big-O.
16. **Do not use prefix subtraction for arbitrary aggregates**; check whether an inverse exists.
17. **Perform QA with a direct-scan oracle**, not just another prefix implementation.
18. **Test negatives, `int` bounds, empty ranges, full ranges, and empty data.**
19. **For difference arrays, verify the final array by updating a copy directly.**
20. **For Fenwick, verify every query after every update**, not just the final state.
21. **If processing queries offline, preserve point-in-time query semantics.**
22. **Document problem assumptions**: integer addition, static data, point updates, or range updates.

**Conclusion:** prefix sums **trade O(n) preprocessing time and memory for O(1) range sum queries on static data**. A single point update changes an entire suffix of P, making direct maintenance Θ(n). When many updates are batched before querying, a **difference array** achieves O(1) range updates and O(n) reconstruction. When updates and queries interleave, a **Fenwick tree or segment tree** restores O(log n) balance. What matters is not merely memorizing `P[r]−P[l]`, but **choosing the right structure for the actual query and update schedule**.
