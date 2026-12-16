# Choosing the Unit of Processing: One Element, One Chunk, or the Whole Dataset

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **element-wise**, **chunk/batch**, and **whole-dataset** processing.
- Select the processing unit based on business contracts, access patterns, data size, latency requirements, and parallelization potential.
- Explain the impact of call overhead, scheduling, allocations, buffering, memory locality, and SIMD when changing processing granularity.
- Design APIs that support element-wise, batch, or whole-dataset processing without exposing unintended mutable state.
- Define error handling, atomicity, ordering, cancellation, and progress tracking at each level.
- Combine Data-Oriented Programming thinking with ECS, SoA, batch processing, and real-world performance measurement.

## 1. What Is a Unit of Processing?

A program may receive a dataset of millions of records. A crucial design question is: **how much data should each processing invocation work on at a time?**

For example, a learning system needs to update statuses for 100,000 enrollments:

- It could call a function once per enrollment.
- It could divide 100,000 enrollments into groups of 500.
- It could pass the entire set into one aggregate operation.

All three approaches can yield the same business outcome, yet differ in cost and contract:

| Unit of Processing | Input per Invocation | Interpretation |
|---|---|---|
| **One element** | A single record or entity | Process each unit independently |
| **One chunk/batch** | A group bounded by count or bytes | Process multiple units in one execution |
| **Whole dataset** | The entire dataset within a scope | Computation or transformation requiring visibility of the full set |

The unit of processing does not have to match the unit of storage. Data may be stored in columns yet processed in chunks; or stored as objects yet processed field-by-field across the whole dataset. Separate three questions:

1. **How is the data stored?** AoS, SoA, table, tree, file, or database.
2. **How is the data delivered to the processor?** One record, one chunk, one page, or a stream.
3. **What scope must the transformation observe?** One element, a group, or the entire dataset.

In Data-Oriented Programming (DOP), we describe data with explicit contracts, separate processing from data structures, and control where mutation is allowed. Choosing the right processing unit supports those principles while accounting for allocation, memory, and performance costs.

## 2. Element-Wise Processing

Element-wise processing applies a transformation to each record or entity individually. A function receives one data unit, checks conditions, and returns a result or updates state per contract.

Example computing a student's final score:

~~~python
def final_score(assignment_score, exam_score):
    if not 0 <= assignment_score <= 100:
        raise ValueError("Assignment score out of range")
    if not 0 <= exam_score <= 100:
        raise ValueError("Exam score out of range")
    return assignment_score * 0.4 + exam_score * 0.6

score = final_score(80, 90)
print(score)  # 86.0
~~~

Each call processes one student. This clearly expresses inputs, outputs, and errors tied to a single element.

### 2.1. Advantages

- **Small, clear contract:** the function only needs to describe one record.
- **Easy error isolation:** can pinpoint exactly which element is invalid.
- **Low response latency:** can process immediately as an element arrives.
- **Easy to test:** small inputs, concrete results.
- **Independently distributable:** each element can be dispatched to another worker if there are no order or shared-state dependencies.
- **Small working memory:** no need to hold the entire dataset if the transformation does not depend on other elements.

### 2.2. Costs and Limitations

If processing one million elements via one million calls across multiple API layers, fixed per-call overhead can become significant. That overhead may include:

- Repeated function calls, permission checks, and validation.
- Type conversions or temporary object creation per element.
- Sending a network request or database statement per record.
- Scheduling a separate task per element.
- Locking and unlocking shared state too frequently.

Not every function call is expensive. Compilers can inline small functions; runtimes can optimize loops. Problems usually appear when each element introduces an **execution boundary** such as a network request, transaction, task, or device access.

### 2.3. When Is It Suitable?

Element-wise processing is a good choice when:

- Data arrives sporadically or needs an immediate response.
- Each record can be validated and processed independently.
- Errors must be isolated per element.
- Workload is small and coordination cost is negligible.
- The operation requires state or resources specific to a single entity.

For example, when a user changes their email, the system can validate and process that single `User` immediately. Grouping multiple users' changes into a batch yields no benefit if they do not occur together and need instant feedback.

## 3. Chunk or Batch Processing

Chunk processing splits a dataset into bounded segments. Batch processing executes an operation on a group of elements collected or selected together.

The two concepts often go hand in hand:

- **Chunk** emphasizes splitting data into segments.
- **Batch** emphasizes processing a group of elements in one execution.

A batch may be bounded by element count, byte count, time window, a partition, or a group sharing a key.

Example updating the status of 1,000 enrollments in one call:

~~~python
def update_enrollment_batch(enrollments, new_status):
    updated = []
    for enrollment in enrollments:
        updated.append({
            "enrollment_id": enrollment["enrollment_id"],
            "status": new_status,
        })
    return updated

batch = [
    {"enrollment_id": "E-01", "status": "pending"},
    {"enrollment_id": "E-02", "status": "pending"},
]

result = update_enrollment_batch(batch, "active")
~~~

The function takes a group and returns a group of results. In the example, input data is unmodified; results are constructed separately. For large datasets, each chunk can be processed and written before reading the next chunk.

### 3.1. Benefits of Batching

- **Amortizes coordination overhead:** one call, one authorization check, or one request serves many elements.
- **Leverages sequential access:** a chunk's data can be traversed contiguously.
- **Reduces small reads/writes:** databases, files, or networks are usually more efficient with appropriately sized blocks.
- **Creates vectorization opportunities:** elements of the same type undergoing the same operation can be processed with SIMD.
- **Controls memory:** only one chunk needs to be held at a time rather than the entire set.
- **Controlled parallel dispatch:** splits work into a reasonable number of tasks instead of spawning one task per element.

### 3.2. Trade-offs

- Must wait for enough elements or batch timeout, increasing latency before processing starts.
- An error in one element can affect the whole batch unless an isolation policy exists.
- Large batches retain more memory and can increase GC pauses.
- Must define intra-batch order and inter-batch order.
- Retrying an entire batch may reprocess elements that already succeeded.
- A batch can create long transactions, long locks, or bursty load on downstream systems.

### 3.3. Choosing Batch Limits

There is no universal optimal batch size. A batch of 10,000 elements may suit simple numeric transformations, yet be far too large for records holding images or multi-megabyte payloads.

Limits should combine multiple criteria:

- **Maximum element count:** prevents batches with too many tiny records.
- **Maximum total bytes:** prevents batches with few records that are each huge.
- **Maximum collection wait time:** prevents waiting indefinitely during low traffic.
- **Maximum processing duration:** prevents overly long transactions or tasks.
- **Target system limits:** SQL parameter counts, request sizes, quotas, or message limits.

Example configuration for a batcher:

~~~text
Flush when the first condition occurs:
  element count >= 500
  or total payload >= 2 MiB
  or wait time >= 100 ms
~~~

These numbers are illustrative only. They must be chosen from measurements and the system's operational limits.

## 4. Whole-Dataset Processing

Whole-dataset processing applies an operation that requires observing a broad data scope or the entire specified set.

Examples:

- Sorting all courses by rating score.
- Computing the median score of all students in a term.
- Detecting global duplicates across a key.
- Producing distribution statistics or normalizing by the global maximum/minimum.
- Checking a constraint that requires knowing every related element.

Example normalizing by the highest score:

~~~python
def normalize_scores(scores):
    if not scores:
        return []
    highest = max(scores)
    if highest == 0:
        return [0 for _ in scores]
    return [score / highest for score in scores]

print(normalize_scores([20, 40, 80]))
# [0.25, 0.5, 1.0]
~~~

Each output depends on the maximum value of the whole set. You cannot accurately process one element without knowing the rest, unless using a multi-pass calculation or an equivalent aggregate statistic.

### 4.1. Advantages

- Can enforce rules requiring global information.
- Easy to build aggregates, rankings, or dataset-wide uniqueness checks.
- Can sort, group, or index once to serve many queries.
- Certain algorithms can exploit in-memory data and vector processing well.

### 4.2. Costs and Limitations

- May need to load or hold the entire dataset in memory.
- Time to first result is usually longer than element-wise processing.
- A failure or cancellation can waste work already performed.
- When data exceeds RAM, external sort, partitioning, spill-to-disk, or multi-pass algorithms are needed.
- If source data changes during processing, a consistent snapshot must be defined.

Whole-dataset does not mean every byte must sit in RAM. A global calculation can make multiple passes over data or use intermediate summary structures. What matters is that **the computation's semantics depend on the whole dataset**, not that the implementation must load everything at once.

## 5. Comparing the Three Units of Processing

| Criterion | One Element | One Chunk/Batch | Whole Dataset |
|---|---|---|---|
| Scope of one execution | One record | Bounded group | Entire selected scope |
| First-element latency | Usually low | May wait for batching | Usually higher |
| Per-element coordination overhead | Potentially high | Shared across elements | Potentially low if one large invocation |
| Working memory | Small | Bounded by batch size | Potentially large |
| Error isolation | Easy per element | Needs batch/element policy | Can affect entire computation |
| Global visibility | Limited | Can cover a group | Fits whole-dataset rules |
| SIMD potential | Often hard with individual calls | Usually favorable | Favorable if layout and algorithm fit |
| Retry | Per element | Per batch or failed elements | Usually requires checkpoint design |
| Example | Update one profile | Ingest 500 records | Rank all students |

These are not three mutually exclusive choices. One pipeline can:

1. Receive individual events.
2. Accumulate into 100 ms batches.
3. Write each batch to a data store.
4. Run whole-dataset aggregation at end of day.

Each layer can pick a different unit based on its own requirements.

## 6. Fixed Overhead and Processing Granularity

Granularity is the work size of a single execution unit. Work that is too fine-grained can spend excessive time on coordination; work that is too coarse-grained can be hard to load-balance and slow to respond.

### 6.1. Simple Cost Model

Suppose there are N elements, each needing useful work time t, and each invocation has fixed overhead c. If processed element-by-element:

\[
T_{\mathrm{element}} \approx N(t+c).
\]

If grouped into batches of size B, the number of invocations is roughly N/B:

\[
T_{\mathrm{batch}} \approx Nt + \frac{N}{B}c
                  + T_{\mathrm{batch\ overhead}}.
\]

This model omits caching, I/O, synchronization, load skew, and other constraints. It simply shows that when c is significant, increasing B can amortize fixed overhead.

Hypothetical example:

- N = 100,000 elements.
- Useful work t = 10 microseconds/element.
- Fixed overhead c = 50 microseconds/call.

| Invocation Style | Number of Calls | Total Fixed Cost | Useful Work |
|---|---:|---:|---:|
| Element-wise | 100,000 | 5 seconds | 1 second |
| Batch 100 | 1,000 | 0.05 seconds | 1 second |
| Batch 1,000 | 100 | 0.005 seconds | 1 second |

This is an illustrative example showing the effect of c. In practice, large batches can raise memory, wait time, retry cost, and latency; one cannot conclude that larger batches are always better.

### 6.2. Granularity and Parallelism

If one task is spawned per element across millions of elements, the system must manage vast numbers of tasks and scheduling overhead can outweigh useful work.

If only one task is created for the entire dataset, cores may sit idle or responsiveness suffers when part of the data is much heavier to process.

A common strategy is splitting into chunks large enough that each task's work exceeds scheduling overhead, yet small enough to distribute load fairly evenly.

~~~text
Dataset of 1,000,000 elements
        |
        +--> Chunk 0: 10,000 elements
        +--> Chunk 1: 10,000 elements
        +--> ...
        +--> Chunk 99: 10,000 elements

Worker pool processes chunks as capacity becomes available.
~~~

Chunk sizing must account for differences in per-item cost. If each element's processing time varies widely, equal element counts do not equal equal execution times. Dynamic scheduling or smaller chunks can help balance load, at the cost of higher overhead.

## 7. Memory, Locality, and Batch Processing

The unit of processing affects how much data is brought into cache and how long data stays in memory.

### 7.1. Working Within an Appropriate Working Set

The working set is the data a processing stage frequently accesses. If a chunk is too large, the working set can exceed cache and increase cache misses. If a chunk is too small, the program repeats setup and coordination too often.

A good batch can:

- Read data sequentially.
- Reuse shared metadata or parameters.
- Limit creation of intermediate objects.
- Keep hot data close together throughout a processing pass.

### 7.2. AoS and SoA in Batches

AoS stores fields by entity:

~~~cpp
struct Sample {
    float temperature;
    float humidity;
    int sensor_id;
};
std::vector<Sample> samples;
~~~

SoA stores by field:

~~~cpp
struct SamplesSoA {
    std::vector<float> temperature;
    std::vector<float> humidity;
    std::vector<int> sensor_id;
};
~~~

If a batch only computes average temperature, SoA can read a contiguous `temperature` array without loading `humidity` or `sensor_id`. If each operation needs all three fields of every sensor, AoS may be simpler and better suited.

### 7.3. SIMD and Uniform Operations

SIMD (Single Instruction, Multiple Data) executes the same operation across multiple data values in one vector instruction. It works well when:

- Elements have homogeneous data types.
- Transformations are identical across elements.
- Data sits in contiguous arrays or suitable layouts.
- There are few diverging branches and few sequential dependencies.

For example, normalizing temperatures for a batch can be a loop over a numeric array. Yet if each element follows different rules, calls an external API, or traverses complex object graphs, vectorization opportunities drop.

Batching creates an opportunity for SIMD but does not guarantee the compiler will vectorize. Check vectorization/profiler reports and measure performance.

## 8. APIs for Element-Wise, Batch, and Whole-Dataset Processing

APIs should make clear the input unit, outputs, errors, and ownership.

### 8.1. Element-Wise API

~~~python
def validate_student(student):
    if not student["student_id"]:
        raise ValueError("Missing student ID")
    if student["age"] < 0:
        raise ValueError("Invalid age")
    return True
~~~

Contract:

- Receives exactly one record.
- Reports errors tied to that record.
- Does not mutate input data.
- Can be called independently and retried individually if idempotent.

### 8.2. Batch API

~~~python
def validate_students_batch(students):
    valid = []
    errors = []

    for index, student in enumerate(students):
        try:
            validate_student(student)
            valid.append(student)
        except (KeyError, TypeError, ValueError) as error:
            errors.append({
                "index": index,
                "student_id": student.get("student_id"),
                "message": str(error),
            })

    return valid, errors
~~~

Contract questions to answer:

- Does a single error abort the entire batch?
- Are valid items persisted immediately or only if the entire batch is valid?
- Does output order match input order?
- Do error results reference items by index, ID, or another key?
- Can callers resubmit the entire batch?

In the example, the batch continues processing remaining elements after one element fails. That is a **partial success** policy, not an atomic transaction.

### 8.3. Whole-Dataset API

~~~python
def unique_student_ids(students):
    ids = [student["student_id"] for student in students]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate student ID found")
    return tuple(ids)
~~~

The function must see the entire set to verify global uniqueness. If processed in separate batches without maintaining a seen-ID set or a global check step, duplicate records landing in two different batches may go undetected.

### 8.4. Naming so Callers Understand Scope

API names can clarify the unit:

| Suggested Name | Meaning |
|---|---|
| process_one_student | One student |
| process_student_batch | A group of students |
| rebuild_student_index | Entire student source within a scope |
| calculate_course_statistics | Dataset required for aggregation |

Naming does not replace contract documentation. Specify element limits, consistency, ordering, mutation rights, errors, and retryability.

## 9. Errors, Transactions, and Retryability

The unit of processing determines the blast radius when an error occurs.

### 9.1. Element-Wise: Error Isolation

If updating one student fails, the system can report an error for that ID and continue with other students. However, if the operation has side effects, you must know whether it partially succeeded.

For example, sending an email may succeed on the server while the client times out before receiving the response. Retrying without an idempotency key could send the email twice.

### 9.2. Batch: Partial Success or All-or-Nothing

Two common contracts:

**Partial success**

- Each element has a success/failure result.
- Valid elements are accepted even if others fail.
- Clear per-element error reporting and retry support for failed items are needed.

**All-or-nothing**

- The whole batch commits if every element is valid.
- If one element violates a condition, the entire batch rolls back.
- Requires a transaction or equivalent mechanism to guarantee atomicity.

Never call a batch "atomic" simply because it was sent in one request. A single HTTP request can perform several partial side effects before failing.

### 9.3. Whole-Dataset: Checkpointing and Recovery

A whole-dataset job can run for hours. Failing at 90% and restarting from scratch can be very costly.

Common techniques:

- **Checkpoint:** record completed ranges or partitions.
- **Idempotency:** re-running a portion does not create duplicate side effects.
- **Staging:** write temporary results and publish after verification.
- **Versioning:** tag outputs with the input revision.
- **Compensation:** if rollback is impossible, execute compensating actions per business contract.

If input data changes between runs, checkpoints must specify whether to continue on the old revision or start a new version.

## 10. Ordering and Dependencies Between Elements

Not all transformations are independent.

### 10.1. Independent Elements

Example converting Celsius to Fahrenheit:

\[
F = C \times \frac{9}{5} + 32
\]

Each element can be processed individually; batching simply groups independent transformations to reduce overhead and improve locality.

### 10.2. Operations Requiring Aggregation

Computing a sum or average can be split into per-chunk subtotals and then combined:

~~~python
def chunk_sum(values, chunk_size):
    partials = []
    for start in range(0, len(values), chunk_size):
        chunk = values[start:start + chunk_size]
        partials.append(sum(chunk))
    return sum(partials)
~~~

This is a simple form of **map/reduce**:

1. Split data into chunks.
2. Compute each chunk's result.
3. Combine partial results.

For non-overflowing integer addition, regrouping preserves the exact result. For floating-point numbers, addition order can slightly alter results due to rounding error. If the business requires bit-exact reproducibility, specify a fixed ordering or suitable summation algorithm.

### 10.3. Order-Dependent Transformations

A sequential stateful calculation like updating an account balance after each transaction depends on the prior transaction's outcome. Batching is still possible, yet elements cannot be processed in arbitrary order if doing so changes semantics.

You can partition by account so transactions for the same account stay ordered while different accounts run in parallel. The processing unit here is neither a single element nor the whole dataset, but **a keyed group with its own order**.

## 11. Whole-Dataset Does Not Mean Loading Everything into RAM

Some operations require global information, yet can be executed via multiple passes or summary structures.

### 11.1. Counts and Sums

You can divide a set into chunks, compute count/sum per chunk, and combine results. There is no need to hold every record in RAM at once if the calculation can combine local results.

### 11.2. Medians and Percentiles

An exact median cannot be found by taking the median of each chunk and then the median of medians. You must retain enough information to establish global order using selection algorithms, external sort, or suitable data structures.

If approximate results are acceptable, sketch/summary algorithms can estimate percentiles. The contract must state error bounds or quality guarantees.

### 11.3. Sorting

If the dataset exceeds RAM, you can:

1. Read a chunk that fits in memory.
2. Sort the chunk and write a sorted run to disk.
3. Merge multiple runs in order.

This is external merge sort. Semantics remain whole-dataset sorting, while execution uses batches and I/O.

### 11.4. Uniqueness Checks

Batch processing can check uniqueness with a structure tracking seen keys across the full scope, or by sorting by key and checking adjacent elements. If the key set exceeds RAM, hash partitioning or a database/disk structure can perform the check.

## 12. Backpressure and Rate Regulation

In a data pipeline, producer speed can exceed consumer speed. If batches continue accumulating without bound, buffer memory grows indefinitely.

Example:

~~~text
Source:      20,000 records/second
Consumer:     5,000 records/second
Difference:  15,000 records/second
~~~

Without bounds, the queue grows by 15,000 records every second. Over time, the system may run out of memory or suffer unacceptable latency.

Regulation policies can include:

- Queues with maximum capacity.
- Pausing source reads when the queue is full.
- Throttling or signaling the producer to slow down if the protocol supports it.
- Spilling data temporarily to disk.
- Rejecting, dropping, or coalescing data only when business rules allow.

**Backpressure** is not simply increasing batch size. It is a contract between producer and consumer covering rate, demand, buffer capacity, and overload behavior.

## 13. Parallel Processing and Load Balancing

Batching can create work units large enough for a worker pool. However, splitting data into chunks of equal element counts does not guarantee equal processing times.

For example, some records may require extra lookups or decoding huge payloads, while others need only addition. If the first chunk happens to contain all heavy records, one worker can drag out the entire job.

Strategies:

- **Static partitioning:** fixed splits, low overhead and predictable when work is uniform.
- **Dynamic scheduling:** workers pull the next chunk when ready, improving load balance.
- **Work stealing:** idle workers take work from another worker's queue.
- **Partition by key:** preserves ordering and isolated state for the same key.

Parallelization incurs synchronization, scheduling, data-exchange, and result-merging costs. When batches are too small, this overhead can exceed benefits; when too large, load balancing suffers.

## 14. Relation to ECS, SoA, and SIMD

In Entity-Component-System (ECS), systems typically apply the same transformation to groups of entities sharing matching component sets.

For example, `MovementSystem` needs `Position` and `Velocity`. If components are organized into chunks, the system can:

1. Select chunks containing both `Position` and `Velocity`.
2. Obtain the relevant data slices.
3. Process a group of entities in the same loop.
4. Write results into permitted target regions.
5. Publish state when the phase finishes.

The natural processing unit here is usually the **chunk**, even though the inner math acts on individual entities.

### 14.1. Why Do Chunks Fit?

- Reduces component query overhead per entity.
- Keeps the working set within a controllable range.
- Leverages contiguous data inside the chunk.
- Enables distributing work across workers.
- Sets up opportunities for SIMD loops.

### 14.2. Sizing Chunks by Layout and Hardware

Chunks that are too small cause frequent iterations and dispatch overhead. Chunks that are too large can push the working set beyond cache, extend data retention, and hurt load balancing.

Good sizing depends on:

- Byte size of components used by the system.
- Entity count per chunk.
- Cache and hardware architecture.
- Worker count and distribution strategy.
- Phase transition costs.

There is no single standard chunk size for every ECS.

### 14.3. Batch Can Be the API Unit, Chunk the Runtime Unit

An API can accept a batch of 10,000 entities while the runtime splits it into 256-entity chunks for execution. Callers care about batch results; the runtime cares about working sets and scheduling.

This is why **external contracts** should be separated from **internal execution strategies**. An API need not expose physical chunk sizes unless clients must rely on them as a commitment.

## 15. Decision Table

| Scenario | Initial Unit to Consider | Reason | What Must Be Controlled |
|---|---|---|---|
| User updates one attribute | One element | Instant feedback, small error blast radius | Validation and update permissions |
| Ingesting many records from file | Batch/chunk | Fewer I/O round-trips and bounded RAM | Batch size, retries, per-row errors |
| Summing large datasets | Chunk + reduce | Can aggregate in parts | Overflow, rounding error, merging results |
| Global unique ID check | Whole dataset semantically; partitionable at runtime | Must catch duplicates across segments | Global index/partitioning and source snapshot |
| Updating positions of all entities per frame | Chunk in ECS | Uniform access, SIMD candidate | Aligned components and phase boundaries |
| Sending emails to individuals | Element or provider batch | Needs API rate limits and error handling | Idempotency, quota, partial success |
| Exporting millions of records | Batched stream | Bounds memory and streams incrementally | Cursor, backpressure, resume |
| Ranking all students | Whole dataset semantically | Requires global comparison | Snapshot, sort, tie-breaking |

## 16. Process for Choosing the Processing Unit

When designing a pipeline, answer in order:

1. **What scope does the transformation need?** An independent element, a keyed group, or the whole dataset?
2. **How critical is response latency?** Can it wait for batching or must it run immediately?
3. **Where is the fixed overhead?** Function calls, requests, transactions, scheduling, validation, or allocations?
4. **What is the data size per element?** Bound by both count and total bytes, not record count alone.
5. **Can elements be processed independently or in parallel?** Are there ordering, shared-state, or lock dependencies?
6. **When errors happen, what is the rollback/retry scope?** Element, batch, or whole job?
7. **Can the source change during processing?** Which snapshot or revision is needed?
8. **Are memory and source/sink speeds bounded?** Are backpressure, checkpointing, or spill-to-disk needed?
9. **Which layout fits the access pattern?** AoS, SoA, chunk, or index?
10. **Which metrics will be measured?** Throughput, latency, p95/p99, bytes allocated, cache misses, I/O time, and retry rate.

Pick a simple implementation first, then measure on representative data. If optimizing batches, measure both batch accumulation and wait time—not just processing time after the batch is full.

## 17. Common Design Mistakes

### Element-Wise Processing Over a Network Request per Record

If a downstream API supports batching, one request per element repeats connection, authentication, and serialization overhead. However, batching must respect payload limits, quotas, and error policies.

### Oversized Batches to Reduce Call Counts

Large batches can spike peak memory, transaction duration, latency, and retry cost. Bound batches by element count, bytes, and time.

### Processing by Chunk While Assuming Global Uniqueness

Two duplicate IDs in different chunks will go undetected if each chunk checks only internally. You need a global index, key partitioning, or a merged verification pass.

### Calling Something "Whole-Dataset" and Loading Everything into RAM

Whole-dataset is a logical scope, not a physical mandate to hold all data in memory at once. Use multi-pass algorithms, external sorting, partitioning, or partial aggregation when appropriate.

### Failing to Define Partial Success

If a batch has 999 succeeding elements and one failing element, callers need to know whether to resubmit all items or only failed ones. Missing per-item results and idempotency can cause duplicate side effects.

### Splitting Parallel Work by Element Count While Ignoring Work Weight

Chunks with equal element counts but different payload sizes or compute costs can cause load skew. Consider splitting by byte size, estimated cost, or dynamic scheduling.

### Letting Queues Grow Unbounded

A producer faster than a consumer will steadily grow backlog. Set limits, throttle, or define business-appropriate rejection/drop behavior.

### Optimizing Batches While Ignoring Locality

Gathering scattered objects into a list does not automatically make data contiguous. Layout, access patterns, and processing must be designed together.

## 18. Self-Check Exercises

### Exercise 1. Choosing the Processing Unit

A service must update the status of 50,000 orders after end-of-day reconciliation. The data store API supports updating at most 500 IDs per request. Choose the processing unit and describe how to handle failing elements.

**Hint:** Split into batches of at most 500 IDs, specify partial success vs. all-or-nothing, record outcomes by ID, and retry only failed items when operations are idempotent.

### Exercise 2. When Is Whole-Dataset Needed?

A system must detect duplicate student IDs in a 5-million-row file. If split into 100 chunks where each chunk checks only internal duplicates, what case can be missed? Propose a solution.

**Hint:** Two duplicate IDs located in different chunks. Use a global key set, hash partitioning by ID, or sort by ID and check adjacent entries.

### Exercise 3. Estimating Fixed Overhead

There are 200,000 elements; useful work is 5 microseconds/element and per-call overhead is 20 microseconds. Under the simple model, compute fixed overhead for element-wise processing vs. batches of 1,000 elements.

**Answer:** Element-wise: 200,000 × 20 microseconds = 4 seconds. Batch 1,000: 200 calls × 20 microseconds = 0.004 seconds. Excludes batch-specific overhead and accumulation wait time.

### Exercise 4. How Can Batching Increase Latency?

A system buffers up to 1,000 elements or 500 ms before processing. During low traffic when only one event arrives in 500 ms, how long might that event wait? Propose a balance.

**Hint:** It could wait nearly 500 ms before flushing; lower the maximum wait time, flush early based on oldest item age, or provide an immediate path for latency-sensitive events.

### Exercise 5. Choosing Chunks for ECS

A `MovementSystem` updates two million entities. Each entity needs 16 bytes of position data and 16 bytes of velocity. Compute the logical bytes read/written per pass if reading 32 bytes and writing 16 bytes per entity; explain why chunk size cannot be chosen from this calculation alone.

**Answer:** 2,000,000 × (32 + 16) bytes = 96,000,000 bytes, about 96 MB in decimal units. Chunk size also depends on cache, actual component count, worker count, overhead, alignment, and access patterns.

### Exercise 6. Distinguishing Batch and Whole-Dataset

A system sums scores by splitting into chunks, summing each chunk, and adding the subtotals. Is this batch or whole-dataset processing? Explain.

**Hint:** Implementation-wise, it uses batch/chunk; semantically, the sum applies across the whole dataset. The two concepts describe different layers.

### Exercise 7. Safe Retries

A batch of 100 payment commands times out after submission; the server processed 70 commands, yet the client does not know which ones succeeded. State the contract or mechanism needed so retries do not double-charge.

**Hint:** Unique operation ID / idempotency key per command, status lookup by ID, per-element results, and retry rules.

### Exercise 8. Backpressure

A producer emits 12,000 events/second, and a consumer processes 4,000 events/second. If the queue is unbounded, by how much does backlog grow each second? Name two policies that can be applied.

**Answer:** Grows by 8,000 events/second. You can bound the queue and slow the producer, spill to disk, or reject/drop/coalesce if business rules permit.

### Exercise 9. Order-Dependent Calculations

An account has a sequence of credit/debit transactions updating its balance. Why can't transactions of the same account be arbitrarily split across workers and summed? Propose a partitioning scheme.

**Hint:** Post-transaction state depends on prior state. Preserve order per account and process different accounts in parallel.

### Exercise 10. Measuring Batch Size

A team increases batch size from 100 to 5,000 elements. Throughput rises 15%, yet p99 doubles and peak memory increases 4×. State factors to weigh before keeping the change.

**Hint:** Latency SLAs, memory limits, batch accumulation time, processing time, retry scope, load balancing, and whether the throughput gain actually serves business goals.

## Summary

**Element-wise processing** fits independent tasks needing fast response and error isolation. **Chunk/batch processing** amortizes coordination overhead, improves opportunities for sequential access and SIMD, and keeps memory bounded when sized sensibly. **Whole-dataset processing** is necessary when transformations depend on global information, though it does not mandate loading the entire dataset into RAM at once.

In **DATA_ORIENTED_PROGRAMMING**, choose the unit of processing from business contracts and access patterns: which elements are independent, which groups belong together, and which operations require global scope. Then specify size, ordering, errors, retries, ownership, and backpressure; combine AoS/SoA, chunks, ECS, and SIMD where appropriate. Measure both batch accumulation and processing costs and verify correctness before locking in the design.
