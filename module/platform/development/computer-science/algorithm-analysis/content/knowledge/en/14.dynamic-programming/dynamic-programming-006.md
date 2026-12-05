# Cache lookup cost using arrays, hash tables, or trees

Dynamic programming avoids recomputing the same state by storing already computed results. In recursive memoization, each call first looks up the state key in the cache; if the result is already present, it returns immediately, whereas if absent, it solves the sub-states, computes the result, and stores it. In bottom-up tabulation, the algorithm also reads and writes state entries, differing only in the order of computation.

Lookup cost is therefore part of the running time. A state may be computed only once yet looked up many times from other states. If lookup uses an array index, the operation typically has constant cost. If a hash table is used, the expected cost is typically constant under assumptions on the hash function and table load. If a balanced search tree is used, each lookup typically takes logarithmic time in the number of stored keys. The choice of data structure can change the time bound, memory usage, and even the simplicity of state representation.

This lesson belongs to the **Dynamic Programming** chapter of the module analyzing correctness, time, and memory of algorithms. The module evaluates algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability, while also examining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. In this lesson, we focus on cache lookup cost using arrays, hash tables, and trees. After this lesson, learners can:

- Explain why state lookup cost affects the complexity of dynamic programming.
- Analyze the cost of direct access using arrays.
- Distinguish expected cost and worst-case cost of hash tables.
- Determine lookup bounds using balanced search trees and unbalanced trees.
- Choose a cache storage structure based on dense or sparse state domains and ordering requirements.
- Compute total time from the number of states, number of state transitions, and cost per lookup.
- Analyze memory for storing states, keys, results, and initialization cost.

## 1. The cache in dynamic programming

A dynamic programming problem can typically be represented by:

- **State:** describes the portion of the problem to solve, such as position, remaining resources, or a set of parameters.
- **State transition:** how the current state's result is computed from several smaller states.
- **State value:** the computed result, such as minimum cost, number of ways, or maximum value.
- **Base conditions:** values of the smallest states.

In memoization, the cache maps a state key to a computed value. General pseudocode:

~~~text
DP(state):
    if state is a base state:
        return base_value(state)

    if cache contains state:
        return cached value

    answer = combine(DP(next_state) for each transition)
    store answer under state
    return answer
~~~

Each check of whether the cache contains a state or retrieval of a value by key is a lookup operation. Assigning the result is a write or update operation. If the same state is requested from multiple branches, lookup detects the existing result and avoids re-solving that state.

Tabulation typically uses an array or table with deterministic indexing:

~~~text
dp[0] = base_value
for state in increasing_order:
    dp[state] = combine(dp[predecessor] for each predecessor)
~~~

Although there is no explicit cache-check step as in recursion, each read of a state cell is still a storage structure access. Hence, lookup cost analysis applies to both implementation approaches.

## 2. Cost model and number of accesses

Let:

- \(S\): number of distinct states actually computed or stored.
- \(Q\): total number of key lookups, including both hits and misses.
- \(U\): number of result writes or updates.
- \(L(S)\): cost bound of one lookup when the structure stores at most \(S\) keys.
- \(W(S)\): cost bound of one write or update.

A general model for the cache management cost portion is:

\[
T_{\text{cache}}=O(Q\,L(S)+U\,W(S))
\]

In addition, there are computation costs at each state and the cost of iterating over state transitions. If each state has at most \(d\) transitions, the total number of sub-state requests usually does not exceed \(dS\), plus initial calls or other accesses. Then \(Q=O(dS)\).

If \(d\) is constant, the number of lookups is \(O(S)\). However, concluding the total time is \(O(S)\) only holds when the cost per lookup and write is also \(O(1)\) under the model used. If each lookup takes \(O(\log S)\), the lookup portion alone can be \(O(S\log S)\).

In what follows, we assume state values and results have fixed size so we can focus on data structure costs. If keys or results have variable length, the cost of processing them must be included as well.

## 3. Direct lookup using arrays

If states can be mapped directly to an integer index within a contiguous range, an array is the natural choice:

~~~text
if known[state]:
    return dp[state]

answer = solve_subproblems(state)
dp[state] = answer
known[state] = true
return answer
~~~

In the RAM model with an index within valid bounds, reading or writing an array cell costs \(O(1)\). Therefore:

\[
L_{\text{array}}(S)=O(1),\qquad
W_{\text{array}}(S)=O(1)
\]

This is direct access: the cell address is computed from the array base address and the index offset.

### 3.1. Example: Fibonacci sequence

Consider:

\[
F(0)=0,\quad F(1)=1,\quad
F(n)=F(n-1)+F(n-2)
\]

Memoization using an array:

~~~text
Fib(n):
    if n <= 1:
        return n
    if known[n]:
        return dp[n]
    dp[n] = Fib(n - 1) + Fib(n - 2)
    known[n] = true
    return dp[n]
~~~

The states to compute are \(0,1,\ldots,n\), so there are \(S=n+1\) states. Each non-base state performs two sub-state lookups, one result write, and a constant number of operations. Therefore:

\[
Q=O(n),\quad U=O(n)
\]

With \(O(1)\) array access, the total time is:

\[
T(n)=O(n)
\]

Cache memory is \(O(n)\), plus an \(O(n)\) recursion stack in the direct recursive implementation. If using a bottom-up loop, one can keep only the two most recent values and reduce auxiliary memory to \(O(1)\).

### 3.2. Mapping multi-dimensional states

A state can consist of multiple parameters, such as \(dp[i][j]\). If:

\[
0\leq i\leq n,\qquad 0\leq j\leq W
\]

we can use a two-dimensional array of size \((n+1)\times(W+1)\). Accessing one cell costs \(O(1)\) when the number of dimensions is fixed.

If representation via a one-dimensional array is needed, we can map:

\[
\operatorname{index}(i,j)=i(W+1)+j
\]

Each pair \((i,j)\) has a unique index in the range from 0 to \((n+1)(W+1)-1\). Integer multiplication and addition have constant cost in the RAM model with sufficiently wide machine words.

With \(k\) dimensions having bounds \(N_1,\ldots,N_k\), the maximum number of cells is:

\[
N_{\text{cells}}=\prod_{i=1}^{k}N_i
\]

Access remains \(O(1)\) if \(k\) is fixed, yet memory can be very large. Arrays are fast when the state domain is sufficiently small and dense; access speed does not eliminate the cost of allocating the entire domain.

### 3.3. Array initialization cost

Accessing one cell is \(O(1)\), yet initializing an entire array of \(N\) cells usually takes \(O(N)\) time and \(O(N)\) memory. If the algorithm only touches a small fraction of cells, initializing the entire domain can dominate the work.

Techniques such as a generation array allow distinguishing cells computed in the current run without clearing the whole array on every query. However, they require extra memory for markers and proper handling when the generation counter overflows.

## 4. Lookup using hash tables

When the state key is not a contiguous index, a hash table allows storing key–value mappings. A hash function converts a key into a value used to locate the slot or bucket holding the entry.

~~~text
if cache.contains(key):
    return cache.lookup(key)

answer = solve_subproblems(key)
cache.insert(key, answer)
return answer
~~~

With a well-distributed hash function, controlled table load, and keys handled under standard assumptions, the expected lookup cost is:

\[
L_{\text{hash, expected}}(S)=O(1)
\]

Insertion or update cost is also typically \(O(1)\) expected or amortized, depending on the implementation. Hence, if \(Q,U=O(S)\), the cache management portion has expected cost \(O(S)\).

### 4.1. Collisions and the worst case

Two different keys can produce the same hash value. This is called a collision. The table structure must handle collisions, such as via linked lists in each slot (chaining) or probing other positions (open addressing).

If many keys cluster in the same region, a single lookup may have to inspect many entries. For a hash table without worst-case guarantees, lookup cost can reach:

\[
L_{\text{hash, worst}}(S)=O(S)
\]

Therefore, the \(O(1)\) conclusion for hash tables is an expected bound under assumptions on key distribution and table load, not a worst-case guarantee for every input.

Some systems use randomized hash functions or anti-adversarial strategies to strengthen guarantees. When analyzing, one must state the model explicitly: fixed hash function, random hash function, uniform distribution assumption, or non-adversarial input assumption.

### 4.2. Load factor and table resizing

The load factor is commonly defined as:

\[
\alpha=\frac{\text{number of stored keys}}{\text{number of slots or buckets}}
\]

When the load factor becomes too high, collisions typically increase and lookup performance degrades. A dynamic hash table can allocate a larger table and redistribute keys when a load threshold is exceeded.

A single resize can take \(O(S)\) to move the keys. If capacity grows geometrically, the cost of moving data across many insertions can often be amortized to \(O(1)\) per insertion. However, this does not mean every individual insertion takes constant time: an insertion that triggers resizing can still take linear time.

For problems that only perform lookups after the cache has been built, resizing costs may not appear during the read phase. If state computations interleave lookups and insertions, both construction and resizing costs must be accounted for.

### 4.3. State keys must have consistent hashing and equality rules

If a state is a pair \((i,j)\), the hash function must incorporate both components. If two distinct states are treated as equal due to a faulty equality comparator, the cache can return the wrong result and break algorithm correctness.

A key used in a hash table must satisfy these principles:

- Two equal keys must have the same hash value.
- Equality comparison must accurately reflect whether two states share the same meaning.
- Key components must not be mutated after being inserted into the table.
- The encoding must not lose state information.

For instance, joining two integers into a string by direct concatenation can cause ambiguity: pairs \((1,23)\) and \((12,3)\) both become the string 123. An unambiguous delimiter, length encoding, or an arithmetic pairing over a controlled range is required.

## 5. Lookup using search trees

A search tree stores keys in sorted order. When looking up key \(k\), the algorithm compares \(k\) with the key at the current node and moves to the left or right subtree. The number of comparisons depends on tree height.

With a balanced search tree, the height is \(O(\log S)\), so:

\[
L_{\text{balanced tree}}(S)=O(\log S)
\]

Insertion, deletion, and updates also typically have an \(O(\log S)\) bound in balanced trees supporting those operations.

Structures such as red–black trees or AVL trees maintain balanced height after updates. An ordinary binary search tree that does not self-balance can skew into a single chain:

\[
L_{\text{unbalanced tree, worst}}(S)=O(S)
\]

Therefore, when stating that tree lookup has logarithmic cost, one must specify that it is a balanced search tree or has a corresponding height guarantee.

### 5.1. Why use a tree if hash tables are often faster?

Search trees have several advantages:

- Keys are maintained in sorted order.
- One can find the minimum, maximum, or successor element.
- Supports range queries and in-order key traversal.
- An \(O(\log S)\) bound can be guaranteed in the worst case with balanced trees.
- Does not depend on the distribution quality of a hash function in the same way as standard hash tables.

If dynamic programming needs to query states within a range, find the nearest state, or traverse keys in order, a tree can be more suitable than a hash table even though a single search typically has a larger cost factor.

### 5.2. Key comparison cost

The \(O(\log S)\) analysis usually assumes comparing two keys costs \(O(1)\). If keys are strings of length \(L\), a single comparison can cost \(O(L)\) in cases where many characters must be read. Then a balanced tree lookup has bound:

\[
O(L\log S)
\]

Similarly, computing the hash of a string of length \(L\) usually takes \(O(L)\). Thus a hash table does not necessarily have actual \(O(1)\) cost with respect to key length; the expected \(O(1)\) bound is usually understood after the hash value is computed or available and assuming constant key comparison cost.

## 6. Comparing the three cache storage methods

Suppose there are \(S\) distinct states, keys and values have fixed size, the number of lookups is \(Q\), and the number of writes is \(U\).

| Structure | Lookup | Write/update | Main guarantee | Typical memory |
|---|---|---|---|---|
| Direct array | \(O(1)\) | \(O(1)\) | Worst-case in the RAM model | \(O(N)\) cells of the index domain |
| Hash table | \(O(1)\) expected | \(O(1)\) expected/amortized | Depends on hash function, collisions, and table load | \(O(S)\) by key count, plus spare capacity |
| Balanced search tree | \(O(\log S)\) | \(O(\log S)\) | Logarithmic worst-case bound | \(O(S)\) nodes |
| Unbalanced search tree | \(O(h)\), worst \(O(S)\) | \(O(h)\), worst \(O(S)\) | Depends on actual height | \(O(S)\) nodes |

From this, the cache management time portion can be estimated as:

\[
T_{\text{array}}=O(Q+U)
\]

\[
T_{\text{hash}}=O(Q+U)\quad\text{expected}
\]

\[
T_{\text{tree}}=O((Q+U)\log S)
\]

The expressions above do not yet include array initialization cost, hash computation, variable-length key comparisons, node allocation, or state-transition work.

## 7. Dense state domains: arrays are usually the right choice

A state domain is called dense when most accessible states are likely to appear during computation. For example, the path-counting problem on an \(n\times m\) grid has states:

\[
dp[i][j]=\text{number of paths to cell }(i,j)
\]

with \(0\leq i<n\), \(0\leq j<m\). If every cell is examined, we have \(S=nm\) states and can use a two-dimensional array:

~~~text
for i = 0 to n - 1:
    for j = 0 to m - 1:
        if i == 0 and j == 0:
            dp[i][j] = 1
        else:
            from_top = dp[i - 1][j] if i > 0 else 0
            from_left = dp[i][j - 1] if j > 0 else 0
            dp[i][j] = from_top + from_left
~~~

Each cell reads at most two previous cells and writes once. Array access is \(O(1)\), so:

\[
T(n,m)=O(nm),\qquad M(n,m)=O(nm)
\]

If only the current row and previous row need to be kept, memory can be reduced to \(O(m)\) when the traversal order allows. Even so, a full array is usually simple, has good memory locality, and is easy to verify.

## 8. Sparse state domains: hash tables can save memory

A state domain can be huge while only a small fraction of states are actually reached. For example, in a pathfinding problem on a large graph, only a small set of vertices may be reachable from the source. If an array is allocated for all vertices and all parameter combinations, most cells may never be used.

Let \(N\) be the number of encodable states in the entire domain and \(S\) be the number of states actually visited, with \(S\ll N\). Comparing:

- A direct array typically requires \(O(N)\) cells, even when only \(S\) cells are used.
- A hash table typically requires \(O(S)\) data entries, plus spare capacity.
- A balanced tree also requires \(O(S)\) nodes and allows traversing states in order.

With a hash table having expected \(O(1)\) lookup, total cache cost can be \(O(Q+U)\) expected. A balanced tree gives an \(O((Q+U)\log S)\) bound, in exchange for ordering and a clear worst-case bound.

However, “sparse” does not automatically mean a hash table is better. If keys are complex, hashing cost is high, or the actual number of states is close to the full domain, an array can be faster and more compact. One must compare expected state count, initialization cost, and access behavior.

## 9. Example: subset sum with a large sum domain

Given positive integers \(a_1,\ldots,a_n\). We want to know whether a subset with sum \(s\) can be chosen. A common state is:

\[
DP(i,s)=
\begin{cases}
\text{true},&\text{sum }s\text{ can be reached from the first }i\text{ elements}\\
\text{false},&\text{otherwise}
\end{cases}
\]

State transition:

\[
DP(i,s)=DP(i-1,s)\lor DP(i-1,s-a_i)
\]

with the second branch valid only when \(s\geq a_i\).

The base condition is \(DP(0,0)=\text{true}\) and \(DP(0,s)=\text{false}\) for \(s>0\): choosing no elements only reaches sum 0.

If the target sum \(W\) is moderate, a Boolean array of size \((n+1)(W+1)\) gives \(O(1)\) access and \(O(nW)\) memory. Each state has at most two transitions, so the time is \(O(nW)\).

If \(W\) is very large while only a few intermediate sums actually appear, a hash table keyed by the pair \((i,s)\), or a map from \(s\) to values for each layer \(i\), can be used. Memory then depends on the number of reachable states \(S\), not all \(nW\). Expected lookup is \(O(1)\), though with added key construction and hashing overhead.

This example illustrates a design trade-off:

- Small and dense domain: arrays are usually advantageous.
- Large and sparse domain: hash tables can save many cells.
- Need to traverse sums in order or perform range queries: balanced trees can be convenient.

The correct result of dynamic programming does not change with the cache storage structure, provided each key accurately represents one state and reads/writes follow the same state-transition rules.

## 10. Overall cost of memoization

Suppose an algorithm has \(S\) distinct states. Each state, when computed for the first time:

1. Performs a lookup to see if the result already exists.
2. Iterates over at most \(d\) state transitions.
3. Looks up child states.
4. Combines the values.
5. Writes the result into the cache.

If combining and processing each transition costs \(O(1)\), the number of lookups is \(O(dS)\), and the number of writes is \(O(S)\). With a structure having lookup cost \(L(S)\) and write cost \(W(S)\):

\[
T(S)=O(Sd\,L(S)+S\,W(S)+Sd)
\]

If \(d=O(1)\), we have:

- Array: \(O(S)\) after accounting for domain allocation or initialization cost.
- Hash table: \(O(S)\) expected, assuming suitable hashing.
- Balanced tree: \(O(S\log S)\).

If each state has \(d(S)\) transitions, this parameter must be retained:

\[
T(S)=O(Sd(S)L(S)+S W(S))
\]

One should not merely count states and ignore the number of transition edges. A state graph with \(S\) nodes yet many transitions can spend significant time iterating over transitions, even when cache lookup is constant.

## 11. Memoization does not eliminate all repeated cost

The cache prevents recomputing the result of a completed state, but this does not mean all work related to a state happens only once.

For example, a state can be requested from thousands of parent states. Each request still needs a key lookup. If using a balanced tree, all of those lookups can cost \(O(\log S)\). The cache avoids recomputing expensive combinations yet does not remove access cost.

In addition:

- Creating a new key for each call can cost time and memory allocation.
- Hashing a long tuple or string key can take time proportional to key length.
- Comparing two keys in a tree can take time proportional to the number of components.
- Copying large result values can dominate the cost even when key lookup is \(O(1)\).

Thus, a complete model may need to include \(C_{\text{key}}\), \(C_{\text{combine}}\), and \(C_{\text{copy}}\):

\[
T=O\left(
Q(L(S)+C_{\text{key}})+
U(W(S)+C_{\text{copy}})+
\sum_{\text{state}}C_{\text{combine}}
\right)
\]

This is why the same cache structure can behave very differently when keys are small integers versus long strings or complex structures.

## 12. Ensuring correctness of cache keys

A cache is only correct if keys accurately distinguish states with different meanings. If two distinct states map to the same key, one state's result may be returned for the other.

For example, a problem has state \((i,\text{remaining},\text{mode})\). If only \(i\) is used as the key while omitting remaining and mode, two states with the same position but different remaining resources or different modes can be erroneously merged.

A key design must ensure:

- **Completeness:** contains every component that affects the state's result.
- **Stability:** the same state always produces the same key throughout the storage lifetime.
- **Unambiguity:** two distinct states are never encoded into the same key.
- **Comparability:** the data structure can determine key equality or ordering among them.

Hash collisions do not produce wrong results as long as the hash table still checks actual key equality before returning a value. Collisions only increase cost. Conversely, a lossy key encoding can cause correctness bugs, even if the hash table works flawlessly.

## 13. Unvisited, computing, and computed states

In recursion with cycles or general state graphs, merely storing the value after computation completes may not suffice to detect a call returning to a state currently being processed.

A cache may need three states:

| Marker state | Meaning | Action on lookup |
|---|---|---|
| Unvisited | Computation has not started | Start solving the state |
| Computing | Current call has not completed | Detect circular dependency or handle per problem rules |
| Computed | Complete result available | Return the stored result |

In dynamic programming over an acyclic dependency order, such as each sub-state having a smaller index, the computing state will normally not be encountered again along a valid dependency path. For graphs with cycles, termination and cycle semantics must be analyzed separately; simple memoization does not resolve it automatically.

The Boolean value false can also be a valid result. One should not use false alone to represent “uncomputed”, because doing so fails to distinguish a state computed to be false from an unprocessed state. One can use a separate known array, a special sentinel value outside the result domain, or a data type explicitly representing three states.

## 14. Balanced trees, state ordering, and range queries

Some dynamic programming problems need to find the best state within a range of keys, rather than looking up just one exact key. For instance, an algorithm may need the maximum value among states whose parameter \(x\) lies in the interval \([l,r]\).

Arrays can support direct access if the index domain is small; if range queries are needed, they can be combined with specialized structures such as segment trees. Balanced search trees support finding neighboring elements, traversing keys in order, and certain queries with logarithmic bounds, though aggregate queries may require additional information at each node.

One should not confuse a simple balanced search tree with a segment tree or Fenwick tree. A search tree provides key ordering; segment and Fenwick trees store aggregate information over intervals or prefixes. If the problem requires sum, extremum, or merge queries over intervals, the structure must be chosen according to the required operations.

When only exact lookup of a single state is needed and ordering is unnecessary, a hash table is usually the natural choice for sparse domains. When worst-case bounds and ordered queries are needed, a balanced tree is more appropriate.

## 15. Effects of memory locality and practical costs

Two structures with the same theoretical time order can still have different practical running times:

- Arrays store elements contiguously or nearby, usually giving good memory locality.
- Hash tables may access scattered locations and require collision handling.
- Search trees typically traverse many individually allocated nodes, which can cause many non-contiguous memory accesses.

These factors affect the CPU cache, data fetches, and allocation overhead. Notation like \(O(1)\) or \(O(\log S)\) does not fully capture memory latency or constant factors.

When measuring empirically, one should record:

- Number of states computed and number of lookups.
- Cache hit and cache miss rates.
- Table size, number of keys, and load factor.
- Key length or size.
- Initialization, allocation, and structure resizing time.
- Peak memory and bytes stored per state.
- Data structure version, runtime environment, and input size.

For a fair comparison, use the same state set, transition rules, and result computation method. Measuring initialization time and access time separately can help identify which cost component dominates.

## 16. How to choose a cache structure

The following questions can guide the choice:

**Does the state domain have small, contiguous integer indices?** If yes, an array usually provides fast and simple access. Check whether the total number of cells fits in memory.

**Is only a small fraction of the state domain reachable?** A hash table or tree can avoid allocating unused cells. Estimate the actual state count \(S\), not just the full domain size \(N\).

**Are key ordering or range queries needed?** A balanced tree or range-query structure may be more suitable than a hash table.

**Is a worst-case bound required?** Direct arrays and balanced trees have clear lookup bounds in their respective models. Standard hash tables mainly provide expected bounds.

**Are keys expensive to hash or compare?** Consider encoding keys once, using compact integer indices, or caching computed hash values if correctness and key lifetime allow.

**Do states need to be traversed or deleted in order?** A tree can support these operations more conveniently. If only exact lookups and updates are needed, a hash table is usually simpler.

No single structure is best for every problem. The decision depends on state density, access counts, key cost, guarantee requirements, and memory limits.

## 17. Example comparing the three structures on the same state set

Suppose a problem has \(S=100\,000\) distinct states. Each state has at most 3 transitions, and each transition requires looking up a sub-state. Then the number of lookups is bounded by \(Q=O(3S)=O(S)\), and the number of writes is \(U=O(S)\).

- **Array:** if the state domain has roughly 100,000 valid indices, access and write work is \(O(S)\), but the entire domain must be allocated and potentially initialized.
- **Hash table:** if storing only visited states, memory scales with \(S\) keys and expected access time is \(O(S)\) for the entire run. Hashing, collision, and resizing costs must be included.
- **Balanced tree:** each lookup or write has an \(O(\log S)\) bound, so the cache management portion has an \(O(S\log S)\) bound. In return, keys are kept ordered and the bound does not depend on hash distribution.

With \(S=100\,000\), \(\log_2 S\) is approximately 17. This number suggests the number of comparison levels in a balanced tree, though it is not an exact prediction of real-world time: each level also involves node fetching, key comparison, and control branching. A hash table may take fewer steps on average, yet performance depends on load and hash function quality.

This example does not conclude which structure is always faster. It shows that asymptotic bounds and auxiliary costs must be considered together.

## 18. Procedure for analyzing cache lookup cost

When analyzing a dynamic programming algorithm, perform the following steps:

1. Identify all components that make up a state.
2. Count or bound the number of distinct states \(S\).
3. Count how many times a state is requested, i.e., the number of lookups \(Q\).
4. Count the number of writes or updates \(U\).
5. Identify the cache storage structure and corresponding lookup and write bounds.
6. Account for initialization, resizing, key construction, hashing, and comparison costs if significant.
7. Calculate memory for keys, values, computed markers, and spare capacity.
8. Add the cost of iterating over state transitions and computing values.
9. Distinguish expected bounds from worst-case bounds.
10. Verify with empirical measurement when implementation choices need comparison.

A useful general expression is:

\[
T=O(Q\,L(S)+U\,W(S)+C_{\text{transitions}}+C_{\text{init}})
\]

Where \(C_{\text{transitions}}\) is the cost of traversing and processing state transitions, and \(C_{\text{init}}\) is the cost of initializing the storage structure. This expression helps avoid concluding complexity solely from the number of states.

## 19. Common mistakes

- **Assuming memoization makes every operation \(O(1)\).** The cache only avoids recomputing states; lookups still have a cost.
- **Equating the number of states with the number of lookups.** A state can be requested from multiple parent states.
- **Calling hash tables \(O(1)\) in all cases.** The standard bound is expected and depends on assumptions about collisions, hash functions, and load factor.
- **Calling every search tree \(O(\log S)\).** An unbalanced tree can have height up to \(S\).
- **Ignoring array initialization cost.** \(O(1)\) per-cell access does not mean allocating and initializing the whole table is \(O(1)\).
- **Allocating an array for a very sparse domain.** Memory may be proportional to the entire domain \(N\) instead of the actual number of states \(S\).
- **Using keys missing components.** Two different states may be merged and return wrong results.
- **Ignoring hashing or comparison costs for long keys.** \(O(1)\) usually assumes fixed-size keys.
- **Using a result value as the uncomputed sentinel.** A valid result may coincide with the sentinel value.
- **Forgetting hash table resizing costs.** A single insertion can take \(O(S)\), even though amortized insertion cost can be \(O(1)\).
- **Measuring only time without measuring memory.** One structure may be faster while using much space or allocating many objects.

## 20. Self-practice exercises

**Exercise 1.** A dynamic programming algorithm has \(S\) states. Each state performs at most 4 sub-state lookups and writes the result once. If an array with \(O(1)\) access is used, give the time bound for the cache management portion, ignoring value computation cost.

**Answer hint:** There are \(Q=O(4S)=O(S)\) lookups and \(U=O(S)\) writes. Each operation is \(O(1)\), so the cache management portion is \(O(S)\), excluding array initialization if the domain has many unused cells.

**Exercise 2.** The same problem above uses a balanced search tree. How does the bound for the cache management portion change?

**Answer hint:** Each lookup and write has an \(O(\log S)\) bound. With \(O(S)\) operations, the total is \(O(S\log S)\). The tree provides a logarithmic worst-case bound and maintains key ordering.

**Exercise 3.** A domain has \(N=10^8\) possible states, yet only \(S=10^4\) states are visited. Why can a hash table save memory compared to a direct array? State one limitation of that choice.

**Answer hint:** An array requires space proportional to \(N\), whereas a hash table only stores visited keys so memory scales with \(S\) plus spare capacity. A limitation is that lookups only have an expected \(O(1)\) bound under standard models; collisions or keys expensive to hash can increase cost.

**Exercise 4.** A DP state is the tuple \((i,j,\text{mode})\). A programmer uses only \(i\) as the cache key. Explain the error that can occur.

**Answer hint:** Two states with the same \(i\) but different \(j\) or mode may have different results. Using \(i\) alone as the key causes the cache to merge non-equivalent states and can return wrong results. The key must contain every component affecting the state value.

## Conclusion

Cache lookup cost is a real component of dynamic programming complexity. Arrays provide \(O(1)\) direct access when states map into a small index domain; hash tables provide expected \(O(1)\) lookup when the hash function and table load are appropriate; balanced search trees provide an \(O(\log S)\) bound and support key ordering. To choose the right structure, one must count both the number of states and the number of lookups, considering domain density, key size, initialization cost, and memory. A cache only guarantees correctness when keys encode the complete state and accurately distinguish cases with different results.
