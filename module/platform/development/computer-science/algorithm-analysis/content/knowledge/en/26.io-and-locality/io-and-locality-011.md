# Limitations of ignoring compression, prefetching, and device characteristics

An algorithm may perform few operations yet still run slowly because it must read data from external memory, wait for the device to complete requests, or move many bytes across storage tiers. When data is larger than RAM, I/O cost often determines real-world runtime. Therefore, analysis that only counts additions, comparisons, or element traversals can miss the primary bottleneck.

Three factors that substantially alter I/O cost are **data compression**, **prefetching**, and **device characteristics**. Compression reduces the number of bytes that must be transferred, yet consumes CPU to encode or decode. Prefetching issues read requests before data is actually needed, hiding latency yet risking unnecessary reads and cache occupancy. Storage devices differ in bandwidth, latency, parallelism, random-access cost, and write behavior. A good strategy must balance all three instead of assuming every I/O operation has identical cost.

This lesson presents the I/O and external-memory model, how compression impacts total time, principles of buffering and prefetching, differences between sequential and random access on HDD, SSD, NVMe, and networked storage, and then builds a process for measuring and selecting algorithms. The focus is on understanding the limitations of simple models and knowing when a richer cost model is needed.

## 1. Why Is Counting Operations Not Enough?

In basic RAM analysis, we usually assume:

- Accessing a memory cell has nearly constant cost.
- Addition, comparison, and assignment have constant cost.
- Runtime is estimated by the number of basic operations.

This assumption is useful for comparing algorithmic structure, but does not fully describe systems with large data. Accessing an array element currently in cache differs dramatically from reading a block from an SSD or fetching an object over a network.

An algorithm scanning \(N\) records may use only \(O(N)\) operations. However, if each record causes a separate random read, it can generate \(N\) I/O requests. Another algorithm reading the same data in blocks can use closer to \(N/B\) requests, where \(B\) is the number of records or bytes in an I/O block.

Therefore, one must distinguish:

- **Work/CPU:** operation counts and data processing time.
- **I/O count:** number of block read or write requests.
- **Bytes transferred:** total bytes moved across a memory level or device.
- **Latency:** time waiting for a request to complete.
- **Bandwidth/throughput:** amount of data that can be transferred per unit time.
- **Memory footprint:** memory needed for buffers, state, and decompressed data.

No single metric completely replaces the others.

## 2. Memory Hierarchy and Data Location

Modern computers have multiple storage tiers:

1. CPU registers and caches.
2. RAM.
3. Local SSD or HDD.
4. Networked storage, distributed file systems, or object storage.
5. Backups and high-latency archival storage.

These tiers differ in capacity, latency, bandwidth, cost, and parallelism. Data farther from the CPU usually takes longer to access, though not all devices within the same tier share identical characteristics.

A program may read a file from SSD, yet the data is actually served from the page cache in RAM. A network read request may be served from a server-side cache or have to hit backing devices. Without knowing which tier data resides in, measured timings can be misinterpreted.

### 2.1. Locality

Locality is a program's tendency to access nearby addresses or repeat previously accessed data:

- **Temporal locality:** recently used data is likely to be used again soon.
- **Spatial locality:** data near a recently accessed address is likely to be used next.

Scanning a contiguous array has good spatial locality. Following pointers across scattered nodes in memory has worse locality. Good locality helps utilize caches, page caches, read-ahead, and block transfers.

### 2.2. Cache Hit and Cache Miss

If a request is satisfied in cache, the program avoids accessing a slower tier. On a cache miss, data must be fetched from the next tier. Thus, a program's logical access count does not equal physical device accesses.

A measurement recording only read-function call duration does not necessarily reflect the time the device spent actually reading data. The operating system may return data from the page cache or defer writes to the device.

## 3. The I/O and External-Memory Model

When data exceeds RAM, a common analytical model is the external-memory model, also called the I/O model or DAM model.

We assume:

- Internal memory has capacity \(M\) data units.
- One transfer between internal memory and external memory moves a block of \(B\) consecutive units.
- Data has \(N\) units.
- Primary cost is measured by the number of block I/O transfers.

Then, a full sequential scan of the data requires approximately:

\[
\operatorname{Scan}(N)=\Theta\left(1+\frac NB\right)
\]

I/Os, depending on alignment and final block handling.

If data fits in RAM, \(N\le M\), we can read it once and process in memory. If data exceeds RAM, we must read block by block or use external-memory algorithms.

### 3.1. Why Does Block Size Matter?

Devices and operating systems usually transfer data in blocks or pages. Reading one byte can pull in an entire block. If the program uses many bytes in that block, transfer cost is well utilized. If it uses only one byte and jumps to a distant block, the rest may be wasted.

With contiguous data, transfer count is near \(N/B\). With random access, the program may need nearly one I/O per element if each element lies in a distinct block.

### 3.2. The I/O Model Does Not Describe Every Detail

The \(M,B\) model typically assumes uniform block transfers and focuses on I/O count. It omits or simplifies:

- Fixed per-request latency.
- Read/write asymmetry.
- Device parallelism and queues.
- Compression, decompression, and CPU cost.
- Operating system and controller caches.
- Seek, page fault, metadata, and file system costs.
- Contention with other processes.

This model is useful for designing scans, external sorting, and data joins, yet must be augmented with the factors above when predicting deployment performance.

## 4. Sequential and Random Cost

Suppose a device has request service latency \(L\), transfer bandwidth \(\beta\), and each request fetches a block of \(B\) bytes. A simple model for one request is:

\[
T_{\mathrm{request}}\approx L+\frac B\beta.
\]

If reading \(N\) bytes sequentially in large blocks, total time is close to:

\[
T_{\mathrm{seq}}\approx L_{\mathrm{startup}}+\frac N\beta,
\]

because latency can be paid once or hidden via read-ahead and pipelining.

If each block is requested randomly without enough concurrent requests and each request must wait separately, time can approach:

\[
T_{\mathrm{rand}}\approx \frac NB L+\frac N\beta.
\]

This is only an illustrative model. Reality depends on block size, queues, caches, devices, and parallelism.

### 4.1. Quantitative Example

Suppose we need to read 1 GiB in 4 KiB blocks. Approximate block count:

\[
\frac{2^{30}}{2^{12}}=2^{18}=262\,144.
\]

If each random read must wait 0.1 ms with no overlap capability, accumulated waiting alone can reach approximately:

\[
262\,144\times0.1\text{ ms}\approx26.2\text{ s}.
\]

If read sequentially, startup latency is not repeated for every block; time is governed mainly by transfer bandwidth. These numbers merely illustrate latency impact, not guaranteed specifications of any particular device.

### 4.2. Not All Random Accesses Are Equally Slow

SSDs do not have mechanical read heads that must move like HDDs, so small random accesses usually incur less penalty than on HDDs. Still, random accesses can be costly due to:

- Command processing and firmware latency.
- Internal read/write unit sizes.
- Queue depth and pending request count.
- Caches, flash mapping, and garbage collection.
- File system overhead and page faults.

On SSDs, sequential reads still usually utilize bandwidth better and reduce command counts, though the gap between sequential and random differs from HDDs.

## 5. Limitations of Ignoring Data Compression

Compression changes the number of bytes that must be stored and transferred. Let:

- \(S\): uncompressed data size.
- \(r\): compressed size ratio, \(0<r\le1\).
- \(C\): compression speed in input bytes per second.
- \(D\): decompression speed in output bytes per second.
- \(\beta\): effective I/O bandwidth.

The compressed size is:

\[
S_c=rS.
\]

If reading compressed data and then decompressing sequentially without overlapping the two stages, approximate time is:

\[
T_{\mathrm{compressed}}
\approx\frac{rS}{\beta}+\frac SD.
\]

Without compression, read time is near:

\[
T_{\mathrm{plain}}\approx\frac S\beta.
\]

Compression helps when:

\[
\frac{rS}{\beta}+\frac SD<\frac S\beta.
\]

Simplifying:

\[
\frac1D<\frac{1-r}{\beta}.
\]

This shows compression pays off when I/O savings exceed decompression cost. If data is hard to compress, \(r\) is near 1, so benefits may be small. If CPU decompression is slow or the device is very fast, decompression can become the bottleneck.

On the write side, if \(S\) bytes must be compressed and then written out, the corresponding sequential model is:

\[
T_{\mathrm{write,compressed}}
\approx\frac SC+\frac{rS}{\beta}.
\]

Comparing this expression with \(S/\beta\) helps evaluate whether compression time is offset by fewer bytes written. If the compression and write pipeline can overlap, throughput instead depends on the slowest stage.

### 5.1. Compression Can Make a System Faster

Compression can reduce:

- Bytes read from SSD or network.
- Page cache capacity required.
- Blocks transferred over bus or network.
- Storage capacity and data copying cost.

If a system is I/O-bandwidth-bound, a compression format with sufficiently high decompression speed can increase overall throughput.

For example, if data shrinks to half its size and decompression is much faster than device read speed, read time can drop by nearly half, after accounting for decompression and other overheads.

### 5.2. Compression Can Make a System Slower

Compression is not free. It can:

- Increase CPU time for encoding/decoding.
- Increase latency before a record can be processed.
- Make random access harder if only large blocks can be decompressed.
- Increase temporary memory to hold decompressed data.
- Complicate partial data updates.
- Reduce SIMD or parallel processing opportunities if the format has sequential dependencies.

If CPU is the bottleneck while I/O has spare bandwidth, compression can increase total runtime.

### 5.3. Block Compression and Random Access Capability

Compressing an entire file into a single stream may require decoding from the beginning to reach a position near the end. To support random access, systems usually divide data into independent compressed blocks and store an index or offsets.

Block size creates a trade-off:

- Larger blocks usually compress better and reduce metadata.
- Smaller blocks allow accessing a data region with less wasted decompression.
- Too many small blocks increase metadata, call counts, and I/O requests.

Therefore, one cannot compare compression ratios alone. One must evaluate compression ratio, decompression speed, block size, and actual access patterns.

## 6. How Does Compression Affect the Cost Model?

If an algorithm scans \(N\) bytes uncompressed, block reads are near \(N/B\). With data compressed at ratio \(r\), block reads are near:

\[
\frac{rN}{B}.
\]

However, the CPU must decompress \(N\) output bytes. A more general time model is:

\[
T\approx T_{\mathrm{read}}(rN)
+T_{\mathrm{decompress}}(N)
+T_{\mathrm{compute}}(N).
\]

If stages run sequentially, time is near the sum of components. If pipelining overlaps reading, decompression, and computation, throughput is bounded by the slowest stage once the pipeline stabilizes, while latency of one block is still affected by multiple stages.

### 6.1. Throughput Comparison Example

Suppose:

- Effective I/O: \(500\) MB/s.
- Data compresses to \(40\%\), i.e., \(r=0.4\).
- Decompression reaches \(1\,000\) MB/s measured on output data.

Reading 1 GB of uncompressed original data takes roughly 2 seconds. When compressed, reading 0.4 GB takes about 0.8 seconds and decompressing 1 GB takes about 1 second. If sequential, total is roughly 1.8 seconds; if well-pipelined, time can approach the slowest stage plus startup and wind-down.

This is an idealized example; in practice there are also metadata decoding, memory allocation, copying, and CPU contention costs.

### 6.2. Measuring Compression Ratio Consistently

Compression ratio must be defined consistently:

\[
r=\frac{\text{compressed size}}{\text{uncompressed size}}.
\]

One should not confuse \(r\) with space savings ratio. Percentage of space saved is:

\[
1-r.
\]

For example, \(r=0.4\) means compressed data is 40% of original size, corresponding to 60% savings.

## 7. What Is Prefetching?

Prefetching is requesting data before the program needs it. The goal is to move I/O wait time off the critical execution path.

If the program knows it will soon process block \(k+1\), it can request reading that block while the CPU processes block \(k\). When finishing the current block, the next data may already be ready in a buffer or cache.

Prefetching can be performed by:

- The operating system via file system read-ahead.
- Device controllers.
- The runtime or I/O library.
- The application itself via asynchronous requests.

### 7.1. Hiding Latency

Suppose each block takes \(L\) seconds to read and \(C\) seconds to process. If reading and then processing sequentially block by block, time for \(K\) blocks is near:

\[
T_{\mathrm{serial}}\approx K(L+C).
\]

If reading the next block in parallel with processing the current block, time after startup is near:

\[
T_{\mathrm{pipeline}}\approx L+C+(K-1)\max(L,C).
\]

Pipelining can substantially increase throughput when the two stages can overlap. If \(L\) exceeds \(C\), the system remains read-bound; if \(C\) exceeds \(L\), CPU processing becomes the bottleneck.

### 7.2. Prefetch Depth

If a read request has latency \(L\) and the program's data consumption rate is \(R\) bytes/s, the amount of data that needs to be prefetched to hide latency is approximately:

\[
Q\ge R L.
\]

If each buffer has size \(B\), the number of pending or ready buffers may need to be roughly:

\[
k\ge\left\lceil\frac{RL}{B}\right\rceil.
\]

This is an initial estimate, not a universal optimal formula. Systems are also constrained by concurrent request limits, memory, device queues, and actual parallelism.

## 8. Buffering and Double Buffering

A buffer is a temporary memory region holding data while reading, processing, and writing take place.

With a single buffer:

1. Read a block into the buffer.
2. Process the block.
3. Read the next block.

If reading and processing do not overlap, CPU or device may have to wait for each other.

With double buffering:

1. Read block \(k\) into buffer A.
2. While CPU processes A, the device reads block \(k+1\) into buffer B.
3. The two buffers swap roles.
4. Repeat.

~~~text
Thời gian  ------>

Thiết bị:  [đọc A] [đọc B] [đọc A] [đọc B]
CPU:              [xử lý A] [xử lý B] [xử lý A]
~~~

When stages can overlap, throughput approaches the speed of the slowest stage rather than the sum of read and processing times.

### 8.1. Conditions for Double Buffering to Help

- The device or API supports asynchronous I/O or can perform read-ahead.
- The next buffer is prepared early enough.
- CPU and device can operate concurrently.
- Enough memory exists for multiple buffers.
- Blocks are independent or processing order is controlled.

If the CPU processes much faster than read speed, it still has to wait. If the CPU is much slower, adding more buffers does not improve throughput once the queue is already deep enough.

### 8.2. Overly Large or Too Many Buffers

Large buffers can reduce I/O call counts and increase request sizes, yet also:

- Consume RAM and shrink memory available for caches.
- Increase latency before a full block is processed.
- Increase wasted reads when a program stops early.
- Increase memory pressure with many threads.

Design must select buffer size and count according to the workload, not merely maximum RAM capacity.

## 9. When Prefetching Causes Harm

Prefetching relies on predictions about upcoming data. If predictions are wrong, the system reads unnecessary data.

Situations prone to harm:

- Queries that stop early after finding a result.
- Access streams that jump to another location.
- Multiple threads prefetching concurrently and contending for bandwidth.
- Read-ahead buffers evicting other useful data from cache.
- Overly deep prefetching increasing latency and memory consumption.
- Data compressed in large blocks when only a small part is needed.

Prefetching works best when access patterns are predictable, such as sequential file scans. For irregular random access, linear prefetching can be wasteful.

## 10. Device Characteristics: HDD

Hard disk drives (HDDs) use spinning magnetic platters and mechanical read/write heads. Random access typically incurs:

- Seek time to move the read head.
- Rotational latency waiting for the data sector to rotate under the head.
- Block data transfer time.

Because mechanical positioning cost is large, many small scattered reads can be vastly slower than a single sequential read of the same total bytes.

Strategies commonly helpful on HDDs:

- Batch nearby requests to reduce seeks.
- Sort read order by position when semantics permit.
- Read in large sequential blocks.
- Use buffering and read-ahead.
- Avoid small scattered updates; batch into groups when possible.

However, not every HDD or RAID system has identical latency and bandwidth. Device caches, disk count, controllers, and concurrent load alter outcomes.

## 11. Device Characteristics: SSD and NVMe

SSDs use flash memory with no mechanical read head. NVMe is a protocol and interface for non-volatile storage, typically connected via PCIe; it supports multiple queues and many outstanding commands.

Compared to HDDs:

- Random access typically has lower latency.
- Many requests can be processed in parallel.
- No mechanical seek.
- Performance still depends on queue depth, I/O size, firmware, caches, and device state.

### 11.1. Why Does Queue Depth Matter?

If submitting only one request and waiting for completion, a program may fail to exploit the device's parallelism. Submitting multiple independent requests concurrently can raise throughput by keeping queues busy.

However, overly high queue depth can:

- Increase per-request wait time.
- Increase tail latency.
- Increase contention across processes.
- Make the system prone to overload.

The goal is not always maximizing queue depth, but picking a level sufficient to achieve needed throughput within latency and resource limits.

### 11.2. Flash Writes and Write Amplification

Flash typically writes in pages yet erases in larger blocks. The controller may have to relocate valid data when reclaiming blocks, creating **write amplification**: the amount of data physically written to flash exceeds the amount of data the application requested to write.

This means an algorithm writing small regions repeatedly or making random updates can incur internal cost larger than the byte count reported by the program.

TRIM, garbage collection, over-provisioning, wear leveling, and drive fullness can all affect performance. One should not treat every SSD write as fixed-cost and symmetric with reads.

## 12. Networked Storage Characteristics

When reading over a network, time includes more than storage device time. It can include:

- Network latency and routing.
- Connection or session setup.
- Authentication and protocol processing.
- Server latency and service queues.
- Server-side cache or device access.
- Data transfer and retries on errors.

A small object fetch can be dominated by latency rather than bytes transferred. Packing multiple records into one request or using range reads can reduce round trips.

### 12.1. High Bandwidth Does Not Eliminate Latency

A high-bandwidth link can still be slow for thousands of small requests if every request needs a round trip. For example, transferring 1 MB continuously can be fast, whereas fetching 1,000 objects of 1 KB via 1,000 sequential requests can spend significant waiting time.

Common techniques:

- Batch multiple independent requests.
- Keep connections alive and reuse sessions.
- Prefetch objects expected to be used.
- Use caches close to the application.
- Compress payloads if byte savings outweigh CPU cost.
- Limit concurrency to avoid overloading servers or networks.

### 12.2. Throughput and Latency Are Different Goals

Batching and concurrency can raise throughput while making an individual request wait longer. For interactive applications, tail latency can matter more than average throughput.

A system should report both:

- Throughput: MB/s, records/s, or requests/s.
- Latency: median, p95, p99, and slow outliers.
- Error/retry rate.
- CPU, network, memory, and device utilization.

## 13. Read and Write Asymmetry

Many simple models lump reads and writes into the same I/O type. On real devices, the two operations can have:

- Different bandwidth.
- Different latency.
- Different cache policies.
- Different synchronization and durability costs.
- Different impacts on the device and workload.

Data writes can be cached in RAM and appear complete to the application before becoming durable on the device. To guarantee data is stored durably, the application may need flush, fsync, or an equivalent sync mechanism. These operations can increase latency significantly.

### 13.1. Sequential and Random Writes

Sequential writes can be coalesced into large blocks, easily utilizing bandwidth. Small random writes can trigger many metadata updates or internal writes.

A log-structured algorithm can turn many small updates into sequential writes, trading off log management, garbage collection, and reclaiming old space.

### 13.2. Durability Is Part of the Specification

If an algorithm must guarantee that once success is reported data survives power loss, one cannot measure only time to write into the page cache. The completion boundary must be specified:

- Data copied into application buffer.
- Data accepted by kernel.
- Data written down to device.
- Metadata and data synchronized per durability requirements.

Each level has different costs and guarantees.

## 14. External Algorithms: Scan, Sort, and Join

When data exceeds RAM, algorithms should organize accesses in blocks.

### 14.1. Sequential Scan

A scan of \(N\) bytes with \(B\)-byte blocks requires roughly:

\[
\Theta\left(\frac NB\right)
\]

I/Os. This is usually an efficient access pattern because the device can read ahead and the application uses most data in each block.

### 14.2. External Sorting

If \(N\) elements do not fit in RAM:

1. Read memory-sized chunks.
2. Sort chunks in RAM.
3. Write each chunk as a sorted run.
4. Merge multiple runs using input and output buffers.

With \(M\) elements held in RAM and \(B\) elements per block, the multi-level merge pass count can be estimated by:

\[
\operatorname{Sort}(N)
=\Theta\left(
\frac NB\log_{M/B}\frac NB
\right)
\]

in the standard I/O model when parameters satisfy conditions to merge multiple runs. The formula shows that increasing memory \(M\) can reduce merge passes, while increasing block size \(B\) reduces block transfers.

### 14.3. Joining Two Sorted Files

If two files are sorted, we can read each file sequentially with buffers and write the output sequentially. Each record is examined once; I/Os scale with the sum of both file sizes divided by block size.

A join using random lookups for each record in the second file might perform fewer comparisons in some cases yet generate many small I/Os, worsening real-world runtime.

## 15. Ignoring Compression and Prefetching Can Distort Algorithm Decisions

Suppose two options exist:

- Option A reads fewer bytes yet accesses randomly and decodes each record individually.
- Option B reads more bytes yet accesses sequentially, uses block compression, and can prefetch.

Counting only logical bytes or operation counts might lead to choosing A mistakenly. Option B can be faster because of:

- Fewer I/O requests.
- Ability to pipeline reading and decompression.
- Better use of device bandwidth.
- Exploiting page cache and read-ahead.

Conversely, if only a tiny fraction of data is needed or CPU is already saturated, decompression and prefetching can make B slower.

There is no universal conclusion that compression is always good, or prefetching is always good. One must identify the bottleneck and measure representative workloads.

## 16. A Composite Cost Model

To compare designs, one can use an approximate time model:

\[
T_{\mathrm{total}}
=T_{\mathrm{CPU}}
+T_{\mathrm{I/O}}
+T_{\mathrm{wait}}
+T_{\mathrm{sync}}
+T_{\mathrm{overhead}}.
\]

Where:

- \(T_{\mathrm{CPU}}\): processing, compression, decompression, computation.
- \(T_{\mathrm{I/O}}\): byte transfer time and device service.
- \(T_{\mathrm{wait}}\): wait time due to latency or queues.
- \(T_{\mathrm{sync}}\): flush, sync, durability guarantees.
- \(T_{\mathrm{overhead}}\): allocation, copying, syscalls, metadata, and scheduling.

If stages overlap, real total time is not simply the sum of components. In a steady pipeline, throughput is typically bounded by the slowest stage; yet latency of one data unit still includes time passing through stages.

### 16.1. Distinguishing Latency and Throughput

Latency is the time for one request or unit of work to finish. Throughput is the number of requests or bytes processed per unit time.

A system can increase throughput by processing multiple requests concurrently without lowering individual request latency. Latency can even rise as queues grow longer.

Therefore, application goals must be identified before optimizing:

- Large batch processing: usually cares about throughput and total time.
- Interactive services: usually care about p95/p99 latency.
- Durable data writes: care about sync latency and durability guarantees.

## 17. Designing Reliable I/O Benchmarks

I/O performance measurement is easily skewed by caches, device state, and system load. A useful benchmark must clearly specify:

- Device, interface, and file system.
- File size and total data volume.
- Read/write block size.
- Sequential or random access pattern.
- Read/write ratio.
- Thread count and queue depth.
- Whether data is compressed, compression algorithm, and block size.
- Warm cache or cold cache under permitted testing methodology.
- Warm-up duration and number of repetitions.
- CPU, RAM, network bandwidth, and concurrent load level.

One should not report a single run. Repeat under reproducible conditions, record latency distributions, and explain outlier runs.

### 17.1. Warm Cache and Cold Cache

If a file was just read and remains in the page cache, the next read may pull most data from RAM. Measuring the second read and drawing conclusions about SSD speed is misleading.

Conversely, deliberately clearing caches or using direct I/O can produce a workload far removed from the real application. Choose measurement methods matching deployment behavior, not merely methods yielding desired numbers.

### 17.2. Measuring CPU and I/O Simultaneously

When benchmarking compression, decompression, or pipelines:

- Measure CPU utilization and CPU time.
- Measure bytes read/written.
- Measure actual throughput.
- Measure queue depth and wait times if tools support them.
- Monitor page faults and memory pressure.

If throughput fails to rise when increasing concurrency, the device, CPU, network, or memory may be saturated.

## 18. Interpreting Results by Bottleneck

Some common symptoms:

| Observation | Possibility to check |
|---|---|
| CPU near saturation, device idle | Compression/decompression or computation is the bottleneck |
| Device saturated, CPU idle | I/O bandwidth or request rate is the bottleneck |
| Low throughput, high per-request latency | Random access, insufficient concurrency, or many round trips |
| Low throughput, neither CPU nor device saturated | Locks, copies, syscalls, sync waits, or configuration |
| Speed drops after sustained writes | Write cache full, garbage collection, thermal throttling, or write amplification |
| Subsequent run markedly faster | Warm cache or data already prefetched |
| Compression reduces bytes without reducing time | Decompression CPU or other overhead dominates |

These are diagnostic hypotheses, not definitive conclusions. Further measurement is needed to pinpoint causes.

## 19. Choosing Block Size

Block size \(B\) affects:

- Number of I/O requests.
- Amount of wasted read data.
- Buffer sizes.
- Compressibility.
- Latency of one unit of work.
- Parallelism level.

Overly small blocks can increase call counts and request overhead. Overly large blocks can increase unnecessary data, increase memory, and delay processing until a block fills.

A practical process is testing several power-of-two block sizes, such as 4 KiB, 16 KiB, 64 KiB, 256 KiB, and measuring throughput, latency, and memory on representative workloads. This is a way to find a good operating region, not a rule that one size is always optimal.

## 20. Compression and Prefetching in a Pipeline

A pipeline can consist of:

1. Reading compressed blocks from the device.
2. Decompressing into a second buffer.
3. Processing decompressed data.
4. Optionally compressing results and writing out.

If each stage has its own worker and bounded buffers, stages can run concurrently. Steady-state throughput is bounded by the slowest stage:

\[
R_{\mathrm{pipeline}}\le
\min(R_{\mathrm{read}},R_{\mathrm{decompress}},R_{\mathrm{compute}},R_{\mathrm{write}}).
\]

If input data is compressed in independent blocks, multiple blocks can be decompressed in parallel. If the compression format has cross-block state dependencies, parallelism may be restricted.

### 20.1. Backpressure

If decompression outpaces processing, the decompressed data buffer can fill up. Then the read/decompress layer must pause to avoid exhausting RAM. Backpressure mechanisms regulate rates between stages.

Unbounded buffers can cause a pipeline to prefetch too deeply, holding excessive data in RAM and degrading whole-system performance.

### 20.2. Errors and Cancellation

Pipelines must handle cases of:

- Read errors or short reads.
- Corrupted compressed blocks.
- User task cancellation.
- Write failures after partial output was produced.
- Abnormal worker termination.

Cancellation must propagate backward to avoid continuing to prefetch or decompress unneeded data.

## 21. Device Characteristics Change Over Time

Performance is not a fixed constant of a device model. It can vary due to:

- Load from other processes.
- Cache and queue states.
- Free space on SSD.
- Temperature and thermal throttling.
- Garbage collection and wear leveling.
- File system fragmentation level.
- Network, routing, and server load.
- Power-saving modes or power limits.

Therefore, a single measured throughput number should not be treated as an invariant constant in an analytical model. Use ranges, percentiles, or load scenarios instead.

## 22. When Can Compression, Prefetching, or Device Details Be Ignored?

A simple model remains useful when:

- Data fits in RAM and accesses occur mainly in internal memory.
- The algorithm only needs to compare growth rates, not predict absolute times.
- Compared options have the same I/O pattern and same data format.
- I/O cost is clearly much smaller than CPU cost.
- The goal is proving a device-independent bound on block transfers.

Even when omitting those factors, state the model scope clearly. If two algorithms have different access patterns, or one uses compression while the other does not, omitting them can reverse the choice ranking.

## 23. Selection and Optimization Process

When an algorithm processes large data, one can follow this sequence:

1. Identify which tier data resides in: RAM, SSD, HDD, or network.
2. Measure logical data size and physical data size.
3. Identify access pattern: sequential, random, clustered, or repeated.
4. Measure I/O requests, bytes, latency, and throughput.
5. Check warm/cold cache and page cache effects.
6. Evaluate compression: compression ratio, decompression speed, and temporary memory.
7. Evaluate prefetching: prediction accuracy, wasted reads, and queue depth.
8. Select suitable block size and buffer count.
9. Account separately for read, processing, write, and sync costs.
10. Re-measure under conditions close to deployment.
11. Keep safe behavior when memory or devices are overloaded.

Do not optimize one tier independently if that change shifts the bottleneck to another tier. For example, stronger compression may cut I/O yet saturate CPU; higher concurrency may boost throughput yet worsen p99 latency.

## 24. Example Analysis of a Large Data Scan Task

Suppose we need to sum a numeric field in a 100 GB data file. There are two options:

**Option A:** randomly read individual records, decode separately, and update the sum.

**Option B:** sequentially read compressed blocks, prefetch the next block while decompressing and summing the current block.

Analysis:

- A can generate huge numbers of small requests and repeat latency.
- B reduces request counts with large blocks, utilizes read-ahead, and cuts bytes transferred via compression.
- B needs decompression CPU and RAM for buffers.
- If the file has only one needed field yet the compression format requires decompressing entire blocks, B may process excess data.
- If CPU is slower than I/O, compression may yield no net benefit.

To decide, measure read, decompression, processing, and total times; also check whether caches or devices are shared with other processes.

## 25. Common Mistakes

- **Counting only CPU operations.** Millions of small I/O requests can be missed.
- **Equating one logical read with one device read.** Page cache and read-ahead can alter physical access counts.
- **Assuming all I/Os have equal cost.** Sequential, random, read, write, and sync have different characteristics.
- **Assuming compression always speeds things up.** Byte savings can be offset by decompression CPU.
- **Looking only at compression ratio.** Decompression speed, block size, and random-access capability must be considered.
- **Prefetching too deeply.** Can read unused data, consume RAM, and evict useful cache lines.
- **Ignoring buffer cost.** Many buffers can reduce memory available for data and caches.
- **Evaluating SSDs like HDDs.** No mechanical seek, yet latency, queue depth, and write amplification still matter.
- **Evaluating HDDs like SSDs.** Small random accesses can suffer huge penalties from seeks and rotational latency.
- **Using peak device bandwidth as application speed.** Workload, concurrency, block size, and other load alter throughput.
- **Measuring warm cache and concluding about the device.** Data may be served from RAM.
- **Ignoring durability.** Writing to the page cache does not mean data is durable on the device.
- **Reporting only throughput.** Interactive services also require p95/p99 latency.
- **Optimizing multithreading without measuring queues.** Excessive concurrency can raise latency and overload the system.
- **Failing to verify correctness when reordering I/O.** Batching, sorting, or asynchronous processing must preserve semantics and required ordering.

## 26. Self-Check Exercises

**Question 1.** In the I/O model, roughly how many block transfers does sequentially scanning \(N\) elements in blocks of size \(B\) require?

**Answer:** \(\Theta(1+N/B)\) I/Os.

**Question 2.** Data compression reduces which quantity and increases which costs?

**Answer:** Compression reduces bytes that must be read, written, or transferred; in return it requires CPU and temporary memory to compress/decompress.

**Question 3.** When is compression usually beneficial?

**Answer:** When saved I/O time exceeds compression/decompression cost, especially when the system is I/O-bandwidth-bound.

**Question 4.** What is the primary goal of prefetching?

**Answer:** Requesting data before it is needed to hide latency and overlap I/O with processing.

**Question 5.** Why can overly deep prefetching cause harm?

**Answer:** It can read unused data, consume RAM, contend for bandwidth, and evict useful data from cache.

**Question 6.** Why are HDDs usually more sensitive to random access than SSDs?

**Answer:** HDDs must move read heads and wait for data regions to rotate into position; SSDs lack that mechanical mechanism, though random accesses still incur command and device costs.

**Question 7.** How does throughput differ from latency?

**Answer:** Throughput measures work completed per unit time; latency measures time to complete one request or unit of work.

**Question 8.** Why is an application-level successful write not necessarily durable?

**Answer:** Data may reside only in a buffer or page cache; appropriate flush/sync mechanisms are needed to satisfy durability requirements.

---

I/O analysis must examine block transfers, bytes, latency, and bandwidth instead of counting only CPU operations. Compression can cut transferred data volume while adding decompression cost; prefetching and buffering can hide latency yet also cause wasted reads and memory pressure. HDD, SSD/NVMe, and networked storage differ in sequential access, random access, concurrency, and durable writes. An effective design must choose block size, prefetch depth, compression format, and parallelism according to the workload, then measure both throughput and latency under representative conditions. Simple I/O models remain useful for proving block transfer counts, but should not be used as absolute runtime predictors when ignoring caches, compression, devices, and synchronization.
