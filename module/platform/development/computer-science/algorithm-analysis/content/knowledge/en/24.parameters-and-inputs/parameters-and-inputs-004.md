# Distinct value counts, key duplicates, and frequency distributions

In the module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, we analyze the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The content also includes lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **Parameters and Data Properties** chapter. Input size n is often not sufficient to describe an algorithm's cost. Two arrays with the same n elements can be very different: the first array contains all distinct values, while the second contains only a few values repeated thousands of times. Sorting, searching, frequency counting, deduplication, and hashing algorithms can react differently to those two data structures.

We add the parameters:

- **d:** number of distinct values in the input.
- **f_i:** number of occurrences of the i-th distinct value.
- **f_max:** maximum frequency of any value.
- **n−d:** number of excess elements due to duplicates, counted after keeping one representative per value.
- **H:** empirical entropy of the frequency distribution.
- **q:** number of contiguous runs of equal values in the input order.

These parameters describe different aspects. Knowing d alone is not enough to know the concentration of frequencies; knowing frequencies alone does not describe the order of elements in the array. Good analysis must identify which parameters actually affect the algorithm and not substitute one assumption with another parameter.

## 1. Input model: element count and distinct value count

Consider an input sequence:

\[
A=(a_1,a_2,\ldots,a_n)
\]

Assume n ≥ 1. Let the set of distinct values appearing in A be:

\[
V(A)=\{v_1,v_2,\ldots,v_d\}
\]

Then:

\[
1\leq d\leq n
\]

The number d is the **cardinality** of the value set in the input, i.e., the number of distinct values that actually appear.

For each value v_i, define its frequency:

\[
f_i=\left|\{j:a_j=v_i\}\right|
\]

Each f_i is a positive integer and:

\[
\boxed{\sum_{i=1}^{d}f_i=n}
\]

We can order the frequencies in non-increasing order:

\[
f_1\geq f_2\geq\cdots\geq f_d\geq1
\]

This ordering serves only to describe the distribution; index i is not necessarily the key-value order.

### 1.1. Two boundary cases

**All values are distinct:**

\[
d=n,\qquad f_i=1\ \text{for all }i
\]

There are no duplicate keys. This is the input case with the maximum number of distinct values.

**All values are equal:**

\[
d=1,\qquad f_1=n
\]

Every element has the same key. This is the case of maximum duplication.

Between the two extremes lie many different distributions. For example, n = 10 can have d = 3 with frequencies (6, 3, 1), (4, 4, 2), or (8, 1, 1). All three have the same n and d yet different degrees of concentration.

### 1.2. Distinct value ratio

For n > 0, define the distinct value ratio:

\[
\rho=\frac dn
\]

We have \(1/n\leq\rho\leq1\).

- \(\rho=1\): all elements are distinct.
- \(\rho\) close to 1: few duplicates.
- \(\rho\) small: many repeated elements.
- \(\rho=1/n\): all elements are equal.

The duplication ratio by counting excess elements is:

\[
\frac{n-d}{n}=1-\rho
\]

One must state clearly how “duplication rate” is defined. The quantity above counts the number of redundant copies after keeping one representative for each value; it is not the probability that an arbitrary pair of positions has the same value.

### 1.3. Number of excess elements due to duplicates

If one representative of each distinct value is kept, the number of remaining elements is:

\[
D=n-d
\]

D is the number of excess elements. It equals 0 when all values are distinct and equals n−1 when all elements are equal.

D is useful when estimating the number of records removable in a deduplication step, but it does not indicate whether duplicates are concentrated on one key or spread evenly across many keys.

## 2. Describing the concentration of frequency distributions

The distinct value count d tells how many different keys exist, but does not tell how many times each key appears. We need additional statistics of the frequency vector.

### 2.1. Maximum frequency

Define:

\[
f_{\max}=\max_{1\leq i\leq d}f_i
\]

f_max indicates how many times a most frequent value appears.

- If \(f_{\max}=1\), all values are distinct.
- If \(f_{\max}\) is close to n, one key dominates most of the input.
- If \(f_{\max}\) is close to n/d, the distribution tends to be balanced.

However, f_max alone still does not describe the entire distribution. Two inputs with the same n, d, and f_max can still allocate the remaining frequencies differently.

### 2.2. Number of position pairs with equal values

For a value appearing f_i times, the number of position pairs carrying that value is:

\[
\binom{f_i}{2}=\frac{f_i(f_i-1)}2
\]

Summing over all values:

\[
\boxed{
P_{\mathrm{equal}}=\sum_{i=1}^{d}\binom{f_i}{2}
}
\]

This is the number of position pairs in the array with equal keys.

If a pair of distinct positions is chosen uniformly at random among the n positions, the probability that the two values are equal is:

\[
P(\text{two positions have the same value})
=\frac{P_{\mathrm{equal}}}{\binom n2}
\]

for n ≥ 2.

This quantity reflects pairwise duplication. It grows rapidly when a few keys have large frequencies.

### 2.3. Sum of squared frequencies

Set:

\[
S_2=\sum_{i=1}^{d}f_i^2
\]

Since \(f_i^2=f_i+2\binom{f_i}{2}\), we have:

\[
\boxed{S_2=n+2P_{\mathrm{equal}}}
\]

S₂ can be used to analyze equal-key pair counts, certain bucket structures, and probability calculations. It is sensitive to keys appearing very many times because squaring amplifies the weight of large frequencies.

### 2.4. Empirical entropy

Set:

\[
p_i=\frac{f_i}{n}
\]

This is the empirical occurrence proportion of value v_i. Base-2 Shannon entropy:

\[
\boxed{
H=-\sum_{i=1}^{d}p_i\log_2p_i
}
\]

Entropy measures the dispersion of probabilities across values:

- If all values are distinct, each \(p_i=1/n\), so \(H=\log_2n\).
- If all elements are equal, there is only one value with p₁ = 1, so H = 0.
- For d values, \(0\leq H\leq\log_2d\).
- For fixed d, entropy is maximized when frequencies are as balanced as possible.

Entropy is useful when cost relates to uncertainty or frequency-based encoding. It does not replace d, f_max, or S₂; these quantities measure different aspects.

### 2.5. Effective number of values

One can define the effective number of values in terms of entropy:

\[
d_{\mathrm{eff}}=2^H
\]

We have \(1\leq d_{\mathrm{eff}}\leq d\). When frequencies are balanced, d_eff is close to d; when a few values dominate, d_eff is smaller than d.

This is a summary of dispersion, not the exact number of distinct keys. d remains the exact unique value count.

## 3. Same n and d but different distributions

Consider two arrays with n = 12 and d = 4.

| Statistic | Distribution A | Distribution B |
|---|---:|---:|
| Frequencies | (3, 3, 3, 3) | (9, 1, 1, 1) |
| Distinct values d | 4 | 4 |
| Maximum frequency | 3 | 9 |
| Excess elements n−d | 8 | 8 |
| Equal pairs | 12 | 36 |
| Entropy (bits, approx.) | 2.000 | 1.208 |

Both inputs have the same size, the same number of distinct keys, and the same number of excess elements. Yet distribution B is much more concentrated on a single key.

For distribution A:

\[
P_{\mathrm{equal}}
=4\binom32=12
\]

For distribution B:

\[
P_{\mathrm{equal}}
=\binom92+3\binom12=36
\]

If an algorithm has a cost depending on duplicate key pairs, f_max, or concentration level, knowing only n and d will not suffice to predict cost.

### 3.1. Extreme examples

For fixed n and d, the most balanced frequencies possible are obtained by splitting n into d nearly equal parts. The most concentrated distribution has one key appearing n−d+1 times and each remaining key appearing once:

\[
(n-d+1,1,1,\ldots,1)
\]

A balanced distribution reduces the sum of squared frequencies and the number of equal pairs; a concentrated distribution makes these quantities larger.

### 3.2. Why are multiple parameters needed?

Each parameter answers a different question:

| Parameter | Question |
|---|---|
| n | How many elements are there? |
| d | How many distinct values are there? |
| n−d | How many redundant copies are there? |
| f_max | At most how many times does one key appear? |
| \(P_{\mathrm{equal}}\) | How many position pairs share the same key? |
| S₂ | What is the concentration by sum of squared frequencies? |
| H | How much uncertainty does the frequency distribution have? |
| q | Into how many contiguous runs are equal values grouped? |

Not every algorithm needs all parameters. Choose quantities tied to the algorithm's cost mechanism.

## 4. Frequencies do not describe order of appearance

The frequency vector ignores element order. Two sequences can have the same frequencies for each value yet very different orderings.

Example:

- Sequence A: 1, 1, 1, 2, 2, 2.
- Sequence B: 1, 2, 1, 2, 1, 2.

Both have n = 6, d = 2, and frequencies (3,3). Yet sequence A has two contiguous value runs, while sequence B has six runs.

### 4.1. Number of contiguous runs

A run is a maximal contiguous segment in which all elements have the same value. Let q be the number of runs in the sequence.

Example:

- Sequence 1,1,1,2,2,2 has q = 2.
- Sequence 1,2,1,2,1,2 has q = 6.
- Sequence 5,5,5,5 has q = 1.

With d distinct values:

\[
d\leq q\leq n
\]

Each value appears in at least one run, but one value can appear in multiple runs if its occurrences are interrupted by other values.

### 4.2. Runs and algorithms for sorted data

If the input is already sorted by key, equal elements sit adjacent to one another and q = d. Then frequencies can be counted in a single scan over the runs.

If the input is unsorted, the same histogram can have q as large as n. Direct run-length encoding cannot group identical values located far apart without sorting or using an auxiliary structure.

### 4.3. Order can affect time

A linear search algorithm stops at the first occurrence. If the target key appears multiple times, the position of the first occurrence depends on order, not just frequency.

An adaptive sorting algorithm can exploit pre-existing runs. Therefore, data analysis should separate:
- Value statistics: n, d, f_i, H.
- Order statistics: q, number of inversions, or sortedness, if the algorithm depends on order.

## 5. Impact on sorting algorithms

The number of distinct values and degree of duplication can substantially affect how sorting handles equal elements.

### 5.1. General comparison sort

The Ω(n log n) lower bound for comparison-based sorting is a worst-case bound over the general class of inputs with n distinct keys. If the problem or workload has many duplicate keys, the input structure changes; one should not automatically apply the conclusion to a problem variant with added assumptions about distinct value counts without re-analyzing.

Merge Sort still takes O(n log n) time for n elements, regardless of duplicate keys. Stable merging can preserve the relative order of equal elements. Its fundamental cost still depends on n, even though the output may contain few distinct values.

### 5.2. Two-way Quicksort and duplicate keys

A two-way partition may place elements smaller than the pivot on one side and elements greater than or equal to the pivot on the other side. If all elements are equal and the partitioning rule always sends them to the same side, the two subproblems can have sizes n−1 and 0.

The recurrence then has the form:

\[
T(n)=T(n-1)+\Theta(n)
\]

and total time is Θ(n²). Choosing a random pivot does not by itself resolve the situation if all values are equal and the partitioning rule still treats all of them as belonging to one side.

### 5.3. Three-way Quicksort

Three-way partitioning divides the segment into:

- Less than pivot.
- Equal to pivot.
- Greater than pivot.

Only the less-than and greater-than regions are called recursively; the equal-to-pivot region is already in its proper relative position and needs no further processing.

For an array consisting entirely of equal values, a single Θ(n) partition pass produces an equal-to-pivot region of n elements and two empty recursive regions. The algorithm finishes after Θ(n) work.

With many duplicate values, this partitioning avoids repeatedly splitting a group of equal keys. Overall cost still depends on pivot selection order and group distribution; one should not infer a time formula solely from d while ignoring implementation details.

### 5.4. Sorting by frequency

If the goal is to group identical values or output each key along with its occurrence count, one can:
1. Scan n elements and count frequencies.
2. Sort the d distinct keys in the required order.
3. Output each key f_i times if reconstructing the sorted sequence is needed.

With a hash-based frequency table having O(1) expected time per update, the counting step takes O(n) expected time; sorting the distinct keys by comparison takes O(d log d); outputting results takes O(n). Expected total:

\[
O(n+d\log d)
\]

This is a suitable strategy when d is much smaller than n and the key structure supports a frequency table. If a suitable hash table is unavailable or worst-case guarantees are needed, update costs may differ.

## 6. Impact on search

In linear search on an unsorted sequence, the key's frequency and order of appearance jointly determine the number of checks.

### 6.1. Keys appearing multiple times

If key x appears f times in a uniform random permutation of n elements, the position of the first occurrence is the smallest among the f positions of x.

The expected smallest position is:

\[
\boxed{\mathbb E[\text{first position of }x]
=\frac{n+1}{f+1}}
\]

The formula assumes the element ordering is a random permutation and search stops at the first occurrence. As f increases, the expected number of checks decreases.

If the sequence has a fixed order, f alone cannot tell the first position; the key might appear right at the start or very near the end.

### 6.2. Query distribution also matters

Let q_i be the probability of querying value v_i, and q_abs be the probability of querying a nonexistent value. If the sequence is randomly permuted, the expected number of checks of linear search can be written as:

\[
\mathbb E[C]
=\sum_{i=1}^{d}q_i\frac{n+1}{f_i+1}
+q_{\mathrm{abs}}n
\]

with:

\[
q_{\mathrm{abs}}+\sum_iq_i=1
\]

If queries favor high-frequency keys, linear search can stop earlier. If queries mostly target rare or nonexistent keys, the cost increases.

One must distinguish the frequency distribution in the data from the query distribution. These two distributions can be the same or different.

### 6.3. Binary search and duplicate keys

In a sorted array, binary search still requires O(log n) comparisons to find a matching position. If the first or last position of a duplicate key is needed, a boundary-finding variant can be used in O(log n) comparisons.

If one only needs to search within the separated set of d distinct values, one can search on a structure holding the d keys and look up the corresponding frequency. However, the cost of building that structure must be counted or amortized over the number of queries.

## 7. Impact on frequency counting, deduplication, and dictionaries

When d is much smaller than n, many problems can be solved by processing each distinct value once and storing occurrence counts.

### 7.1. Frequency table using a hash map

Pseudocode:

~~~text
COUNT-FREQUENCIES(A):
    count = empty map

    for x in A:
        if x is in count:
            count[x] = count[x] + 1
        else:
            count[x] = 1

    return count
~~~

There are n updates and d distinct keys in the map. With a hash map having O(1) expected update time, total expected time is O(n), and memory for key entries and counters is O(d).

One must distinguish:
- Every input element is still read and processed, so time cannot be less than Ω(n) if the input is provided explicitly.
- Table memory depends on the number of distinct keys d.
- Expected guarantees of a hash map depend on assumptions about the hash function and key distribution.

### 7.2. Frequency table using a balanced search tree

If using a balanced search tree to store d keys, each update costs O(log(d+1)) in the worst case. Processing n elements totals:

\[
O(n\log(d+1))
\]

Memory is O(d). Using \(\log(d+1)\) keeps the expression well-defined and reflects constant cost when d = 1.

### 7.3. Known small value range

If keys are integers in the range [0,k−1], a count array of size k can be used:

- Initialize count array: O(k).
- Scan n elements and increment counters: O(n).
- Memory: O(k).

Total time is O(n+k). When k is small or k = O(n), this approach can be efficient. If the value range is huge while d is small, a k-element array can waste memory; a hash table or search tree is usually more suitable.

### 7.4. Deduplication

If each value needs to appear only once:
- A hash set can process n elements in O(n) expected time and store O(d) keys.
- A balanced tree can process in O(n log(d+1)) worst-case time.
- Sorting then scanning takes O(n log n) time with comparison sort and O(1) or O(n) auxiliary memory depending on the algorithm.

If preserving first-occurrence order is required, the data structure must store additional order information. If preserving all copies and relative order is required, the problem differs from merely taking the value set.

### 7.5. Grouping by key

Data processing systems often require group-by: grouping all records with the same key into one group. The number of groups is d, and the number of records is n.

Time to process all records usually has a lower bound of Ω(n) because every record must be read. Memory for the group list or summary table typically depends on d; memory storing all members of the groups can still depend on n.

One should not conclude O(d) memory if each group retains all original records. State clearly whether the structure stores frequencies or member lists.

## 8. Distinguishing duplicate keys from hash collisions

These two concepts are often confused.

### 8.1. Duplicate keys

Two positions i and j are duplicate keys if:

\[
a_i=a_j
\]

They represent the same logical value. In a frequency table, these two records typically update the same entry.

### 8.2. Hash collisions between distinct keys

Given a hash function h, two distinct keys x and y can collide if:

\[
x\neq y,\qquad h(x)=h(y)
\]

This is a hash collision. The two keys remain two distinct values, but are mapped into the same bucket or hash slot.

If g_b is the number of distinct keys mapped to bucket b, the number of colliding pairs of distinct keys inside buckets is:

\[
P_{\mathrm{hash}}
=\sum_b\binom{g_b}{2}
\]

This formula counts pairs of distinct keys sharing a bucket. It differs from:

\[
P_{\mathrm{equal}}=\sum_i\binom{f_i}{2}
\]

which is the number of position pairs having the same input value.

### 8.3. Example

Suppose the input sequence is: A, A, B, C, C.

We have n = 5, d = 3, and frequencies A:2, B:1, C:2. Number of equal-key position pairs:

\[
P_{\mathrm{equal}}=\binom22+\binom12+\binom22=2
\]

Suppose the hash function maps A and B to bucket 0, and C to bucket 1. Two distinct keys A and B collide in bucket 0:

\[
P_{\mathrm{hash}}=\binom22+\binom12=1
\]

The two numbers 2 and 1 measure two different phenomena. A key appearing many times does not automatically create collisions between distinct keys.

### 8.4. Impact on hash maps

A hash map handles duplicate-key records by finding the right entry and updating the value, e.g., incrementing a counter. Collisions between distinct keys force the structure to distinguish them via comparison or a collision-resolution mechanism.

Therefore, when measuring hash map performance, separate:
- Number of updates to existing keys.
- Number of insertions of new keys.
- Number of collisions between distinct keys.
- Chain length or probe sequence length in buckets.
- Cost of key comparison and hash function computation.

## 9. Multi-parameter time and memory analysis

Instead of writing only T(n), cost can be described in terms of multiple parameters:

\[
T=T(n,d,f_{\max},H,q,\ldots)
\]

Not all are always needed. Choose parameters according to what drives the cost.

### 9.1. Examples of cost forms

| Task | A common bound form | Important parameters |
|---|---|---|
| Read entire input | Ω(n) | n |
| Build frequency table via hash map | O(n) expected | n, d, hash assumptions |
| Build frequency table via balanced tree | O(n log(d+1)) | n, d |
| Store one entry per key | O(d) memory | d |
| Sort d distinct keys | O(d log d) comparisons | d |
| Re-output n elements | Ω(n) output operations | n |
| Count equal pairs from frequencies | O(d) after obtaining f_i | d |
| Compute equal position pairs from histogram | \(\sum_i\binom{f_i}{2}\) | frequency vector |

These expressions describe specific steps or assumptions. For instance, expected O(n) for a hash map is not an unconditional worst case for every choice of hash function.

### 9.2. When can n be replaced by d?

If a step processes only the already-extracted distinct values, the cost of that step can depend on d instead of n. For example, sorting a list of unique keys costs O(d log d).

However, to create the unique list from an explicit input, the algorithm still must read n elements. The overall process typically has the form:

\[
O(n)+O(d\log d)
\]

One must not replace n with d everywhere if every element still has to be read.

### 9.3. Time and memory can depend on different parameters

A frequency table needs O(d) storage entries, while construction time must process n records. Therefore:

\[
T(n,d)=O(n)\ \text{(expected, with an appropriate hash map)}
\]

while:

\[
S(n,d)=O(d)
\]

If lists of all elements in each group must be stored, memory is again O(n). The same algorithm can have different dominant parameters for time and space.

### 9.4. Worst-case analysis over all inputs of size n

If no assumptions are made about the number of distinct values, d can equal n. When taking the worst case over all inputs of size n, one must consider the valid domain of d and unfavorable frequency distributions.

For example, an algorithm taking O(n log(d+1)) time will have a worst case of O(n log n) because d ≤ n. Yet for workloads with small d, the expression in d provides more detailed information.

## 10. Designing benchmarks by key duplication level

A benchmark that varies only n can miss the effect of the data. To measure duplicate-sensitive algorithms, control n, d, and the frequency shape.

### 10.1. Data families to include

| Data family | Characteristics | What to observe |
|---|---|---|
| All distinct | d = n, all f_i = 1 | No-duplicate case |
| All equal | d = 1, f₁ = n | Maximum duplicate group |
| Balanced frequencies | f_i close to n/d | Many similarly sized groups |
| One dominant key | f_max close to n | High concentration |
| Zipf or skewed distribution | A few common keys, many rare keys | Long-tail effects |
| Same histogram, different order | Keep f_i fixed, change order | Sensitivity to runs and positions |
| Key-sorted input | q = d | Ability to exploit runs |
| Interleaved input | q can be close to n | Few contiguous runs |

When comparing, hold other factors steady and vary one parameter at a time if possible.

### 10.2. Metrics to record

Besides n and running time, record:
- d and the ratio d/n.
- f_max and the frequency histogram.
- Number of equal pairs or S₂.
- Entropy H if dispersion matters.
- Number of runs q if the algorithm exploits order.
- Number of comparisons, map updates, probes, or allocations.
- Peak memory and auxiliary memory.
- Number of reads/writes if data exceeds RAM.

These metrics help explain why two datasets of the same n have different runtimes.

### 10.3. Measuring preprocessing as well

If a benchmark builds a frequency table before running the algorithm, state clearly whether preprocessing cost is included.

Two reporting approaches have different meanings:

- **Query cost:** excludes index construction, suitable when the index already exists and serves many queries.
- **End-to-end cost:** includes reading data, building structures, processing, and outputting results.

Do not compare an algorithm measured with preprocessing included against another algorithm with that part excluded.

### 10.4. Repetition and timing distribution

Measured time is affected by cache, allocators, runtime, and system load. Run multiple trials, report median or appropriate percentiles, and keep the environment and configuration consistent.

If the algorithm is randomized, record the seed or seed distribution; do not cherry-pick a favorable run. Benchmarks complement theoretical analysis and do not replace bound proofs.

## 11. Synthesis example: choosing a data structure by n and d

Suppose we need to read n records, group by key, and sum values for each key. There are d distinct keys.

### 11.1. Hash map

Each record performs one hash, entry lookup, and sum update. With a hash map having O(1) expected performance per operation:

\[
T_{\mathrm{hash}}=O(n)\ \text{expected}
\]

Memory:

\[
S_{\mathrm{hash}}=O(d)
\]

This suits cases where d is large yet still fits in memory, or when online key-based updates are required.

### 11.2. Balanced search tree

Each record searches or inserts the key in a tree with at most d nodes:

\[
T_{\mathrm{tree}}=O(n\log(d+1))
\]

Memory is O(d). Trees have better worst-case guarantees than hash maps in the comparison model, but usually have higher constants and pointer overhead.

### 11.3. Count array when the key range is small

If keys are integers in the range [0,k−1]:

\[
T_{\mathrm{array}}=O(n+k),\qquad
S_{\mathrm{array}}=O(k)
\]

If k is much smaller than the possible key space, this can be an efficient choice. If k is very large while d is small, a count array can consume unnecessary memory.

### 11.4. How to choose

- Small n: initialization overhead can matter more than asymptotic differences.
- Small d, wide key range: a hash map or balanced tree usually saves memory over a full-range array.
- Known small k: a count array is simple and has good locality.
- Key ordering needed: a tree or a step sorting the d distinct keys may be suitable.
- Worst-case guarantees needed: consider a balanced tree rather than relying only on hash map expectation.
- Retaining all records needed: memory depends not only on d but also on n.

There is no single best structure for all n, d, and query requirements. Decisions must be based on the cost model and workload.

## 12. Common pitfalls

**Using only n to describe every input.** Two datasets with the same n but different d and frequencies can produce different costs.

**Confusing d with n−d.** d is the number of distinct keys; n−d is the number of redundant copies after keeping one representative per key.

**Assuming same n and d implies same distribution.** Frequencies (3,3,3,3) and (9,1,1,1) have the same n,d yet different concentration.

**Using f_max instead of the full histogram.** A maximum frequency does not reveal how the remainder is distributed.

**Confusing duplicate keys with hash collisions.** Two records with the same key are one logical value; two different keys in the same bucket are a hash collision.

**Ignoring input order.** A histogram does not indicate whether equal values are adjacent; q can affect adaptive algorithms.

**Claiming every algorithm is faster with many duplicate keys.** The effect depends on algorithm structure. A two-way Quicksort can perform poorly on all-equal data.

**Replacing n with d everywhere.** Reading n elements still requires Ω(n) operations if the input is given explicitly.

**Forgetting output cost.** If n records must be re-output, the output alone requires Ω(n) operations.

**Calling O(n) of a hash map an unconditional worst case.** The bound is typically expected under assumptions on the hash function and appropriate distribution.

**Using entropy in place of the distinct key count.** \(2^H\) is the effective number of values, not the exact cardinality d.

**Failing to separate preprocessing and query costs.** An index can make queries fast, yet build cost must still be accounted for at the end-to-end level.

**Benchmarking only on uniformly random data.** Skewed data, hot keys, all-distinct, and all-equal inputs can expose different behaviors.

## 13. Workflow for analyzing an input with duplicate keys

When analyzing an algorithm on data that may contain repeated values:

1. **Define n:** number of input elements or records.
2. **Define d:** number of distinct values actually appearing.
3. **Construct the histogram:** determine f_i and check \(\sum_i f_i=n\).
4. **Compute f_max:** find the most frequently occurring key.
5. **Compute excess elements:** n−d.
6. **If pair analysis is needed:** compute \(\sum_i\binom{f_i}{2}\).
7. **If dispersion is needed:** compute entropy H or an appropriate statistic.
8. **If the algorithm is order-sensitive:** measure run count q or sortedness.
9. **Identify primary operations:** comparisons, hashing, updates, output, allocation, or I/O.
10. **Write parameterized complexity:** such as T(n,d) and S(d), along with assumptions.
11. **Separate worst-case and expected:** especially for hash maps or randomized algorithms.
12. **Check output and preprocessing:** do not omit costs of reading, building structures, and outputting data.
13. **Design benchmarks:** vary n, d, frequency skew, and order in a controlled manner.
14. **Report scope:** explicitly state key-range assumptions, distribution, and computational model.

### 13.1. Reporting template

A report can record:

- Size: n = ...
- Distinct keys: d = ...
- Ratio d/n: ...
- Maximum frequency: f_max = ...
- Equal-key position pairs: ...
- Empirical entropy: ...
- Contiguous runs: q = ...
- Model: worst-case / expected / average-case.
- Time: ...
- Auxiliary memory: ...
- Preprocessing and output costs: ...
- Assumptions: key range, order, hash function, randomness source.

This template helps readers understand which data produced the measurements and reproduce comparisons.

## 14. Self-check exercises

**Exercise 1.** For a sequence with n elements and d distinct values, what condition do n and d satisfy?

**Exercise 2.** A sequence has n = 12 and frequencies (3,3,3,3). Compute d, n−d, and f_max.

**Exercise 3.** For frequencies (9,1,1,1), compute the number of position pairs with equal values.

**Exercise 4.** Prove \(S_2=n+2P_{\mathrm{equal}}\).

**Exercise 5.** When does empirical entropy reach its maximum value for fixed d?

**Exercise 6.** Two sequences have the same histogram but different orders. Which parameter can describe the number of contiguous runs of equal values?

**Exercise 7.** Why can n not be replaced by d when computing the cost of reading the entire input?

**Exercise 8.** A frequency table using a hash map has expected time O(n) and memory O(d). Explain the role of each parameter.

**Exercise 9.** Distinguish duplicate keys from hash collisions between two distinct keys.

**Exercise 10.** Why can two-way Quicksort run in Θ(n²) on data where all keys are equal?

**Exercise 11.** For a sequence where key x has frequency f and the order is a random permutation, what is the expected position of the first occurrence of x?

**Exercise 12.** Why do benchmarks need balanced distributions, skewed distributions, and data with the same histogram but different orders?

### Answer hints

1. \(1\leq d\leq n\), if n ≥ 1.
2. d = 4, n−d = 8, f_max = 3.
3. \(\binom92+3\binom12=36\).
4. Because \(f_i^2=f_i+f_i(f_i-1)=f_i+2\binom{f_i}{2}\). Sum over i and use \(\sum_i f_i=n\).
5. When frequencies are as balanced as possible, i.e., p_i close to 1/d.
6. The run count q.
7. An explicit input has n elements; the algorithm must read each element at least once if all must be processed.
8. n determines the number of updates; d determines the number of distinct key entries to store.
9. Duplicate keys share the same logical value; hash collisions occur when two distinct keys share the same hash value or bucket.
10. If all elements equal the pivot and partitioning places them all on one side, each step removes only one element from the next call, yielding \(T(n)=T(n-1)+\Theta(n)\).
11. \((n+1)/(f+1)\), assuming the order is a random permutation and search stops at the first occurrence.
12. Because runtime can depend on frequency concentration and run order, not only n and d.

## Conclusion

The element count n does not fully describe the structure of data with duplicate keys. The distinct value count d, frequency vector f_i, f_max, equal-pair count, entropy, and run count supply distinct information about cardinality, concentration, and order.

These parameters explain why a frequency table has O(d) memory yet must read O(n) elements, why three-way Quicksort handles groups of equal keys better than some two-way partitions, and why hash map performance must separate duplicate keys from collisions between distinct keys. When analyzing or benchmarking, state n, d, frequency distribution, data order, cost model, and included preprocessing. Use only parameters truly tied to the algorithm's mechanism to reach conclusions that are both accurate and useful.
