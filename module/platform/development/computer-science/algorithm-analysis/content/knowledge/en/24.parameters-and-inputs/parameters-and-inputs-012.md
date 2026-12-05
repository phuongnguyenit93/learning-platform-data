# Amortizing preprocessing cost across multiple queries

Many systems do not answer just a single query on a dataset. They receive a relatively stable dataset, perform one initial preparation step, and then answer very many queries on that same data. In this setting, evaluating each query in isolation misses an important part of the cost: preprocessing is performed once, yet its benefit is shared across many uses.

For example, we can sort an array once and use binary search for thousands of queries; build an index for a data table and look up many keys; compute a prefix-sum array to answer range-sum queries; or run BFS from a fixed source to answer many questions about distances from that source.

If the data has size \(n\), there are \(q\) queries, preprocessing cost is \(P(n)\), and the cost of answering the \(i\)-th query is \(Q_i(n)\), total cost has the form:

\[
\boxed{
T_{\mathrm{total}}(n,q)
=
P(n)+\sum_{i=1}^{q}Q_i(n).
}
\]

If all queries have the same bound \(Q(n)\), we write:

\[
T_{\mathrm{total}}(n,q)=P(n)+qQ(n).
\]

The average cost per query, when \(q>0\), is:

\[
\boxed{
T_{\mathrm{per\ query}}(n,q)
=
\frac{P(n)}{q}+Q(n).
}
\]

As the number of queries grows, the preprocessing share allocated to each query shrinks. However, preprocessing does not disappear: it still must be paid once, and may not be worthwhile if there are few queries or the data changes continuously.

This lesson belongs to the course **Computer Science Algorithm Analysis**, which studies the correctness, time, and memory of algorithms by input size, query count, cost model, and usage scale. We will model shared cost, determine break-even points, compare multiple query-answering strategies, and then examine the effects of data updates, memory, I/O, and empirical measurement.

After this lesson, you can:

- Separate one-time preprocessing cost from per-query answering cost.
- Express total time in terms of data size \(n\) and query count \(q\).
- Compute the average amortized cost per query.
- Determine the break-even condition between preprocessing and direct processing.
- Compare sequential scanning with sorting, binary search, and hash indexing.
- Use prefix sums to answer multiple range-sum queries.
- Recognize when preprocessing can be reused and when updates invalidate it.
- Account for rebuild costs, memory, and I/O accesses.
- Distinguish average cost over an entire query batch from single-query latency.
- Design measurements separating the preparation phase from the query-serving phase.

## 1. Data and multi-query model

Suppose a system receives a dataset \(D\) of size \(n\). After data is loaded, the system receives \(q\) queries:

\[
R_1,R_2,\ldots,R_q.
\]

Each query requests a result computed from \(D\). We have two general organizations:

- Direct processing: solve each query directly on the original data.
- Preprocessing: build an auxiliary structure or result from \(D\), then use it to answer queries.

### Cost of the direct-processing approach

Let \(B_i(n)\) be the cost of directly solving the \(i\)-th query. Total cost is:

\[
T_{\mathrm{direct}}(n,q)
=
\sum_{i=1}^{q}B_i(n).
\]

If every query has bound \(B(n)\):

\[
T_{\mathrm{direct}}(n,q)=O(qB(n)).
\]

For example, if each query must scan the entire \(n\)-element array, a batch of \(q\) queries requires \(O(qn)\) time.

### Cost of the preprocessing approach

Let \(P(n)\) be the cost of building the auxiliary structure. Afterward, the \(i\)-th query costs \(Q_i(n)\):

\[
T_{\mathrm{preprocessed}}(n,q)
=
P(n)+\sum_{i=1}^{q}Q_i(n).
\]

If every query has bound \(Q(n)\):

\[
T_{\mathrm{preprocessed}}(n,q)
=
O(P(n)+qQ(n)).
\]

The key point is that \(P(n)\) appears once in the sum, whereas \(Q(n)\) is multiplied by the number of queries.

### Why keep n and q separate?

\(n\) describes the amount of data to prepare. \(q\) describes how many times the prepared structure is used. Two systems with the same \(n\) yet different query counts may need different strategies.

- When \(q\) is very small, direct scanning can be cheaper.
- When \(q\) is large, investing in an index can reduce total cost.
- When data changes frequently, preprocessing may have to be rebuilt many times.

An analysis writing only \(O(n\log n)\) for the sorting step or \(O(\log n)\) for one query does not yet fully describe the cost of the entire system.

## 2. Total cost and amortized cost per query

Suppose preprocessing costs \(P(n)\), each post-preprocessing query costs \(Q(n)\), and there are \(q>0\) queries.

Total cost:

\[
T(n,q)=P(n)+qQ(n).
\]

Dividing by \(q\), the average amortized cost per query is:

\[
\bar T(n,q)
=
\frac{P(n)+qQ(n)}q
=
\frac{P(n)}q+Q(n).
\]

This quantity is useful when evaluating a batch of queries. It does not mean each individual query actually takes \(P(n)/q+Q(n)\) time. In deployment, preprocessing occurs first; each subsequent query pays only \(Q(n)\), while the system pays the one-time initialization cost.

### Simple example

A structure takes \(P(n)=1000\) work units to build. Each subsequent query takes \(Q(n)=2\) units.

| Query count \(q\) | Total cost \(1000+2q\) | Amortized cost per query |
|---:|---:|---:|
| 1 | 1002 | 1002 |
| 10 | 1020 | 102 |
| 100 | 1200 | 12 |
| 1000 | 3000 | 3 |
| 10000 | 21000 | 2.1 |

As \(q\) grows, the preprocessing share allocated per query approaches \(0\), while the query cost \(2\) remains.

### Do not omit initialization cost when q is small

If reporting only \(Q(n)=2\), one may create the impression that the system answers queries very cheaply even for a single query. In the example above, the first query comes with a build cost of \(1000\). Therefore, report both initialization cost and post-initialization serving cost.

## 3. Break-even point between two strategies

Suppose:

- Direct processing costs \(B(n)\) per query.
- Preprocessing costs \(P(n)\).
- Each post-preprocessing query costs \(Q(n)\).
- \(Q(n)<B(n)\).

The two total costs are approximately:

\[
T_{\mathrm{direct}}=qB(n)
\]

and:

\[
T_{\mathrm{preprocessed}}=P(n)+qQ(n).
\]

Preprocessing pays off in total time when:

\[
P(n)+qQ(n)<qB(n).
\]

Rearranging:

\[
P(n)<q(B(n)-Q(n)).
\]

If \(B(n)>Q(n)\), the break-even condition is:

\[
\boxed{
q>\frac{P(n)}{B(n)-Q(n)}.
}
\]

This is an approximate threshold based on cost bounds. In practice, constants, memory, I/O, and query distributions can shift the threshold.

### Case with no break-even point

If \(Q(n)\geq B(n)\), preprocessing both incurs initialization cost and fails to make each query cheaper. In that case, the preprocessing strategy has no time advantage under this model, unless it provides another requirement such as stable latency, reduced I/O load, or support for additional query types.

### Break-even in asymptotic order

If actual costs have corresponding orders:

\[
P(n)=\Theta(n\log n),\quad
B(n)=\Theta(n),\quad
Q(n)=\Theta(\log n),
\]

then the break-even point has scale:

\[
q\approx
\frac{n\log n}{n-\log n}
=
\Theta(\log n)
\]

when \(n\) is sufficiently large, provided hidden constants do not reverse the comparison order in the region under study. Thus, the break-even query count has order \(\Theta(\log n)\); the exact threshold still depends on practical constants of sorting, scanning, and binary search.

Asymptotic notation does not give exact constants. To determine the empirical break-even threshold, measure the implementations on representative data.

## 4. Example: sort once, search many times

Given an array \(A\) of \(n\) elements and asked to answer \(q\) queries: does a value \(x\) appear in the array?

### Strategy 1: linear scan each time

For each query, scan elements until \(x\) is found or the array ends.

- Preprocessing: \(O(1)\).
- Per query: \(O(n)\) in the worst case.
- Total: \(O(qn)\).

If queries frequently find elements early, average practical time may be lower, yet the worst-case bound remains linear.

### Strategy 2: sort once then binary search

We make a copy if the original array order must be preserved, then sort the copy:

\[
P(n)=O(n\log n).
\]

Afterward, each query uses binary search:

\[
Q(n)=O(\log n).
\]

Total cost:

\[
\boxed{
T(n,q)=O(n\log n+q\log n).
}
\]

Compared to worst-case linear scan, the break-even point is roughly the solution to:

\[
n\log n+q\log n<qn.
\]

For large \(n\), the number of queries needed to offset sorting cost is on the order of \(\log n\).

### Illustrative example

Suppose \(n=1\,000\,000\). Sorting the array incurs a noticeable cost, yet afterward each query needs only a few dozen binary-search comparisons. If there is only one query, linear scanning can be simpler and cheaper. If there are thousands or millions of queries, sorting once usually wins.

### Correctness conditions

Sorting does not lose elements. Binary search answers correctly if the array is sorted in the same order that the query comparison uses.

If the array contains duplicate elements, existence queries remain correct. If all original positions of a value must be returned, store a mapping from sorted values back to original indices or design an appropriate index.

## 5. Example: building a hash index

Suppose data consists of \(n\) records, each with a key. We need to look up records by key across many queries.

### Without an index

Each query scans records sequentially:

\[
B(n)=O(n)
\]

in the worst case.

For \(q\) queries:

\[
T_{\mathrm{direct}}=O(qn).
\]

### With a hash index

We build a hash table mapping keys to records:

- Index construction: \(P(n)=O(n)\) expected under appropriate hashing and collision-handling assumptions.
- Lookup: \(Q(n)=O(1)\) expected.
- Total: \(O(n+q)\) expected.

This is an expected-time analysis, not a worst-case guarantee for every hash function and every dataset. If keys are distributed unfavorably or the hash function is poor, collisions can slow queries down.

### Memory cost

A hash index needs \(O(n)\) auxiliary memory to store keys, references, or records. If original data already occupies nearly the memory limit, this cost can make the strategy infeasible.

### When is a hash index suitable?

- Queries are primarily exact key lookups.
- Data changes infrequently or updates can maintain the index.
- Sufficient memory exists for the auxiliary structure.
- Expected lookup-time analysis is acceptable.

If range, prefix, or order queries are needed, a balanced tree index or sorted array may be more suitable.

## 6. Example: prefix sums for range-sum queries

Given a numeric array:

\[
A[1],A[2],\ldots,A[n].
\]

We need to answer many queries: compute the sum of elements from position \(l\) to \(r\).

### Direct scan

Each query computes:

\[
A[l]+A[l+1]+\cdots+A[r].
\]

Cost is \(O(r-l+1)\), at most \(O(n)\). For \(q\) queries, total worst-case time is \(O(qn)\).

### Prefix-sum preprocessing

Define:

\[
P[0]=0,
\qquad
P[i]=P[i-1]+A[i].
\]

We compute the entire array \(P\) in one pass:

\[
P(n)=O(n).
\]

Afterward:

\[
\boxed{
\operatorname{sum}(l,r)=P[r]-P[l-1].
}
\]

Each query needs only one subtraction:

\[
Q(n)=O(1).
\]

Total cost:

\[
\boxed{
T(n,q)=O(n+q).
}
\]

### Pseudocode

~~~text
BUILD-PREFIX-SUM(A):
    P[0] = 0
    for i = 1 to n:
        P[i] = P[i - 1] + A[i]
    return P

RANGE-SUM(P, l, r):
    require 1 <= l <= r <= n
    return P[r] - P[l - 1]
~~~

### Formula proof

By definition:

\[
P[r]=\sum_{i=1}^{r}A[i],
\qquad
P[l-1]=\sum_{i=1}^{l-1}A[i].
\]

Taking the difference cancels all elements before \(l\):

\[
P[r]-P[l-1]
=
\sum_{i=l}^{r}A[i].
\]

### Things to note

- Use a sufficiently wide numeric type to avoid overflow when sums are large.
- If the array changes, prefix sums after the updated position may need fixing.
- If there are only a few short queries, direct scanning may do less work.
- If interleaved sum queries and point updates are needed, a Fenwick tree or segment tree may be more suitable.

## 7. Example: single BFS for multiple queries from the same source

Given a graph \(G=(V,E)\) and a source \(s\). We need to answer many questions about unweighted shortest-path distances from \(s\) to target vertices \(t_1,\ldots,t_q\).

### Running separate BFS per query

Each BFS run takes time:

\[
O(|V|+|E|).
\]

If rerun for each target, total time is:

\[
O(q(|V|+|E|)).
\]

### Preprocessing distances once

Run BFS from source \(s\), storing the array \(dist[v]\):

- Preprocessing: \(O(|V|+|E|)\).
- Per query: look up \(dist[t_i]\) in \(O(1)\).
- Total: \(O(|V|+|E|+q)\).

Pseudocode:

~~~text
PREPROCESS-SOURCE-DISTANCES(G, s):
    for each vertex v:
        dist[v] = INFINITY

    dist[s] = 0
    queue.push(s)

    while queue is not empty:
        u = queue.pop()
        for each neighbor v of u:
            if dist[v] == INFINITY:
                dist[v] = dist[u] + 1
                queue.push(v)

    return dist

QUERY-DISTANCE(dist, t):
    return dist[t]
~~~

### Scope of reuse

A single BFS quickly answers queries sharing the same source \(s\). If queries change sources continuously, one distance array is not enough. One can:

- Run BFS for each distinct source.
- Cache results for frequently queried sources.
- Use an all-pairs algorithm if vertex count is small enough and query count is very large.
- Choose a structure fitting the graph type and query requirements.

Preprocessing helps only when it serves the exact query family prepared for.

## 8. Some forms of shared preprocessing

| Structure or preparation | Typical preprocessing cost | Typical query cost | Query type |
|---|---:|---:|---|
| Sorted array | \(O(n\log n)\) | \(O(\log n)\) | Search, lower bound, upper bound |
| Hash table | \(O(n)\) expected | \(O(1)\) expected | Exact key lookup |
| Prefix sums | \(O(n)\) | \(O(1)\) | Static range sum |
| Sparse table | \(O(n\log n)\) | \(O(1)\) for suitable idempotent ops | Static range min/max |
| Single-source BFS | \(O(V+E)\) | \(O(1)\) | Distance from fixed source |
| All-pairs distances via Floyd–Warshall | \(O(V^3)\) | \(O(1)\) | Distance between any two vertices |

Bounds in the table depend on the model and problem conditions. For example, a sparse table supports static range min/max queries in \(O(1)\) thanks to the idempotent property of min/max; the same formula cannot be used for every associative operation.

### Choosing structures by query pattern

Do not build a complex structure merely because it has fast queries. First know:

- Are queries exact lookup, range search, range sum, or path queries?
- Does the data change?
- How many queries are there?
- Can the auxiliary structure fit in memory?
- Is worst-case latency required or is expected time acceptable?

An index that is very fast for exact queries may not support prefix queries well. A structure answering range queries quickly may require expensive updates.

## 9. Static data and updated data

The shared-preprocessing cost model usually assumes data stays stable over a query batch. If data changes, the auxiliary structure can become stale.

### Static data

Data is loaded, preprocessed once, and then read-only. This is the most favorable case:

\[
T=P(n)+qQ(n).
\]

Examples: analytical datasets, end-of-day product catalogs, fixed graphs, or read-only arrays.

### Batch-updated data

If data changes after each batch, we can rebuild the index once per new batch. With \(b\) batches, each batch having \(q_j\) queries and data size \(n_j\):

\[
T_{\mathrm{total}}
=
\sum_{j=1}^{b}
\left(P(n_j)+q_jQ(n_j)\right).
\]

A single preprocessing cost must not be divided across all queries if the structure must be rebuilt multiple times.

### Continuously updated data

If each update modifies the data, there are three approaches:

1. Update the auxiliary structure directly.
2. Log changes and reconcile during queries.
3. Rebuild the structure periodically or when the change count reaches a threshold.

Let \(U(n)\) be the cost of updating the structure. With \(u\) updates and \(q\) queries, a simple model is:

\[
T(n,u,q)
=
P(n)+uU(n)+qQ(n).
\]

If the structure does not support updates, \(U(n)\) can approach the rebuild cost \(P(n)\). That cost must then be included in the total.

### Prefix sum example

After changing \(A[j]\) by \(\Delta\), every prefix sum \(P[i]\) with \(i\geq j\) changes. Direct updating can take \(O(n)\). A Fenwick tree supports point updates and prefix-sum queries in \(O(\log n)\), at the trade-off that range-sum queries also take \(O(\log n)\) instead of \(O(1)\).

The good choice depends on the ratio between queries and updates.

## 10. Multiple query types sharing one preparation

One structure can support multiple query types. Then preprocessing cost is shared across types, while each type has its own query cost.

Suppose there are \(r\) query types. Type \(j\) appears \(q_j\) times and costs \(Q_j(n)\) after preprocessing. Total cost:

\[
\boxed{
T(n,q_1,\ldots,q_r)
=
P(n)+\sum_{j=1}^{r}q_jQ_j(n).
}
\]

For example, a sorted array can support:

- Checking whether a value exists.
- Finding the first position not smaller than \(x\).
- Counting elements in a value range \([a,b]\).
- Returning the smallest element greater than or equal to a threshold.

Queries can share the built ordering. However, some requests such as returning all matching records incur cost at least proportional to output size.

### Output cost

If a query must return \(r_i\) elements, merely writing those elements already requires:

\[
\Omega(r_i)
\]

time in the sequential output model. Thus, an enumeration query cannot always be described as \(O(1)\), even if the starting position is found in \(O(\log n)\).

Separate:

\[
Q_i(n)=Q_{\mathrm{locate}}(n)+O(r_i).
\]

## 11. Memory cost of shared structures

Preprocessing usually creates auxiliary data. Let \(S_P(n)\) be the memory of the built structure and \(S_Q(n)\) be temporary memory while answering queries.

Total memory can be described as:

\[
S_{\mathrm{total}}(n,q)
=
S_D(n)+S_P(n)+S_Q(n),
\]

where \(S_D(n)\) is memory storing the original data.

Query count \(q\) does not necessarily increase memory if queries are processed sequentially one at a time. Yet if the system processes multiple queries concurrently, temporary memory of active queries must be added.

### Examples

- Prefix sums: extra \(O(n)\) numbers.
- Sorted array: extra \(O(n)\) elements if a copy is needed.
- Hash table: extra \(O(n)\) index entries, potentially with a large memory factor.
- Single-source BFS: extra \(O(V)\) for distances and queue.
- Floyd–Warshall: stores an \(O(V^2)\) distance matrix.

A structure making queries faster may be unsuitable if it doubles or multiplies required memory severalfold.

### Memory and time can trade places

Some systems cache computed results to avoid recomputation. This reduces repeated-query time while increasing memory. State whether results are cached completely, cached with a bounded budget, or cached only partially.

## 12. I/O cost and caching

In large datasets, reading and writing costs can dominate runtime. Preprocessing may need to read all data once, perform external sorting, or write an index to disk.

Let:

- \(I_P(n)\): number of I/O blocks in preprocessing.
- \(I_Q(n)\): number of I/O blocks for one query.
- \(B\): number of records or bytes in one I/O block.

A general model can separate:

\[
T_{\mathrm{I/O}}
=
I_P(n)+qI_Q(n)
\]

if each quantity measures block transfers and queries have similar cost.

### Why can counting only RAM operations be misleading?

An index may need \(O(1)\) CPU operations yet have to read a random disk page. A sequential scan may read more records yet leverage prefetching and sequential access more effectively.

Therefore, in external-memory systems, measure separately:

- Number of block reads/writes.
- Index size.
- Sequentiality vs. randomness of accesses.
- Cache hit rate.
- Initial data-loading cost.

### Caches and shared cost

A first query can bring data into cache. Subsequent queries on the same data region can be faster. This is a form of shared benefit, yet should not be confused with guaranteed algorithmic preprocessing. Cache lines can be evicted, flushed, or contended by other processes.

When measuring, distinguish cold-cache and warm-cache states.

## 13. Partial preprocessing and lazy construction

It is not always necessary to build the entire structure upfront. If only a fraction of data is queried, lazy preprocessing can be used.

### Lazy construction

When a query first needs a part of the structure, the system builds that part and caches it. Subsequent queries reuse the result.

Let \(P_j\) be the cost of building part \(j\), and \(q_j\) be the number of queries using that part. Total cost:

\[
T=
\sum_j P_j+
\sum_i Q_i.
\]

Only parts actually requested incur construction cost.

### Example

A graph has many components or many potential query sources. Instead of running BFS from every vertex when loading data, the system can run BFS from a source when that source is queried for the first time, then save the distance array for later use.

This saves work if only a few sources are used. If nearly all sources are queried, lazy construction can end up costing nearly as much as full preprocessing, plus cache-management overhead.

### Cache limits

If memory suffices only to store results for some number of sources, the system may have to evict old results. When an evicted source is requested again, preprocessing cost recurs. Then the model must count the number of rebuilds, not just distinct sources.

## 14. Parallel preprocessing

Preprocessing can be split across multiple cores or machines, yet total work and completion time are not the same.

Let \(W_P(n)\) be total preprocessing work, and \(D_P(n)\) be span or critical path. On \(p\) processors, parallel time is typically lower-bounded by:

\[
T_P(n,p)\geq
\max\left(\frac{W_P(n)}p,D_P(n)\right).
\]

If parallel preprocessing lowers initialization time, the break-even point in wall-clock time can differ from the break-even point in total operation count.

However, account for:

- Data partitioning cost.
- Synchronization across threads.
- Inter-machine data transfer.
- Write contention on shared structures.
- Cost of merging partial results.

Do not simply divide \(P(n)\) by core count if the algorithm is not fully parallelizable.

## 15. Distinguishing shared cost from amortized analysis

Two concepts are related yet distinct.

### Shared preprocessing

A preparation phase runs before a query batch. That cost is allocated across many queries:

\[
\frac{P(n)}q+Q(n).
\]

The model usually assumes the structure is built once and then reused.

### Amortized analysis

Amortized analysis studies a sequence of operations on a data structure with changing state. One expensive operation can be offset by many cheap operations in the same sequence. Aggregate, accounting, and potential methods are commonly used.

For example, a dynamic array occasionally must copy all elements when resizing, yet the amortized average cost of an append operation remains \(O(1)\).

### Do not call every average cost amortized analysis

If we sort data once and answer many queries, this is shared-initialization cost analysis. It is not automatically amortized analysis of a data structure. If queries mutate the structure and operation costs depend on history, then amortized analysis may be appropriate.

## 16. Empirical measurement: reporting initialization and queries separately

To compare two strategies, do not measure only total time without recording query count. A useful report separates:

- Data loading time.
- Preprocessing time.
- Query serving time.
- Query count and query-type distribution.
- Peak memory and auxiliary structure size.
- Update or rebuild cost.
- Mean, median, and tail percentiles if latency matters.

### Experimenting with q

Hold data size \(n\) fixed, vary \(q\). For each value of \(q\), measure:

\[
T_{\mathrm{total}}(n,q)
\]

and:

\[
T_{\mathrm{per\ query}}(n,q)
=
\frac{T_{\mathrm{total}}(n,q)}q.
\]

If the preprocessing model holds, the initialization share per query decreases as \(q\) increases. However, if caches, updates, or concurrent load change, measured curves may not match the simple model.

### Measuring cold and warm queries

- Cold queries may pay page-fault or cache-warming costs.
- Warm queries can exploit data already in memory.
- A real query batch usually contains both states.

Measure the exact state the application will experience. Do not compare one method with a warm cache against another with a cold cache.

### Seeds and reproducibility

If test queries or data are randomly generated, record seeds, data size, key distribution, and query count. Use the exact same query set when comparing strategies to reduce noise from differing inputs.

### Do not measure only averages

A system can have good overall throughput while some queries are very slow. If service requirements care about latency, also report median, 95th/99th percentiles, and first-query latency after initialization.

## 17. Workflow for choosing a multi-query strategy

When designing a system, follow this sequence:

1. **Describe data:** determine size \(n\), encoding, and whether data is static.
2. **Describe queries:** identify query types and direct-processing costs \(B_i(n)\).
3. **Estimate counts:** estimate query counts \(q_i\) of each type per batch or data lifecycle.
4. **Propose preprocessing:** choose sorting, index, prefix sums, distance tables, or another structure.
5. **Compute build cost:** determine \(P(n)\), including copying, reading, and writing data.
6. **Compute query cost:** determine \(Q_i(n)\) and output costs.
7. **Compute total:** use \(P(n)+\sum_iq_iQ_i(n)\).
8. **Compare directly:** contrast against \(\sum_iq_iB_i(n)\).
9. **Find break-even:** determine the minimum query count to offset initialization cost.
10. **Compute memory:** sum original data, index, cache, and scratch space.
11. **Handle updates:** account for update or rebuild costs.
12. **Measure empirically:** test multiple \(n,q\) values and representative query distributions.

### Analysis presentation template

“The data has size \(n\). We build structure \(I\) in \(P(n)\) time. Each subsequent query is answered in \(Q(n)\), and there are \(q\) queries. Therefore:

\[
T(n,q)=P(n)+qQ(n).
\]

The direct strategy takes \(qB(n)\). Preprocessing pays off when:

\[
q>\frac{P(n)}{B(n)-Q(n)}
\]

provided \(B(n)>Q(n)\). Besides time, structure \(I\) uses \(S_I(n)\) memory and must be updated or rebuilt when data changes.”

## 18. Common pitfalls

**Reporting only query cost.** Preprocessing cost must be added if performed within the evaluated lifecycle.

**Multiplying preprocessing cost by q.** If the structure is built once, \(P(n)\) appears once, not \(qP(n)\).

**Dividing preprocessing cost by q and treating it as real per-query latency.** That is only batch-average amortized cost; the first query still waits for the structure to be built.

**Ignoring the break-even point.** A structure faster after initialization does not necessarily win if query count is too small.

**Assuming every query has the same cost.** Queries listing many results, cache-miss queries, or range queries can have different costs.

**Ignoring data updates.** Indexes or prefix sums can become stale. Maintenance or rebuild cost must be counted.

**Ignoring auxiliary memory.** A fast index may need \(O(n)\) or more extra memory.

**Omitting output cost.** Returning \(r\) records requires at least \(\Omega(r)\) output operations in a sequential model.

**Confusing expected time with worst-case bounds.** Hash table lookups typically have expected-time analysis; do not present it as a worst-case guarantee without proof.

**Evaluating I/O like RAM operations.** One random disk access can be much costlier than many CPU operations.

**Measuring caches inconsistently.** Comparing warm cache against cold cache yields misleading results.

**Calling shared cost amortized analysis.** One-time preprocessing for a query batch and a sequence of state-mutating operations are two different models.

## 19. Self-check exercises

### Exercise 1 — Total cost

Preprocessing takes \(P(n)\), each query takes \(Q(n)\), and there are \(q\) identical queries. Write total cost.

**Answer:**

\[
T(n,q)=P(n)+qQ(n).
\]

### Exercise 2 — Amortized cost

For \(q>0\), what is the average amortized cost per query?

**Answer:**

\[
\frac{P(n)}q+Q(n).
\]

### Exercise 3 — Break-even point

Direct processing takes \(B(n)\) per query, preprocessing takes \(P(n)\), and post-preprocessing each query takes \(Q(n)\). When does preprocessing pay off?

**Answer:** When \(B(n)>Q(n)\) and:

\[
q>\frac{P(n)}{B(n)-Q(n)}.
\]

### Exercise 4 — Prefix sums

Building prefix sums on an \(n\)-element array takes \(O(n)\), and each range-sum query takes \(O(1)\). What is total time for \(q\) queries?

**Answer:** \(O(n+q)\).

### Exercise 5 — Sort and search

Sorting an array takes \(O(n\log n)\), and each binary search takes \(O(\log n)\). Write total time for \(q\) queries.

**Answer:**

\[
O(n\log n+q\log n).
\]

### Exercise 6 — Hash table

Building a hash table takes \(O(n)\) expected time, and each lookup takes \(O(1)\) expected time. What is the total expected cost of \(q\) queries?

**Answer:** \(O(n+q)\) expected, under appropriate hashing assumptions.

### Exercise 7 — Shared BFS

One BFS from a fixed source takes \(O(V+E)\), and each distance query from that source takes \(O(1)\). There are \(q\) target queries. What is total time?

**Answer:** \(O(V+E+q)\).

### Exercise 8 — Updates

If every update forces rebuilding the index at cost \(P(n)\), and there are \(u\) updates and \(q\) queries, what is a simple total-cost model?

**Answer:** If every update requires a rebuild, cost has the form \(O((u+1)P(n)+qQ(n))\), besides the cost of receiving and applying updates.

### Exercise 9 — Output cost

A query finds a starting position in \(O(\log n)\) yet must output \(r\) records. What minimum extra time bound must be included?

**Answer:** \(O(\log n+r)\), with the result-outputting component being at least \(\Omega(r)\).

### Exercise 10 — Memory

A hash index uses \(O(n)\) auxiliary memory. Why can one not compare query times alone to decide whether to use it?

**Answer:** The system must also have enough memory for the index, original data, and scratch space; memory cost can make the option infeasible.

### Exercise 11 — Lazy preprocessing

A system builds BFS distances from a source only when that source is queried for the first time. If \(s\) distinct sources are used, total build cost is close to which expression?

**Answer:** \(O(s(V+E))\) if each source needs one BFS, plus query answering and cache management costs.

### Exercise 12 — Latency and amortized cost

A batch has \(q=1000\) queries, preprocessing takes 10 seconds, and each query takes 1 millisecond. What is the average amortized cost per query?

**Answer:** Preprocessing allocates \(10/1000=0.01\) seconds, or 10 ms per query. Adding 1 ms per query, the amortized average is 11 ms. Latency of a single post-initialization query remains around 1 ms under the model, while the batch pays 10 seconds for initialization.

## 20. Lesson completion criteria

You have mastered sharing preprocessing cost when you can:

- Write total cost \(P(n)+\sum_iQ_i(n)\).
- Distinguish one-time initialization cost from per-query cost.
- Compute average amortized cost per query.
- Find the break-even condition between direct processing and preprocessing.
- Analyze sorting once then searching many times.
- Analyze hash indexing and expected-time assumptions.
- Use prefix sums for multiple range-sum queries.
- Reuse single-source BFS for multiple target queries.
- Extend the model to multiple query types and output costs.
- Account for memory, I/O, and update effects.
- Distinguish shared preprocessing from amortized analysis.
- Design measurements separating initialization, query, and latency times.

When multiple queries share a dataset, preprocessing cost must be counted once per structure lifecycle, while query costs are summed over usage counts. Preprocessing pays off when per-query savings are large enough to offset initialization cost, while the auxiliary structure fits in memory and can be kept accurate when data changes. Always report batch total cost, post-initialization query cost, and the resources required to maintain the shared structure.
