# Data streams, number of passes, and state memory limits

In many systems, data arrives continuously and the total volume of data can be far larger than RAM. A service may receive millions of events per minute; system logs keep growing while a program is analyzing them; sensor devices emit data that cannot pause to wait for processing. If the entire input were stored before computing, the algorithm could use too much memory, create high latency, or fail to run.

The **streaming algorithm** model assumes input is processed in order of appearance. The algorithm is typically allowed only one pass or a limited number of passes, and must maintain a small state in memory. The objective is to answer questions about the entire stream using a compressed state, rather than retaining every element.

Three resources that must be analyzed separately are **number of passes**, **state memory**, and **update time**. A one-pass algorithm does not necessarily use little memory; a low-memory algorithm may require multiple passes; and a small state can still make each update cost significant CPU. This lesson builds the streaming model, distinguishes update types, analyzes memory limits via lower bounds, and then presents sampling and sketching techniques for processing large streams.

## 1. The data stream model

A data stream is a sequence of elements:

\[
\sigma=(x_1,x_2,\ldots,x_n),
\]

where \(n\) may be very large or unknown before the stream ends. Each element \(x_t\) is supplied at time \(t\). The algorithm processes it and moves to the next element.

The internal state after processing \(t\) elements is denoted:

\[
s_t=U(s_{t-1},x_t),
\]

where \(U\) is the state update operation. The final result is computed from the state:

\[
\widehat{q}=Q(s_n),
\]

where \(q\) is the quantity to answer and \(\widehat q\) may be an exact value or an estimate.

In the standard streaming model:

- The algorithm does not store the entire stream.
- Each element is processed upon arrival.
- State is bounded by a memory budget \(S\).
- The algorithm may only read the stream once or a fixed number of passes.
- Output may be required at the end of the stream or after each update.

It is important to determine precisely which part of the data can still be re-read. A file can be rewound to run multiple passes; a live network stream may not be replayable unless stored elsewhere.

## 2. Streaming and online algorithms

The two concepts are related:

**Online algorithms** focus on decisions that must be made as data arrives. Decision quality is typically compared against an offline strategy knowing the future via the competitive ratio.

**Streaming algorithms** focus on computing over large data with small memory and a limited number of read passes. The emphasis is usually on memory, pass count, update time, and result error.

A system can be both online and streaming. For example, a controller receives events over time and must decide immediately, while keeping only a small sketch for statistics. However, not every streaming algorithm makes irrevocable decisions; an algorithm may merely update statistics and answer queries after the stream ends.

## 3. Resources to measure

When analyzing streaming algorithms, one should not write only a single time bound \(O(n)\). At least the following quantities must be separated:

| Resource | Common notation | Question |
|---|---|---|
| Number of elements | \(n\) | How long is the stream? |
| Value domain size | \(U\) | How many keys or values can appear? |
| Number of passes | \(p\) | How many times is the stream scanned? |
| State memory | \(S\) bits | How much information does the algorithm retain? |
| Update time | \(t_u\) | How much time does each element take? |
| Query time | \(t_q\) | How long does answering a query take? |
| Error | \(\varepsilon\) | By how much at most does the approximate result deviate? |
| Failure probability | \(\delta\) | With what probability does the guarantee hold? |

An algorithm using \(O(k)\) counters is not enough to conclude memory is \(O(k)\) bits. Each counter may need \(O(\log n)\) bits and each key may need \(O(\log U)\) bits.

## 4. Memory must be counted in bits

Suppose the stream consists of keys belonging to the domain:

\[
\mathcal U=\{0,1,\ldots,U-1\}.
\]

To store an arbitrary key, at least:

\[
\lceil\log_2 U\rceil
\]

bits are needed.

If the algorithm retains \(k\) keys and a counter for each key, each counter can reach up to \(n\), thus needing \(O(\log(n+1))\) bits. General memory is:

\[
O\left(k(\log U+\log(n+1))\right)
\]

bits, excluding pointers, metadata, buffers, and auxiliary data structures.

In algorithm analysis, we sometimes use the word-RAM model with a machine word of \(w=\Theta(\log n+\log U)\) bits. Then one can say the algorithm uses \(O(k)\) machine words. It must be clearly stated whether counting bits or machine words to avoid underestimating memory.

### 4.1. Memory depending on stream length

If \(n\) is unknown in advance, an element counter still needs to grow in bits as the stream gets longer. A counter cannot represent arbitrary numbers with a fixed number of bits.

In practice, systems often:

- Use 64-bit counters and define operational limits.
- Use arbitrary-precision integers if absolute exactness is needed.
- Saturate counters when only needing to know whether a threshold was exceeded.
- Normalize or split time windows to bound scale.

The representation choice is part of the resource model.

## 5. One pass and multiple passes

### 5.1. One-pass algorithms

A one-pass algorithm inspects each element once in stream order. After processing \(x_t\), it cannot go back to previous elements.

Advantages:

- Suits live streams.
- Low latency.
- No need to store a copy of the entire input.
- Total time is usually proportional to \(n\) times update cost.

Limitations:

- Must decide immediately which information to keep.
- Certain exact questions require large memory.
- Cannot revise state based on old data already discarded.

### 5.2. Multi-pass algorithms

A \(p\)-pass algorithm is allowed to rescan the entire stream \(p\) times. If each pass processes \(n\) elements and updating takes \(t_u\), read and processing time typically takes the form:

\[
T=O(pn\,t_u),
\]

besides initialization, query, and physical I/O costs.

Multiple passes can reduce memory because the algorithm is allowed to gather information in stages. For example, the first pass finds a candidate; a later pass verifies the candidate by exact counting.

However, multiple passes are feasible only if the data source can be replayed. If the stream arrives live and is not stored, the algorithm cannot request a replay on its own. Temporarily storing the stream to read multiple times also consumes external storage and I/O, which must be counted in the system.

### 5.3. Number of passes is an independent resource

An algorithm can:

- Use little memory yet need many passes.
- Use much memory to finish in one pass.
- Use intermediate memory and passes.

Therefore, the statement "the algorithm runs in linear time" does not describe the model sufficiently. Both pass count and state memory must be recorded.

## 6. Stream update models

The update model determines the type of information the algorithm receives.

### 6.1. Insertion-only

Each element is only added. The frequency of a key does not decrease:

\[
f_i^{(t)}\ge f_i^{(t-1)}.
\]

This model suits event logs, page visits, new orders, or word occurrences in documents.

### 6.2. Strict turnstile

Each update has the form \((i,\Delta)\), where \(\Delta\) can be positive or negative, yet current frequencies are always non-negative:

\[
f_i^{(t)}\ge0.
\]

For example, a record can be added and then deleted, provided existing counts remain non-negative.

### 6.3. General turnstile

Updates can also be negative and the intermediate frequency vector can contain negative values. This model is useful for differences, corrections, and certain algebraic problems on streams.

Guarantees of sketches in insertion-only do not automatically apply to strict turnstile or general turnstile. Update assumptions of each algorithm must be checked.

### 6.4. Sliding window streams

In the sliding window model, only a most recent portion of the stream remains relevant, such as the newest \(W\) events or events in the last 10 minutes.

As new elements arrive, old data can leave the window. This is a harder problem than insertion-only because state must reflect both additions and expirations.

## 7. Common query types

From frequency vector \(f=(f_1,\ldots,f_U)\), the system may need to answer:

- **Point query:** how many times does key \(i\) appear, i.e., \(f_i\)?
- **Heavy hitters:** which keys appear with high frequency?
- **Distinct count:** how many distinct keys appear?
- **Frequency moments:** quantities such as \(\sum_i f_i^p\).
- **Top-k:** the keys with the largest frequencies.
- **Membership:** did a key appear or not?
- **Quantile:** percentiles or median of values in the stream.

No single small state structure answers all queries exactly on all streams. The algorithm must exploit the structure of the question and accept approximation when needed.

## 8. Exact aggregation with small state

Some quantities can be computed exactly in one pass with small memory.

### 8.1. Sum and count

If each value \(x_i\) lies in a bounded integer domain, we maintain:

\[
count\leftarrow count+1,\qquad
sum\leftarrow sum+x_i.
\]

The state consists of only two numbers. If \(0\le x_i\le M\), the maximum sum is \(nM\), so the sum counter needs \(O(\log(nM+1))\) bits.

The mean is computed at the end:

\[
\overline{x}=\frac{sum}{count}.
\]

It is not necessary to store all elements to compute the sum and mean.

### 8.2. Minimum and maximum values

Maintain two values:

\[
min\leftarrow\min(min,x_t),\qquad
max\leftarrow\max(max,x_t).
\]

Each update takes \(O(1)\) time, and memory is the number of bits to store two values. This is an example showing that some queries can be answered exactly with very small state.

### 8.3. Why cannot the same be done for all statistics?

The mean can be summarized by sum and count. However, to know exactly how many times an arbitrary element appears, the algorithm may have to remember information about very many keys. The difference lies in the amount of information needed to answer the query, not just the number of operations.

## 9. Reservoir Sampling

Suppose the stream has unknown length in advance and we want to sample \(k\) elements uniformly, so that every \(k\)-element subset of the stream has an equal probability of being chosen.

Reservoir sampling maintains a reservoir of at most \(k\) elements.

~~~text
RESERVOIR-SAMPLE(stream, k):
    reservoir = empty array

    for t = 1, 2, ... as items arrive:
        if t <= k:
            append item to reservoir
        else:
            j = random integer from 1 to t
            if j <= k:
                reservoir[j] = item

    return reservoir
~~~

If the stream has fewer than \(k\) elements, the reservoir keeps all elements.

### 9.1. Why does every subset have the same probability?

We prove by induction that after processing \(t\ge k\) elements, each subset of \(k\) positions out of \(t\) positions has probability:

\[
\frac1{\binom tk}
\]

of being kept in the reservoir. The proposition holds at \(t=k\), because the reservoir contains the exact first \(k\) elements.

Assume the proposition holds after \(t\) elements and consider a target subset \(R\) of \(k\) positions out of \(t+1\) positions.

- If \(t+1\notin R\), the reservoir before the new step must equal \(R\), and then the algorithm must not choose to replace. The probability is:

\[
\frac1{\binom tk}\cdot\frac{t+1-k}{t+1}
=\frac1{\binom{t+1}k}.
\]

- If \(t+1\in R\), before the new step the reservoir must contain \(k-1\) old positions belonging to \(R\) plus one position \(y\) not in \(R\). There are \(t+1-k\) choices for \(y\). Each prior reservoir set has probability \(1/\binom tk\), and the probability of picking \(y\)'s exact slot to replace with the new element is \(1/(t+1)\). The total probability is:

\[
\frac{t+1-k}{\binom tk(t+1)}
=\frac1{\binom{t+1}k}.
\]

Both cases yield the same probability \(1/\binom{t+1}k\). Induction is complete, so every \(k\)-element subset has equal probability.

### 9.2. Cost

The algorithm stores \(k\) elements:

\[
S=O(k\log U)
\]

bits if each element is a key from domain \(U\), excluding metadata and the random number generator.

Each element requires an expected constant number of operations and one random number generation. This is a one-pass algorithm, suitable when wanting a representative sample from a stream of unknown length.

### 9.3. Limitations

A uniform sample does not guarantee containing every rare element or every important event. If the goal is detecting rare anomalies, weighted sampling, stratified sampling, or a specialized algorithm may be needed.

## 10. Heavy hitters and the Misra–Gries algorithm

A heavy hitter is a key appearing with high frequency relative to the total number of elements. For example, a service wants to find IP addresses generating a large share of traffic.

The Misra–Gries algorithm uses \(k\) counters to find high-frequency keys without storing a count table for the entire domain.

~~~text
MISRA-GRIES(stream, k):
    counters = empty map with at most k keys

    for item x in stream:
        if x is in counters:
            counters[x] += 1
        else if counters has fewer than k keys:
            counters[x] = 1
        else:
            for each key y in counters:
                counters[y] -= 1
                if counters[y] == 0:
                    delete counters[y]

    return counters
~~~

When there are already \(k\) distinct keys and a new key appears, the algorithm decrements all counters by one. One can picture this step as eliminating a group of \(k+1\) distinct elements: the new key and the \(k\) currently tracked keys.

### 10.1. Guarantees

Let \(f_x\) be the true frequency of key \(x\) and \(\widehat f_x\) be the final counter if \(x\) remains in the table. For the Misra–Gries algorithm:

\[
0\le f_x-\widehat f_x\le\frac{n}{k+1}
\]

for retained keys; keys not retained also have frequency not exceeding \(n/(k+1)\).

Therefore, every key with:

\[
f_x>\frac{n}{k+1}
\]

is guaranteed to be retained in the final table.

### 10.2. Complexity

The algorithm keeps at most \(k\) keys and \(k\) counters. Memory in bits is:

\[
O(k(\log U+\log(n+1))).
\]

With a naive implementation, when the table is full and a new key is encountered, decrementing all counters takes \(O(k)\). Suitable data structures can be used to optimize updates, yet time bounds must be analyzed according to the specific implementation.

### 10.3. When is a second pass needed?

Misra–Gries produces a candidate list. If exact frequencies of each candidate are needed, an extra pass can be run to recount the keys in the list.

If the stream can only be read once, the algorithm returns only estimates or error bounds. If the source can be replayed, two passes allow combining small memory with exact counting results for the candidate set.

## 11. Count-Min Sketch

Count-Min Sketch is a probabilistic structure for estimating the frequency of a key in an insertion-only stream.

With \(0<\varepsilon<1\) as the additive error factor relative to total frequency and \(0<\delta<1\) as the failure probability, we choose:

- Width \(w=\lceil e/\varepsilon\rceil\).
- Depth \(d=\lceil\ln(1/\delta)\rceil\).
- \(d\) independent hash functions or a hash family satisfying analysis assumptions.
- A \(d\times w\) table of counters, initially 0.

### 11.1. Update

When key \(x\) appears:

~~~text
UPDATE(x):
    for row r = 1 to d:
        j = hash[r](x)
        table[r][j] += 1
~~~

### 11.2. Query

Estimate the frequency of key \(x\) by the minimum value across rows:

\[
\widehat f_x=
\min_{r=1,\ldots,d}
table[r][h_r(x)].
\]

Hash collisions can make counters larger than the true frequency, but never smaller in the insertion-only model. Thus, the estimate tends to err upward.

### 11.3. Error guarantee

With probability at least \(1-\delta\), a fixed query satisfies:

\[
f_x\le\widehat f_x
\le f_x+\varepsilon\|f\|_1,
\]

where:

\[
\|f\|_1=\sum_i f_i=n
\]

for streams with unit increment updates only.

Thus, the additive error is bounded by \(\varepsilon n\) with probability at least \(1-\delta\).

### 11.4. Memory and time

The table has \(wd\) counters:

\[
O\left(\frac1\varepsilon\log\frac1\delta\right)
\]

counter cells. Each counter needs \(O(\log(n+1))\) bits if the maximum frequency is \(n\). Thus memory in bits is:

\[
O\left(
\frac1\varepsilon
\cdot\log\frac1\delta
\right)\cdot O(\log(n+1))
\]

or equivalently:

\[
O\left(
\frac1\varepsilon
\cdot\log\frac1\delta
\cdot\log(n+1)
\right).
\]

Each update and query requires \(O(d)=O(\log(1/\delta))\) hashes and counter accesses.

### 11.5. Limitations

- The basic guarantee applies to non-negative updates.
- Estimates can exceed the true frequency due to collisions.
- The probability guarantee is for one fixed query; if many queries are executed, \(\delta\) must be adjusted or a union bound used.
- The sketch does not store a list of all keys. To find heavy hitters, a separate candidate-generation mechanism or combination with another structure is needed.

## 12. Estimating the number of distinct elements

The distinct count is:

\[
F_0=|\{x:f_x>0\}|.
\]

If the key domain has \(U\) elements, a simple exact method is using a \(U\)-bit bitmap and setting a bit when a key appears. Memory is \(O(U)\) bits, regardless of how many elements actually appear.

For large domains, bitmaps can be too memory-expensive. Probabilistic algorithms like Flajolet–Martin and HyperLogLog use a small number of registers to estimate cardinality from hash bit patterns.

The intuition is that a random hash value has a small probability of having many consecutive leading 0 bits. When observing many elements, the maximum number of consecutive leading 0 bits provides information about the number of distinct elements. HyperLogLog divides the hash domain into many buckets and combines estimates to reduce variance.

With \(m\) registers, the relative standard error of HyperLogLog in the ideal model is approximately:

\[
\frac{1.04}{\sqrt m}.
\]

Each register only needs to store the count of consecutive leading 0 bits of a hash value, so bits per register grow as \(O(\log\log U)\) if the hash domain has \(O(\log U)\) bits. Total memory is \(O(m\log\log U)\) bits. Therefore, to halve the relative error roughly, the number of registers needs to increase roughly fourfold. This is a typical memory-accuracy trade-off in streaming.

A distinct count estimate is not an exact absolute result. Relative error, confidence level, hash domain size, and hash collision handling must be clearly stated.

## 13. Memory lower bound: why does exact distinct counting require large state?

Consider a key domain of \(U\) elements. We want to compute the exact number of distinct keys after one read pass.

There are \(2^U\) different subsets of the domain. Suppose two different subsets \(S\) and \(T\) lead to the same memory state after the algorithm reads an encoding of their streams.

If \(|S|\ne|T|\), the algorithm must return two different answers right at the end of the prefix, contradicting the states being identical.

If \(|S|=|T|\) yet \(S\ne T\), choose a suffix consisting of elements in \(S\setminus T\). When appending this same suffix:

- For prefix \(S\), the suffix elements have already appeared, so the distinct count is unchanged.
- For prefix \(T\), the suffix elements are all new to \(T\), so the distinct count increases.

The two complete streams must have different answers. Yet if the states after the two prefixes are identical, a deterministic algorithm will process the same suffix into the same final state, leading to a contradiction.

Therefore, each subset must correspond to a different state. The algorithm needs at least:

\[
\log_2(2^U)=U
\]

bits of state in the worst case.

This is a lower bound for one-pass deterministic algorithms computing exact distinct count over a general domain. It explains why reducing memory significantly usually requires accepting approximation, restricting the input domain, or adding assumptions.

## 14. Number of passes and memory: trade-off

Number of passes and memory often have a trade-off relationship. One pass forces the algorithm to summarize what it has seen in the current state. Multiple passes allow returning to the data to compute additional information, verify candidates, or split the problem into stages.

Example of finding the majority element (appearing more than half the time):

1. First pass uses the Boyer–Moore algorithm to find a majority candidate using one key and one counter.
2. Second pass recounts the candidate to confirm it actually appears more than \(n/2\) times.

If there is only one pass, the algorithm can return a candidate yet cannot confirm a candidate exists in every stream without additional assumptions. A second pass enables verification without storing the entire stream.

### 14.1. Increasing passes does not always reduce memory

Some problems may still need large state even when re-reading is allowed. More passes also increase I/O and latency. The trade-off depends on the query, access pattern, domain size, and error requirements.

### 14.2. Storing the stream for replay

If a stream cannot be replayed, the system can write it to disk or object storage. Then, a multi-pass algorithm effectively shifts cost from RAM to external storage:

- Writing input data.
- Re-reading multiple times.
- Managing consistency and retention period.
- Counting I/O, encoding, and compression costs.

An algorithm should not be called multi-pass feasible in a live setting without specifying a replay mechanism.

## 15. Sliding windows and expiring data

In a sliding window of size \(W\), only the newest \(W\) elements are counted. A simple exact method is keeping a queue of \(W\) elements, adding new elements and removing the oldest element.

Memory:

\[
O(W\log U)
\]

bits for the keys, plus metadata. This method is exact yet can be too expensive when \(W\) is very large.

### 15.1. Time-based windows

A window can be defined by time, such as the last 15 minutes, rather than exactly \(W\) elements. That requires timestamps and a policy for handling late or out-of-order events.

Systems often divide time into buckets. Each bucket stores a summary and is evicted when outside the window. Bucket size affects error at window boundaries.

### 15.2. Exponential Histograms

An Exponential Histogram is a technique for approximating the number of 1s in a sliding window. The algorithm groups elements into buckets whose sizes grow as powers of two and keeps few buckets at each level. With window length \(W\) and relative error \(\varepsilon\), the standard variant uses \(O((1/\varepsilon)\log^2 W)\) bits.

When a new element arrives, create a bucket of size 1; if a level has too many buckets, merge older buckets. Buckets completely outside the window are dropped. A bucket straddling the window boundary is handled with an estimation rule to control error.

This technique uses polylogarithmic memory in window size and required accuracy, instead of storing every element. It illustrates how to replace a large exact state with a summary having controlled error.

## 16. Error and probability in streaming algorithms

An approximation algorithm needs to describe the error type clearly:

- **Additive error:** \(|\widehat q-q|\le\varepsilon\).
- **Relative error:** \(|\widehat q-q|\le\varepsilon |q|\).
- **One-sided guarantee:** \(\widehat q\ge q\) or \(\widehat q\le q\).
- **High-probability guarantee:** the inequality holds with probability at least \(1-\delta\).

For example, Count-Min Sketch has a one-sided guarantee for non-negative frequencies:

\[
f_i\le\widehat f_i\le f_i+\varepsilon n
\]

with probability at least \(1-\delta\) for a fixed query.

One should not write "error \(\varepsilon\)" without stating whether it is additive or relative, which queries it applies to, and with what probability.

### 16.1. Multiple queries

If a sketch is used to answer \(q\) queries and each query has failure probability at most \(\delta\), the probability that at least one query fails can be bounded by a union bound:

\[
\Pr[\text{error occurs}]\le q\delta.
\]

To keep total failure probability at most \(\Delta\), per-query failure probability can be set at:

\[
\delta\le\frac{\Delta}{q}.
\]

This can increase the depth or memory of the sketch.

### 16.2. Random error vs. data-model error

An algorithm can err due to hash function randomness or because the data model does not fit. Increasing the number of runs does not fix wrong assumptions, such as using an insertion-only sketch for a stream with negative updates.

## 17. Update time and stream rate

If a stream arrives at rate \(R\) elements per second and each update requires \(t_u\) CPU seconds, a sequential processing core can only keep up stably when:

\[
R\,t_u<1
\]

under a single-core model ignoring other overheads.

If \(R\,t_u\ge1\), queues tend to grow. The system needs to optimize updates, partition the stream, use multiple cores, or reduce work per element.

### 17.1. Constant-time update does not mean always fast

An algorithm with \(O(1)\) update can still:

- Perform many expensive hashes.
- Cause cache misses.
- Allocate memory.
- Contend on locks between threads.
- Flush state to devices.

Asymptotic complexity should be supplemented with actual operation counts, state size, and throughput measurements.

### 17.2. Stream partitioning and state merging

To increase throughput, a system can split the stream into multiple partitions, with each worker maintaining a separate state and then merging.

This works only if the state has a suitable merge operation. Sums and counts can be added directly; some sketches can be merged when using the same configuration and hash functions; states of order-dependent online algorithms may not merge simply.

When partitioning streams, one must determine:

- Is event order preserved?
- Do updates overlap across partitions?
- Can states be merged while preserving error guarantees?
- Does total memory grow with worker count?
- Is synchronization needed to avoid double counting?

## 18. Data ordering, late events, and watermarks

A stream may arrive in an order different from event time. For example, an event occurred at 10:00 yet only arrives at the system at 10:05 due to network delay.

We must distinguish:

- **Event time:** when the event actually occurred.
- **Processing time:** when the system receives and processes the event.

An event-time window needs to handle late events. A watermark is a signal estimating that the system has received nearly all events before a time mark.

If the algorithm drops state too early, late events can make window results wrong. If it waits too long, memory and latency increase. This is an operational trade-off supplementing pass count and algorithmic memory.

## 19. Designing summary states

A good streaming state needs to answer the expected query types within a bounded memory budget.

Design procedure:

1. Identify queries to answer: sum, frequency, distinct, heavy hitters, or quantiles.
2. Identify update model: insertion-only, strict turnstile, general turnstile, or sliding window.
3. Identify allowed number of read passes.
4. Identify key domain and maximum or unknown stream length.
5. Choose exact or approximate results.
6. If approximate, define error and failure probability.
7. Calculate bit counts for keys, counters, timestamps, and metadata.
8. Analyze update and query times.
9. Check mergeability if processing in parallel.
10. Specify how resets, late events, and data source failures are handled.

One should not pick a sketch just because its name is popular. Each structure has its own assumptions and supported query types.

## 20. Comparing techniques

| Technique | Passes | Main memory | Result |
|---|---:|---|---|
| Sum, count, min/max | 1 | A few accumulators | Exact |
| Reservoir sampling | 1 | \(O(k)\) elements | Uniform sample |
| Misra–Gries | 1 | \(k\) keys and counters | Heavy-hitter candidates, bounded error |
| Count-Min Sketch | 1 | \(d\times w\) table of counters | One-sided approximate frequency |
| HyperLogLog | 1 | \(m\) registers | Approximate distinct count |
| Bitmap | 1 | \(U\) bits | Exact distinct count |
| Boyer–Moore + verify | 2 | One key and counter | Exact majority if replayable |
| Window queue | 1 | \(W\) elements | Exact window |

Memory bounds must be converted to bits based on key size, counters, and practical configuration.

## 21. Example: per-key access statistics

A service receives events:

~~~text
(user_id, event_type, timestamp)
~~~

The goal is to find user_ids generating at least 1% of total events within one hour.

A straightforward approach is storing counters for every user that has appeared. If there are tens of millions of users, an exact table can exceed the RAM budget.

Streaming design:

1. Choose a one-hour window model.
2. Use Misra–Gries or an appropriate heavy-hitter structure to retain candidates.
3. If exact candidate counts are needed, use an additional pass or a re-queryable data store.
4. If fast frequency queries for known keys are needed, combine with Count-Min Sketch.
5. Record timestamps or buckets to expire old data.
6. Compute memory based on number of candidate keys, counters, and buckets.
7. Measure update throughput at peak event rate.

If the source cannot be replayed, the design must accept estimates or store a copy of data outside RAM. One cannot simultaneously demand exact answers for all queries over a large domain and assume constant state memory without additional conditions.

## 22. Overflow and state lifetime

A counter in a long stream can exceed integer type limits. One must determine:

- Maximum number of elements in a session.
- Maximum total weight if updates are weighted.
- Whether counters can be negative.
- Whether counters reset by window or by day.
- Whether overflow detection is needed or saturation is allowed.

If saturating counters are used, results are no longer exact frequencies. If signed integers are used, negative updates can push values below 0 in a model disallowing that. Data types must match the update model.

## 23. Measuring and testing streaming algorithms

Benchmarks should reflect stream speed and structure:

- Measure throughput in elements/second and bytes/second.
- Measure actual memory, not just theoretical state cells.
- Measure p50, p95, and p99 update times.
- Test small and large key domains.
- Test uniform, heavily skewed, and heavy-hitter distributions.
- Test streams much longer than RAM size.
- Test duplicate events, negative updates, and late events if permitted by the model.
- Measure empirical error and compare against theoretical guarantees.
- Measure state-merging cost when running multiple workers.

For randomized algorithms, record the seed or seed-generation method, number of runs, and error distribution. A single lucky run does not prove a probabilistic guarantee.

## 24. Common mistakes

- **Counting only variable counts without counting bits.** Keys and counters have lengths depending on \(U\) and \(n\).
- **Calling a one-pass algorithm low-memory.** One pass does not by itself bound state size.
- **Assuming streams can be replayed.** Live sources may not support a second pass.
- **Using insertion-only algorithms for negative updates.** Guarantees can become invalid.
- **Confusing streaming with online decision.** An algorithm summarizing a stream does not necessarily make irrevocable decisions.
- **Omitting error and failure probability.** Approximate results must clearly state error type and confidence level.
- **Using Count-Min to answer every query.** This sketch estimates point frequency in the right model; it does not automatically generate a list of all keys.
- **Assuming Misra–Gries returns exact frequencies.** Counters are lower bounds with error; a verification pass may be needed.
- **Ignoring update cost.** Decrementing \(k\) counters once can take \(O(k)\).
- **Using uniform sampling to detect all rare events.** Random samples can miss rare events.
- **Not handling expired data in sliding windows.** State may retain events that have already left the window.
- **Excluding metadata and buffers.** Actual memory is larger than the theoretical counter table.
- **Merging incompatible sketches.** Configurations and hash functions need to match.
- **Not checking overflow.** Long streams can overflow counters.
- **Measuring throughput while ignoring latency.** Interactive systems also need bounded latency per update.

## 25. Procedure for analyzing a data-stream algorithm

When encountering a streaming problem, answer in order:

1. What kinds of elements compose the stream and how large is the value domain?
2. Is total length \(n\) known or unknown in advance?
3. Can the source be replayed, and how many passes are allowed?
4. Are updates increment-only or can they decrement and delete?
5. What query needs to be answered?
6. Must the result be exact or can it be approximate?
7. If approximate, what are the additive/relative error and failure probability?
8. How many bits does state need for keys, counters, timestamps, and metadata?
9. What are the update and query times?
10. Can the stream be partitioned and states merged?
11. Are there sliding windows, late events, or reset requirements?
12. Do benchmarks cover realistic distributions and stream rates?

## 26. Self-check exercises

**Question 1.** How do streaming algorithms differ from algorithms processing the entire input in RAM?

**Answer:** Streaming processes elements in arrival order, keeps a small state, and is typically limited in number of read passes.

**Question 2.** How many bits are needed to store a key from domain \(U\)?

**Answer:** \(\lceil\log_2 U\rceil\) bits.

**Question 3.** What is a \(p\)-pass algorithm allowed to do?

**Answer:** Rescan the entire stream up to \(p\) passes, if the data source supports replay.

**Question 4.** What does reservoir sampling guarantee?

**Answer:** After processing \(n\) elements, every \(k\)-element subset has an equal probability of being kept in the reservoir.

**Question 5.** Misra–Gries with \(k\) counters guarantees retaining keys with frequency above what threshold?

**Answer:** \(n/(k+1)\).

**Question 6.** Does Count-Min Sketch tend to overestimate or underestimate frequencies in insertion-only?

**Answer:** Overestimate or equal, because collisions increase counters.

**Question 7.** Why can exact distinct counting require \(\Omega(U)\) bits?

**Answer:** There are \(2^U\) subsets of the key domain to distinguish; state must be large enough to distinguish prefixes that can lead to different outcomes.

**Question 8.** Why might a one-pass algorithm finding a majority candidate need a second pass?

**Answer:** The first pass finds a candidate, while the second pass recounts to verify the candidate truly appears more than \(n/2\) times.

**Question 9.** How does a sliding window differ from insertion-only?

**Answer:** Old elements can expire and must be removed from statistics, not just additive updates.

**Question 10.** Why must both number of passes and memory be reported?

**Answer:** They are two independent resources; a low-memory algorithm may need many passes, while a one-pass algorithm can still hold a large state.

---

Data-stream algorithms process input in arrival order and replace the entire history with a bounded state. Proper analysis must separate number of passes, bits of state, update time, query time, and error. Aggregations such as sum, min, and max can be exact with small memory; questions such as frequency, heavy hitters, and distinct count typically require sketches, sampling, or multiple passes. The lower bound for exact distinct count shows one cannot always compress all information into constant memory. When designing, specify the update model, replayability, time windows, and error levels, then measure throughput, latency, and actual memory.
