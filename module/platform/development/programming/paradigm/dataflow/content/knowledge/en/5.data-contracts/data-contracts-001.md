# Defining the Unit of Processing: Value, Record, Microbatch, or Dataset

In a **dataflow** graph, nodes receive data, transform it, and pass results along edges. When designing each node, an important question is: **each time a task is triggered, how large a unit of data does it process?**

- **Value:** a single data element, such as an amount, a temperature reading, or a character string.
- **Record (record/event):** a business entity consisting of multiple related fields, such as a payment event containing `eventId`, `orderId`, `amount`, and `occurredAt`.
- **Microbatch:** a finite group of records processed together by count, time, or a batching condition.
- **Dataset:** a logical collection of records processed within the scope of a job, query, or data snapshot; it may be split into multiple partitions or batches during execution.

No single size fits every case. Choosing a unit that is too small can increase scheduling and I/O call overhead; choosing a unit that is too large can increase latency, memory usage, the scope of reprocessing on failure, and reduce responsiveness to backpressure.

This lesson belongs to the **Data and Contracts** chapter of the `DATAFLOW_PROGRAMMING` module. Defining the unit of processing helps design **pipelines**, **dependencies**, **stream joins**, **scheduling**, **backpressure**, and how work is partitioned across a distributed system correctly. The Java examples below illustrate how to choose a unit when thinking in terms of `CompletableFuture` or Reactive Streams.

## 1. Distinguishing Logical Units from How Data Is Stored and Transferred

The four concepts are related, but they are not four storage types that must be nested in every implementation.

```mermaid
flowchart LR
    V["Value<br/>amount = 120000"] --> R["Record<br/>PaymentEvent"]
    R --> B["Microbatch<br/>100 PaymentEvents"]
    B --> D["Logical dataset<br/>Payments for day D"]
```

The diagram illustrates an example of **aggregation granularity**:

- A record contains multiple values with different types and semantics.
- A microbatch groups multiple records to process, write, or send together.
- A dataset can consist of multiple records, microbatches, or partitions, yet *does not necessarily* have to be stored as a list of batches in memory.

The **logical unit** answers "what does the task mean with respect to this data?". The **transport/execution unit** answers "how much data does the runtime transfer or schedule at once?". For example, the business operation of validating *one payment* is record-level processing; the database may receive 200 records simultaneously in a single batch write command. These two decisions do not conflict.

Do not conflate these three terms:

| Term | Meaning | Example |
|---|---|---|
| **Record** | Business object with a schema | A payment with a transaction ID and an amount |
| **Microbatch** | Finite group of elements executed in the same turn | 100 payments accumulated within at most 200 ms |
| **Window** | Grouping by time/key semantic rules | Total amount per customer in a 5-minute *event-time* window |

A 100-element microbatch is **not by default** equivalent to a 5-minute window, even though both return a list of records.

## 2. Value: The Smallest Unit When a Transformation Is Truly Independent

Consider a temperature data stream `[24.5, 26.0, 23.2, ...]`. If the task only converts Celsius to Fahrenheit, the calculation for each value needs no other field:

```text
fahrenheit = celsius * 9.0 / 5.0 + 32.0
```

A simple pipeline can be described as follows:

```mermaid
flowchart LR
    S["Temperature source"] --> M["Map<br/>Celsius → Fahrenheit"]
    M --> F["Result stream"]
```

**Advantages:** small data, easy to stream, independent `map` operation, can execute early and be distributed across multiple workers. **Risks:** detaching individual values from their context loses meaning. For example, the value `120000` by itself does not indicate whether it is VND or USD, which transaction it belongs to, or when it occurred.

The contract of a value must at minimum specify **type**, **unit of measurement**, **valid range**, and how missing values are interpreted. For currency, an ambiguous `double` should not be passed; an integer in minor units paired with a currency code, or a decimal with explicit rounding rules, can be used instead.

**When to choose value:** the computation truly requires no key, timestamp, identity, or cross-field constraints; for example, arithmetic computation on normalized data with a fixed context.

## 3. Record: Preserving Context and Business Consistency

In a payment system, an event can be described by:

```json
{
  "eventId": "EV-101",
  "orderId": "DH-42",
  "amountMinor": 120000,
  "currency": "VND",
  "occurredAt": "2026-12-06T08:15:00Z"
}
```

These fields **must be interpreted together**. A validation node may require a non-empty event ID, a positive amount, a currency in the supported list, and a valid timestamp. If the amount is separated from `eventId` or `orderId` too early, processing branches risk mismatching values.

```mermaid
flowchart LR
    P["PaymentEvent"] --> V["Validate record"]
    V --> K["Partition by orderId"]
    K --> E["Enrich record"]
    E --> O["Output record"]
```

A record is usually appropriate when:

1. **Correctness** depends on relationships across multiple fields.
2. **Identification** and deduplication require a key such as `eventId`.
3. **Partitioning** requires a business key such as `orderId`.
4. **Event time** must travel with the data for late-event handling or window joins.
5. **Per-event error handling** needs to retain the original record for tracing.

The record schema must be explicit: field names, types, nullability, units, constraints, version, and compatibility rules when different producer/consumer versions are deployed. *JSON with the right field names but wrong semantics* can still be invalid data.

**Note:** a record boundary is not implicitly a transaction boundary. Writing a single record to multiple systems can still partially fail; atomicity requirements must be satisfied by specific storage or transaction mechanisms.

## 4. Microbatch: Grouping Records to Reduce Fixed Overhead

Suppose a database write service has a fixed per-call overhead: building the request, sending over the network, checking permissions, and managing transactions. Writing one record at a time can repeat this overhead too many times.

A microbatch groups records together to execute in a single turn:

```mermaid
flowchart LR
    P["PaymentEvent source"] --> V["Validate each record"]
    V --> B["Batcher<br/>N records or T ms reached"]
    B --> W["Bulk write"]
    W --> O["Acknowledgement / result"]
```

A common policy is **flush when `N` records are accumulated or `T` milliseconds have elapsed, whichever comes first**. These thresholds must be specified because a low-traffic stream may never reach the count threshold without a timeout or completion signal.

Example: `N = 100`, `T = 200 ms`, steady source emission at 500 records/second. Under ideal conditions, collecting 100 records takes about 200 ms; the first record may have to wait nearly that long before the batch is sent. In practice, a timer-flushed batch may contain fewer than 100 records, and downstream processing cost adds further to latency.

### 4.1. Throughput vs. Latency Trade-off

Suppose a write call has a fixed cost of 2 ms, and each record adds 0.1 ms of processing cost:

| Write batch size | Modeled time per call | Average time per record |
|---|---:|---:|
| 1 record | `2 + 1 × 0.1 = 2.1 ms` | 2.1 ms |
| 10 records | `2 + 10 × 0.1 = 3 ms` | 0.3 ms |
| 100 records | `2 + 100 × 0.1 = 12 ms` | 0.12 ms |

This is an **illustrative arithmetic model**, not a benchmark of a specific database. Larger batches can improve throughput by amortizing fixed cost, but can increase batching wait time, request size, memory usage, and retry cost if the entire batch fails.

### 4.2. A Batch Can Partially Fail

Do not assume `writeBatch(records)` or `saveAll(records)` creates an atomic transaction. The storage system may:

- Accept the entire batch.
- Reject the entire batch.
- Partially accept, returning success/failure results **per record**.
- Return no response due to a timeout, leaving the producer **uncertain** whether the request was written.

The contract must state how results are reported, how retries work, how failed records are separated for inspection, and how duplicate writes are prevented. For example, `eventId` combined with an idempotent write operation can make reprocessing safer; batching alone **does not guarantee exactly-once**.

### 4.3. A Batch Does Not Have to Be Held Entirely in RAM

A batch of 1,000 records can be built and processed in memory, while a large batch can also be serialized and streamed out. Even so, wait times, capacity, byte sizes, and concurrent request limits must still be defined.

**When to choose microbatch:** an I/O or computation operation has significant fixed overhead; the system tolerates a batching delay window; memory, flushing, retries, and partial-failure results can be explicitly managed.

## 5. Dataset: Defining Processing Scope and Aggregate Results

A dataset is the **logical scope of data** that a computation examines. It can be:

- A snapshot of all payments at a point in time.
- Records belonging to a business day with a cutoff and late-event handling rules.
- A collection of records in object storage split across multiple files/partitions.
- The result set of a SQL query, not necessarily loaded entirely into memory.

For example, suppose we want to compute **total daily revenue**. The computation can take a finite dataset `paymentsOfDay` and return an aggregation table. Distributed systems often split a dataset into partitions for map and reduce:

```mermaid
flowchart TD
    D["Logical dataset<br/>Payments on day D"] --> P1["Partition 1"]
    D --> P2["Partition 2"]
    D --> P3["Partition 3"]
    P1 --> M1["Local sum"]
    P2 --> M2["Local sum"]
    P3 --> M3["Local sum"]
    M1 --> R["Combine / Reduce"]
    M2 --> R
    M3 --> R
    R --> O["Day D report"]
```

`Dataset` should not be understood as always equivalent to a block of data that must be completely materialized before starting. Many engines support **lazy** evaluation and distributed execution. However, a task producing a **complete final result** usually needs to define data completeness boundaries: a snapshot, cutoff time, partition progress, or windowing rules.

### Dataset vs. Unbounded Stream

With an unbounded event source, there is no natural moment when "all data from start to finish" has arrived. Producing a final report requires introducing finite boundaries (such as time windows, appropriate watermarks/cutoffs, or snapshot checkpoints).

An event-time **window** determines which records belong to the same semantic scope; a count/time-processing **microbatch** determines when a group of records is processed. Both can coexist: a 5-minute event-time window can still be updated across dozens of microbatches; a single microbatch can contain records belonging to multiple windows.

**When to choose dataset:** the computation needs to view an entire scope of data, such as reconciliation, reporting, model training, or aggregate computation. Snapshot/boundaries, freshness, partitioning, late records, and result reproducibility must be clearly specified.

## 6. Selection Table Based on Practical Requirements

| Unit | Primary data dependency | Typically expected latency | Risks to watch | Example |
|---|---|---|---|---|
| **Value** | A single input | Very low if processed directly | Loss of context/unit; per-element overhead | Normalizing sensor readings |
| **Record** | Multiple fields of one entity | Per-event | Schema, dedup, per-key ordering | Payment validation |
| **Microbatch** | Multiple records for one execution turn | Wait for count/time plus processing time | Buffering, retries, partial failure | Batch DB writes |
| **Dataset** | A logical data scope | Depends on whether complete data is needed | Snapshots, partitions, late data | Daily reconciliation |

The table above is a design guide, not a hard technological limit. A distributed dataset engine can still emit incremental results; a very small microbatch can still have high latency if downstream is slow.

## 7. Defining the Data Contract Before Connecting Nodes

In dataflow, two tasks connected by an edge must satisfy a **data contract**: what data is emitted, its structure and meaning, how elements are grouped, and operational bounds.

A brief specification table for the `Validate → BatchWrite` edge might look like this:

| Contract field | Example value | Why it must be stated |
|---|---|---|
| **Payload** | `PaymentEvent` version 1 | Producer/consumer share the same schema understanding |
| **Logical unit** | One payment record | Per-event validation |
| **Transport unit** | Microbatch of at most 100 records | Bulk write interface |
| **Time limit** | Flush after at most 200 ms waiting for batch | Avoids indefinite waiting under low traffic |
| **Idempotency key** | `eventId` | Identifies redelivered records |
| **Partition key** | `orderId` | Keeps same-order data on the right worker when needed |
| **Ordering** | FIFO per partition | Avoids assuming global ordering |
| **Error contract** | Per-record success/failure result | Enables selective retry |
| **Completion** | Flush final batch when source completes | Avoids dropping trailing records |
| **Capacity** | At most 4 pending batches per worker | Protects memory/inflight limits |
| **Delivery** | At-least-once with dedup at sink | Makes duplicate delivery explicit |
| **Observability** | Batch size, batch age, errors, backlog | Identifies bottlenecks and operational quality |

In real design documents, **record limits** must be separated from **byte limits**: 100 records might be a few KB or several MB depending on the payload. Count, byte, and time limits should all be specified when each record has variable size.

Distinguish the **schema contract** (types and structure) from the **semantic contract** (identity, business rules, ordering, completion). Having a valid schema is not enough to know whether a batch contains the complete data for a window.

## 8. Java 17 Example: Record → Validate → Microbatch → Dataset

The following program requires no external libraries. It takes a finite collection of payment events, validates each record, groups them into batches of at most three records, simulates batch writes, and aggregates a dataset by order. The operations are written explicitly to show unit boundaries.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class DataUnitDemo {
    // A business record composed of related values.
    record PaymentEvent(
            String eventId,
            String orderId,
            long amountVnd,
            Instant occurredAt) {}

    static void validate(PaymentEvent event) {
        if (event.eventId() == null || event.eventId().isBlank()
                || event.orderId() == null || event.orderId().isBlank()
                || event.occurredAt() == null || event.amountVnd() <= 0) {
            throw new IllegalArgumentException("Invalid PaymentEvent");
        }
    }

    // Batch by count; the final batch may be smaller than maxSize.
    static List<List<PaymentEvent>> toBatches(
            List<PaymentEvent> records, int maxSize) {
        if (maxSize <= 0) {
            throw new IllegalArgumentException("maxSize must be positive");
        }

        List<List<PaymentEvent>> batches = new ArrayList<>();
        List<PaymentEvent> current = new ArrayList<>(maxSize);

        for (PaymentEvent event : records) {
            validate(event);
            current.add(event);
            if (current.size() == maxSize) {
                batches.add(List.copyOf(current));
                current.clear();
            }
        }

        if (!current.isEmpty()) {
            batches.add(List.copyOf(current)); // Flush final batch.
        }
        return batches;
    }

    static void writeBatch(List<PaymentEvent> batch) {
        long total = batch.stream()
                .mapToLong(PaymentEvent::amountVnd)
                .sum();
        // Simulation: a real application needs per-record write error handling.
        System.out.println("Wrote batch of " + batch.size()
                + " records, total " + total + " VND");
    }

    static Map<String, Long> totalByOrder(
            List<PaymentEvent> dataset) {
        Map<String, Long> totals = new LinkedHashMap<>();
        for (PaymentEvent event : dataset) {
            totals.merge(event.orderId(), event.amountVnd(), Long::sum);
        }
        return totals;
    }

    public static void main(String[] args) {
        Instant now = Instant.parse("2026-12-06T08:15:00Z");
        List<PaymentEvent> dataset = List.of(
                new PaymentEvent("EV-1", "DH-1", 100, now),
                new PaymentEvent("EV-2", "DH-2", 200, now),
                new PaymentEvent("EV-3", "DH-1", 300, now),
                new PaymentEvent("EV-4", "DH-3", 400, now),
                new PaymentEvent("EV-5", "DH-2", 500, now));

        for (List<PaymentEvent> batch : toBatches(dataset, 3)) {
            writeBatch(batch);
        }
        System.out.println("Total by order: " + totalByOrder(dataset));
    }
}
```

Save as `DataUnitDemo.java`, then run `javac DataUnitDemo.java` and `java DataUnitDemo` (Java 17 or later). Output:

```text
Wrote batch of 3 records, total 600 VND
Wrote batch of 2 records, total 900 VND
Total by order: {DH-1=400, DH-2=700, DH-3=400}
```

**What the program illustrates:**

- `amountVnd` is a **value**; `PaymentEvent` is a **record** with context.
- `toBatches(dataset, 3)` creates two **count-based microbatches** of sizes 3 and 2; `List.copyOf` keeps each batch as an independent list snapshot.
- `writeBatch` represents I/O at the **batch unit**. The sample function only prints output; it **does not actually write to a database** or provide transactions.
- `totalByOrder(dataset)` computes over the **dataset scope**, without requiring the dataset to fit in a single batch in a real distributed system.
- `validate` demonstrates fail-fast behavior. To continue processing valid records, an error channel or per-record validation result is needed instead of halting everything.

The batching function above handles a **finite list** and flushes only by `maxSize`. For an unbounded stream, you also need a timer, byte limit, completion/cancellation signals, backpressure, and recovery rules when a write fails. In addition, when summing money using `long`, a real system must account for overflow risk and currency representation policies.

## 9. How Does the Unit of Processing Affect Graphs and Scheduling?

A graph can change the **token unit on edges** as data passes through nodes:

```mermaid
flowchart LR
    S["Source<br/>PaymentEvent"] --> V["Validate<br/>1 record/turn"]
    V --> G["Group<br/>1 → N"]
    G --> W["BulkWrite<br/>1 batch/turn"]
    W --> U["Unpack result<br/>N → record results"]
    U --> O["Ack / Retry"]
```

The **cardinality** of each node must be specified clearly:

- **1 → 1:** normalizes one record, produces one record.
- **1 → 0 or 1:** filters out records that do not satisfy a condition.
- **1 → N:** splits one record into multiple child events, or emits across multiple branches.
- **N → 1:** aggregates or groups into a batch.
- **N → M:** joins, windows, or complex transformations that can change element counts.

If an `N → 1` node waits for "all N" while the source may end after N-1 elements, there must be a rule to **flush the final batch or discard the batch**. If a downstream node expects one result per record, the batch-writing node must **map results back to the original records** using `eventId` or a well-defined ordering contract, rather than assuming every batch write succeeds completely.

### Ordering and Keys

Suppose events with the same `orderId` must be processed sequentially. If records are batched and multiple batches are sent in parallel across multiple workers, records for the same order may be processed out of order even if the source emits in strict FIFO order. This requires a key-based partitioning strategy, per-partition ordering guarantees, or order-independent result resolution.

### Parallelism and Work Granularity

Large batches reduce the number of tasks to schedule, but each task runs longer, which can cause uneven load distribution. Very small batches create many tasks, increasing scheduler and communication overhead. When multiple workers are available, consider both the **number of partitions** and the **number of batches that can run concurrently**; a huge dataset with only one partition can still limit parallelism.

## 10. Backpressure, Memory Limits, and Multi-Element Streams

Batch size alone does not capture total memory usage. If each worker allows `B` pending batches, each batch holds at most `N` records, and each record averages `S` bytes of payload, the pending payload size is approximately:

```text
M_payload ≈ B × N × S
```

For example, with `B = 4`, `N = 100`, `S = 2 KiB`, payload is roughly `800 KiB` per worker. This estimate **excludes** object overhead, serialization, indexes, library buffers, response payloads, and record-size variance. It should not be used directly as an actual RAM allocation limit.

If a producer emits 1,000 records/second while a consumer processes 700 records/second, backlog grows by an average of about `300 records/second` if the source is not throttled and data is not dropped. Changing the batch size does not solve a sustained rate mismatch on its own; you need inflight limits and **backpressure propagated** to the source, increased consumer capacity, or appropriate durable buffering.

In **Reactive Streams**, a `Subscriber` regulates demand using `Subscription.request(n)`. Be sure to understand the unit of `n`:

- With `Flow.Publisher<PaymentEvent>`, `request(10)` grants permission to receive at most **10 records**.
- With `Flow.Publisher<List<PaymentEvent>>`, `request(10)` grants permission to receive at most **10 batches**, which may correspond to hundreds or thousands of records.
- If a batch has variable size, limiting by batch count is **not equivalent** to limiting by byte count or record count.

A subscriber can accumulate records into count-based batches, but should request more only when it has capacity to hold/write a new batch. If `onNext` simply pushes records onto an unbounded queue and immediately calls `request(1)`, the overload point has merely been shifted into the internal queue.

`CompletableFuture` fits when a task returns **a single result** and dependent steps are chained with `thenApply`, `thenCompose`, and `thenCombine`. A future can represent the result of **one record**, **one batch**, or **one dataset**; the type `CompletableFuture<T>` does not dictate the business unit. Creating unbounded futures per record does not provide backpressure automatically; concurrency and pending task limits are still required.

## 11. Time Boundaries: Batch, Window, Watermark, and Checkpoint

These four concepts all relate to grouping data, but they answer different questions:

| Concept | Question it answers |
|---|---|
| **Microbatch** | How much data is processed in **one execution turn**? |
| **Window** | Which events belong to **the same aggregation**? |
| **Watermark** | How far does the system estimate **event time** has progressed, to decide when results can be closed/emitted? |
| **Checkpoint** | What state and progress are saved so the system can **recover** after failure? |

For example, suppose a payment stream has event times `08:00:10`, `08:00:20`, `08:01:05`. Even if all three arrive in the same microbatch at `08:01:10`, an aggregation over **one-minute windows** may need to place them into two separate groups. An event from minute `08:00` may arrive after the next microbatch has already run; late-data policies and watermarks must be defined separately.

Checkpoints also do not implicitly align with batch boundaries. An engine may checkpoint after multiple batches or at independent intervals. Guarantees against data loss or duplication must rely on the source–processing–sink protocol and recovery state, rather than expecting "batch writing equals exactly-once".

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Choosing a scalar and losing keys/units | Mismatched data, impossible to trace | Keep the record or carry the corresponding metadata |
| Treating a record as a transaction | Partial writes even with a valid schema | Specify atomicity/commit contracts separately |
| Flushing only when a batch reaches N | Low-traffic streams wait forever; trailing batch lost on close | Add timeout, completion signal, and final flush |
| Batching by count without byte limits | Large records cause OOM/request-size errors | Set both max count and max bytes |
| Retrying the whole batch when only a few records fail | Duplicate writes for records that succeeded | Per-record results, idempotency keys |
| Fanning out the same mutable batch to multiple branches | Branches mutate each other's data | Use immutable data or intentional copies |
| Calling `request(n)` while forgetting element type | Granting permission for too many records/batches | Explicitly document element unit `T` of `Publisher<T>` |
| Treating a microbatch as an event-time window | Incorrect aggregations at time boundaries | Define windows, event time, and watermarks separately |
| Splitting batches regardless of key ordering | Records for the same entity arrive out of order | Partition by key, preserve order, or use idempotent logic |
| Loading an entire dataset into one process | OOM and parallelism bottleneck | Partitioning, streaming aggregation, or distributed reduce |

## 13. Decision Process for a Dataflow Edge

When designing a new node, ask these questions in order:

1. **What information does the transformation need?** An independent value, all fields of a record, a related group, or an entire dataset scope?
2. **What semantics cannot be lost?** Keys, timestamps, ordering, currency units, schema version, record-to-record relationships?
3. **Where is the completion boundary?** A processed record, a full/timed-out batch, a closed window, or a complete dataset snapshot?
4. **At what unit are results and errors returned?** One result per input or an aggregate result; are there per-element partial failures and retries?
5. **How fast are the source and sink?** What max count, max bytes, max wait, inflight batch limit, and backpressure are needed?
6. **Must ordering or per-key consistency be preserved?** If so, define partitioning and how results are combined.
7. **Is result reproducibility required?** Where are schema versions, snapshots, watermarks/cutoffs, checkpoints, and idempotency needed?

A helpful design principle: **start from the smallest business unit that still carries enough information to produce a correct result**, then decide how to group those units into batches/partitions to meet performance goals. This lets you optimize the system without blurring the data contract.

## 14. Practice Exercises

A system receives **2,000 transactions/second**. Each transaction contains `eventId`, `accountId`, `amountMinor`, `currency`, and `occurredAt`. The system must: (a) reject invalid events, (b) write all valid events to a data store, (c) sum transactions by `accountId` in 1-minute event-time windows, and (d) generate a daily report.

Propose an appropriate unit of processing for each step and answer:

1. Why should the validation step take a record rather than only `amountMinor`?
2. Writing to the data store can take microbatches of 200 records. If at some point only 37 valid records remain and the source ends, what should happen?
3. With `Publisher<List<PaymentEvent>>`, does `request(4)` mean at most 4 records or 4 batches?
4. Is a one-minute window synonymous with a 200-record batch?
5. If a batch has 199 records written successfully and 1 record fails, is it safe to retry the entire batch without a deduplication key?
6. If each record averages 1 KiB of payload and 5 batches of 200 records are pending, approximately how much total payload is pending (excluding overhead)?

**Suggested Answers:**

1. Validity depends on multiple fields: identity, account, currency, timestamp, and amount; losing context makes validation incomplete.
2. Flush a **final batch of 37 records**, or follow the published completion policy; never silently drop records.
3. At most **4 batches**, because the elements emitted by the publisher have type `List<PaymentEvent>`.
4. No. A window groups by **event time**; a batch groups for execution purposes. A single window can span multiple batches.
5. Not safe if the write operation is non-idempotent. Per-record results or dedup/idempotency are needed to retry safely.
6. `5 × 200 × 1 KiB = 1,000 KiB`, roughly **0.98 MiB** of payload, excluding object overhead and other buffers.

### Key Takeaways

**Value** fits simple transformations; **record** preserves business semantics; **microbatch** is an optimization choice for processing/I/O calls; **dataset** defines the logical scope of a computation. Whenever the unit changes between dataflow nodes, clearly document data type, cardinality, keys, ordering, completion boundaries, error handling, capacity, and backpressure. Choosing the right unit keeps the pipeline both **semantically accurate** and capable of meeting target latency, throughput, and scalability.
