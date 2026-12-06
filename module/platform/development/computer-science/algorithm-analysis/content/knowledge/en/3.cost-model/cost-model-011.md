# Preprocessing cost, single-query cost, and query-sequence cost

In module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, we analyze correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. We also examine lower bounds, hardness, parallel algorithms, I/O costs, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **Cost Models** chapter. When a dataset serves multiple queries, a solution's cost is not merely the time to process a single query. We must also account for the data-preparation step, per-query cost, the number of queries over the usage lifecycle, and update cost if the data changes.

One algorithm may spend substantial time preparing yet answer each query very quickly. Another algorithm may start almost immediately yet must re-scan the entire dataset for every query. The right choice depends on the total workload.

## 1. Three components of a query model

Suppose there is an initial dataset of n elements and the system must answer q queries over that dataset. We split cost into three parts.

- **Preprocessing:** work performed once to sort, build an index, construct a hash table, compute prefix sums, or transform data into a suitable structure.
- **Query:** work needed to answer one request after data has been prepared.
- **Query sequence:** total cost of executing all q requests, including preprocessing that only needs to be done once.

Let:

- \(P(n)\) be the preprocessing cost for data of size n.
- \(Q(n)\) be the cost of a typical query or the chosen query bound.
- \(q\) be the number of queries executed on the same data.

If queries have similar cost and do not modify the data, total cost has the form:

\[
T(n,q)=P(n)+qQ(n)
\]

This is the key general model of this lesson. It forces us to answer: which cost is incurred only once, and which cost repeats with every query?

If each query has a different size or type, it is clearer to write:

\[
T(n,q)=P(n)+\sum_{i=1}^{q} Q_i(n)
\]

One should not automatically use \(qQ(n)\) if some queries can stop early, access different ranges, or have different workloads.

### 1.1. Example of the difference between once and many times

Suppose we need to find a value in an unsorted array.

- Linear search can answer one query in \(O(n)\), without significant preprocessing.
- Sorting the array once typically costs \(O(n\log n)\), after which binary search answers each query in \(O(\log n)\).

If there is only one query, sorting cost can exceed the time saved. If there are thousands of queries on the same array, the initial sorting cost can be spread across many uses and become worthwhile.

Therefore, the statement "binary search is faster than linear search" is insufficient to decide the solution. We must clarify whether the array is already sorted, who pays the sorting cost, and how many queries are performed.

### 1.2. Scope of q

The query count q must be tied to a specific time span or data lifecycle:

- q queries within one program run.
- q queries before the next data update.
- q queries within one session.
- q queries over the entire lifetime the data is stored and reused.

If data is updated and the index must be rebuilt, preprocessing cost cannot be counted only once for the entire lifecycle. Then the lifecycle must be divided into stable phases and the costs of each phase summed.

## 2. Determining preprocessing cost

Preprocessing is every operation that must complete before a query can use the prepared data structure. For example:

- Sorting an array.
- Building a key-based index.
- Computing a prefix-sum table.
- Creating an auxiliary tree or graph structure.
- Reading, decoding, and normalizing data.
- Loading data into memory or populating a cache.

Preprocessing cost depends on implementation and resource model. An in-memory sort may take \(O(n\log n)\) time, whereas sorting large data on disk requires also considering block read/write passes.

Steps directly required to prepare the data must also be included. If the application must read a file, parse it, and convert data into a new structure before indexing, those steps can be part of \(P(n)\).

### 2.1. When can preprocessing be reused?

A preprocessing expenditure is paid only once if its result remains valid for subsequent queries.

For example, when an array does not change, the sorted array can serve many searches. If an element is inserted or deleted, ordering and indices may need updating. If an index no longer reflects current data, fast queries relying on the index can return wrong results.

Therefore, the model must determine:

1. Is the data immutable during the query phase?
2. If data changes, is the preprocessed structure updated incrementally or rebuilt?
3. Can preprocessing results be reused across multiple sessions or processes?
4. Are there costs for storing, reloading, or synchronizing the index?

### 2.2. Preprocessing and memory

Preprocessing usually creates an auxiliary structure that must be retained. For example, a prefix-sum table has size \(O(n)\), a tree index may need \(O(n)\) nodes, and a hash table may need capacity larger than element count to maintain an appropriate load factor.

A complete model should record separately:

- Input memory.
- Temporary memory during construction.
- Memory of the structure retained to serve queries.
- Temporary memory per query.

A solution that reduces query time may substantially increase memory. If the system has limited RAM, memory cost may decide which solution is feasible.

## 3. Determining the cost of a single query

Query cost is the work arising when a request is processed after preprocessing has completed. It may include:

- Searching in a data structure.
- Looking up an index.
- Computing over a range or subset.
- Reading data from memory or storage devices.
- Building and formatting the returned result.

Algorithmic cost must be separated from costs outside the algorithm. For example, a query might locate a position in \(O(\log n)\), yet sending the result over a network still takes time depending on returned data size and connection latency.

If a query returns k elements, the time bound usually must include the cost of outputting k elements. A query cannot be treated as \(O(1)\) if it must produce an output whose length varies with the input.

### 3.1. Best-case, worst-case, and average query

A query can have multiple execution paths:

- Best case may finish immediately upon finding a match.
- Worst case may traverse the entire structure.
- Average case depends on data and query distributions.
- With randomized structures, expected time can differ from worst-case bounds.

When writing \(Q(n)\), specify clearly whether it is a worst-case bound, average cost, or expectation. An index with \(O(1)\) expected lookup time does not mean every query has an \(O(1)\) worst-case bound.

### 3.2. Multiple query types on the same data

A system may support multiple operations:

- Finding a record by key.
- Filtering records by a value range.
- Counting elements in an interval.
- Computing sum or maximum over an interval.
- Updating a record.

Then a single symbol Q may be insufficient. Let \(q_j\) be the number of queries of type j and \(Q_j(n)\) be the cost of that type:

\[
T(n)=P(n)+\sum_{j=1}^{r}q_jQ_j(n)
\]

This model reflects workloads with multiple operation types. Two systems with the same total query count can still have different costs if the proportions of each query type differ.

## 4. Example 1: linear search vs. sorting then binary search

Suppose we have an unsorted array of n elements and need to search for a value x across q independent queries. The array does not change during the query sequence.

### 4.1. Approach A: linear scan each time

Each query scans elements sequentially until x is found or the end of the array is reached.

In the worst case:

\[
Q_{\text{linear}}(n)=\Theta(n)
\]

No significant preprocessing is needed, so total worst-case cost is:

\[
T_A(n,q)=\Theta(qn)
\]

Auxiliary space can be \(O(1)\) if the algorithm uses only a few variables.

### 4.2. Approach B: sort once then binary search

We sort the array first:

\[
P(n)=\Theta(n\log n)
\]

Then each query uses binary search:

\[
Q_{\text{binary}}(n)=\Theta(\log n)
\]

Total cost is:

\[
T_B(n,q)=\Theta(n\log n+q\log n)
\]

Auxiliary space also depends on the sorting algorithm and how sorted data is stored.

### 4.3. Comparing by query count

At the level of growth order, the two models are:

| Approach | Preprocessing | Single query | q queries |
|---|---:|---:|---:|
| Linear scan | \(\Theta(1)\) | \(\Theta(n)\) | \(\Theta(qn)\) |
| Sort + binary search | \(\Theta(n\log n)\) | \(\Theta(\log n)\) | \(\Theta(n\log n+q\log n)\) |

If q is small, sorting cost can dominate. If q is large enough, time saved per query can offset preprocessing.

To illustrate the break-even point in a simple model, suppose actual cost is approximated by:

\[
T_A = a qn
\]

\[
T_B = b n\log_2 n + c q\log_2 n
\]

where a, b, c are constants depending on implementation and environment. Approach B is advantageous when:

\[
b n\log_2 n+cq\log_2 n < aqn
\]

Rearranging terms:

\[
q(an-c\log_2 n)>bn\log_2 n
\]

If \(an>c\log_2 n\), we obtain the approximate threshold:

\[
q>\frac{bn\log_2 n}{an-c\log_2 n}
\]

This is a threshold under the assumed cost model, not a universal number. Constants a, b, c must be estimated or measured on real workloads. If the denominator condition is non-positive, this simple model does not show Approach B breaking even at positive q within the considered range; constants, workload, or data strategy should be re-examined.

The key point is that query count q can change algorithm choice even while size n stays fixed.

## 5. Example 2: range sum using a prefix-sum table

Suppose there is an array A of n numbers and we need to answer many sum queries over index intervals \([l,r]\). The sum to return is:

\[
S(l,r)=\sum_{i=l}^{r}A[i]
\]

### 5.1. No preprocessing: sum each range

For each query, we loop from l to r and add elements. If the range has length k, query cost is \(\Theta(k)\), and worst-case bound is \(\Theta(n)\).

For q queries that may ask for the whole array:

\[
T_A(n,q)=\Theta(qn)
\]

If ranges are short, actual cost can be lower; a more accurate model can use the total length of queried ranges.

### 5.2. Prefix-sum table preprocessing

We create an array `prefix` of n+1 elements:

\[
prefix[0]=0
\]

\[
prefix[i+1]=prefix[i]+A[i]
\]

Then:

\[
S(l,r)=prefix[r+1]-prefix[l]
\]

Building `prefix` requires one pass over the array, so \(P(n)=\Theta(n)\). Each query needs only one subtraction, so \(Q(n)=\Theta(1)\). Total cost:

\[
T_B(n,q)=\Theta(n+q)
\]

The `prefix` table needs \(\Theta(n)\) extra memory.

### 5.3. When is a prefix table useful?

If there is only one short query, scanning directly can be cheaper since no table needs to be built. If there are many queries on the same unchanging array, the cost of building `prefix` is reused and each query is very cheap.

If the array changes, the `prefix` table may become invalid. Updating one element may require adjusting many subsequent `prefix` elements, costing \(O(n)\) in the simple representation. When there are both queries and updates, choose another structure such as a Fenwick tree or segment tree and model both operation types.

This example shows that preprocessing is not "free" after being performed. It is an investment that pays off only when data is reused enough and maintenance cost is not excessive.

## 6. Example 3: key-lookup index

Suppose there are n records, each having a unique key. The system frequently needs to locate a record by key.

### 6.1. Scanning a list

If the list has no index, a query may have to check up to n keys. Worst-case cost is \(O(n)\).

### 6.2. Building a hash table

We can build a hash table mapping keys to record positions. Construction usually has expected cost \(O(n)\) under suitable hash-function and collision-handling assumptions. A lookup query has expected time \(O(1)\), yet worst-case bound can be larger if many keys collide or the table is poorly designed.

Total expected cost over q queries can be modeled as:

\[
T(n,q)=O(n)+O(q)
\]

This is an expected result relying on assumptions about hash function, load factor, and key distribution. When worst-case guarantees are needed, the specific table structure and collision-resolution mechanism must be analyzed.

A hash table also requires auxiliary memory. If the system must restart, data-loading or index-rebuilding cost can be significant. If the index is persisted, write and synchronization costs upon updates must also be included.

## 7. Break-even point and decisions over the data lifecycle

The break-even point is the number of queries or usage volume at which two approaches have equivalent total cost. It turns complexity comparisons into decisions that consider workload scale.

Suppose:

- Approach A has no preprocessing, each query costs \(Q_A(n)\).
- Approach B preprocesses with cost \(P_B(n)\), each query costs \(Q_B(n)\).
- Queries operate on the same data and have comparable cost.

Total cost:

\[
T_A(n,q)=qQ_A(n)
\]

\[
T_B(n,q)=P_B(n)+qQ_B(n)
\]

Approach B is advantageous in time when:

\[
P_B(n)+qQ_B(n)<qQ_A(n)
\]

If \(Q_A(n)>Q_B(n)\), we get the threshold:

\[
q>\frac{P_B(n)}{Q_A(n)-Q_B(n)}
\]

This formula tells how many queries are needed at minimum for preprocessing to pay off under the chosen model.

If \(Q_A(n)\leq Q_B(n)\), Approach B does not save query cost under this model; preprocessing cannot be offset merely by increasing q. However, Approach B may still offer other benefits such as lower tail latency, support for more query types, or meeting memory/scalability requirements.

### 7.1. Not only considering time

An engineering decision needs to examine multiple resources:

| Resource | Question |
|---|---|
| Preprocessing time | How long does it take to build the structure? |
| Query latency | How long does one query take in typical and worst cases? |
| Throughput | How many queries per second can be served? |
| Memory | How much RAM does the auxiliary structure occupy? |
| Storage capacity | Must the index or transformed data be stored? |
| Updates | How much does each data change cost? |
| Recovery | After a restart, must the index be rebuilt or loaded? |
| I/O and network | How many reads/writes or data transfers does a query need? |

A large index can reduce latency yet increase storage usage and startup time. In real-time systems, reducing query latency may matter more than total operation count. In batch-processing systems, total time to complete the entire sequence may be the primary criterion.

### 7.2. Frequently updated data

If data changes, add update count u into the model:

\[
T(n,q,u)=P(n)+qQ(n)+uU(n)
\]

where U(n) is the cost of updating or maintaining the structure. If an update invalidates the entire index, actual cost may include rebuilding. If incremental updates are supported, U(n) can be lower yet queries may become more complex.

If data is divided into multiple versions or update batches, the model can write:

\[
T_{\text{total}}=\sum_{s=1}^{m}\left(P_s+\sum_{i=1}^{q_s}Q_{s,i}+\sum_{j=1}^{u_s}U_{s,j}\right)
\]

Each phase s can have its own preparation. Writing this avoids wrongly assuming the index is built once and stays valid forever.

## 8. Average cost per query and amortizing preprocessing

When there are q queries on the same data, we can compute the sequence's average cost per query:

\[
C_{\text{avg}}(n,q)=\frac{P(n)+qQ(n)}{q}
\]

For \(q>0\):

\[
C_{\text{avg}}(n,q)=\frac{P(n)}{q}+Q(n)
\]

The term \(P(n)/q\) is the portion of preprocessing cost allocated to each query in the sequence. As q increases, this portion decreases.

This is a lifecycle cost-allocation method, useful when comparing workloads. It should not be confused with amortized analysis of a dynamic operation sequence. Amortized analysis usually proves the total cost of any sequence of operations equals a bound, even when individual operation costs vary sharply. Here, we are dividing preprocessing and query costs by the number of queries executed.

If q = 0, there are no queries to share the cost. Then the system may not need preprocessing yet, unless the structure is prepared for future use or serves another purpose.

### 8.1. Unknown q in advance

In practice, future query count may be unknown. There are three approaches:

- **Eager preparation:** suitable when queries are almost certain to arrive and query latency must be low.
- **Lazy preparation:** build the index only when the first query needing it arrives; suitable when many sessions never use the data.
- **Incremental structures:** update the structure with each data load or operation; suitable when balancing preparation and maintenance costs.

Lazy preparation can make the first query slower than subsequent queries. Therefore, if SLAs or first-query latency matter, measure the first query and subsequent warm queries separately.

## 9. How to measure preprocessing and query costs

To validate the model, measure precisely the parts the model separated.

### 9.1. Measuring each stage separately

One can record:

1. Data reading and decoding time.
2. Structure or index construction time.
3. Single-query time after preparation.
4. Total time for q queries.
5. Update and rebuild time if data changes.
6. Peak memory during preparation and retained memory while serving queries.

Measuring only query time after the index already exists does not represent total cost of an end-to-end single run.

### 9.2. Designing experiments across n and q

Vary both data size n and query count q. For instance, hold n fixed and increase q to observe when preprocessing pays off; then increase n to see how the break-even point shifts.

A results table might look like:

| n | q | Setup time | Total query time | Total time | Index memory |
|---:|---:|---:|---:|---:|---:|
| 10.000 | 1 | Not yet measured | Not yet measured | Not yet measured | Not yet measured |
| 10.000 | 100 | Not yet measured | Not yet measured | Not yet measured | Not yet measured |
| 10.000 | 10.000 | Not yet measured | Not yet measured | Not yet measured | Not yet measured |
| 100.000 | 100 | Not yet measured | Not yet measured | Not yet measured | Not yet measured |
| 100.000 | 10.000 | Not yet measured | Not yet measured | Not yet measured | Not yet measured |

The "Not yet measured" cells are placeholders to record figures after running benchmarks, not empirical results. Each measurement should be repeated multiple times with machine, program version, data, query generation method, and result aggregation recorded clearly.

### 9.3. Separating cold queries and warm queries

A newly built index may not yet reside in CPU or filesystem cache. The first queries can be slower than subsequent ones. Conversely, if the application restarts frequently, warm state may not represent actual behavior.

Determine how the application typically runs:

- Start up, load data, process one batch of queries, then exit.
- Run continuously and serve many queries.
- Restart multiple times while reusing a persisted index.
- Frequently update data and refresh the index.

The operational pattern decides which cost components must be counted per session.

## 10. Common modeling errors

**Ignoring preprocessing.** Comparing two queries and concluding the indexed approach is always better, even though building the index takes time.

**Counting preprocessing for every query even when data does not change.** This exaggerates total cost if the structure can be reused.

**Assuming the index stays valid after updates.** Changing data can make preprocessed structures stale and queries return wrong results.

**Using only one representative query type.** Workloads with multiple query types need separate models for each type and its frequency.

**Reporting only average time.** A system can have low average time yet very high first-query or p99 latency. Choose metrics matching requirements.

**Omitting result-return cost.** Queries returning many records must spend time constructing or transmitting results.

**Omitting index memory.** Auxiliary structures can be larger than original data or increase memory pressure.

**Treating q as an unexplained constant.** If q varies by user or system lifecycle, keep q in the formula and analyze different scenarios.

## 11. Procedure for modeling a query system

For a problem with preprocessing and multiple queries, proceed as follows:

1. **Describe the data:** identify size n, structure, distribution, and mutability.
2. **List query types:** identify q or counts of each query type.
3. **Define the lifecycle:** how long the index lives, when it is rebuilt, and who reuses it.
4. **Choose candidate approaches:** direct scan, sorting, hash table, prefix sum, index tree, or another suitable structure.
5. **Compute preprocessing:** formulate P(n) for each approach.
6. **Compute query cost:** formulate Q_j(n) for each query type and bound type needed.
7. **Compute update cost:** if data changes, add update counts and update costs.
8. **Aggregate:** write total cost in terms of n, q, update counts, and phases.
9. **Account for memory and I/O:** evaluate auxiliary structures, storage, reloading, and data access.
10. **Measure empirically:** test multiple (n, q) pairs and representative workloads; compare predictions with observations.

## 12. Self-check exercises

**Exercise 1.** An unsorted array has n elements. Each query scans the whole array. Write total cost for q queries and state what happens when q doubles.

**Exercise 2.** An approach sorts the array once at cost \(\Theta(n\log n)\), then answers each query in \(\Theta(\log n)\). Write total cost and compare with q linear searches.

**Exercise 3.** For range-sum queries, explain why a prefix-sum table needs \(\Theta(n)\) preprocessing and can answer each query in \(\Theta(1)\).

**Exercise 4.** A hash table is built in expected \(O(n)\) time, and queries take expected \(O(1)\) time. Why should this not be presented as a worst-case bound of \(O(n+q)\) without examining collision handling?

**Exercise 5.** A system has q queries and u updates. Extend the total cost formula to express preprocessing, queries, and updates.

**Exercise 6.** Data is queried only once after the program starts. State which cost items should be measured before deciding whether to build an index.

### Suggested answers

1. Total worst-case cost is \(\Theta(qn)\). If q doubles while n stays constant, checks and total cost roughly double under this model.
2. Indexed approach: \(\Theta(n\log n+q\log n)\). q linear scans: \(\Theta(qn)\). Break-even point depends on n, q, and actual constants.
3. Each element is used once to build `prefix`, so preprocessing is linear. Afterward a range sum is the difference of two `prefix` values, using a constant number of operations.
4. Expected time relies on assumptions about the hash function and collision distribution. Worst-case inputs can cause many collisions and higher lookup cost.
5. One can write \(T(n,q,u)=P(n)+qQ(n)+uU(n)\), if queries and updates have comparable costs; otherwise, sum by operation type.
6. Account for data reading and decoding time, index construction, first query, index memory, result-return time, and total time from startup until results are produced. If there is only one query, preprocessing may not pay off.

## Conclusion

When evaluating a solution serving multiple queries, one must view the entire data-usage lifecycle. Preprocessing incurs upfront cost and usually consumes memory; queries use the prepared structure to reduce processing time; query count decides whether the initial investment pays off.

The model \(T(n,q)=P(n)+qQ(n)\) is a starting point for comparing approaches. When data has updates, multiple query types, or multiple usage phases, extend the model accordingly. A sound decision combines asymptotic analysis, memory and I/O costs, break-even analysis, and empirical measurement on representative workloads.
