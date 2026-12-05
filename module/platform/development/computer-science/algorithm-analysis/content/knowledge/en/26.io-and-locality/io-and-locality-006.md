# Multi-way merging to utilize internal memory

## Learning Objectives

After this lesson, you can:

- Explain the problem of merging multiple sorted data streams.
- Describe how to use separate read buffers for each stream and a write buffer for output.
- Design a k-way merge algorithm using a min-heap or a tournament tree.
- Prove correctness based on the unconsumed head element of each stream.
- Compute the limit on how many streams can be merged simultaneously from RAM capacity \(M\) and block size \(B\).
- Analyze the number of comparisons, block reads, and block writes.
- Choose an appropriate fan-in when the number of runs exceeds buffer capacity in RAM.
- Combine buffering, prefetching, and asynchronous I/O to overlap data transfer with computation.
- Handle empty streams, streams finishing early, duplicate keys, and stable sorting requirements.
- Apply multi-way merging in external merge sort, log merging, and database data processing.

## 1. The Multi-Way Merging Problem

Suppose there are \(k\) data streams:

\[
S_1,S_2,\ldots,S_k.
\]

Each stream is already sorted in ascending order by the same key. The goal is to produce a single output stream that is also sorted and contains every input element exactly once.

For example, three event streams ordered by time:

~~~text
S1: 02, 08, 15, 22
S2: 01, 07, 13, 21
S3: 04, 09, 12, 30
~~~

Merged result:

~~~text
01, 02, 04, 07, 08, 09, 12, 13, 15, 21, 22, 30
~~~

This problem arises when:

- Merging sorted runs in external merge sort.
- Consolidating multiple log files by timestamp.
- Combining sorted results from multiple database partitions.
- Merging event streams from multiple machines or partitions.
- Combining data segments processed independently beforehand.

The critical precondition is that each input stream is already sorted by the same comparison rule. If a stream is unsorted, the merge algorithm cannot by itself guarantee a globally ordered output.

## 2. Why Not Load All Data into RAM?

Let \(n_i\) be the number of elements in stream \(S_i\), and:

\[
N=\sum_{i=1}^{k}n_i
\]

be the total number of elements.

If \(N\) exceeds RAM capacity, loading all \(N\) elements into memory and merging is infeasible.

Instead, the algorithm retains only the currently needed slice of data:

- One read buffer per stream.
- One unconsumed head element per stream for comparison.
- A small data structure managing the head elements.
- One write buffer for the output stream.

When an input buffer runs out of data, the algorithm reads the next block from the corresponding stream. When the output buffer is full, the algorithm writes that block down to the next storage tier.

This approach keeps RAM usage under control, even when total data is many times larger than RAM.

## 3. Memory Model and Buffer Allocation

Using the external-memory model:

- \(M\): RAM capacity dedicated to the algorithm, measured in elements or data units.
- \(B\): number of elements in one I/O block.
- \(k\): number of streams merged simultaneously.

If each stream has one input buffer holding \(B\) elements, and the output has one buffer holding \(B\) elements, the minimum buffer capacity is:

\[
kB+B=(k+1)B.
\]

Ignoring small metadata, the required condition is:

\[
\boxed{(k+1)B\leq M.}
\]

It follows that:

\[
\boxed{k\leq\left\lfloor\frac MB\right\rfloor-1.}
\]

In practice, additional memory must be reserved for the heap, pointers, file state, decoders, and management structures. Therefore, fan-in is usually chosen below the theoretical limit.

If each buffer holds \(q\) blocks instead of one block, the condition becomes:

\[
kqB+q_oB+M_{\text{meta}}\leq M,
\]

where:

- \(q\) is the number of blocks allocated per input buffer.
- \(q_o\) is the number of blocks allocated for the output buffer.
- \(M_{\text{meta}}\) is memory reserved for the heap and metadata.

Increasing buffer size can reduce small I/O calls and make transfers more contiguous, but also reduces how many streams can be merged simultaneously.

## 4. Structure of a k-Way Merge

The algorithm needs to know the current smallest element across the streams.

A direct approach is keeping a pointer to the unconsumed head element of each buffer. However, scanning all \(k\) streams on every emitted element to find the minimum incurs CPU cost:

\[
O(Nk).
\]

When \(k\) is large, this approach performs many comparisons.

We can use a min-heap:

- Each heap node holds the current head element of one stream.
- The root always contains the smallest among the head elements.
- When removing the root element, we replace it with the next element from that same stream.
- If the stream is exhausted, remove that node from the heap.

The heap has at most \(k\) nodes. Each extraction of the minimum and heap update costs \(O(\log k)\).

## 5. k-Way Merge Algorithm Using a Min-Heap

Pseudocode:

~~~text
mergeKSortedStreams(streams):
    heap = empty min-heap
    output = empty output buffer

    for each stream i:
        if stream i has a first element:
            x = readNext(stream i)
            heap.insert((x, i))

    while heap is not empty:
        (x, i) = heap.extractMin()
        output.append(x)

        if output is full:
            flush(output)

        if stream i has another element:
            y = readNext(stream i)
            heap.insert((y, i))

    if output is not empty:
        flush(output)
~~~

In practical implementations, reading the next element draws data from the RAM buffer. Only when stream \(i\)'s buffer is empty does the program request reading the next block.

The heap stores the head element of each buffer or the unconsumed head element of each stream. There is no need to load entire streams into RAM.

If there are equal elements, the heap key can be a tuple of value and auxiliary information to determine a stable order.

## 6. Why Does the Algorithm Produce the Correct Order?

We use an invariant:

> Before each extraction from the heap, the heap contains the smallest unconsumed element of every stream that still has data.

Because each stream is already sorted, every unread element in a stream is at least as large as that stream's unconsumed head element.

Therefore, the smallest element in the heap is no larger than any unconsumed element across all streams.

When extracting this smallest element and writing it to output, we have chosen the exact smallest remaining element across the entire dataset.

Afterward, the algorithm replaces the extracted element with the next element from the same stream. Because the stream remains sorted, the invariant continues to hold.

Initially, the invariant holds because the heap is initialized with the first element of every non-empty stream. By induction, all elements are emitted in non-decreasing order. Each element is taken from exactly one stream and consumed only once, so the output contains all input elements completely.

## 7. CPU Cost Analysis

Each element is:

1. Inserted into the heap once.
2. Extracted from the heap once.

The heap holds at most \(k\) elements. Each insertion or extraction costs \(O(\log k)\).

For a total of \(N\) elements:

\[
\boxed{
T_{\text{CPU}}(N,k)=O(N\log k).
}
\]

Heap initialization can cost \(O(k)\) if built from the list of head elements, or \(O(k\log k)\) if elements are inserted one by one.

When \(k=2\), a simple two-pointer algorithm can be used with \(O(N)\) comparisons. When \(k\) is small, linearly scanning stream heads is sometimes fast enough; when \(k\) is large, a heap or tournament tree is usually better suited.

If key comparison does not have constant cost, one must multiply by the key-size-dependent comparison cost.

## 8. I/O Count Analysis

Suppose each stream is read sequentially and each block holds \(B\) elements.

Stream \(S_i\) with \(n_i\) elements needs approximately:

\[
\left\lceil\frac{n_i}{B}\right\rceil
\]

block reads.

The total number of reads is:

\[
Q_{\text{read}}
=
\sum_{i=1}^{k}
\left\lceil\frac{n_i}{B}\right\rceil.
\]

The output has \(N\) elements, so the number of block writes is:

\[
Q_{\text{write}}
=
\left\lceil\frac NB\right\rceil.
\]

Therefore:

\[
\boxed{
Q_{\text{merge}}
=
\sum_{i=1}^{k}\left\lceil\frac{n_i}{B}\right\rceil
+
\left\lceil\frac NB\right\rceil.
}
\]

When data is sufficiently large and blocks across streams are utilized efficiently, the number of transfers is on the order of:

\[
Q_{\text{merge}}=\Theta(N/B).
\]

The key point is that the algorithm reads and writes each element in sequential streams. The heap increases CPU cost but avoids having to re-read all data multiple times.

## 9. Example Computing Buffers and I/Os

Suppose:

- RAM dedicated to merging: \(M=1{,}000{,}000\) elements.
- Each block holds \(B=4{,}096\) elements.
- One block is reserved for output.

The maximum number of streams in the simple model is:

\[
k\leq
\left\lfloor\frac{1{,}000{,}000}{4{,}096}\right\rfloor-1
=243.
\]

This is the theoretical limit before accounting for the heap and metadata. An implementation may choose a lower fan-in to leave RAM for auxiliary structures and larger buffers.

Suppose there are 4 streams, each containing 10 million elements. Total elements:

\[
N=40{,}000{,}000.
\]

Approximate block reads:

\[
4\left\lceil\frac{10{,}000{,}000}{4{,}096}\right\rceil.
\]

Approximate block writes:

\[
\left\lceil\frac{40{,}000{,}000}{4{,}096}\right\rceil.
\]

Each stream is read sequentially once, and the output is written sequentially once. The algorithm does not need to keep 40 million elements in RAM.

## 10. When the Number of Streams Exceeds RAM Capacity

If there are \(R\) streams or runs but at most \(k\) streams can be merged simultaneously, we must merge in multiple passes.

For example, with 100 runs when RAM allows merging only 10 runs at a time:

- The first pass merges groups of 10 runs.
- Produces larger intermediate runs.
- The next pass merges the resulting runs.
- Continue until one run remains.

The number of merge passes is approximately:

\[
P=\left\lceil\log_k R\right\rceil.
\]

Each pass reads and writes nearly all data. If each pass processes all \(N\) elements, total I/Os are on the order of:

\[
\boxed{
Q=O\left(\frac NB(1+\log_k R)\right).
}
\]

The 1 term accounts for the initial read/write pass or final result pass, depending on pipeline organization.

In external merge sort, fan-in is typically chosen near \(M/B\) after reserving memory for the output buffer and metadata. Large fan-in reduces merge passes, but gives each stream smaller buffers and a larger heap.

## 11. Example Grouping Runs Across Multiple Passes

Suppose there are 64 runs and each pass merges at most 8 runs.

Pass 1:

\[
64\text{ runs}\rightarrow8\text{ new runs}.
\]

Pass 2:

\[
8\text{ runs}\rightarrow1\text{ final run}.
\]

Only two merge passes are needed.

If fan-in is only 2:

\[
64\rightarrow32\rightarrow16\rightarrow8\rightarrow4\rightarrow2\rightarrow1.
\]

Six passes are needed.

Every extra pass creates another full read and write of all data. Therefore, increasing fan-in within RAM limits can significantly reduce total I/O.

## 12. Input and Output Buffers

A practical implementation typically uses:

- One read buffer per stream.
- One write buffer for output.
- One heap or tournament tree.
- Metadata tracking read positions, EOF state, and remaining element counts.

When stream \(i\)'s input buffer empties:

1. Issue a request to read the next block.
2. Load the block into the buffer.
3. Update the current head element.
4. Continue merging.

When the output buffer is full:

1. Write the block to the output file or next storage tier.
2. Reset the write position.
3. Continue receiving elements from the heap.

One should not read individual elements via separate system calls when an entire block can be read. Buffers reduce I/O call counts and help utilize bandwidth.

## 13. Double Buffering and Prefetching

With only one buffer per stream, the CPU may have to wait when the current buffer empties and the next block has not finished reading.

Double buffering uses two memory regions for one stream:

- Buffer A is currently being consumed by the CPU.
- Buffer B is being filled by the device with the next data.
- When A empties, the two buffers swap roles.

Conceptual pseudocode:

~~~text
while stream has data:
    process(currentBuffer)
    wait until nextBuffer is ready
    swap(currentBuffer, nextBuffer)
    request next read into nextBuffer
~~~

When I/O can overlap with computation, wait time decreases. However, double buffering increases required memory.

If each stream uses two buffers of size \(B\), the memory condition roughly becomes:

\[
2kB+B_{\text{out}}\leq M.
\]

Consequently, the number of concurrently merged streams may decrease if double buffering is used for every stream.

An alternative is prefetching only for streams whose buffers are nearly depleted, keeping memory under control.

## 14. Heap or Tournament Tree?

A min-heap is a popular choice, though a tournament tree is also suitable.

### Min-Heap

- Each heap node stores the head element of one stream.
- The smallest element is at the root.
- Replace the extracted element and restore the heap property.
- Each update costs \(O(\log k)\).

### Tournament Tree

- Head elements are placed at leaves.
- Each internal node stores the winning element from comparing its two child branches.
- The root holds the smallest element.
- When one stream advances its element, only the path from its leaf to the root needs updating.

Both structures have \(O(\log k)\) update cost. A tournament tree can reduce comparison counts in some implementations and conveniently tracks the source of the winning element.

With small \(k\), linear scanning can also be competitive due to its simple structure and good locality. One should measure on actual workloads.

## 15. Handling Empty Streams and Early-Finishing Streams

A stream may be empty from the start. There is no need to insert it into the heap.

During merging, one stream may exhaust its data before others. When that happens:

- Mark EOF.
- Remove the stream from the heap.
- Free the buffer if it does not need to be reused.
- Continue with the remaining streams.

When only one stream remains in the heap, the remainder of that stream is already sorted. The rest can be copied block by block directly to the output without further comparisons against other streams.

This optimization reduces CPU cost and preserves sequential transfer.

## 16. Duplicate Keys and Stable Sorting

If multiple streams have elements with equal keys, the algorithm needs a clear tie-breaking rule.

If only a non-decreasing output is needed, any element from the equal-key group can be chosen.

If stable sorting is required, the original relative order of equal elements must be preserved.

One approach is extending the comparison key to:

\[
(\text{key},\text{original-order}).
\]

When runs are contiguous segments of the same original sequence, the run index can serve as the secondary key, provided each run was stably sorted and run order reflects the original segment order.

If streams originate from different sources or arrive interleaved, an appropriate secondary sequence number or timestamp is needed. Using only stream index does not guarantee global stability in all scenarios.

## 17. Example: Merging Log Files by Time

Suppose there are multiple log files, each already sorted by timestamp:

~~~text
server-A.log
server-B.log
server-C.log
server-D.log
~~~

Each file may contain millions of records. The goal is to produce a single file in chronological order.

An efficient procedure:

1. Open the files and allocate read buffers.
2. Read the first record from each file.
3. Insert the initial records into a heap ordered by timestamp.
4. Extract the record with the smallest timestamp.
5. Write that record to the output buffer.
6. Read the next record from the file that supplied the extracted record.
7. Repeat until all files finish.
8. Flush the final buffer.

If multiple records share the same timestamp, server ID and sequence number can serve as secondary criteria. This keeps the output deterministic and reproducible.

## 18. Example: External Merge Sort

External merge sort usually creates multiple initial runs by:

1. Reading a chunk of data that fits in RAM.
2. Sorting the chunk in RAM.
3. Writing the sorted chunk as a run.
4. Repeating until all data is consumed.

Afterward, the algorithm uses k-way merge to combine multiple runs into larger runs.

If there are \(R\) runs and fan-in is \(k\), the number of merge passes is approximately:

\[
\lceil\log_k R\rceil.
\]

Each pass reads input runs in blocks and writes the output run in blocks. Larger fan-in means fewer passes, but requires more input buffers.

Thus, choosing fan-in is a RAM allocation problem: use enough streams to reduce passes, while still leaving memory for output, heap, decoders, and the operating system.

## 19. Merging Streams of Uneven Sizes

Streams do not necessarily have the same number of elements.

Suppose:

\[
n_1\gg n_2\gg n_3.
\]

Initially the heap holds three head elements. Once \(S_2\) and \(S_3\) finish, the heap contains only the element from \(S_1\).

The remainder of \(S_1\) can be copied block by block to the output.

For very short streams, the cost of reading the last block can be wasteful because the block is partially full. In the I/O model, the read count of stream \(i\) remains:

\[
\left\lceil\frac{n_i}{B}\right\rceil.
\]

If there are very many streams smaller than one block, total blocks read can approach the number of streams, even if total elements are not large. This is why both stream count and individual stream sizes must be considered when planning memory.

## 20. Organizing Multiple Parallel Streams

If streams reside on different devices or independent sources, multiple streams can be prefetched in parallel.

For example:

- Stream A is being consumed by the CPU.
- Device loads the next block of stream B.
- Another device loads the next block of stream C.
- The CPU continues updating the heap and writing results.

However, parallelization has limits:

- Aggregate bandwidth of the bus or devices.
- Number of in-flight I/O requests.
- Number of RAM buffers that can be allocated.
- Dependencies of the merge step.
- Heap and output synchronization overhead.

Since each output element depends on the global minimum, the element selection step still requires a shared coordination structure. Reading data can be parallelized, whereas ordering output must follow the keys.

## 21. When Streams Are Unsorted

K-way merge is correct only when every input stream is already sorted in the same order.

If a stream is unsorted, looking only at the head element of each stream is insufficient to determine the global minimum.

There are two options:

- Sort each stream individually and then merge.
- Use a different algorithm suited to unordered data.

One must not apply merge and assume the output is automatically sorted.

One must also ensure all streams use the same comparison rule: data types, string collation, null handling, timestamp ordering, and tie-breaking criteria.

## 22. Overall Cost of One Merge Pass

For \(N\) elements from \(k\) streams:

- CPU: \(O(N\log k)\) when using a heap.
- Reads: \(\sum_i\lceil n_i/B\rceil\) blocks.
- Writes: \(\lceil N/B\rceil\) blocks.
- Basic buffer RAM: \((k+1)B\) elements, plus metadata.

Summary table:

| Component | Cost or requirement |
|---|---|
| Heap comparisons and updates | \(O(N\log k)\) |
| Block reads | \(\sum_i\lceil n_i/B\rceil\) |
| Block writes | \(\lceil N/B\rceil\) |
| Input buffers | \(kB\) elements |
| Output buffer | \(B\) elements |
| Basic memory condition | \((k+1)B\leq M\) |

If data exceeds RAM and requires multiple passes, multiply per-pass I/O cost by the number of merge passes. CPU work also increases with the elements processed in each pass.

## 23. Measuring Multi-Way Merge Performance

When evaluating k-way merge, one should measure:

- Total input and output elements.
- Number of streams \(k\).
- Size of each stream.
- Input and output buffer sizes.
- Block read and block write counts.
- Total bytes read and written.
- Heap insert, extract, and comparison counts.
- I/O wait time.
- Output throughput.
- Peak memory.
- Buffer depletion count and flush count.
- Ratio of CPU time to device wait time.

Experiments should vary parameters individually:

1. Keep total \(N\) fixed and vary \(k\).
2. Keep \(k\) fixed and vary buffer size.
3. Compare single buffering versus double buffering.
4. Compare a heap against a tournament tree or linear scan for small \(k\).
5. Test balanced and heavily skewed stream size distributions.
6. Distinguish data already in page cache from data read from the device.

If increasing \(k\) reduces merge passes but shrinks each stream's buffer too much, real time may not drop as expected. Both CPU and I/O must be measured.

## 24. Process for Designing a k-Way Merge

When implementing multi-way merging, proceed as follows:

1. Verify every stream is sorted by the same key.
2. Determine total elements \(N\), stream count \(k\), and individual stream sizes.
3. Determine RAM capacity \(M\) and block size \(B\).
4. Compute memory needed for input buffers, output buffer, and metadata.
5. Choose fan-in without exceeding RAM limits.
6. Initialize a heap or tournament tree with the first element of each non-empty stream.
7. Extract the minimum element, write to output, and load the next element from the same stream.
8. Read a new block when an input buffer empties.
9. Flush output in blocks.
10. Handle EOF and release finished streams.
11. Define tie-breaking if stability is needed.
12. If stream count exceeds fan-in, merge across multiple passes.
13. Use prefetching or double buffering when sufficient memory exists.
14. Measure I/O count, bytes, CPU, memory, and throughput.
15. Verify the output loses no elements, duplicates none, and remains sorted.

## 25. Common Mistakes

- **Loading entire streams into RAM.** This fails when data exceeds internal memory.
- **Not allocating buffers per stream.** Reading single elements via individual requests can generate excessive small I/Os.
- **Choosing fan-in beyond memory limits.** Buffers and heap can exhaust RAM or cause paging.
- **Forgetting an output buffer.** Writing elements one by one increases I/O calls.
- **Scanning all streams to find the minimum every time.** CPU cost can reach \(O(Nk)\).
- **Using a heap but not replacing from the exact stream just extracted.** This can drop data or break order.
- **Merging unsorted streams.** K-way merge does not automatically sort individual input streams.
- **Not handling empty streams or EOF.** The heap can retain invalid state.
- **Ignoring duplicate keys and stability.** Output may alter relative order of equal elements.
- **Increasing fan-in without checking buffer size.** More streams can make each buffer too small.
- **Claiming asynchronous I/O reduces total bytes.** It mainly overlaps data transfer with computation.
- **Measuring only total time.** Block counts, bytes, comparison counts, and peak memory must be recorded.
- **Confusing single-pass merge with multi-pass merge.** When runs exceed fan-in, intermediate pass costs must be counted.

## 26. Self-Check

### Question 1

Why does k-way merge only need to hold the unconsumed head element of each stream in the heap?

**Answer:** Because each stream is sorted, every remaining element in a stream is at least as large as its head element. The global minimum must therefore be among the head elements.

### Question 2

If each input buffer holds \(B\) elements and the output buffer also holds \(B\) elements, what is the minimum RAM condition?

**Answer:**

\[
(k+1)B\leq M.
\]

Practical conditions must add memory for the heap and metadata.

### Question 3

What is the CPU cost of a min-heap when merging \(N\) elements from \(k\) streams?

**Answer:**

\[
O(N\log k).
\]

Each element is extracted from the heap and replaced by the next element of the corresponding stream.

### Question 4

Why is buffered block reading better than reading individual elements separately?

**Answer:** One block transfer brings in many consecutive elements, reducing I/O requests and exploiting both bandwidth and spatial locality.

### Question 5

If there are \(R\) runs and each pass merges at most \(k\) runs, roughly how many merge passes are required?

**Answer:**

\[
\left\lceil\log_k R\right\rceil
\]

for \(k\geq2\), assuming balanced merge groups.

### Question 6

When is it necessary to add a sequence number to the comparison key?

**Answer:** When stable ordering between equal-key elements must be guaranteed and source order cannot be inferred solely from stream index. A sequence number or original-order metadata provides a deterministic tie-breaker.

## Conclusion

Merging multiple sorted streams is a way to process large data without loading everything into RAM. The algorithm maintains one read buffer per stream, one write buffer, and a heap containing unconsumed head elements. With \(k\) streams, \(B\) elements per block, and RAM \(M\), the basic condition is \((k+1)B\leq M\); CPU cost of a min-heap is \(O(N\log k)\), while a sequential read and write pass has I/O cost of order \(\Theta(N/B)\). When runs exceed simultaneous merge capacity, work is split into multiple passes with a memory-appropriate fan-in. Buffering, prefetching, and double buffering overlap I/O with computation, while clear tie-breaking handles duplicate keys and stability. Good design balances fan-in, buffer size, auxiliary memory, and number of data transfer passes.
