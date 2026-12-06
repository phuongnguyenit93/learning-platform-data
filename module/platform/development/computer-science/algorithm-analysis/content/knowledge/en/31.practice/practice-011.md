# Comparing two algorithms across multiple parameters and real crossover points

Two algorithms solving the same problem can outperform each other in different regions of the input space. An algorithm with lower asymptotic complexity is not necessarily faster at small sizes, because initialization overhead, constant factors, allocations, and memory access costs can be large. Conversely, a simpler algorithm may win on small data or favorably structured inputs, yet lose its advantage as size grows.

Selection therefore requires examining multiple parameters: element count, edge count, data density, query count, thread count, memory capacity, representation, input distribution, and I/O cost. The **real crossover point** is the region where the observed advantage shifts from one algorithm to the other within a defined environment and workload. The crossover point is not a universal constant; it changes with the cost model and execution conditions.

This lesson explains how to compare two algorithms fairly, build multi-parameter cost models, predict crossover points via equations, and verify them with benchmarks. We will use a sorting example to see the impact of constants, and then use Dijkstra to analyze how graph density changes data-structure choices.

This lesson belongs to the **Capstone Practice** chapter of module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. The module analyzes correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions across input scales.

## Learning objectives

After this lesson, you can:

- Identify the parameters that genuinely affect a problem's cost.
- Compare two algorithms under the same input, output, and correctness contract.
- Build time and space models with multiple variables rather than using only n.
- Solve equations or inequalities to estimate crossover points.
- Explain why theoretical crossover points can differ from measured crossover points.
- Analyze graph algorithms in terms of vertex count, edge count, and density.
- Design benchmarks to verify the winning region of each algorithm.
- Select an algorithm based on time, memory, I/O, and latency constraints.

## 1. Fair comparison starts from the exact same problem

Before comparing speed, verify that both algorithms solve the same problem with the same output standards. If one algorithm returns an exact solution while the other returns an approximate one, or one skips input validation, a direct timing comparison is unfair.

### 1.1. Standardizing the contract

State clearly:

- **Input:** data types, sizes, value domains, and assumptions.
- **Output:** format, accuracy level, and required properties.
- **Correctness:** conditions the output must satisfy.
- **Edge/error cases:** empty data, duplicate data, invalid inputs, or no solution.
- **Measurement scope:** whether preprocessing, allocation, format conversion, and result verification are included.

For example, when comparing two sorting algorithms, both must accept the same sequence, return the same ascending order, and handle duplicates under the same stability requirement if stability is part of the contract.

### 1.2. Choosing input parameters

Input size is not always just n. A problem may require multiple independent parameters:

| Problem | Important parameters |
| --- | --- |
| Graphs | Vertex count V, edge count E, density, query count |
| Strings | Length n, alphabet σ, pattern count, match count |
| Matrices | Rows m, columns n, nonzero count z |
| Databases | Record count N, field count, record size, query count Q |
| Sorting | Element count n, distinct key count, degree of near-sortedness |
| Parallel algorithms | Data size n, thread count p, node count, communication volume |
| External-memory processing | Record count N, RAM M, block size B |

Omitting a high-impact parameter can cause the model to mispredict which region each algorithm wins.

### 1.3. Distinguishing input parameters from environment parameters

Input parameters describe the workload: n, E, query count, sparsity, or distribution. Environment parameters describe where it runs: core count, memory speed, cache capacity, disk type, runtime, and configuration.

Both can be included in a timing model, yet reports must clearly distinguish which group varies with data and which belongs to the execution environment.

## 2. Multi-parameter cost model

Instead of writing T(n), express algorithm A's time as a function of the relevant variables:

~~~text
T_A(n, m, q, p; H, W)
~~~

Where n, m, q, p may be workload parameters; H describes hardware/runtime; W describes distribution or data structure. Algorithm B has a similar model. The semicolon simply separates workload parameters from environment parameters, not a special mathematical operator.

### 2.1. Separating cost components

A realistic model can decompose costs:

~~~text
T_total = T_setup
        + T_preprocess
        + T_core
        + T_memory
        + T_IO
        + T_sync
        + T_output
~~~

Not every component is independent or linearly additive in every system, yet this decomposition helps ask the right questions: does an algorithm faster in the core lose its edge because of preprocessing or I/O?

For instance, algorithm A might need O(n log n) to build an index, then answer Q queries very quickly. Algorithm B answers each query slower yet requires no index construction. If Q is small, B may win; if Q is large, A's setup cost is amortized across many queries.

### 2.2. Time as a function of query count

Suppose:

~~~text
T_A(n, q) = P_A(n) + q * C_A(n)
T_B(n, q) = P_B(n) + q * C_B(n)
~~~

P is preprocessing cost, C is per-query cost. The crossover in q satisfies:

~~~text
P_A(n) + q*C_A(n) = P_B(n) + q*C_B(n)
q* = (P_B(n) - P_A(n)) / (C_A(n) - C_B(n))
~~~

This formula is meaningful only when the denominator is nonzero and q* lies in the valid domain of q. If one algorithm is cheaper in both preprocessing and per-query cost, it can dominate for all q; if A's per-query cost is higher, the intersection may be nonpositive or absent in the domain of interest.

### 2.3. Time and memory are two separate axes

One algorithm can be faster yet require more RAM. Form a cost vector:

~~~text
Cost_A = (time, peak_memory, persistent_storage, IO, latency)
~~~

Do not collapse everything into a single number if the application has hard limits—for instance, not exceeding 2 GB RAM or responding within 50 ms. An algorithm violating a memory limit is infeasible regardless of low average time.

### 2.4. Fixed costs vs. variable costs

Fixed costs include runtime initialization, data-structure setup, large-buffer allocation, or library loading. Variable costs scale with workload, such as comparisons, traversed edges, or bytes read.

At small n, fixed costs can dominate. At large n, terms growing like n or n log n usually dominate. This is a common reason crossover points arise.

## 3. Theoretical crossover vs. real crossover

Theoretical crossover is derived from modeled cost functions. Real crossover is observed in benchmarks. The two can differ because models omit constants, cache, allocators, branching, vectorization, I/O, and system load.

### 3.1. Defining the crossover point

For two algorithms A and B on the same workload x, if T_A(x) and T_B(x) are running times, crossover occurs in the region of x where:

~~~text
T_A(x) = T_B(x)
~~~

With a single parameter n, we can seek n*. With multiple parameters, the crossover is typically a curve or surface in parameter space rather than a single number.

For example, with graphs, the selection threshold can depend on both V and E. For the same vertex count V, a sparse graph and a dense graph can lie on opposite sides of the crossover boundary.

### 3.2. Crossover points are not necessarily unique

Two cost functions can intersect multiple times if they have oscillating terms or distinct processing phases. For example, an algorithm with cache blocking may be faster in a cache-fitting size range yet incur phase-transition overhead once data exceeds a threshold.

Therefore, do not assume a single n* without checking the shape of the cost functions and input domain.

### 3.3. Width of the crossover region

In real measurements, two algorithms can be nearly tied across an interval of n. If the difference is smaller than measurement noise, do not claim a clear winner.

One can report a transition interval [n_low, n_high] where results are not stably distinguishable, rather than forcing a single artificially exact threshold.

## 4. Crossover example: quadratic vs. n log n algorithm

Suppose two sorting algorithms both return correct outputs. A simple algorithm A has modeled cost:

~~~text
T_A(n) = 3n^2 + 20n
~~~

A divide-and-conquer algorithm B has cost:

~~~text
T_B(n) = 80n log2(n) + 200n
~~~

These coefficients are merely hypothetical examples illustrating how to find a crossover; they are not measurements of a specific library.

### 4.1. Setting up the equation

The crossover satisfies:

~~~text
3n^2 + 20n = 80n log2(n) + 200n
~~~

For n > 0, divide both sides by n:

~~~text
3n + 20 = 80 log2(n) + 200
3n - 180 = 80 log2(n)
~~~

The equation can be solved numerically because n appears both linearly and inside a logarithm. We do not need a closed-form solution to use it; we can bracket the root by testing values or binary search if the difference is monotonic on the interval considered.

### 4.2. Estimating the crossover region

At n = 256:

~~~text
T_A(256) = 3*256^2 + 20*256 = 201,728
T_B(256) = 80*256*8 + 200*256 = 215,040
~~~

A is faster under the model at n = 256. At n = 512:

~~~text
T_A(512) = 3*512^2 + 20*512 = 796,672
T_B(512) = 80*512*9 + 200*512 = 471,040
~~~

B is faster under the model at n = 512. At n = 276, T_A ≈ 234,048 and T_B ≈ 234,236; at n = 277, T_A ≈ 235,727 and T_B ≈ 235,201. The crossover lies between 276 and 277, approximately n = 276.3 by local interpolation of the hypothetical model.

### 4.3. Interpretation

The conclusion is not “A is better for small n, B is better for large n” in every environment. The right conclusion is: under the assumed cost functions above, A has lower cost at n = 256 and B is lower at n = 512; the crossover region sits around 276.

Changing CPU, data types, compiler, or input distribution can change the coefficients and shift the crossover. Benchmarks must confirm the crossover for the target environment.

## 5. Multi-parameter example: Dijkstra with array scan vs. binary heap

Consider the single-source shortest path problem on a graph with nonnegative edge weights. Two common implementations of Dijkstra differ in how they select the next unprocessed vertex with minimum tentative distance.

- **Array-scan version:** each step scans unprocessed vertices to find the minimum distance.
- **Binary-heap version:** uses a priority heap to extract the minimum-key vertex and update keys when shorter paths are found.

Both must use the same graph representation—or document representation differences—the same handling of parallel edges, and the same nonnegative-weight assumption.

### 5.1. Parameters V and E

Let V be vertex count and E be edge count. With adjacency lists:

- Array scan to select a vertex costs O(V) per vertex, totaling O(V²).
- Traversing edges for relaxation totals O(E).
- Binary heap supports extract-min and decrease-key (or inserting new versions); in standard implementations, the common bound is O((V+E) log V).

Thus, the two general models are:

~~~text
T_array(V,E) = a*V^2 + b*E + c*V
T_heap(V,E)  = d*(V+E)*log2(V) + e*V
~~~

Coefficients a,b,c,d,e depend on implementation, hardware, data types, and heap management. This is a cost model, not a law with universal machine constants.

### 5.2. Graph density

For a simple undirected graph, the maximum edge count is V(V-1)/2. Density can be defined as:

~~~text
density = 2E / (V*(V-1))
~~~

Sparse graphs have E near O(V); dense graphs have E near O(V²). For directed graphs, the normalized formula may use E/[V(V-1)]. State the graph type when using density.

On sparse graphs, log V usually gives binary heap an asymptotic edge over V². On dense graphs, E is of order V²; edge processing already dominates, and heap operations may add a log V factor. Array scan can become competitive or win in certain high-density regimes.

### 5.3. Estimating the crossover

Set the two models equal:

~~~text
a*V^2 + b*E + c*V
    = d*(V+E)*log2(V) + e*V
~~~

Substitute E = ρV² for a graph with fixed relative edge-to-V² ratio:

~~~text
a*V^2 + b*ρ*V^2 + c*V
    = d*(V + ρ*V^2)*log2(V) + e*V
~~~

The equation shows the crossover depends on both V and ρ, along with measured coefficients. One cannot quote a single V threshold without specifying density or workload.

### 5.4. Graph representation and memory

With adjacency lists, data size is typically O(V+E). With an adjacency matrix, size is O(V²), in exchange for O(1) edge existence checks.

A binary heap needs an extra priority structure with at most O(V) elements if decrease-key is implemented by position, or more entries if using lazy deletion. Vertex, distance, status, and predecessor arrays are typically O(V).

Therefore, when V is large and RAM is tight, representation choice can decide feasibility. A time-efficient algorithm requiring a V²-entry matrix can be infeasible for very large graphs.

### 5.5. A density-based decision example

Suppose a system needs to run Dijkstra on two groups:

- Group S: large V, E roughly 3V, sparse graphs.
- Group D: moderate V, E near V²/3, dense graphs.

For Group S, binary heap is usually the natural initial candidate because edge count is small relative to V². For Group D, array scan can be competitive by avoiding repeated heap operations. Yet the final decision must rest on time and memory measurements in the target environment.

Do not use a benchmark result on Group S to claim heaps are always better on all graphs.

## 6. Crossover from preprocessing vs. query count

Another common trade-off is choosing between direct processing and building an auxiliary structure first.

### 6.1. Example: linear search vs. building an index

Suppose there are N records and Q key-lookup queries.

- Approach A scans linearly per query: roughly O(N) per query.
- Approach B builds an index once in roughly O(N log N), then answers each query in roughly O(log N).

Model:

~~~text
T_A(N,Q) = alpha*N*Q
T_B(N,Q) = beta*N*log2(N) + gamma*Q*log2(N)
~~~

The crossover in Q satisfies:

~~~text
alpha*N*Q
    = beta*N*log2(N) + gamma*Q*log2(N)
~~~

Rearranging:

~~~text
Q* = beta*N*log2(N)
     / (alpha*N - gamma*log2(N))
~~~

If the denominator is positive, Q* is the estimated threshold above which index construction is offset by cheaper queries. If the denominator is nonpositive, under this model no finite positive crossover in Q exists.

### 6.2. Data updates shift the crossover

An index must be updated when records change. If the workload includes U updates, the model must add update cost:

~~~text
T_B(N,Q,U) = build(N)
           + Q*query_cost(N)
           + U*update_cost(N)
~~~

If data mutates continually, index maintenance cost can make approach B unattractive. Thus Q is not the only parameter; the query-to-update ratio also matters.

### 6.3. Example: multiple queries on a graph

If a static graph serves thousands of queries, expensive preprocessing can be worthwhile to cut per-query cost. If the graph mutates after every query, preprocessing must rerun or update, shifting the crossover significantly.

## 7. Structural parameters of data

Two inputs of the same size n can still produce different running times due to structure.

### 7.1. Element count and degree of sortedness

For sorting, beyond n one may care about:

- Number of inversions or near-sortedness.
- Distinct key count and duplicate elements.
- Key distribution and skew.
- Data type, comparison cost, and element size.

An adaptive algorithm can exploit already-sorted runs. Another algorithm's time may depend less on structure. Benchmarking only uniform random data fails to evaluate advantages on nearly sorted or duplicate-heavy inputs.

### 7.2. Sparse matrices

For an m×n matrix with z nonzero elements:

- Dense representation stores O(mn) elements.
- Sparse representation stores O(z) values plus indices and metadata.

If z approaches mn, sparse structures can incur extra index and indirection overhead. If z is tiny relative to mn, it saves memory and skips zero elements.

The crossover depends on density z/(mn), value size, index type, cache, and the operation performed. On the exact same matrix, matrix-vector multiplication can have a different threshold than matrix addition.

### 7.3. Strings and alphabets

String algorithms can depend on both total length n and alphabet size σ. Tries, suffix arrays, hashing, or automata have differing preprocessing and memory costs. If σ is small, direct arrays can work; if σ is large or data is sparse, hash maps can save memory at higher per-lookup overhead.

### 7.4. Skewed data distributions

In hashing, key distribution and collisions can alter running time. In search trees, insertion order can create balanced or degenerate trees if not self-balancing. In randomized algorithms, a seed can affect a particular run.

Create diverse workload classes rather than picking a single “average” dataset.

## 8. Hardware parameters and execution costs

Theoretical models usually assume simple operation costs. Real hardware has multiple resource tiers, which can shift crossover points.

### 8.1. Cache and locality

An algorithm performing more operations sequentially can beat one doing fewer operations with random memory jumps. Cache misses, TLB misses, and memory bandwidth can dominate.

When comparing, note whether the working set fits in L1/L2/L3, and measure sizes below, near, and above cache capacities.

### 8.2. Vectorization and branch prediction

A linear loop amenable to vectorization can process multiple elements per SIMD instruction. An algorithm with many unpredictable branches can suffer branch mispredictions despite low operation counts.

Compiler, data types, and memory layout affect vectorizability. Use identical optimization levels and inspect assembly/profilers if this is a key hypothesis.

### 8.3. Thread count and synchronization overhead

Parallel algorithms can cut core execution time while paying thread creation, work partitioning, synchronization, and data-exchange costs. At small n, overhead can outweigh parallelized work.

A simple model:

~~~text
T_parallel(n,p) = T_serial_part(n)
                + T_parallel_work(n,p)
                + T_startup(p)
                + T_sync(n,p)
                + T_communication(n,p)
~~~

The crossover between sequential and parallel depends on n and p. Increasing p does not always make execution faster.

### 8.4. RAM, I/O, and block size

If data exceeds RAM, an algorithm can shift from memory-bound to I/O-bound. Read passes, block size, sequentiality, and locality can outweigh CPU operation counts.

When comparing, clarify whether benchmarks run on in-RAM data or include device reads/writes. Never compare an algorithm timed with I/O against one timed purely in memory.

## 9. Designing benchmarks to locate crossover points

Do not benchmark a single size and generalize a threshold. Survey a purposeful parameter region and identify crossovers under reproducible conditions.

### 9.1. Building a workload matrix

For each key parameter, choose representative levels. Example for Dijkstra:

| Axis | Suggested levels |
| --- | --- |
| Vertex count V | Small, medium, large relative to target RAM |
| Density E/V² | Sparse, medium, dense |
| Degree distribution | Uniform, large hubs, heavy skew |
| Query count | Single-source, multi-source |
| Configuration | Single-threaded, multi-threaded if applicable |

Not all combinations must be tested if the grid is huge. Pilots can locate regions of change, then sample density can increase around transition zones.

### 9.2. Measuring multiple runs per point

Each configuration should have multiple independent runs or a proper sampling design. Record time, peak memory, operation counts if possible, I/O, and environment state.

When two algorithms have close times, uncertainty is critical. A sample showing A 2% faster is inconclusive if run-to-run variance is 5%.

### 9.3. Estimating crossover via differences

Define the difference:

~~~text
D(x) = T_A(x) - T_B(x)
~~~

- D(x) < 0: A is faster than B on the time metric.
- D(x) > 0: B is faster than A.
- D(x) near 0: the two algorithms are nearly tied or indistinguishable within noise.

With a single parameter n, if D changes sign from negative to positive, the crossover lies between two consecutive observed n values. Additional intermediate points can narrow the interval.

### 9.4. Do not overfit curves through every point

One can fit time models like a n² + b n, c n log n + d n, or a function of V and E. Yet a model should be chosen only when justified by algorithm or data structure.

A curve fitting a few points well does not prove validity outside the measured domain. Inspect residuals, use held-out validation points if needed, and state the domain where the model applies.

### 9.5. Identifying a crossover interval instead of false precision

If measurements at n=260 show A slightly faster and at n=300 show B slightly faster with overlapping uncertainty intervals, report a transition region from 260 to 300. Narrow to a single point only when measurements and models justify it.

A report should state:

- Estimated threshold or crossover interval.
- Environment and workload used to find the threshold.
- Metric used to determine winner/loser.
- Uncertainty and iteration count.
- Factors that could shift the threshold.

## 10. Selecting algorithms under multiple constraints

The fastest algorithm in time is not always the best choice. Before choosing, check hard limits and trade-offs.

### 10.1. Hard constraints

An option can be disqualified if:

- Peak memory exceeds limits.
- p99 latency exceeds SLA.
- Preprocessing time exceeds budget.
- I/O counts or storage volume exceed limits.
- Accuracy, stability, or mutability requirements are unmet.

Algorithms failing hard constraints should not be ranked as viable choices merely because another metric looks good.

### 10.2. Pareto frontier

If no single algorithm dominates across all criteria, compare via Pareto dominance. A dominates B if A is no worse than B on every criterion and strictly better on at least one.

Example:

| Algorithm | Time (ms) | Peak RAM (MB) | I/O (MB) |
| --- | ---: | ---: | ---: |
| A | 80 | 900 | 100 |
| B | 100 | 300 | 80 |
| C | 120 | 700 | 150 |

A is fastest yet consumes high RAM; B uses less RAM and I/O. B dominates C on all three metrics, whereas A and B do not dominate each other because each offers a different trade-off. If the RAM limit is 512 MB, A is infeasible and B is the better choice among remaining options.

### 10.3. Weights and utility

If a composite score is needed, normalize criteria and assign weights:

~~~text
score = w_t * normalized_time
      + w_m * normalized_memory
      + w_i * normalized_IO
~~~

Explain weights and optimization direction. Arbitrary aggregation can mask hard constraints or make results unit-dependent.

### 10.4. Adaptive selection policies

A system can choose an algorithm dynamically based on input parameters:

~~~text
if graph_is_sparse(V, E) and memory_available:
    use_binary_heap_dijkstra()
else:
    use_array_scan_dijkstra()
~~~

Thresholds in policies should come from benchmarks on the deployment environment with safety margins. If the crossover fluctuates with load or runtime versions, use transition margins and re-evaluate periodically.

### 10.5. Cost of algorithm selection

If the system must inspect input traits or compute statistics before choosing, the decision step itself incurs cost. An overly complex classifier can erase the gains of switching algorithms.

Add input-inspection, representation-conversion, and structure-preparation costs to total time.

## 11. Practice workflow from specification to decision

This workflow applies when comparing two algorithms in a project:

1. **Standardize the problem:** define inputs, outputs, correctness, and edge cases.
2. **List parameters:** n, m, q, density, thread counts, data structures, and environment variables.
3. **Build models:** analyze time, space, I/O, preprocessing, and per-query cost.
4. **Locate predicted regions:** solve cost equations or inequalities to find where advantage may flip.
5. **Define workloads:** select representative configurations and edge cases.
6. **Design benchmarks:** control build, warm-up, run order, sample counts, and data state.
7. **Measure cost vector:** time, latency, throughput, RAM, allocations, I/O, and energy if needed.
8. **Estimate crossover intervals:** use differences and uncertainty bounds; avoid forcing fake precision.
9. **Check constraints:** eliminate options violating SLA, RAM, or correctness requirements.
10. **Choose a policy:** select one algorithm or a parameter-based adaptive policy.
11. **Document limits:** state environment, workloads, and unverified assumptions.
12. **Monitor post-deployment:** measure production workloads and update thresholds when environments change.

### 11.1. Summary table template

| Parameter | Algorithm A | Algorithm B | Notes |
| --- | --- | --- | --- |
| Input domain | ... | ... | Same contract |
| Theoretical time | ... | ... | By each parameter |
| Peak memory | ... | ... | RAM/heap/native |
| Preprocessing | ... | ... | One-time or per-query |
| I/O | ... | ... | Bytes/read counts |
| Winning region | ... | ... | By workload |
| Crossover point | ... | ... | Estimate and uncertainty |
| Constraints | ... | ... | SLA/RAM/accuracy |

### 11.2. Conclusion report template

~~~text
Task and correctness contract: ...
Input parameters: n=..., m=..., q=..., density=...
Environment: CPU=..., RAM=..., runtime=..., build=...
Cost model A: ...
Cost model B: ...
Predicted crossover: ...
Measured crossover interval: ...
Primary metric and uncertainty: ...
Memory / I/O / latency trade-offs: ...
Selection rule: ...
Unverified assumptions and limits: ...
~~~

## 12. Common mistakes

- **Comparing only Big-O:** ignoring constant factors, setup overhead, and input structure.
- **Using only n:** ignoring E, Q, density, thread count, or other decisive parameters.
- **Comparing two different contracts:** one algorithm may do less work by skipping requirements.
- **Confusing theoretical crossover with a universal threshold:** thresholds depend on constants, hardware, and workload.
- **Using one workload to represent all data:** ignoring sparse/dense, sorted/random, or skewed cases.
- **Ignoring preprocessing:** fast-query algorithms may lose when query counts are low.
- **Ignoring updates:** indexes or auxiliary structures carry maintenance costs.
- **Measuring only time:** ignoring RAM, I/O, tail latency, and feasibility.
- **Measuring once:** failing to quantify variance and uncertainty.
- **Extrapolating too far:** fitting a model on a small domain and claiming it holds for all n.
- **Forcing a single exact threshold:** crossover zones can be wide or multi-parameter.
- **Ignoring selection cost:** inspecting inputs and converting representations also take time.
- **Choosing based on outdated benchmarks:** environments or workloads have since changed.

## 13. Self-check exercises

### Exercise 1: Model-based crossover

Two algorithms have modeled times T_A(n)=2n²+10n and T_B(n)=50n log₂n+100n. Set up the crossover equation and explain why comparing only leading-term coefficients fails at small n.

**Answer hint:** equate the two expressions; for n>0 divide by n to get 2n+10=50log₂n+100. Leading coefficients of n² and n log n show asymptotic trends, while linear terms and factor 50 affect the finite crossover point.

### Exercise 2: Dijkstra by density

A graph has V=100,000 and E≈3V. Which Dijkstra version should be benchmarked first? If E approaches V²/4, how does the selection hypothesis change?

**Answer hint:** for sparse graphs, binary heap is the natural candidate because O((V+E)logV) vs. O(V²+E). For dense graphs, array scan can compete because the heap processes huge numbers of edges with an extra logV factor. Measure to confirm.

### Exercise 3: Preprocessing vs. queries

An index takes 20 seconds to build, yet saves 2 ms per query compared to direct scanning. Ignoring updates and other costs, roughly how many queries are needed to break even on build time?

**Answer hint:** 20 seconds = 20,000 ms; 20,000/2 = 10,000 queries. From query 10,001 onward, the indexed approach has lower theoretical total time assuming the 2 ms savings per query holds.

### Exercise 4: Multiple parameters

A graph algorithm runs fast in V yet slows down when E is large. Why can reporting only in terms of V be misleading?

**Answer hint:** edge count drives relaxation counts and data volume. Two graphs with identical V yet different densities have vastly different E and costs.

### Exercise 5: Time vs. RAM

A takes 50 ms and 2 GB RAM; B takes 65 ms and 500 MB RAM. The application has a 1 GB RAM limit. Which algorithm is feasible?

**Answer hint:** A violates the RAM limit and is infeasible in this environment. B is slower yet satisfies the limit and is the feasible choice.

### Exercise 6: Uncertain crossover region

At n=1,000, A is 1% faster than B; at n=1,200, B is 1% faster than A. Run-to-run variance is about 3%. Can we assert the crossover sits precisely at n=1,100?

**Answer hint:** no. The differences are smaller than noise; more samples, noise control, and likely reporting a wide transition region are needed. Linear interpolation is unsupported without an appropriate model.

### Exercise 7: Adaptive policy

A system selects heap Dijkstra when graphs are sparse and array scan when graphs are dense. Name two costs of the decision step.

**Answer hint:** measuring or estimating V/E and density; possibly converting representations or preparing structures. These costs must be added to total time.

### Exercise 8: Fair evaluation

A is timed on data already in RAM, while B is timed while reading data from SSD. Can we conclude A is faster than B?

**Answer hint:** no. Measurement scopes differ. One must measure the exact same work or report I/O time and processing time separately for a fair comparison.

## Conclusion

Comparing two algorithms must start from the same correctness contract and a model containing all critical parameters. Running time can depend on n, E, Q, density, thread count, and data structure; selection is further constrained by memory, I/O, latency, and preprocessing costs.

Crossover points are predicted by equating cost functions, yet real crossovers must be confirmed by benchmarks in the target environment and workload. Constant factors, caches, allocators, compilers, schedulers, and input structure can shift thresholds or create transition intervals instead of a single value.

A sound decision combines asymptotic analysis, multi-parameter modeling, controlled repeated measurements, and resource-vector evaluation. When appropriate, use an adaptive policy keyed to input parameters, while counting workload-detection and structure-conversion costs. Final conclusions should state the applicable region, environmental limits, and unverified assumptions.
