# Edge weight magnitude and limits of constant-time addition assumptions

When analyzing algorithms on weighted graphs, we often treat adding and comparing two weights as \(O(1)\) operations. This assumption is reasonable in a machine model where each value fits inside a fixed-size machine word. However, if weights are very large integers, exact decimals, or arbitrary-length fractions, the cost of addition and comparison depends on the number of bits to process. In that case, merely counting arithmetic operations can underestimate the algorithm's actual runtime.

Another issue is that the total weight of a path can be much larger than the weight of any single edge. Each edge weight fitting in a 64-bit integer type does not guarantee that path distances also fit in that type. Proper analysis must consider the input representation size, intermediate value lengths, computational model, and overflow risk.

This lesson belongs to the **Graphs and Representations** chapter of the course on analyzing algorithm correctness, time, and memory. The course uses asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability, while also examining lower bounds, hardness, parallel algorithms, I/O costs, and empirical measurement. After this lesson, learners can:

- Distinguish the unit-cost model, word-RAM model, and bit model.
- Estimate the number of bits needed to store edge weights and total path weights.
- Analyze the costs of adding, comparing, and storing distance values.
- Adjust the complexity of Dijkstra, Bellman-Ford, and Floyd-Warshall according to number length.
- Identify integer overflow, infinity sentinels, and data type bugs.
- Distinguish exact integers, floating-point numbers, and exact fractions.
- Choose an analysis model suited to the weight domain and application requirements.

## 1. Weighted graphs and the path problem

A weighted graph is represented as:

\[
G=(V,E,w)
\]

where \(w(e)\) is the weight associated with edge \(e\). For a path:

\[
P=(v_0,v_1,\ldots,v_k)
\]

the total weight is:

\[
w(P)=\sum_{i=0}^{k-1}w(v_i,v_{i+1})
\]

The shortest-path problem finds a path with the minimum total weight among valid paths. An algorithm must repeatedly perform the operations:

- Reading edge weights.
- Adding an edge weight to the current distance.
- Comparing the new sum with the best known distance.
- Storing or updating distances and keys in a priority queue.

In unit-operation analysis, each numerical addition or comparison is treated as \(O(1)\). Yet this assumption holds only when number sizes are bounded appropriately for the machine model. If numbers have \(L\) bits, an exact addition in the bit model typically takes time proportional to \(L\).

## 2. Three computational models to distinguish

### 2.1. The unit-cost model

The unit-cost model counts each basic arithmetic operation as one unit of time, regardless of how large the mathematical value is. Under this model:

\[
a+b=O(1),\qquad a<b=O(1)
\]

This is a convenient model for analyzing algorithm structure: numbers of additions, comparisons, edge reads, and queue updates.

The limitation is that a number may require very many bits to represent. Adding two one-million-bit numbers does not have the same physical cost as adding two 32-bit integers, even though the unit-cost model counts both as one operation.

### 2.2. The word-RAM model

The word-RAM model assumes the machine operates on words of \(w\) bits. Basic operations on one or a constant number of machine words—such as addition, comparison, bit shifting, and array access—are treated as \(O(1)\).

If all weights and distances fit in one machine word, addition and comparison can be treated as \(O(1)\). If a value is \(L>w\) bits long, it requires multiple words:

\[
\left\lceil\frac{L}{w}\right\rceil
\]

Then multi-word addition typically takes:

\[
O\left(\left\lceil\frac{L}{w}\right\rceil\right)
\]

by adding word by word with carry propagation between words.

Word-RAM suits many practical algorithm analyses when the value domain is clearly bounded. One must state the word size and prove that intermediate values do not exceed the limit.

### 2.3. The bit model

The bit model measures bit operations or the cost of processing a number in terms of its representation length. If a non-negative integer \(x\) has bit length:

\[
\ell(x)=\lfloor\log_2 x\rfloor+1
\]

for \(x>0\), then adding two \(L\)-bit numbers using the standard algorithm takes \(O(L)\) time. Comparing two numbers also has a worst-case bound of \(O(L)\), since it may have to inspect the lengths and many bits from left to right.

The bit model is appropriate when weight magnitudes are not bounded by a machine word, when using arbitrary-precision integers, or when analyzing exact algorithms on numerical data.

## 3. Representation size of edge weights

Suppose weights are non-negative integers and:

\[
0\leq w(e)\leq W_{\max}
\]

The number of bits needed to represent one weight is:

\[
B=\left\lceil\log_2(W_{\max}+1)\right\rceil
\]

The case \(W_{\max}=0\) needs at least one bit or a separate representation convention.

If weights can be negative, sign information or a signed integer representation is needed. The asymptotic bit length remains \(O(\log(W_{\max}+1))\) when \(W_{\max}\) denotes the maximum absolute magnitude.

If a weight is input as a decimal string of \(D\) digits, its binary length is approximately:

\[
B=\Theta(D)
\]

since \(\log_2(10^D)=D\log_2 10\). Converting the string to an exact integer requires reading the entire string and costs at least linear time in the number of input digits.

### 3.1. Total size of the graph data

Suppose vertices are numbered from 0 to \(V-1\), so a vertex label needs \(O(\log V)\) bits. Each edge has two endpoints and a \(B\)-bit weight. Ignoring delimiters and headers, the representation size of an edge list is on the order of:

\[
L_{\text{input}}=
O\bigl(V\log V+E(2\log V+B)\bigr)
\]

Looking only at weights, the total number of bits to read is \(O(EB)\) when every weight has length at most \(B\). An algorithm that must read the input has a time lower bound based on the encoded data size:

\[
\Omega(L_{\text{input}})
\]

in the bit model if it must read the entire input.

This explains why simply writing \(O(V+E)\) may not fully describe runtime when weights have very long representations.

## 4. Total path weight is larger than edge weights

Suppose a graph has non-negative weights and each edge has weight at most \(W_{\max}\). If a shortest path exists, one can always choose a path without repeated vertices: if a path repeats a vertex, the cycle segment has non-negative weight and can be removed without increasing the total weight.

A simple path has at most \(V-1\) edges. Therefore:

\[
0\leq dist(v)\leq(V-1)W_{\max}
\]

for every finite distance from the source in a graph with non-negative weights.

If each weight needs \(B\) bits, a distance can require up to:

\[
L=O(B+\log V)
\]

bits. The \(\log V\) part arises because the sum can be the product of \(W_{\max}\) with a number of edges proportional to \(V\).

### 4.1. 64-bit overflow example

Suppose a graph has about one million vertices and each edge has weight at most \(10^{18}\). Each individual weight can be stored in a 64-bit signed integer, whose maximum value is approximately \(9.22\times10^{18}\).

Yet a simple path can contain nearly one million edges. The total weight can reach around:

\[
10^6\times10^{18}=10^{24}
\]

This value far exceeds the 64-bit signed integer limit. Hence, storing edge weights in 64 bits does not prove that storing distances in 64 bits is safe.

### 4.2. Negative weights

If there are negative edges but no reachable negative cycles, a finite shortest path can still be chosen to be simple: every cycle has non-negative total weight and can be removed. If:

\[
|w(e)|\leq W_{\max}
\]

then the magnitude of the total weight of a simple path is bounded by:

\[
|w(P)|\leq(V-1)W_{\max}
\]

Thus, the bit length of finite distances is still \(O(B+\log V)\). If there is a negative cycle reachable from the source that can reach the destination, the shortest distance is not bounded below; no finite number of bits can represent that value.

## 5. Cost of adding and comparing big integers

Suppose two non-negative integers have at most \(L\) bits.

### 5.1. Addition

Standard binary addition processes bit by bit from right to left, maintaining a carry bit:

\[
T_{\text{add}}(L)=O(L)
\]

This bound suffices for basic analysis. If numbers fit in a \(w\)-bit machine word, hardware addition is usually \(O(1)\). If numbers span \(q\) words, addition cost is \(O(q)\), i.e. \(O(\lceil L/w\rceil)\).

### 5.2. Comparison

Comparing two signed integers typically checks the sign, length, or high-order words first, and then determines the relation. In the worst case, a number of bits proportional to \(L\) must be inspected:

\[
T_{\text{compare}}(L)=O(L)
\]

Comparison can stop early if two numbers differ in high-order bits, but worst-case analysis cannot assume that.

### 5.3. Distance updates

An edge relaxation step in a shortest-path algorithm usually performs:

\[
candidate=dist[u]+w(u,v)
\]

and then checks:

\[
candidate<dist[v]
\]

If distances and weights have at most \(L\) bits, relaxation takes \(O(L)\) time for addition and comparison in the bit model, excluding priority-queue accesses.

## 6. Dijkstra under the constant-time operation assumption

Dijkstra applies to graphs with non-negative weights. With an adjacency list and a binary-heap priority queue, a common bound is:

\[
T_{\text{Dijkstra}}=
O((V+E)\log V)
\]

in a model where each addition, key comparison, and key update costs \(O(1)\). The exact bound depends on the heap implementation and decrease-key operation; with lazy deletion, the number of entries pushed into the heap can be proportional to \(E\), and the expression is often written with \(\log E\), which is equivalent to \(O(\log V)\) for simple graphs.

If distances have at most \(L\) bits, numerical additions and comparisons can take \(O(L)\). An edge relaxation has one addition and one comparison; heap operations can perform \(O(\log V)\) key comparisons. Thus, a simple bit model gives the bound:

\[
T_{\text{Dijkstra,bit}}
=O\bigl((V+E)\log V\cdot L\bigr)
\]

assuming graph accesses, indexing operations, and other updates have constant cost. If the cost of reading and parsing input weights must be included, add \(O(EB)\) or the actual bit size of the entire input.

If both weights and distances fit in one machine word, \(L\leq w\), the word-RAM model brings us back to the operation bound:

\[
O((V+E)\log V)
\]

### 6.1. Which components are affected?

- Scanning the adjacency list still examines \(O(E)\) edge entries.
- Each addition of a weight to a distance has cost depending on \(L\).
- Comparing distances in the heap may take \(O(L)\).
- Each vertex storing a distance needs \(O(L)\) bits.
- Each heap entry may hold an \(L\)-bit distance key.

Therefore, weight size affects both arithmetic time and key storage memory, not merely a single addition line during relaxation.

## 7. Bellman-Ford and arithmetic cost

Bellman-Ford iterates over edges for at most \(V-1\) rounds to relax distances, and may then run one more pass to detect reachable negative cycles.

With an edge list, the maximum number of relaxations is \(O(VE)\). In the unit-cost model:

\[
T_{\text{Bellman-Ford}}=O(VE)
\]

In the bit model, if distance values have at most \(L\) bits and each relaxation requires addition and comparison:

\[
T_{\text{Bellman-Ford,bit}}=O(VE L)
\]

This is a conservative bound for arithmetic and comparison operations. If the algorithm stops early because a round makes no updates, runtime on a specific input can be lower; worst-case analysis must still consider the full number of rounds.

Bellman-Ford permits negative edges, but if a negative cycle is reachable from the source, the algorithm must detect that no finite distance exists for affected vertices. Additions must not be allowed to keep overflowing, nor should a finite sentinel value be used without a dedicated rule for the infinity state.

## 8. Floyd-Warshall and the distance matrix

Floyd-Warshall computes all-pairs shortest paths via the update:

\[
d[i][j]\leftarrow
\min\bigl(d[i][j],d[i][k]+d[k][j]\bigr)
\]

Three nested loops over vertices yield:

\[
T_{\text{Floyd-Warshall}}=O(V^3)
\]

in the constant-time addition and comparison model.

If distances have at most \(L\) bits, the bit bound for arithmetic is:

\[
T_{\text{Floyd-Warshall,bit}}=O(V^3L)
\]

The distance matrix has \(V^2\) entries. If each entry needs \(L\) bits, distance storage is:

\[
M_{\text{distance}}=O(V^2L)\text{ bits}
\]

in addition to index structure overhead and other data.

When negative weights exist, Floyd-Warshall can handle them provided there are no negative cycles causing distances to be unbounded below. Cells representing no path must be handled separately; an infinity sentinel must not be added to weights as though it were an ordinary integer.

## 9. Memory for weights and distances

Suppose each edge weight needs at most \(B\) bits, and each finite distance needs at most \(L=O(B+\log V)\) bits.

With an adjacency list, the memory for weights and endpoints is on the order of:

\[
M_{\text{graph}}=
O\bigl(E(2\log V+B)+V\log V\bigr)\text{ bits}
\]

This expression describes encoded data; practical implementations also incur overhead from pointers, objects, memory alignment, and slack capacity.

A distance array for \(V\) vertices requires:

\[
M_{\text{dist}}=O(VL)\text{ bits}
\]

A heap can hold \(O(V)\) entries in a decrease-key implementation, or more entries with lazy deletion; each distance key may require \(L\) bits. Thus, when analyzing shortest-path algorithm memory, key length must be counted, not just the number of entries.

## 10. Overflow and infinity values

Overflow occurs when a mathematical result falls outside the representable range of the numeric type. For a \(q\)-bit signed integer in two's complement representation, the range is typically:

\[
-2^{q-1}\leq x\leq2^{q-1}-1
\]

If two added values exceed the limit, the language or runtime may raise an error, wrap around, or exhibit unspecified/undefined behavior depending on the type and language.

### 10.1. Buggy example of adding INF to a weight

Many implementations use a large constant INF to represent no path yet. If executing:

~~~text
candidate = dist[u] + weight(u, v)
~~~

even when dist[u] is INF, the addition can exceed the numeric range. The safe approach is to check finiteness first:

~~~text
if dist[u] is finite:
    candidate = checked_add(dist[u], weight(u, v))
    if candidate < dist[v]:
        dist[v] = candidate
~~~

The checked_add function must detect results exceeding the representable range. If arbitrary-precision integers are used, addition can expand the bit count instead of overflowing, though time and memory costs increase with number length.

### 10.2. Choosing INF

If a finite integer sentinel is used, one must ensure:

- INF is larger than every finite distance that can occur.
- INF is never added to a weight in a way that causes overflow.
- Comparisons and updates correctly distinguish the no-path state.
- The sentinel value cannot be confused with a valid distance.

A better choice in many designs is to represent the UNREACHABLE state separately instead of relying solely on a finite number. Then addition is performed only on finite distances.

## 11. Decimal weights and floating-point numbers

Real-world weights may be input such as 1.25 or 0.075. There are two common representations.

### 11.1. Fixed-precision decimals

If all weights have at most two digits after the decimal point, one can multiply by 100 and store them as integers:

- 1.25 is stored as 125.
- 0.075 cannot be represented exactly with scale 100; scale 1000 is required when there are three decimal places.

When using scale \(10^p\), choose \(p\) large enough to represent the smallest unit exactly. Integer addition preserves exactness, but value bounds must be calculated in the scaled units.

### 11.2. Binary floating-point numbers

Fixed-width floating-point numbers, such as 32-bit or 64-bit, are typically added and compared in \(O(1)\) time on standard hardware. However, not all decimal numbers have an exact binary representation. Rounding errors can accumulate over many additions.

In shortest-path algorithms, rounding errors can affect the comparison of two paths with nearly equal totals. An algorithm may choose a different path if the difference is smaller than representation error.

Therefore, the floating-point model has constant-time operations, yet its arithmetic semantics are approximate. Complexity analysis does not by itself prove exact arithmetic correctness.

## 12. Exact fractions and arbitrary-precision arithmetic

If weights are fractions \(p/q\), numerators and denominators can be stored as integers. When adding:

\[
\frac ab+\frac cd=\frac{ad+bc}{bd}
\]

The bit lengths of the numerator and denominator can grow over many additions unless fractions are reduced. Computing gcd to reduce them also has a cost depending on number length.

If all weights share a common denominator \(Q\), one can multiply all weights by \(Q\) to convert to integers, provided the multiplication does not push representation size past limits. If denominators lack a convenient common structure, exact rational arithmetic can be significantly more expensive than fixed-integer addition.

With arbitrary-precision integers, intermediate number lengths must be tracked. Adding two \(L\)-bit numbers is typically \(O(L)\), whereas multiplication or gcd has more complex bounds. This lesson focuses on addition and comparison, though the same input-size principle applies to other arithmetic operations.

## 13. Bit-cost analysis within a relaxation step

Suppose:

- The graph has \(V\) vertices and \(E\) edges.
- Each weight has at most \(B\) bits.
- Each finite distance has at most \(L=O(B+\log V)\) bits.
- Adding and comparing two \(L\)-bit numbers cost \(O(L)\).

One relaxation:

\[
candidate=dist[u]+w(u,v)
\]

and checking whether candidate is smaller than dist[v], takes \(O(L)\) arithmetic time.

If an algorithm performs \(R\) relaxations and \(C\) key comparisons in a heap, total arithmetic cost can be bounded by:

\[
O((R+C)L)
\]

This cleanly separates data-structure control from numerical processing. Then substitute \(R,C\) with the operation counts of the specific algorithm:

- Dijkstra with binary heap: \(R=O(E)\), \(C=O((V+E)\log V)\).
- Bellman-Ford: \(R=O(VE)\), no priority heap needed.
- Floyd-Warshall: \(R=O(V^3)\) additions and comparisons.

These bit formulas assume weights and distances have length at most \(L\) throughout execution. If the representation allows longer intermediate values, the actual maximum bound must be used.

## 14. Distance length bounds and unbounded weights

If weights are bounded by \(W_{\max}\), we can deduce \(L=O(B+\log V)\). If the problem statement places no bound on weight magnitude, \(B\) cannot be treated as a constant.

For instance, the input could contain a weight with millions of bits. Then:

- Reading the weight takes time linear in the bit count.
- Storing the weight takes memory linear in the bit count.
- Addition and comparison take length-dependent time.
- Heap keys can carry very large values.

No algorithm can accurately read an arbitrary \(B\)-bit weight in \(o(B)\) time if the input is given as a bit string and the entire value must be read. Therefore, bit complexity reflects a fundamental information limit of the problem.

## 15. Optimizing weight representations

Several choices can reduce practical cost or clarify guarantees:

- Use a sufficiently wide integer type after proving an upper bound on path totals.
- Use arbitrary-precision integers if values cannot be bounded within a machine word.
- Convert fixed-precision decimals to integers in the smallest unit.
- Normalize or reduce fractions when doing so shrinks intermediate lengths.
- Separate the unreachable state from the numeric value INF.
- Check for overflow before addition or use checked addition.
- Store edge weights in a compact type if their domain permits, without forcing distances into a type smaller than the mathematical bound.

Representation optimizations must preserve semantics. For example, rounding weights to fit into integers can change the ordering of two nearly equal paths; that changes the problem rather than merely optimizing performance.

## 16. Modeling arithmetic bounds for a path algorithm

Before choosing a numeric type or writing an analysis, determine:

1. Are weights integers, decimals, reals, or fractions?
2. Can weights be negative?
3. What is the maximum magnitude of a single weight?
4. How many edges at most can a finite path contain?
5. Are there negative cycles or states with no finite distance?
6. What is the maximum total weight or maximum absolute total?
7. How many bits do intermediate values need?
8. Under what conditions does the computational model treat addition/comparison as \(O(1)\)?
9. Are overflow checks and INF handling safe?
10. How many additions and comparisons does the algorithm perform?

For example, for Dijkstra with non-negative integer weights:

\[
L=O\left(\log\left(VW_{\max}+1\right)\right)
\]

Then, if using a binary heap:

\[
T_{\text{bit}}=
O\left((V+E)\log V\cdot
\log(VW_{\max}+1)\right)
\]

in the basic bit model, plus input reading and encoding costs if not yet counted. If \(W_{\max}\) and \(V\) are small enough that all distances fit in one machine word, the corresponding unit-cost bound can be used.

## 17. Complete example: choosing a distance type

Suppose a graph has \(V=200\,000\) vertices, non-negative weights, and each edge has an integer weight at most \(10^{12}\).

A shortest path can be chosen simple, so it has at most \(V-1\) edges. The maximum total weight is bounded by:

\[
(200\,000-1)\times10^{12}
<2\times10^{17}
\]

This value is below the upper limit of a 64-bit signed integer, approximately \(9.22\times10^{18}\). Under the stated data model and assumptions, 64 bits suffice for finite distances.

However, if \(V=20\,000\,000\) with the same weight bound:

\[
(20\,000\,000-1)\times10^{12}
\approx2\times10^{19}
\]

This value exceeds the 64-bit signed integer limit. The edge-weight storage type may still suffice, but the distance storage type must be wider or use big integers.

This example shows that numeric-type bounds must be computed from the maximum number of edges on a path, not only from a single edge's limit.

## 18. Empirical measurement and arithmetic checks

When evaluating the performance of weighted graph algorithms, measure separately:

- Time to read and parse input weights.
- Time to convert strings to numeric types.
- Number of additions and comparisons performed.
- Average and maximum bit length of distances.
- Time for heap or priority-structure operations.
- Memory for edge weights, distances, and heap keys.
- Number of overflow-checked additions or big-integer expansions.

Test multiple dataset groups:

- Small weights fitting in one machine word.
- Weights near numeric-type limits.
- Long paths with many edges making totals larger than individual weights.
- Close decimal weights making comparisons sensitive to rounding error.
- Data with negative edges if the algorithm is designed to support them.

Empirical measurement helps identify constant factors and arithmetic library overhead, but it does not replace proving bit bounds or proving numeric types do not overflow.

## 19. Common mistakes

- **Treating every addition as \(O(1)\).** This requires assuming values fit in machine words; big integers incur bit-length cost.
- **Considering only edge-weight length.** Path totals can require an extra \(O(\log V)\) bits.
- **Assuming 64-bit edge weights imply 64-bit distances.** One must multiply the weight bound by the maximum number of edges on a path.
- **Using INF and adding to it like an ordinary number.** This can overflow or turn an unreachable state into a bogus finite value.
- **Failing to separate arithmetic time from data-structure operation count.** A heap may perform many key comparisons, each big-number comparison having its own cost.
- **Ignoring string-number parsing cost.** Long weights take time to read and parse proportional to their encoding size.
- **Treating floating-point numbers as exact reals.** Constant-time operations do not eliminate rounding errors.
- **Using exact fractions without tracking numerator and denominator lengths.** Intermediate value sizes can grow across many additions.
- **Applying Dijkstra to negative edges.** A time bound cannot fix violated algorithm assumptions; choose an algorithm matching the weight conditions.
- **Ignoring negative cycles.** When distances are unbounded below, no finite value exists to store.
- **Using unit-cost bounds for arbitrary inputs.** One must state the value domain or use the corresponding bit model.

## 20. Practice exercises

**Exercise 1.** Edge weights are non-negative integers at most \(10^9\). The graph has \(V=10^6\) vertices. Estimate the number of bits needed for a finite shortest distance in the worst case.

**Answer hint:** A simple path has at most \(V-1\) edges. The sum does not exceed approximately \(10^6\times10^9=10^{15}\). This value needs about 50 bits since \(2^{49}<10^{15}<2^{50}\). The general bound is \(O(B+\log V)\).

**Exercise 2.** Why is Dijkstra's bound \(O((V+E)\log V)\) not always the time bound in the bit model?

**Answer hint:** That bound counts additions, key comparisons, and heap operations as constant-time operations. If distances have \(L\) bits, additions and comparisons can take \(O(L)\), and each heap operation can perform \(O(\log V)\) key comparisons. One must multiply by the appropriate number-length factor.

**Exercise 3.** Individual edges have 64-bit weights, while a path can contain 100,000 edges. What must be checked before using 64-bit signed integers for distances?

**Answer hint:** Compute an upper bound on the total weight of a simple path, such as \((V-1)W_{\max}\), and compare it against the numeric type's limit. A single edge's bound is not enough to prove the sum will not overflow.

**Exercise 4.** State one difference between using floating-point numbers and using integers in the smallest unit for monetary weights with two decimal places.

**Answer hint:** Floating-point numbers have hardware constant-time addition but can incur representation and rounding errors. Multiplying amounts by 100 to store as integers can represent values with up to two decimal places exactly, though total bounds and integer-type limits must still be checked.

## Conclusion

The assumption of \(O(1)\) weight addition and comparison holds only when values fit within one or a constant number of machine words. For big integers or arbitrary-precision representations, arithmetic cost depends on bit count. Paths can accumulate up to \((V-1)W_{\max}\), so distances need more bits than edge weights. Consequently, analyzing Dijkstra, Bellman-Ford, and Floyd-Warshall must combine operation counts with intermediate number lengths; memory analysis must also count the bits of weights, distances, and priority keys. Choosing safe numeric types, handling infinity separately, and checking overflow are parts of correctness, not merely implementation details.
