# Selecting representative input sizes and distributions

## Learning objectives

After this lesson, you can:

- Describe a workload by input size, structure, and distribution instead of recording only a single number \(n\).
- Choose multiple size levels to observe growth trends and regime transitions of an algorithm.
- Distinguish data representative of practical usage from data testing worst-case behavior.
- Design datasets following uniform, skewed, clustered, ordered, nearly-ordered, and adversarial distributions.
- Select auxiliary parameters suitable for each domain such as graphs, strings, hash tables, matrices, and transactional data.
- Use stratified sampling to avoid overlooking important input groups.
- Combine real traces with controlled synthetic data.
- Fix seeds, generator versions, and data descriptions so experiments are reproducible.
- Avoid bias from choosing sizes that are too small, distributions that are too favorable, or reporting only a single average result.
- Build a matrix of input sizes and distributions for measuring time, memory, I/O, and solution quality.

## 1. Why must we select representative data?

Empirical analysis measures an algorithm's behavior on concrete inputs. Results are only meaningful when the inputs reflect situations the algorithm will encounter or help test the hypothesis under study.

A benchmark using only random integer arrays can evaluate one aspect of a sorting algorithm, but is insufficient to conclude the algorithm performs well on nearly-sorted data, data with many duplicate keys, or skewed distributions.

Similarly, measuring a graph algorithm on a sparse random graph does not represent social network graphs with strongly skewed degree distributions, structured grid graphs, or nearly complete graphs.

Two factors need to be varied independently:

1. **Size:** how many elements, vertices, edges, queries, or bytes of data?
2. **Distribution and structure:** how are the elements organized, distributed, or correlated with one another?

A good experimental suite must vary both factors purposefully. If we only increase size while always keeping a favorable data pattern, we may miss bottlenecks that appear under other distributions.

## 2. Modeling the workload

A workload can be described by the parameter tuple:

\[
W=(n,\theta,D,M),
\]

where:

- \(n\): primary input size.
- \(\theta\): additional structural parameters.
- \(D\): data generation rule or distribution.
- \(M\): operation mix or sequence of requests the algorithm must process.

For example, for a hash table:

- \(n\): number of inserted keys.
- \(\theta\): key length, load factor, number of duplicate keys.
- \(D\): uniformly distributed keys, Zipf distribution, or keys concentrated in one region.
- \(M\): ratio of insert, lookup, and delete operations.

For graphs:

- \(n=|V|\): number of vertices.
- \(\theta\): number of edges, average degree, number of connected components.
- \(D\): grid graph, sparse random, dense random, or skewed degree distribution.
- \(M\): BFS, shortest path, connectivity queries, or edge updates.

This model reminds us that simply writing \(n=10^6\) is not enough to describe the input. Two instances of the same size can incur very different costs.

## 3. Input size must reflect actual work

The notation \(n\) usually represents the number of elements, yet each domain has an appropriate size unit:

| Problem domain | Common primary size | Secondary parameters to record |
|---|---|---|
| Arrays and sorting | Number of elements \(n\) | Key type, distinct keys, degree of order |
| Graphs | Vertices \(V\), edges \(E\) | Density, degree distribution, connected components |
| Strings | Total characters or bytes | String length, alphabet, repetition level |
| Hash tables | Number of keys \(n\) | Load factor, key length, duplicate ratio |
| Matrices | Rows, columns, and elements | Non-zero density, memory layout |
| Databases | Number of records and byte size | Number of columns, field length, indexes |
| Query systems | Number of queries | Read/write ratio, key skew, locality |

If numeric data has very large values, one must distinguish the count of elements from the bit length of values. An array of one million 32-bit integers and one million integers with thousands of bits do not have the same storage and arithmetic costs.

When the goal is to evaluate complexity in terms of encoding size, one must record the total number of bytes or total bits of input, not just record count.

## 4. Choosing a size sequence to observe growth trends

A single size only shows time at one point. To observe growth trends, multiple sizes are needed.

A useful choice is a geometric sequence:

\[
n_i=n_0r^i,\qquad r>1.
\]

For example, with \(r=2\):

\[
1\,000,\ 2\,000,\ 4\,000,\ 8\,000,\ 16\,000,\ 32\,000.
\]

A geometric sequence helps observe by what factor time, memory, or operation count increases when the input doubles.

If an algorithm has time close to \(O(n)\), doubling \(n\) typically nearly doubles the time. With \(O(n^2)\), the ratio may be close to 4. This is only a model expectation holding other factors constant; cache, I/O, and constants can shift results.

The size sequence does not need to start from a fixed value. Choose \(n_0\) based on execution cost, data size, and experimental budget.

## 5. Combining geometric steps and fine steps

A geometric sequence is suitable for observing overall trends, but can skip over important transition points.

For example, an algorithm might fit comfortably in cache at 24,000 elements and spill out of cache at 28,000 elements. If we only measure 16,000 and 32,000, we know a change occurred but do not see the transition point clearly.

A practical design combines:

- A geometric sequence to span multiple orders of magnitude.
- Small steps around suspected thresholds of change.
- A few very small sizes to inspect initialization overhead.
- The largest size runnable within budget to observe resource limits.

Example:

| Region | Sample sizes | Purpose |
|---|---|---|
| Small | 100, 250, 500 | Initialization cost and constants |
| Medium | 1k, 2k, 4k, 8k | Growth trend |
| Near threshold | 12k, 16k, 20k, 24k | Finding cache or memory transition points |
| Large | 32k, 64k, 128k | Scalability and resource limits |

The numbers must be adjusted to the application and hardware. What matters is recording the rationale for choosing each region.

## 6. Resource thresholds and regime transitions

An algorithm may operate across several regimes:

- Data fits entirely inside L1, L2, or LLC cache.
- Working set exceeds cache but remains in RAM.
- Data exceeds RAM and must use external storage.
- A hash table shifts from low to high load factor.
- A data structure must resize or rehash.
- Task count exceeds worker count and incurs scheduling overhead.
- A graph shifts from sparse to dense.

Benchmark sizes should have samples on both sides of a threshold and near the threshold. Otherwise, average results can hide a major shift in behavior.

Whenever possible, estimate the threshold from system configuration or memory models, then confirm by measurement. Do not infer that a transition occurred from a single jump in time.

## 7. Small, medium, large, and extreme sizes

Four size groups can serve different questions:

- **Small:** does the algorithm have significant startup or allocation overhead?
- **Medium:** is performance stable under common workloads?
- **Large:** what are the growth trend and scalability?
- **Extreme:** where does the algorithm hit RAM, cache, I/O, or time limits?

Not every experiment needs to run extreme sizes. If a cubic algorithm already takes hours at medium sizes, attempting extreme sizes may yield little additional useful information.

Budgets should be defined beforehand: maximum time per run, maximum memory, number of repetitions, and number of configurations to compare.

## 8. Uniform and skewed distributions

A uniform distribution is commonly used as a baseline. Each value in the domain is chosen with roughly equal probability.

However, many real workloads have skewed distributions:

- Some keys are accessed far more frequently than most other keys.
- Some vertices have very high degree, while most vertices have low degree.
- Some customers generate many more transactions than others.
- Some substrings appear repeatedly many times.

A skewed distribution can be modeled using Zipf:

\[
P(X=i)=\frac{1/i^s}{\sum_{j=1}^{N}1/j^s},
\]

where \(s\geq0\) controls the degree of skew.

- \(s=0\): uniform distribution.
- Larger \(s\): probability concentrates more heavily on low-ranked values.
- The larger \(s\) is, the greater the share of accesses captured by a small group of values.

Skewed distributions can improve caching through reuse of hot keys, but can also cause contention if multiple workers access the same key simultaneously.

## 9. Clustered data and locality

Clustered data arises when related elements lie near each other or are accessed within the same time window.

For example:

- Records belonging to the same customer are accessed consecutively.
- Vertices within the same community are traversed frequently.
- Nearby elements in an array are processed in blocks.
- Queries focus on a group of keys during a phase.

Locality has two common forms:

- **Temporal locality:** recently used data is likely to be used again soon.
- **Spatial locality:** data near a recently accessed location is likely to be used next.

If a benchmark generates only independent random accesses, it may fail to reflect the locality of real workloads. Conversely, if data is arranged too favorably, the algorithm may gain an unrepresentative advantage.

One should design both high-locality traces and low-locality traces to learn which property the algorithm depends on.

## 10. Ordered, reversed, and nearly-ordered data

For sorting or sequence-processing algorithms, order distribution is an important parameter.

Groups to consider:

1. **Random:** element order is shuffled.
2. **Ascending:** data is ordered in the direction the algorithm expects.
3. **Descending:** order is opposite to the expected direction.
4. **Nearly sorted:** only a small fraction of elements are displaced.
5. **Many runs:** data consists of individually sorted segments.
6. **Structured permutations:** elements are swapped according to a deterministic rule.

For nearly-sorted data, one can control the number of inversions or the fraction of displaced elements. Data should not merely be called "nearly sorted" without describing how it was generated.

An adaptive sorting algorithm can run very quickly on sorted sequences yet slower on random ones. Both results are valuable if the distribution is clearly stated.

## 11. Duplicate keys and cardinality

Cardinality is the number of distinct values in the data.

An array of \(n\) elements can have:

- \(n\) distinct values.
- \(n/10\) distinct values.
- Only a few values repeated many times.

The duplicate ratio affects:

- Number of equal-key comparisons in sorting.
- Key set size in a hash table.
- Compressibility.
- Result size of grouping or join operations.
- Balance of search trees.
- Effective branching factor in set-processing algorithms.

When benchmarking, record both \(n\) and cardinality \(d\), or the ratio:

\[
\rho=\frac dn.
\]

For example, \(\rho=1\) means all elements are distinct; \(\rho=0.01\) means the number of distinct values is about 1% of the element count.

## 12. Adversarial distributions and worst cases

Representative data and adversarial data serve two distinct purposes.

- **Representative data:** models common workloads to estimate performance in practical use.
- **Adversarial data:** deliberately constructed to trigger worst cases, expose limits, or verify guarantees.

For example:

- A hash table receives keys causing many collisions.
- Quicksort receives inputs causing pivot selection to be repeatedly lopsided.
- A search tree receives an insertion order that degenerates the tree into a list.
- A greedy algorithm receives data causing local choices to yield a poor solution.
- A scheduler receives tasks with highly uneven processing times.

Adversarial data should not be mixed into realistic workload ratios without labeling. Nor should adversarial data be ignored just because it is rare in production; it is useful for checking bounds and robustness.

## 13. Distributions by problem domain

Each domain requires its own representative parameter set.

### Graphs

One can choose:

- Path graphs, trees, grids, and bipartite graphs.
- Sparse or dense random graphs.
- Graphs with near-uniform degree distribution.
- Graphs with some hub vertices and a heavy degree tail.
- Graphs with multiple connected components.
- Graphs with communities or clusters.

Record \(V\), \(E\), density:

\[
d=\frac{2E}{V(V-1)}
\]

for simple undirected graphs, along with average degree and relevant degree statistics.

### Strings and text

One can vary:

- Total characters or bytes.
- Mean and quantiles of string length.
- Alphabet size.
- Repeated character rate.
- Substring repetition level.
- Natural text, source code, logs, or random data.

### Hash tables

Record:

- Number of keys.
- Load factor.
- Key length.
- Duplicate rate.
- Access frequency distribution.
- Insert, lookup, and delete ratios.
- Hash distribution quality or collision scenario.

### Matrices

Record row count, column count, non-zero element density, row-major or column-major layout, and spatial distribution of non-zero elements. Dense and sparse matrices can have very different costs.

## 14. Operation mix is also part of the distribution

A data structure or online system typically processes a sequence of operations, not just a static dataset.

For example, a database workload might consist of:

- 90% reads, 10% writes.
- 50% reads, 50% writes.
- 10% reads, 90% writes.

The three mixes can yield very different behaviors even with the same total operation count.

One also needs to inspect operation ordering:

- Insert everything first, then query.
- Interleave inserts and queries.
- Repeatedly query a set of hot keys.
- Deletions and insertions causing frequent structural changes.
- Batched access versus per-request access.

For online algorithms, the request sequence and the state prior to each request can matter more than a simple frequency histogram.

## 15. Stratified sampling

If a real workload has multiple groups, simple random sampling may miss rare yet important groups.

Stratified sampling divides the data into groups before selecting samples.

For example, with search requests:

- Common query group.
- Infrequent query group.
- Hot-key group.
- Rare-key group.
- Queries returning empty results.
- Queries returning very many results.

We can sample within each group and measure them separately. When an aggregate number is needed, use weights reflecting actual occurrence rates:

\[
\bar T=\sum_{i=1}^{g}w_i\bar T_i,
\qquad
\sum_{i=1}^{g}w_i=1,
\]

where \(w_i\) is the workload weight of group \(i\), and \(\bar T_i\) is the mean time or metric to aggregate in the group.

Per-group results must also be reported. A weighted average can hide a small group with very high latency.

## 16. Using real traces and synthetic data

The two data sources have different strengths.

**Real traces** reflect true structure, locality, and correlations. However:

- They may be hard to share or reproduce.
- They may contain sensitive information.
- The collection time window may not represent the future.
- They may be influenced by software versions or user changes.

**Synthetic data** allows control over individual parameters:

- Easy to recreate using a seed.
- Easy to create rare or adversarial cases.
- Easy to scale size systematically.
- Easy to vary a single factor to observe its impact.

The drawback is that generators may produce overly simple data or fail to capture correlations present in real workloads.

A reliable design often uses appropriately processed real traces as a baseline, then supplements with synthetic data to control factors and broaden coverage.

## 17. Avoiding bias when selecting data

A benchmark can inadvertently be biased to make an algorithm look better.

Common situations:

- Selecting only inputs for which the algorithm was specifically optimized.
- Choosing sizes so small that data always stays in cache.
- Using only uniform distributions when production has strong skew.
- Omitting cases with many duplicate keys.
- Dropping slow queries without stating a reason.
- Choosing random seeds after seeing results and keeping only favorable seeds.
- Reporting only the fastest run.
- Comparing algorithms on datasets of different sizes or structures.

Ways to reduce bias:

1. Write the data selection plan before viewing results.
2. Specify criteria for including or excluding samples.
3. Use multiple independent seeds.
4. Report every predefined workload group.
5. Keep a separate evaluation set if parameters are tuned on data.
6. Label clearly which data is representative and which is adversarial.

## 18. Reproducing data with seeds and generators

For random data, a seed enables recreating the same pseudo-random sequence if the generator and generation algorithm remain unchanged.

A data profile should record:

- Generator name and version.
- Seed.
- Size.
- Distribution.
- Distribution parameters.
- Order of generation steps.
- Data format version.
- Hash of the data file if saved to disk.

Example:

~~~text
dataset: array-skewed-01
generator: workload-gen 2.1
seed: 481516
n: 1000000
key_range: 10000
distribution: zipf
zipf_s: 1.2
duplicate_ratio: 0.75
order: shuffled
~~~

A fixed seed does not guarantee reproducibility if the generator version or call order changes. When strict reproducibility is required, store both the data file or its hash alongside generation metadata.

## 19. Generating data outside the timed region

If the goal is to measure the algorithm, data should normally be created before starting the timer.

For example, when measuring sorting:

1. Generate the array.
2. Make identical copies for each algorithm.
3. Start the clock.
4. Run the sorting algorithm.
5. Stop the clock.
6. Verify the result after measuring.

If array generation time is included, the benchmark measures the data generator as well, not just the sorting algorithm.

However, if a real application must receive and decode data before processing, a separate experiment measuring the entire pipeline may be needed. Clearly separate:

- Benchmark data creation time.
- Input loading or decoding time.
- Algorithm time.
- Verification or result writing time.

Do not exclude a step from the timed region if that step is a mandatory part of the production workload.

## 20. Avoiding unintended cache warmup effects

Running multiple times on the same data can leave data in cache or page cache. Subsequent runs may be faster even though the algorithm has not changed.

Depending on the goal, it may be necessary to measure separately:

- **Warm-cache:** data was recently accessed.
- **Cold-cache:** data is not yet in the target cache level, to the extent controllable.
- **Steady-state:** the system has passed startup and is operating steadily.

A run should not be called cold-cache just because the program started recently. The OS may still hold files in page cache, or the data may have been touched by the generator.

Document how cache state is prepared. If full control is not possible, state that limitation rather than claiming an unverified state.

## 21. Choosing distributions according to the hypothesis being tested

Each data group should answer a specific question.

Example:

| Hypothesis | Distribution or structure to test |
|---|---|
| Algorithm exploits nearly-sorted data | Sorted and nearly-sorted sequences |
| Hash map is sensitive to hot keys | Zipf accesses and uniform accesses |
| BFS is sensitive to graph density | Sparse, medium, and dense graphs |
| Cache benefits from locality | Clustered traces and random traces |
| Algorithm is affected by duplicate keys | High and low cardinality |
| External sort is I/O-bound | Data fitting in RAM and exceeding RAM |
| Scheduler is sensitive to task duration skew | Uniform tasks and heavy-tailed tasks |

There is no need to test every imaginable distribution. Choose distributions based on the mechanisms the algorithm uses and the characteristics of the target workload.

## 22. Example benchmark design for sorting algorithms

Suppose we want to compare two sorting algorithms on integer arrays.

Choose sizes:

\[
n\in\{10^3,2\cdot10^3,4\cdot10^3,\ldots,10^6\}.
\]

For each size, create groups:

1. Uniformly random integers across a wide domain.
2. Ascending sequence.
3. Descending sequence.
4. Nearly-sorted sequence with a controlled shuffle fraction.
5. Sequence with many duplicate values.
6. Sequence consisting of multiple sorted runs.
7. Adversarial data targeting the pivot rule if the algorithm uses quicksort.

Keep the same input array for both algorithms in each comparison pair. Use multiple seeds to avoid concluding based on a single permutation.

Report time per group. If combining into a single average, the weight of each group must reflect the expected workload and be explicitly stated.

## 23. Example benchmark design for graphs

Suppose we evaluate BFS and a shortest-path algorithm.

Do not choose only vertex count \(V\). We must control edge count \(E\), density, and structure:

- Path graph: large diameter, low degree.
- Balanced tree: structured depth and branching.
- Two-dimensional grid: geometric locality.
- Sparse random graph: low average degree.
- Dense graph: many edges per vertex.
- Graph with hubs: a few vertices with very high degree.
- Multi-component graph: multiple disconnected regions.

For a simple undirected graph, density:

\[
d=\frac{2E}{V(V-1)}.
\]

Two graphs with the same \(V\), where one has \(E=O(V)\) and the other has \(E=\Theta(V^2)\), will have very different storage and edge-traversal costs.

When comparing, record whether an adjacency list or adjacency matrix representation is used, since data representation also affects time and memory.

## 24. Example benchmark design for hash tables

A hash table benchmark should vary:

- Number of keys \(n\).
- Load factor \(\alpha=n/C\), where \(C\) is the number of buckets or corresponding capacity.
- Duplicate key ratio.
- Key length.
- Key distribution.
- Ratio of successful and unsuccessful lookups.
- Ratio of insert, lookup, and delete.
- Access frequency distribution.

For example, compare two workloads:

- Uniform: every key has roughly equal access probability.
- Zipf: a small group of keys is accessed very frequently.

If the hash table uses a cache or hot-key optimization, the two workloads can produce very different results. If the hash function distributes poorly, a special key set can also create many collisions.

Collisions due to hash structure must be distinguished from access frequency skew. A hot key does not necessarily cause a hash collision.

## 25. Experimental design matrix

Do not multiply every size by every distribution if the number of configurations becomes too large.

A three-tier matrix can be constructed:

- Core datasets representing common workloads.
- Extended datasets testing secondary factors.
- Adversarial datasets testing limits.

Example:

| Group | Size | Distribution | Seeds | Goal |
|---|---|---|---:|---|
| Core | Small, medium, large | Common distributions | 5 | Primary comparison |
| Locality | Medium, large | Clustered, nearly ordered | 5 | Reuse evaluation |
| Skew | Medium, large | Zipf or hub | 5 | Skew evaluation |
| Edge | Small, medium | Many duplicates, empty, boundary | 3 | Special case testing |
| Adversarial | Medium | Deliberately bad patterns | 3 | Limit testing |

The seed counts in the table are just examples. Choose repetition counts based on variability and desired statistical precision.

## 26. Choosing repetition counts and execution order

Representative input data does not automatically make measurements reliable. Running time still fluctuates due to OS, CPU, temperature, memory, and other processes.

A measurement plan should:

1. Run warm-up if the runtime or JIT requires initialization.
2. Repeat each configuration multiple times.
3. Shuffle the execution order of algorithms or configurations to reduce time-based bias.
4. Use the same datasets for algorithms being compared.
5. Record median, mean, and appropriate dispersion.
6. Report p90 or p95 if tail latency matters.
7. Record excluded runs and the reasons.

If each repetition uses a new seed, those are independent datasets. If the same data is used multiple times, the runs mainly measure system variance on that single input. The two kinds of repetition answer different questions and should be distinguished.

## 27. Means can hide slow groups

Suppose a workload has two groups:

- 95% of requests take 1 ms.
- 5% of requests take 100 ms.

The mean time is:

\[
0.95(1)+0.05(100)=5.95\text{ ms}.
\]

The mean of 5.95 ms does not clearly show that 5% of requests are as slow as 100 ms.

Therefore, in addition to the mean, one can report:

- Median (p50).
- p90.
- p95.
- p99.
- Maximum value in the measured set, along with sample count.

For workloads with distinct groups, report quantiles per group. Do not just pool all requests if a small group has major operational significance.

## 28. Separating tuning data and evaluation data

If an algorithm has parameters to tune, such as block size, algorithm-switching threshold, or load factor, the same dataset should not be used both to select parameters and to claim general performance.

One can split into:

- **Tuning set:** used to select parameters or configurations.
- **Evaluation set:** used to measure final results.
- **Adversarial set:** used to test robustness and limits.

If the workload evolves over time, keep a time period after tuning as the evaluation set. This helps detect configurations that only fit historical data.

There is no need for a fixed split ratio across all projects. The split depends on data volume, goals, and how much the workload shifts.

## 29. Controlling data validity

Before running a benchmark, verify:

- Element count matches expected size.
- Actual distribution is close to requested parameters.
- No integer overflow or type conversion bugs occurred during data generation.
- Data is not unintentionally empty.
- Duplicate ratio, order level, or density matches the design.
- Algorithms receive the same logical data.
- Outputs are checked by an independent verifier if possible.

For example, requesting Zipf data generation does not mean the actual distribution automatically matches Zipf. Compute a histogram or summary statistics to confirm.

For graphs, check vertex count, edge count, degree, and component count. For nearly-sorted arrays, measure inversion rate or the chosen disorder metric.

## 30. Recording a profile for each dataset

A manifest helps others understand and recreate the benchmark.

Example:

~~~yaml
dataset_id: sort-nearly-ordered-1m-seed-17
domain: integer-array
size:
  elements: 1000000
  bytes: 8000000
distribution:
  type: nearly-sorted
  disorder_fraction: 0.02
  duplicate_ratio: 0.10
generator:
  name: benchmark-generator
  version: 1.4.0
  seed: 17
purpose:
  group: representative
  hypothesis: adaptive-sort-benefits-from-existing-order
validation:
  sortedness_measure: inversion-sample
  checksum: "..."
~~~

The manifest can be stored alongside benchmark data in an experimental system. This lesson merely illustrates the structure of information to record; the exact format depends on project tooling.

If data is taken from real traces, the manifest should record the time window, filters, anonymization or removal of sensitive fields, and the hash of the normalized dataset.

## 31. Size and distribution affect complexity conclusions

Asymptotic complexity describes the trend as size grows, while measured time also depends on constants, data structures, and input distributions.

For example, two algorithms sharing an \(O(n\log n)\) bound can differ substantially:

- One algorithm adapts to nearly-sorted data.
- One algorithm has high allocation cost.
- One algorithm accesses memory sequentially.
- One algorithm accesses memory with strides/gaps.

If only one size or one distribution is measured, one might mistake a data advantage for an algorithmic advantage.

One should distinguish:

- Worst-case analysis: guarantee for every input in the domain.
- Average-case analysis: expectation under a defined distribution.
- Amortized analysis: average cost over a sequence of operations, without probabilistic assumptions.
- Empirical measurement: observation on concrete datasets and environments.

These results complement each other but do not replace one another.

## 32. Procedure for selecting representative data

The following procedure can be used:

1. Define the benchmark question: measuring growth trend, comparing algorithms, or checking limits.
2. Identify the realistic workload and primary size unit.
3. List structural parameters affecting the algorithm.
4. Select common distribution groups in practical use.
5. Add distributions with locality, skew, and structured data.
6. Add boundary and adversarial cases separately.
7. Choose a geometric size sequence to observe trends.
8. Add points near cache, RAM, I/O, or structural-transition thresholds.
9. Choose appropriate seed counts and repetition counts.
10. Create a manifest recording full generator and parameter details.
11. Verify actual data matches intended size and distribution.
12. Separate data generation time from the algorithm measurement region if aligned with the goal.
13. Use the same datasets for algorithms being compared.
14. Report results per group and workload weights if aggregated.
15. Keep tuning data separate from evaluation data.

## 33. Common mistakes

- **Recording only a single number \(n\).** Same size can hide vastly different structures and distributions.
- **Using only uniform random data.** Real workloads often have skew, locality, duplicate keys, or structure.
- **Choosing sizes that are too small.** Data always fits in cache and fails to reveal memory or I/O costs.
- **Increasing size only by small additive steps.** Can miss growth trends across multiple orders of magnitude.
- **Using only geometric steps.** Can skip regime transition points; add samples around thresholds.
- **Mixing adversarial data with representative workloads.** Both answer different questions and must be reported separately.
- **Not recording seeds and generator versions.** Others cannot recreate the exact data.
- **Keeping only seeds that yield favorable results.** This is sampling bias.
- **Measuring data generation time and calling it algorithm time.** Measurement phases must be separated.
- **Failing to verify the distribution after generation.** A distribution name in config does not prove actual data obeys it.
- **Reporting only the mean.** A small high-latency group can be hidden.
- **Using the same data for tuning and evaluation.** Results may overfit to the benchmark suite.
- **Omitting secondary parameters.** For graphs, vertex count without edge count is an incomplete description.
- **Treating empirical results as a worst-case proof.** A finite sample set does not prove bounds for all inputs.

## 34. Self-check

### Question 1

Why is \(n=1,000,000\) insufficient to describe a hash table workload?

**Answer:** One also needs to know load factor, key length, duplicate ratio, access frequency distribution, and operation mix. Those factors affect collisions, locality, and lookup cost.

### Question 2

Why use a geometrically increasing size sequence?

**Answer:** A geometric sequence spans multiple orders of magnitude and helps observe the factor by which time changes when input scales by a fixed factor.

### Question 3

When should sizes near cache or RAM thresholds be added?

**Answer:** When suspecting the algorithm transitions regimes because the working set exceeds a memory tier or data begins using external I/O. Points near thresholds help locate and quantify the shift.

### Question 4

How does a Zipf distribution differ from a uniform distribution?

**Answer:** Uniform gives roughly equal probability; Zipf concentrates probability on a few high-ranked values, creating a group of hot keys and many rare keys.

### Question 5

Why separate representative data and adversarial data?

**Answer:** Representative data estimates performance in typical use; adversarial data tests limits or worst cases. Mixing both without labels distorts the meaning of results.

### Question 6

Is a fixed seed alone sufficient to guarantee data reproducibility?

**Answer:** No. One must also fix the generator, version, parameters, and call order; saving the file or a checksum helps verify exact data.

### Question 7

Why can reporting only average time be misleading?

**Answer:** A small group of very slow requests can be masked by a large number of fast requests. One should inspect median, p90, p95, p99, and per-workload-group results.

## Conclusion

Selecting representative data is part of experimental design, not an arbitrary preparation step. A workload must be described by size, structure, distribution, and operation mix. Geometric size sequences help observe growth trends, while points around cache, RAM, and I/O thresholds help detect regime shifts. Uniform, skewed, clustered, nearly-sorted, duplicate-heavy, and adversarial distributions test different mechanisms of an algorithm. Real traces reflect usage, while synthetic data allows parameter control; combining both typically produces more explanatory evaluations. Seeds, generator versions, manifests, data validation, and per-group reporting keep results reproducible and limit bias. Only when we know exactly what data was measured can we properly interpret observed time, memory, I/O, and growth trends.
