# Fixed Costs, Per-Unit Costs, and the Benefits of Batch Processing

Every time a system performs work, it typically pays a startup or coordination overhead, even when the data volume is tiny. For example, sending a network request requires building the request, traversing the protocol stack, and waiting for a response; writing a database record may require validation, creating a transaction, and committing; reading a block may require scheduling I/O and accessing the device. When processing each unit individually, this shared overhead repeats many times.

**Batch processing** groups multiple units of work into a single processing step to share that common overhead. This lesson analyzes the relationship between **fixed cost**, **per-unit variable cost**, and **batch size**, explaining when batching improves performance and when it increases latency or resource consumption.

This lesson belongs to the **Performance** chapter of the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module. It connects system call costs, network transmission, caching, I/O, transactions, and throughput so you can evaluate system-wide performance rather than looking solely at the duration of a single operation.

After this lesson, you will be able to:

- Distinguish fixed cost, variable cost, and average cost per unit.
- Use a cost model to explain why grouping multiple units into a batch works.
- Calculate average cost and the break-even point of batching.
- Distinguish throughput, latency, and wait time spent accumulating a batch.
- Recognize the benefits and limits of batching in networking, storage, and databases.
- Choose batch sizes based on item count, payload size, and wait time.
- Design flushing, backpressure, retry, and error-handling mechanisms for batch systems.
- Measure whether batching actually improves performance.

## 1. Two Main Components of Processing Cost

When a system processes work, total cost generally consists of a portion paid each time processing starts and a portion that scales with the number of data units.

### 1.1. Fixed Cost

**Fixed cost** (or per-batch overhead) is a cost incurred once per call, transaction, transfer, or batch, relatively independent of the number of items inside the batch within a given operating range.

Examples:

- Establishing or acquiring a connection.
- System call overhead and switching between user mode and kernel mode.
- Packing protocol headers, sending a request, and waiting for one round trip.
- Starting a transaction, acquiring locks, or committing.
- Scheduling an I/O operation.
- Creating metadata or opening a file.

Fixed cost does not mean strictly constant under all conditions. A larger request might require extra allocations or packets; a larger transaction might hold locks longer. The model calls it "fixed" because this component stays nearly constant as item count varies within the analyzed batching regime.

In this lesson, "fixed cost" refers to per-call or per-batch overhead in a performance model. It differs from accounting fixed costs, such as server or hardware rent over a time period independent of record counts.

### 1.2. Per-Unit Variable Cost

**Variable cost** is the portion that grows with the number of units processed. If each record requires similar validation, transformation, and data writes, this cost can often be approximated by a per-record cost.

Examples:

- CPU cycles to validate and transform one record.
- Bytes to copy or transmit.
- Encryption, decryption, or compression work.
- Updating an index entry or data segment.
- Computing results for each element.

Per-unit variable cost can vary across data types. A tiny record and a huge record rarely cost the same; therefore, many systems must measure by bytes, operation type, or complexity rather than record count alone.

### 1.3. Total Cost Model

Let:

- F be the fixed cost for a single call or batch.
- v be the average variable cost per unit.
- n be the number of units processed.

Simple linear model:

$$
C(n) = F + n v
$$

Average cost per unit:

$$
\bar{C}(n) = \frac{C(n)}{n} = \frac{F}{n} + v
$$

As n increases, F/n is spread across more units. Variable cost v remains; batching does not eliminate the actual work required for each individual item.

### 1.4. Concrete Example

Suppose each service call has 10 ms of overhead, and processing each record takes 1 ms:

| Records in Batch | Fixed Cost | Record Processing Cost | Total Cost | Average per Record |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 10 ms | 1 ms | 11 ms | 11 ms |
| 2 | 10 ms | 2 ms | 12 ms | 6 ms |
| 5 | 10 ms | 5 ms | 15 ms | 3 ms |
| 10 | 10 ms | 10 ms | 20 ms | 2 ms |
| 100 | 10 ms | 100 ms | 110 ms | 1.1 ms |

Average cost asymptotically approaches 1 ms, the per-record variable cost. Total cost still grows with record count; what improves is the cost paid per record.

## 2. Why Can Per-Unit Processing Be Expensive?

Many systems have execution or communication boundaries. Every boundary crossing can incur setup, validation, context switching, scheduling, framing, or synchronization costs.

### 2.1. Operating System Call Overhead

Applications frequently issue system calls to read/write files, send socket data, or interact with devices. Each call may transition from user mode to kernel mode, validate arguments, update state, and return to user mode.

If a program writes one byte or small record per call, per-call overhead can dominate. Accumulating bytes into a buffer and writing once reduces system call frequency.

### 2.2. Network Communication Overhead

A network request can incur:

- Request construction and serialization.
- Socket and protocol processing.
- Round-trip delay and waiting for the response.
- Authentication, routing, logging, and server-side handling.

Sending 100 separate tiny requests repeats that coordination 100 times. A bulk API sending 100 items in one request shares that common overhead.

Batching does not eliminate network propagation delay or payload processing work. It reduces how often shared steps occur and can improve connection efficiency.

### 2.3. Transaction and Storage Overhead

In a database, a transaction may need initialization, constraint checking, locking, log writes, and committing. If every record runs in its own transaction, commit and log-sync overhead repeats constantly.

Grouping records into one transaction reduces commits and leverages group commit. However, larger transactions hold locks longer, generate larger uncommitted logs, and make rollbacks costlier.

### 2.4. Coordination Cost Can Exceed Work Cost

For tiny tasks, actual computation may take microseconds while API calls, synchronization, or round trips take far longer. This is where batching delivers the biggest gains.

If each item already requires heavy computation, fixed cost may be small relative to variable cost. Batching can still improve throughput via locality or vectorization, though average cost reductions from amortization will be smaller.

## 3. Amortization: Sharing Fixed Costs

**Amortization** spreads a shared cost across multiple units that use it. Grouping n units into a batch charges each unit an average of F/n of the fixed cost.

### 3.1. Comparing Single-Item vs. Batch Processing

Processing each unit separately gives a modeled total cost for n units of:

$$
C_{single}(n) = n(F_s + v_s)
$$

Processing together in one batch gives:

$$
C_{batch}(n) = F_b + n v_b
$$

Here F_s and v_s are costs for single-item processing, while F_b and v_b are fixed and variable costs for batch processing. The two v values can differ if batching enables loop optimization, better memory access, or vector processing.

Average costs:

$$
\bar{C}_{single} = F_s + v_s
$$

$$
\bar{C}_{batch}(n) = \frac{F_b}{n} + v_b
$$

Batching pays off in the cost model when:

$$
\frac{F_b}{n} + v_b < F_s + v_s
$$

When F_b is positive and batch variable cost is lower than single-item total cost, you can calculate the threshold n where batching becomes cheaper. Remember this model only compares costs under idealized assumptions; you must still account for wait time to form the batch and resource limits.

When the denominator is positive, the condition rewrites to:

$$
n > \frac{F_b}{F_s + v_s - v_b}
$$

If F_s + v_s - v_b is zero or negative, batching never achieves lower average cost than single-item processing under this model regardless of n. In that case, reduce v_b, reduce F_b, or revise the implementation before raising batch size.

### 3.2. Break-Even Calculation Example

Suppose:

- Each individual request incurs 2 ms overhead and 0.2 ms processing per record.
- A batch incurs 3 ms overhead and 0.2 ms processing per record.

With individual requests:

$$
\bar{C}_{single} = 2 + 0.2 = 2.2\text{ ms/record}
$$

With a batch of n records:

$$
\bar{C}_{batch}(n) = \frac{3}{n} + 0.2
$$

Batching lowers average cost when:

$$
\frac{3}{n} + 0.2 < 2.2
$$

$$
n > 1.5
$$

Since n is an integer, batches of 2 or more records already pay off in this simple model. At n = 100:

$$
\bar{C}_{batch}(100) = 0.03 + 0.2 = 0.23\text{ ms/record}
$$

Total batch cost is 23 ms for 100 records. Processing 100 individual requests sequentially under the same assumptions totals 220 ms. This is an idealized sequential comparison; if individual requests run in parallel, wall-clock duration may differ, though they may still incur more overhead, connections, and coordination pressure.

### 3.3. When Batching Does Not Help

Batching may fail to improve costs when:

- F is already negligible relative to v.
- Batching increases v via complex handling, extra copies, or poor memory locality.
- Large buffers must be allocated or extra serialization/deserialization layers added.
- Batching worsens lock contention, retries, or rollback overhead.
- The service already handles individual requests in parallel very efficiently.
- Large batches exceed payload, transaction, or device limits.

Models serve to estimate and form hypotheses. Always measure the real system to confirm.

## 4. Performance Benefits of Batching

Batching can deliver several benefits simultaneously. Not every system captures all of them; actual gains depend on workload, protocols, and hardware.

### 4.1. Fewer Fixed-Cost Invocations

One bulk send, one multi-record transaction, or one large buffer write shares API invocation, setup, validation, logging, and commit costs.

### 4.2. Higher Throughput

**Throughput** is work completed per unit of time, such as records/second, requests/second, or MB/second. Lowering per-record overhead enables the system to complete more records with the same resources.

Batching is especially effective when tiny-request overhead keeps CPUs busy coordinating instead of processing payloads.

### 4.3. Better Locality and Less Redundant Work

When processing contiguous elements in a buffer:

- Data can be read sequentially, making better use of CPU caches.
- Shared metadata or state can be computed once.
- Allocations and buffer copies can be reduced.
- Compilers can vectorize loops over homogeneous elements.
- Storage devices handle large or sequential I/O more efficiently than many small random I/Os.

Locality depends on data layout. Gathering scattered pointers into a batch does not automatically make data contiguous in memory.

### 4.4. Leveraging System Bulk Interfaces

Many systems offer bulk APIs to accept multiple items in one call:

| Domain | Individual Processing | Batch Processing |
| --- | --- | --- |
| Database | INSERT one row per transaction | INSERT multiple rows in one transaction |
| Network | One request per record | Bulk API carrying multiple records |
| File I/O | Writing many small buffers | Writing one large buffer or using vectored I/O |
| Logging | Flushing every log entry | Buffering entries before flushing |
| GPU | Copying or launching per element | Copying buffers and launching kernels over many elements |
| Message broker | Publishing each message with its own round trip | Batch publishing/consuming multiple messages |

Bulk APIs can optimize internally beyond looping over single-item APIs, but read contracts carefully for ordering, size limits, and error semantics.

## 5. Batching in CPU and Memory

At the CPU level, batching reduces loop overhead, boosts locality, and opens opportunities for vectorization.

### 5.1. Element-by-Element Processing

```c
for (size_t i = 0; i < n; ++i) {
    out[i] = input[i] * 2 + offset;
}
```

The loop runs one operation per element. Compilers can optimize and vectorize scalar code, depending on types, aliasing, alignment, and target architecture.

### 5.2. Block Processing

One approach splits arrays into blocks of size B:

```c
for (size_t base = 0; base < n; base += B) {
    size_t end = (base + B < n) ? base + B : n;
    for (size_t i = base; i < end; ++i) {
        out[i] = input[i] * 2 + offset;
    }
}
```

Blocking helps manage the working set, improve locality, and align with caches or vector units. However, if the compiler already generates optimal code for the flat loop, adding blocking may not speed things up. Choose B based on data sizes, caches, vector width, and the operation.

### 5.3. SIMD Processes Multiple Elements in One Instruction

SIMD (*Single Instruction, Multiple Data*) applies one instruction across multiple data lanes. Batching and SIMD complement each other: batching provides a sizable collection of elements, while vector instructions compute multiple elements per operation.

SIMD is not synonymous with batching. A batch can run with scalar instructions; a SIMD instruction can operate on a small vector without any application-level queues or batch APIs.

## 6. Batching in Networks and Distributed Systems

Network round trips often cost far more than processing a small record. Grouping multiple records into one request reduces network crossings and protocol overhead.

### 6.1. Bulk Request Example

Suppose a client needs to look up 100 product codes:

```text
Individual:
  request(code_1)
  request(code_2)
  ...
  request(code_100)

Batch:
  request_many([code_1, ..., code_100])
```

A bulk endpoint handles multiple codes in one request receipt, sharing authentication, header parsing, and round-trip latency. The server still looks up 100 items; batching trims shared overhead rather than turning 100 lookups into one.

### 6.2. Payload Limits and MTU

A large application batch is usually split into multiple TCP segments and IP packets according to MSS/MTU. Never assume one bulk request equals one network packet. Oversized payloads consume excess memory, stretch serialization times, hit reverse-proxy limits, or get rejected by APIs.

Batches should enforce limits on both record count and total byte size. One hundred tiny records and one hundred records holding large blobs carry vastly different costs.

### 6.3. Batching vs. Pipelining

Batching groups multiple units into one logical unit. Pipelining sends multiple requests without waiting for prior responses. Both can combine, yet they differ:

| Technique | Mechanism | Primary Benefit |
| --- | --- | --- |
| Batching | Packs multiple items into one processing unit | Shares per-call overhead |
| Pipelining | Keeps multiple requests in flight awaiting responses | Cuts idle time waiting on round trips |
| Concurrency | Processes multiple tasks with overlapping execution | Utilizes multiple cores or independent resources |

Batching increases per-request size; pipelining increases in-flight requests; concurrency increases overlapping work. Choose according to server and protocol limits.

## 7. Batching in Databases and Storage

### 7.1. Multiple Inserts in One Transaction

Suppose an application writes 1,000 events to a database:

```sql
BEGIN;
INSERT INTO events(id, payload) VALUES
  (1, '...'),
  (2, '...'),
  (3, '...');
COMMIT;
```

This abbreviated example illustrates a multi-row statement. Compared to 1,000 separate transactions, one batched transaction cuts commit and log-sync counts. The database can also optimize query plans and I/O across rows.

However, overly large batch transactions can:

- Hold locks longer, stalling other transactions.
- Generate huge WAL/undo logs.
- Increase rollback times on failure.
- Increase memory and buffer pool pressure.
- Cause checkpoint or replication spikes.

### 7.2. Group Commit

Some databases let multiple concurrent transactions share a single log flush. This is **group commit**: transactions keep separate logical commit boundaries, while physical WAL sync cost is amortized across transactions.

Group commit differs from merging all records into one giant transaction. It preserves per-transaction semantics while reducing physical disk flushes.

### 7.3. File Writes and I/O Coalescing

Combining small writes into larger buffers reduces system calls and improves sequential I/O efficiency. Interfaces like vectored I/O send multiple buffers in one call without copying them into a single contiguous buffer.

Avoid batches so large they exceed device limits, induce long wait times, or starve other workloads. Tune block sizes and I/O queues on real hardware and workloads.

## 8. Batch Size: How Big Should It Be?

Batch size is the item count or byte volume in one batch. Larger batches amortize overhead better, yet also raise collection wait times, memory usage, transaction lengths, and blast radius on errors.

### 8.1. Diminishing Returns

From the model:

$$
\bar{C}(n) = \frac{F}{n} + v
$$

As n grows, F/n drops rapidly at first and then flattens out. With fixed v, average cost approaches v and cannot drop below v merely by enlarging batches.

Thus, increasing batch size from 1 to 10 helps far more than increasing from 1,000 to 1,010. Beyond a threshold, larger batches yield minimal savings while latency and memory continue climbing.

### 8.2. Time Spent Waiting to Fill a Batch

If a system flushes only when B items arrive, the first item waits longer than the last. Assuming Poisson arrivals at average rate λ items/second, average accumulation wait time for an item in a full batch is roughly:

$$
W_{avg} \approx \frac{B-1}{2\lambda}
$$

The first item can wait roughly (B-1)/λ before the batch fills. This is an approximate collection-time model excluding processing time and other limits. At low or uneven traffic, real wait times can be much longer.

### 8.3. Flushing by Count or Timeout

Practical batch collectors typically flush when any of the following occur:

- Reaching maximum count B records.
- Total payload reaching a byte limit.
- Reaching a wait timeout T.
- Receiving an explicit flush/close signal from the system.
- Queue pressure requiring backlog draining.

Example:

```text
flush when:
  record_count >= 500
  OR payload_bytes >= 1 MiB
  OR oldest_item_age >= 20 ms
```

Age limits prevent an item from stalling indefinitely during quiet periods. Byte limits protect memory when record sizes vary.

### 8.4. Dynamic Batching

Batch size can adapt to load:

- Grow batches when throughput suffers from per-request overhead.
- Shrink batches when p95/p99 latency spikes or queue backlogs build up.
- Shrink batches when servers report overload, timeouts, or near-limit payloads.
- Maintain upper bounds on record count, byte size, and wait time.

Dynamic tuning needs hysteresis or sensible step sizes to avoid oscillating wildly between tiny and huge batches.

## 9. The Trade-Off Between Throughput and Latency

Batching usually optimizes throughput, yet it can raise per-unit latency as items wait for peers to arrive.

### 9.1. Throughput and Latency Are Distinct Metrics

- **Throughput:** units completed per second.
- **Latency:** time from when a unit enters the system until it completes.
- **Queueing delay:** time a unit waits in a queue before processing.
- **Service time:** time the system actively spends processing the unit or batch.

A system can raise throughput while raising p95 latency because requests wait to fill batches or batches hold resources longer.

### 9.2. Example of Two Configurations

| Configuration | Batch Size | Throughput | Median Latency | p99 Latency |
| --- | ---: | ---: | ---: | ---: |
| A | 1 | 8,000 records/s | 2 ms | 8 ms |
| B | 100 | 40,000 records/s | 12 ms | 45 ms |

These figures are illustrative. Configuration B processes far more records per second, yet every record waits longer. For background log ingestion, that trade-off may be welcome; for interactive calls demanding instant feedback, configuration A may fit better.

### 9.3. Batch Timeouts and Latency Targets

If p99 must stay under 50 ms, you cannot maximize batch size blindly. Budget for collection wait time, processing time, network delay, and queueing. Flush timeouts cap accumulation wait under normal conditions, though they cannot guarantee end-to-end latency when servers overload or fail.

## 10. Risks of Oversized Batches

### 10.1. Memory and Queue Pressure

Batches hold payloads and metadata until processed. Increasing batch size 10x can multiply memory usage by 10x or more if serialization allocates copies. Concurrent producers building batches can trigger memory pressure and heavy garbage collection.

Queues must be bounded. If producers outpace consumer speed continuously, backlogs grow without limit regardless of how efficient each batch is.

### 10.2. Prolonged Locks and Transactions

Large database batches hold locks longer, stalling concurrent transactions and lowering concurrency. A failure near the end of a batch can force rolling back massive amounts of work.

### 10.3. Fairness and Head-of-Line Blocking

One tenant's or client's huge batch can monopolize a worker, delaying smaller batches from others. In multi-tenant systems, cap batches per tenant, use fair schedulers, or split huge batches into chunks.

### 10.4. Error Blast Radius

If one invalid record fails an entire batch, valid records are rejected alongside it. Define clear error semantics:

- **Atomic batch:** either all records commit or none commit.
- **Per-item result:** each record receives an individual success/failure status.
- **Chunked batch:** break batches into smaller groups to limit rollback scope.

No single choice fits every API. Decide based on business rules, atomicity needs, and retry support.

### 10.5. Retries and Idempotency

If a client times out after sending a batch, it may not know whether the server processed all, part, or none of it. Resending blindly can create duplicates or repeat side effects.

Safe designs commonly employ:

- Unique IDs per item or per batch operation.
- Server-stored and checked idempotency keys.
- Per-item results so clients retry only failed items.
- Bounded retries with backoff.
- Rules handling batches that committed despite a lost response.

Idempotency checks must be atomic with recording the side effect. Merely attaching IDs to payloads without storing and checking duplicates does not make retries safe.

## 11. Error Handling and Backpressure

Batching introduces work queues. Systems must regulate producer speed and handle errors so queues do not grow unbounded.

### 11.1. Backpressure

**Backpressure** signals upstream producers that consumers cannot accept work at the current pace. Mechanisms include:

- Blocking producers when the queue is full.
- Returning retryable overload errors.
- Throttling publish rates.
- Shrinking batch sizes or concurrent in-flight batches.
- Pausing acceptance of new requests.

Without backpressure, batching can boost short-term throughput while silently letting backlogs and memory usage climb endlessly.

### 11.2. Handling Bad Records

A batch may contain a mix of valid and invalid records. Explicitly specify:

- Whether each record is validated before commit.
- Whether the whole batch aborts on an error or continues with remaining items.
- Returning error lists keyed by record ID.
- Routing invalid records to a dead-letter queue if appropriate.
- Ensuring retries do not replay side effects of already-succeeded records.

### 11.3. Poison Messages

A permanently failing record can make every batch containing it fail repeatedly. If the entire batch retries intact, healthy records get stuck behind it. Split bad records out, shrink chunks, cap retries, and divert poison messages to a separate handling path.

### 11.4. Concurrency Limits

Not only batch size, but the number of concurrent batches affects resource usage. If each batch uses 20 MB and 100 batches run concurrently, buffers alone need roughly 2 GB before overhead. Cap in-flight batches, queue capacity, and worker counts to keep resource consumption predictable.

## 12. Example Batch Processor Design

Suppose a service receives events and writes them to storage. Events can be batched under three triggers: at most 500 events, at most 1 MiB, or oldest event age reaching 20 ms.

```python
MAX_ITEMS = 500
MAX_BYTES = 1024 * 1024
MAX_WAIT_SECONDS = 0.020

def should_flush(batch, payload_bytes, oldest_age):
    return (
        len(batch) >= MAX_ITEMS
        or payload_bytes >= MAX_BYTES
        or oldest_age >= MAX_WAIT_SECONDS
    )

def process_batch(batch):
    # Validate each event and write according to storage semantics.
    # Return per-event-ID results for selective retries.
    return storage.bulk_write(batch)
```

This is policy pseudocode, not a full implementation. Real systems must handle producer/consumer concurrency, monotonic clocks for timeouts, shutdown flushes, exceptions, retries, idempotency, queue limits, and cancellation.

### 12.1. Processing Sequence

1. Producers push events into a bounded queue.
2. The batch builder pulls events until hitting the item count, byte size, or time limit.
3. A worker sends the batch to storage.
4. Storage returns an aggregate or per-event result per its API.
5. The worker acknowledges successful events; failed events are retried or moved to a dead-letter queue per policy.
6. On shutdown, the builder stops accepting new events and flushes the final batch within a grace period.

### 12.2. Final Flush on Shutdown

A batch processor must coordinate with graceful shutdown:

- Stop accepting new events.
- Wait for in-progress producers to finish or reject cleanly.
- Flush remaining batched items.
- Wait for in-flight batches to finish within a timeout.
- Persist checkpoints or acknowledge offsets per system semantics.
- Close connections and exit.

If the shutdown deadline expires before flushing finishes, the system must rely on durable queues, retries, or replay to avoid losing events. Never keep batches solely in RAM assuming shutdown will always have enough time.

## 13. Measuring Batching Effectiveness

Do not judge batching from a single throughput metric. Measure cost, latency, resources, and errors together.

### 13.1. Metrics to Track

| Metric | Meaning |
| --- | --- |
| Throughput | Records/second or bytes/second completed |
| Average cost per item | Total measured cost divided by unit count |
| Latency p50/p95/p99 | Response-time distribution |
| Actual batch size | Average records and bytes per batch |
| Batch wait time | Time items spend waiting to form a batch |
| Queue depth/age | Backlog and age of oldest waiting item |
| CPU utilization | Percentage of time CPU is busy |
| Memory usage | Memory held by queues, buffers, and in-flight batches |
| Error/retry rate | Share of failed batches/records and retry volume |
| Lock wait / I/O wait | Time waiting on shared resources or devices |

### 13.2. Controlled Experiments

A simple measurement workflow:

1. Select a representative workload and fix record sizes.
2. Measure baseline at batch size 1.
3. Test increasing batch sizes, e.g., 8, 32, 128, 512.
4. Keep concurrency, data, hardware, and network conditions constant.
5. Measure throughput, p95/p99, CPU, memory, queue age, and error rate.
6. Repeat enough times to avoid conclusions from a noisy run.
7. Pick the configuration meeting SLOs and resource caps, not merely the highest throughput.

If you raise batch size while simultaneously changing worker counts, connection pools, or caches, you cannot tell which factor drove the difference. Change one factor at a time or use controlled experimental designs.

### 13.3. Reading Results Example

Suppose raising batch size from 16 to 256 boosts throughput by 30%, yet p99 rises from 40 ms to 180 ms and memory quadruples. If the SLO requires p99 under 100 ms, batch size 256 is unsuitable despite higher throughput.

If the workload is overnight report generation without interactive latency constraints, higher p99 may be fine as long as it finishes before the deadline. Performance targets depend on system requirements.

## 14. Common Misconceptions

| Common Claim | Accurate Understanding |
| --- | --- |
| "Bigger batches always lower per-unit cost forever." | Fixed overhead F/n shrinks, yet variable cost, memory pressure, and nonlinear costs remain. |
| "Batching eliminates per-record work." | Every record still needs validation, processing, and storage; batching mainly shares common overhead. |
| "Higher throughput means every request gets faster." | Throughput can climb while per-record latency increases due to collection wait or queueing. |
| "One application batch corresponds to one network packet." | Large batches usually split across multiple TCP segments and IP packets per MSS/MTU. |
| "Batching and pipelining are the same." | Batching packs items into one processing unit; pipelining overlaps multiple in-flight requests. |
| "One giant transaction is always better than many small ones." | Giant transactions trim commit overhead yet lengthen lock holds, rollbacks, and log pressure. |
| "Bulk APIs are always all-or-nothing." | Semantics may be atomic or per-item; check the API contract. |
| "Timing out and retrying the whole batch is safe." | The server may have processed all or part of it; idempotency and per-item results are required. |
| "Unbounded queues prevent blocking producers." | Unbounded queues risk unbounded memory growth and merely delay overload. |
| "Batch size should be fixed across all loads." | Appropriate size depends on arrival rate, payloads, SLOs, resources, and workload type. |

## 15. Self-Check Questions

**Question 1.** A batch has fixed cost F = 20 ms and variable cost v = 2 ms/record. If a batch holds 10 records, what are total cost and average cost?

**Answer:** Total cost is 20 + 10 × 2 = 40 ms. Average cost is 40/10 = 4 ms/record.

**Question 2.** Why does average cost approach v as batch size grows?

**Answer:** Because per-unit fixed overhead F/n shrinks toward 0, while variable cost v must still be paid per unit.

**Question 3.** Under the cost model, when does batching become cheaper than individual processing?

**Answer:** When F_b/n + v_b is less than F_s + v_s. Solve the inequality for n and validate assumptions through measurement.

**Question 4.** How does batching differ from pipelining?

**Answer:** Batching combines multiple items into one processing unit; pipelining sends/processes multiple requests overlappingly before prior responses return.

**Question 5.** Why can large batch sizes raise p99 latency?

**Answer:** Items wait longer to fill the batch, batches take longer to process, and queue or lock contention can grow.

**Question 6.** Why cap both record count and total bytes in a batch?

**Answer:** Records vary in size; capping only item count fails to protect memory, payload limits, or serialization time when records are large.

**Question 7.** If a client times out after sending a batch, why shouldn't it blindly resend the whole batch?

**Answer:** The server may have processed all or part of it before the response was lost. Non-idempotent retries can create duplicate records or repeat side effects.

**Question 8.** When is higher throughput not the better choice?

**Answer:** When p95/p99 latency breaches SLOs, memory/queues grow excessively, error/retry rates rise, or business deadlines fail.

## Key Takeaways

Processing cost can be modeled as a fixed component F plus a variable component v per unit: C(n) = F + nv. Grouping n units into a batch yields an average cost of F/n + v. Batching shares overhead such as system calls, round trips, transaction commits, or I/O operations, thereby boosting throughput and improving locality.

Larger batches are not always better. Accumulation wait times, p99 latency, memory usage, queue backlogs, lock holds, transactions, payload limits, and error blast radius all scale or shift with batch size. Practical systems should flush on item count, byte size, or timeout; bound queues and in-flight batches; use backpressure, idempotency, and per-item results when needed; and measure throughput alongside latency and resource consumption on representative workloads to choose the right batch size.
