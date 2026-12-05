# Time-space tradeoffs via preprocessing and storing auxiliary metadata

An algorithm can use additional memory to reduce processing time. Instead of rescanning the entire dataset for every query, we can preprocess the data once, store an index or summary table, and then answer queries faster. Conversely, if memory is limited, we can drop precomputed information and accept recomputing it when needed.

This is a **time–space tradeoff**. The right decision depends on data size, query count, update frequency, memory limits, and the cost of building and maintaining auxiliary metadata. A data structure taking an extra \(O(n)\) memory can be well worth it if it reduces thousands of \(O(n)\) scans down to \(O(1)\) or \(O(\log n)\) queries. However, if there is only one query or the data changes continuously, the preprocessing and update costs can exceed the time saved.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, where learners analyze correctness, time, and memory using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. The learning scope also combines lower bounds, computational hardness, parallel algorithms, I/O costs, and empirical measurement to evaluate solutions by input scale. This lesson focuses on modeling preprocessing costs, auxiliary metadata, and their use across multiple queries.

## 1. Modeling time and space

When evaluating an approach with preprocessing, one should not look only at the time of a single query. Separate the process into components:

- \(n\): input data size.
- \(q\): number of queries performed on that data.
- \(P(n)\): preprocessing time.
- \(Q(n)\): time to answer one query after preprocessing.
- \(U(n)\): time to update auxiliary metadata when data changes.
- \(S_{\mathrm{aux}}(n)\): auxiliary memory needed to store precomputed information.

If the data is static and there are \(q\) queries, total time has the form:

\[
T(n,q)=P(n)+qQ(n).
\]

Without preprocessing, if each query scans the data directly at cost \(L(n)\), total time is:

\[
T_{\mathrm{scan}}(n,q)=qL(n).
\]

The preprocessing approach is advantageous in time when:

\[
P(n)+qQ(n)<qL(n).
\]

If \(L(n)>Q(n)\), this can be rearranged into:

\[
q>\frac{P(n)}{L(n)-Q(n)}.
\]

The right-hand side is the break-even query threshold under the chosen model. The actual number of queries must be large enough to offset the preparation cost. This formula is meaningful only when the cost functions are measured in the same unit and assumptions about data and queries remain consistent.

### 1.1. Memory analysis

Memory should be divided into components:

\[
S_{\mathrm{total}}
=S_{\mathrm{input}}+S_{\mathrm{aux}}+S_{\mathrm{output}}+S_{\mathrm{runtime}}.
\]

Where:

- \(S_{\mathrm{input}}\): input data being stored.
- \(S_{\mathrm{aux}}\): tables, indexes, caches, and auxiliary structures.
- \(S_{\mathrm{output}}\): results that must be retained.
- \(S_{\mathrm{runtime}}\): call stack, temporary objects, allocator, and runtime overhead.

In algorithm analysis, \(O(n)\) auxiliary memory usually excludes the already-present input storage, though the convention should be stated clearly. If an algorithm creates a copy of the entire dataset, that copy counts as auxiliary memory even though the original data already exists.

Beyond total memory, pay attention to **peak memory**: the largest amount of memory used simultaneously during execution. An algorithm may require a large temporary region while building an index and free it afterward; final usage does not reflect peak memory.

## 2. Direct scan or preprocessing?

Consider a problem with \(n\) records and multiple queries asking whether a key appears.

**Approach 1 — Direct scan.** For each query, traverse from start to finish until the key is found or data ends. Worst-case time per query is \(O(n)\), auxiliary memory is \(O(1)\).

**Approach 2 — Building an index.** Traverse the data once and build a hash table mapping keys to positions or position lists. Building the index takes \(O(n)\) expected time and \(O(n)\) memory. Afterward, membership queries take \(O(1)\) expected time, under appropriate assumptions about the hash function and key distribution.

| Component | Direct scan | Hash index |
|---|---|---|
| Preprocessing | \(O(1)\) | \(O(n)\) expected |
| One query | \(O(n)\) | \(O(1)\) expected |
| \(q\) queries | \(O(qn)\) | \(O(n+q)\) expected |
| Auxiliary memory | \(O(1)\) | \(O(n)\) |

If there is only one query, a direct scan can be simple and fast enough. If there are many queries on the same data, an index can reduce total time substantially.

### 2.1. Break-even threshold example

Suppose a simple model gives scan cost \(L(n)=n\), index construction costs \(P(n)=4n\), and each query through the index costs \(Q(n)=3\) units.

Direct scan costs:

\[
T_{\mathrm{scan}}=qn.
\]

Using the index costs:

\[
T_{\mathrm{index}}=4n+3q.
\]

The index pays off when:

\[
4n+3q<qn
\]

or:

\[
q>\frac{4n}{n-3}
\qquad(n>3).
\]

For large \(n\), this threshold approaches 4 queries. This is merely an illustrative model showing the roles of preprocessing cost and query cost; actual constants must be measured on the target environment.

## 3. Prefix sum table: turning O(n) per query into O(1)

A classic example of a time–space tradeoff is the **prefix sums** array.

Given an array \(A[0\ldots n-1]\). Define:

\[
P[0]=0,
\qquad
P[i+1]=P[i]+A[i].
\]

Then the sum of the half-open range \([l,r)\) is:

\[
\sum_{i=l}^{r-1}A[i]=P[r]-P[l].
\]

### 3.1. Building the prefix table

~~~text
P = array of length n + 1
P[0] = 0

for i = 0 to n - 1:
    P[i + 1] = P[i] + A[i]
~~~

Each element is read and added exactly once. Preprocessing time is \(O(n)\), auxiliary memory is \(O(n)\).

### 3.2. Answering queries

~~~text
RANGE-SUM(P, left, right):
    # Sum A[left .. right - 1]
    return P[right] - P[left]
~~~

After building the table, each query needs only one subtraction, i.e., \(O(1)\) time.

If there are \(q\) queries, total time is:

\[
O(n+q),
\]

instead of \(O(qn)\) if each query rescanned the range or the entire array.

### 3.3. Example

Given:

\[
A=[3,1,4,2,5].
\]

The prefix table is:

\[
P=[0,3,4,8,10,15].
\]

The sum over indices 1 to 3, i.e., \(A[1]+A[2]+A[3]\), is computed by:

\[
P[4]-P[1]=10-3=7.
\]

There is no need to re-add the three elements for every query.

### 3.4. Proof of the formula

By definition:

\[
P[r]=A[0]+\cdots+A[r-1]
\]

and:

\[
P[l]=A[0]+\cdots+A[l-1].
\]

Taking \(P[r]-P[l]\), elements with indices smaller than \(l\) cancel out, leaving only:

\[
A[l]+A[l+1]+\cdots+A[r-1].
\]

Thus, the formula returns the exact sum of the range \([l,r)\).

### 3.5. Limitations when data changes

If \(A[k]\) changes, every value \(P[i]\) with \(i>k\) changes. Updating the prefix table directly can take \(O(n)\) in the worst case.

If both queries and updates are needed, a Fenwick tree or segment tree can be used. They typically require \(O(n)\) memory and support point updates and range-sum queries in \(O(\log n)\). This is another tradeoff: increasing per-query cost from \(O(1)\) to \(O(\log n)\) in exchange for efficient data updates.

## 4. Hash indexes and ordered indexes

### 4.1. Hash index

Suppose each record has a key. We build a table mapping keys to record positions:

~~~text
index = empty hash map

for position = 0 to n - 1:
    key = records[position].key
    append position to index[key]
~~~

If keys can repeat, the table's values should be lists of positions rather than a single position. If the problem only asks whether a key exists, a boolean flag or a single representative position can be stored.

Assuming hash operations take \(O(1)\) expected time, building the index takes \(O(n)\) expected time and queries take \(O(1)\) expected time. Auxiliary memory is \(O(n)\), plus the cost of storing keys, pointers, and table metadata.

Do not turn an expected bound into a worst-case guarantee. Heavy collisions or a poor hash function can make operations slower. If deterministic guarantees by key order are needed, balanced search trees typically give \(O(\log n)\) queries and updates.

### 4.2. Sorted index

Another option is to create an array of (key, position) pairs, sort by key, and then use binary search.

- Building the index: \(O(n\log n)\).
- One query: \(O(\log n)\).
- Auxiliary memory: \(O(n)\), if storing a copy of the pairs.

This approach usually has higher preprocessing cost than a hash table, but offers benefits such as key ordering, range queries, and more predictable behavior in certain models.

### 4.3. Range queries

An ordered index can answer questions such as "how many keys lie in the interval \([a,b]\)?" by finding the first position not less than \(a\) and the first position greater than \(b\). Using two binary searches, the time is \(O(\log n)\), without scanning every record in the interval when only the count is needed.

If all matching results must be listed, time must include the number of output elements \(k\):

\[
O(\log n+k).
\]

This is an example showing that query time depends on the type of output requested, not just on the index structure.

## 5. Direct-address arrays and key domains

If keys are integers in a small domain \([0,U)\), a direct-address array can be used:

~~~text
present = array of U false values

for each key in input:
    present[key] = true

QUERY(key):
    return present[key]
~~~

- Initializing the array: \(O(U)\).
- Marking \(n\) keys: \(O(n)\).
- Query: \(O(1)\).
- Memory: \(O(U)\).

This method is very fast and simple when \(U\) is small. However, if there are \(n\) keys scattered across a very large domain, \(U\) can be orders of magnitude larger than \(n\), wasting memory.

When the key domain is sparse, a hash table is usually more suitable because memory is proportional to the number of keys actually stored rather than the entire value domain.

Another option is coordinate compression: collect the appearing keys, sort them, and map them to indices from 0 to \(d-1\), where \(d\) is the number of distinct keys. This requires \(O(n\log n)\) sorting preprocessing but can enable using small arrays or Fenwick trees over \(d\).

## 6. Memoization: storing subproblem results

**Memoization** is the technique of storing the result of a computed call or state. When the same state appears again, the algorithm returns the stored result instead of recomputing it.

### 6.1. Fibonacci example

Definition:

\[
F(0)=0,\quad F(1)=1,\quad
F(n)=F(n-1)+F(n-2).
\]

Direct recursion re-calls many identical states. The number of calls grows exponentially, approximately \(O(\varphi^n)\), where \(\varphi\) is the golden ratio.

Memoization:

~~~text
memo = empty map

FIB(n):
    if n <= 1:
        return n

    if n in memo:
        return memo[n]

    value = FIB(n - 1) + FIB(n - 2)
    memo[n] = value
    return value
~~~

Each state from 0 to \(n\) is computed at most once. Time is \(O(n)\), and memory is \(O(n)\) for the memo table and at most \(O(n)\) for the recursion stack.

### 6.2. Store everything or keep only the necessary state?

If only \(F(n)\) is needed, two variables can be used to hold the two most recent values:

~~~text
if n == 0:
    return 0

previous = 0
current = 1

for i = 2 to n:
    next_value = previous + current
    previous = current
    current = next_value

return current
~~~

This iterative method still takes \(O(n)\) time but needs only \(O(1)\) auxiliary memory. It saves memory because there is no need to retain the full table \(F(0),\ldots,F(n)\).

However, if multiple Fibonacci values need to be queried again, a solution reconstructed, or intermediate states used later, keeping the table can be useful. The choice depends on what information must be retained.

### 6.3. General dynamic programming

Suppose there are \(M\) states and each state has at most \(d\) transitions. If each state is computed once, time is typically \(O(Md)\) and table memory is \(O(M)\).

Memory can be reduced if the current state depends only on a few previous layers. Yet not every problem allows discarding old states: if path backtracking, reconstructing the choice set, or answering queries about old states is required, additional information such as parent or decision tables must be stored.

## 7. Caching and result reuse

A cache stores frequently accessed results or data to avoid recomputation or re-reading from slow sources.

For example, a service might cache database query results in memory. The first query needs to read and process data; subsequent ones can return results from the cache.

If the cost to produce a result is \(C\), the cost to read from cache is \(h\), and a result is used \(r\) times, a simple model shows:

- Without cache: \(rC\).
- With cache: \(C+(r-1)h\), excluding management and memory costs.

A cache pays off when the saved cost exceeds the cost of storing, looking up, synchronizing, and refreshing data.

### 7.1. Bounded caches

Memory is usually finite, so a cache needs an eviction policy, such as LRU (evicting the least recently used entry) or LFU (evicting entries with low access frequency). When the cache is full, an old entry may be evicted and have to be recomputed or reloaded later.

Therefore, a cache does not automatically turn every query into \(O(1)\). One must also account for:

- Cache hit and cache miss rates.
- Cost of locating an entry in the cache.
- Reloading cost on a miss.
- Synchronization cost when multiple threads access concurrently.
- Memory and metadata costs.
- Correctness when source data changes.

### 7.2. Cache invalidation

If source data changes while the cache still holds old results, the program can return incorrect answers. A refresh or invalidation mechanism is needed, such as:

- Deleting relevant entries when data changes.
- Attaching a data version to the cache key.
- Setting an expiration time.
- Using update messages to synchronize replicas.

Time–space tradeoffs must always preserve data semantics. A fast cache that returns stale results is not a valid optimization when strict consistency is required.

## 8. Lookup tables and precomputation

Some problems can precompute results for all small states in a finite domain and then look them up directly.

For example, if the number of divisors of integers from 1 to \(N\) needs to be computed repeatedly, a table can be built by iterating over multiples:

~~~text
divisor_count = array of N + 1 zeros

for d = 1 to N:
    for multiple = d to N step d:
        divisor_count[multiple] += 1
~~~

Each number \(d\) contributes to its multiples. The total number of updates is:

\[
\sum_{d=1}^{N}\left\lfloor\frac{N}{d}\right\rfloor
=O(N\log N).
\]

After preprocessing, querying the divisor count of a number \(x\) in the domain only requires reading the table, in \(O(1)\) time. Memory is \(O(N)\).

If there are only a few queries and \(N\) is very large, computing each number individually can be cheaper than building a full-domain table. If there are many queries or results are needed for most values, a precomputed table can save total time.

This is the general form of the tradeoff: paying an upfront cost to achieve fast queries later.

## 9. Preprocessing data structures for static queries

For unchanging data, specialized structures can accelerate queries.

For example, a **Sparse Table** supports range minimum queries. The table stores results for intervals whose lengths are powers of 2.

- Preprocessing: \(O(n\log n)\) time.
- Memory: \(O(n\log n)\).
- Range minimum query: \(O(1)\), using two overlapping intervals of length equal to the largest power of 2 not exceeding the query length.

The \(O(1)\) answering method relies on the minimum operation being idempotent:

\[
\min(x,x)=x.
\]

Two overlapping intervals can share elements; taking the minimum twice does not change the result. This technique does not apply directly to all operations, such as sum, because the overlapping portion would be counted twice.

A Sparse Table fits when data is static and there are very many queries. If elements need to be updated, the table must be rebuilt or another structure such as a segment tree used.

## 10. Break-even threshold analysis by query count

Suppose there are two approaches:

- A: direct scan, each query costs \(L(n)\).
- B: preprocessing costs \(P(n)\), each subsequent query costs \(Q(n)\), auxiliary memory is \(S(n)\).

Total time:

\[
T_A(n,q)=qL(n),
\]

\[
T_B(n,q)=P(n)+qQ(n).
\]

If \(L(n)>Q(n)\), B is faster when:

\[
q>\frac{P(n)}{L(n)-Q(n)}.
\]

### 10.1. Example: sort first, then binary search

Given an unsorted array and \(q\) key-search queries to perform.

- Linear scan per query: \(O(n)\), total \(O(qn)\).
- Sort once: \(O(n\log n)\), each binary search \(O(\log n)\), total \(O(n\log n+q\log n)\).

Ignoring constant factors, the sort-first approach pays off when:

\[
n\log n+q\log n<qn.
\]

Rearranging:

\[
q(n-\log n)>n\log n.
\]

For \(n>\log n\), the threshold is:

\[
q>\frac{n\log n}{n-\log n}.
\]

When \(n\) is large, the threshold is approximately \(\log n\). This shows that if there are enough queries on the same dataset, sorting preprocessing can be worthwhile.

This analysis assumes all queries share a single sorted copy of the data. If data changes between queries, update or re-sorting costs must be added.

### 10.2. There is not just one threshold

The break-even point can depend on multiple parameters:

\[
q,\quad n,\quad \text{update frequency},\quad
\text{memory limit}.
\]

An index may be good when \(q\) is large and data is static, but unsuitable if every query is accompanied by many updates. In that case, total cost across the entire data lifecycle must be compared, not just query cost.

## 11. Dynamic data: cost of maintaining auxiliary metadata

Preprocessing only truly pays off if auxiliary metadata still accurately reflects the source data. When data changes, update costs must be included.

Let:

- \(P(n)\): initial build cost.
- \(Q(n)\): cost per query.
- \(U(n)\): cost per update.
- \(q\): number of queries.
- \(u\): number of updates.

Total cost can be modeled as:

\[
T(n,q,u)=P(n)+qQ(n)+uU(n).
\]

An index with fast queries but very expensive updates may be unsuitable for frequently changing data.

| Structure | Query | Update | Auxiliary memory |
|---|---|---|---|
| Static prefix sums | \(O(1)\) | \(O(n)\) if updated directly | \(O(n)\) |
| Fenwick tree | \(O(\log n)\) | \(O(\log n)\) | \(O(n)\) |
| Segment tree | \(O(\log n)\) | \(O(\log n)\) | \(O(n)\) |
| Hash index | \(O(1)\) expected | \(O(1)\) expected | \(O(n)\) |
| Array-based sorted index | \(O(\log n)\) search | Can be \(O(n)\) on insert/delete | \(O(n)\) |

The table lists typical bounds in the appropriate models; actual costs also depend on implementation, query types, and key assumptions.

## 12. Reducing memory by recomputing

The tradeoff is not always "use more memory to go faster." Sometimes we deliberately save memory by recomputing information when needed.

Examples:

- Storing the full dynamic programming table to backtrack a solution.
- Storing only the two most recent rows if only the final value is needed.
- Creating indexes for all data fields versus only frequently queried fields.
- Keeping an unbounded cache versus setting a maximum capacity.
- Storing a normalized copy of data versus re-normalizing on each use.

If a piece of information has low recomputation cost and is rarely used, storing it is not necessary. If it is expensive to compute and used repeatedly, storing results can save significant time.

### 12.1. Tradeoff between storing and recomputing

Suppose a value has recomputation cost \(C\), storage-and-retrieval cost \(M\), and is used \(r\) times.

- Recomputing every time: \(rC\).
- Computing once and storing: \(C+(r-1)M\), excluding memory management costs.

Storing pays off when:

\[
C+(r-1)M<rC.
\]

Equivalently:

\[
(r-1)(C-M)>0.
\]

If \(C>M\) and \(r>1\), storing can reduce time. However, if memory is scarce or data needs updates, other auxiliary costs can alter the choice.

## 13. Auxiliary memory and computer architecture

A data structure of size \(O(n)\) does not necessarily have practical runtime simply proportional to element count. Data layout and the memory hierarchy strongly affect performance.

### 13.1. CPU cache

Contiguous arrays typically have good spatial locality: reading one element can load neighboring elements into cache on the same cache line. Large hash tables or scattered pointer-based structures can cause many cache misses.

Thus, two indexes with the same asymptotic operation count can have different runtimes due to:

- Number of memory accesses.
- Contiguity of addresses.
- Whether the structure fits in cache.
- Number of object allocations and deallocations.

### 13.2. RAM and external memory

If an index is larger than RAM, the system may have to page or perform disk reads and writes. An approach that saves CPU operations but accesses data randomly on disk can be slower than sequential scanning.

In the I/O model, block reads/writes must be counted rather than just operations. A large auxiliary structure can reduce comparisons while increasing random accesses. Hence, memory limits and I/O costs must be considered alongside CPU time.

### 13.3. Peak memory and allocation

While building an index, the program may simultaneously hold the original data, the new container, and temporary buffers. Peak memory can be significantly larger than the final index size.

If data is large, the index can be built in batches, using memory-mapped files, or writing intermediate structures to disk. These techniques reduce peak RAM but usually increase I/O and implementation complexity.

## 14. How to choose appropriate auxiliary metadata

Before adding a table or index, answer:

1. Which query is currently consuming time?
2. What information can be preprocessed to answer queries faster?
3. Does that information have size \(O(n)\), \(O(n\log n)\), or depend on key domain \(U\)?
4. Is the data static or frequently updated?
5. How many queries are executed before the data is replaced?
6. What are the index construction and update costs?
7. What are the RAM and peak memory limits?
8. Is the query time worst-case or expected?
9. Can a more compact structure be used or part of the information recomputed?
10. Can results become stale if source data changes?

A good solution balances time, memory, update cost, and correctness requirements. There is no "fastest" structure in all situations.

## 15. Common mistakes

- **Comparing only single-query time.** Preprocessing cost must be added and query cost multiplied by usage count.
- **Ignoring auxiliary memory.** Prefix tables, indexes, caches, and dynamic programming tables all take space.
- **Assuming hash queries are always \(O(1)\) in all cases.** That is usually an expected bound under assumptions about the hash function and key distribution.
- **Using prefix sums for changing data without accounting for update cost.** One update can alter many prefix elements.
- **Storing every state even when not reused.** Memory can be reduced by keeping only necessary states.
- **Recomputing everything despite many repeated queries.** This can sharply increase total time.
- **Failing to handle duplicate keys.** The index must store a list of positions or enough information to meet the specification.
- **Confusing key domain with element count.** A direct-address array takes \(O(U)\) memory, not necessarily \(O(n)\).
- **Ignoring cache invalidation cost.** A stale cache can produce wrong results.
- **Ignoring cache misses and I/O.** A large, scattered-access structure can be slower than predicted from operation counts.
- **Confusing final memory with peak memory.** Temporary regions may coexist during construction.
- **Treating preprocessing as free.** Indexes must be built, stored, and maintained.

## 16. Process for analyzing a preprocessing approach

The following sequence can be used:

1. **Describe the operation to speed up.** Identify the query and its current cost.
2. **Choose auxiliary metadata.** Determine the table, index, prefixes, cache, or state to store.
3. **Prove the auxiliary metadata is sufficient.** Explain why it retains the exact data needed for queries.
4. **Compute construction cost.** Analyze preprocessing time and memory.
5. **Compute query cost.** Include worst-case or expected bounds and their corresponding assumptions.
6. **Compute update cost.** If data is dynamic, determine how the index is maintained.
7. **Sum by usage counts.** Use \(P(n)+qQ(n)+uU(n)\) where appropriate.
8. **Find the break-even threshold.** Compare against scanning or recomputation.
9. **Check memory limits.** Consider auxiliary memory, peak memory, cache, and I/O.
10. **Measure empirically.** Test on representative sizes, query counts, and update frequencies.

## 17. Self-check exercises

1. An algorithm scans \(n\) elements for each query. If there are \(q\) queries, what is the total time?
2. How much build time, memory, and per-range-sum-query time does a prefix sum table require?
3. Why are prefix sums unsuitable if continuous point updates are needed while still wanting fast sum queries?
4. Does a hash index guarantee \(O(1)\) queries in the worst case?
5. A direct-address array has key domain size \(U\) and contains only \(n\) keys. Does auxiliary memory depend on \(n\) or \(U\)?
6. Fibonacci memoization reduces time from exponential to linear by paying what memory price?
7. If only \(F(n)\) is needed, why can two variables be used instead of the full table?
8. With \(P(n)=4n\), \(Q(n)=3\), \(L(n)=n\), what is the break-even condition for the index?
9. Why does a cache need an invalidation mechanism when source data changes?
10. When might a structure with \(O(n\log n)\) memory be infeasible despite very fast queries?

**Suggested answers**

1. \(O(qn)\) when each query scans the entire dataset.
2. Build takes \(O(n)\) time and \(O(n)\) memory; each range-sum query takes \(O(1)\).
3. Because a single update can alter many prefix values; direct updates can cost \(O(n)\).
4. No. \(O(1)\) is usually expected time under appropriate assumptions; worst case can be slower.
5. It depends on \(U\), because a slot must be allocated for every key in the direct-address domain.
6. The memo table stores at most \(n+1\) states, requiring \(O(n)\) memory; the recursion stack may also need \(O(n)\).
7. Because each new value depends only on the previous two values; older values do not need to be retained if only one result is returned.
8. \(4n+3q<qn\), equivalent to \(q>4n/(n-3)\) when \(n>3\).
9. Because if source data changes without refreshing the cache, the program can return stale and incorrect results.
10. When RAM or peak memory limits are lower than required, or cache miss and I/O costs prevent the approach from meeting operational requirements.

## 18. Key takeaways

Preprocessing and storing auxiliary metadata reduce query time by shifting work to a preparation phase and dedicating extra memory. Total cost must account for building, querying, and updating; memory must account for auxiliary structures and peak memory. Prefix sums, hash indexes, sorted indexes, memoization, caches, and precomputed tables are different examples of the same principle.

Choose an approach based on query count, update frequency, key domain size, RAM limits, and I/O characteristics. A sound decision must prove that the auxiliary metadata retains enough required data, explicitly state assumptions about expected or worst-case bounds, and account for maintenance costs when data changes.
