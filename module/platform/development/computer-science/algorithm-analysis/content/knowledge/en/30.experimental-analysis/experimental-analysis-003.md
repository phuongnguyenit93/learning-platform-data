# Random, pre-sorted, skewed, and adversarial inputs

Measurement results for an algorithm depend on both the algorithm and the data it processes. Two programs with the same asymptotic complexity can still have vastly different running times on sorted data, random data, data with many repeated values, or data crafted to trigger a bad path in a specific implementation.

Therefore, a reliable experiment must describe the input as part of the model. Simply writing "ran with an array of one million elements" is insufficient. One must know what domain the elements are drawn from, how many distinct values exist, what the ordering is, whether frequencies are uniform, whether there is special structure, and how the data was generated.

This lesson distinguishes four input categories commonly used in empirical analysis: random data, pre-sorted data, skewed data, and adversarial data. We will examine how they affect sorting, searching, hash tables, and graph algorithms; then build a reproducible workflow for data generation, timing, memory measurement, and reporting results.

## 1. The input is part of the empirical question

Suppose we need to compare two sorting algorithms. Both receive an array of \(n\) elements, yet the following cases can arise:

- Array contains distinct keys and is uniformly shuffled.
- Array is already ascending.
- Array is descending.
- Array is nearly ascending, with only a few displaced elements.
- Array has very many equal elements.
- Array consists of long ascending runs alternating with descending segments.
- Array is arranged in a pattern that causes a quicksort version's pivot selection to repeatedly pick very bad pivots.

The size \(n\) is identical, yet the number of comparisons, number of writes, branch predictability, and memory behavior can differ substantially.

A measurement result should be tied to an input descriptor:

\[
\mathcal D=(n,\mathcal V,\mathcal O,\mathcal F,\mathcal S,\mathcal G),
\]

where:

- \(n\): number of elements or input size.
- \(\mathcal V\): value domain and data type.
- \(\mathcal O\): ordering or sorted structure.
- \(\mathcal F\): frequency distribution of values.
- \(\mathcal S\): additional structure, such as number of ascending runs or graph shape.
- \(\mathcal G\): data generation rule, seed, and generator parameters.

When changing one component, we may be measuring a different workload. To compare fairly, algorithms must receive the same datasets or equivalent datasets matching the experimental objective.

## 2. Distinguishing randomness, order, and skew

These three concepts are often conflated:

**Randomness** describes how data is selected or shuffled. A random permutation of distinct keys has a random order, yet every key's frequency remains equal to one.

**Order** describes the relative positions of elements. Ascending, descending, nearly-ordered, and multi-run data are different ordering structures.

**Skew** describes uneven occurrence frequencies. A small number of values may account for most occurrences, while many other values appear very rarely.

A dataset can be both random and skewed: we sample values from a Zipf distribution and then shuffle their order. It can be both skewed and ordered: we sort Zipf samples by value. Thus, the four labels in this lesson are not four mutually exclusive sets; they are different descriptive dimensions of a workload.

## 3. Random data

Random data is generated from a probabilistic rule. When using the word "random", one must specify which random variable is sampled and which distribution is used.

### 3.1. Random permutation of distinct keys

Create the array:

\[
A=[0,1,\ldots,n-1]
\]

then shuffle with Fisher–Yates. If each step picks uniformly from the unprocessed portion, every permutation has equal probability.

~~~text
FISHER-YATES(A):
    for i = length(A) - 1 down to 1:
        j = uniform_integer(0, i)
        swap(A[i], A[j])
~~~

This workload is suitable for testing an algorithm on a random ordering of distinct keys. It does not represent data with many repeated values, time-ordered data, or skewed key distributions.

### 3.2. Independent values drawn from a uniform distribution

We can generate \(n\) independent values:

\[
X_i\sim\operatorname{Uniform}\{0,1,\ldots,U-1\}.
\]

If \(U\) is much larger than \(n\), duplicates may be few. If \(U\) is small, duplicates become common. Therefore, "uniform random integers" does not determine duplicate properties unless \(U\) is stated.

With finite \(U\), the probability of at least one duplicate pair rises via the birthday effect. When \(n\) approaches the scale of \(\sqrt U\), duplicates can already appear significantly. This matters for algorithms handling duplicate keys or hash tables.

### 3.3. Random seeds and reproducibility

A pseudo-random number generator (PRNG) produces a deterministic sequence from a seed. The same PRNG algorithm and same seed produce the same sequence, aiding experimental reproducibility.

One should record:

- PRNG name or type and library version.
- Seed of each dataset.
- Domain range and distribution parameters.
- How random numbers are converted into data.
- Version of the data-generation program if applicable.

One should not reset the same seed at the start of every repetition if the goal is to measure variation across multiple independent datasets. A fixed list of seeds can be used, each generating a distinct dataset, and every algorithm is run on that same list.

### 3.4. Avoiding bias when generating integers

If random integers are obtained by taking the remainder of a random number whose range is not divisible by \(U\), some values may have higher probability than others. This is modulo bias.

Use the uniform integer generator provided by the standard library, or use rejection sampling to discard values outside the divisible range. Small biases in a generator can affect key frequencies, collisions, and empirical results.

## 4. Pre-sorted data

Pre-sorted data commonly appears in real systems: time-ordered logs, previously sorted lists, concatenated batches, or outputs of an earlier processing step.

### 4.1. Ascending

An ascending array satisfies:

\[
A[0]\le A[1]\le\cdots\le A[n-1].
\]

This is a favorable case for some algorithms:

- Insertion sort needs very few checks and shifts if the array is already ascending.
- Timsort can detect ascending runs and exploit existing structure.
- Binary search can operate because the data is sorted.

However, an ascending array can be a bad case for quicksort if the implementation always picks the first element as pivot and lacks anti-degeneration safeguards.

### 4.2. Descending

A descending array satisfies:

\[
A[0]\ge A[1]\ge\cdots\ge A[n-1].
\]

This is a workload to test separately. For insertion sort, each new element may have to shift past nearly the entire processed segment, leading to \(\Theta(n^2)\) comparisons and shifts when keys are distinct.

Quicksort picking a fixed pivot at the start or end can also degenerate on this order. Conversely, algorithms with worst-case \(O(n\log n)\) guarantees like heapsort or standard mergesort retain that asymptotic bound.

### 4.3. Nearly ordered

"Nearly ordered" must be defined by a parameter, not by intuition alone. One can use:

- Number of swaps required to sort.
- Number of inversions.
- Number of elements displaced from their original positions.
- Number of consecutive ascending runs and the length of each run.
- Fraction of elements lying within a position window around their true positions.

The inversion count of an array is:

\[
I(A)=|\{(i,j):i<j,\ A[i]>A[j]\}|.
\]

An ascending array has \(I(A)=0\); a descending array of distinct keys has \(I(A)=n(n-1)/2\).

Insertion sort performs shifts proportional to the number of inversions, so data with few inversions is typically favorable for it. Measuring by \(I(A)\) explains results better than the label "nearly sorted".

### 4.4. Other ordering patterns

Beyond ascending and descending, one can test:

- **Long runs:** multiple long ascending segments concatenated together.
- **Alternating:** large and small elements alternating.
- **Organ-pipe:** values increase to the middle and then decrease.
- **Sawtooth:** values repeat in short increasing cycles.
- **Single misplaced element:** sorted array with one key moved to the front or back.
- **Many sorted blocks:** each block is ordered, but order across blocks is inconsistent.

These patterns are useful when evaluating run-exploiting algorithms, partitioning algorithms, or order-based data structures.

## 5. Skewed data and frequency distributions

Skewed data has certain values appearing much more frequently than the rest. This is common in logs, web traffic, database queries, words, and social networks.

### 5.1. Zipf distribution

With \(U\) keys ranked from 1 to \(U\), the Zipf distribution has probability:

\[
P(X=i)=\frac{1/i^s}{H_{U,s}},
\qquad
H_{U,s}=\sum_{j=1}^{U}\frac1{j^s},
\]

where \(s\ge0\) is the skew parameter.

- When \(s=0\), keys have equal probability.
- As \(s\) increases, top-ranked keys take a larger share.
- When \(s\) is very large, a few keys can dominate nearly the entire stream.

Zipf is suitable for modeling workloads with a few hot keys and a long tail of infrequent keys.

### 5.2. Pareto distribution and heavy tail

The Pareto distribution is a heavy-tail model commonly used to describe sizes or frequencies having many small values and a few very large values. With shape parameter \(\alpha>0\) and threshold \(x_m>0\), the cumulative distribution function has the form:

\[
P(X\le x)=1-\left(\frac{x_m}{x}\right)^\alpha,
\qquad x\ge x_m.
\]

Zipf usually describes discrete rank probabilities; Pareto usually describes continuous variables or sizes. Both can produce strong skew, yet they are not interchangeable across all workloads.

### 5.3. Normal distribution and concentrated data

A workload may draw values around a center according to a normal distribution:

\[
X\sim\mathcal N(\mu,\sigma^2).
\]

When converting to integers or a finite domain, specify rounding and out-of-range handling. Normal distributions typically produce data concentrated around \(\mu\), unlike heavy-tailed distributions with long tails.

### 5.4. Skew in hash tables

Hot keys and collisions are two distinct phenomena:

- **Hot keys:** certain keys are queried or updated frequently.
- **Collisions:** two different keys map to the same bucket or hash slot.

A skewed query distribution can create uneven load even if the hash function distributes keys well. Conversely, uniform data can still cause collisions if the hash function is weak or the bucket domain is small.

When measuring hash tables, report separately the number of distinct keys, query frequencies, load factor, collision count, chain or probe length, and hot-key access ratio.

## 6. Adversarial data

Adversarial input is deliberately designed to expose weaknesses of an algorithm or implementation. It differs from unlucky random data in that the data creator knows the processing mechanism and chooses inputs to trigger unfavorable behavior.

An input is adversarial only relative to a specific target. The same sequence can be a worst case for first-pivot quicksort without being asymptotically bad for standard mergesort.

### 6.1. Fixed-pivot quicksort

Suppose quicksort always picks the first element as pivot and partitioning takes \(\Theta(n)\) time. If the array is already ascending with distinct keys, the pivot is the smallest element. The two subproblems have sizes 0 and \(n-1\):

\[
T(n)=T(n-1)+\Theta(n).
\]

Expanding:

\[
T(n)=\Theta(n)+\Theta(n-1)+\cdots+\Theta(1)
=\Theta(n^2).
\]

This is an adversarial input for that pivot rule. If the pivot is chosen randomly independently of input content, for any fixed input, the expected number of comparisons remains \(O(n\log n)\). If the implementation uses introsort or a fallback mechanism, the bad behavior can be bounded.

### 6.2. Insertion sort on reverse order

With distinct keys in descending order, when inserting the \(i\)-th element, the algorithm must shift nearly \(i\) existing elements. Total shifts:

\[
\sum_{i=1}^{n-1}i
=\frac{n(n-1)}2
=\Theta(n^2).
\]

This is a bad workload for insertion sort. By contrast, ascending data is a favorable case with linear comparisons.

### 6.3. Deliberate collisions

If a hash function is public and lacks attack defenses, an adversary can choose many distinct keys that all land in one bucket. With a chaining hash table, a lookup or key existence check in that bucket can take \(O(n)\). If each insertion must check whether the key already exists, sequentially inserting \(n\) colliding keys can push total time to \(O(n^2)\); inserting directly at the list head can have different costs.

In real systems, hash functions with secret salts or collision-resistant hashes make constructing collisions harder. Benchmarks should distinguish natural collisions, collisions from weak hash functions, and adversarial workloads with knowledge of the hash function.

### 6.4. Adversarial inputs for graph algorithms

Graph shape can alter the number of traversed edges, search depth, and frontier size:

- Long paths create large DFS depth and small BFS queues.
- Star graphs create one vertex with very high degree.
- Dense graphs have \(m=\Theta(n^2)\) edges, sharply increasing edge-traversal cost.
- Hierarchical or high-branching graphs can create large BFS frontiers.
- Graphs with small connected components, many components, or parallel edges test different paths in an implementation.

There is no single "worst" graph for all algorithms. Workloads must be tied to the operation and graph representation being evaluated.

## 7. Why test both good and bad data?

An algorithm can have:

- **Best-case:** input requiring the least work.
- **Average-case:** expectation under a defined input distribution.
- **Worst-case:** valid input requiring the most work under the model.
- **Smoothed or perturbed behavior:** behavior when bad data undergoes small perturbations under a defined model.

Experiments using only random data do not prove worst-case bounds. Conversely, using only a single adversarial input does not describe typical performance if real workloads lack that structure.

When reporting, separate the questions:

1. How does the algorithm run on common workloads?
2. Which ordering or distribution is it sensitive to?
3. Are there valid inputs that make it degenerate?
4. If inputs come from untrusted users, can an adversary construct that pattern?

## 8. Example comparing sorting algorithms

Suppose we compare insertion sort, quicksort, and mergesort. Use the same size \(n\), but construct multiple input families.

| Data family | Insertion sort | First-pivot quicksort | Standard mergesort |
|---|---|---|---|
| Random, distinct keys | Usually \(\Theta(n^2)\) | Expected \(\Theta(n\log n)\) | \(\Theta(n\log n)\) |
| Ascending | \(\Theta(n)\) | Can be \(\Theta(n^2)\) | \(\Theta(n\log n)\) |
| Descending | \(\Theta(n^2)\) | Can be \(\Theta(n^2)\) | \(\Theta(n\log n)\) |
| Nearly ordered, few inversions | Can be near-linear | Depends on pivot and structure | Usually still \(\Theta(n\log n)\) |
| Many duplicate keys | Depends on equal-key handling | Depends on 2-way/3-way partitioning | \(\Theta(n\log n)\) with standard implementation |

The table describes typical asymptotic behavior and does not replace measuring a specific implementation. 3-way quicksort handles many equal keys quite differently from two-way partitioning quicksort; Timsort exploits runs; introsort switches to heapsort when recursion depth exceeds a threshold.

A good experiment must document the algorithm variant and these implementation choices.

## 9. Example comparing search

Linear search and binary search are sensitive to different properties.

### 9.1. Linear search

If searching for a key that is present and the target position is uniformly distributed across \(n\) positions, the expected number of comparisons is approximately:

\[
\frac{n+1}{2}.
\]

If the key does not exist, the algorithm normally must inspect all \(n\) elements. Hence, benchmarks need to separate successful and unsuccessful queries, and describe the position distribution or query frequencies.

### 9.2. Binary search

Binary search requires a sorted array. With a valid ascending array, the number of comparisons is \(O(\log n)\) for both found and not-found cases.

Input ordering does not create a \(\Theta(n)\) case for standard binary search; it must be sorted for correctness. However, key position, query patterns, cache, and implementation can still affect empirical constants.

### 9.3. Skewed query workloads

An application may search for the same group of keys very frequently. If the system has caches or secondary indexes, hot keys may be served faster. If a benchmark only generates uniform queries, it misses this locality effect.

Conversely, if the goal is to measure the worst case of a data structure, one must deliberately choose queries with few cache hits or causing many accesses.

## 10. Designing datasets per algorithm

There is no single universal dataset. Build workloads based on actual operations.

| Algorithm or structure | Data dimensions to test |
|---|---|
| Sorting | Order, inversion count, distinct keys, runs, size |
| Searching | Found/not found, target position, query frequency, locality |
| Hash table | Load factor, key domain, skew, collisions, updates and deletes |
| Heap | Insertion order, insert/delete/extract ratio, duplicate keys |
| Graph traversal | Vertex/edge count, sparsity, vertex degree, components, diameter |
| Dynamic programming | Table size, reachable state density, sequence length and repeated patterns |
| String matching | String length, alphabet, match rate, repeating prefixes, pattern position |

If an algorithm processes graphs, recording only vertex count is insufficient. Two graphs with the same \(n\) where one is a path and the other is complete have very different edge counts and traversal behaviors.

## 11. Building a workload matrix

Rather than creating one large data file and calling it a benchmark, define an experimental matrix. Example for sorting:

| Dimension | Sample values |
|---|---|
| Size \(n\) | \(10^3,10^4,10^5,10^6\) |
| Order | Random, ascending, descending, nearly ascending |
| Cardinality | \(n\), \(n/10\), 10 keys |
| Distribution | Uniform, Zipf with \(s=1\), Zipf with \(s=2\) |
| Seeds | Multiple recorded seeds |
| Measurement repetitions | Multiple runs per dataset |

It is not always necessary to run the full Cartesian product of dimensions if the number of combinations grows too large. A staged experimental design can be used:

1. Select workloads representative of main behavior.
2. Run preliminary measurements to identify sensitive sizes and parameters.
3. Add combinations likely to change conclusions.
4. Run adversarial checks separately.
5. State clearly which combinations were run and which were not.

## 12. Reproducible data generation

A data generator should accept explicit configuration instead of hiding parameters in code.

~~~text
GENERATE-DATA(n, family, seed, parameters):
    rng = PRNG(seed)

    if family == "permutation":
        A = [0, 1, ..., n - 1]
        FISHER-YATES(A, rng)

    else if family == "uniform-values":
        A = [uniform_integer(rng, 0, U - 1) for each of n items]

    else if family == "ascending":
        A = [0, 1, ..., n - 1]

    else if family == "descending":
        A = [n - 1, n - 2, ..., 0]

    else if family == "few-swaps":
        A = [0, 1, ..., n - 1]
        repeat k times:
            swap two positions selected by rng

    else if family == "zipf":
        A = sample n keys from Zipf(U, s) using rng

    return A
~~~

The configuration file or report should store family, n, seed, U, distribution parameters, swap count, and a checksum of the generated data. The checksum helps verify that two algorithms truly ran on the same input.

For large datasets, datasets can be saved as binary files to avoid differences across generations. In that case, record format, byte order, number types, and generator version.

## 13. Separating data creation time from algorithm time

If the goal is to measure only the algorithm, data generation cost should not be included inside the timed region.

Basic procedure:

1. Generate data before starting the timer.
2. Make copies or restore input state if the algorithm mutates data.
3. Start the clock immediately before the operation to measure.
4. Run the algorithm.
5. Stop the clock immediately after the operation.
6. Verify the result outside the timed region if verification cost is not part of the target.

If you want to measure end-to-end time of the whole pipeline, measure a separate metric that includes reading data, decoding, data creation, preprocessing, and the algorithm.

Do not compare sorting time that includes making a copy against an algorithm that excludes copying. Measurement rules must be identical and clearly documented.

### 13.1. Avoiding mistakenly measuring already-mutated data

In-place sorting modifies the array. If run repeatedly on the same array, the first run may receive random data while subsequent runs receive an ascending array. Measured results will no longer represent the same workload.

Each run needs a fresh copy from the original data or a verified restoration step. If copying cost is not part of the objective, place the copy operation outside the timed region.

## 14. Designing repetitions and execution order

Execution time can fluctuate due to CPU scheduling, background processes, temperature, CPU frequency, cache, allocators, and filesystems.

To reduce bias:

- Run warm-up before recording main metrics if the environment has JIT, caches, or lazy initialization.
- Use the same machine configuration, compiler/runtime version, and runtime flags.
- Alternate algorithm order across rounds to avoid one algorithm always running while the machine is cool.
- Use multiple independent seeds for random data.
- Separate failed, timed-out, or interrupted runs and document the reasons.
- Do not keep only the fastest run.

When comparing two algorithms on the same datasets, a paired design can be used: measure both on each dataset and compare paired differences or ratios. This reduces the impact of one dataset being harder than another.

## 15. Measuring time and variability

A single timing measurement is insufficient to draw conclusions. With runs \(t_1,\ldots,t_r\), one should report:

- Median, less sensitive to a few anomalous runs.
- p90 or p95 quantiles if tail latency is important.
- Mean and standard deviation if the distribution and analytical goal are suitable.
- Confidence intervals or bootstrap intervals when uncertainty needs to be shown.
- Number of runs and number of independent datasets.

Do not pool all runs on the same dataset as independent samples if they only reflect measurement noise on a single input. Distinguish variation across datasets from variation across runs on the same dataset.

### 15.1. Mean or median?

The mean is useful when estimating expectation and measured data does not have too heavy a tail. The median is useful for describing a typical run when outliers or sudden spikes occur.

If an application cares about bad response times, p95 or p99 may matter more than the median. Choose statistics based on the experimental question, not because a statistic makes the result look nicer.

### 15.2. Units and clocks

State units clearly: ns, µs, ms, s, or CPU cycles if reliably supported. Use a monotonic clock with appropriate resolution, avoiding wall-calendar clocks that can jump due to time synchronization.

For very short tasks, one can measure a batch of many calls and divide by the count, while checking loop overhead, compiler optimizations, and elimination of unused results.

## 16. Measuring memory and auxiliary resources

Time is not the only resource. For each workload, one can measure:

- Peak auxiliary memory.
- Total allocated bytes and allocation count.
- Resident Set Size (RSS) or live heap.
- Disk read/write counts.
- Cache misses or branch misses if hardware counters are available.
- Thread count, CPU utilization, and I/O wait time.

Input memory must be distinguished from algorithm auxiliary memory. If measuring total process RSS, state clearly whether the input is already in RAM and counted in that figure.

An algorithm may be faster yet use extra memory proportional to \(n\). Empirical conclusions should reflect trade-offs rather than ranking solely by time.

## 17. Evaluating growth rate as size increases

An important goal of empirical analysis is checking growth trends.

If:

\[
T(n)\approx c n^p,
\]

then when doubling size:

\[
\frac{T(2n)}{T(n)}\approx2^p.
\]

We can estimate the empirical exponent:

\[
\widehat p=
\frac{\log(T(2n)/T(n))}{\log 2}.
\]

For example, a ratio near 2 suggests near-linear growth; a ratio near 4 suggests near-quadratic growth. This is only an estimate within the measured size range, not a complexity proof.

### 17.1. When a logarithmic factor is present

If:

\[
T(n)\approx c n^p\log^q n,
\]

then the doubling ratio is not merely \(2^p\):

\[
\frac{T(2n)}{T(n)}
\approx2^p
\left(\frac{\log(2n)}{\log n}\right)^q.
\]

At moderate sizes, the log factor can shift the ratio appreciably. Do not conclude \(p\) from just two measurement points.

### 17.2. Log-log plots

For a power-law model, plot \(\log T(n)\) against \(\log n\). If the model fits, the slope of the line is close to \(p\). Choose a size range where the algorithm has passed the fixed-cost phase yet is not differently constrained by RAM, cache, or I/O.

## 18. Controlling confounding factors

A benchmark can produce skewed results even with proper data if the measurement environment is unstable.

### 18.1. Compiler and runtime

Record compiler version, optimization flags, runtime, libraries, and build configuration. Do not compare a debug build of one algorithm against a release build of another.

With JIT, warm up enough for code to be optimally compiled. If measuring application startup time, warm-up may be inappropriate; in that case clearly define whether the goal is cold-start or steady-state.

### 18.2. Cache and locality

Repeatedly running on the same data can keep data in cache. If real workloads typically access new data, warm-cache results may be overly optimistic.

Distinguish:

- Warm-cache: data was accessed previously.
- Cold-cache or controlled cache state: attempting to reduce advantages from an already warm cache.
- Streaming access: sequential access over large data.
- Random access: non-contiguous location access.

It is not always possible to make caches completely cold. Describe the method and measurement limits rather than claiming absolute cold-cache.

### 18.3. CPU, temperature, and background processes

CPU frequency can vary with load and temperature. Background processes create CPU or memory contention. For sensitive measurements, keep the environment stable, record hardware configuration, and avoid running multiple heavy benchmarks concurrently.

### 18.4. I/O and data larger than RAM

If the dataset exceeds RAM, measurements may mainly reflect disk reads/writes. This is not an error if that is the workload being evaluated, but it must be distinguished from purely CPU-bound algorithm measurements.

One can report separately:

- Input reading time.
- In-memory processing time.
- Output writing time.
- I/O bytes and block size.

## 19. Verifying correctness of data and results

A fast benchmark processing wrong data has no value.

Before running:

- Check element count, value range, and distinct key count.
- Check ascending/descending order if required by the workload.
- Check distribution parameters and seed.
- Check checksum or hash of the dataset.
- Check that data has not been unexpectedly altered.

After running:

- Verify output correctness via an oracle or invariant checks.
- For sorting, verify order and preservation of the element multiset.
- For searching, verify returned index or confirm absence.
- For hash tables, verify all keys can be queried back to correct values.
- For graph algorithms, check structural conditions or reference results on small graphs.

If verification takes time, place it outside the timed region, but do not omit it.

## 20. Distinguishing empirical average results from average-case analysis

Average-case analysis is the mathematical analysis of expected cost under a defined input distribution:

\[
\mathbb E_{X\sim\mathcal D}[T(X)].
\]

The average of several benchmark runs is only an empirical estimate of that expectation. Reliability depends on:

- Whether the data generation distribution matches \(\mathcal D\).
- Whether enough independent datasets were used.
- Whether the generator has bias.
- Whether the measurement suffers noise or bias.
- Whether input sizes lie in the range of conclusions.

If production workloads have a different distribution from the benchmark, the empirical average does not represent production workloads. Use anonymized traces or workload models derived from operational data when possible.

## 21. Selecting workloads by the question to answer

Some goals and corresponding workloads:

| Question | Suitable workload |
|---|---|
| Common performance on unstructured data | Multiple random seeds and multiple sizes |
| Does the algorithm exploit nearly-ordered data? | Ascending, descending, few inversions, long runs |
| Is it sensitive to duplicate keys? | Low cardinality, uniform and skewed distributions |
| Can bad inputs cause degeneration? | Adversarial patterns tied to implementation mechanics |
| Do hot queries improve caching? | Skewed query distributions and repeated accesses |
| Do graph algorithms depend on shape? | Path, star, grid, dense, sparse, scale-free |
| Does performance scale with \(n\)? | Geometrically increasing size sequence |

Do not generate adversarial data and use it as an average-performance estimate. Nor should only random data be used to claim an algorithm has a good worst-case guarantee.

## 22. Example design of a sorting experiment

Goal: compare three sorting implementations across data with diverse structures.

**Step 1 — Define algorithms.** Select insertion sort, first-pivot quicksort, and mergesort. Record equal-key handling and any algorithm-switching threshold.

**Step 2 — Define sizes.** Choose a sequence \(n\) scaling by a factor of 2, starting large enough for stable measurement cost and ending before exceeding memory limits.

**Step 3 — Define workloads.**

- Random permutation of distinct keys.
- Ascending array.
- Descending array.
- Array with a small fraction of swaps.
- Array with 10 distinct keys, uniformly sampled.
- Zipf arrays with two skew levels.
- Pattern crafted specifically to test fixed pivot.

**Step 4 — Generate datasets.** Use fixed seeds and save configurations. For each combination of \(n\) and workload, generate multiple independent datasets.

**Step 5 — Measure.** Generate data and copy outside the timed region. Alternate algorithm execution order. Warm up when appropriate, then record time and memory.

**Step 6 — Verify.** Verify results after each run. If the algorithm mutates the array, restore from the original before the next run.

**Step 7 — Report.** Present median, p95, dispersion, seed count, sizes, workload types, and implementation versions. Plot time against \(n\) for each workload rather than merging all into a single curve.

Results may show quicksort is fast on random data yet degenerates on ascending arrays; insertion sort can be very fast on nearly-ordered data; mergesort is more consistent across data types but needs auxiliary memory. Conclusions must be grounded in actual measured figures for the tested implementations.

## 23. How to read and present results

A benchmark table should include at minimum:

| Field | Example content |
|---|---|
| Algorithm | Name and variant |
| Input family | random-permutation, ascending, Zipf, adversarial |
| \(n\) | Number of elements |
| Domain \(U\) | Key domain size |
| Parameters | Swap ratio, Zipf \(s\), load factor... |
| Seed | Seed or dataset ID |
| Repetitions | Number of measurements |
| Time | Median and chosen quantiles |
| Memory | Peak auxiliary memory or RSS |
| Correctness | PASS/FAIL |
| Environment | CPU, RAM, OS, compiler/runtime |

When plotting charts:

- Use log axes when sizes span multiple orders of magnitude.
- Keep units and aggregation methods consistent across algorithms.
- Note sample counts and dispersion intervals.
- Separate workloads by color or separate panels with clear legends.
- Do not truncate axes in ways that exaggerate differences.
- Do not connect points if they belong to different distributions or configurations.

### 23.1. Comparing via ratios

If two algorithms \(A\) and \(B\) run on the same dataset, the ratio:

\[
R=\frac{T_A}{T_B}
\]

helps interpret relative speedup/slowdown. \(R<1\) means \(A\) is faster in that measurement; \(R>1\) means \(B\) is faster.

Across multiple workloads, report ratios per workload or use an appropriate aggregation. The arithmetic mean of ratios can be dominated by outliers; the geometric mean is typically more appropriate when aggregating independent speed ratios on a ratio scale.

## 24. Common pitfalls when generating and measuring data

- **Using only one random dataset.** A single seed can produce an unusually easy or hard case.
- **Omitting value domains.** Two uniform random arrays with different cardinalities behave differently.
- **Confusing permutations with sampling with replacement.** These two workloads have different key distributions.
- **Calling data nearly sorted without defining it.** Record inversion count, swap count, or runs.
- **Using ascending data as representative of all inputs.** It is just one workload family.
- **Using a bad input to estimate average-case.** Worst-case and expectation under a distribution are two separate questions.
- **Regenerating data inside the timed region.** Generator time can overwhelm the algorithm.
- **Running repeatedly on mutated inputs.** Later runs may measure a different workload.
- **Not alternating algorithm order.** Temperature and system load can introduce bias.
- **Reporting only the fastest run.** The minimum often hides variability.
- **Skipping correctness checks.** A fast yet wrong result is not a valid benchmark result.
- **Not verifying the generator.** Modulo bias or wrong parameters skew the distribution from the target.
- **Equating skew and collision.** Key frequency and hash function quality are two separate factors.
- **Not describing the adversary.** An adversarial pattern is only meaningful when stating which assumption it exploits.
- **Extrapolating too far.** Trends at small sizes can shift when cache, RAM, or I/O become bottlenecks.

## 25. Reproducible experimental workflow

Before running a benchmark, prepare a brief description covering:

1. Question to answer and hypothesis.
2. Algorithm, version, and configuration.
3. Size \(n\) and value domain \(U\).
4. Data family: random, ordered, skewed, or adversarial.
5. Distribution parameters, duplication level, and ordering structure.
6. Generator, PRNG, seed, and dataset checksum.
7. Run count, warm-up, and execution order.
8. Timed region and handling of input copies.
9. Time, memory, I/O, and correctness metrics.
10. Hardware, OS, compiler/runtime environment.
11. Statistics to report and chart presentation.
12. Scope limits of conclusions and untested workloads.

Retain configurations and datasets so others can re-run them. If data contains sensitive information, store only anonymized data or a synthetic generator with matching statistical properties.

## 26. Self-check exercises

**Question 1.** Is a random permutation of \(n\) distinct keys equivalent to sampling with replacement from domain \(U\)?

**Answer:** No. A permutation contains each key exactly once; sampling with replacement can produce multiple identical elements and depends on \(U\).

**Question 2.** Why record the seed when generating random data?

**Answer:** To recreate the exact dataset and re-verify experimental results.

**Question 3.** For insertion sort, how do ascending and descending data differ?

**Answer:** Ascending requires \(\Theta(n)\) work; descending with distinct keys has \(\Theta(n^2)\) shifts.

**Question 4.** What characteristic does a Zipf distribution describe?

**Answer:** Frequency decreases with rank, creating a few very popular keys and many rare keys.

**Question 5.** Why does skewed data not necessarily cause collisions in a hash table?

**Answer:** Skew describes key usage frequency; collision describes multiple distinct keys mapping to the same slot.

**Question 6.** How can first-pivot quicksort degenerate on an ascending array?

**Answer:** Each partition produces a subproblem of size nearly \(n-1\), leading to recurrence \(T(n)=T(n-1)+\Theta(n)\) and \(\Theta(n^2)\) time.

**Question 7.** Why should data generation time not be measured together with sorting time when the goal is comparing sorting algorithms?

**Answer:** Because generator cost can obscure or distort the time of the sorting operation; the two parts must be measured separately.

**Question 8.** If an algorithm mutates the input array, what must be done between measurements?

**Answer:** Restore or create a fresh copy from the original dataset so every run receives the same workload.

**Question 9.** What two questions do median and p95 answer?

**Answer:** Median describes a typical run; p95 describes the threshold that 95% of measurements do not exceed, useful when tail latency matters.

**Question 10.** Does a benchmark on random data prove an algorithm has a good worst case?

**Answer:** No. Worst-case analysis or constructing adversarial workloads tailored to the algorithm is needed.

---

Random data, pre-sorted data, skewed data, and adversarial data test different facets of an algorithm. A meaningful benchmark must specify value domain, order, frequency, structure, and data generation method; use seeds for reproducibility; separate data creation cost from the timed region; restore inputs between runs; and report both variability and resource usage. Empirical results only support conclusions within the tested workloads. For a thorough evaluation, combine data representative of daily operation with boundary and adversarial cases, while cross-checking against theoretical analysis.
