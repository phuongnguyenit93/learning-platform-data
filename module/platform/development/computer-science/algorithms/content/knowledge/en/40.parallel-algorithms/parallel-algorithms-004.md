# Parallel Prefix Sum (Parallel Scan)

**Parallel scan** transforms a sequence into its **cumulative prefix sums**, distributing the computation across multiple execution threads rather than forcing one thread to sum sequentially from start to finish. It is a foundational **parallel primitive**: beyond prefix sums, the same algorithmic pattern powers stream compaction, radix sort, index construction, vector processing, data segmentation, and many parallel aggregations on CPU and GPU.

The core idea: sequential prefix sum requires **O(n) work** yet also has an O(n)-length dependency chain if each element is updated directly in order. Parallel algorithms organize the computation into **trees and synchronized phases** to shorten the **longest dependency path (span/depth)** to **O(log n)**, sometimes trading off extra work.

This lesson belongs to the **Parallel Algorithms** group and clarifies:

- How **inclusive scan** differs from **exclusive scan**.
- Why an associative operator and an identity element are required for general scan.
- How **Hillis–Steele** (also seen in Kogge–Stone-style patterns) achieves O(n log n) work and O(log n) span using separate per-phase buffers.
- How **Blelloch scan** via **upsweep/downsweep** achieves O(n) work and O(log n) span in the ideal parallel model.
- Practical **blocked scan** on CPUs: parallel local scans, scanning block totals, and adding offsets.
- Java 17's **`Arrays.parallelPrefix`** API, synchronization layout to prevent races, and why small arrays may run slower than sequential code.
- Applications: static range-sum queries, stream compaction, segmented scan, 2D array prefix sums, and GPU data preparation.
- A standalone **Java 17+ program**, sample output, verification against a sequential oracle, and randomized checks.

Main demonstrations use **`int[]`** arrays and compute sums in **`long`** to prevent `int` overflow. Work/span analysis assumes word addition costs O(1); actual Java runtime still depends on scheduling, array size, memory bandwidth, and core count.

## 1. Review of Sequential Prefix Sum

Given sequence:

**a=[a₀,a₁,...,aₙ₋₁]**.

Definition of **inclusive** prefix sum:

**S[i]=Σ_{j=0}^{i} a[j]**, for 0≤i<n.

Definition of **exclusive** prefix sum:

**E[i]=Σ_{j=0}^{i−1} a[j]**, for 0≤i<n with E[0]=0.

For sequence:

~~~text
a = [3, -2, 5, 7, 0, -4]

Inclusive S:
    [3, 1, 6, 13, 13, 9]

Exclusive E:
    [0, 3, 1, 6, 13, 13]
~~~

To obtain the familiar prefix array of length n+1 for half-open range queries, construct P:

**P[0]=0** and **P[i+1]=S[i]**.

Thus:

~~~text
P = [0, 3, 1, 6, 13, 13, 9]
~~~

For 0≤l≤r≤n:

**sum[l,r)=P[r]−P[l]**.

### Sequential Algorithm

~~~text
P[0] = 0
for i from 0 to n-1:
    P[i+1] = P[i] + a[i]
~~~

There are n additions in total, so **work is Θ(n)**. However, because P[i+1] depends on P[i], running this exact loop gives **span Θ(n)**. Effective parallelization requires a **different dependency graph**, not merely wrapping multiple threads around a dependent loop.

## 2. Mathematical Requirement: Monoid

Scan is not limited to addition. Consider a set of values and a binary operator:

**x ⊕ y**.

To apply tree-based scan algorithms generally, we need:

**Associativity:**

**(a⊕b)⊕c = a⊕(b⊕c)**.

**Identity element e:**

**e⊕a=a⊕e=a**.

A set equipped with an operator satisfying both properties is a **monoid**.

Examples:

| Operation | Identity | Tree-scannable? |
| --- | --- | --- |
| Integer addition | 0 | Yes |
| Integer multiplication in a specified domain | 1 | Yes |
| Bitwise XOR | 0 | Yes |
| Bitwise OR | 0 | Yes |
| Min on a domain with +∞ | +∞ | Yes |
| Max on a domain with −∞ | −∞ | Yes |
| Ordered string concatenation | Empty string | Yes, while preserving order |

**Commutativity is not required.** String concatenation generally has a⊕b different from b⊕a, yet remains associative. Scan algorithms must therefore preserve **left-before-right order** when combining segments.

### Why Not Every Operator?

Subtraction and division are not associative in general. Changing parentheses changes their results; a tree-based parallel computation cannot automatically replace sequential evaluation while keeping identical semantics.

### Floating-Point Numbers

`float`/`double` addition is not **bit-exact** associative due to rounding:

**(a+b)+c** can differ from **a+(b+c)**.

Thus a parallel floating-point scan may show rounding differences compared with sequential summation. Specify a tolerance, enforce a fixed evaluation order when reproducibility is required, or use numerically more stable techniques; never claim floating-point results are always bitwise identical.

## 3. Work, Span, and Speedup

To evaluate parallel algorithms, use at least three metrics:

**Work W(n):** total operations executed across all workers.

**Span S(n):** length of the longest dependency path given sufficient processors and ideally concurrent primitive operations.

**Execution time T_p(n):** execution time with p actual processors.

A standard lower bound:

**T_p(n)≥max(W(n)/p,S(n))**,

ignoring constant factors and implementation-specific overhead.

### Examples

- Sequential prefix loop: W=Θ(n), S=Θ(n).
- Hillis–Steele: W=Θ(n log n), S=Θ(log n) in the ideal parallel-rounds model.
- Blelloch: W=Θ(n), S=Θ(log n).
- Blocked scan with p blocks and **sequential** scan of block totals: W=Θ(n+p), span/critical time in the p-worker model roughly **O(n/p+p)**.

### Why Track Both W and S?

An algorithm with short span that performs n log n work can perform poorly on machines with few cores or massive datasets. A work-efficient algorithm saves total resources yet can still be slowed down on small inputs by synchronization overhead.

**Speedup(p)=T_1/T_p** is not guaranteed to equal p. Memory bandwidth, synchronization, and physical core counts can become bottlenecks.

## 4. Hillis–Steele: Doubling-Stride Addition

Hillis–Steele builds an inclusive scan in **phases**. In phase d, each element adds the value **2^d** positions to its left, if one exists.

Let X^(0)[i]=a[i]. For offset=1, 2, 4, 8, ...:

**X_new[i] = X_old[i]** if i<offset.

**X_new[i] = X_old[i−offset] + X_old[i]** if i≥offset.

After ceil(log₂ n) phases, X holds the inclusive scan.

### Why Double the Offset?

- After offset=1, each element aggregates at most its 2 nearest elements.
- After offset=2, each element aggregates at most its 4 nearest elements.
- After offset=4, each element aggregates at most its 8 nearest elements.
- Repeat until the span covers all n elements.

This converts a linear dependency chain into a **logarithmic number of globally synchronized stages**.

## 5. Step-by-Step Hillis–Steele Example

With a six-element sequence:

~~~text
Initial:
[3, -2, 5, 7, 0, -4]

Offset 1:
[3, 1, 3, 12, 7, -4]

Offset 2:
[3, 1, 6, 13, 10, 8]

Offset 4:
[3, 1, 6, 13, 13, 9]
~~~

After offset 4, we obtain the exact inclusive scan:

**[3,1,6,13,13,9]**.

Tracing the last element:

- After offset 1, −4 has not yet incorporated values further left than one step.
- After offset 2, it has accumulated contributions from a group of up to 4 elements.
- After offset 4, it incorporates the head of the sequence and reaches 9.

### Crucial Rule: Always Read from the Previous Phase

Within each phase, every addition must read **X_old**, never a value freshly overwritten by another thread in the same phase.

Updating in-place freely without synchronization yields schedule-dependent results and ceases to be a valid Hillis–Steele scan.

The Java code allocates **two arrays (old/next) per phase** and relies on the synchronization barrier at the end of the parallel stream terminal operation.

## 6. Cost of Hillis–Steele

When n is a power of two, at offset=2^d there are:

**n−2^d additions**.

Summed across all phases:

**Σ_{d=0}^{log₂n−1}(n−2^d) = nlog₂n−(n−1)**.

For n=8:

- Offset 1: 7 additions.
- Offset 2: 6 additions.
- Offset 4: 4 additions.
- Total: **17 additions**, excluding copies.

Hence:

**Work W(n)=Θ(n log n)**.

Operations within a single phase depend only on prior-phase data, and there are roughly log n sequential phases:

**Span S(n)=Θ(log n)**

given sufficient processors and O(1) operations.

### When Is This Useful?

- Simple to describe and verify.
- Fits certain SIMD/GPU execution models where inter-phase barriers and memory access patterns align well.
- Can be fast on moderate dataset sizes and specific architectures.

However, because its work is suboptimal, it is rarely the first choice when optimizing total throughput on large datasets.

## 7. Blelloch Scan: Two Passes Over a Tree

**Blelloch scan** structures the computation on a balanced binary tree in two phases:

1. **Upsweep (reduce):** from leaves to root, each node stores the sum of a subrange.
2. **Downsweep:** from root to leaves, propagate to each node the sum of everything strictly **preceding** its subrange.

The downsweep result at the leaves is the **exclusive scan**. The inclusive scan follows via:

**S[i]=E[i]+a[i]**,

or build the length-(n+1) prefix array P directly via:

**P[i]=E[i]** for 0≤i<n,

and **P[n]=E[n−1]+a[n−1]** when n>0.

### Padding to a Power of Two

To simplify array-based tree indexing, let:

**m=2^{ceil(log₂ max(1,n))}**.

Copy the n elements into an array of length m; assign **identity=0** to the remaining slots.

Zero padding does not alter the sums of the real elements.

For n=6, m=8:

~~~text
Original: [3, -2, 5, 7, 0, -4]
Padded:   [3, -2, 5, 7, 0, -4, 0, 0]
~~~

Since **n≤m<2n** for n>0, padding keeps complexity within O(n).

## 8. Upsweep: Accumulating Subtrees

At the first level, pair adjacent leaves. At the next level, combine pairs of length-2 segments. Continue with lengths 4, 8, ...

For n=8 and m=8:

~~~text
for halfSpan = 1, 2, 4:
    groupSize = 2 * halfSpan

    parallel for each group:
        right = last index of group
        left  = right - halfSpan
        tree[right] += tree[left]
~~~

The `right` nodes at any single level belong to **disjoint segments**, so they can update in parallel without write conflicts.

After all levels, **tree[m−1]** holds the sum of the entire padded sequence.

### Proof by Induction on Group Length

- Initially, every leaf represents a single element.
- If left and right sub-segments hold accurate sums, adding them into the parent node yields the sum of the combined segment.
- After log₂m levels, the root contains the sum of all m elements.

For non-commutative operators, the order must be **left ⊕ right**, never reversed.

## 9. Downsweep: Propagating Left Sums Rightward

After upsweep, set:

**tree[m−1]=0**,

because the sum **preceding the entire sequence** is the identity.

Proceed from large groups down to small groups:

~~~text
for halfSpan = m/2, m/4, ..., 1:
    groupSize = 2 * halfSpan

    parallel for each group:
        right = last index of group
        left = right - halfSpan

        t = tree[left]
        tree[left] = tree[right]
        tree[right] = tree[right] + t
~~~

Meaning:

- The left child receives the prefix sum **preceding the entire group**.
- The right child receives the prefix preceding the group **plus the left sub-segment's sum**.

Upon reaching leaf i, its value is the sum of all elements before a[i], namely **E[i]**.

### Example

For `[3,−2,5,7,0,−4]` padded to 8:

~~~text
Exclusive for padded 8 leaves:
[0, 3, 1, 6, 13, 13, 9, 9]

Exclusive for 6 original values:
[0, 3, 1, 6, 13, 13]

Full prefix P of length n+1:
[0, 3, 1, 6, 13, 13, 9]
~~~

The padded zeros **do not represent new input elements**; discard them from the final output.

## 10. Work/Span Proof for Blelloch

A complete tree with m leaves has **m−1 internal nodes**.

**Upsweep** executes one combine per internal node:

**m−1 combines**.

**Downsweep** visits each internal node once, doing one combine and assignments:

**m−1 node updates**.

Since m<2n for n>0:

**Work = Θ(m)=Θ(n)**.

Tree height:

**log₂m=Θ(log n)**.

Upsweep climbs log₂m levels; downsweep descends log₂m levels. Groups at each level run in parallel, giving:

**Span = Θ(log n)**

in an ideal PRAM model ignoring scheduling and memory-barrier costs.

### Key Distinction

Hillis–Steele reduces span at the cost of **raising total work to Θ(n log n)**.

Blelloch retains **Θ(n) work** like the sequential scan while achieving **Θ(log n) span**—that is what **work-efficient parallel scan** means.

Do not turn this into a claim that "Java parallel streams always run in T=O(log n)": on p real cores, W/p and overhead still apply, and you do not have infinite processors.

## 11. Converting Exclusive Scan to Inclusive Scan and P

For n>0:

**S[i]=E[i]⊕a[i]**.

For addition:

**S[i]=E[i]+a[i]**.

To form array P of length n+1:

**P[0]=0**,

**P[i+1]=S[i]**.

You can construct P from Blelloch with minimal extra work:

- Copy E[0..n−1] into P[0..n−1].
- Compute P[n]=E[n−1]+a[n−1].

For n=0, the standard prefix array is:

**P=[0]**.

### Range Queries

Once P is built properly:

**sum(l,r)=P[r]−P[l]**, 0≤l≤r≤n.

Building P in parallel speeds up only the **preprocessing phase**; it does not change the O(1) query nature of static range sums.

If `a` mutates, P does not automatically update. Parallel scan is suited for building prefixes over **a static batch or snapshot**, not for making dynamic point updates O(1).

## 12. Blocked Parallel Scan: A Practical Approach

On multicore machines, spawning tasks per tree node at every level can incur heavy overhead. A more CPU-friendly strategy **partitions the array into p contiguous blocks**.

Three steps:

1. **Local scan:** in parallel, compute local prefix sums per block assuming each block starts at 0, while recording each block's total.
2. **Scan block totals:** compute the sum of preceding blocks for each block, yielding **offsets**.
3. **Fix-up:** in parallel, add each block's offset to all local prefix entries in that block.

Example with:

~~~text
a = [3, -2, 5, 7, 0, -4]

Block 0 = [3, -2]
Block 1 = [5, 7]
Block 2 = [0, -4]

Local inclusive:
Block 0: [3, 1], total=1
Block 1: [5, 12], total=12
Block 2: [0, -4], total=-4

Block offsets:
[0, 1, 13]

After adding offsets:
Block 0: [3, 1]
Block 1: [6, 13]
Block 2: [13, 9]
~~~

Combined inclusive result:

**[3,1,6,13,13,9]**.

### Why Does Block b's Local Scan Need an Offset?

The local scan only sees elements inside block b. Every element in block b also needs the sum of **all preceding blocks 0..b−1**. That offset is precisely the exclusive scan of the block totals array.

## 13. Analyzing Blocked Scan by How Offsets Are Computed

Suppose n elements are divided roughly evenly across p blocks, p≤n.

**Parallel local scan:** each worker handles roughly n/p elements; total work O(n).

**Scanning p block totals:**

- If done sequentially: O(p) work, O(p) span.
- If done via parallel tree scan: O(p) work, O(log p) span.

**Parallel fix-up:** each worker updates roughly n/p elements; work O(n).

Thus, with **sequential** offsets as in the Java demo below:

**Work Θ(n+p)=Θ(n)** when p≤n.

**Span/time in a p-processor model ≈ O(n/p+p)**.

If scanning block totals is also implemented with a work-efficient parallel scan, it can reach:

**Span ≈ O(n/p+log p)**

in an ideal model with enough workers and ignoring scheduler/memory overhead.

### Choosing p

Do not set p=n for arbitrary inputs: when every block has length 1, a sequential offset scan degrades back to O(n).

Typically choose a block count near the physical worker count, or slightly higher for load balancing combined with **parallel block-total scanning** if needed. Actual efficiency depends on p, batch size, and RAM bandwidth.

## 14. Java `Arrays.parallelPrefix`

Java 17 provides an API in **`java.util.Arrays`**:

**`Arrays.parallelPrefix(array, operator)`**.

With a **`long[]`** array and addition:

~~~java
Arrays.parallelPrefix(values, Long::sum);
~~~

The result is an **in-place inclusive scan** on `values`.

Example:

~~~text
Before: [3, -2, 5, 7, 0, -4]
After:  [3, 1, 6, 13, 13, 9]
~~~

### Notes

- This API is **inclusive**; if you need P of length n+1, set P[0]=0 and copy the result into P[1..n].
- It mutates the passed array in-place, so **clone/copy** first if you need to preserve the original input.
- The operator must be **associative** per the algorithm's contract.
- It may use the ForkJoin common pool and internal optimizations; small inputs are not guaranteed to execute across multiple cores.
- Do not treat internal scheduling rules or performance as fixed across JVM versions.

In this lesson, `Arrays.parallelPrefix` serves as a **production-oriented reference API** alongside the custom educational Hillis–Steele and Blelloch implementations.

## 15. Race Conditions and Inter-Level Barriers

A correct parallel algorithm requires not just valid algebra, but also valid **memory behavior**.

### Hillis–Steele

Within a level:

- All workers only **read** the `old` array.
- Each worker writes to **its own distinct index** of the `next` array.
- Only after all workers finish are `old` and `next` swapped.

Allowing workers to write directly into `old` while another worker reads a freshly modified slot yields interleaving-dependent results.

### Blelloch

At any upsweep or downsweep level:

- Each group covers a subrange disjoint from all other groups.
- Only slots belonging to that group are modified.
- At the end of a level, all tasks must finish before starting the next level.

In code, each terminal call:

**`IntStream.range(...).parallel().forEach(...)`**

returns only after all stream elements have finished processing. Therefore the next level's loop never begins before the current level completes.

### Never Parallelize a Truly Dependent Loop Directly

The loop:

~~~java
for (int i = 0; i < n; i++) {
    prefix[i + 1] = prefix[i] + a[i];
}
~~~

cannot simply be converted to a `parallel().forEach` over i, because `prefix[i+1]` **reads the result of the preceding iteration**. Use Hillis–Steele, Blelloch's tree, or partitioning + offsets as shown above.

## 16. False Sharing, Bandwidth, and Granularity

Even when workers write to **distinct indices**, they can still contend on cache transfers if those indices share the **same cache line**.

**False sharing** happens when multiple cores modify logically independent slots within the same coherency unit, causing cache-line ping-pong.

Practical considerations:

- **Granularity:** tiny tasks incur high scheduling overhead.
- **Memory bandwidth:** scans perform only a handful of additions per element and often hit memory-transfer limits.
- **Allocation:** Hillis–Steele allocates a `next` array at every level, increasing copying and GC pressure.
- **Cache locality:** blocked scan sweeps contiguous chunks, which is generally favorable for CPU caches.
- **Synchronization:** every level needs a barrier; log n levels still add overhead.
- **NUMA:** multi-socket systems have non-uniform memory access latencies.

Accordingly, a theoretical **O(log n) span** does not mean scanning 100 elements in Java will beat a simple `for` loop. Benchmark at realistic sizes and conditions.

## 17. Range-Sum Queries After Parallel Prefix Construction

Whether P is built sequentially, via Blelloch, blocked scan, or `Arrays.parallelPrefix`, P must match under exact integer arithmetic:

**P[0]=0**.

**P[k]=Σ_{i=0}^{k−1}a[i]**.

Then:

**rangeSum(l,r)=P[r]−P[l]**.

Example:

~~~text
a = [3, -2, 5, 7, 0, -4]
P = [0, 3, 1, 6, 13, 13, 9]

sum[1,5) = P[5]-P[1] = 13-3 = 10
sum[2,6) = P[6]-P[2] = 9-1 = 8
sum[3,3) = 0
~~~

### Why Not Re-Scan per Query?

If `a` is static and there are many range-sum queries, building P once outperforms scanning per query.

Parallel scan is especially useful when **n is very large, parallel hardware is plentiful**, and prefix construction represents a major pipeline stage.

For small q and small n, a simple sequential loop is simpler, faster, and lower overhead.

## 18. Application: Stream Compaction

**Stream compaction** retains elements satisfying a predicate while preserving their original relative order.

Given:

~~~text
a = [4, -1, 0, 7, -3, 2]
Keep positive values (>0).
Flags = [1, 0, 0, 1, 0, 1]
~~~

Compute the **exclusive scan of flags**:

~~~text
Positions = [0, 1, 1, 1, 2, 2]
~~~

Each element with `flag=1` is scattered to index `Positions[i]`:

- `a[0]=4` → `output[0]`.
- `a[3]=7` → `output[1]`.
- `a[5]=2` → `output[2]`.

Result:

**[4,7,2]**.

Total kept elements:

**count = Positions[n−1] + Flags[n−1] = 3**,

or read `P[n]` from a full length-(n+1) exclusive prefix.

### Why Do Scatters Never Collide?

Positions with `flag=1` receive indices equal to the count of kept elements preceding them. Thus every kept element gets a **unique** output slot, strictly increasing with input index.

This makes compaction parallelizable: threads compute predicates locally, run a scan for output offsets, and write to disjoint output positions.

### Edge Cases

If no element is kept, output length is 0. If all are kept, `Positions` is `[0,1,...,n−1]`. If input is empty, `count=0`; never access `Positions[−1]`.

## 19. Application in Parallel Radix Sort

One pass of **radix sort** classifies elements by the current bit or digit.

For a **binary stable partition** on one bit:

1. Compute each element's bit flag.
2. Scan flags to find relative order within the `bit=1` group.
3. From the total number of `bit=0` elements, determine the starting offset of the `bit=1` group.
4. Scatter each element to its unique slot, preserving original order within each group.

For `bit=1`:

**oneBefore(i)=exclusiveScan(flag)[i]**.

**zeroBefore(i)=i−oneBefore(i)**.

If total zeros is Z:

- `bit=0` elements → `dest=zeroBefore(i)`.
- `bit=1` elements → `dest=Z+oneBefore(i)`.

Because destinations are unique and increase within each group, partitioning is **stable**.

A multi-bit radix sort repeats digit/bit passes combining scan, histogram, and scatter.

### Do Not Assume Radix Sort Is Always O(n)

If digit count is fixed and each pass is O(n), total work can be linear in n; yet you must still account for **number of digit passes**, key size, auxiliary memory, and bandwidth. Scan is just one primitive in the pipeline.

## 20. Segmented Scan: Multiple Independent Prefixes in One Sequence

Often the input consists of contiguous groups (segments), each needing its own prefix.

Example:

~~~text
a     = [3, -2, 5 | 7, 0 | -4]
start = [1,  0, 0 | 1, 0 |  1]
~~~

**Inclusive segmented sums:**

~~~text
[3, 1, 6 | 7, 7 | -4]
~~~

**Exclusive segmented sums:**

~~~text
[0, 3, 1 | 0, 7 | 0]
~~~

At the start of each segment, the sum must reset to identity instead of inheriting the previous segment's prefix.

### Casting as a Scan Over State Pairs

Represent each element as a pair:

**(value, startFlag)**.

For two pairs `(x,hx)` and `(y,hy)`, define left-to-right combination:

**(x,hx) ⊗ (y,hy) = (hy ? y : x+y, hx OR hy)**.

If the right operand contains a segment start, the final segment's accumulated value lies entirely inside the right operand, so discard the left accumulation. Otherwise, add onto the left sum.

This operator is associative when each pair represents a segment summary, with identity **(0,false)**. Therefore the same parallel scan architecture applies, though the state and proof differ from plain addition.

### Applications

- Per-key prefixes on sorted groups.
- Ragged batches and CSR-format processing.
- Signal-segment statistics.
- Grouped running totals on GPUs.

Never run a flat scan and subtract a constant if boundary metadata varies arbitrarily without proving the transformation valid.

## 21. Two-Dimensional Parallel Scan

For a static R×C matrix, a 2D prefix table can be built from two sets of 1D scans:

1. Scan along each row to accumulate columns 0 through the current column.
2. Scan along each column over those results to accumulate preceding rows.

After adding a zero row and zero column, rectangle queries follow:

**sum([r1,r2)×[c1,c2))=P[r2][c2]−P[r1][c2]−P[r2][c1]+P[r1][c1]**.

### Two Different Parallel Axes

Rows can be scanned independently in parallel. When scanning columns, independent columns can also run in parallel, though column-wise access has poorer spatial locality in row-major layouts.

Optimization may call for tiling/transposition or block scans to improve locality. Memory layout and overhead can outweigh logarithmic depth.

### Dynamic Matrices

If matrix entries update frequently, a materialized prefix table becomes a stale snapshot. Parallel scan **speeds up full rebuilds when resources permit**; it does not magically give O(1) dynamic point updates and rectangle queries.

## 22. Parallel Scan on GPUs

GPUs have massive thread counts and distinct memory hierarchies compared with CPUs. Parallel scan is a standard GPU primitive because:

- Thread blocks can process independent tiles.
- Each tile can perform upsweep/downsweep in shared memory.
- Tile totals are scanned at a higher level.
- Block offsets are added back to finalize the global prefix.

### Practical Concerns

- **Synchronization:** threads within a block use barriers; across blocks require multiple kernel launches or safe protocols.
- **Memory coalescing:** adjacent threads should access adjacent addresses.
- **Bank conflicts:** poorly strided shared memory layouts cause stalls.
- **Occupancy:** overly large tiles consume excessive registers/shared memory.
- **Multi-level scan:** datasets exceeding one block require scanning block totals recursively.
- **Determinism:** floating-point reduction trees can change summation order.

Blelloch's work-efficient concept transfers cleanly, but Java code with parallel streams is **not a CUDA kernel**. Never extrapolate GPU memory/latency metrics directly to Java CPUs without measuring.

## 23. Overflow Management and Numeric Types

In Java, `int` is signed 32-bit; `long` is signed 64-bit.

Example:

~~~text
a = [2147483647, 2147483647, -2147483648, 1]
P = [0, 2147483647, 4294967294, 2147483646, 2147483647]
~~~

Adding the first two `int`s with `int` arithmetic:

**2147483647+2147483647**

overflows `int`, corrupting the exact mathematical sum.

Safer practice when input is `int[]`:

- Widen each `a[i]` to `long` before adding.
- Use `long[]` for trees and prefix arrays.
- When input is `long[]` or sums can exceed `long`, consider `Math.addExact` to detect overflow or `BigInteger` for exact results.

### Modular Associativity vs. Mathematical Associativity

Wrapping `long` addition in Java modulo 2^64 remains modularly associative, yet no longer equals the mathematical integer sum once `long` range is exceeded.

The demo takes `n` `int` elements bounded by Java array limits, so the sum of `int`s fits safely within `long`. That is not an automatic guarantee for arbitrary input types or extended arithmetic models.

## 24. Standalone Java 17+ Program: Four Scan Approaches

The program implements:

1. **`sequentialPrefix`**: sequential oracle returning P of length n+1.
2. **`hillisSteeleInclusive`**: parallel across offsets, allocating a fresh `next` array per phase, returning an n-element inclusive scan.
3. **`blellochPrefix`**: upsweep/downsweep on a padded tree, returning the full n+1 prefix without modifying input.
4. **`blockedPrefix`**: divides into caller-specified blocks, runs parallel local scans and fix-ups with a **sequential** block-totals scan, returning the full n+1 prefix.
5. **`libraryPrefix`**: calls Java 17's **`Arrays.parallelPrefix`** and converts the inclusive result into P.
6. **`show`**: verifies every implementation against the oracle and prints prefixes for cases including negatives, `int` extremes, n=0, n=1, and non-powers of two.

**Filename: ParallelScanDemo.java**

~~~java
import java.util.Arrays;
import java.util.Objects;
import java.util.stream.IntStream;

public class ParallelScanDemo {

    // Sequential oracle, O(n) work and O(n) span.
    static long[] sequentialPrefix(int[] input) {
        Objects.requireNonNull(input, "input");

        long[] result = new long[input.length + 1];

        for (int i = 0; i < input.length; i++) {
            result[i + 1] = result[i] + input[i];
        }

        return result;
    }

    // Inclusive scan: O(n log n) work and O(log n)
    // ideal span. Each stage reads an immutable old array.
    static long[] hillisSteeleInclusive(int[] input) {
        Objects.requireNonNull(input, "input");
        int n = input.length;

        long[] current = new long[n];

        for (int i = 0; i < n; i++) {
            current[i] = input[i];
        }

        // long offset avoids overflow if n is very large.
        for (long offset = 1; offset < n; offset *= 2) {
            final int shift = (int) offset;
            final long[] previous = current;
            long[] next = new long[n];

            IntStream.range(0, n).parallel().forEach(i -> {
                long left = i >= shift
                        ? previous[i - shift] : 0L;
                next[i] = previous[i] + left;
            });

            // All tasks of this phase have finished.
            current = next;
        }

        return current;
    }

    // Work-efficient exclusive scan via upsweep/downsweep.
    // Returns P with length n+1.
    static long[] blellochPrefix(int[] input) {
        Objects.requireNonNull(input, "input");
        int n = input.length;

        if (n == 0) {
            return new long[] {0L};
        }

        int size = 1;

        while (size < n) {
            if (size > (1 << 29)) {
                throw new IllegalArgumentException(
                        "padded scan array too large");
            }
            size <<= 1;
        }

        long[] tree = new long[size];

        for (int i = 0; i < n; i++) {
            tree[i] = input[i];
        }

        // UPSWEEP: right node accumulates left subtree.
        for (int span = 1; span < size; span *= 2) {
            final int half = span;
            final int groupSize = 2 * span;
            final int groups = size / groupSize;

            IntStream.range(0, groups)
                    .parallel().forEach(group -> {
                int right =
                        (group + 1) * groupSize - 1;
                int left = right - half;

                tree[right] += tree[left];
            });
        }

        // Identity at the root starts exclusive prefix.
        tree[size - 1] = 0L;

        // DOWNSWEEP: distribute the prefix before each
        // subtree. Different groups write disjoint nodes.
        for (int span = size / 2; span >= 1; span /= 2) {
            final int half = span;
            final int groupSize = 2 * span;
            final int groups = size / groupSize;

            IntStream.range(0, groups)
                    .parallel().forEach(group -> {
                int right =
                        (group + 1) * groupSize - 1;
                int left = right - half;

                long oldLeft = tree[left];
                tree[left] = tree[right];
                tree[right] += oldLeft;
            });
        }

        long[] prefix = new long[n + 1];

        // First n results are exclusive prefixes.
        System.arraycopy(tree, 0, prefix, 0, n);

        // Complete the prefix P[n].
        prefix[n] = prefix[n - 1] + input[n - 1];
        return prefix;
    }

    // Three-stage block scan. The offsets step is
    // deliberately sequential: span O(n/p + p).
    static long[] blockedPrefix(
            int[] input, int requestedBlocks) {

        Objects.requireNonNull(input, "input");

        if (requestedBlocks < 1) {
            throw new IllegalArgumentException(
                    "requestedBlocks must be positive");
        }

        int n = input.length;

        if (n == 0) {
            return new long[] {0L};
        }

        final int blocks = Math.min(requestedBlocks, n);
        final long[] prefix = new long[n + 1];
        final long[] blockSums = new long[blocks];

        // Step 1: scan each block with local offset zero.
        IntStream.range(0, blocks)
                .parallel().forEach(block -> {
            int start = (int) ((long) block * n / blocks);
            int end =
                    (int) ((long) (block + 1) * n / blocks);

            long running = 0L;

            for (int i = start; i < end; i++) {
                running += input[i];
                prefix[i + 1] = running;
            }

            blockSums[block] = running;
        });

        // Step 2: exclusive prefix of the block totals.
        long[] offsets = new long[blocks];
        long running = 0L;

        for (int block = 0; block < blocks; block++) {
            offsets[block] = running;
            running += blockSums[block];
        }

        // Step 3: add the correct offset to each block.
        IntStream.range(0, blocks)
                .parallel().forEach(block -> {
            int start = (int) ((long) block * n / blocks);
            int end =
                    (int) ((long) (block + 1) * n / blocks);

            long offset = offsets[block];

            for (int i = start; i < end; i++) {
                prefix[i + 1] += offset;
            }
        });

        return prefix;
    }

    // Java 17 library inclusive scan, adapted to P[0]=0.
    static long[] libraryPrefix(int[] input) {
        Objects.requireNonNull(input, "input");

        long[] inclusive = new long[input.length];

        for (int i = 0; i < input.length; i++) {
            inclusive[i] = input[i];
        }

        Arrays.parallelPrefix(inclusive, Long::sum);

        long[] result = new long[input.length + 1];
        System.arraycopy(
                inclusive, 0, result, 1, input.length);

        return result;
    }

    static void show(
            String label, int[] input, int blocks) {

        int[] original = input.clone();
        long[] expected = sequentialPrefix(input);
        long[] blelloch = blellochPrefix(input);
        long[] blocked = blockedPrefix(input, blocks);
        long[] library = libraryPrefix(input);
        long[] hillis = hillisSteeleInclusive(input);

        long[] hillisAsPrefix =
                new long[input.length + 1];

        System.arraycopy(
                hillis, 0, hillisAsPrefix, 1, hillis.length);

        if (!Arrays.equals(expected, blelloch)
                || !Arrays.equals(expected, blocked)
                || !Arrays.equals(expected, library)
                || !Arrays.equals(expected, hillisAsPrefix)) {
            throw new AssertionError(
                    "Scan mismatch: " + label);
        }

        if (!Arrays.equals(input, original)) {
            throw new AssertionError(
                    "Input array was modified");
        }

        System.out.println(
                label + " blocks=" + blocks
                + ": prefix=" + Arrays.toString(expected)
                + ", total=" + expected[input.length]);
    }

    public static void main(String[] args) {

        int[] base = {3, -2, 5, 7, 0, -4};

        show("Base", base, 3);
        show("Empty", new int[] {}, 2);
        show("Single", new int[] {7}, 4);
        show("Zeros", new int[] {0, 0, 0, 0}, 3);
        show("Extremes", new int[] {
                Integer.MAX_VALUE,
                Integer.MAX_VALUE,
                Integer.MIN_VALUE,
                1
        }, 3);
        show("Odd", new int[] {5, -3, 4, 1, 9}, 2);
        show("PowerTwo", new int[] {
                6, -1, 2, 5, 0, -3, 4, 7
        }, 4);

        long[] prefix = blockedPrefix(base, 3);
        System.out.println(
                "Base range [1,5): "
                + (prefix[5] - prefix[1]));

        System.out.println(
                "All four scan methods match "
                + "the sequential oracle.");
    }
}
~~~

Run with JDK 17 or later:

~~~bash
javac -encoding UTF-8 ParallelScanDemo.java
java ParallelScanDemo
~~~

**Exact expected output:**

~~~text
Base blocks=3: prefix=[0, 3, 1, 6, 13, 13, 9], total=9
Empty blocks=2: prefix=[0], total=0
Single blocks=4: prefix=[0, 7], total=7
Zeros blocks=3: prefix=[0, 0, 0, 0, 0], total=0
Extremes blocks=3: prefix=[0, 2147483647, 4294967294, 2147483646, 2147483647], total=2147483647
Odd blocks=2: prefix=[0, 5, 2, 6, 7, 16], total=16
PowerTwo blocks=4: prefix=[0, 6, 5, 7, 12, 12, 9, 13, 20], total=20
Base range [1,5): 10
All four scan methods match the sequential oracle.
~~~

### Rationale Behind This Code Structure

**Hillis–Steele** allocates a fresh array per phase to prevent cross-reads/writes and make the O(n log n) work clear.

**Blelloch** uses a padded `long` array and disjoint groups per level. When n=0, it returns `[0]`. When n>0, `P[n]` is reconstructed from the exclusive prefix and the last element.

**Blocked** avoids copying the entire sequence at every phase. Blocks write to disjoint slices of `prefix`; the offset scan loops sequentially over p blocks, giving span bound O(n/p+p) without falsely claiming O(n/p+log p).

**`Arrays.parallelPrefix`** receives `long[]` and `Long::sum`, avoiding `int` overflow on extreme inputs.

**`show`** checks all four implementations against the sequential oracle and verifies the input array remains unchanged.

### Do Not Mistake the Demo for a Benchmark

This example verifies correctness; do not use tiny arrays to draw conclusions about speedup. Java parallel streams and `ForkJoinPool` have significant overhead on small inputs. Performance testing requires a dedicated benchmark with warm-up, large arrays, repeated trials, and tuned worker counts.

## 25. Verifying Every Variant with an Independent Oracle

The most reliable oracle for integer prefix sums on small arrays is the loop:

~~~text
P[0] = 0
for i = 0 .. n-1:
    P[i+1] = P[i] + a[i]
~~~

When testing parallel scan, never compare only two tree algorithms against each other, as both could share the same indexing bug.

Comparisons to run:

- **Hillis `inclusive[i] == P[i+1]`**.
- **Blelloch `fullPrefix[i] == P[i]`** for i=0..n.
- **Blocked `fullPrefix[i] == P[i]`** for i=0..n.
- **`Arrays.parallelPrefix` `inclusive[i] == P[i+1]`**.
- **Input array unmodified** if the wrapper API promises immutability.
- **Range sum `P[r]−P[l]`** matches a direct sum over `[l,r)`.

### Key Test Cases

1. n=0, output `[0]`.
2. n=1, e.g. `[7]` → `[0,7]`.
3. n=2, 4, 8, 16 (exact powers of two).
4. n=3, 5, 6, 7, 9 (non-powers of two) — exercises padding.
5. All zeros.
6. All negatives.
7. Mixed signs.
8. `Integer.MIN_VALUE` and `Integer.MAX_VALUE`.
9. An extreme element at the very end.
10. Requested blocks greater than n.
11. Requested blocks equal to 1.
12. n smaller than available worker threads.
13. n not divisible by p.
14. Blocks of unequal lengths.
15. Same array tested across varying p values.
16. Empty, full-array, and single-element range queries.

Passing random tests alone does not prove thread safety; disjoint writes, read-only input between barriers, and phase ordering must be proved independently.

## 26. Specific Invariants of Hillis–Steele and Blelloch

**Hillis–Steele** after phase with offset 2^d:

Each `X[i]` equals the sum of at most **2^{d+1} consecutive elements ending at i**. Once coverage ≥n, it equals the inclusive prefix.

**Blelloch upsweep**:

After the level with `groupSize` g, each group representative holds the sum of its **g corresponding elements**. Groups at the same level do not overlap.

**Blelloch downsweep**:

Before processing a group, its root holds the sum of **all elements strictly preceding the group**. The left child receives that prefix unchanged; the right child receives that prefix plus the left sub-segment's sum.

**Blocked**:

- Local scan is exact within each block.
- `Offset[b]` equals the sum of all blocks before b.
- After fix-up, every position holds the sum of all elements up to or before it.

Writing down these invariants separates arithmetic bugs from scheduling bugs when implementing parallel scan outside Java.

## 27. Fair Performance Evaluation

To compare `sequentialPrefix` against parallel variants:

1. Use **identical data** across all algorithms.
2. Separate **allocation, input copying, and padding** if benchmarking just the kernel; or include them consistently when benchmarking end-to-end APIs.
3. Run JVM warm-up before measuring; consider a benchmarking framework such as JMH for serious Java work.
4. Measure multiple iterations and report distributions instead of a single number.
5. Avoid benchmarking while other heavy processes occupy CPU cores.
6. Test n from very small to very large, including non-powers of two.
7. Record core counts, CPU load, heap/GC activity, and memory bandwidth.
8. Avoid running competing benchmarks concurrently on the same machine.
9. Verify correctness against the oracle **before** optimizing.
10. Distinguish theoretical **work/span** from measured throughput.

### What Can Happen?

For n=100, a sequential `for` loop typically beats every parallel variant due to overhead.

For large n, blocked scan often benefits from good cache locality and avoids allocating fresh arrays per phase.

Blelloch is work-efficient in operation count, yet firing a parallel stream per level can incur scheduling overhead; optimized implementations use chunk-level parallelism and alternative offset distribution.

### Do Not Equate Speed with Thread Count

Adding threads cannot accelerate additions once the workload is memory-bandwidth-bound. Speedup can saturate well before using all cores.

## 28. Common Parallel Programming Mistakes

1. **Turning a sequential prefix `for` loop directly into a parallel `forEach`**, creating a dependency race.
2. **Updating Hillis–Steele in-place within the same phase** without reading from a frozen `old` snapshot.
3. **Failing to wait for all workers in a phase**, letting the next level read incomplete data.
4. **Letting two Blelloch groups write to the same location**, breaking disjointness.
5. **Confusing inclusive with exclusive**, shifting every index by one.
6. **Forgetting identity=0 for addition**, corrupting totals via padding.
7. **Padding with arbitrary values instead of the identity**, corrupting the root total.
8. **Failing to handle n=0**, indexing `tree[-1]` or taking `log₂0`.
9. **Failing to handle n=1**, executing downsweep incorrectly.
10. **Trimming padding while forgetting `P[n]`**, dropping the total of the input.
11. **Using `int` instead of `long`**, allowing sums to overflow.
12. **Assuming `long` never overflows for arbitrary `long[]` inputs**, which is false.
13. **Using a non-associative operator**, causing results to vary with tree shape.
14. **Using `double` and expecting bitwise equality with sequential sums**, ignoring rounding.
15. **Confusing work with span**, claiming Blelloch does O(log n) total additions.
16. **Calling Hillis–Steele O(n) work**, when it is O(n log n).
17. **Claiming blocked scan with sequential offsets has O(log p) span**, when it has an O(p) stage.
18. **Choosing p=n with a sequential offset scan**, creating an O(n) bottleneck.
19. **Assuming every parallel stream runs simultaneously on n cores**, which is false.
20. **Benchmarking tiny arrays and concluding parallel scan is useless at all sizes.**
21. **Benchmarking huge arrays while ignoring GC/padding costs**, producing unfair comparisons.
22. **Keeping an external reference and mutating the input during a scan**, causing data races.
23. **Overwriting input via `Arrays.parallelPrefix` when callers expect immutability**, breaking the API contract.
24. **Combining segments right-to-left with a non-commutative operator**, breaking semantics.
25. **Scanning blocks locally without adding offsets**, leaving only local prefixes.
26. **Adding offsets into `P[0]` as well**, making the start non-zero.
27. **Computing block start/end via `int` multiplication that overflows**, instead of widening to `long`.
28. **Assuming n is divisible by p**, dropping the tail or indexing out of bounds.
29. **Treating an inclusive local prefix as exclusive**, shifting indices by one.
30. **Confusing block b's offset with `blockSum[b]` itself**, instead of summing preceding blocks.
31. **Ignoring numerical stability in floating-point scans**, risking catastrophic cancellation when subtracting close prefixes.
32. **Failing to test non-power-of-two n**, missing padding bugs.
33. **Failing to test `int` extremes**, missing sign/overflow bugs.
34. **Confusing parallel scan with parallel reduction** (reduction returns one value; scan returns all prefixes).
35. **Assuming static prefix range queries remain valid after input updates**, when the prefix is a stale snapshot.
36. **Applying GPU work/span performance directly to Java CPUs**, ignoring memory layout, barriers, and overhead.
37. **Assuming every monoid supports element removal via subtraction**, when monoids need not have inverses.
38. **Using exclusive scan for stream compaction without computing total kept count**, losing output size.
39. **Using segmented scan without resetting at head flags**, bleeding sums across groups.
40. **Optimizing for speed before verifying invariants**, yielding fast but intermittently wrong code.
41. **Timing console `stdout` printing as scan runtime**, skewing results with console I/O.
42. **Failing to separate CPU complexity from RAM bandwidth limits**, misinterpreting speedup.

## 29. Practice Exercises with Answers

**Exercise 1.** Given `a=[3,−2,5,7,0,−4]`, what is the inclusive scan?  
**Answer:** `[3,1,6,13,13,9]`.

**Exercise 2.** What is the exclusive scan of that sequence?  
**Answer:** `[0,3,1,6,13,13]`.

**Exercise 3.** What is the full prefix array P of length n+1?  
**Answer:** `[0,3,1,6,13,13,9]`.

**Exercise 4.** Sum of `[1,5)`?  
**Answer:** `P[5]−P[1]=13−3=10`.

**Exercise 5.** Why not simply parallelize `P[i+1]=P[i]+a[i]`?  
**Answer:** Iteration i+1 depends on the value written by iteration i, causing data races under concurrent execution.

**Exercise 6.** Which offsets does Hillis–Steele use for n=6?  
**Answer:** 1, 2, 4.

**Exercise 7.** What are the work and ideal span of Hillis–Steele?  
**Answer:** Work O(n log n), span O(log n).

**Exercise 8.** For n=8, how many additions does Hillis–Steele perform across its offsets?  
**Answer:** `7+6+4=17`, excluding copies.

**Exercise 9.** What are Blelloch's two phases?  
**Answer:** Upsweep (reduce) and downsweep (distribute exclusive prefixes).

**Exercise 10.** What are Blelloch's work and ideal span?  
**Answer:** Work O(n), span O(log n).

**Exercise 11.** When upsweep finishes, what does the root hold?  
**Answer:** The sum of all elements after padding with identity.

**Exercise 12.** Why set `root=0` before downsweep?  
**Answer:** The prefix preceding the entire sequence is the empty sum, 0.

**Exercise 13.** Why does padding n=6 to 8 with 0 not change sums?  
**Answer:** 0 is the additive identity.

**Exercise 14.** For n=0, what should the full prefix array be?  
**Answer:** `[0]`.

**Exercise 15.** For n=1, `a=[7]`, what is the full prefix array?  
**Answer:** `[0,7]`.

**Exercise 16.** What are the steps of blocked scan?  
**Answer:** Local scans, scan block totals to get offsets, and fix-up each block.

**Exercise 17.** With p blocks and sequential offset scan, what is the ideal critical time?  
**Answer:** O(n/p+p) when p workers handle roughly balanced blocks.

**Exercise 18.** If scanning block totals is also parallelized work-efficiently, what ideal critical time is possible?  
**Answer:** O(n/p+log p), given appropriate resources and scheduling.

**Exercise 19.** Does `Arrays.parallelPrefix` return inclusive or exclusive results?  
**Answer:** Inclusive.

**Exercise 20.** Does Java `Long::sum` require commutativity for scan correctness?  
**Answer:** A sum monoid does not need commutativity for scan in general, only associativity and identity; integer addition also happens to be commutative.

**Exercise 21.** Can string concatenation be scanned?  
**Answer:** Yes, because it is associative with empty-string identity, provided order is preserved.

**Exercise 22.** Must a floating-point scan match sequential addition bit-for-bit?  
**Answer:** No, due to parenthesization and rounding differences.

**Exercise 23.** Stream compaction of `[4,−1,0,7,−3,2]` keeping positives produces what?  
**Answer:** `[4,7,2]`.

**Exercise 24.** What is the exclusive scan of flags `[1,0,0,1,0,1]`?  
**Answer:** `[0,1,1,1,2,2]`.

**Exercise 25.** In stable binary radix partitioning, where does `oneBefore(i)` come from?  
**Answer:** Exclusive scan of the bit flags.

**Exercise 26.** Segmented inclusive scan of `[3,−2,5 | 7,0 | −4]`?  
**Answer:** `[3,1,6 | 7,7 | −4]`.

**Exercise 27.** Why might parallel scan not beat sequential for n=100?  
**Answer:** Scheduling, barrier, and allocation overhead can exceed the addition work.

**Exercise 28.** If input contains repeated `Integer.MAX_VALUE`, which type should prefix use?  
**Answer:** `long`, assuming the total stays within `long` bounds.

**Exercise 29.** Does parallel scan automatically solve point updates for static prefixes?  
**Answer:** No; it requires rebuilding or using a dynamic data structure.

**Exercise 30.** For range query `[l,r)`, what is the sum formula after scanning?  
**Answer:** `P[r]−P[l]`.

## 30. Implementation Checklist and Conclusion

Before deploying parallel scan in Java or another parallel environment:

1. **Specify inclusive vs. exclusive** without index ambiguity.
2. **Define an associative operator** and its identity element.
3. **Preserve left-to-right order** when the operator is non-commutative.
4. **Choose a sufficiently wide numeric type**, distinguishing exact integers from rounded floating point.
5. **State work and span separately**; never call O(log n) span "O(log n) total work."
6. **Hillis–Steele must read the previous phase's snapshot**, never mutating in-place without barriers.
7. **Blelloch must perform upsweep properly, set root=identity, and perform downsweep properly.**
8. **Pad with identity**, and strip padded leaves from the final output.
9. **Handle n=0, n=1, and non-power-of-two n.**
10. **Partition into non-overlapping groups at every level** to prevent races.
11. **Await completion of level k before starting level k+1.**
12. **In blocked scan, compute offsets as the exclusive scan of block totals**, not the current block's total.
13. **Report O(n/p+p) span if offsets are sequential**, not O(n/p+log p).
14. **Avoid choosing p far larger than n or worker capacity**, preventing excess overhead.
15. **Copy input before calling `Arrays.parallelPrefix` when immutability is required.**
16. **Verify against a sequential oracle across diverse sizes**, especially boundary cases.
17. **Compare `sum(l,r)` against direct summation**, not merely two scan implementations against each other.
18. **Test stream compaction and segmented scan with head flags** if used.
19. **Measure real throughput and latency** rather than inferring speedup from core count alone.
20. **Monitor memory bandwidth, GC, and task synchronization.**
21. **Avoid concurrent reads/writes on data acting as the input snapshot.**
22. **Prefer battle-tested library APIs in production when appropriate**, using educational code to understand internals.
23. **Re-evaluate memory layout and tiling when porting from CPU to GPU** rather than transferring costs blindly.
24. **Confirm data versioning under concurrent updates**, since scan yields prefixes of a snapshot.

**Conclusion:** parallel scan is a quintessential example of **restructuring dependencies** to turn an apparently sequential prefix computation into distributable work. Hillis–Steele is simple with O(log n) phases at the price of O(n log n) work; Blelloch uses upsweep/downsweep to achieve **O(n) work and O(log n) span** in the ideal parallel model. Blocked scan and `Arrays.parallelPrefix` bridge the theory to real Java CPUs. Understanding work/span, barriers, inclusive vs. exclusive indexing, and operator properties is essential for safely using scans in queries, data pipelines, stream compaction, and radix sort.
