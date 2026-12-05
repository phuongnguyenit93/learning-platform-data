# Scalability when input size doubles or increases tenfold

An algorithm may run very fast with a few thousand elements yet become too slow when data grows to millions of elements. To predict scalability, we need to know how time, memory, and the amount of data transferred change as input size increases. Two intuitive tests commonly used are doubling the size and increasing it tenfold.

If an algorithm takes linear time, doubling the input usually increases the work by roughly two times. If time is quadratic, that same change can increase the work by about four times. With an exponential algorithm, increasing the input by even a modest amount can make running time increase dramatically. These relationships help us evaluate the data scale a solution can handle.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, algorithm evaluation combines asymptotic notation, loop analysis, recurrence relations, amortized and probabilistic analysis, lower bounds, parallel computing, I/O cost, and empirical measurement. This lesson focuses on comparison when the input increases by a factor, how to derive growth factors from cost functions, and the limitations of predicting solely from Big O notation.

## 1. Precisely defining input size

Before saying the input doubles, we must specify which quantity is increasing. The symbol \(n\) is commonly used for input size, yet \(n\) can be:

- The number of elements in an array or list.
- The number of characters or bytes of a string or file.
- The number of vertices \(V\) or edges \(E\) of a graph.
- The number of rows or columns of a matrix.
- The total number of bits needed to encode integers or data structures.
- The number of records, queries, or tasks to process.

These quantities cannot be automatically substituted for one another. For example, a square matrix with \(n\) rows and \(n\) columns contains \(n^2\) elements. If we double each dimension, the number of elements quadruples. If \(n\) is defined as the total number of elements, doubling the input size instead means the matrix has its total number of elements increase only twofold.

For graphs, doubling the number of vertices does not necessarily double the number of edges. Sparse graphs can have \(E=\Theta(V)\), while dense graphs can have \(E=\Theta(V^2)\). Therefore, an algorithm taking \(O(V+E)\) time will have different growth rates depending on graph structure.

In this lesson, when writing \(n\to kn\), we assume \(n\) is a clearly defined size parameter and all other properties of the input scale according to a consistent rule.

## 2. Growth factor when the input is multiplied by \(k\)

Let \(T(n)\) be the time function or another cost function when input size is \(n\). If the size increases from \(n\) to \(kn\), with \(k>1\), we examine the ratio:

\[
R_k(n)=\frac{T(kn)}{T(n)}.
\]

This ratio indicates how many times larger the new cost is compared to the old cost under the model under consideration.

- Doubling corresponds to \(k=2\):

\[
R_2(n)=\frac{T(2n)}{T(n)}.
\]

- Increasing tenfold corresponds to \(k=10\):

\[
R_{10}(n)=\frac{T(10n)}{T(n)}.
\]

If \(T(n)\) has a sufficiently regular growth formula, the ratio above enables direct prediction of the cost increase factor. In the following sections, we first compare common representative functions such as \(n\), \(n^2\), and \(2^n\).

## 3. Growth factors of common cost functions

The table below presents the factor of representative functions when replacing \(n\) by \(2n\) or \(10n\). For functions with additional lower-order terms, the factor usually approaches these values when \(n\) is sufficiently large.

| Representative function \(T(n)\) | When input doubles | When input increases tenfold |
|---|---:|---:|
| \(1\) | \(1\) | \(1\) |
| \(\log n\) | \(1+\frac{\log 2}{\log n}\), approaches 1 | \(1+\frac{\log 10}{\log n}\), approaches 1 |
| \(n\) | \(2\) | \(10\) |
| \(n\log n\) | \(2\frac{\log(2n)}{\log n}\), approaches 2 | \(10\frac{\log(10n)}{\log n}\), approaches 10 |
| \(n^2\) | \(4\) | \(100\) |
| \(n^3\) | \(8\) | \(1000\) |
| \(n^p\) | \(2^p\) | \(10^p\) |
| \(2^n\) | \(2^n\) | \(2^{9n}\) |

For the \(\log n\) row, the logarithm base does not affect the ratio. For \(n\log n\), the growth factor does not equal 2 or 10 at finite sizes, yet approaches those factors when \(n\) is large.

The values in the table are factors of **representative functions**. Knowing only \(T(n)=O(n^2)\) is not enough to assert that doubling the input makes actual running time increase exactly fourfold. Big O gives only an upper bound. To predict the ratio more accurately, we need a specific cost model or a tighter result along with assumptions about the growth form.

## 4. Constant and logarithmic algorithms

### 4.1. Constant time

If \(T(n)=c\), with \(c>0\) independent of \(n\), then:

\[
\frac{T(kn)}{T(n)}=\frac{c}{c}=1.
\]

Under the ideal model, increasing the input does not change the number of steps. For example, reading an element at a known index in a random-access array can be considered \(O(1)\) in the word-RAM model.

This does not mean a real program is unaffected by data size. If an array is too large, accesses can trigger cache misses or paging; if an index must be computed from a long key, processing the key may no longer be constant. The constant model applies to the operation defined in the computation model.

### 4.2. Logarithmic time

Consider:

\[
T(n)=\log n.
\]

When the input is multiplied by \(k\):

\[
\frac{T(kn)}{T(n)}
=\frac{\log(kn)}{\log n}
=1+\frac{\log k}{\log n}.
\]

For fixed \(k\), the second term approaches 0. Therefore:

\[
\lim_{n\to\infty}\frac{\log(kn)}{\log n}=1.
\]

This means doubling or increasing the input tenfold increases the logarithmic step count by only a small relative amount when \(n\) is large. This is one reason algorithms that halve the search space, such as binary search, scale well in comparison count.

However, increasing from \(n=10\) to \(10n=100\) can still produce a noticeable jump in step count. Limits describe the trend when \(n\) is large, and do not eliminate effects at finite sizes.

## 5. Linear and nearly linear algorithms

### 5.1. Linear time

If:

\[
T(n)=cn,
\]

then:

\[
\frac{T(kn)}{T(n)}
=\frac{ckn}{cn}=k.
\]

Therefore, doubling the input doubles the work; increasing the input tenfold increases the work tenfold. This is a pattern commonly seen when an algorithm must read or process each element a constant number of times.

For example, scanning an array to compute a sum requires one pass over \(n\) elements. If the number of elements increases from 100,000 to 200,000, the number of element-processing iterations doubles.

### 5.2. \(n\log n\) time

With:

\[
T(n)=cn\log n,
\]

we have:

\[
\frac{T(kn)}{T(n)}
=k\frac{\log(kn)}{\log n}
=k\left(1+\frac{\log k}{\log n}\right).
\]

As \(n\to\infty\), the ratio approaches \(k\). Therefore, for sufficiently large inputs, doubling increases the work nearly twofold; increasing tenfold increases the work nearly tenfold.

At finite sizes, the factor is still larger than \(k\) due to the growing logarithmic factor. For example, if \(n=1024\) and base-2 logarithm is used:

\[
\frac{T(2n)}{T(n)}
=2\frac{\log_2 2048}{\log_2 1024}
=2\cdot\frac{11}{10}=2.2.
\]

When increasing tenfold:

\[
\frac{T(10n)}{T(n)}
=10\frac{\log_2 10240}{\log_2 1024}
\approx10\cdot1.332\approx13.32.
\]

Therefore, the rule "\(n\log n\) grows nearly linearly" is an asymptotic description; at specific sizes, the change in the logarithm must also be included.

## 6. Polynomial algorithms

For the function:

\[
T(n)=cn^p,\qquad p>0,
\]

the growth factor when the input is multiplied by \(k\) is:

\[
\frac{T(kn)}{T(n)}
=\frac{c(kn)^p}{cn^p}=k^p.
\]

Therefore:

- Quadratic: doubling the input increases work 4 times; increasing tenfold increases it 100 times.
- Cubic: doubling increases work 8 times; increasing tenfold increases it 1,000 times.
- Quartic: doubling increases work 16 times; increasing tenfold increases it 10,000 times.

This is why the polynomial degree has a major effect on scalability. An \(O(n^3)\) algorithm may work well on small data yet become infeasible when the input increases several-fold.

### 6.1. Example: two nested loops

Consider an algorithm traversing all pairs of elements:

~~~text
for i = 0 to n - 1:
    for j = 0 to n - 1:
        process(A[i], A[j])
~~~

The inner body runs \(n\) times for each value of \(i\), and the outer loop runs \(n\) times. The total number of processing steps is \(n^2\). When the number of elements doubles:

\[
\frac{(2n)^2}{n^2}=4.
\]

When the number of elements increases tenfold:

\[
\frac{(10n)^2}{n^2}=100.
\]

If processing each pair has constant cost, these factors apply directly to the operation count. If the inner operation also depends on data or has variable cost, that cost must be multiplied into the model.

### 6.2. Functions with multiple components

Suppose:

\[
T(n)=an^2+bn\log n+cn+d,
\]

with \(a>0\). When \(n\) is sufficiently large, the \(an^2\) component dominates and \(T(n)=\Theta(n^2)\). The ratio:

\[
\frac{T(kn)}{T(n)}
\]

will approach \(k^2\) if the remaining components are of lower order. Yet at moderate sizes, the coefficients \(b,c,d\) can have a significant impact. If \(a\) is very small and \(d\) is large, the point at which the quadratic component dominates may lie outside practical data scales.

Therefore, asymptotic analysis describes long-term trends; practical predictions should retain significant components and constants when suitable data is available.

## 7. Exponential and factorial algorithms

### 7.1. Exponential time

Consider:

\[
T(n)=c a^n,\qquad a>1.
\]

When the input increases from \(n\) to \(kn\):

\[
\frac{T(kn)}{T(n)}
=\frac{ca^{kn}}{ca^n}
=a^{(k-1)n}.
\]

For \(k=2\), the factor is \(a^n\). For \(k=10\), the factor is \(a^{9n}\). The factor is not a small constant like 2, 4, or 10; it grows with the input size itself.

For example, with \(T(n)=2^n\), increasing the input from \(n\) to \(2n\) increases the representative function by:

\[
\frac{2^{2n}}{2^n}=2^n.
\]

Simply increasing the input by an amount \(n\) already increases the step count by a factor of \(2^n\). This is a sign that an algorithm can lose scalability very quickly.

### 7.2. Factorial time

For \(T(n)=n!\), when multiplying size by \(k\):

\[
\frac{T(kn)}{T(n)}
=\frac{(kn)!}{n!}
=(n+1)(n+2)\cdots(kn).
\]

This product has \((k-1)n\) factors. For \(k>1\), each factor lies between \(n+1\) and \(kn\), so:

\[
(n+1)^{(k-1)n}
\le \frac{(kn)!}{n!}
\le (kn)^{(k-1)n}.
\]

The factor grows enormously. Algorithms enumerating all permutations can take time proportional to \(n!\), so even slightly increasing the number of objects can cause the number of cases to examine to explode.

## 8. Numerical example: predicting from an initial measured time

Suppose a program takes 2 seconds to process \(n=100,000\) elements. We use ideal models to estimate as size increases.

| Time model | Approximate \(T(2n)/T(n)\) | Time at \(2n\) | Approximate \(T(10n)/T(n)\) | Time at \(10n\) |
|---|---:|---:|---:|---:|
| Linear \(n\) | 2 | 4 seconds | 10 | 20 seconds |
| \(n\log n\) | about 2.12 | about 4.24 seconds | about 12.00 | about 24.00 seconds |
| Quadratic \(n^2\) | 4 | 8 seconds | 100 | 200 seconds |
| Cubic \(n^3\) | 8 | 16 seconds | 1000 | 2000 seconds |

The numbers in the table assume running time follows the exact representative function, with the same cost constants and no changes in hardware, caches, memory, or I/O. They are estimates to understand trends, not guarantees of actual running time.

If a real program increases from 2 seconds to 5 seconds when the input doubles, there may be extra overhead, changes in cache behavior, or the time model may not be purely linear. Multiple sizes must be measured and assumptions verified before concluding.

## 9. Scalability of memory

Scalability does not concern only time. Memory also has a function of input size, denoted \(S(n)\).

- \(S(n)=O(1)\): auxiliary memory does not grow with \(n\), under the chosen model.
- \(S(n)=\Theta(n)\): auxiliary capacity doubles when the input doubles under the linear model.
- \(S(n)=\Theta(n^2)\): capacity quadruples when the input doubles under the quadratic model.

For example, graph traversal algorithms using adjacency lists usually need memory proportional to \(V+E\). If the graph is sparse with \(E=\Theta(V)\), memory grows nearly linearly with the number of vertices. If storing an adjacency matrix, memory is proportional to \(V^2\); doubling the number of vertices quadruples the number of matrix cells.

Auxiliary memory must be distinguished from total memory. An algorithm may need only \(O(1)\) auxiliary memory yet the input still occupies \(O(n)\) or \(O(n^2)\). When evaluating feasibility on a machine with limited RAM, include input data, intermediate structures, output, and runtime environment memory.

## 10. Scalability of I/O and data transfer

If an algorithm must read an entire file of \(N\) bytes, the amount of data read is at least proportional to \(N\). When file size doubles or increases tenfold, the number of bytes to read also increases accordingly.

In a block I/O model, each transfer moves \(B\) bytes. The number of sequential transfers is approximately:

\[
Q(N)=\left\lceil\frac{N}{B}\right\rceil.
\]

When \(N\) is much larger than \(B\), increasing \(N\) by a factor of \(k\) increases the number of blocks to read by nearly \(k\) times. However, random access can increase the number of I/O operations far beyond the useful byte count, because each access touches a different block.

For network communication, a simple model for a message of \(M\) bytes is:

\[
T_{\mathrm{msg}}\approx\alpha+\beta M,
\]

where \(\alpha\) is startup latency and \(\beta\) is transfer time per byte. If data size increases while keeping the number of messages constant, the data-transfer component grows with \(M\). If the number of messages also increases, latency cost can rise further.

Therefore, when evaluating an algorithm processing large data, one must consider CPU operation count, memory capacity, bytes read/written, and access pattern. An algorithm with linear computation time can still be slow if it performs multiple file passes or random accesses causing heavy I/O.

## 11. Scalability in parallel computing

When \(P\) processors are available, parallel time depends not only on total work \(W(n)\), but also on depth or critical path \(D(n)\), communication cost, and synchronization.

A commonly used ideal lower bound is:

\[
T_P(n)\ge
\max\left(\frac{W(n)}{P},D(n)\right).
\]

If \(P\) is held fixed and the input increases, total work still increases according to the algorithm's rule. If the number of processors is increased alongside the input, time can be kept steady in some ideal models, yet only when there is enough parallel work and data transfer cost does not become a bottleneck.

Two common evaluation approaches:

- **Strong scaling:** keeping a single problem fixed and increasing the number of processors to see how time decreases.
- **Weak scaling:** increasing problem size along with the number of processors, usually keeping work per processor roughly constant.

When the input doubles or increases tenfold, it must be stated clearly whether the number of processors changes. If \(P\) is fixed, we are measuring the effect of larger data on the same computing resources. If \(P\) also increases, that is a question of parallel scalability and communication.

## 12. Limits of inferring factors solely from Big O

Big O is an upper bound, not an exact formula. If we know:

\[
T(n)=O(n^2),
\]

we only know a quadratic upper bound exists. The actual function could be \(n\), \(n\log n\), \(n^2\), or even smaller. Therefore, one cannot conclude from \(O(n^2)\) alone that doubling the input will make running time increase exactly fourfold.

Even when knowing \(T(n)=\Theta(n^2)\), we still only have two bounds up to constant factors. That does not automatically guarantee the limit:

\[
\lim_{n\to\infty}\frac{T(2n)}{T(n)}=4.
\]

For example, a function with a coefficient oscillating in \(n\) can still belong to \(\Theta(n^2)\) while the ratio above does not converge. To conclude a factor of 4, we need a stronger assumption, such as \(T(n)\sim c n^2\) with \(c>0\), or a cost model of a specific polynomial form with a dominating quadratic component.

Therefore, distinguish:

- **Asymptotic class:** states a growth bound such as \(O(n^2)\) or \(\Theta(n^2)\).
- **Growth model:** a specific expression such as \(an^2+bn+c\).
- **Empirical measurement model:** estimates based on measured times and resources at different sizes.

These three levels complement one another, yet cannot replace one another.

## 13. Empirical measurement when doubling and increasing tenfold

To test a program's scalability, we can measure at a sequence of sizes \(n,2n,4n,\ldots\), and if resources permit, add \(10n\) checkpoints.

Procedure:

1. **Fix the input definition.** Clearly record whether \(n\) is element count, byte count, vertex count, or another quantity.
2. **Keep data structure equivalent.** If testing graphs, maintain corresponding density or edge-generation rules; if testing strings, preserve length distributions and alphabet.
3. **Measure multiple sizes.** Do not infer a rule from only two measurement points.
4. **Separate computation and I/O time.** Record data reading, processing, and result writing separately if they may dominate.
5. **Repeat measurements.** Use multiple runs, take the median or appropriate percentiles, and record variance.
6. **Track memory.** Record peak memory, allocation volume, and signs of paging or running out of RAM.
7. **Record hardware conditions.** Same machine, thread count, optimization settings, operating system, and background load if direct comparison is desired.
8. **Compute measured ratios.** For measured time \(t(n)\), compute \(t(2n)/t(n)\) and \(t(10n)/t(n)\) when sufficient data is available.
9. **Compare with the model.** Check whether the ratios approach predictions, and investigate causes if discrepancies are large.

If the input increases tenfold yet time only triples, perhaps the algorithm does not process every element in all cases, larger data utilizes caches better, or fixed overhead accounted for a large share in the initial run. If time increases thirtyfold, there may be superlinear overhead, extra I/O, or data-structure changes. One should not conclude immediately from a single ratio; check the input and repeat trials.

### 13.1. Using measured ratios to identify trends

Suppose we measure:

| Size | Time |
|---:|---:|
| \(n\) | \(t_1\) |
| \(2n\) | \(t_2\) |
| \(4n\) | \(t_3\) |
| \(8n\) | \(t_4\) |

We compute:

\[
r_1=\frac{t_2}{t_1},\qquad
r_2=\frac{t_3}{t_2},\qquad
r_3=\frac{t_4}{t_3}.
\]

If the ratios stabilize around 2, the data may fit a linear trend. If they stabilize around 4, a quadratic trend may be a reasonable hypothesis. If the ratio increases with size, there may exist a superlinear component or a bottleneck appearing when exceeding cache thresholds.

This is a trend-identification method, not a complexity proof. A finite number of measurements cannot replace algorithm analysis or bound proofs.

## 14. How to use results to decide operational scale

When predicting whether a solution can handle larger inputs, combine three types of information:

- **Theoretical analysis:** determine time, memory, I/O functions, and dominant parameters.
- **Empirical measurement:** determine constants, performance thresholds, and real system behavior.
- **Operational limits:** maximum time, RAM, bandwidth, storage capacity, and number of processors.

For example, if an algorithm takes nearly \(n^2\) time, increasing data from 100,000 to 1,000,000 elements can increase operation count by roughly 100 times. If the initial time is already close to the allowed limit, the solution is unlikely to meet the new scale even on a slightly faster computer. It may be necessary to change the algorithm, reduce the number of pairs considered, use an appropriate data structure, or process in batches.

If an algorithm takes nearly \(n\log n\) time, increasing data tenfold usually increases work by nearly tenfold, plus the increase from the logarithm. This usually scales much more easily than quadratic, yet memory and I/O must still be checked because larger data can exceed RAM.

One should not rely solely on time. A linear algorithm may need to store the entire input in RAM; an algorithm with small auxiliary memory yet multiple file passes may be disk-bound. Scalability is the combined outcome of all required resources.

## 15. Common mistakes

- **Failing to define \(n\).** Increasing the number of matrix rows differs from increasing total elements; increasing graph vertices differs from increasing edges.
- **Treating the growth factor as an exact value from Big O.** Big O is only an upper bound; even \(\Theta\) does not guarantee the ratio has an exact limit.
- **Ignoring the logarithmic factor.** \(n\log n\) does not increase by exactly \(k\) times at all finite sizes when \(n\) increases by \(k\) times.
- **Applying linear rules to data whose structure changes.** Graphs can become denser as vertex count increases, making edge count grow faster.
- **Ignoring constants and fixed costs.** At small sizes, initialization and I/O can dominate; only at large sizes do asymptotic components become clear.
- **Measuring only two sizes.** Two measurement points are insufficient to reliably identify a growth rule.
- **Failing to keep test conditions consistent.** Changing thread count, data, hardware, or configuration can make ratios no longer directly comparable.
- **Looking only at CPU time.** Memory, I/O, network, and parallel synchronization can become bottlenecks.
- **Confusing data scaling with compute-resource scaling.** If processor count also increases, strong scaling and weak scaling must be distinguished.

## 16. Self-check

**Question 1.** If \(T(n)=cn^2\), when the input doubles, how many times does the modeled time increase?

**Answer:** \(T(2n)/T(n)=c(2n)^2/(cn^2)=4\). Time increases fourfold.

**Question 2.** If \(T(n)=cn\), when the input increases tenfold, how many times does the modeled time increase?

**Answer:** \(T(10n)/T(n)=10\). Time increases tenfold.

**Question 3.** For \(T(n)=n\log n\), what is the growth factor when the input is multiplied by \(k\)?

**Answer:** \(k\log(kn)/\log n=k(1+\log k/\log n)\), approaching \(k\) as \(n\) grows large.

**Question 4.** Why can we not conclude running time increases exactly fourfold knowing an algorithm belongs to \(O(n^2)\)?

**Answer:** \(O(n^2)\) gives only an upper bound. The actual function could grow linearly, as \(n\log n\), or slower; a specific cost model is needed to compute the ratio.

**Question 5.** A square matrix doubles its number of rows and columns. How does the number of elements change?

**Answer:** From \(n^2\) to \((2n)^2=4n^2\), that is, it quadruples.

**Question 6.** Why is it necessary to measure multiple input sizes instead of only measuring \(n\) and \(2n\)?

**Answer:** A single pair of measurements can be affected by constants, caches, I/O, or system noise. Multiple sizes help observe the trend and detect thresholds where performance changes.

---

To evaluate scalability, first define the input size properly and identify the resource function to observe. Then compute the ratio \(T(kn)/T(n)\) for the appropriate growth model, distinguish asymptotic predictions from measured times, and simultaneously check memory, I/O, and parallel resources. Doubling and tenfolding tests are an intuitive way to understand the impact of scale, yet reliable conclusions require combining analysis and experimentation.
