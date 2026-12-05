# Cost of maintaining data summaries in the streaming model

In the *data stream* model, data arrives continuously and can be much larger than available memory. An algorithm usually cannot store the entire history. Instead, it keeps a small **summary**, updates the summary as each element arrives, and answers approximate queries from the retained state.

A small summary is not free. Each new element may require lookups, counter updates, sample replacements, structure compression, or block merges. Cost must be evaluated across multiple dimensions: per-element update time, total time to process the stream, query time, memory in bits, cost of merging summaries, and answer error.

In **Computer Science Algorithm Analysis**, we analyze algorithm correctness, time, and memory as functions of input size. For streaming algorithms, input size may be huge or unknown beforehand; thus, the state retained by the algorithm and the cost of maintaining that state become central. This lesson presents cost models, error types, examples of Misra–Gries and reservoir sampling, and trade-offs among memory, update speed, and approximation quality.

After this lesson, you can:

- Describe streaming algorithms via summary state and per-element update operations.
- Distinguish update cost, query cost, total cost, and merge cost.
- Estimate summary memory in bits, not just in number of variables.
- Distinguish additive error, relative error, rank error, and probabilistic error.
- Explain the impact of accuracy parameter \(\varepsilon\) and failure probability \(\delta\).
- Analyze worst-case, expected, and amortized update costs.
- Describe the Misra–Gries algorithm for finding frequent-item candidates.
- Describe reservoir sampling and its uniform sample guarantee over stream prefixes.
- Evaluate mergeability of summaries from multiple streams or partitions.
- Identify difficulties when handling sliding windows and expiring data.
- Choose a cost model appropriate for data arrival rate and memory limits.

## 1. Data stream model

A data stream is a sequence of elements arriving in order:

\[
x_1,x_2,\ldots,x_t,\ldots
\]

The algorithm processes each element as it appears. At time \(t\), the algorithm has seen the prefix:

\[
X_t=(x_1,x_2,\ldots,x_t).
\]

In the *one-pass* model, the algorithm is not allowed to go back and read old elements from the source. It must retain necessary information in its current memory state.

### Summary state

Let \(S_t\) denote the state after processing \(t\) elements. The algorithm has two conceptual operations:

\[
S_t=\operatorname{Update}(S_{t-1},x_t)
\]

and:

\[
\widehat{q}_t=\operatorname{Query}(S_t).
\]

Where:

- Update takes the old state and the new element, returning the new state.
- Query reads the state to estimate a quantity of interest.
- \(\widehat q_t\) is the estimated answer; it may be a number, a candidate set, or a small structure.

A summary may contain counters, representative keys, random samples, filters, compressed levels, or a probabilistic structure.

### Example stream queries

A network monitoring system may need to answer:

- Roughly how many distinct IP addresses have appeared?
- Which keys account for a large share of total requests?
- Approximately what is the 95th percentile of latency?
- What is the sum or average of a metric?
- Does a small sample represent the entire traffic?

Storing every event to answer exactly may exceed memory limits. A summary algorithm keeps a small state while accepting controlled error.

## 2. Components of maintenance cost

One should not lump all costs into a single number. A summary maintained over its lifetime can incur the following types of costs.

### Update cost

Let \(u_t\) be the time to process the \(t\)-th element. Total update time after \(n\) elements is:

\[
U(n)=\sum_{t=1}^{n}u_t.
\]

If each update costs at most \(O(1)\) in the word-RAM model, total update cost is \(O(n)\). However, if occasional compression or restructuring takes \(O(k)\), worst-case or amortized analysis is needed.

### Query cost

Let \(q_j\) be the cost of the \(j\)-th query. For \(r\) queries:

\[
Q(r)=\sum_{j=1}^{r}q_j.
\]

A summary may update very quickly yet require scanning the entire structure on queries. Conversely, a structure doing more work on updates may answer queries almost instantaneously.

### Memory cost

Let \(M_t\) be the number of memory bits used after processing \(t\) elements. Peak memory is:

\[
M_{\max}(n)=\max_{0\le t\le n}M_t.
\]

One must count keys, counters, pointers, metadata, buffers, and random state. Counting entries in a structure without multiplying by bits per entry can substantially underestimate memory.

### Merge and state-transfer cost

In distributed systems, each machine can maintain a local summary. Afterward, the system must merge summaries or transmit them to an aggregator.

Let \(G(k)\) be the cost of merging states of total size \(k\), and \(B\) be the number of bits transmitted over the network. Network and merge costs can outweigh local update costs if the summary is not designed to merge efficiently.

### Total lifetime cost

A simple accounting is:

\[
T_{\mathrm{total}}
=
T_{\mathrm{init}}+U(n)+Q(r)+T_{\mathrm{merge}}+T_{\mathrm{output}}.
\]

Depending on the application, some components may not appear. Clearly state which costs were included and which were omitted.

## 3. Per-element update complexity

A streaming algorithm is often evaluated by per-element processing cost, yet one must specify which type of bound it is.

### Worst-case bound

If every update takes at most \(O(k)\), then regardless of how data arrives, no single update exceeds that bound in the model under consideration.

Worst-case bounds matter when the system has strict per-event response latency limits.

### Expected bound

If updates use randomized hashing or random choices, cost can be \(O(1)\) in expectation under assumptions about the hash function or randomness source.

When reporting expected bounds, state clearly what randomness source the expectation is taken over and whether inputs can be chosen adaptively to exploit the hash structure.

### Amortized bound

An individual operation may take more than \(O(1)\), yet expensive operations happen rarely. If total cost of \(n\) updates is \(O(n)\), average amortized cost is:

\[
\frac{O(n)}{n}=O(1)
\]

per element.

Amortized bounds are useful when a structure periodically compresses, merges, or evicts many items at once. They do not assert that every single event is processed in constant time.

### Distinguishing the three bound types

| Bound type | Question answered |
|---|---|
| Worst-case | How expensive can a single worst update be? |
| Expected | What is the average cost over randomness? |
| Amortized | How is the total cost of a sequence of updates bounded? |

A real-time system may need a worst-case bound for per-event latency, even when total amortized cost is very good.

## 4. Summary error

A summary usually does not retain enough information to answer every query exactly. We must describe the type of error the algorithm permits.

### Additive error

An estimate \(\widehat q\) has additive error at most \(\varepsilon N\) if:

\[
|\widehat q-q|\le\varepsilon N,
\]

where \(q\) is the true value, \(N\) is usually the number of processed elements, and \(\varepsilon>0\) is the accuracy parameter.

For example, if \(N=1\,000\,000\) and \(\varepsilon=0.01\), the maximum additive error under this definition is 10,000.

### Relative error

Relative error \(\varepsilon\) is usually written:

\[
|\widehat q-q|\le\varepsilon |q|.
\]

It is meaningful when \(q\) is nonzero and not too small. If \(q=0\), or very close to 0, relative error may be unhelpful or undefined.

### Combined error

Some guarantees combine additive and relative error:

\[
|\widehat q-q|
\le
\varepsilon |q|+\eta N,
\]

with \(\eta\ge0\). The additive term protects small true values; the relative term controls deviation when true values are large.

### Rank error or quantile rank error

For quantile queries, the answer may not be close in numeric value yet still have an approximate rank. When querying quantile \(p\) on \(N\) elements, a rank guarantee \(\varepsilon N\) allows returning an element whose rank lies in the interval:

\[
[pN-\varepsilon N,\;pN+\varepsilon N]
\]

after clarifying rank and index rounding conventions.

This is a different type of guarantee from value error. If data has huge gaps between adjacent values, small rank error does not imply small numerical error.

## 5. Probabilistic error and confidence

A randomized summary can be accurate within an error interval with high probability, rather than on every run.

A common guarantee form is:

\[
\Pr\left[
|\widehat q-q|\le\varepsilon N
\right]\ge1-\delta.
\]

Where:

- \(\varepsilon\) controls accuracy.
- \(\delta\) is failure probability.
- \(1-\delta\) is the confidence level of the guarantee.

Reducing \(\varepsilon\) usually requires more memory or more computation. Reducing \(\delta\) usually requires more samples, more independent hash functions, or more statistical replicas.

### Error and probability are two separate parameters

Do not say "99% accuracy" without explaining:

- Is 99% the probability of meeting the guarantee or the fraction of true value?
- Is the maximum error additive, relative, or rank-based?
- Does the guarantee apply to a single query or simultaneously to all queries?
- What assumptions exist about input distribution or independence?

### Multiple queries

If each query has failure probability at most \(\delta'\), and there are \(r\) queries, applying the union bound bounds the probability that at least one query fails by at most \(r\delta'\), without needing independence assumptions.

To keep total failure probability at most \(\delta\), a simple choice is to set:

\[
\delta'=\frac{\delta}{r}.
\]

This can increase memory or per-query cost. If query count is unknown beforehand or very large, a simultaneous guarantee or a more suitable design is needed.

## 6. Trade-off between memory and accuracy

A smaller summary usually has to discard more detail. Reducing memory can increase error, increase update time, or slow down queries.

Let \(m\) be the summary memory amount, \(\varepsilon\) be the error level, and \(t_u\) be update cost. An algorithm can yield relationships of the form:

\[
m=m(\varepsilon,\delta),\qquad
t_u=t_u(\varepsilon,\delta).
\]

There is no single relationship applying to all problems. For example:

- Sampling typically needs sample count to increase when wanting lower error.
- Candidate counters need more slots when lowering the frequency threshold.
- Probabilistic sketches may need more counters or hash rows when reducing error and failure probability.

### Choosing parameters from service requirements

Suppose the application requires:

- Additive error at most \(\varepsilon N\).
- Failure probability at most \(\delta\).
- Memory not exceeding \(M\) bytes.
- Each element processed in time at most \(L\).

The design must find parameters satisfying all constraints simultaneously. If no configuration satisfies them, requirements, hardware, algorithm, or data partitioning must change.

Do not pick \(\varepsilon\) merely because it is a nice small number. Translate business requirements into acceptable error levels, then calculate corresponding memory and costs.

## 7. Example: Misra–Gries for frequent items

Finding *frequent items* is a classic example of a streaming summary.

Given a stream of \(N\) elements from a key universe \(U\). The true frequency of key \(x\) is:

\[
f_x=\left|\{i:x_i=x\}\right|.
\]

We want to find keys with frequency greater than a fractional threshold of \(N\), without storing the entire frequency table.

### Misra–Gries idea

Choose \(k\) counters. Each counter holds a key and a positive count value.

When element \(x\) arrives:

1. If \(x\) already has a counter, increment that counter.
2. If \(x\) does not and an empty slot remains, insert \(x\) with counter 1.
3. If \(x\) does not and all slots are occupied, decrement all \(k\) counters by 1, then remove counters equal to 0.

Pseudocode:

~~~text
MISRA-GRIES(stream, k):
    counters = empty map with capacity k

    for each item x in stream:
        if x is in counters:
            counters[x] = counters[x] + 1

        else if counters has fewer than k keys:
            counters[x] = 1

        else:
            for each key y in counters:
                counters[y] = counters[y] - 1
                if counters[y] == 0:
                    remove y

    return counters
~~~

The summary holds at most \(k\) keys and counters, regardless of how many elements are in the stream.

### Error guarantee

Each time the algorithm decrements all \(k\) counters can be viewed as deleting a group of \(k+1\) occurrences: one new occurrence of an unstored key and one unit from each currently stored key.

Let \(D\) be the number of full-decrement events. The deleted groups share no occurrences, so:

\[
D\le\frac{N}{k+1}.
\]

For every key \(x\), if its final counter is \(c_x\) (setting \(c_x=0\) if no longer held), we have:

\[
0\le f_x-c_x\le D\le\frac{N}{k+1}.
\]

Therefore:

- Counters never exceed true frequencies.
- The absolute error of each counter is at most \(N/(k+1)\).
- Every key with \(f_x>N/(k+1)\) must remain in the final candidate set.

The algorithm returns a candidate set, not necessarily determining exact frequencies of every key. If exact frequencies are needed for candidates, a second pass or supplementary data source can be used to recount; in a strict one-pass model, that verification pass is not assumed free.

### Update cost

If hash-table key lookup takes \(O(1)\) expected time, incrementing or inserting a counter costs \(O(1)\) expected time.

The case requiring decrementing all counters takes \(O(k)\). However, the number of full decrements is at most \(N/(k+1)\), so the total cost of decrements is:

\[
O(kD)=O\left(\frac{kN}{k+1}\right)=O(N).
\]

Hence, the full-decrement part has \(O(1)\) amortized cost per element. Combined with hash table operations, updates have \(O(1)\) expected amortized cost under the stated hashing assumptions.

The worst-case bound for an individual update remains \(O(k)\), because a decrement must iterate over existing counters.

### Memory

Each key needs about \(\lceil\log_2|U|\rceil\) bits if the key universe has \(|U|\) values and can be encoded directly. Each counter does not exceed \(N\), so it needs \(O(\log(N+1))\) bits.

Ignoring hash table overhead, total memory is:

\[
O\left(k(\log|U|+\log(N+1))\right)
\]

bits.

This is a clearer representation than merely saying "\(O(k)\) counters", since each counter entry contains both a key and a value.

### Choosing k from a threshold

To guarantee not missing keys with frequency greater than \(\phi N\), choose \(k\) such that:

\[
\frac{1}{k+1}\le\phi.
\]

Equivalently:

\[
k\ge\frac1\phi-1.
\]

For example, to retain every key with frequency greater than 5% of total stream, choose \(k\) large enough so \(1/(k+1)\le0.05\). This structure creates a much smaller candidate list than storing frequencies for the entire key universe.

## 8. Example: reservoir sampling

A system may need a sample of \(s\) elements representing the entire stream, without knowing the total number of elements beforehand.

*Reservoir sampling* maintains an array holding at most \(s\) elements.

### Algorithm

- For the first \(s\) elements, put all into the reservoir.
- When the \(t\)-th element (\(t>s\)) arrives, pick an integer \(j\) uniformly at random in \(\{1,\ldots,t\}\).
- If \(j\le s\), replace the \(j\)-th element in the reservoir with the new element.
- If \(j>s\), discard the new element.

Pseudocode:

~~~text
RESERVOIR-SAMPLE(stream, s):
    reservoir = empty array
    t = 0

    for each item x in stream:
        t = t + 1

        if t <= s:
            append x to reservoir
        else:
            j = uniform_integer(1, t)
            if j <= s:
                reservoir[j] = x

    return reservoir
~~~

### Uniform sample guarantee

After processing \(t\) elements, each of the \(t\) seen elements has probability \(s/t\) of being in the reservoir.

For an old element already in the reservoir at time \(t-1\), the probability it is not replaced when the new element arrives is:

\[
1-\frac1t.
\]

If its probability of being present beforehand was \(s/(t-1)\), its probability of remaining is:

\[
\frac{s}{t-1}\left(1-\frac1t\right)
=\frac{s}{t}.
\]

The new element is selected with probability \(s/t\), because \(s\) values of \(j\) trigger replacement. Thus, the invariant is maintained. The rule operates symmetrically on element labels; the algorithm produces a sample without replacement in which every \(s\)-element subset of the current prefix is equally likely.

### Cost

- Memory stores \(s\) elements, roughly \(O(s)\) items or \(O(s\log|U|)\) bits if each element is a fixed-length key over the universe.
- Each new element needs one random number generation and at most one replacement write.
- Assuming a random integer in the required range is generated in constant time in the word-RAM model, update cost is \(O(1)\) per element.
- Outputting the sample takes \(O(s)\) time.

If elements have variable length, memory must be accounted for by total bits of retained elements, not just element count.

### Limitations of sampling

A uniform sample is useful for estimating many statistics, yet the error of each statistic still depends on data distribution and sample count \(s\). Uniformity does not automatically guarantee every query has small error. Variance, confidence intervals, or concentration bounds must be analyzed separately for specific statistics.

## 9. Is the summary mergeable?

In distributed systems, data is often split across multiple partitions. Each partition builds a summary, then an aggregator must combine them.

A summary is **mergeable** if there is an operation combining two small states to obtain a state representing the union of data, with required guarantees preserved.

### Exact merge examples

For total element counts, each partition keeps one counter. Merge two states by addition:

\[
count(A\cup B)=count(A)+count(B)
\]

if \(A,B\) are two disjoint partitions.

For sum and count, keep the pair \((sum,count)\), then add components. Mean is computed after merging:

\[
mean=\frac{sum}{count}.
\]

Do not average local means if partition sizes differ without weighting.

### Merging approximate summaries

For sketches or candidate structures, the merge operation must be designed and proved. One cannot assume that concatenating two summary arrays yields the same guarantee as processing the entire stream once.

A merge operation might:

- Add corresponding counters.
- Union candidates and compress again.
- Combine samples weighted by partition sizes.
- Combine registers or buckets according to the sketch's specific rules.

### Merge cost

If each summary has \(k\) entries, merging can take \(O(k)\), \(O(k\log k)\), or another cost depending on structure. If there are \(r\) partitions, both total transmission cost and number of merges must be counted.

A balanced merge tree can reduce combination depth to \(O(\log r)\), yet total merge work must still be counted. If intermediate states are sent over the network, bytes transmitted are also a cost component.

## 10. Maintenance cost by deployment architecture

The same summary algorithm can have different costs depending on how it is deployed.

### Single thread

One processor receives each element and updates one state. The basic model usually focuses on:

- Update time.
- Peak memory.
- Query time.
- Initialization and output cost.

### Multiple threads on one machine

The stream can be split into parts maintaining local states. If every thread updates a shared structure, locks or atomic operations can cause contention.

If using local summaries, merge cost must be paid afterward. Increasing thread count does not automatically reduce time if synchronization and merging dominate.

### Multiple machines

Each machine processes one partition. Total cost consists of:

\[
T_{\mathrm{system}}
=
T_{\mathrm{local}}
+
T_{\mathrm{network}}
+
T_{\mathrm{merge}}
+
T_{\mathrm{query}}.
\]

Small summaries reduce transmitted data, yet if summary size grows as \(1/\varepsilon\) or \(1/\varepsilon^2\), accuracy choice directly impacts bandwidth.

### Stream rate bottleneck

Let \(\lambda\) be the arrival rate, measured in elements per second. If one processor can update \(\mu\) elements per second on average, a simple system needs:

\[
\mu>\lambda
\]

to avoid unbounded queue growth under steady conditions. If \(\mu\) is close to \(\lambda\), expensive update bursts can cause latency. Then a good amortized bound may not satisfy tail latency or real-time requirements.

## 11. Sliding windows and expiring elements

Some applications care only about recent data, such as the last 10 minutes or the most recent 1 million events. This is the *sliding window* model.

In *insertion-only* streams, state usually only needs updating when a new element arrives. In sliding windows, old data expires and must be removed from statistics.

### Why is expiration hard?

A summary may have compressed many old elements into one value. When a specific element expires, the algorithm no longer knows how much it contributed to the aggregated state.

For example, if keeping only the sum of the latest 1 million elements, when the first element leaves the window we need to know its value to subtract from the sum. Without storing that value or equivalent info, exact updates are impossible.

### Common handling approaches

- Partition time into buckets and keep per-bucket summaries.
- Maintain an auxiliary queue of elements or expiration metadata.
- Use summary structures specialized for sliding windows.
- Accept error at window boundaries to save memory and update cost.

### Additional costs to include

For sliding windows, analysis must count:

- Cost of inserting new elements.
- Cost of evicting or expiring elements.
- Cost of merging or splitting buckets.
- Memory of timing metadata.
- Error from rounding window boundaries.

Do not reuse bounds of insertion-only algorithms if the algorithm does not support deletion or expiration.

## 12. Memory in bits and key universe

Suppose a summary holds \(k\) entries. Each entry consists of a key and a counter.

If the key universe has \(|U|\) values, a key requires at least roughly:

\[
\lceil\log_2|U|\rceil
\]

bits in a fixed encoding. If a counter can reach \(N\), it needs:

\[
\lceil\log_2(N+1)\rceil
\]

bits.

Thus, the core data part requires:

\[
O\left(k(\log|U|+\log(N+1))\right)
\]

bits, excluding hash table auxiliary structures, memory alignment, and pointers.

### Unbounded or variable-size key universe

If keys are variable-length strings, key cost depends on the total character or byte length stored. Then \(O(k\log|U|)\) may not reflect actual capacity usage.

### Counter overflow

If counters have a fixed numeric type yet the stream can be longer than the representation limit, counters can overflow. Use wide enough types, saturating counters with proved error bounds, or an extensible representation.

Small memory must go hand in hand with arithmetic correctness. A summary algorithm with good theoretical bounds whose counters overflow in deployment will fail to uphold its guarantees.

## 13. How to evaluate a summary design

When comparing two structures, do not look only at byte count. Build a table containing these criteria:

| Criterion | Question |
|---|---|
| Update worst-case | How expensive can an individual element operation be? |
| Update amortized | How is total cost over \(N\) elements bounded? |
| Update expected | What randomization or hashing assumptions exist? |
| Query | How much time does answering one query take? |
| Space | How do bits grow with \(N,\varepsilon,\delta,|U|\)? |
| Error | Additive, relative, or rank error? |
| Confidence | What is the failure probability guarantee? |
| Merge | Is it mergeable and at what cost? |
| Window | Does it handle expiring elements? |
| Throughput | Does it keep up with arrival rate \(\lambda\)? |

A structure suited for offline analysis may not fit a system needing updates within a few microseconds. Conversely, a structure that updates very fast may answer queries slowly or have large error.

## 14. Example of memory budget and parameter selection

Suppose a system tracks frequent keys in a stream of at most \(N=10^9\) elements. The key universe has at most \(2^{32}\) values. The application wants to keep keys appearing in more than 1% of total elements.

Using Misra–Gries, we need:

\[
\frac{1}{k+1}\le0.01.
\]

It follows that:

\[
k+1\ge100,\qquad k\ge99.
\]

Choosing \(k=99\) suffices for the candidate guarantee: every key with frequency greater than 1% must appear in the candidate set.

Each key takes at most 32 bits. A counter up to \(10^9\) needs about 30 bits because \(2^{29}<10^9<2^{30}\). The core data part has an approximate bound of:

\[
99(32+30)=6138\text{ bits}.
\]

This figure excludes metadata, hash table structure, alignment, and implementation overhead. If keys are actually strings, capacity can be larger.

### What the system gets

- Candidate set of at most 99 keys.
- No key with frequency greater than 1% missed under the algorithm's guarantee.
- Candidate counters have additive error at most \(N/100\).
- Updates have constant expected amortized cost under suitable hash table assumptions.
- A single update may need to decrement all counters, taking \(O(k)\).

### What the system does not get

- Not a complete list of all keys.
- Counters are not exact frequencies.
- Keys near the 1% threshold may or may not appear in the candidate set.
- No sliding-window guarantee without adding an expiration mechanism.
- No constant worst-case latency guarantee per update.

This example shows results must be expressed with capabilities, limitations, and assumptions.

## 15. Optimizing maintenance cost

Several techniques can reduce cost, though usually accompanied by trade-offs.

### Batched updates

Instead of processing each element with a function call, gather a batch and update multiple consecutive elements. This can reduce call overhead, improve locality, and leverage vectorization.

However, update latency increases because of waiting for a full batch. Memory needs extra buffers, and the summary reflects arriving data only after the batch is processed.

### Periodic compression

Many small parts can be held and compressed in batches. One compression takes \(O(k)\) or more, yet if compressions are infrequent, total cost can be amortized well.

One must prove compression does not cause deviation beyond allowed limits and characterize compression latency.

### Choosing appropriate data structures

Hash tables are convenient for key lookups; fixed arrays can be faster when the key universe is small; heaps suit extremum queries yet have logarithmic update cost. No single structure is best for all queries.

### Separating fast path and slow path

Most elements can be updated in a constant number of operations. Rare expensive cases are handled on the slow path. This can improve average throughput, though tail latency and worst-case bounds must be measured separately.

### Measuring on representative data

Benchmarks should include:

- Streams with uniform and skewed distributions.
- Heavily repeated keys and nearly unique keys.
- Burst traffic spikes.
- Long stream sizes and cases near counter limits.
- Frequent queries and batched queries.

Measurements do not replace error proofs or complexity bounds, yet help uncover implementation overhead and practical bottlenecks.

## 16. Procedure for analyzing the cost of a summary

The following procedure can be used for any structure:

1. **Define the stream:** state element order, number of passes, and whether data expires.
2. **Define the query:** specify target quantity and query timing.
3. **Describe the state:** list stored keys, counters, samples, buckets, and metadata.
4. **Write the update operation:** specify actions for each element type.
5. **Compute update cost:** record worst-case, expected, or amortized bounds.
6. **Compute query cost:** determine how much of the state queries must read.
7. **Compute space in bits:** multiply entry count by bits per field and add overhead.
8. **State error guarantee:** pick additive, relative, rank, or another error type.
9. **State confidence:** record failure probability and scope of protected queries.
10. **Check mergeability:** check merge operations and transmission cost.
11. **Check window semantics:** specify how expiring elements are handled.
12. **Compare against real load:** check throughput, latency, and memory limits.

### Report template

"The algorithm makes one pass over a stream of \(N\) keys from universe \(U\). State holds at most \(k\) key/counter pairs, using \(O(k(\log|U|+\log N))\) bits excluding hash table overhead. Each update has worst-case \(O(k)\), yet total counter-decrement cost is \(O(N)\), so decrements have \(O(1)\) amortized cost per element. Every key with frequency greater than \(N/(k+1)\) is retained in the candidate set; counter error does not exceed \(N/(k+1)\)."

This template clarifies the model, costs, and guarantees instead of merely writing "memory \(O(k)\), fast updates".

## 17. Common mistakes

**Reporting memory only by item count.** Bits of keys, counters, and metadata must be counted.

**Equating amortized updates with worst-case updates.** Individual events can still be expensive even if total cost is linear.

**Ignoring query cost.** A summary may update fast yet queries must scan the whole state.

**Confusing additive error with relative error.** The two types have different meanings when true values are small or large.

**Claiming confidence without stating \(\delta\).** Failure probability must be quantified and tied to query types.

**Assuming all queries are jointly protected by one single bound.** Multiple queries may require adjusting total failure probability.

**Treating candidates as exact results.** Misra–Gries keeps potentially frequent candidates; its counters are estimates under the stated error bound.

**Merging summaries by concatenating data.** Merge operations must be defined and proved to preserve guarantees.

**Using insertion-only algorithms for sliding windows.** Expiring elements may need information the summary already discarded.

**Ignoring stream arrival rate.** Linear total bounds do not guarantee keeping up with load if throughput is below input rate.

**Evaluating time via benchmarks alone.** Benchmarks do not replace worst-case bounds, expected guarantees, or error proofs.

**Forgetting random generation and data transfer costs.** These operations can substantially affect deployed systems.

## 18. Self-check exercises

### Exercise 1 — State model

After processing \(t\) elements, what state does a streaming algorithm hold and how does it update?

**Answer:** It holds \(S_t\), and computes \(S_t=\operatorname{Update}(S_{t-1},x_t)\). Queries read state via \(\operatorname{Query}(S_t)\).

### Exercise 2 — Total cost

If each update costs \(O(1)\) and there are \(N\) elements, what is total update cost?

**Answer:** \(O(N)\), if the bound applies to every update in the chosen model.

### Exercise 3 — Amortized updates

An individual update takes \(O(k)\), yet total cost of \(N\) updates is \(O(N)\). What is the amortized cost per element?

**Answer:** \(O(1)\). This does not mean every single update takes \(O(1)\).

### Exercise 4 — Additive error

With \(N=500\,000\) and \(\varepsilon=0.02\), what is the additive error \(\varepsilon N\)?

**Answer:** \(10\,000\).

### Exercise 5 — Relative error

If true value \(q=0\), is the relative error guarantee \(|\widehat q-q|\le\varepsilon|q|\) useful?

**Answer:** No; the right-hand side is 0 so only an exact result is accepted. An additive or combined guarantee is needed to handle small values.

### Exercise 6 — Misra–Gries

With \(k=9\) counters, every key with frequency greater than what fraction is guaranteed to remain in the candidate set?

**Answer:** Greater than \(1/(k+1)=1/10=10\%\) of total elements.

### Exercise 7 — Misra–Gries and cost

Why can an update have worst-case \(O(k)\) yet counter decrements have \(O(1)\) amortized cost?

**Answer:** One decrement scans at most \(k\) counters, yet the number of decrements is at most \(N/(k+1)\), so total decrement cost is \(O(N)\).

### Exercise 8 — Reservoir sampling

After processing \(t\) elements, what is the probability any given element lies in a reservoir of size \(s\)?

**Answer:** \(s/t\), by the invariant of reservoir sampling.

### Exercise 9 — Merging states

Can any two summary arrays be concatenated to form a summary of the union of two streams?

**Answer:** No. A defined merge operation proved to preserve the structure's guarantees is required.

### Exercise 10 — Sliding windows

Why might a summary storing only a sum be insufficient to handle expiring elements?

**Answer:** When an old element leaves the window, the algorithm needs to know that element's contribution value to subtract it. The compressed sum lacks this information.

## 19. Lesson completion criteria

You have mastered the cost of maintaining data summaries when you can:

- Model a data stream and state after each update.
- Separate update, query, memory, merge, and output costs.
- Distinguish worst-case, expected, and amortized update bounds.
- Compute memory in bits for keys, counters, and metadata.
- Properly express additive, relative, and rank errors.
- Separately state accuracy parameter \(\varepsilon\) and failure probability \(\delta\).
- Explain the candidate and error guarantees of Misra–Gries.
- Analyze the amortized cost of counter-decrement operations.
- Explain the probabilistic invariant of reservoir sampling.
- Evaluate merge and state-transfer costs in distributed systems.
- Identify additional costs when data expires in sliding windows.
- Compare theoretical complexity against system throughput and latency.

A good summary must simultaneously meet memory budgets, update speed, and answer quality. When analyzing, clearly state the retained state, cost of each operation, guaranteed error, and failure probability. Only then should you evaluate whether the structure can keep up with stream speed and serve queries in the deployment environment.
