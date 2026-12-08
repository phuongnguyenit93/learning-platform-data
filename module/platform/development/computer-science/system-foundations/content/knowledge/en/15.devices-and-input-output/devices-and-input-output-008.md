# Queue Depth, Request Merging, and Device Request Scheduling

When a program reads or writes data, I/O requests are not necessarily processed by the device immediately in the exact order the program issued them. The OS, driver, and controller can hold multiple pending requests, merge adjacent requests, reorder execution, or dispatch multiple requests to the device simultaneously.

**Queue depth** describes the number of I/O requests residing in a queue or the number of outstanding requests at a layer along the I/O path. Sufficient queue depth keeps the device busy and exploits parallelism. However, excessive queue depth can force requests to wait longer, raise p95/p99 latency, consume memory, and cause resource contention.

**Request merging** combines requests with contiguous or compatible data ranges into larger requests. This reduces I/O command count and management overhead and can improve throughput. **I/O scheduling** decides the order in which requests are dispatched to balance throughput, latency, fairness, and data-ordering constraints.

This lesson traces a request's path from application to device; distinguishes queues in applications, kernel, drivers, and controllers; explains Little's Law, batching, and merging; compares HDD, SATA SSD, and NVMe; and presents FCFS, SSTF, SCAN, deadline, and modern schedulers. Learners will know how to interpret IOPS, throughput, latency, and queue depth, and design benchmarks to find configurations suited to a workload.

## 1. Path of an I/O Request

A file read call can traverse several layers before the device actually receives a command:

    Application
       |
       v
    read() / pread() / write() / async I/O
       |
       v
    VFS and filesystem
       |
       +----> Page cache (if cache hit)
       |
       v
    Block layer / I/O scheduler
       |
       v
    Device driver
       |
       v
    Controller / device queue
       |
       v
    SSD / HDD / NVMe device

This diagram is a conceptual model for block storage. Network, terminal, audio, and other devices follow their own I/O paths. For file I/O, a hit in the page cache can complete the request without issuing a read command down to the device.

### 1.1. From System Call to Block Request

The application calls read(), pread(), write(), or an asynchronous API. The kernel validates the descriptor, permissions, offset, and data range. The filesystem resolves which blocks or extents correspond to the file offset.

If data is absent from the page cache, the kernel creates block read requests. With buffered I/O, data passes through the page cache; with direct I/O, the path avoids the page cache subject to alignment conditions and filesystem semantics.

In Linux, the block layer typically works with structures such as bio and request:

- **bio:** describes part of an I/O operation across memory regions and sectors/blocks.
- **request:** the request unit that the block layer and driver can schedule, merge, or dispatch to the device.

This is a conceptual description; internal details depend on kernel version and device type.

### 1.2. Why Are There Multiple Queues?

A request can wait at several points:

- Queues inside the application or runtime.
- Queues in the filesystem or block layer.
- Queues inside the driver.
- Submission queues of the controller.
- Internal queues inside the device.

Queue depth must be tied to a specific layer. When a benchmark tool states iodepth=32, that normally describes the outstanding I/O count the job tries to maintain at the I/O engine layer; it does not guarantee the physical device always has exactly 32 commands executing.

## 2. What Is Queue Depth?

**Queue depth (QD)** is the number of requests waiting or actively being processed in a queue. In storage performance measurement, QD often refers to the number of outstanding I/Os at a layer or how many commands can concurrently be issued to a device.

Example:

    Producer submits requests
          |
          v
    +----------------------+
    | I/O queue             |
    | [R1][R2][R3][R4]      |  QD = 4
    +----------------------+
          |
          v
       Device
          |
          v
    Completion / result

When R1 completes, its slot can be reused for a new request. QD does not solely mean requests sitting idle waiting; it can include requests actively processed by the controller or device.

### 2.1. Queue Depth vs. Queue Length

In some tools, queue length refers to requests waiting in a specific queue, while queue depth refers to total outstanding requests or the maximum queue limit. Field names are not standardized across all systems.

When reading a metric, clarify:

- Is the queue measured at the application, kernel, driver, or device?
- Is the value an average, instantaneous reading, or configured cap?
- Does it count active requests?
- Does it count requests, commands, bios, or application-level I/O operations?

Never compare two QD values if measured at different layers or under different definitions.

### 2.2. Configured Queue Depth vs. Observed Queue Depth

A benchmark can configure a target number of outstanding I/Os. Yet actual QD can be lower because:

- The application does not generate enough requests.
- The I/O engine or API in use is synchronous.
- One request depends on the previous request's result.
- The kernel or driver imposes a cap.
- The device reports queue full or a command limit.
- Some requests are merged into larger requests.
- Completions are processed slowly or the job fails to submit new requests quickly enough.

Therefore, distinguish **configured QD** from **observed QD**.

## 3. Why Keep Multiple Outstanding I/Os?

Storage devices have finite latency. If an application sends one request and waits for completion before sending the next, the device may lack enough work to exploit parallel execution.

For example, an SSD can process multiple independent reads across multiple channels, dies, and queues. With only one outstanding command, many resources remain idle.

Multiple outstanding I/Os help:

- Keep the device busy while one command is in flight.
- Exploit parallelism across channels/dies or controller units.
- Merge and schedule requests for higher efficiency.
- Increase throughput when workloads supply enough independent requests.

However, high QD is not a goal in itself. It helps only while the device or I/O path has spare capacity and the application accepts the corresponding latency.

## 4. Little's Law and the Relationship Between QD, Throughput, and Latency

Little's Law relates the average number of items in a system, arrival/completion rate, and time spent in the system:

\[
L = \lambda W
\]

In an I/O context:

- \(L\): average number of outstanding I/Os.
- \(\lambda\): throughput in completed I/Os per second (IOPS).
- \(W\): average time an I/O spends in the system (latency in seconds).

Hence:

\[
\text{Average QD} \approx \text{IOPS} \times \text{Average latency}
\]

For example, if a device completes 20,000 IOPS with an average latency of 1 ms:

\[
L \approx 20{,}000 \times 0.001 = 20
\]

The system holds an average of roughly 20 outstanding I/Os across the measured scope.

This is a steady-state measurement identity using matching system boundaries and timing definitions. Never multiply application-layer IOPS by device-layer latency if the two metrics do not cover the same path.

### 4.1. Queue Depth Increases Throughput Up to a Point

At low QD, adding independent requests increases parallel command execution on the device. Throughput climbs as the device is better utilized.

Once resources saturate, raising QD further usually yields little throughput gain. Extra requests mostly wait longer in queues.

    Throughput
       ^
       |                 _________
       |             ___/
       |          __/
       |       __/
       |_____/
       +--------------------------> Queue depth
               saturation

This graph is strictly conceptual. Actual shapes depend on device, request size, read/write mix, and workload.

### 4.2. Queue Depth and Latency

As QD rises:

- Latency may drop initially if the device operates more efficiently and earlier queues were underfed.
- Latency generally rises as the device approaches saturation because requests queue longer.
- p95/p99 can climb faster than average latency during bursts of queue buildup.
- Excessive QD can trigger timeouts, retries, or tail latency exceeding SLOs.

Accordingly, a good operating point meets throughput targets within latency limits, rather than maximizing QD.

## 5. IOPS, Throughput, and Request Size

Two common metrics:

- **IOPS:** I/O operations completed per second.
- **Throughput:** amount of data transferred per second, typically in MB/s or GB/s.

Approximate relationship:

\[
\text{Throughput} \approx \text{IOPS} \times \text{Average I/O size}
\]

Examples:

- 100,000 IOPS with 4 KiB requests equals roughly 410 MB/s, or about 391 MiB/s.
- 10,000 IOPS with 1 MiB requests equals roughly 10 GiB/s, if the device and link can sustain that rate.

These numbers only illustrate units and are not device performance promises. Actual throughput is also bounded by bus, controller, filesystem, CPU, and workload.

### 5.1. Random I/O vs. Sequential I/O

Random I/O typically involves small requests at scattered addresses. Sequential I/O accesses contiguous regions with large or mergeable requests.

HDDs are heavily impacted by seek and rotational latency. SSDs lack mechanical read heads, yet still face limits across channels, dies, controller, FTL, and garbage collection.

### 5.2. Read vs. Write

Reads and writes carry different costs:

- Reads may have to wait while data is located or read from media.
- Writes may be acknowledged once data enters a volatile write cache, depending on mode and durability settings.
- Small writes may be batched or handled via writeback.
- Flush/FUA may require the device to guarantee ordering or persistence.

Benchmarks must state the read/write mix and sync semantics; you cannot compare two numbers if one waits for durable media writes while the other only times writing into cache.

## 6. Queue Depth Across Device Types

### 6.1. HDD

HDDs have mechanical read/write heads, spinning platters, and positioning delays. Multiple outstanding requests let the controller or OS pick an order minimizing head movement.

However, overly deep queues starve important requests. For latency-sensitive workloads, schedulers may prioritize reads or aged requests.

### 6.2. SATA SSD and NCQ

SATA supports Native Command Queuing (NCQ), allowing a device to accept multiple outstanding commands and choose execution order within protocol limits. The maximum queue depth under SATA NCQ is typically 32 commands per device, though effective QD still depends on driver, controller, and workload.

SSDs use multiple internal channels and dies to execute in parallel. Independent requests help exploit that parallelism, though more commands do not guarantee linear throughput scaling.

### 6.3. NVMe

NVMe is designed for non-volatile memory connected over PCIe. The protocol supports multiple submission queues and completion queues, letting host and controller process many commands in parallel.

Key characteristics:

- Multiple queues can serve multiple CPU cores or workers.
- Submission queues hold commands sent by the host to the controller.
- Completion queues hold completion notifications.
- Queues can be mapped in host memory and updated via doorbell mechanisms.
- Interrupts or polling can be used to harvest completions, depending on configuration.

NVMe supports much larger queue depths than SATA NCQ, though protocol maximums do not mean a workload should run at maximum QD. Firmware, controller, namespace, driver, and application all play a part.

### 6.4. High-Level Comparison

| Device | Prominent latency source | Benefit of queues | Limits to note |
|---|---|---|---|
| HDD | Seek and rotational delay | Enables reordering to cut seeks | Mechanics and fairness |
| SATA SSD | Controller, NAND, FTL | Exploits channel/die parallelism | NCQ and controller limits |
| NVMe SSD | Controller, NAND, PCIe, FTL | Multi-queue and many outstanding commands | CPU, PCIe, firmware, NAND, and tail latency |

Do not conclude NVMe always needs high QD or HDDs always need the deepest queue possible. Choose QD based on workload and latency goals.

## 7. Request Merging

Request merging combines requests covering contiguous or compatible data ranges into a single larger request. The goal is cutting command count, CPU processing overhead, and improving transfer efficiency.

For example, an application or filesystem emits two requests:

    Request A: read sectors 100-107
    Request B: read sectors 108-115

If the two requests are compatible, the block layer can merge them into:

    Request AB: read sectors 100-115

The device receives one larger request instead of two small ones.

### 7.1. Why Does Request Merging Help?

- Cuts the number of commands and completions to manage.
- Cuts traversal overhead through the block layer, driver, and controller.
- Reduces state transitions or interrupts in some scenarios.
- Creates larger requests that can improve DMA and transfer efficiency.
- On HDDs, contiguous reads/writes reduce seeks between requests.
- On SSDs, larger requests can lower per-command overhead and utilize links better.

Merging does not necessarily reduce total bytes read or written. It mainly changes how operations are organized and dispatched.

### 7.2. Back Merge and Front Merge

Two common merge types:

- **Back merge:** the new request lies immediately after the existing request's data range.
- **Front merge:** the new request lies immediately before the existing request's data range.

Example:

    Existing request: [100 ........ 107]

    Back merge:
       new request    [108 .... 115]
       result         [100 ............ 115]

    Front merge:
       new request [92 ....... 99]
       result      [92 .............. 107]

The names indicate whether the new request attaches to the tail or head of the current request range.

### 7.3. Conditions for Merging

Two requests typically must:

- Target the same device or compatible block device range.
- Have contiguous or mergeable sector/offset ranges.
- Have compatible operation types, e.g., read with read or write with write.
- Match in flags, priority, integrity, encryption, and relevant I/O attributes.
- Stay within maximum request size or driver/device segment limits.
- Respect special boundaries such as zones, alignment, or device rules.

Not every adjacent request is merged. A difference in semantics or device constraints can force the block layer to keep them separate.

### 7.4. Merging vs. Batching

**Batching** groups multiple operations to submit or process in one wave. The operations can remain separate commands.

**Merging** combines multiple compatible I/O ranges into a single larger request.

For instance, an application might submit 16 read commands at once to raise queue depth; that is batching/outstanding concurrency. The block layer might merge two adjacent read commands into one request; that is merging.

Both techniques can appear along the same I/O path.

### 7.5. When Merging Is Unsuitable

- Requests target non-contiguous data regions.
- Requests carry incompatible flags or semantics.
- Merged request size would exceed limits.
- The device has zone boundaries or alignment requirements.
- Requests must preserve ordering or separate sync points.
- Waiting for additional requests to merge adds more latency than benefit.

A system may impose time limits or rules so requests are not delayed merely hoping for a merge.

## 8. What Is I/O Scheduling?

An I/O scheduler decides the dispatch order of requests when multiple requests are queued. A scheduler may weigh:

- Data location or sector order.
- How long a request has waited.
- Read vs. write.
- Priority or I/O class.
- Deadlines or latency targets.
- Fairness among processes or user groups.
- Request merge opportunities.

Goals depend on device and workload. On HDDs, cutting seeks can be critical. On SSDs/NVMe, lowering latency, sustaining parallelism, and preserving fairness can outweigh sorting by physical position.

### 8.1. FCFS (First Come, First Served)

FCFS serves requests in arrival order.

Advantages:

- Simple to implement and understand.
- Basic arrival-order fairness.
- Requires no knowledge of data location or cost estimation.

Limitations:

- Can generate excessive head movement on HDDs.
- Suboptimal throughput if requests jump between distant regions.
- A large or slow request can delay subsequent requests.

FCFS is a useful baseline, though not always the highest-performing choice.

### 8.2. SSTF (Shortest Seek Time First)

SSTF picks the request closest to the current head position to minimize total HDD head travel.

For example, if the head is at cylinder 50 with pending requests at 20, 52, and 90, SSTF picks 52 first because it is nearest.

Advantages:

- Reduces average seek distance compared to FCFS in many workloads.
- Can increase HDD throughput.

Limitations:

- Distant requests can starve if closer requests keep arriving.
- No fairness guarantee.
- Seek distance does not apply directly to SSDs the way it does to mechanical HDDs.

### 8.3. SCAN (Elevator Algorithm)

SCAN sweeps the head in one direction, servicing requests along the way. Upon reaching the end of the range, it reverses direction and continues.

    Cylinder: 0 ------------------------ 199
                         Head ->
    Requests:      20   55   80      140  180

    Direction:     0 -> 20 -> 55 -> 80 -> 140 -> 180 -> 199
    Then reverse to serve remaining requests.

SCAN is often called the elevator algorithm because its motion resembles an elevator visiting floors.

Advantages:

- Cuts seeks compared to random arrival order.
- Avoids some starvation cases of SSTF.
- More predictable behavior under steady load.

Limitations:

- Requests arriving right behind the head must wait nearly a full sweep.
- Traveling all the way to the boundary may be unnecessary if no requests sit there.

### 8.4. C-SCAN (Circular SCAN)

C-SCAN serves requests in only one direction. Upon reaching the end of the range, the head returns to the beginning and continues in the same direction.

Advantages:

- Wait times can be more uniform across locations than SCAN in some models.
- Avoids favoring middle regions through direction reversals.

Limitations:

- The return sweep serves no requests.
- Movement cost depends on request distribution and HDD geometry.

### 8.5. LOOK and C-LOOK

LOOK works like SCAN, except it travels only to the farthest pending request in the current direction before reversing, rather than going all the way to the physical boundary.

C-LOOK works like C-SCAN, except it jumps back only to the farthest request at the opposite end rather than traversing empty range ends.

SCAN/LOOK algorithms are textbook models for HDDs. Real HDD firmware may use more sophisticated algorithms informed by internal caches, geometry, and command sets.

## 9. Deadline Scheduling and Fairness

A scheduler that maximizes throughput can leave some requests waiting too long. For interactive or multi-tenant workloads, maximum wait times and fairness matter.

### 9.1. Deadline Scheduler

A deadline scheduler attaches expiration deadlines or wait-time bounds to requests. It can sort and batch requests by sector for efficiency while ensuring long-waiting requests get served before exceeding thresholds.

Conceptual model:

- Maintain queues sorted by sector for efficient ordering.
- Track request arrival times.
- Prioritize requests nearing their deadline or waiting too long.
- Interleave reads and writes to prevent starving one class.

A deadline here does not guarantee completion before an absolute wall-clock time. It is typically a scheduler policy bounding queue wait or setting priority, not a hard real-time guarantee.

### 9.2. Read and Write Fairness

A heavy writeback workload can flood queues with writes, while interactive applications need small, low-latency reads. Schedulers can prioritize reads or cap write batch durations to prevent read starvation.

Over-prioritizing reads can delay writes and let dirty pages pile up. Balance:

- Read latency.
- Write throughput.
- Age of old requests.
- Writeback volume and dirty cache buildup.
- Durability requirements.

### 9.3. Fairness Across Processes or Cgroups

Multiple processes can share one device. If one process maintains a very deep queue, it can monopolize the queue and stall other processes.

Schedulers or I/O control mechanisms can allocate time/resources by process, cgroup, or I/O class. Fairness may be measured by IOPS, bandwidth, latency, or shares; which metric to pick depends on the goal.

## 10. Why HDD Algorithms Do Not Port Directly to SSDs

SSTF, SCAN, and C-SCAN were built around mechanical HDD seek costs. SSDs lack moving heads over cylinders, so sorting by sector does not bring the same benefit.

SSDs still have complex internals:

- Logical block addresses map through a Flash Translation Layer (FTL).
- NAND is organized across channels, dies, planes, and blocks/pages.
- Writes may trigger garbage collection and wear leveling.
- Controllers can execute many commands in parallel.
- Some requests may contend for the same channel or die.

A host scheduler does not necessarily know physical FTL mappings. It must balance fairness, latency, queueing, and request merging without assuming adjacent sectors always sit side by side on NAND.

## 11. Multi-Queue Block I/O in Linux

Linux has a multi-queue block layer architecture commonly called blk-mq. Its goal is reducing contention on the I/O submission path and utilizing multiple CPU cores alongside multiple device hardware queues.

### 11.1. Why Is Multi-Queue Needed?

On multicore systems, a single shared queue becomes a contention hotspot:

- Multiple CPUs acquire locks to insert requests into one queue.
- Multiple workers contend to dequeue requests.
- A single queue-processing thread can become a bottleneck.
- NVMe devices have multiple hardware queues, which the host cannot fully exploit through a single submission funnel.

blk-mq organizes multiple software submission queues and maps them to one or more hardware dispatch queues depending on the driver/device.

### 11.2. Software Queues and Hardware Queues

High-level model:

    CPU 0 --> Software queue 0 --+
    CPU 1 --> Software queue 1 --+--> Hardware queue 0 --> Device
    CPU 2 --> Software queue 2 --+--> Hardware queue 1 --> Device
    CPU 3 --> Software queue 3 --+

Actual mapping depends on CPU count, hardware queue count, driver, and topology. Many software queues can map onto fewer hardware queues; one hardware queue can serve multiple CPUs.

### 11.3. Benefits

- Cuts lock contention across CPU cores.
- Boosts parallel I/O submission.
- Leverages NVMe multi-queue capabilities.
- Improves scalability as CPUs and I/O workers grow.
- Supports CPU-to-queue affinity to reduce cross-core data movement and completion overhead.

### 11.4. Multi-Queue Does Not Eliminate All Queues

blk-mq still has queues, request limits, and schedulers. Controllers and devices also retain internal queues. Multi-queue changes how requests are organized and distributed; it does not eliminate queueing.

## 12. Common I/O Schedulers in Linux

Available schedulers depend on kernel version, build config, block device type, and driver. Not every machine offers every scheduler.

### 12.1. none

none applies no complex I/O scheduling policy in the block layer. Requests are dispatched in the path and order received from upper layers/drivers.

This does not mean the device does no scheduling. The controller and firmware can still reorder or execute commands in their own way.

none can suit fast, multi-queue devices like NVMe when host scheduler overhead brings no clear benefit or when workloads/drivers manage queues appropriately.

### 12.2. mq-deadline

mq-deadline is a scheduler for multi-queue block devices. It aims to preserve request sorting efficiency while bounding wait times via deadlines across request groups, typically separating reads and writes.

General traits:

- Can sort requests by sector to improve locality.
- Tracks request age or deadlines.
- Prevents reads or writes from starving too long.
- Can batch requests to cut overhead.

mq-deadline is helpful when limiting starvation and balancing latency and read/write traffic on block devices. It is not a hard real-time scheduler.

### 12.3. Kyber

Kyber is a multi-queue scheduler geared toward latency control. It throttles outstanding request counts by I/O class and latency targets.

The idea is keeping enough requests in flight to utilize the device without pushing queue depth so high that latency spikes. Availability and tuning details depend on the kernel.

### 12.4. BFQ (Budget Fair Queueing)

BFQ focuses on fairness and bandwidth allocation among processes or I/O groups. The scheduler assigns budgets per queue so one heavy requester cannot monopolize the device.

BFQ is often considered on desktops or multi-process workloads where interactive responsiveness matters. Suitability varies by device and kernel; not every NVMe setup needs BFQ.

### 12.5. CFQ and History

CFQ (Completely Fair Queuing) was an older Linux scheduler used to share I/O fairly among processes. It belonged to the legacy single-queue block architecture and is no longer an option on modern kernels using blk-mq.

When reading older documentation or configs, distinguish CFQ from BFQ. BFQ is a separate scheduler with its own design and implementation path.

### 12.6. High-Level Comparison

| Scheduler | Focus | When it may fit |
|---|---|---|
| none | Minimize host scheduling overhead | Fast devices where driver/device handles queueing well |
| mq-deadline | Deadlines, anti-starvation, request sorting | Balancing read/write and bounding wait times |
| kyber | Throttle queues toward latency targets | Latency-sensitive workloads on multi-queue devices |
| BFQ | Fairness and budget allocation | Competing processes needing responsiveness |
| CFQ | Legacy fair scheduler | Mostly seen in older docs/kernels |

No scheduler is best for every workload. Measure on actual hardware and kernels with read/write mixes, request sizes, and QDs matching production.

## 13. Inspecting and Changing Schedulers on Linux

Linux typically exposes available schedulers via sysfs. Example:

~~~sh
cat /sys/block/nvme0n1/queue/scheduler
~~~

Output may show the active scheduler inside square brackets:

~~~text
[none] mq-deadline kyber bfq
~~~

This list is illustrative only. Different devices may show different options or only a single scheduler.

You can switch schedulers by writing the scheduler name to the file if permitted by the kernel and privileges:

~~~sh
echo mq-deadline | sudo tee /sys/block/sda/queue/scheduler
~~~

This illustrative command changes I/O behavior on the device immediately. Test only in lab environments or after assessing impact; never change it arbitrarily in production, as latency/throughput may degrade or live workloads may be disrupted.

### 13.1. Selected Queue Parameters

Depending on device and kernel, sysfs may expose:

- nr_requests: limit or parameter for request counts managed in certain queues.
- max_sectors_kb: limit on request size in sectors/kilobytes at a layer.
- read_ahead_kb: read-ahead size for the block device.
- nomerges: controls certain forms of request merging.
- rq_affinity: affects how completion processing is steered to CPUs.

Exact meanings and applicability can vary across kernels. Do not tune these parameters without knowing the driver, device, and queue layer they affect.

## 14. Queue Depth and NVMe Multi-Queue

NVMe defines submission queues (SQs) and completion queues (CQs). The host places commands into an SQ and notifies the controller via a doorbell. The controller processes commands and places completions into a CQ.

    Host memory
    +--------------------+
    | Submission Queue   | -- doorbell --> Controller
    +--------------------+                    |
                                               v
                                         NAND / media
                                               |
    +--------------------+                    |
    | Completion Queue   | <-- completion ----+
    +--------------------+

### 14.1. Submission Queues

An SQ holds command descriptors prepared by the host. Each command contains opcode, namespace, logical block address, block count, and other required fields.

### 14.2. Completion Queues

The controller writes a completion entry when a command finishes or reaches a reportable state. The host processes the completion and frees the slot for reuse.

### 14.3. Multiple Queues and CPU Affinity

NVMe can support many I/O queues so CPU cores submit and reap completions more independently. Drivers commonly map CPUs or hardware contexts to queues according to topology.

This cuts contention compared to one shared queue, though queue count and per-queue depth must still match the controller, CPUs, and workload.

### 14.4. Interrupts and Polling

Completions can be signaled via interrupts such as MSI-X, or polled by the host in certain modes.

- Interrupts spare the CPU from checking queues constantly when I/O is sparse.
- Polling can cut notification latency under continuous load at the cost of CPU cycles.
- Polling is not free; if QD is low or I/O is light, the CPU burns cycles checking with no new completions.

The choice depends on latency targets, CPU budgets, and load levels.

## 15. Synchronous, Asynchronous, and Generating Application-Layer Concurrency

Queue depth can grow only if the application or runtime keeps multiple I/Os outstanding. How APIs are called directly controls concurrency.

### 15.1. Synchronous I/O

With synchronous I/O, the calling thread normally waits for the operation's result before continuing:

    submit read A
         |
         v
      wait A
         |
         v
    submit read B
         |
         v
      wait B

A thread calling synchronously typically keeps only one request outstanding at a time. Multiple synchronous threads can create concurrency, at the expense of thread count and scheduling overhead.

### 15.2. Asynchronous I/O

With asynchronous I/O, the application submits one or more requests and moves on to other work. When requests finish, the application harvests completions via events, callbacks, or completion queues.

    submit A ----+
    submit B ----+----> I/O engine / kernel / device
    submit C ----+                 |
                                  v
                         completion A/B/C

Async I/O lets a single thread maintain many outstanding requests without spawning a thread per request.

### 15.3. io_uring and Linux AIO

Linux provides several asynchronous I/O mechanisms, including Linux AIO and io_uring. io_uring uses submission and completion queues shared between application and kernel to submit operations and collect results.

io_uring can cut syscalls and support batching, though effectiveness depends on I/O type, kernel version, filesystem, direct/buffered mode, and how the application uses the API. Do not assume every operation runs completely without entering the kernel or that every I/O shares identical semantics.

### 15.4. Queue Depth in fio

In fio, the iodepth parameter sets the target number of outstanding I/Os per job. Whether this takes effect depends on ioengine:

- Synchronous engines cannot keep many requests outstanding within one job, even with high iodepth.
- Asynchronous engines like io_uring or libaio can keep multiple requests in flight where supported.
- Total QD may approximate iodepth multiplied by job count, though request merging, driver caps, and scheduling alter the QD seen at the device.

When benchmarking, inspect fio's report for achieved queue depth, not just the configured setting.

## 16. Batching and Submission/Completion Amortization

Batching groups multiple operations into a single submission or completion pass. The goal is amortizing fixed per-operation overhead.

For example, instead of calling submit once per request:

    submit(R1)
    submit(R2)
    submit(R3)
    submit(R4)

The application can group:

    submit_batch(R1, R2, R3, R4)

If supported by the API, one call can submit multiple requests. Those requests may still remain separate commands at the device.

### 16.1. Benefits

- Fewer system calls or mode switches.
- Lower wakeup and event-handling costs.
- Higher outstanding I/O count.
- Better utilization of DMA and controller queues.
- Lower per-I/O overhead for small requests.

### 16.2. Latency Trade-Off

Applications may wait to fill a batch before submitting. If batch size is too large or batching timeouts too long, early requests wait longer.

For interactive systems, small batches or time-bounded flushes keep latency low. For high-throughput background jobs, larger batches can be more efficient.

### 16.3. Where Do Batching and Merging Occur?

Batching is usually coordinated by the application, runtime, or submission API. Merging can occur in the block layer or other layers upon detecting compatible I/O ranges. Both mechanisms complement each other:

1. Application submits multiple independent requests.
2. Kernel processes them in batches.
3. Block layer merges contiguous regions when conditions allow.
4. Driver dispatches commands to the device.

## 17. Backpressure and Bounding Queues

If a producer creates requests faster than the device can process them over sustained periods, queues grow. No finite queue depth enables a device to absorb infinite load.

**Backpressure** throttles request generation or submission when queues are full or latency crosses thresholds.

Common approaches:

- Cap outstanding requests per worker.
- Use semaphores or bounded queues in the application.
- Reduce in-flight batch counts.
- Pause producers when completions slow down.
- Enforce per-process or cgroup quotas.
- Reject or defer background work when the device is overloaded.

### 17.1. Why Are Unbounded Queues Dangerous?

- Memory consumption for requests and buffers climbs.
- Latency spikes as requests wait behind long queues.
- Interactive requests get stuck behind background traffic.
- Recovery after traffic bursts takes longer due to accumulated backlogs.
- Application timeouts can trigger retries, inflating the queue further.

A bounded queue creates a load-control checkpoint. When full, producers must wait or handle errors instead of inflating backlogs endlessly.

### 17.2. Queueing and Tail Latency

Average latency may look acceptable while a subset of requests waits much longer. Always monitor p95/p99 and queue wait times, especially for services with SLOs.

If high QD raises throughput negligibly while spiking p99, lower concurrency or separate workloads by priority class.

## 18. Write Ordering, Flush, FUA, and Durability

I/O schedulers may reorder requests for efficiency, yet must never break ordering and durability constraints required by applications/filesystems.

### 18.1. Volatile Write Caches

Many devices include write caches. When a write command completes, data may only reside in volatile cache, not yet durably written to media.

If an application needs durability, it must use appropriate sync APIs and mechanisms such as fsync/fdatasync or filesystem/database semantics. Details depend on OS and device.

### 18.2. Flush

A flush command instructs the device to push data from volatile write caches to non-volatile storage per the device's contract. Filesystems or the block layer may emit flushes at points requiring data ordering.

Flushes can reduce throughput because the device must finish prior writes before acknowledging. Never disable flushing just to boost benchmarks if the application requires data integrity.

### 18.3. FUA (Force Unit Access)

FUA is a command flag or mechanism requiring data to be written to durable media before the command reports completion, per supported protocol/device semantics.

Flush and FUA are used differently. The filesystem/driver decides how to map durability requests onto specific commands.

### 18.4. Barriers and Ordering

Some operations require strict ordering: data must be written before metadata or a commit record. The kernel and devices use ordering, flush, or FUA mechanisms to protect those boundaries.

Schedulers cannot arbitrarily reorder across these ordering constraints. I/O optimization must preserve data semantics, not just maximize IOPS.

## 19. Writeback, Dirty Pages, and I/O Bursts

With buffered writes, applications write into the page cache and receive return before data hits storage. The kernel marks pages dirty and writes them out later per writeback policies.

This creates two distinct rates:

- The rate the application inserts data into the page cache.
- The rate the device writes data durably to storage.

If an application writes faster than writeback can drain over time, dirty pages accumulate. The kernel may throttle writers to pace ingestion.

### 19.1. Writeback Batching

The kernel can group multiple dirty pages into larger requests or cluster requests by data region. This cuts overhead and improves sequential writes.

### 19.2. Bursts and Latency

A massive writeback burst can saturate queues and inflate read latency. I/O schedulers, cgroup controls, and writeback tuning can help balance traffic, depending on workload.

Write benchmarks must distinguish:

- Time for the write syscall to return.
- Time for data to leave the page cache.
- Time for flush/fsync to complete and confirm durability.

These three measurements answer different performance questions.

## 20. Measuring I/O Performance

Do not look at a single IOPS number alone. Measure throughput, latency, queue depth, and error rates together on the same workload.

### 20.1. IOPS

IOPS is completed I/O operations per second. IOPS depends on:

- Request size.
- Random vs. sequential access.
- Read/write mix.
- Queue depth.
- Job count and concurrency.
- Direct vs. buffered I/O.
- Cache state and durability semantics.

A device may achieve high IOPS at 4 KiB requests yet lower throughput than a 1 MiB workload.

### 20.2. Throughput

Throughput measures bytes read/written per second. It matters for streaming workloads, backups, media processing, and sequential transfers.

When comparing, specify units clearly:

- MB/s in decimal: 1 MB = 1,000,000 bytes.
- MiB/s in binary: 1 MiB = 1,048,576 bytes.

Some tools display "MB/s" with differing conventions. Avoid comparing numbers unless units match.

### 20.3. Latency

Latency is the duration from when a request is issued at a measurement point until it completes at that same point. Different layers have different latencies:

- Application latency: time the application waits on the API.
- Filesystem/block latency: time spent traversing kernel/block layers.
- Device service latency: time the device spends servicing the command as measured by tools.

Latency should be reported by percentiles:

- p50: half of requests have latency at or below this value.
- p95: 95% of requests have latency at or below this value.
- p99: 99% of requests have latency at or below this value.
- Maximum: slowest request in the sample, sensitive to outliers.

Average latency can mask a small group of severely delayed requests. For interactive services, p95/p99 usually matter more than the average.

### 20.4. Queue Depth and Queue Wait

Average QD reflects system concurrency. Queue wait reveals how long requests wait before being serviced by the device or next layer.

If QD rises while throughput plateaus and latency climbs, the system is likely saturated. If both QD and throughput are low, the application may not be submitting enough concurrent requests or may be serially dependent.

### 20.5. Utilization

%util in several Linux tools reports the fraction of time the device had active I/O per the tool/kernel's definition. On multi-queue or NVMe devices, %util near 100% does not necessarily mean total device capacity is exhausted.

Combine utilization with IOPS, throughput, await/latency, queue size, and hardware counters when available.

## 21. Observation Tools on Linux

### 21.1. iostat

Command:

~~~sh
iostat -x 1
~~~

Commonly tracked fields:

- r/s, w/s: read/write requests per second as aggregated by the tool.
- rkB/s, wkB/s: data read/written per second.
- await: average request wait time per iostat's definition.
- aqu-sz: average queue length over the interval.
- %util: time the device had active I/O per the tool's definition.

Column names and exact meanings vary with sysstat and kernel versions. On multi-queue NVMe, do not treat %util as the sole definitive saturation indicator.

### 21.2. /proc/diskstats

~~~sh
cat /proc/diskstats
~~~

The kernel exports per-block-device I/O statistics. Fields include completed reads/writes, sectors, I/O durations, and queueing metrics. Consult the matching kernel documentation to decode exact field positions.

### 21.3. fio

fio is an I/O workload generator allowing configuration of request size, read/write mix, access pattern, job count, engine, and queue depth.

Example 4 KiB random read benchmark on a pre-created test file:

~~~sh
fio --name=randread-q16 \
  --filename=./fio-testfile \
  --size=1G \
  --rw=randread \
  --bs=4k \
  --ioengine=io_uring \
  --direct=1 \
  --iodepth=16 \
  --numjobs=1 \
  --runtime=60 \
  --time_based \
  --group_reporting
~~~

In this example:

- randread generates random read accesses.
- bs=4k selects a 4 KiB block size.
- io_uring selects the asynchronous engine where supported on Linux.
- direct=1 uses direct I/O, avoiding the page cache per filesystem O_DIRECT conditions.
- iodepth=16 targets 16 outstanding I/Os for the job.
- runtime=60 runs a time-based workload for 60 seconds.

If io_uring is unavailable, choose a supported engine and note the engine when comparing. With synchronous engines, raising iodepth may not create expected concurrency.

### 21.4. Safely Creating a Test File

If no test file exists, create a dedicated file in a lab directory using fio:

~~~sh
fio --name=prepare-testfile \
  --filename=./fio-testfile \
  --size=1G \
  --rw=write \
  --bs=1M \
  --ioengine=io_uring \
  --direct=1 \
  --iodepth=8 \
  --numjobs=1 \
  --group_reporting
~~~

This command writes to fio-testfile in the current directory and will overwrite any existing file with that name. Use it only in disposable test directories. Never set filename to a raw block device like /dev/sda or /dev/nvme0n1; writing directly to a block device can destroy filesystems and data.

### 21.5. Sweeping Queue Depth

You can run the same workload at QD 1, 2, 4, 8, 16, and 32 while holding all other parameters fixed:

~~~sh
fio --name=randread-q1  --filename=./fio-testfile --size=1G --rw=randread --bs=4k --ioengine=io_uring --direct=1 --iodepth=1  --numjobs=1 --runtime=60 --time_based --group_reporting
fio --name=randread-q4  --filename=./fio-testfile --size=1G --rw=randread --bs=4k --ioengine=io_uring --direct=1 --iodepth=4  --numjobs=1 --runtime=60 --time_based --group_reporting
fio --name=randread-q16 --filename=./fio-testfile --size=1G --rw=randread --bs=4k --ioengine=io_uring --direct=1 --iodepth=16 --numjobs=1 --runtime=60 --time_based --group_reporting
fio --name=randread-q32 --filename=./fio-testfile --size=1G --rw=randread --bs=4k --ioengine=io_uring --direct=1 --iodepth=32 --numjobs=1 --runtime=60 --time_based --group_reporting
~~~

These are illustrative configurations, not a recommendation to run QD 32. Inspect achieved QD in fio's output and avoid changing block size, job count, or engine at the same time in a single comparison.

### 21.6. Latency Logs and JSON

fio can export JSON output or latency histograms for analysis:

~~~sh
fio --name=randread \
  --filename=./fio-testfile \
  --size=1G \
  --rw=randread \
  --bs=4k \
  --ioengine=io_uring \
  --direct=1 \
  --iodepth=16 \
  --numjobs=1 \
  --runtime=60 \
  --time_based \
  --group_reporting \
  --output-format=json \
  --output=randread-q16.json
~~~

When saving output, use distinct filenames per configuration so comparison data is not overwritten.

## 22. Designing Controlled Benchmarks

I/O benchmarks are easily skewed by caching, writeback, actual queue depth, and background load. A sound procedure includes:

1. Record device, filesystem, kernel, driver, firmware, and free capacity.
2. Choose a workload representative of the real application.
3. Specify buffered vs. direct I/O.
4. Choose block size and random/sequential pattern.
5. Define read/write mix and durability requirements.
6. Run warm-up or prepare test data identically across runs.
7. Vary one factor at a time, such as queue depth.
8. Measure long enough for the device to reach steady state.
9. Repeat runs and compare median, p95, and p99.
10. Report throughput, IOPS, latency, QD, and utilization together.
11. Check CPU utilization, context switches, and memory pressure.
12. Archive benchmark configurations and results for reproducibility.

### 22.1. Buffered I/O vs. Direct I/O

Buffered I/O can satisfy reads from the page cache without touching the device, or buffer writes prior to writeback. It reflects real application paths in many cases, though it does not always isolate storage performance.

Direct I/O usually bypasses the page cache, yet still traverses the filesystem/block layer and imposes alignment rules. It does not bypass all controller or device caches.

The two modes answer different questions. Choose according to benchmark objective and document the mode explicitly.

### 22.2. Cache State and Test Datasets

If the dataset fits in RAM, buffered read benchmarks may measure mainly the page cache after the first pass. To measure the storage device, size the working set and select I/O modes accordingly.

Never run host-wide cache-drop commands on user-facing production machines just to benchmark. Use a lab system or direct I/O when appropriate.

### 22.3. Testing Write Durability

If the real workload calls fsync or requires durable commits, the benchmark must mirror those semantics. Measuring writes without flushing may report high throughput without measuring when data actually reaches persistence.

## 23. Interpreting Queue Depth Results

| Observed outcome | Hypothesis to investigate |
|---|---|
| QD rises, IOPS rises, latency stays steady | Device is exploiting additional parallelism |
| QD rises, IOPS stays flat, latency rises | Device or I/O path is saturated |
| Configured QD is high, observed QD is low | Synchronous engine, dependencies, or lower-layer limits |
| Sequential throughput exceeds random | Locality, request size, and merging are helping |
| High QD causes p99 to spike | Queue wait and tail latency are growing |
| Multiple jobs raise IOPS, single job does not | More concurrency needed or single job cannot submit fast enough |
| High CPU while device stays mostly idle | Submission/completion overhead, copying, filesystem, or lock contention |
| Device busy while throughput is low | Small requests, random access, media bottleneck, or write amplification |

These patterns generate diagnostic hypotheses rather than proving root cause on their own. Combine application, kernel, and device metrics.

## 24. Example: Calculating Target Queue Depth

Suppose a workload has an average latency of 2 ms and a target throughput of 15,000 IOPS. By Little's Law:

\[
QD_{\text{average}} \approx 15{,}000 \times 0.002 = 30
\]

In steady state, the system needs an average of about 30 outstanding I/Os across the same measurement scope to sustain that throughput and latency.

In another case, if measured average QD is 16 and average latency is 4 ms:

\[
IOPS \approx \frac{16}{0.004} = 4{,}000
\]

### 24.1. Do Not Use the Formula to Set QD Blindly

Little's Law describes a steady-state system's relationship. It does not guarantee that raising QD to 30 will automatically yield 15,000 IOPS at 2 ms latency.

If the device can sustain only 8,000 IOPS on that workload, adding more requests inflates queue wait. Throughput misses the target while latency worsens.

Use the formula to sanity-check consistency among measured QD, IOPS, and latency; use benchmarks to locate the real operating point.

## 25. Example: HDD Request Scheduling

Suppose an HDD head is at cylinder 50 and pending requests sit at:

    82, 170, 43, 140, 24, 16, 190

### 25.1. FCFS

FCFS serves in arrival order:

    50 -> 82 -> 170 -> 43 -> 140 -> 24 -> 16 -> 190

Total seek distance in the simple cylinder model:

\[
32 + 88 + 127 + 97 + 116 + 8 + 174 = 642
\]

### 25.2. SSTF

SSTF always picks the request closest to the current head position:

    50 -> 43 -> 24 -> 16 -> 82 -> 140 -> 170 -> 190

Total seek distance:

\[
7 + 19 + 8 + 66 + 58 + 30 + 20 = 208
\]

In this example, SSTF cuts total seek distance sharply compared to FCFS. Yet if requests keep arriving near the head, distant cylinder requests can suffer prolonged delays.

### 25.3. SCAN

Suppose the head is moving in the direction of increasing cylinders and the disk spans 0 to 199. SCAN serves requests ahead, reaches the boundary, and reverses:

    50 -> 82 -> 140 -> 170 -> 190 -> 199
       -> 43 -> 24 -> 16

Total distance in this model is 332 cylinders. Results depend on initial direction and assumed disk bounds.

### 25.4. Limitations of the Example

These calculations treat cylinders as a 1D linear axis for illustration. Modern HDDs use logical block addressing, firmware remapping, caches, and internal geometries not necessarily exposed. Real algorithms use different information than textbook physical cylinders.

## 26. Choosing Queue Depth and Scheduler by Workload

| Workload | Characteristics | Priorities |
|---|---|---|
| Interactive desktop | Many small, latency-sensitive requests | p95/p99, fairness, avoid deep queues |
| OLTP database | Small random I/O, many independent requests | IOPS, tail latency, durability, concurrency |
| Data warehouse | Large sequential scans | Throughput, request size, read-ahead |
| Backup/restore | Long read/write streams, high throughput | Batching, sequential merging, limit impact on other workloads |
| Multi-guest VM host | Many competing queues | Fairness across VMs, latency isolation, quotas |
| Log writer | Sequential writes, durable commits | Controlled batching, flush/FUA, commit latency |
| Multi-process HDD | Mechanical seeks and scattered requests | Request sorting, fairness, anti-starvation |
| Multi-tenant NVMe | Many cores and many queues | Multi-queue, CPU affinity, suitable QD, tail latency |

### 26.1. OLTP Databases

OLTP typically features many small, random, transaction-bound operations. Moderate QD lets the database maintain enough outstanding requests, while overly deep queues raise commit latency and hold transaction locks longer.

Benchmarks should mirror the read/write mix and fsync or durability semantics of the real database configuration.

### 26.2. Backups and Streaming

Backups usually read or write sequentially in large requests. Request merging and batching raise throughput, yet an overly deep backup job can hog the device and spike latency for databases or interactive apps.

Limiting concurrency, setting I/O priority, or scheduling backups during off-peak windows can be better than maximizing backup throughput alone.

### 26.3. Virtualization

A host running multiple VMs can have queues in the guest, host filesystem, block layer, and physical device. Guest queue depth does not equal physical device queue depth.

The hypervisor and host must distribute I/O across VMs, preventing one guest from flooding queues and starving others. Observe both in-guest latency and host-side latency.

## 27. Lab: Finding a Suitable Queue Depth

The goal is measuring relationships among QD, IOPS, throughput, and latency on a test file.

### Part A — Preparation

1. Use a lab machine or test device holding no critical data.
2. Create a dedicated file in a test directory; do not use a raw block device.
3. Record filesystem, kernel, driver, device, and free space.
4. Pick a 4 KiB random read or 128 KiB sequential read workload.
5. Select direct I/O or buffered I/O and keep it fixed across all comparisons.

### Part B — Sweep QD

1. Run QD 1 as a baseline.
2. Run QD 2, 4, 8, 16, and 32.
3. Keep job count, block size, engine, and runtime identical.
4. Record IOPS, throughput, average latency, p95/p99, and achieved depth.
5. Repeat measurements under comparable background load.

### Part C — Compare Schedulers

If the device and kernel support multiple schedulers:

1. Record the current scheduler.
2. Run the workload under the current setup.
3. In the lab environment, test another available scheduler.
4. Keep all workload parameters identical.
5. Compare throughput, latency, fairness, and CPU overhead.
6. Restore the original configuration afterward.

Never change schedulers in production based solely on short benchmark runs.

### Part D — Observe Merging

1. Run sequential reads with a small block size.
2. Observe request sizes or merge counters if exposed by tools/kernel.
3. Run random reads with the same block size.
4. Compare merge counts and throughput.
5. Explain why contiguous ranges offer more merge opportunities.

Observability of merging depends on tracepoints, kernel, and tools. There is no single portable metric across every system.

### Part E — Analysis

Answer:

- At which QD did throughput gains begin to level off?
- At which QD did p99 latency cross your target?
- Was configured QD close to observed QD?
- How did sequential and random runs differ in merging and request size?
- Which scheduler suited the workload goal?
- Were there signs of CPU, PCIe, memory, or device bottlenecks?

## 28. Troubleshooting Slow I/O

When an application reports slow I/O, do not immediately raise QD. Investigate systematically:

1. Determine whether the delay lies in the application, filesystem, block layer, or device.
2. Check cache hit/miss rates and buffered vs. direct I/O.
3. Measure IOPS, throughput, average latency, and p95/p99.
4. Inspect queue depth, queue wait, and outstanding requests.
5. Check request size, random vs. sequential pattern, and read/write mix.
6. Check whether requests can be merged.
7. Inspect CPU overhead, interrupts, context switches, and drivers.
8. Check device utilization, bandwidth, health, and device errors.
9. Check if competing workloads are saturating queues or bandwidth.
10. Test QD and scheduler adjustments in a controlled environment, changing one factor at a time.

If both throughput and QD are low, the application may not be issuing enough requests or may be blocked on dependencies. If QD and latency are high while throughput does not budge, the device or an intermediate layer is likely saturated.

## 29. Common Misconceptions

- **Configured queue depth is not observed queue depth.** Engine, kernel, driver, and device may cap or alter outstanding request counts.
- **Higher QD is not always faster.** Beyond saturation, requests mostly wait longer.
- **IOPS and throughput are not the same.** Request size determines bytes transferred per I/O.
- **Average latency hides tail latency.** Always inspect p95/p99.
- **Queue depth must be tied to its measurement layer.** Application QD does not necessarily equal controller QD.
- **Batching is not merging.** Batching groups submission timing; merging combines compatible I/O ranges.
- **Not all adjacent requests can merge.** Flags, alignment, limits, and ordering constraints can block merges.
- **SSTF can cause starvation.** Distant requests can be repeatedly bypassed.
- **SCAN/LOOK are mainly HDD models.** SSDs do not have comparable mechanical seeks.
- **NVMe multi-queue does not mean every queue is always full.** Application, driver, and controller govern actual concurrency.
- **none does not mean the device performs no scheduling.** Controller and firmware can still reorder commands.
- **%util near 100% does not always prove NVMe saturation.** Combine throughput, latency, and queue metrics.
- **Direct I/O does not bypass every cache.** It mainly avoids the page cache per platform semantics.
- **Write completion does not always equal durable data.** Account for write caches, flush, FUA, and fsync.
- **Retries can inflate queues further.** Enforce retry caps and deadlines.
- **Buffered read benchmarks may measure the page cache instead of storage.** Design working sets and I/O modes properly.

## 30. Self-Check

1. What is queue depth? Why must you specify which layer's queue is measured?
2. How do configured queue depth and observed queue depth differ?
3. How does Little's Law relate QD, IOPS, and latency?
4. Why can raising QD boost throughput initially yet increase latency once the device saturates?
5. How do IOPS and throughput differ, and how does request size link them?
6. How do HDD, SATA NCQ, and NVMe differ in queueing capabilities?
7. What is request merging? How do back merge and front merge differ?
8. Which conditions can prevent two adjacent requests from merging?
9. How does batching differ from merging?
10. How do FCFS, SSTF, SCAN, C-SCAN, and LOOK differ?
11. Why can SSTF cause starvation?
12. How does a deadline scheduler balance throughput and wait times?
13. What problem does blk-mq solve using software queues and hardware queues?
14. How do the goals of none, mq-deadline, kyber, and BFQ differ?
15. How do NVMe submission queues and completion queues work?
16. How does async I/O sustain many outstanding I/Os without one thread per request?
17. Why can unbounded queues inflate latency and exhaust resources?
18. How do flush, FUA, and fsync relate to durability?
19. Why must benchmarks distinguish buffered I/O from direct I/O?
20. When QD increases without IOPS rising while p99 climbs, what should you inspect?

Upon completing this lesson and lab, learners can trace an I/O request's path, explain queue depth via Little's Law, distinguish batching from request merging, choose algorithms/schedulers by device and workload, and measure IOPS, throughput, latency, and queueing to identify an operating point balancing performance, fairness, and data durability.
