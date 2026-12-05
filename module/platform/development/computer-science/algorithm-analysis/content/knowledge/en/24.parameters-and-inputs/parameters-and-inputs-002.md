# Output-sensitive cost based on reported results

*Chapter: Parameters and Data Properties*

Many problems depend not only on the input size, but also on the number of results the algorithm must find and output. A query might return zero results, a few results, or nearly the entire dataset. Expressing time solely in terms of the input size \(n\) can obscure vast differences among these cases.

**Output-sensitive analysis** makes the number of results \(K\) an explicit parameter. Instead of writing only \(T(n)\), we write:

\[
T(n,K).
\]

A common bound is:

\[
T(n,K)=O(f(n)+K),
\]

where \(f(n)\) is the preparation or search work, and \(K\) is the cost required to output \(K\) explicit results. If each result has a different encoding length, the total number of output bits or bytes must be used instead of the count of results.

For example, when filtering an \(n\)-element array, the algorithm must examine the elements to determine which ones satisfy the condition, then output the \(K\) selected elements. One pass to scan and write results takes \(O(n+K)\) time. When \(K\) is small, time is nearly linear in the search portion; when \(K\) is large, the cost of outputting results accounts for a substantial share and cannot be eliminated.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. The result-count parameter helps describe more accurately the cost of query, enumeration, computational geometry, and data-processing algorithms.

## 1. Input size and number of results

Let:

- \(n\): the input size in an appropriate unit, such as number of elements, vertices, or records.
- \(K\): the number of results the problem requires returning on the input under consideration.
- \(T(n,K)\): the running time in terms of both input size and number of results.

The value \(K\) can depend strongly on the input content:

- A filter query may return \(K=0\) elements.
- Another query on the same data may return \(K=n\) elements.
- A graph may have very few edges or \(\Theta(n^2)\) edges.
- The convex hull of \(n\) points may have only a few vertices or all \(n\) points.

Two inputs of the same size \(n\) can therefore produce output sizes differing manyfold. A bound in terms of \(n\) alone must usually consider the largest possible \(K\); an output-sensitive bound states the cost according to the exact amount of output in each case.

## 2. Definition of output-sensitive complexity

An algorithm has output-sensitive complexity if its time is expressed as a function of both the input size and the output size, rather than the input size alone.

For example:

\[
T(n,K)=O(n\log n+K)
\]

or:

\[
T(n,K)=O(\log n+K).
\]

In the first expression, the algorithm may need to sort or preprocess the entire dataset before enumerating results. In the second expression, the data may already be sorted or have an index structure, so the query only needs to find the starting position and then output \(K\) results.

To state a meaningful bound, one must specify:

1. Which size \(n\) measures.
2. Which results \(K\) counts.
3. Whether the output must be produced explicitly.
4. Whether preprocessing cost is included in \(T(n,K)\) or reported separately.
5. Which computational model is used: bit, word-RAM, I/O, or another model.

## 3. Number of results and output encoding length

The number of results \(K\) does not always fully measure the output cost.

Suppose the output consists of \(K\) items, and the \(i\)-th item has encoding length \(\ell_i\) bits. The total output length is:

\[
B_{\mathrm{out}}=\sum_{i=1}^{K}\ell_i
+B_{\mathrm{format}},
\]

where \(B_{\mathrm{format}}\) is the number of bits used for delimiters, headers, field lengths, or formatting structure.

In the bit model, if the entire output must be written:

\[
\boxed{T_{\mathrm{write}}=\Omega(B_{\mathrm{out}}).}
\]

If each item is represented by one machine word and the cost of writing one word is constant, we have the bound:

\[
T_{\mathrm{write}}=\Omega(K).
\]

For example, outputting \(K\) small integers may require \(O(K)\) words. However, outputting \(K\) integers whose bit length grows with \(n\) may require significantly more than \(O(K)\) bits. Therefore, the number of output records must be distinguished from the total encoding size.

## 4. Unavoidable lower bound from outputting results

If the contract requires explicitly outputting \(K\) items and each item occupies at least one output unit, the algorithm must write at least \(K\) units:

\[
\boxed{T(n,K)=\Omega(K).}
\]

This is a lower bound independent of how the algorithm finds the results. Even if all results are already sitting in memory, copying or transmitting them to the recipient still takes time.

In the bit model, the more accurate bound is \(\Omega(B_{\mathrm{out}})\). In the I/O model, if one block holds \(B\) items, merely writing \(K\) items requires at least:

\[
\Omega\left(\left\lceil\frac KB\right\rceil\right)
\]

block writes, if the output is written sequentially by blocks.

The \(\Omega(K)\) bound does not apply directly when the algorithm is allowed to return an implicit or compressed description of much smaller size. In that case, one must measure according to the actual representation size required by the interface.

## 5. Common bound forms

Some common output-sensitive forms:

| Time form | Interpretation |
|---|---|
| \(O(n+K)\) | Scan or process the input once, plus output cost |
| \(O(\log n+K)\) | Locate the position or region to report, then output results |
| \(O(n\log n+K)\) | Preprocess/sort the entire input, then output |
| \(O(n\log(K+1)+K)\) | Search work depends on both \(n\) and \(K\), even when \(K=0\) |
| \(O(n\log h)\) | Example of a convex hull algorithm sensitive to the number of output vertices \(h\) |

These expressions are bound forms, not formulas applicable to every problem. Each work component must be proven for the specific algorithm.

If \(K\le n\), the \(O(n+K)\) bound simplifies to \(O(n)\) in the worst case. However, keeping \(K\) in the expression remains useful because it shows that queries with fewer results can require less write time.

## 6. Example: filtering an array by a condition

Given an array:

\[
A=(a_1,a_2,\ldots,a_n)
\]

and a predicate \(P(a_i)\). It is required to output the elements satisfying the condition, preserving order. Let:

\[
K=|\{i:P(a_i)=\mathrm{true}\}|.
\]

Scanning algorithm:

~~~text
filter(A):
    output = []
    for x in A:
        if P(x):
            append x to output
    return output
~~~

Analysis:

- The loop examines \(n\) elements.
- Each evaluation of \(P\) costs \(O(1)\) under the model in use.
- There are exactly \(K\) result appends.

Therefore:

\[
T(n,K)=O(n+K).
\]

If evaluating \(P\) takes \(c_P\) time, we can write:

\[
T(n,K)=O(nc_P+K).
\]

Because the algorithm must inspect every element in the worst case and must output \(K\) elements, the corresponding lower bound is \(\Omega(n+K)\) when every element can affect the decision and the output is written explicitly. The scanning algorithm achieves this bound in that cost model.

## 7. Example: listing edges of a graph

Given a graph \(G=(V,E)\), with:

\[
n=|V|,\qquad m=|E|.
\]

If the input uses an adjacency list, the representation size is \(O(n+m)\). If required to output all edges, the number of results is \(K=m\).

A traversal of the adjacency list can visit every adjacency entry. For an undirected graph, each edge usually appears twice in the adjacency lists; we can output an edge only when \(u<v\) to avoid duplicates.

Traversal and output time:

\[
T(n,m)=O(n+m).
\]

If counting only the edge-output portion, the write bound is:

\[
\Omega(m).
\]

If the input is already stored in a graph structure and the goal is to copy the edge list to a file, the time still must be proportional to the output size. If the input is an \(n\times n\) adjacency matrix, finding all edges may require scanning \(\Theta(n^2)\) cells even if \(m\) is small. The bound depends on the input representation.

## 8. Example: range queries on a sorted array

Given an ascending array of \(n\) numbers:

\[
A[1]\le A[2]\le\cdots\le A[n].
\]

A query asks to list all elements falling in the value interval \([L,R]\). Let \(K\) be the number of reported elements.

We can:

1. Use binary search to find the first position with value at least \(L\), taking \(O(\log n)\).
2. Scan from that position until encountering an element greater than \(R\).
3. Output the exact \(K\) elements.

Time:

\[
\boxed{T(n,K)=O(\log n+K).}
\]

If no matching elements exist, the algorithm still takes \(O(\log n)\) to determine the empty range. If there are many results, the scanning and outputting portion takes \(O(K)\).

The assumption that the array is already sorted is important. If the initial input is unsorted and an ordered array must be built, the preprocessing cost \(O(n\log n)\) must be added or reported separately:

\[
T_{\mathrm{total}}(n,K)
=O(n\log n)+O(\log n+K).
\]

## 9. Example: range queries in geometric data

Given \(n\) points in the plane. A rectangular query asks to report every point lying inside the region:

\[
[x_1,x_2]\times[y_1,y_2].
\]

Let \(K\) be the number of points inside the region. A range-query data structure can support:

\[
T_{\mathrm{query}}(n,K)
=O(\log^2 n+K)
\]

with a basic range tree design in an appropriate model. Some advanced structures can reduce the search part to \(O(\log n)\) via additional techniques, at the expense of preprocessing or memory cost.

The key takeaway of the bound is:

- The search component locates the region to be reported.
- The \(K\) component pays for outputting each point.
- When the region contains no points, query time still includes the search portion.
- When the region contains many points, time grows with the amount of output.

If the data structure is built beforehand, preprocessing time and memory must be reported separately. An indexed query should not be compared against an algorithm that must read and re-sort the entire dataset without accounting for that difference.

## 10. Example: convex hull sensitive to the number of output vertices

Given \(n\) points in the plane. The convex hull is the smallest convex polygon containing all the points. Let \(h\) be the number of vertices of the convex hull.

For a non-degenerate point set with at least three vertices on the convex hull, an output-sensitive algorithm can achieve time:

\[
\boxed{O(n\log h)}
\]

in the standard computational geometry model with appropriate degeneracy handling. Here \(h\) is the number of output vertices:

- If all points lie on the convex hull, \(h\) can equal \(n\), and the bound becomes \(O(n\log n)\).
- If only a few points lie on the convex hull, \(\log h\) is smaller than \(\log n\), so the bound can be better than an output-insensitive \(O(n\log n)\) algorithm.

Degenerate cases such as all points being collinear must be handled separately; one should not plug \(h=1\) or \(h=2\) into \(\log h\) and interpret it as zero time.

The result-writing bound is still at least \(\Omega(h)\) vertices. However, \(O(n\log h)\) is not merely the cost of outputting \(h\) vertices; the algorithm must also determine which points belong to the convex hull. The component processing the \(n\) points is still necessary.

This example shows that the output parameter can appear inside a more complex function, rather than only in an additive \(+K\) form.

## 11. Enumerating all solutions and potentially huge outputs

An enumeration problem requires outputting all valid solutions. Let \(K\) be the number of solutions.

In many problems, \(K\) can grow exponentially in the input size. For example, an \(n\)-element set has \(2^n\) subsets; if all subsets are valid solutions, merely outputting them already requires time at least proportional to the total output size.

If each solution has size \(O(n)\), outputting \(K\) solutions may require:

\[
\Omega(nK)
\]

output units, not just \(\Omega(K)\).

Therefore, an enumeration algorithm with exponential time in \(n\) can still be output-sensitive optimal if its time is nearly linear in the total output size. An enumeration algorithm should not be judged solely by \(n\) while ignoring the actual number of solutions.

## 12. Total time, time to first output, and delay

For enumeration algorithms, total time is not the only metric.

Commonly distinguished quantities:

- **Preprocessing time:** time spent preparing before outputting the first result.
- **Delay to first output:** time from the start until the first result.
- **Inter-output delay:** time between two consecutive results.
- **Final delay:** time from the last result until confirming no more results remain.
- **Total time:** time for the entire process.

An algorithm with \(O(n+K)\) total time does not necessarily have small delay. It might do nearly all the work before outputting the first result, or have a very long pause between two results.

Conversely, an algorithm with small delay might still spend a lot of preprocessing time. Therefore, when an application needs to display results early or process streams, both preprocessing and delay must be stated.

## 13. Worst-case delay and amortized delay

**Worst-case delay** is the maximum bound on the time between two consecutive outputs, including the first output and the termination confirmation step according to the problem definition.

**Amortized delay** is the average bound amortized over a sequence of many output steps. Some delay intervals may be longer than the amortized bound, as long as the total time is controlled.

For example, an algorithm might generate a batch of results after a long processing step and then produce many subsequent results very quickly. Total time over \(K\) results may be \(O(n+K)\), yet worst-case delay can still be large.

If interactive requirements demand each result to appear quickly, analyze worst-case delay. If the goal is overall throughput, amortized delay may suffice, but must be stated clearly.

## 14. Preprocessing and queries

A data structure typically has two phases:

1. Preprocessing the original data.
2. Answering one or more queries.

Let:

- \(P(n)\): preprocessing time.
- \(S(n)\): structure memory.
- \(Q(n,K)\): time of one query producing \(K\) results.
- \(q\): number of queries.

Total time:

\[
T_{\mathrm{total}}
=P(n)+\sum_{i=1}^{q}Q(n,K_i).
\]

If every query has the bound:

\[
Q(n,K_i)=O(g(n)+K_i),
\]

then:

\[
T_{\mathrm{total}}
=P(n)+O(qg(n)+\sum_iK_i).
\]

\(P(n)\) should not be lumped into per-query time when measuring only query latency. Yet \(P(n)\) must also not be omitted when evaluating the entire system lifecycle.

## 15. Streaming and memory

If the output is emitted incrementally, the algorithm does not necessarily have to store all \(K\) results in memory.

For example, a filtering algorithm can:

1. Read the next element.
2. Check the predicate.
3. If satisfied, immediately write that element to the stream.
4. Continue with the next element.

Time remains \(O(n+K)\), but auxiliary memory can be \(O(1)\) excluding I/O buffers.

If the algorithm builds a list containing all results before returning, memory can be \(O(K)\). This is the difference between:

- **Output streaming:** generating and emitting each result one by one.
- **Materialized output:** storing all results before returning.

Output-sensitive analysis should report both time and memory in terms of \(K\).

## 16. I/O cost by number of results

If the output has \(K\) items and one block holds \(B\) items, the number of block writes is at least:

\[
\Omega\left(\left\lceil\frac KB\right\rceil\right).
\]

If the algorithm must read all \(n\) input items, the number of block reads is at least:

\[
\Omega\left(\left\lceil\frac nB\right\rceil\right).
\]

In a sequential I/O model on the same device, the total number of block transfers can have the bound:

\[
\Omega\left(
\left\lceil\frac nB\right\rceil+
\left\lceil\frac KB\right\rceil
\right).
\]

A streaming algorithm can write results block by block, avoiding many small writes. If each result is a variable-size record, one must measure in terms of total output bytes rather than record count.

## 17. Explicit, compressed, and implicit output

Suppose the result set is:

\[
\{1,2,\ldots,N\}.
\]

If each number must be output individually, \(K=N\) and \(\Omega(N)\) write items are required. If the interface allows returning an interval description \([1,N]\), the representation might need only \(O(\log N)\) bits.

Similarly, a list with many repeated elements can be compressed using value-count pairs; a structured solution set can be represented by a formula or a node-sharing DAG.

When using compressed or implicit output, one must state:

- Whether the representation is valid under the problem contract.
- The cost of constructing the representation.
- The cost of expanding it if the recipient needs explicit results.
- The memory and time to access individual results inside the representation.

One cannot use a short description size to claim an \(O(K)\) write bound for an interface that requires outputting all \(K\) results.

## 18. Result-count parameter in randomized algorithms

For randomized algorithms, the number of results \(K\) can be a random variable. In that case, one must distinguish:

- \(K(x,R)\): the number of results when the input is \(x\) and the random choices are \(R\).
- \(\mathbb E[K]\): the expected number of results.
- \(K_{\max}\): the worst-case upper bound if it exists.

A time bound may take the form:

\[
T(x,R)=O(f(n)+K(x,R))
\]

for all random strings, or hold only in expectation:

\[
\mathbb E[T]=O(f(n)+\mathbb E[K]).
\]

The two statements are not equivalent. If the probability of producing many results is low, the expectation may be small while the worst case remains high.

When the result is a random sample of fixed size \(K=s\), the output bound is typically \(\Omega(s)\). If the algorithm loops until a stopping condition is reached, both the number of results and the generation time can be random variables.

## 19. Parallel output: work and elapsed time

If \(K\) results can be generated in parallel across \(p\) processors, the total work to write or create each result still has the bound:

\[
W_{\mathrm{out}}=\Omega(K).
\]

However, elapsed time can be lower due to concurrent execution:

\[
T_{\mathrm{elapsed}}\ge\Omega(K/p)
\]

in a model where work can be evenly divided and there is no data-transfer bottleneck. If the output must pass through a single sequential port, port bandwidth can impose a larger bound.

Therefore, one must distinguish:

- Total work to generate \(K\) results.
- Time for processors to generate results.
- Bandwidth and time to transmit output to the recipient.
- Synchronization and result-merging overhead.

One cannot derive parallel time simply by dividing the sequential bound by \(p\) if output or memory becomes the bottleneck.

## 20. How to report an output-sensitive bound

A clear statement should take the form:

> Given an input of size \(n\), the algorithm constructs a result consisting of \(K\) explicit items in \(O(f(n)+K)\) time. The bound includes both search time and writing each item, but excludes preprocessing costs performed prior to the query. Auxiliary memory is \(O(s(n))\) if output streaming, or \(O(s(n)+K)\) if storing all results. In the bit model, write time also depends on the total encoding length \(B_{\mathrm{out}}\).

If there are multiple queries, state the sum:

\[
P(n)+\sum_i O(g(n)+K_i).
\]

If the algorithm involves randomness, state whether the bound holds worst-case, expected, or with high probability. If an index structure is used, report construction cost and memory.

## 21. Common pitfalls

| Pitfall | Why it is wrong | How to fix |
|---|---|---|
| Writing only \(T(n)\) when result count varies strongly | Obscures case-by-case cost | Write \(T(n,K)\) |
| Counting \(K\) items while ignoring each item's length | Total output bits can be much larger | Use total encoding length \(B_{\mathrm{out}}\) |
| Assuming every problem with output \(K\) must read \(n\) elements | An index or query may depend on only a portion | Prove read bound for the input class |
| Dropping write bound because results are already in memory | Results still must be copied or transmitted | Count write/serialization cost |
| Applying explicit bounds to compressed output | A description can be shorter than the expanded list | State the representation contract |
| Omitting data-structure preprocessing | Query time does not reflect full lifecycle | Report \(P(n)\) and \(Q(n,K)\) separately |
| Using total time to infer small delay | Long pauses may occur before or between results | Analyze worst-case or amortized delay |
| Conflating solution count with output size | Each solution can be \(O(n)\) or longer | Count total output bits/units |
| Dividing sequential time by processor count | May be limited by write port or synchronization | Separate work, elapsed time, and bandwidth |
| Ignoring randomness of \(K\) | Result count can vary across runs | Analyze \(K(x,R)\), expectation, or worst case |

## 22. Workflow for output-sensitive cost analysis

When evaluating a query or enumeration algorithm:

1. **Identify \(n\).** How many elements, vertices, edges, or bytes does the input contain?
2. **Define \(K\).** What exact item counts as one result?
3. **Measure output size.** How many bits/bytes is each item; what is the total \(B_{\mathrm{out}}\)?
4. **Determine the contract.** Must results be explicit, streaming, compressed, or implicitly described?
5. **Separate preprocessing.** Is the index or sorting already present or must it be built anew?
6. **Count search work.** Which part depends on \(n\), and which part depends on \(K\)?
7. **Count output cost.** Writing \(K\) items, serialization, and data transfer.
8. **Find lower bounds.** Must the entire input be read? How many units at minimum must be output?
9. **Select the model.** Bit, word-RAM, I/O, streaming, or parallel.
10. **Analyze delay.** For enumeration, report time to first result and inter-output delay.
11. **Consider randomness.** If \(K\) varies, distinguish expected and worst-case.
12. **Compare algorithms.** Check whether the algorithm achieves lower bounds in \(n\), \(K\), and output size.

## 23. Self-check exercises

### Exercise 1

An algorithm filters \(n\) elements and outputs \(K\) elements satisfying a condition. How much time does a single scan that checks every element and writes the results take?

**Answer:**

\[
O(n+K).
\]

### Exercise 2

Why does an output of \(K\) explicit items create a lower bound of \(\Omega(K)\) in a model where each item takes at least one word?

**Answer:** Each item must be written or transmitted at least once; therefore at least \(K\) output operations are required.

### Exercise 3

A sorted array has \(n\) elements. A query reports \(K\) elements in the interval \([L,R]\). Using binary search followed by a scan, what is the time?

**Answer:**

\[
O(\log n+K).
\]

### Exercise 4

An algorithm enumerates \(K\) solutions, each having \(O(n)\) symbols. What can the write bound be?

**Answer:** \(\Omega(nK)\) output units may be required if each solution is actually output explicitly with linear size.

### Exercise 5

An indexed query takes \(O(\log n+K)\) time. When reporting the total time to build and use the index for \(q\) queries, what must be included?

**Answer:** The preprocessing time \(P(n)\) must be added to the total query time, such as \(P(n)+O(q\log n+\sum_iK_i)\).

### Exercise 6

An algorithm has total time \(O(n+K)\). Can we conclude that the worst-case delay between two results is \(O(1)\)?

**Answer:** No. Total time does not prevent a long processing interval before the first result or between two results. Delay must be analyzed separately.

### Exercise 7

A set of \(N\) consecutive elements can be returned via an interval description \([1,N]\). Is it mandatory to write \(N\) elements?

**Answer:** No, if the contract accepts an implicit representation. If expanding the list is required, the output cost is still at least \(\Omega(N)\) items.

## 24. Conclusion

Cost based on the number of reported results is an important parameter in query and enumeration problems. Writing \(T(n,K)\) separates input-dependent search work from the unavoidable work of outputting \(K\) results. A bound such as \(O(n+K)\) can be optimal when the algorithm must inspect the entire input and write each result; in indexed problems, the search part can be smaller, such as \(O(\log n+K)\).

The count of results does not always fully reflect output size: total bits/bytes must be counted if items have variable length. One must also distinguish explicit output from compressed descriptions, total time from delay, preprocessing from queries, and total work from parallel elapsed time. When reporting bounds, state \(n\), \(K\), output encoding size, cost model, and included phases so that results can be verified and compared fairly.
