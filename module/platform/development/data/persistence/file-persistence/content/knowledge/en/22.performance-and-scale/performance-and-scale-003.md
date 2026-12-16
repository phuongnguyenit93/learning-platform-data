# Evaluating the Impact of Buffers and OS-Cached Data

File read/write performance depends on more than the speed of the storage device. Data can pass through several buffering layers: application-managed buffers, application-held data or object caches, the operating system's page cache, and caches inside the storage device. A fast read may happen because data is already in RAM, not because the disk can sustain that speed. A write completing at the Java API layer is also not guaranteed to be durable on the device.

To evaluate performance accurately, you must distinguish which layer holds the data, which layer reduces system calls, which layer services page faults, and which layer governs durability. The same program may run fast on a second read because the OS page cache is warm, yet much slower after a reboot or when the working set exceeds RAM. Larger buffers are also not always faster: they can reduce read calls while increasing memory consumption, latency, and copy overhead.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module: designing durable file-based persistence in Java using `Path`, `Files`, record formats, and directory layouts. Evaluating buffers and OS caching must go hand in hand with sequential/random reads, the page cache, durable writes, `force`, concurrency, memory pressure, and benchmarking on the deployment filesystem.

After this lesson, learners can:

- Distinguish application buffers, application data caches, the OS page cache, and device caches.
- Explain why first reads and subsequent reads take different amounts of time.
- Evaluate the impact of buffer sizes and data access patterns.
- Compare `BufferedInputStream`, `BufferedOutputStream`, and `FileChannel`.
- Understand that a direct `ByteBuffer` does not mean direct I/O bypassing the page cache.
- Distinguish `flush`, `close`, and `force` in terms of durability.
- Identify dirty pages, writeback, and cache limits during power loss.
- Design benchmarks distinguishing cold-cache and warm-cache runs.
- Measure throughput, latency, CPU, page faults, I/O, and memory.
- Select buffer and caching strategies based on real workloads.

## 1. Buffering Layers in the Data Path

A read operation may traverse multiple layers:

    Application
      |
      +-- Application data cache (parsed objects/records)
      |
      +-- Application I/O buffer (byte[] / ByteBuffer)
      |
      +-- Java I/O or NIO
      |
      +-- OS page cache
      |
      +-- Storage controller / device cache
      |
      +-- Storage device

Not every path uses every layer in the same way. For instance, if the application finds a record in a `Map` cache, it may skip the filesystem completely. If the application reads through `BufferedInputStream`, bytes might already reside in the Java buffer. If the Java buffer is empty but the OS page cache already holds the page, the next read avoids fetching from the device.

When analyzing performance, always ask which layer served the data. Otherwise, it is easy to compare a cold-cache read against a warm-cache read and draw wrong conclusions about code changes.

## 2. Distinguishing Four Concepts Commonly Lumped Together as Cache

| Layer | What Is Held | Managed By | Example |
| --- | --- | --- | --- |
| Application data cache | Parsed objects, records, or query results | Application | Map from ID to `Customer` |
| Application I/O buffer | Bytes pending read/write or pre-read | Java library/application | `BufferedInputStream`, `ByteBuffer` |
| OS page cache | File content pages cached by the OS | Kernel | File data pages |
| Device/controller cache | Data and I/O commands being processed or cached by hardware | Storage device/controller | DRAM cache on SSD/HDD |

These layers may hold related data simultaneously, yet they have different semantics. An application data cache may retain a stale object even after the file changes. An application buffer mainly coalesces bytes to reduce overhead. The OS page cache holds shared file pages per OS mechanisms. The device cache sits below the filesystem and follows its own flush policies.

Do not call every memory region "page cache." A Java buffer does not automatically become the OS page cache, and a direct buffer does not mean data goes straight to disk.

## 3. Application Data Cache vs. I/O Buffer

An application data cache holds data at the semantic level:

- Deserialized objects.
- Parsed records.
- Key-based query results.
- Computed metadata.

For example, an application keeps `Customer` with ID 42 in a `ConcurrentHashMap`. The next query can return that object without reading the file.

An I/O buffer holds raw bytes:

- `BufferedInputStream` holds bytes pre-read from an underlying stream.
- `BufferedOutputStream` holds bytes not yet forwarded to the underlying stream.
- `ByteBuffer` holds byte regions being read or written by code.

These two cache types serve different goals. Data caches reduce both I/O and parsing; I/O buffers reduce read/write call counts and coalesce byte operations. Data caches require invalidation/versioning policies to prevent stale reads. I/O buffers require flush rules and lifecycle management.

## 4. What Is the OS Page Cache?

The OS page cache is the operating system mechanism that retains file contents in memory so subsequent accesses do not need to re-read from the device. For standard file I/O on many operating systems, file data is cached through this mechanism.

When an application reads a file region:

1. The kernel checks whether the corresponding page is already in the page cache.
2. If present, data can be served directly from RAM.
3. If absent, the OS issues a read to storage for the page.
4. The page is placed into the page cache and data is returned to the process.
5. Subsequent reads can reuse that page.

This is a conceptual model; exact details depend on the OS, filesystem, mount options, and I/O mode. The page cache can be shared across multiple processes accessing the same file, whereas an application data cache belongs strictly to application logic.

## 5. Cold Cache and Warm Cache

Cold-cache generally refers to a state where the relevant data is not yet available in the caches relevant to the measurement. Warm-cache refers to a state where the data was recently read or written and can be served from RAM.

Neither state is absolute:

- The application data cache may be cold while the OS page cache is warm.
- Java buffers may be empty while the OS page cache remains warm.
- The OS page cache may hold part of the working set, not the entire file.
- The device cache may be warm even when the OS page cache lacks the data.
- After a reboot, some caches are cleared, though storage controller caches may persist.

Therefore, benchmark reports must specify how the cache state was prepared, the dataset size, iteration counts, and what was measured. Do not label a run "cold-cache" merely because you allocated a new `ByteBuffer`.

## 6. Why Is the Second Read Often Faster?

Suppose an application reads a 500 MiB file twice:

- On the first pass, the OS may need to read many pages from storage.
- During that pass, those pages are populated into the page cache.
- On the second pass, many or all pages may already reside in RAM.

Duration on the second pass can drop dramatically even with zero changes to the Java code. If the file exceeds RAM or the system runs competing workloads, some pages may be evicted before the next read.

To measure device performance, you need cold runs or a working set large enough to avoid measuring only cache hits. To measure steady-state production application behavior, warm-cache may be the more relevant scenario. Measure both if both occur in practice.

## 7. BufferedInputStream and BufferedOutputStream

`BufferedInputStream` reads a block of bytes from the underlying stream into an internal buffer, then serves small `read` calls from that buffer. `BufferedOutputStream` accumulates small `write` calls and sends larger chunks downward when the buffer fills, when `flush()` is called, or when the stream closes.

Example:

    try (InputStream in = new BufferedInputStream(
            Files.newInputStream(path), 64 * 1024)) {
        byte[] buffer = new byte[16 * 1024];
        int count;
        while ((count = in.read(buffer)) != -1) {
            consume(buffer, count);
        }
    }

The outer 16 KiB buffer and inner 64 KiB buffer play different roles. You can use either or choose different sizes depending on the API and workload. Wrapping multiple buffer layers does not automatically increase speed; sometimes it only adds extra copies and memory overhead.

### 7.1. Read Buffering

Read buffers can:

- Reduce the number of `read` calls to the underlying stream.
- Pre-read multiple bytes when a parser reads one byte or small record at a time.
- Improve locality for sequential workloads.

For random offset access, `BufferedInputStream` can be poorly suited because streams maintain sequential positions. Positional reads on `FileChannel` or memory mapping can be easier to control.

### 7.2. Write Buffering

Write buffers coalesce many small writes into larger writes. However, data does not leave the application buffer until the buffer fills, flushes, or closes. If the process dies beforehand, data sitting in the Java buffer may be lost.

`BufferedOutputStream.close()` typically flushes the buffer to the underlying stream and then closes it. That is not equivalent to forcing data down to the storage device.

## 8. BufferedReader and BufferedWriter for Text Data

For text, `BufferedReader`/`BufferedWriter` add character-level buffering. They work with `Reader`/`Writer` to reduce small operations and charset conversion overhead.

Example:

    try (BufferedReader reader = Files.newBufferedReader(
            path, StandardCharsets.UTF_8)) {
        String line;
        while ((line = reader.readLine()) != null) {
            processLine(line);
        }
    }

`BufferedReader` handles characters and lines; it does not replace specifying encodings, bounding line lengths, or validating record formats. An excessively long line can still spike memory usage substantially.

For binary data, use `InputStream`/`OutputStream` or `FileChannel`/`ByteBuffer` rather than `Reader`/`Writer` to avoid unintended decoding/encoding.

## 9. FileChannel and ByteBuffer

`FileChannel` supports positional reads/writes, working directly with `ByteBuffer`, and calling `force`. It is useful when formats involve offsets, fixed records, or batch control.

Sequential read example with a direct buffer:

    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        ByteBuffer buffer = ByteBuffer.allocateDirect(256 * 1024);
        while (channel.read(buffer) != -1) {
            buffer.flip();
            consume(buffer);
            buffer.clear();
        }
    }

This simplified snippet assumes `consume` processes the entire buffer before `clear`. Production code must handle `read` returning `0`, retain trailing bytes of incomplete records, and avoid calling `clear` while the consumer still needs the data.

`allocateDirect()` allocates off-heap memory managed by the JVM. It does not mean opening the file with direct I/O or bypassing the OS page cache. A standard `FileChannel` can still use the OS page cache.

## 10. A Direct ByteBuffer Is Not Direct I/O

Two concepts are frequently confused:

- Direct `ByteBuffer`: a byte region allocated outside the Java heap per the NIO API.
- Direct I/O: an OS/filesystem I/O mode that can bypass or limit the page cache in its own specific way.

Java does not turn a normal `FileChannel` into direct I/O just because the buffer was created with `allocateDirect()`. Using direct I/O usually depends on specific APIs/providers or native libraries and carries strict alignment, size, and offset requirements.

Direct buffers can reduce some copies between the heap and native memory on certain I/O paths, but allocation/deallocation cost, native memory pressure, and GC cleaners still need consideration. Do not choose direct buffers merely because the name includes "direct."

## 11. How Does Buffer Size Affect Performance?

Small buffers:

- Use less memory.
- Can increase read/write call counts.
- Fit small records or many threads under tight memory budgets.

Large buffers:

- Can reduce system calls in sequential workloads.
- Can boost throughput when I/O requests would otherwise be too small.
- Increase memory per stream/thread.
- Can increase latency while waiting for the buffer to fill or copying data.
- Can degrade CPU cache efficiency and working-set behavior.

There is no single optimal buffer size for every application. Benchmark a sweep of sizes—such as 8 KiB, 32 KiB, 64 KiB, 256 KiB, and 1 MiB—against real workloads. These are test points, not fixed recommendations.

## 12. Impact of Access Patterns

| Access Pattern | Where Buffers/Caches Help | Risks |
| --- | --- | --- |
| Sequential, read once | Read-ahead and larger buffers can reduce overhead | Over-reading bytes if stopped early |
| Sequential, repeated reads | OS page cache can serve from RAM | Benchmarks only measure warm-cache |
| Random, small region | Keyed data cache or mapping can cut I/O | Sequential buffering reads excess data |
| Random, large working set | Page cache retains frequently used areas | Cache misses and page faults increase |
| Writing many small records | Buffered output coalesces writes | Data waits inside the app buffer |
| Large batch writes | Channels/large buffers reduce overhead | Requires force and memory management |

Buffers must match the access pattern. If an application performs 4 KiB random reads at scattered offsets, a 1 MiB sequential buffer causes read amplification. If an application scans files sequentially, a 1 KiB buffer creates excessive read calls.

## 13. OS Read-Ahead and Writeback

### 13.1. Read-Ahead

The OS can detect sequential access and pre-read upcoming pages into the page cache so data is already ready when the application continues reading.

Read-ahead is a kernel optimization; applications must not assume it is always enabled or uses a fixed size. Random access or offset jumps can make prediction inaccurate.

### 13.2. Writeback

When an application writes a file through normal I/O, data may be updated in the page cache first. Modified pages become dirty pages and are later flushed to storage by the kernel under its writeback policy.

Consequently, the return time of `write()` may mainly reflect acceptance into the cache rather than physical write completion. A benchmark that skips `force` or `fsync` relative to its durability goal may be measuring cache ingestion rate instead of durable write speed.

## 14. Flush, Close, and Force Are Not the Same

| Operation | Primary Scope | Does Not Guarantee |
| --- | --- | --- |
| `BufferedOutputStream.flush()` | Pushes bytes from Java buffer to underlying stream | Data is durable on the device |
| `OutputStream.close()` | Closes stream; usually flushes buffer before closing | Equivalent to `fsync` |
| `FileChannel.force(false)` | Requests syncing modified file content per provider | Syncing all directory metadata |
| `FileChannel.force(true)` | Requests syncing file content and metadata | Multi-file transactions or all directory entries |

If a record must be durable before reporting commit, use an appropriate protocol and call `force` at the commit boundary. When wrapping `FileOutputStream` in `BufferedOutputStream`, flush the Java buffer first, then synchronize the corresponding file descriptor/channel if durability requires it.

`FileChannel.force()` is specified for files accessed via a channel. For non-local storage, Java does not guarantee identical semantics to local devices. Verify behavior on the actual filesystem and provider.

## 15. Write Path and Completion Levels

Conceptually:

    Application byte buffer
          |
          | flush/write
          v
    OS page cache (dirty pages)
          |
          | writeback / force request
          v
    Storage stack and controller
          |
          v
    Persistent medium

Each layer can report completion at a different stage. The application must define what "written" means:

- Copied into a Java buffer?
- Accepted by the stream/channel?
- Sitting in the page cache?
- Forced via the API?
- Guaranteed across power loss under device and filesystem semantics?

Do not report "durable" if only the Java buffer was flushed. Likewise, do not promise stronger guarantees than the storage stack actually provides.

## 16. When Do Buffers Increase Latency?

Write buffers may wait until enough bytes accumulate before flushing. This improves throughput but lengthens the time from record creation to pushing bytes downward.

For example, a 1 MiB buffer in a workload writing only 2 KiB per second can hold data for a long time if the application does not flush at logical boundaries. Conversely, flushing after every byte forfeits batching benefits and multiplies system calls.

Choose a policy:

- Flush by batch size.
- Flush by maximum elapsed time.
- Flush at transaction end.
- Force at commit points per the durability contract.

`flush` and `force` have different costs. Do not call `force` after every byte unless business requirements demand it; nor delay `force` past the allowable data-loss window.

## 17. Application Caches and Stale Data

The OS page cache coordinates with the filesystem to manage file content. An application data cache, however, can hold parsed objects long after the underlying file has been replaced.

Example:

1. Process A reads generation 10 and caches object `Order 42`.
2. Process B publishes generation 11 with an updated `Order 42`.
3. Process A keeps serving the object cached from generation 10.

The OS page cache does not automatically invalidate objects inside Process A's `Map`. Applications need version/generation keys, intentional TTLs, notifications, or pointer re-reads to know whether cached entries remain valid.

When multiple processes share a store, tie cache versions to generation or record versions. Do not rely solely on file timestamps as a reliable invalidation mechanism.

## 18. Cache Coherence and Concurrent Writers

Multiple processes reading the same file may share the OS page cache, but that does not create transactions or guarantee a logically consistent snapshot while a writer modifies the file.

A reader might read a header before a writer updates it, then read the payload after the writer updates it. Cached data does not resolve this race.

To preserve consistency:

- Use immutable generations and pointers.
- Or use a shared locking protocol for readers and writers.
- Attach sequence/version numbers and checksums to records.
- Publish records only after a valid commit marker.
- Have readers verify versions before consuming data.

Caches optimize speed; synchronization protocols protect correctness. Both responsibilities must be designed explicitly.

## 19. Buffers and Memory Pressure

Each stream or channel may maintain its own buffers. With thousands of connections each holding a 1 MiB buffer, total memory can grow enough to trigger GC pressure or native memory pressure.

Compute a memory budget:

    total_buffer_memory
      = active_readers * read_buffer_size
      + active_writers * write_buffer_size
      + shared/application cache

This is only an estimate; object overhead, parser state, page cache, direct memory, and native structures add more.

Buffer pools can cut repeated allocation costs, provided they have hard bounds, clear ownership, and proper returns. Do not hoard large buffers indefinitely in `ThreadLocal` or caches just to avoid allocation.

The OS page cache is managed by the OS and can usually be reclaimed, yet it still competes for resources with heap, direct memory, and other workloads. Inside containers, memory limits can make reclaim and pressure behave differently than on bare-metal hosts.

## 20. Measuring Performance: What Must Be Recorded

A useful benchmark should record:

- Throughput (MiB/s or records/s).
- Median latency and percentiles such as p95/p99.
- CPU time and read/write call counts where measurable.
- Actual bytes read/written.
- Page faults, distinguishing major/minor if the platform exposes them.
- I/O throughput and queue depth.
- Heap, direct memory, RSS, and active buffer counts.
- Separate flush/force duration.
- Cache state and how data was prepared.

Do not measure only the total elapsed time of a loop. Where possible, break out file open, mapping, reading, parsing, flushing, and forcing so you know where costs sit.

## 21. Designing Cold-Cache and Warm-Cache Benchmarks

### 21.1. Warm-Cache

To measure warm-cache:

1. Pre-read the dataset one or more times.
2. Run the measured workload once caches are warm.
3. Keep the dataset and access pattern identical.
4. State clearly whether an application data cache is active or only the OS page cache.

Warm-cache generally reflects repeated workloads on long-running servers.

### 21.2. Cold-Cache

Cold-cache is harder to create and control. Starting a new process does not mean the OS page cache is cold. Opening a new `FileChannel` does not clear OS caches either.

Practical approximations:

- Use a dataset larger than RAM or larger than usable cache, where appropriate.
- Use distinct files/datasets across measurement rounds.
- Use an isolated benchmark environment with controlled OS cache management procedures.
- Reboot the machine in dedicated tests when true cold-start measurement is required.

Never run page-cache drop commands on production machines for benchmarking. Such operations impact the whole system and fail to mirror real workloads accurately.

If cache state cannot be controlled, label results "uncontrolled cache state" instead of calling them cold-cache.

## 22. Avoiding Skewed Benchmarks from JIT and Single Runs

Java involves JIT compilation, warm-up, and GC. A single measurement can be skewed by:

- Class loading.
- JIT compilation.
- Buffer allocation.
- GC pauses.
- OS page cache warming.
- Background writeback.
- Antivirus/indexers or background tasks.

Separate JVM warm-up from OS cache warm-up. JMH can be used for CPU/parsing logic or micro-level benchmarks, while end-to-end I/O requires controlling datasets, processes, cache states, and durability.

Run multiple iterations and multiple forks/processes when appropriate; report medians and percentiles, and record machine/JDK/filesystem configs. Do not discard slow runs without explaining why.

## 23. Java Example: Comparing Read Buffer Sizes

A simple harness can time file scans by buffer size. This is a coarse observation tool, not a replacement for proper benchmarking:

    static long scan(Path path, int bufferSize) throws IOException {
        byte[] buffer = new byte[bufferSize];
        long total = 0;
        try (InputStream in = new BufferedInputStream(
                Files.newInputStream(path), bufferSize)) {
            int count;
            while ((count = in.read(buffer)) != -1) {
                total += count;
            }
        }
        return total;
    }

Invoke the method across different sizes, verify `total` always matches expected data size, and measure repeatedly. Record the first pass separately from subsequent passes to observe warm-cache effects.

To avoid JIT/GC skew, place the harness inside a proper benchmark framework or run multiple independent processes. Never treat a single run on a developer laptop as a universal default buffer size.

## 24. Java Example: Reading with FileChannel and a Direct Buffer

    static long scanChannel(Path path, int bufferSize)
            throws IOException {
        long total = 0;
        ByteBuffer buffer = ByteBuffer.allocateDirect(bufferSize);

        try (FileChannel channel = FileChannel.open(
                path, StandardOpenOption.READ)) {
            while (true) {
                int count = channel.read(buffer);
                if (count < 0) {
                    break;
                }
                if (count == 0) {
                    continue;
                }
                total += count;
                buffer.clear();
            }
        }
        return total;
    }

This example assumes a regular file channel always makes progress when data remains. Production code should bound consecutive zero-byte reads to avoid busy loops on special providers. If a parser handles record framing, preserve leftover bytes between reads rather than clearing the entire buffer after each read.

Direct buffers should be benchmarked alongside heap buffers. They can reduce copies on some paths, but are neither inherently faster nor exempt from the OS page cache.

## 25. Measuring Durability Cost Separately

Write benchmarks should have at least two modes:

- Unforced write throughput: measures how fast the application pushes data through APIs and caches.
- Forced write throughput per commit batch: approximates the durability cost the application needs.

Example:

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {

        ByteBuffer buffer = ByteBuffer.wrap(payload);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
        channel.force(true);
    }

Time the write loop and `force` separately. If the application forces per transaction, the benchmark must mirror that exact cadence. If forcing per batch, record the batch size and crash data-loss window.

Never compare a benchmark with `force` against one without `force` to claim which buffer is faster. They measure two different levels of completion.

## 26. Observing the OS Page Cache in Deployment Environments

Operating system tools help inspect caching and I/O:

- Linux: tools such as `vmstat`, `iostat`, `pidstat`, or `perf` expose page faults, I/O, CPU, and system activity.
- Windows: Performance Monitor, Resource Monitor, and memory/I/O counters show cache, page faults, and throughput.
- Containers: inspect both cgroup/container limits and host metrics; a process's RSS does not reflect all shared page cache usage.

Counter names and interpretations vary by OS version. Record the tool, counter name, unit, and sampling interval. Do not directly compare metrics with different units or scopes.

## 27. Choosing Buffer and Cache Policies by Workload

A selection process:

1. Identify the access pattern: sequential, random, repeated, or batched.
2. Measure record sizes and request sizes.
3. Set a memory budget per reader/writer.
4. Pick several candidate buffer sizes.
5. Measure warm-cache and near-cold cache states.
6. Measure latency, throughput, CPU, and memory.
7. Measure `force` per the durability contract.
8. Test concurrency and large working sets.
9. Choose the configuration meeting both latency and memory budgets.

If the workload repeatedly reads the same records, an application data cache can outperform enlarging byte buffers. If scanning sequentially, I/O buffers and OS read-ahead may suffice. For random workloads on large files, consider indexes, data layouts, or mapping instead of merely enlarging buffers.

## 28. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling a new process cold-cache | OS page cache may still be warm | Define and control cache state |
| Enlarging buffers without measuring | Wastes memory, may increase latency | Benchmark across multiple sizes |
| Confusing direct `ByteBuffer` with direct I/O | Misunderstands the data path | Distinguish native buffers from OS I/O modes |
| Treating `flush` as durable | Loses data still in page cache | Use `force` per commit protocol |
| Treating `close` as `fsync` | Misjudges durability | Verify `force`/`sync` semantics |
| Benchmarking only warm-cache | Cold-start behavior unknown | Measure all relevant cache states |
| Benchmarking only cold-cache | Fails to reflect long-running servers | Measure warm-cache too |
| Skipping `force` in benchmarks | High throughput without matching guarantees | Measure write and `force` separately |
| Holding large buffers per thread | Memory pressure | Enforce budgets and bounded pools |
| Unversioned object caches | Returns stale data | Tie cache keys to generation/version |
| Comparing heap vs. direct once | Unstable conclusions | Repeat with warm-up and controlled environment |

## 29. Buffer and OS Cache Evaluation Checklist

- [ ] Distinguish application data cache and application I/O buffer.
- [ ] Identify where the OS page cache and device cache can affect measurements.
- [ ] Document access patterns and working set.
- [ ] Measure cold-cache, warm-cache, or state explicitly that cache state is uncontrolled.
- [ ] Test multiple buffer sizes rather than defaulting to the largest.
- [ ] Distinguish heap `ByteBuffer` and direct `ByteBuffer`.
- [ ] Do not call direct `ByteBuffer` direct I/O.
- [ ] Measure read/write and `force` separately.
- [ ] Define `flush`, `close`, and `force` per the durability contract.
- [ ] Monitor page faults, I/O, CPU, heap, direct memory, and RSS.
- [ ] Compute memory budgets based on concurrent reader/writer counts.
- [ ] Check for stale application caches when files/generations change.
- [ ] Run benchmarks on the actual target OS, JDK, and filesystem.
- [ ] Repeat measurements and report medians/percentiles.
- [ ] Never drop the page cache in production just to run a benchmark.

Application buffers and the OS page cache can both make reads and writes faster, but they operate at different layers. By distinguishing byte buffers, object caches, dirty pages, and device caches—and measuring both cold/warm states alongside `force` costs—developers can choose configurations suited to their workloads without accidentally trading durability or consistency for throughput.
