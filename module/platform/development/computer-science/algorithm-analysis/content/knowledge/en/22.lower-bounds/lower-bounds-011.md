# Time-space lower bounds and tradeoff forms

When analyzing an algorithm, running time and memory are usually viewed as two resources to optimize simultaneously. One solution may use extra memory to store intermediate results and avoid recomputation; another solution may reduce memory by processing in parts or recomputing discarded values. These choices create **time–space tradeoffs**.

However, there is no universal rule that halving memory doubles time, or that the product of time and space always has a fixed lower bound. The exact relationship depends on the problem, computation model, how memory is measured, and assumptions about data access. A lower bound is only meaningful when clearly stating the model and proving every algorithm in that model must pay at least the stated cost.

This lesson develops how to read and prove time–space lower bounds; distinguishes auxiliary memory from input and output memory; uses decision trees and state counting to derive bounds; and then examines choices of storage, recomputation, preprocessing, streaming, dynamic programming, pebbling, and external-memory I/O. Examples also show when increasing memory genuinely reduces time and when two algorithms have different memory usage yet the same time order.

This lesson belongs to the **Lower Bounds** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also studies lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. Therefore, every conclusion here must be tied to input size, operation model, and the resources being measured.

## 1. Two resources and how to measure them

Suppose the input has size \(n\). We usually denote:

- \(T(n)\): number of computation steps or running time in the chosen model.
- \(S(n)\): amount of memory used in the chosen model.

These two functions describe two different aspects of the same algorithm.

### 1.1. Running time

In the RAM model, basic operations such as reading a machine word, comparing two fixed-length keys, or performing arithmetic on machine words are counted as one step. Then \(T(n)\) is the number of operations in the model.

In practice, wall-clock time also depends on:

- CPU speed and number of cores.
- Cache, main memory, and access latency.
- Operating system, scheduling, and system load.
- Data size, data distribution, and branch behavior.
- Disk read/write cost or network data transfer.

Therefore, bounds in the RAM model do not always accurately predict seconds on a specific machine. They help compare growth rates when \(n\) is large.

### 1.2. Auxiliary space

Auxiliary space is the memory an algorithm uses beyond the region holding the input, according to problem conventions.

One must clearly state whether the following are counted:

- Auxiliary arrays or data structures.
- Recursion call stack.
- I/O buffers.
- Memory for storing intermediate results.
- Output memory.
- Memory allocated by libraries or runtime.

For example, an in-place sorting algorithm usually does not count the input array storage in auxiliary memory. Yet if a function creates a copy of the array before sorting, that copy must be counted.

### 1.3. Bits, words, and element count

Memory can be measured in:

- **Bits:** basic unit of information.
- **Words:** machine words of \(w\) bits.
- **Number of cells or elements:** usually used when each element has fixed size.

If an algorithm stores \(n\) integers of width \(w\) bits, the storage amount is \(nw\) bits, equivalent to \(n\) words if one word holds one such integer.

When \(w\) depends on \(n\), one should not equate \(O(n)\) words with \(O(n)\) bits. For example, an index in range \(0,\ldots,n\) needs \(\Theta(\log n)\) bits, so \(n\) indices need \(\Theta(n\log n)\) bits.

### 1.4. Worst-case, average-case, and expected

A statement about time or space must specify the guarantee type:

- **Worst-case:** largest over all inputs of size \(n\).
- **Average-case:** average over a specified input distribution.
- **Expected:** expectation over the algorithm's random choices, possibly with a fixed input.
- **High-probability:** bound holding with probability at least \(1-\delta\) under the random model.

One cannot directly compare the worst-case bound of one algorithm with the expected bound of another without explaining the difference.

## 2. Lower bounds are statements about a model

A time lower bound has the form:

\[
T(n)=\Omega(f(n)).
\]

It states that every algorithm correctly solving the problem in the stated model requires at least an amount of work proportional to \(f(n)\), when \(n\) is sufficiently large.

A space lower bound has the form:

\[
S(n)=\Omega(g(n)).
\]

It states that every algorithm in the model must retain at least an amount of information corresponding to \(g(n)\) during computation or at a mandatory stage.

### 2.1. Questions to answer before proving

A lower bound proof needs to clarify:

1. **Problem:** what exactly must be answered?
2. **Model:** comparison tree, RAM, streaming, external memory, branching program, or another model?
3. **Input:** does size \(n\) measure elements, bits, or words?
4. **Output:** is output memory counted in \(S(n)\)?
5. **Algorithm:** deterministic or randomized?
6. **Guarantee:** worst-case, average-case, or expected?
7. **Resource:** comparisons, RAM steps, memory bits, I/Os, or memory accesses?

If the model changes, the lower bound can change. A bound in the comparison model does not necessarily apply to algorithms using direct arithmetic on integer keys.

### 2.2. A lower bound is not the time of one implementation

If a program takes \(5n\log n\) operations, that is an upper bound for that program in the measurement model. It does not prove every algorithm needs \(\Omega(n\log n)\).

Conversely, proving \(\Omega(n\log n)\) for the problem in the comparison model does not mean every concrete program runs in exactly \(n\log n\) steps. It only rules out algorithms of smaller order in that model.

### 2.3. Lower and upper bounds form a bracket

If we have:

\[
T(n)=\Omega(f(n))
\]

for all algorithms in the model and construct an algorithm with:

\[
T(n)=O(f(n)),
\]

then the bounds match:

\[
T(n)=\Theta(f(n)).
\]

The same argument applies to space. A time–space tradeoff is usually understood as the set of feasible \((T,S)\) pairs, where improving one resource may cause the other resource to increase.

## 3. Pareto frontier of algorithms

Each algorithm yields a cost pair:

\[
(T(n),S(n)).
\]

An algorithm is dominated if there is another algorithm using no more time and no more memory, while being strictly better in at least one resource.

Non-dominated algorithms form the Pareto frontier. There is no single best algorithm for all objectives when cost pairs trade off against each other.

For example, for a static query problem:

| Option | Preprocessing | Index memory | Cost per query |
|---|---:|---:|---:|
| Linear scan | Negligible | \(O(1)\) aux | \(O(n)\) |
| Sorted array | \(O(n\log n)\) | \(O(n)\) | \(O(\log n)\) |
| Hash table | \(O(n)\) expected | \(O(n)\) | \(O(1)\) expected |
| Direct-address table on small domain | \(O(U+n)\) | \(O(U)\) | \(O(1)\) worst-case |

Here \(U\) is the key-domain size. Which option is suitable depends on query count, key domain, memory limits, and worst-case versus expected requirements.

### 3.1. Distinguishing one-time cost and repeated cost

If there are \(q\) queries after building an index, total cost has the form:

\[
T_{\text{total}}(n,q)
=
T_{\text{preprocess}}(n)
+
q\,T_{\text{query}}(n).
\]

An index costing extra memory and preprocessing can pay off when \(q\) is large. If there is only one query, index construction cost may not be recouped.

Thus, tradeoffs must consider the entire data usage lifecycle, not just a single isolated operation.

## 4. Sorting lower bound via decision trees

A classic example of a time lower bound is comparison-based sorting.

Suppose there are \(n\) distinct keys and the algorithm may learn order relations only through pairwise key comparisons.

### 4.1. Each comparison has at most three outcomes

A comparison between \(a_i\) and \(a_j\) can yield:

- \(a_i<a_j\).
- \(a_i>a_j\).
- \(a_i=a_j\).

With distinct keys, the equality branch does not occur. Each node of the decision tree has at most two useful branches.

### 4.2. Leaf count must be large enough

There are \(n!\) different orders of \(n\) distinct keys. A correct sorting algorithm must distinguish all these orders, because each order leads to a different output permutation.

Therefore, the decision tree needs at least \(n!\) leaves.

A binary tree of height \(h\) has at most \(2^h\) leaves. Thus:

\[
2^h\ge n!.
\]

Taking logarithms:

\[
h\ge\log_2(n!).
\]

By Stirling's formula:

\[
\log_2(n!)
=
n\log_2 n-\Theta(n).
\]

Hence:

\[
\boxed{
T(n)=\Omega(n\log n)
}
\]

comparisons in the worst case.

### 4.3. What does this lower bound say about memory?

The decision tree proof above is a lower bound on comparison count. It does not automatically give a lower bound on auxiliary memory.

An algorithm can use very little memory and still require \(\Omega(n\log n)\) comparisons. For example, heapsort uses \(O(1)\) auxiliary memory in the in-place sorting model and takes \(O(n\log n)\) time.

Merge sort usually uses \(O(n)\) auxiliary memory and takes \(O(n\log n)\) time.

Two algorithms have different memory usage yet the same time order. This is an example showing not every difference in space creates a difference in time order.

### 4.4. When does the comparison bound not apply?

If keys are integers in a small range, an algorithm can use key values as indices or exploit bit representations. Counting sort takes \(O(n+U)\) time and \(O(U)\) memory, where \(U\) is the value-range size.

This does not contradict \(\Omega(n\log n)\), because counting sort does not belong to the model where order is learned solely through comparisons.

## 5. Space lower bounds via state counting

One way to prove a memory lower bound is counting the states an algorithm must distinguish.

Suppose an algorithm has only \(s\) bits of working memory. Then it has at most:

\[
2^s
\]

distinct memory states.

If the problem requires distinguishing \(N\) cases without being able to merge two cases into the same state, we must have:

\[
2^s\ge N.
\]

Hence:

\[
\boxed{s\ge\log_2N.}
\]

This is the state-counting principle. It is commonly used for streaming, communication, data structures, and problems needing to retain enough information to answer future queries.

### 5.1. Example: storing a set to answer membership queries

Consider the key domain:

\[
[U]=\{1,2,\ldots,U\}.
\]

The algorithm reads a stream containing a set \(A\) of exactly \(n\) distinct elements. After reading, the algorithm receives a query \(x\) and must answer exactly:

\[
x\in A\;?
\]

Suppose the algorithm is only allowed to read the stream once before receiving the query; afterward it must answer from the memory state currently held.

There are:

\[
\binom Un
\]

subsets of size \(n\) that can be the input.

### 5.2. Why do two different sets need two different states?

Take two different sets \(A\ne B\). Then there exists an element \(x\) in the symmetric difference:

\[
x\in A\triangle B.
\]

Without loss of generality, suppose \(x\in A\) yet \(x\notin B\).

If at the end of the stream-reading phase the algorithm has the same memory state for \(A\) and \(B\), upon receiving the same query \(x\), it must execute the same behavior and return the same answer.

Yet the correct answers must differ:

- For \(A\), the answer is yes.
- For \(B\), the answer is no.

Contradiction with the exactness requirement. Thus each set must lead to a separate state.

### 5.3. Deriving the bit-count lower bound

At least \(\binom Un\) states are needed, so:

\[
2^s\ge\binom Un.
\]

Therefore:

\[
\boxed{
s\ge\log_2\binom Un
}
\]

bits.

When \(U\) is significantly larger than \(n\), one can use the bound:

\[
\log_2\binom Un
=
\Omega\left(n\log\frac Un\right).
\]

This is a lower bound for one-pass, deterministic, exact algorithms that must answer arbitrary membership queries after reading the set.

### 5.4. Limits of the conclusion

This bound relies on a specific model:

- The set is read before the query.
- The algorithm has only one reading pass.
- The query can be any element in the domain.
- The answer must be exact.
- Memory state is the sole carrier of information from the reading phase to the query phase.

If re-reading the input, storing data in external memory, answering with error probability, or restricting the query set is allowed, the problem changes and the bound must be re-proved.

One must not take a bound of the exact streaming model and apply it unchanged to algorithms with multiple passes or external memory.

## 6. Storage versus recomputation tradeoffs

One of the most fundamental tradeoff mechanisms is storing intermediate results to avoid recomputation.

### 6.1. Recomputation

If a value can be computed from input data at cost \(c\), the algorithm can avoid storing it. Whenever needed, the algorithm recomputes it.

Advantages:

- Reduces storage memory.
- Reduces state-management overhead.
- Can improve implementation simplicity.

Disadvantages:

- Increases number of computations.
- Can repeat the same work many times.
- Can increase input data accesses.

### 6.2. Storing results

If computed values are stored, later accesses can use them directly.

Advantages:

- Avoids recomputation.
- Reduces time for repeated queries.
- Can reduce I/O if data is already in fast memory.

Disadvantages:

- Consumes memory.
- Has write and lookup costs.
- Needs validity management when input changes.
- Can increase cache pressure or cause memory fragmentation.

### 6.3. Memoization

Memoization stores the result of a function by input key. When called again with the same key, the algorithm returns the stored result.

~~~text
MEMOIZED_FIB(n):
    if n <= 1:
        return n

    if memo[n] exists:
        return memo[n]

    memo[n] = MEMOIZED_FIB(n - 1) + MEMOIZED_FIB(n - 2)
    return memo[n]
~~~

For Fibonacci, direct recursion recomputes many subvalues. Memoization computes each \(F(i)\) only once:

- Time: \(O(n)\).
- Table memory: \(O(n)\).
- Recursion stack: \(O(n)\).

This is a clear example of using extra space to reduce time from exponential growth to linear.

### 6.4. Iterative computation without a table

Fibonacci can be computed with two variables:

~~~text
FIB_ITERATIVE(n):
    if n <= 1:
        return n

    prev = 0
    curr = 1

    for i = 2 to n:
        next = prev + curr
        prev = curr
        curr = next

    return curr
~~~

This algorithm has:

- Time: \(O(n)\) arithmetic additions.
- Auxiliary memory: \(O(1)\) integers.

If counting bit length of the result, the \(n\)-th Fibonacci integer has \(\Theta(n)\) bits. Then the bit-complexity model must count arithmetic cost on large numbers; the notation \(O(n)\) machine-word additions no longer fully describes actual time. Memory to hold two large numbers is also \(\Theta(n)\) bits, despite having only two variables.

This is an example showing space conclusions depend on the unit of measurement.

## 7. Dynamic programming: reducing time and optimizing memory

Dynamic programming usually stores solved subproblems. The DP table avoids repeated computation, yet can occupy much memory.

### 7.1. Longest common subsequence problem

Given two strings of lengths \(m\) and \(n\). Let \(L[i][j]\) be the length of the longest common subsequence of the two prefixes of lengths \(i\) and \(j\).

Formula:

\[
L[i][j]=
\begin{cases}
0,&i=0\text{ or }j=0,\\
L[i-1][j-1]+1,&x_i=y_j,\\
\max(L[i-1][j],L[i][j-1]),&x_i\ne y_j.
\end{cases}
\]

The table has \((m+1)(n+1)\) cells. Computing each cell once gives:

- Time: \(O(mn)\).
- Table memory: \(O(mn)\).

### 7.2. Need only length: using two rows

To compute row \(i\), we only need:

- The previous row \(i-1\).
- The value just computed to the left in the current row.

Therefore two rows can be kept:

~~~text
LCS_LENGTH(x, y):
    if length(x) < length(y):
        swap(x, y)

    prev[0..length(y)] = 0
    curr[0..length(y)] = 0

    for i = 1 to length(x):
        curr[0] = 0

        for j = 1 to length(y):
            if x[i] == y[j]:
                curr[j] = prev[j - 1] + 1
            else:
                curr[j] = max(prev[j], curr[j - 1])

        swap(prev, curr)

    return prev[length(y)]
~~~

Time remains:

\[
O(mn),
\]

yet auxiliary memory drops to:

\[
O(\min(m,n)).
\]

We exploited the dependency structure of the recurrence to discard old rows no longer needed.

### 7.3. Why cannot we always discard the table and still trace back?

If the actual longest common subsequence must be returned, we must know the choices leading to the solution. The full table or traceback information may require extra memory.

One can use Hirschberg's algorithm to recover an LCS in:

- Time \(O(mn)\).
- Auxiliary memory \(O(\min(m,n))\), excluding the output string and recursion stack overhead at an appropriate level.

The idea is divide and conquer, computing middle rows and reconstructing the solution across subproblems. We save memory by recomputing some information across recursion levels instead of keeping the whole table.

### 7.4. Comparison table

| Goal | Time | Auxiliary memory |
|---|---:|---:|
| Compute LCS length via full table | \(O(mn)\) | \(O(mn)\) |
| Compute length via two rows | \(O(mn)\) | \(O(\min(m,n))\) |
| Recover an LCS via Hirschberg | \(O(mn)\) | \(O(\min(m,n))\) auxiliary, excluding output |

This is a structured tradeoff: knowing which states a recurrence needs allows discarding most memory while preserving time order.

## 8. Preprocessing and indexing: trading memory to reduce query time

When data is queried multiple times, memory can be used to store a structure making queries faster.

### 8.1. Linear scan

Given an unsorted array of \(n\) elements. Checking whether key \(x\) exists via linear scan:

- Time per query: \(O(n)\).
- Auxiliary memory: \(O(1)\).

If there are \(q\) independent queries:

\[
T_{\text{total}}=O(qn).
\]

### 8.2. Sorting and binary search

Sort the array once:

- Preprocessing: \(O(n\log n)\).
- Auxiliary memory: depends on sorting algorithm.
- Each query: \(O(\log n)\).

Total time:

\[
O(n\log n+q\log n).
\]

The sorted array uses \(O(n)\) memory for the data, while counting auxiliary memory separately depends on the sorting method.

### 8.3. Hash tables

A hash table can give \(O(1)\) expected query time under appropriate assumptions on the hash function and table load.

- Construction: \(O(n)\) expected in standard models.
- Memory: \(O(n)\).
- Query: \(O(1)\) expected.
- Worst-case: can be \(O(n)\) if many keys fall into the same collision region.

Additional memory is used to reduce query time, yet expected guarantees differ from worst-case guarantees.

### 8.4. Direct-address tables

If keys are integers in range \(0,\ldots,U-1\), we can use a marker array:

- Initialization: \(O(U)\).
- Inserting keys: \(O(n)\).
- Query: \(O(1)\) worst-case.
- Memory: \(O(U)\).

When \(U\) is small, this is an efficient choice. When \(U\) is very large relative to \(n\), memory can be wasted.

The tradeoff here depends on density:

\[
\text{density}=\frac nU.
\]

No option is best without knowing \(n\), \(U\), and query count.

## 9. Streaming: small memory and number of passes

In the streaming model, the input arrives sequentially and the algorithm is usually allowed to keep only a small amount of state.

Main options:

- One pass, small memory.
- Multiple passes, small memory yet costly I/O time.
- One pass, storing much state to answer multiple queries.
- Saving data to external memory to process later.

### 9.1. Single pass and multiple passes

A single-pass algorithm must decide which state to retain when old data cannot be re-read.

A multi-pass algorithm can use the first read to compute summary information, and later passes to verify or compute details. In return, it must scan data multiple times.

If input size is \(N\) elements and each pass reads all data, \(p\) passes generate at least \(pN\) element reads, excluding processing cost.

### 9.2. Approximation can reduce memory

Some problems do not need exact results. Examples:

- Approximately counting distinct elements.
- Frequency estimation.
- Estimating counts or moments.
- Finding an approximate median.

An algorithm can use sketches or probabilistic structures smaller than the original data. In return, results have controlled error or failure probability.

When comparing an approximate algorithm with an exact algorithm, result quality must be included in the criteria, not just time and memory.

### 9.3. Streaming lower bounds and model conditions

The state-counting bound earlier showed that an exact, single-pass streaming algorithm for the membership problem can require:

\[
\Omega\left(\log\binom Un\right)
\]

bits.

If multiple passes, restricted queries, or probabilistic error are permitted, the required number of states can change. Lower bounds must match the exact model the application actually uses.

## 10. Pebble game: modeling storage and recomputation

An abstract way to analyze time–space tradeoffs is viewing an algorithm as a computation dependency graph.

- Each node is an intermediate value to compute.
- Edge \(u\to v\) means value \(u\) is needed to compute \(v\).
- A pebble on a node indicates the value is currently held in memory.
- Placing a pebble on a node corresponds to computing that value.
- Removing a pebble corresponds to freeing memory.

In the pebble game, the maximum number of pebbles models memory volume; the number of placements or operations can reflect computational work, depending on the game variant.

### 10.1. Store value or recompute?

If a node has multiple child nodes using it, we have two choices:

1. Keep the value after computing it for reuse.
2. Discard the value to save memory, then recompute when another branch needs it.

The first choice increases peak space; the second choice can increase computation count.

### 10.2. Example DAG with shared node

~~~text
       a
      / \
     b   c
      \ /
       d
~~~

If both \(b\) and \(c\) need \(a\), we can compute \(a\) once and keep it until both branches finish using it. If discarding \(a\) after the first branch, the later branch must recompute it.

For large dependency graphs, deciding when to store and free intermediate values can significantly affect both peak memory and total work.

### 10.3. Pebbling is not a universal formula

Variants of the pebble game have different rules, such as:

- Standard pebbles.
- Black or white pebbles.
- Rules for placing and deleting pebbles.
- Allowing or disallowing recomputation.
- Whether the goal is reaching an output node or computing the entire graph.

A pebbling bound must state the specific variant. One cannot convert pebble counts of one model into memory bytes of every program without a clear state mapping.

## 11. Tradeoffs in recursive computation

Recursion usually uses a stack to store the state of unfinished calls. Memory can be reduced by switching to iteration or using memory-reuse techniques.

### 11.1. Recursion depth

If each call spawns a child call and maximum depth is \(n\), the stack can use \(O(n)\) memory.

For example, direct recursive Fibonacci has depth \(O(n)\), even though the number of calls grows exponentially.

### 11.2. Converting recursion to iteration

If a problem can be expressed via sequentially updated state, a loop can keep fewer variables.

Fibonacci is an example:

- Direct recursion: exponential time, \(O(n)\) stack.
- Memoization: \(O(n)\) time, \(O(n)\) table, \(O(n)\) stack.
- Iteration: \(O(n)\) additions, \(O(1)\) auxiliary variables.

This conversion changes both time and memory by avoiding repeated calls and reducing retained state.

### 11.3. Tail recursion

Some languages or compilers support tail-call optimization, allowing stack frames to be reused. Not every environment guarantees this optimization.

When analyzing space, one must know whether the language and runtime optimize tail calls. One should not default to assuming every tail-recursive function uses \(O(1)\) stack.

## 12. Tradeoffs in sorting

Sorting is a good example to see how data model and key type affect lower bounds.

### 12.1. Heapsort and merge sort

| Algorithm | Worst-case time | Typical auxiliary memory |
|---|---:|---:|
| Heapsort | \(O(n\log n)\) | \(O(1)\) |
| Array-based merge sort | \(O(n\log n)\) | \(O(n)\) |
| Quicksort | \(O(n^2)\) worst-case, \(O(n\log n)\) expected under suitable pivot model | Typically \(O(\log n)\) expected stack, can be \(O(n)\) worst-case if uncontrolled |

In the comparison model, every exact worst-case sorting algorithm requires \(\Omega(n\log n)\) comparisons. Heapsort and merge sort match this bound yet have different memory usage.

### 12.2. Counting sort

If integer keys belong to range \(0,\ldots,U-1\), counting sort can count occurrences of each key:

- Time: \(O(n+U)\).
- Auxiliary memory: \(O(U)\), or plus output region depending on variant.

When \(U=O(n)\), time can be \(O(n)\). This is not a way to beat the comparison sorting lower bound; the algorithm uses key-domain information and direct-access operations.

### 12.3. Takeaway

One should not say "using more memory always makes sorting faster." One must ask:

- Comparison model or integer model?
- Do keys have a small domain?
- Must the input be preserved?
- Does auxiliary memory count the output region?
- Is the time guarantee worst-case or expected?

## 13. Cache memory and memory hierarchy

In modern computers, not every byte of memory has the same access cost.

A program can have the same number of RAM operations yet different actual running times due to cache misses, non-sequential access, or memory pressure.

### 13.1. Storing more can slow things down

A large lookup table can reduce computations yet worsen data access locality. If the table does not fit in cache, main-memory access time can dominate.

A smaller data structure might recompute partially yet have better locality and run faster on real machines.

### 13.2. Cache and blocks

In a simple cache model, data is transferred in blocks of \(B\) elements. Algorithms with good locality can reduce block transfers.

Therefore, time analysis counting only operations can overlook data-movement cost. For large data, I/O or cache complexity should also be considered.

### 13.3. Trading memory to reduce I/O

A larger buffer can coalesce many small operations into one block read/write operation. It increases buffer memory yet reduces I/O count.

However, too large a buffer can take memory from other processes or shrink space left for cache. Choosing buffer size is an environment-dependent optimization problem.

## 14. External memory: I/O time and internal memory

When data is larger than RAM, disk read/write cost usually matters more than CPU operations.

The external-memory model typically uses:

- \(N\): number of data elements.
- \(M\): number of elements that fit in internal memory.
- \(B\): number of elements transferred in one I/O block.
- \(M/B\): number of blocks that can be held in internal memory.

An I/O operation transfers one block between external memory and internal memory.

### 14.1. Sequential scan

Reading all \(N\) elements by blocks takes:

\[
\Theta\left(\frac NB\right)
\]

I/Os, assuming \(N\) is divisible by \(B\) for simplicity.

### 14.2. External sorting

In the standard comparison-based external memory model, when internal memory holds \(M\) elements and each block has \(B\) elements, the number of I/Os to sort \(N\) elements has optimal asymptotic order:

\[
\boxed{
\Theta\left(
\frac NB
\log_{M/B}\frac NB
\right)
}
\]

in the standard parameter regime, when ratios are meaningful and \(M\) is sufficiently large relative to \(B\).

External merge sort achieves this order by:

1. Reading chunks fitting in internal memory and sorting them.
2. Writing sorted runs out to disk.
3. Merging multiple runs per pass using buffers.
4. Repeating until one sorted sequence remains.

Increasing internal memory \(M\) allows merging more runs in a single pass, reducing passes and I/Os. This is a time–space tradeoff clearly expressed in the I/O model.

### 14.3. Why separate I/O from CPU time?

An algorithm with few comparisons yet random disk reads can be slower than an algorithm performing more comparisons yet scanning sequentially.

For large data, reporting both operation count and I/O count helps explain performance more accurately.

## 15. Parallel algorithms: memory and time

In parallel algorithms, running time depends on the number of processors and data-sharing capability.

Some commonly used quantities:

- \(W\): total work, i.e., number of operations summed over all processors.
- \(D\): depth or span, i.e., length of the longest dependency path.
- \(P\): number of processors.
- \(T_P\): running time on \(P\) processors.

A basic bound:

\[
T_P\ge\max\left(\frac WP,D\right).
\]

Memory can grow when multiple tasks run concurrently because each task needs its own state and buffers.

### 15.1. Splitting work

If \(P\) increases, time can decrease down to the span limit, yet temporary memory regions or active data can increase.

### 15.2. Sharing versus duplicating data

- Sharing common structures reduces total memory yet can cause synchronization contention.
- Duplicating data per task increases memory yet reduces contention and improves locality.
- Unsynchronized sharing can cause data corruption without write control.

Tradeoffs must consider work, span, memory, synchronization, and data-transfer cost.

## 16. Time and space lower bounds can be independent

A problem can have a strong time lower bound without a corresponding space lower bound, or vice versa.

For example:

- Comparison sorting has an \(\Omega(n\log n)\) comparison lower bound, yet heapsort uses only \(O(1)\) auxiliary memory.
- Exact streaming membership has a space lower bound by state count, even though CPU steps per element can be small.
- A computation can use little memory by re-scanning input multiple times, yet increase time or I/O.

Therefore, each bound must be proved with an appropriate argument. Do not deduce a space bound from a time bound without a theorem linking them.

## 17. There is no universal time–space product

Sometimes we see statements of the form:

\[
T(n)\cdot S(n)\ge f(n).
\]

This is a **time–space product bound**. Such a bound can hold for a specific problem and model, yet is not a universal law of all algorithms.

### 17.1. Why cannot there be one product for all problems?

Consider the problem of summing \(n\) fixed-width integers:

~~~text
SUM(A):
    total = 0

    for x in A:
        total = total + x

    return total
~~~

In the RAM model with machine words large enough to hold the sum under simple assumptions, the algorithm uses:

- Time \(O(n)\).
- Auxiliary memory \(O(1)\).

If one claims every problem needs \(T(n)S(n)=\Omega(n^2)\), this example refutes that statement.

A product lower bound can apply only after specifying a concrete problem, model, and measurement method.

### 17.2. Product bounds depend on the model

A time-space theorem may depend on:

- Branching program or decision graph.
- Width of the program.
- Number of input reads.
- Random versus sequential access.
- Number of state bits.
- Deterministic versus randomized guarantee.
- Result exactness.

If a paper states \(T\cdot S=\Omega(f(n))\), look for the model definition section before applying the result.

### 17.3. Separating bits and words

A bound of the form:

\[
T\cdot S=\Omega(n^2)
\]

may use \(S\) measured in bits, whereas another source measures \(S\) in words. If a word has \(\Theta(\log n)\) bits, the two statements differ by a \(\log n\) factor, which can affect the asymptotic order.

Do not compare bounds when memory units are not unified.

## 18. Techniques for proving lower bounds

### 18.1. Counting outcomes or states

Count the number of input cases or outcomes an algorithm must distinguish. If each state distinguishes only a finite number of cases, deduce the minimum number of bits.

### 18.2. Decision trees

Use the branching factor of each test and the required number of leaves to distinguish inputs. Tree height bounds give time bounds.

### 18.3. Adversary arguments

The adversary answers queries so that the algorithm cannot yet rule out many possibilities. We prove the algorithm is forced to ask enough questions or read enough information.

### 18.4. Problem reductions

If problem \(A\) can be solved by calling an algorithm for problem \(B\) with small overhead, a lower bound of \(A\) can imply a lower bound for \(B\) in the appropriate direction.

One must clearly describe input transformation, call count, and additional costs.

### 18.5. Information and entropy

If an algorithm must distinguish \(N\) equiprobable cases, at least:

\[
\log_2N
\]

bits of information are needed in a state capable of distinguishing those cases.

Entropy arguments can extend to non-uniform distributions, yet require specifying random variables and the type of information measured.

### 18.6. Pebbling and dependency graphs

If the output depends on many intermediate values, a dependency graph can help prove the minimum number of simultaneously held states or recomputations.

## 19. Tradeoffs in algorithm design: how to decide

When there are multiple options, determine the objective first:

- Response time of a single query?
- Total time for multiple queries?
- Peak memory?
- Average memory?
- I/O cost?
- Latency or throughput?
- Required accuracy or allowable error?

Then tabulate costs under the same model.

### 19.1. Example of choosing by query count

Suppose there is an array of \(n\) elements and \(q\) search queries.

Linear scan:

\[
T_1(n,q)=O(qn),\qquad S_1(n)=O(1).
\]

Sort then binary search:

\[
T_2(n,q)=O(n\log n+q\log n),
\]

with auxiliary memory depending on the sorting algorithm.

If \(q\) is small, linear scan may suffice. If \(q\) is large, preprocessing can reduce total time considerably.

The break-even point depends on constant factors, sorting cost, query distribution, and whether data changes.

### 19.2. Frequently changing data

If the array changes after each query, the index may have to be updated. Then cost is not merely one-time construction:

\[
T_{\text{total}}
=
T_{\text{build}}
+
qT_{\text{query}}
+
uT_{\text{update}},
\]

where \(u\) is the number of data updates.

A memory-heavy, fast-query structure can be expensive if updated continuously.

### 19.3. Hard-bounded memory

If an application has a memory limit, options exceeding the limit are infeasible even if their theoretical time is better.

Then one can:

- Use compressed data structures.
- Process by blocks.
- Split data into multiple passes.
- Recompute instead of storing everything.
- Use approximation if requirements allow.
- Move data to external memory.

Each choice must clearly document its impact on time, I/O, and result quality.

## 20. Empirical measurement and limits of measurement

Measuring time and memory on real machines is necessary to choose an implementation, yet does not replace a lower bound proof.

### 20.1. What to measure

- Wall-clock time and CPU time.
- Peak resident memory.
- Auxiliary memory allocated by the algorithm.
- Allocation and deallocation counts.
- Cache misses or memory accesses if tools support it.
- I/O block counts.
- Preprocessing time and query time separately.

### 20.2. Experimental controls

- Use the same data and machine conditions.
- Test multiple input sizes.
- Repeat to reduce noise effects.
- Record the input distribution.
- Separate warm-up time from processing time if needed.
- Do not discard slow results without technical justification.
- Record compiler version and run configuration.

### 20.3. Do not infer a lower bound from a few measurements

If a program runs close to \(n\log n\) on tested sizes, that does not prove the problem has an \(\Omega(n\log n)\) lower bound.

Conversely, an implementation appearing linear on small data does not prove it has \(O(n)\) time for all large inputs.

Experiments reveal constants, caches, and bottlenecks; lower bounds require proofs in a model.

## 21. Summary table of tradeoff forms

| Technique | Memory | Time | Condition or limitation |
|---|---|---|---|
| Memoization | Increases | Reduces repeated computation | Requires storable and reusable states |
| Recomputation | Decreases | May increase | Must retain a way to regenerate values |
| Two-row DP | Drops sharply | Keeps same order | Only when recurrence needs a few recent rows |
| Search index | Increases | Reduces queries | Has construction and update costs |
| Direct-address table | Can be large \(O(U)\) | \(O(1)\) query | Finite, sufficiently small key domain |
| Multi-pass streaming | Can be low | Increases reads/I/O | Input can be re-read |
| Approximate sketch | Decreases | Usually fast | Accepts controlled error |
| Pebbling/recomputation | Can reduce peak memory | Can increase work | Depends on computation graph |
| Large I/O buffer | Increases buffer | Reduces small I/Os | Must fit RAM and blocks |
| Parallel data duplication | Increases | Can reduce contention | Must balance synchronization and bandwidth |

## 22. Procedure for analyzing a time–space problem

1. Identify input and size \(n\).
2. Choose computation model and memory unit.
3. Separate input, output, and auxiliary memory.
4. Identify objective: time, memory, I/O, or multiple resources.
5. List feasible algorithms and \((T,S)\) pairs.
6. Prove time lower bound in the model.
7. Prove space lower bound if the problem requires.
8. Check whether a specific time-space tradeoff theorem applies.
9. Examine options for storage, recomputation, preprocessing, or approximation.
10. Compute total cost for realistic query and update counts.
11. Measure implementations on representative data.
12. Report assumptions, guarantees, and limitations.

## 23. Common mistakes

- **Stating a lower bound without stating the model.** A bound in the comparison model does not necessarily apply to integer models.
- **Confusing auxiliary memory with total memory.** Clarify whether input and output are counted.
- **Equating bits with words.** One word can hold \(\Theta(\log n)\) bits.
- **Deducing space bounds from time bounds.** The two resources require separate arguments.
- **Assuming reducing memory always increases time at a fixed ratio.** There is no universal linear law.
- **Asserting the product \(T(n)S(n)\) has a general bound.** Product bounds hold only in specific models and problems.
- **Applying the comparison sorting bound to counting sort.** The two algorithms use different operation models.
- **Forgetting preprocessing cost.** Fast indices can be costly when query counts are small.
- **Forgetting index update cost.** Changing data shifts the break-even point.
- **Saying DP reduces memory without checking traceback.** Computing values and recovering solutions can require different amounts of information.
- **Ignoring the recursion stack.** Stack is auxiliary memory unless excluded by convention.
- **Ignoring bit length of large numbers.** A variable may hold increasingly many bits.
- **Confusing comparison count with real time.** Caches, I/O, and bandwidth can dominate.
- **Using a streaming bound for a multi-pass model.** Pass counts and input access rights change the problem.
- **Converting pebbling results to bytes without mapping models.** Pebbles are only abstract representations of states.
- **Using empirical measurements as lower bound proofs.** Performance measurements do not prove limits for all algorithms.

## 24. Self-check exercises

1. Distinguish \(T(n)\) and \(S(n)\).
2. Does auxiliary memory necessarily include the input region?
3. Why must a lower bound clearly state the computation model?
4. Prove comparison sorting requires at least \(\log_2(n!)\) comparisons in the worst case.
5. Why does the \(\Omega(n\log n)\) bound of comparison sorting not contradict counting sort?
6. State the state-counting principle to derive a bit-count lower bound.
7. In one-pass membership, why do two different sets need two different states?
8. State the bit-count lower bound for a set of size \(n\) over domain \(U\) in the stated model.
9. Compare memoized Fibonacci with iterative computation using two variables.
10. Why does LCS need only two rows when computing length only?
11. When is a search index more beneficial than linear scan?
12. Distinguish single-pass and multi-pass in streaming.
13. What does the pebble game model?
14. Give a case where increasing internal memory can reduce I/O count.
15. Which parameters does the external-memory sorting formula depend on?
16. Why is there no universal \(T(n)S(n)\) product for all problems?
17. Name two ways to prove lower bounds besides state counting.
18. Why do measurements on one machine not replace a lower bound proof?

**Suggested answers**

1. \(T(n)\) measures work or time in the model; \(S(n)\) measures memory amount by convention.
2. No. Auxiliary memory is usually separated from input, yet conventions must be stated.
3. Because permitted operations and their costs change across models.
4. The decision tree needs at least \(n!\) leaves; a binary tree of height \(h\) has at most \(2^h\) leaves, so \(h\ge\log_2(n!)=\Omega(n\log n)\).
5. Counting sort exploits key domain and direct access, not belonging to the comparison-only model.
6. If \(N\) cases must be distinguished, at least \(N\) states are needed; with \(s\) bits there are at most \(2^s\) states, so \(s\ge\log_2N\).
7. There is an element in the symmetric difference; querying that element must give two different answers.
8. At least \(\log_2\binom Un\) bits.
9. Memoization uses \(O(n)\) time and \(O(n)\) memory; iteration uses \(O(n)\) additions and \(O(1)\) auxiliary variables.
10. Each row needs only the previous row and the value to the left in the current row.
11. When there are sufficiently many queries to offset preprocessing cost and index memory.
12. Single-pass cannot return to old data; multi-pass can rescan yet increases time and I/O.
13. Storage and release of intermediate values on a dependency graph, along with recomputation cost.
14. Using a large buffer to coalesce many small operations into I/O blocks.
15. \(N\), \(M\), \(B\), and the comparison-based external-memory model.
16. Summing \(n\) numbers can use \(O(n)\) time and \(O(1)\) auxiliary memory; product bounds hold only for specific models.
17. Decision trees, adversary arguments, problem reductions, entropy, or pebbling.
18. Experiments observe only some inputs and implementations; lower bounds are statements for all algorithms in the model.

## 25. Key takeaways

Time–space tradeoffs describe how algorithms use memory to reduce recomputation, or accept recomputation and multiple reading passes to save memory. Representative examples include memoization, row-optimized dynamic programming, search indices, streaming, and pebbling.

A lower bound must clearly state the problem, model, memory unit, and guarantee type. Decision trees yield the \(\Omega(n\log n)\) bound of comparison sorting; state counting yields bit-count bounds in streaming and data-structure problems. There is no time–space product formula applying to all problems. When choosing an algorithm, compare total preprocessing, query, update, auxiliary memory, I/O, and result quality within the same model.
