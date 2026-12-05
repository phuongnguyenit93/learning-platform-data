# External sorting I/O bound and model assumptions

*Chapter: I/O and Locality*

When data is larger than main memory, an algorithm's runtime can be dominated by moving data between internal memory and storage devices. An algorithm that performs few comparisons can still be slow if it continually reads scattered locations or must move the same data across many passes. Therefore, in addition to CPU operation counts, we must count the number of data block transfers (I/Os).

In the external-memory model, denote:

- \(N\): the number of records to process.
- \(M\): the number of records that can be held simultaneously in internal memory.
- \(B\): the number of records transferred in one I/O block.

One I/O reads or writes one block of at most \(B\) records. With \(M\ge 2B\), data residing in external memory, and needing to be sorted in order, the I/O bound of comparison sorting in the standard model is:

\[
\boxed{
\operatorname{Sort}(N)
=\Theta\left(
\frac NB\log_{M/B}\frac NB
\right).
}
\]

This expression assumes the input is sufficiently large relative to memory, keys are arbitrary, and the algorithm belongs to the comparison/indivisibility sorting model. The bound is achieved by external multiway mergesort. If the data already fits in memory, keys are integers in a finite range allowing radix/distribution sort, or the model has multiple parallel disks, the result must be adjusted according to the corresponding assumptions.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and space of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; while combining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. The external sorting I/O bound shows that algorithm efficiency depends on both the number of block transfers and how data is laid out and accessed.

## 1. Why Is a Separate I/O Model Needed?

In RAM analysis, we typically count operations on data already accessible in memory. This assumption is unsuitable when a dataset is larger than RAM:

- A comparison of two keys can be very cheap.
- Reading a block from an SSD, disk, or network has finite latency and bandwidth.
- Random access can be less efficient than sequential reading.
- Data must be transferred in blocks, not as independent elements at equal cost.

The I/O model separates data transfer cost from in-memory computation cost. This helps compare algorithms processing databases, large files, external-memory graphs, and datasets that do not fit in RAM.

For example, two algorithms both read and process \(N\) records:

- Algorithm A sequentially reads block by block, processes all records in a block, and moves to the next block.
- Algorithm B reads one record, jumps to a distant location, reads another record, and repeats.

Both may perform similar numbers of operations, yet block access counts and locality effectiveness can differ greatly.

## 2. The Basic External-Memory Model

The two-level model consists of:

1. **Internal memory:** capacity of \(M\) records, fast access; the algorithm can compute on data located here.
2. **External memory:** holds large data; data is transferred between the two levels in blocks of \(B\) records.

One I/O is one instance of:

- Reading one block from external memory into internal memory; or
- Writing one block from internal memory to external memory.

In the basic model, cost is measured by the number of block transfers. CPU operations on data already in RAM are usually excluded from the I/O metric, though they can still be analyzed separately.

Usually we assume:

\[
M\ge 2B,
\]

so that internal memory can hold at least a few data blocks simultaneously. In multiway merging, extra room is needed for input buffers and an output buffer; hence the number of streams that can be merged is a constant multiple of \(M/B\).

## 3. Is Size Measured in Records or Bytes?

Standard formulas usually measure \(N\), \(M\), and \(B\) in fixed-size records. If each record is \(r\) bytes long and a block has \(B_{\mathrm{byte}}\) bytes, the number of records in a block is approximately:

\[
B=\left\lfloor\frac{B_{\mathrm{byte}}}{r}\right\rfloor.
\]

For variable-length records, one should switch to measuring total data size:

- \(S\): total input bytes.
- \(M_{\mathrm{byte}}\): internal memory capacity in bytes.
- \(B_{\mathrm{byte}}\): block size in bytes.

Then the number of blocks to scan is approximately:

\[
\left\lceil\frac{S}{B_{\mathrm{byte}}}\right\rceil.
\]

One should not use fixed-record-count formulas without explaining how long records, large keys, or records with pointers to external data are handled.

## 4. Data Scanning Cost

If we need to sequentially read \(N\) records residing in external memory, with each read transferring \(B\) records, the number of block reads is:

\[
\left\lceil\frac NB\right\rceil.
\]

Therefore, the I/O cost of one scan is:

\[
\boxed{
\operatorname{Scan}(N)
=\Theta\left(1+\frac NB\right).
}
\]

For \(N\) larger than \(B\), this is commonly written concisely as:

\[
\operatorname{Scan}(N)=\Theta(N/B).
\]

If the algorithm needs to write an output of \(N\) records to a new file, the write cost is also \(\Theta(N/B)\). A sequential read and sequential write thus requires about \(2N/B\) block transfers, ignoring constants and startup costs.

This is the fundamental bound for external-memory algorithms: any algorithm that must examine all data needs at least scan cost if the result depends on every record.

## 5. The External-Memory Sorting Problem

Given \(N\) records with keys to sort in ascending order. Initially the data resides in external memory; the result must be a sorted sequence stored back in external memory.

We want to minimize the number of block transfers. It is impossible to keep all \(N\) records in RAM if \(N>M\). One approach is:

1. Read chunks that fit in memory.
2. Sort each chunk in RAM.
3. Write the sorted chunk as a run.
4. Merge multiple runs into larger runs.
5. Repeat until only one sorted run remains.

This algorithm is external multiway mergesort. It exploits the fact that one I/O block carries \(B\) records and internal memory can hold multiple buffers simultaneously.

## 6. Creating Initial Runs

Divide the \(N\) records into chunks, each of at most \(M\) records. The number of initial runs is:

\[
R_0=\left\lceil\frac NM\right\rceil.
\]

For each chunk:

1. Read at most \(M\) records, requiring about \(M/B\) block reads.
2. Sort the chunk in internal memory.
3. Write the sorted chunk to external memory, requiring about \(M/B\) block writes.

Across all data, the number of reads to create runs is \(\Theta(N/B)\), and the number of run writes is also \(\Theta(N/B)\). Total run-generation cost:

\[
\boxed{\Theta(N/B).}
\]

The CPU cost to sort chunks in RAM can be counted separately. If comparison sort is used, total internal comparisons have bound \(O(N\log M)\), but this is not the I/O count.

## 7. Merging Multiple Runs Simultaneously

Suppose internal memory can hold one input block per run and one output block. Then the number of runs that can be merged simultaneously is:

\[
d=\Theta(M/B).
\]

The value \(d\) is called the merge fan-in. In a concrete implementation, space must be reserved for a heap or selector structure, record metadata, and buffers; therefore one usually chooses:

\[
d\le \frac MB-c
\]

for a suitable constant \(c\), though asymptotically \(d=\Theta(M/B)\).

A merge pass combines up to \(d\) runs:

- Sequentially read block by block from the source runs.
- Use the head key of each buffer to select the next smallest record.
- Write that record into the output buffer.
- When the buffer is full, write the entire block to external memory.

Each record is read and written once per merge pass. Therefore, one merge pass over all data costs:

\[
\Theta(N/B)
\]

I/Os, when both reads and writes are counted.

## 8. Number of Merge Passes

Initially there are:

\[
R_0=\left\lceil\frac NM\right\rceil
\]

runs. Each merge pass groups up to \(d\) runs into one new run. After one pass, the number of runs drops by roughly a factor of \(d\):

\[
R_1\le\left\lceil\frac{R_0}{d}\right\rceil.
\]

After \(p\) passes, the number of runs does not exceed approximately:

\[
\left\lceil\frac{R_0}{d^p}\right\rceil.
\]

To reduce to one run, we need:

\[
d^p\ge R_0.
\]

Hence:

\[
p=\left\lceil\log_d R_0\right\rceil
=\left\lceil\log_{\Theta(M/B)}(N/M)\right\rceil
\]

in notation omitting constant factors.

Since \(d=\Theta(M/B)\), the number of merge passes is on the order of:

\[
O\left(1+\log_{M/B}\frac NM\right).
\]

## 9. I/O Bound of Multiway Mergesort

The run-generation phase costs \(\Theta(N/B)\) I/Os. Each merge pass costs \(\Theta(N/B)\) I/Os. With \(p\) merge passes:

\[
T_{\mathrm{IO}}(N)
=\Theta\left(\frac NB(1+p)\right).
\]

Substituting the number of merge passes:

\[
T_{\mathrm{IO}}(N)
=\Theta\left(
\frac NB\left(
1+\log_{M/B}\frac NM
\right)
\right).
\]

Since:

\[
\log_{M/B}\frac NB
=\log_{M/B}\frac NM
+\log_{M/B}\frac MB
=\log_{M/B}\frac NM+1,
\]

we obtain the standard form:

\[
\boxed{
\operatorname{Sort}(N)
=O\left(
\frac NB\log_{M/B}\frac NB
\right).
}
\]

In the standard external-memory comparison sorting model, this is the asymptotically optimal upper bound and matches the lower bound:

\[
\boxed{
\operatorname{Sort}(N)
=\Theta\left(
\frac NB\log_{M/B}\frac NB
\right).
}
\]

This expression applies in the regime where \(N\) is sufficiently large relative to \(M\), with \(M/B\) larger than a constant. If \(N\le M\), one only needs to read the data into RAM and sort internally; if the result must be written back out, the I/O cost is \(\Theta(N/B)\).

## 10. I/O Lower Bound for Sorting

In the comparison/indivisibility model, keys are arbitrary objects; the algorithm cannot directly exploit the bit representation of keys to sort using radix or counting sort. The output must place the \(N\) records in key order.

The classic lower bound for external-memory sorting is:

\[
\boxed{
\Omega\left(
\frac NB\log_{M/B}\frac NB
\right)
}
\]

block transfers, in the regime where \(N\) is larger than memory and \(M\ge 2B\) under standard assumptions.

Meaning of this bound:

- \(\Omega(N/B)\) is the minimum cost to read the input and write the output.
- When \(N\) is much larger than \(M\), a single scan is insufficient to sort.
- Each processing pass can combine only a number of runs limited by memory capacity and block size.
- The number of passes required grows logarithmically in base \(M/B\) of the ratio of data size to block/memory size.

The general proof uses permutation-counting arguments and bounds on the number of orderings distinguishable after a given number of block transfers in the comparison/indivisibility model. The multiway-merging intuition explains why the logarithmic term appears; it does not replace a general proof for all sorting algorithms.

## 11. Comparison with the RAM Sorting Lower Bound

In the internal comparison sort model, sorting \(N\) distinct keys requires:

\[
\Omega(N\log N)
\]

comparisons in the worst case.

In the I/O model, the lower bound is:

\[
\Omega\left(
\frac NB\log_{M/B}\frac NB
\right)
\]

block transfers.

The two bounds measure two different resources:

- The RAM bound counts comparisons or CPU operations.
- The I/O bound counts data blocks crossing the internal/external memory boundary.

An algorithm can achieve the optimal I/O bound yet still perform many CPU operations. Conversely, an algorithm using few comparisons can have poor locality and incur too many I/Os.

One must not compare the two expressions directly as if they shared the same units.

## 12. Example Computing the Number of Merge Passes

Suppose:

\[
N=10^9,\qquad M=10^6,\qquad B=10^3
\]

records.

Number of initial runs:

\[
R_0=\left\lceil\frac{10^9}{10^6}\right\rceil=1000.
\]

Ideal fan-in according to the memory/block ratio:

\[
\frac MB=\frac{10^6}{10^3}=1000.
\]

With a constant portion of memory reserved for the output buffer and selector structure, practical fan-in may be slightly below 1,000. Asymptotically, it remains \(\Theta(1000)\). In the ideal example, a single merge pass can combine all 1,000 runs into one final run.

Number of blocks in the dataset:

\[
\frac NB=\frac{10^9}{10^3}=10^6.
\]

Run generation reads about \(10^6\) blocks and writes about \(10^6\) blocks. The final merge pass also reads and writes about \(10^6\) blocks. In total, roughly \(4\cdot10^6\) block transfers, ignoring small overheads and rounding.

This example shows that the algorithm does not need to load all \(10^9\) records into RAM; it uses memory-sized chunks and multiple buffers to merge sequentially.

## 13. Role of Locality

Locality describes the tendency to access data that is close in time or location:

- **Spatial locality:** when reading a location, nearby locations are also likely to be used.
- **Temporal locality:** recently used data is likely to be used again soon.

Block-based I/O exploits spatial locality. When reading a block of \(B\) records, the algorithm receives many records in a single transfer. If the entire block is processed before reading the next block, transfer cost is amortized across many records.

Multiway merge has good locality because it sequentially reads each run and sequentially writes the output run. It does not need to jump arbitrarily across disk locations for individual records.

## 14. Buffers and Fan-In

To merge \(d\) runs, the algorithm typically allocates:

- One input buffer per run, of size one block \(B\).
- One output buffer of size \(B\).
- Memory for a heap or minimum-element selector structure.

Input buffers require about \(dB\) records. Since total memory is \(M\), we have:

\[
dB+B+O(d)\le M
\]

in a simple implementation, ignoring details of key and pointer sizes. It follows that:

\[
d=O(M/B).
\]

With proper allocation, \(d=\Theta(M/B)\) can be achieved. Larger fan-in yields fewer merge passes, but gives each run a smaller buffer or makes the selector structure more complex. This is a trade-off between the number of merge streams and data retention capacity in RAM.

## 15. Why Is Sequential Reading Usually Better Than Random Access?

In the ideal I/O model, every block transfer has the same cost regardless of location. On real devices:

- Sequential reads typically utilize high bandwidth.
- Random access on mechanical disks can incur seek and rotational latency.
- SSDs have no mechanical seek, yet small random accesses still incur command overhead, latency, and write amplification.
- File systems, caches, and controllers can coalesce or schedule I/O requests.

Therefore, for the same number of bytes read, a sequential access pattern can be much faster than many small random accesses. The block-transfer model records block counts, but does not fully capture seek latency, queues, device parallelism, or cache state.

## 16. Assumptions About Keys and the Comparison Model

The sorting lower bound stated above applies to the comparison/indivisibility model:

- Keys are arbitrary values.
- The algorithm learns relative order only through comparisons.
- Records are treated as units that cannot be arbitrarily split into bits to exploit structure.
- The output must be properly sorted by key order.

If keys are \(w\)-bit integers and their value range is bounded, an algorithm can use radix sort, counting sort, or distribution techniques. In that case, the comparison-based lower bound does not necessarily apply.

Using a stronger model does not make the lower bound wrong; it merely changes the class of allowed algorithms and thus changes the theorem being proved.

## 17. Integer Sorting and External Radix Sort

Radix sort processes keys in groups of bits or digits. If keys have \(w\) bits and each pass processes \(r\) bits, the number of distribution passes is approximately:

\[
\left\lceil\frac wr\right\rceil.
\]

In each pass, the algorithm distributes records into buckets based on the current digit and then collects the buckets. If each pass reads and writes all data sequentially, the I/O cost has the form:

\[
O\left(
\frac NB\left\lceil\frac wr\right\rceil
\right)
\]

in a design that can manage buckets and buffers appropriately. Memory cost for buckets, number of buckets, skewed distributions, and collection methods must be accounted for separately.

With fixed \(w\) and suitably chosen \(r\), the number of passes can be constant in \(N\). This does not contradict the comparison sorting bound because radix sort exploits integer representation rather than only comparing keys.

## 18. Large Records and Detached Keys

If records are large, moving entire records on every comparison can waste I/O. One organization is:

1. Read keys and pointers or record identifiers.
2. Sort key/identifier pairs in memory.
3. Once ordered, fetch full records or build an ordered index.

This approach reduces the data volume moved during the sorting phase, but can incur random access when retrieving original records. If the entire records must be output in order, the cost of re-reading and writing output must be counted.

Therefore, bounds in record counts are only suitable when record size is fixed or bounded. For variable-length records, one must analyze by bytes or by key and payload sizes separately.

## 19. Partially Ordered Data

If the input is already partitioned into \(R\) ascending runs, the algorithm does not need to generate initial runs by sorting chunks. It can merge directly.

With fan-in \(d=\Theta(M/B)\), the number of merge passes becomes:

\[
O(\log_d R).
\]

I/O cost:

\[
O\left(\frac NB(1+\log_{M/B}R)\right).
\]

If \(R=1\), the data is already sorted; a scan may suffice to read or write as required. If \(R\) is small, the number of merge passes drops compared to completely unsorted data.

This is an example of input-structure-sensitive complexity. Worst-case bounds must still consider the maximum possible number of runs.

## 20. Stable Sorting and Duplicate Keys

Stable sorting preserves the relative order of records with equal keys. To achieve stability when merging, one can:

- Use run priority order or original position when keys are equal.
- Attach the input index to the comparison key as a tie-breaker component.

In the comparison model, adding a tie-breaking rule usually does not change the asymptotic order of I/O count. However, the original index may increase key or memory size by an amount depending on \(\log N\) bits.

If records have duplicate keys, the sorting lower bound is still typically stated for the worst case with distinct keys. An algorithm correct for all inputs must handle that distinct-key case as well; having duplicates in some inputs does not lower the worst-case bound.

## 21. Caches and the Cache-Oblivious Model

The classical I/O model assumes the algorithm knows \(M\) and \(B\) to choose run sizes and fan-in. In systems with multiple cache levels, an algorithm may need to perform well across many different capacity/block pairs.

A cache-oblivious algorithm does not take \(M,B\) as explicit parameters in source code. It organizes accesses recursively or in a hierarchical structure so that it has good locality across multiple memory levels.

In cache-oblivious analysis, one can still evaluate block transfers for each \((M,B)\) pair, but the proof must show the algorithm achieves the bound for the corresponding memory levels under specific assumptions.

One should not conflate:

- External-memory algorithm: usually knows \(M,B\) and optimizes I/O around them.
- Cache-oblivious algorithm: does not need to know \(M,B\) in advance, yet is analyzed using the block-transfer model.
- Cache-aware implementation: can tune parameters for a specific cache or device.

## 22. Single Disk, Multiple Disks, and Parallel I/O

The basic model usually assumes one I/O stream or one device. If there are \(P\) independent disks and each disk transfers one block per I/O round, the system can transfer up to \(PB\) records in parallel under suitable data distribution and access scheduling.

This can reduce I/O time, but does not automatically reduce total bytes that must be transferred. One must distinguish:

- Total block transfers across all devices.
- Number of parallel I/O rounds.
- Data balance across disks.
- Synchronization and result-merging overhead.

If data is skewed onto one disk, the remaining disks sit idle and parallel gains shrink. Bounds in multi-disk models must therefore explicitly state distribution assumptions and concurrency capabilities.

## 23. Assumptions That Change the Bound

| Assumption | Consequence for analysis |
|---|---|
| \(N\le M\) | Data fits in RAM; if input is external, just read in, sort internally, and optionally write output |
| \(N\gg M\) | Multiple external-memory passes are needed |
| Arbitrary keys, comparison only | Comparison-based sorting bound applies |
| Small-range integer keys | Radix/counting/distribution sort can beat comparison bound |
| Fixed-size records | Can measure \(N,M,B\) by record count |
| Variable-length records | Should measure total bytes and actual block counts |
| Output must be stored explicitly | Must count output write I/Os too |
| Output is only an index or reference order | May write less data, but subsequent retrieval cost must be counted |
| Single I/O device | Latency and throughput follow a single stream/device |
| Multiple parallel devices | Must model total work and parallel I/O rounds |
| Cold cache | Data must be loaded from external level |
| Warm cache | Part of data may already reside in cache, reducing observed I/Os |

A bound is meaningful only when the model and assumptions are declared. Two results using different models cannot be compared merely by looking at exponents.

## 24. I/O Bound Is Not Full Execution Time

The I/O model counts block transfers, and does not directly measure:

- Comparison counts in RAM.
- Hashing or decoding costs.
- Detailed seek times or device latencies.
- Memory allocation and garbage collection.
- Thread synchronization and lock contention.
- Data compression/decompression.

An algorithm with a good I/O bound can still be slow if the CPU performs excessive work or data requires expensive decoding. Conversely, an algorithm with many CPU operations that reads sequentially and efficiently can utilize bandwidth well.

When evaluating a system, one should report at least:

1. Block read count.
2. Block write count.
3. Total bytes read/written.
4. CPU time.
5. I/O time and wait time.
6. Internal memory and buffer count.

## 25. Empirically Measuring the I/O Bound

To compare two external-memory sorting algorithms, one must control:

- Same dataset and same record sizes.
- Same key order or same key distribution.
- Same RAM limit and buffer sizes.
- Same storage device and file format.
- Same cache state if possible.
- Same stability or non-stability requirement.
- Same requirement to write results to disk or return positions only.

One should measure separately:

- Number of data scan passes.
- Read and write block transfers.
- Total bytes transferred.
- CPU time and wall-clock time.
- Sequential speed and random access ratio.
- Peak memory and active buffer count.

A benchmark recording only wall-clock time does not explain whether the algorithm is bottlenecked by I/O, CPU, or cache. Counting I/Os validates the model, while real runtime also depends on hardware and operating system behavior.

## 26. Common Mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Using \(O(N\log N)\) comparisons as the I/O bound | The two quantities measure different resources | Report comparison count and block transfers separately |
| Forgetting to divide by \(B\) when counting scans | One I/O transfers an entire block | Use \(\Theta(N/B)\) for scans |
| Assuming infinitely many runs can be merged | Memory holds only finitely many buffers | Bound fan-in by \(\Theta(M/B)\) |
| Counting only merge passes and forgetting initial run generation | Omits cost of reading and writing sorted chunks | Count run generation and every merge pass |
| Omitting final output write I/O | Explicit results must be stored or transferred | Count both reads and writes |
| Applying comparison sort bound to radix sort | Radix exploits key representation | State algorithm class and key assumptions |
| Counting records when record size varies | One record may span multiple blocks | Analyze by bytes or total length |
| Treating every block access as having the same latency on real devices | Ignores seek, cache, queue, and bandwidth | Distinguish abstract I/O model from benchmarks |
| Omitting CPU cost because only I/O matters | Algorithms can still be CPU-bound | Report both I/O and CPU |
| Comparing warm-cache results with cold-cache results | Physical I/O counts differ | Standardize cache state or report separately |
| Assuming multiple disks always speed up linearly | Imbalance or synchronization bottlenecks can occur | State distribution assumptions and measure parallelism |

## 27. Process for Analyzing the Sorting I/O Bound

When analyzing an external-memory sorting algorithm:

1. **Identify the input.** Are there \(N\) records or \(S\) bytes?
2. **Choose the model.** Internal memory \(M\), block \(B\), device count, and I/O counting method.
3. **State key assumptions.** Arbitrary keys in the comparison model or finite-range integers?
4. **State output requirements.** Must the result be written externally or only return a reference order?
5. **Compute initial runs.** Usually \(\lceil N/M\rceil\).
6. **Compute fan-in.** How many runs can memory merge simultaneously, usually \(\Theta(M/B)\)?
7. **Compute passes.** Use logarithm base fan-in.
8. **Compute I/O per pass.** Read and write all data in blocks.
9. **Add run generation.** Do not omit the initial read/write pass.
10. **Compare with lower bound.** Compare against \(\Omega((N/B)\log_{M/B}(N/B))\) when assumptions apply.
11. **Analyze other resources.** CPU, memory, locality, and real time.
12. **Declare limitations.** Note \(N\le M\), integer keys, variable-length records, caches, and multiple devices.

## 28. Self-Check Exercises

### Exercise 1

In the I/O model, one block transfer reads \(B\) records. How many block reads does sequentially scanning \(N\) records require?

**Answer:**

\[
\Theta\left(1+\frac NB\right),
\]

and for \(N\) larger than \(B\), concisely written as \(\Theta(N/B)\).

### Exercise 2

Why can external mergesort merge about \(\Theta(M/B)\) runs simultaneously?

**Answer:** Each run needs an input buffer of size \(B\), and an output buffer plus auxiliary memory are needed. Total memory \(M\) therefore supports a number of input buffers proportional to \(M/B\).

### Exercise 3

If there are \(R_0\) initial runs and fan-in \(d\), roughly how many merge passes are needed?

**Answer:**

\[
\left\lceil\log_d R_0\right\rceil.
\]

### Exercise 4

What is the external-memory comparison sorting I/O bound in the regime where \(N\) is larger than \(M\)?

**Answer:**

\[
\Theta\left(\frac NB\log_{M/B}\frac NB\right).
\]

### Exercise 5

Does the \(\Omega((N/B)\log_{M/B}(N/B))\) bound apply directly to every radix sort?

**Answer:** No. This bound belongs to the comparison/indivisibility model with arbitrary keys. Radix sort exploits integer representation and key range, so it must be analyzed under different assumptions.

### Exercise 6

Why can an algorithm with a small comparison count still have many I/Os?

**Answer:** Because comparisons may access data in different blocks, causing many block transfers or poor locality. Comparison count does not measure block transfers.

### Exercise 7

If \(N\le M\), data resides on disk, and the sorted result must be written back to disk, what is the I/O bound?

**Answer:** Reading data into RAM and writing results requires \(\Theta(N/B)\) I/Os; the internal sorting portion generates no additional block transfers under the simple model.

## 29. Conclusion

The sorting I/O bound describes the minimum amount of data that must move between internal and external memory when sorting arbitrary keys. With \(N\) records, internal memory holding \(M\) records, and each block holding \(B\) records, external comparison sorting requires:

\[
\Theta\left(\frac NB\log_{M/B}\frac NB\right)
\]

block transfers in the regime where data exceeds memory and under the standard assumptions of the model. External multiway mergesort achieves this bound by creating RAM-sized runs and merging about \(\Theta(M/B)\) runs per pass.

Upper and lower bounds depend on the model: record size, RAM capacity, block size, key type, encoding, output requirements, and device count. The I/O model does not replace CPU analysis or benchmarking on real hardware. When reporting results, state assumptions clearly, separate block transfers from comparisons, and explain locality and buffer organization so readers can evaluate the algorithm accurately.
