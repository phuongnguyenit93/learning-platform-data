# Shuffling and Exchanging Data Over the Network

In a distributed dataflow pipeline, tasks can run across many different workers. When a step needs data from multiple upstream workers, the system must **repartition the data and move records to the right target workers**. This process is commonly called **shuffling**. It is an important boundary between stages because data may need to be serialized, written to memory/disk, transmitted over the network, received on another worker, and then sorted or grouped.

For example, a set of transactions is read and mapped in parallel across multiple machines. If total revenue needs to be calculated by `customerId`, all transactions for the same customer must be brought to the same target partition for reduction. Those transactions may initially be scattered across many workers, so the system must exchange data over the network.

Shuffling is often one of the largest costs in distributed processing. It consumes network bandwidth, CPU for serialization/deserialization, memory for buffers, and disk for spills/intermediate data. If partitions are skewed, one worker can receive excessive data and become a bottleneck even after other workers have finished.

This lesson belongs to the **Distributed Execution** chapter of the `DATAFLOW_PROGRAMMING` module. We will explore shuffle boundaries, map-side partitioning, all-to-all exchanges, hash/range partitioning, serialization, skew, spilling, backpressure, retries/checkpoints, and implement a small shuffle in Java.

## Learning Objectives

After this lesson, you can:

1. Explain why a dependency between two stages requires a shuffle when data must change partitions by key.
2. Describe the lifecycle of map output, partition blocks, network fetching, and reduce-side merging.
3. Distinguish between hash partitioning, range partitioning, and broadcast exchange.
4. Estimate shuffle costs in terms of bytes, partition counts, block counts, and fan-out.
5. Identify data skew, hot keys, small files, and ways to mitigate their impact.
6. Explain serialization, compression, spill-to-disk, and map-side combining.
7. Design backpressure, retries, checkpointing, and duplicate handling for network exchanges.
8. Implement partitioning/shuffling/reducing on a sample dataset and understand the limits of local simulation.

## 1. What Is a Shuffle?

Shuffling is the process of **exchanging and redistributing records across partitions** to satisfy the data requirements of a downstream step. Before a shuffle, records are typically distributed according to how the source was read or upstream partitioning. After a shuffle, records are grouped into target partitions, usually based on a key.

```mermaid
flowchart LR
    subgraph M["Map workers"]
        M1["Mapper 1"]
        M2["Mapper 2"]
        M3["Mapper 3"]
    end
    M1 --> S["Shuffle exchange"]
    M2 --> S
    M3 --> S
    S --> R1["Reducer 1: keys A, D"]
    S --> R2["Reducer 2: keys B, E"]
    S --> R3["Reducer 3: keys C, F"]
```

For example, when grouping by `customerId`: whichever mapper reads a record for customer `C42` computes the same target partition for that key. Consequently, all `C42` records are transferred to the same reducer, where customer aggregates can be computed.

### When Does Shuffling Typically Occur?

- `groupByKey` or `reduceByKey`: gathering records by key across multiple partitions.
- Joining two datasets by key: records with the same join key must be colocated or exchanged to match.
- Global sort/range sort: records must be distributed by target value ranges.
- Repartition/coalesce with data exchange: changing how partitions are divided across workers.
- Certain distributed aggregations or windows: per-key/window state must be routed to the partition owning that state.

Not every transition between two actors requires a shuffle. An independent per-record `map` usually preserves partitions and creates only a **narrow dependency**. A shuffle typically corresponds to a **wide dependency**: a downstream partition may need data from multiple upstream partitions.

### Narrow Dependencies vs. Wide Dependencies

| Dependency Type | Data Relationship | Examples | Scheduling Implication |
| --- | --- | --- | --- |
| **Narrow** | Each downstream partition only needs one or a few specific upstream partitions | `map`, `filter`, `mapPartitions` | Can be pipelined within the same stage with minimal network exchange. |
| **Wide** | A downstream partition needs data from many upstream partitions | `groupByKey`, repartition, keyed join | Usually creates a stage boundary and a shuffle exchange. |

Stage boundaries allow the runtime to finish map tasks, publish output metadata, and only then let reduce tasks fetch data. Some engines support pipelined/batched exchanges or streaming shuffles, yet wide dependencies still require a mechanism to distribute data across partitions.

## 2. Lifecycle of a Shuffle

A common implementation has two sides: **shuffle write** upstream and **shuffle read** downstream.

```mermaid
sequenceDiagram
    participant M as Map task
    participant L as Local storage
    participant N as Network
    participant R as Reduce task
    M->>M: Map records to key/value
    M->>M: Select target partition
    M->>L: Buffer / sort / spill partition blocks
    M->>L: Write data and index/metadata
    R->>L: Retrieve map output metadata
    R->>N: Fetch blocks from map workers
    N-->>R: Return partition blocks
    R->>R: Merge / sort / group / reduce
```

### Step 1: Map and Partition

The map task reads an input partition and transforms records into key/value pairs or intermediate structures. For each output, the partitioner determines the target reducer/partition. A mapper can typically produce data for multiple reducers.

### Step 2: Buffer and Write Map Output

The runtime groups output by target partition. Depending on the engine, data can be buffered in memory, sorted by partition/key, serialized, and written into one or more segments. When buffers fill up, data can be spilled to local disk. Metadata records block locations, sizes, and checksums.

### Step 3: Publish Metadata

When a map task finishes, the runtime publishes output metadata so reducers know which blocks reside on which workers. This metadata may be stored in a driver/coordinator, a shuffle service, or a dedicated management system.

### Step 4: Network Fetch

The reducer requests blocks belonging to its partition from multiple map workers. Blocks can be fetched in parallel, in batches, with retries and limits on in-flight requests. If the mapper and reducer are on the same host, the runtime can read locally instead of transmitting over the network.

### Step 5: Merge and Process

The reducer merges segments, decompresses/deserializes them, optionally merge-sorts by key, groups values sharing the same key, and executes reduce/aggregate operations. Results are emitted to the next stage or a sink.

### Map Output Can Be Intermediate Data

Map output can often be regenerated by rerunning the map task from the original input if a worker loses local data. Thus, local shuffle files are not necessarily durable storage. If the runtime uses a remote shuffle service or durable storage, recovery semantics differ; block retention duration and handling of worker/host loss must be clearly defined.

## 3. Choosing the Target Partition

The partitioner decides which downstream partition a record belongs to. A good partitioner must be consistent across workers, distribute load reasonably, and be compatible with join/group semantics.

### Hash Partitioning

With `P` partitions, a hash partitioner typically computes:

\[
partition(key)=hash(key)\ mod\ P
\]

In code, use modulo handling negative numbers, such as `Math.floorMod(hash, P)`. Every record with the same key must yield the same partition. Therefore, the hash function and key normalization rules must be consistent across tasks, application versions, and compatible runs.

The advantage of hash partitioning is fast computation, no need to know value distributions in advance, and fairly even key dispersion given a good hash. The downside is that it does not preserve global order; adjacent keys do not necessarily land in the same partition.

**Implementation note for distributed environments:** do not use identity hashes or hashes dependent on object memory addresses. For complex keys, define a canonical representation and a stable hash; changing the hash algorithm or partition count can move records across partitions and require reshuffling.

### Range Partitioning

A range partitioner divides the key domain along ordered boundaries. For example, with numeric keys and three partitions:

```text
P0: key < 100
P1: 100 <= key < 500
P2: key >= 500
```

The advantage is preserving order across partitions and supporting range queries/global sorts. The downside is having to choose boundaries; if data clusters in one region, one partition receives disproportionately many records. Many engines sample data to estimate boundaries, but samples may not accurately reflect real data or may drift over time.

### Broadcast Exchange

If one side of a join is small, the runtime can broadcast the entire small dataset to every worker processing the large side, rather than shuffling both sides by key. This avoids repartitioning large data, though it replicates the small dataset across many workers and increases network/memory usage proportionally to the worker count.

```mermaid
flowchart TD
    S["Small table"] --> B["Broadcast to workers"]
    B --> W1["Worker 1 joins local big partition"]
    B --> W2["Worker 2 joins local big partition"]
    B --> W3["Worker 3 joins local big partition"]
    L["Large table partitions"] --> W1
    L --> W2
    L --> W3
```

Broadcast is appropriate when the small side fits within each worker's memory budget and can be transferred to workers within an acceptable timeframe. Misestimating size can cause broadcast tables to exhaust worker memory.

### Comparing the Strategies

| Strategy | Goal | Strengths | Risks/Costs |
| --- | --- | --- | --- |
| **Hash partitioning** | Distribute keys by hash | Simple, relatively even spread with a good hash | Does not preserve order; hot keys still skew. |
| **Range partitioning** | Distribute by key intervals | Supports sorting/range scans | Misaligned boundaries yield uneven partitions. |
| **Broadcast** | Replicate small side to every worker | Avoids shuffling the large side | Increases network and memory with worker count. |
| **Round-robin** | Distribute records evenly without keys | Simple record-count balancing | Does not colocate same keys; unsuitable directly for keyed reduces/joins. |

## 4. All-to-All Exchange and Block Counts

Suppose there are `M` map tasks and `R` reduce partitions. In a common shuffle-block model, each mapper can produce up to one block per reducer. The potential number of blocks is approximately:

\[
B_{max}=M\times R
\]

For example, `M=200` and `R=100` can create up to `20,000` blocks, including many very small or empty blocks depending on the engine. Thus, increasing the partition count is not free: metadata, file/segment counts, connections, request scheduling, and merge overhead can all rise.

### Fan-Out and Fan-In

- **Fan-out:** one map task can send data to multiple reduce partitions.
- **Fan-in:** one reduce task can fetch data from multiple map tasks.
- **All-to-all:** topologically, every mapper may have output for every reducer; in practice some blocks may be empty and the runtime may coalesce/pack multiple blocks.

A reducer must gather blocks from many sources. If each block is too small, request/metadata overhead dominates the payload. If blocks are too large, memory pressure and retry time for a failed block can be high.

### Choosing the Partition Count

Partition count affects parallelism, individual task size, and overhead. There is no single optimal number for every workload.

| Too Few Partitions | Too Many Partitions |
| --- | --- |
| Fewer reducers run concurrently; each partition is large; prone to spilling and stragglers. | Many small tasks/blocks; increased scheduling, metadata, and connection overhead. |
| May underutilize available CPUs/workers. | May spend excessive time initializing and merging many segments. |

When choosing, consider total bytes after map-side combine/compression, core/worker counts, per-task memory, target block size, key count, and skew distribution. Measure actual runtime behavior and tune rather than relying solely on record counts.

## 5. Serialization and Intermediate Data Formats

In-memory records are typically objects or language-native structures. To send them over the network or write blocks, the runtime must convert them into byte sequences (**serialization**). Receiving workers decode them (**deserialization**) before processing.

A shuffle format must balance:

- **CPU cost:** how fast encoding/decoding runs.
- **Encoded size:** byte footprint after serialization.
- **Schema:** data types, fields, nullability, and versioning.
- **Compatibility:** whether workers on different versions can read the payload.
- **Memory allocation:** temporary objects and copies generated.
- **Random access/sorting:** whether key comparisons, indexing, and segmented reads are supported efficiently.

### Row Format vs. Columnar Format

| Format | Characteristics | Suitable Use Cases |
| --- | --- | --- |
| **Row-oriented** | Fields of a record sit adjacent to each other | Record shuffles needing full deserialization or row-by-row processing. |
| **Columnar** | Values of the same column are stored together | Analytics, column projection, type-specific compression. |
| **Binary key/value** | Keys and values have explicit encoding, sortable/indexable by key | Group-by, reduce, join, and partition exchanges. |

No format is universally fastest. If downstream only needs `customerId` and `amount`, columnar/projection pushdown avoids transferring unused fields. If full objects must be processed individually, row/binary records can be simpler.

### Schema Evolution

If producers and consumers deploy different versions, payloads need a schema ID/version or a compatibility contract. Changing field types, adding required fields, or altering encodings without coordination can prevent reduce tasks from reading map outputs. Intermediate data crosses stage boundaries, so schemas must stay stable at least as long as shuffle data remains in use.

### Compression

Compression reduces bytes sent over the network and disk, at the expense of CPU for compression/decompression. Benefits depend on data repetition, entropy, block size, and CPU/network speeds. Compressing large blocks is generally more effective than compressing small individual records, though it increases latency before a block is ready and may require extra memory.

Measure `bytes_before_compression`, `bytes_after_compression`, CPU time, and end-to-end shuffle duration. A high compression ratio does not guarantee a faster job if CPU is already the bottleneck.

### Protecting Data in Transit

In multi-tenant environments or across untrusted networks, peer authentication, block-read authorization, and transport encryption (e.g., TLS) are needed. If intermediate data contains sensitive information, define encryption at rest, retention duration, and cleanup on local disk/remote shuffle storage. Block metadata also needs access control because it exposes workload locations and structure.

## 6. Map-Side Combining and Reducing Network Traffic

For associative and commutative aggregations, mappers can merge values with the same key right on the worker before shuffling. This is **map-side combining**.

For instance, suppose you need to sum quantities by `productId`. If a mapper reads 10,000 records spanning only 100 distinct products, instead of sending 10,000 `(productId, quantity)` pairs, the mapper can send at most about 100 partial-sum pairs to the target partition.

```mermaid
flowchart LR
    A["Mapper input records"] --> G["Local combine by key"]
    G --> P["Partition partial aggregates"]
    P --> N["Network shuffle"]
    N --> R["Reducer combines partials"]
    R --> O["Final aggregate"]
```

### Applicability Conditions

Map-side combining works when an operation can be grouped associatively and intermediate results can be merged further:

- Sum: add partial sums.
- Count: add partial counts.
- Min/max: take min/max of partials.
- Average: do not average sub-averages; pass `(sum,count)` and compute `sum/count` at the end.

For non-associative operations, grouping order cannot be changed arbitrarily. For example, subtraction or ordered string concatenation can yield different results when combined per partition. Clarify semantics before enabling a combiner.

### Combining Differs from Reducing

A combiner is a local optimization; the runtime may invoke it zero, one, or multiple times depending on the engine. Hence, combiners must be idempotent under repeated application and must not rely on running exactly once. The final reducer still must merge all partial results from mappers.

### Correct Average Example

Suppose mapper 1 has `[10, 20]` and mapper 2 has `[100]`. Local averages are `15` and `100`; averaging those two numbers gives `57.5`, which differs from the global average `130/3 ≈ 43.33`. Passing partial `(sum,count)` gives `(30,2)` and `(100,1)`; the reducer computes `(30+100)/(2+1)` and gets the right result.

## 7. Data Skew and Hot Keys

**Data skew** happens when data or work is distributed unevenly across partitions. Total workload may be moderate, yet one reducer receives most of the data, runs far longer than others, and holds the stage open. A partition with an excessively frequent key is often called a **hot key**.

For example, if 40% of transactions have `customerId = UNKNOWN`, a hash partitioner sends nearly all of those records to one reducer. Hash partitioning does not automatically fix hot keys because matching keys must be routed consistently to the same partition for correct grouping/reducing.

### Signs of Skew

- A few reduce tasks have input bytes/records much larger than the median.
- Most tasks finish quickly while the stage waits on one or two stragglers.
- Spilling, GC, or peak memory concentrates on specific workers.
- Reducer fetch/merge times vary dramatically.
- One key or range accounts for a large share of the distribution.

### Mitigation Approaches

| Technique | Approach | Conditions / Trade-offs |
| --- | --- | --- |
| **Salting hot keys** | Add salt to split a hot key into multiple sub-keys, partially aggregate, then merge a second time | Requires associative aggregation; final output must still merge partials. |
| **Adaptive partitioning** | Observe actual sizes and split/merge partitions or split skewed partitions | Requires runtime support and may add stages/metadata. |
| **Range boundary tuning** | Pick boundaries from samples/distributions | Biased samples or shifting data can reintroduce skew. |
| **Map-side combining** | Merge locally before sending | Cuts traffic when many records share a key on one mapper; does not eliminate hot keys if partial outputs stay huge. |
| **Broadcast small side** | Broadcast the small side to avoid shuffling both sides | Only works if the broadcast side fits in every worker's memory. |
| **Isolate exceptional keys** | Handle hot keys on a separate branch | Increases complexity and must guarantee correct result merging. |

### Salting Example for Sum

Instead of sending every record for key `UNKNOWN` to one reducer, mappers create sub-keys `(UNKNOWN, salt)` with salt drawn from a finite range. Stage-one reducers compute partial sums per sub-key; stage two strips the salt and sums partials back to the original key.

Do not apply salting mechanically to every operation. For average, partials must be `(sum,count)`; for distinct count, median, or complex stateful aggregations, an appropriate merge algorithm is needed. If stage-two output is still huge, the bottleneck may simply shift to the final stage.

## 8. Spill-to-Disk and Memory Management

Shuffles can generate more intermediate data than a task's memory can hold. When buffer/sort state exceeds a threshold, the runtime typically **spills** part of the data to local disk, then merges segments during reduction.

```mermaid
flowchart TD
    I["Incoming map records"] --> B["In-memory shuffle buffer"]
    B --> C{"Memory threshold reached?"}
    C -->|"No"| B
    C -->|"Yes"| S["Sort/encode and spill segment"]
    S --> B
    B --> F["Map task finish"]
    F --> M["Merge spill segments / final output"]
```

Spilling allows processing datasets larger than memory, but at a cost:

- Disk write/read and merge I/O.
- Many small segments increase file handles and merge overhead.
- Deserialization/decompression can trigger heavy allocations.
- A full or slow local disk can fail the task.
- Excessive spilling can prolong stages and contend with other workloads on the same host.

### Reducing Memory Pressure

1. Use map-side combining to cut record counts before shuffling when semantics allow.
2. Retain only fields needed downstream; avoid serializing large unused payloads.
3. Tune partition counts and block sizes to fit the memory budget.
4. Limit concurrent block fetches and in-flight buffers.
5. Use appropriate compression, measuring both CPU and network.
6. Avoid holding an entire group in memory if streaming by key or spilling is possible.
7. Monitor local disk capacity and clean up intermediate data once no longer needed.

### External Merge

If map tasks write multiple sorted runs, reducers can merge sorted runs sequentially rather than loading everything into RAM. With k runs, a priority queue selects the next element in `O(log k)` per pop while keeping only the head element of each run. Merging still needs I/O buffers and may require multiple passes if the run count exceeds file-handle limits.

## 9. Network Fetching, Backpressure, and Flow Control

Reducers typically fetch blocks from many mappers. Fetching everything at once can overload network connections, file descriptors, memory buffers, and remote workers. Fetching too sequentially underutilizes bandwidth and lengthens the stage.

A shuffle service should bound:

- **Concurrent fetches:** number of simultaneous block fetch requests.
- **In-flight bytes:** total bytes requested but not yet consumed/freed.
- **Per-host limits:** preventing one reducer from opening too many connections to the same worker.
- **Retry budget:** retry counts, backoff, and deadlines.
- **Buffer capacity:** cap on received data before downstream merges keep up.

```mermaid
flowchart LR
    R["Reducer fetcher"] --> Q["Bounded receive buffers"]
    Q --> D["Merge / deserialize"]
    D --> C["Consumer / aggregate"]
    C -.->|"Demand / free capacity"| R
    Q -.->|"Full: pause fetch"| R
```

Backpressure can propagate from the reduce operator back to the fetcher, throttling outstanding requests or bytes being received. If the source cannot stop producing map output, data remains in local/remote storage; backpressure controls how much data enters the reducer concurrently.

### Avoiding Head-of-Line Blocking

If one large or slow block stalls the entire fetch queue, smaller blocks can be delayed. Some runtimes allow parallel fetching, prioritizing suitable blocks, or processing per partition/segment. However, too many concurrent requests cause contention and increase memory usage. Measure queue wait, fetch latency, retries, and in-flight bytes.

### Timeouts and Retries

Timeouts should distinguish transient errors from lost workers. Retries need jittered backoff and a total time limit; retrying every block indefinitely can hang a stage forever or overload surviving workers. When local map output is lost along with a worker, the runtime can rerun the map task from checkpointed input or a durable source.

## 10. Reliability: Retries, Recompute, and Checkpointing

Shuffles create intermediate data between stages. If a worker producing map output fails before output is durably protected, reducers may fail to fetch blocks. The runtime needs to know which map task attempt owns a block, which worker holds it, and how it can be regenerated.

### Task Retries and Speculative Execution

- **Map task retry:** rerun the map task from its input partition to regenerate lost blocks or recover from task failure.
- **Reduce task retry:** re-fetch blocks and re-execute partition reduction; ensure old attempts' outputs are not written twice to the sink.
- **Speculative execution:** launch an extra attempt for a slow task; the coordinator commits one valid attempt as official output and discards losing attempts' outputs.

Tasks can run multiple times, so side effects inside map/reduce must be controlled. Ideally map/reduce only produce deterministic intermediate results; committing to external systems should use transactions, idempotency keys, or a commit protocol.

### Block Identity and Metadata

A shuffle block usually needs enough metadata to locate and verify it, for example:

```text
ShuffleBlockId(
    shuffleId,
    mapPartitionId,
    mapAttemptId,
    reducePartitionId,
    segmentIndex
)
```

Metadata can include host/endpoint, file/offset, compressed size, uncompressed size, checksum, schema/codec version, and commit status. If a map task retries, the attempt ID separates old output from new output. Reducers should only fetch outputs recognized by the coordinator.

### Checkpointing and Durable Shuffle

There are two common approaches:

| Intermediate Storage | When a Worker Is Lost | Trade-off |
| --- | --- | --- |
| **Worker local disk** | Map tasks may have to rerun to regenerate blocks | Simple, leverages local disk; coupled to worker/host lifetime. |
| **Remote/durable shuffle storage** | Reducers can re-fetch from surviving storage service | Higher durability and less recompute; adds network hops, storage cost, and an operational service. |

Input/state checkpoints and shuffle metadata must be consistent. Saving committed offsets without corresponding state can lose data; saving state while replaying old offsets can cause duplicate processing. For streaming shuffles, define how checkpoint barriers cover both in-flight data and exchange state.

### Where Should Exactly-Once Be Understood?

An internal shuffle can ensure a partition output is committed per chosen attempt, but that does not automatically make side effects in external databases, APIs, or message brokers exactly-once. If a reduce task retries after writing to a sink, writes must be idempotent or enclosed in a transaction tied to the checkpoint/commit protocol.

## 11. Java 17 Example: Simulating a Hash Shuffle

The following example simulates three map workers generating sales records, partitioning by `customerId`, and then three reducers receiving records belonging to their partitions and summing revenue. Each mapper produces outputs per target partition; the `exchange` step gathers blocks for the same partition from all mappers.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class ShuffleSimulationDemo {
    record Sale(String customerId, long amount) {}
    record KeyValue(String key, long value) {}

    static int partitionFor(String key, int partitionCount) {
        if (partitionCount <= 0) throw new IllegalArgumentException("partitionCount");
        return Math.floorMod(key.hashCode(), partitionCount);
    }

    static Map<Integer, List<KeyValue>> mapAndPartition(
            List<Sale> input, int partitionCount) {
        Map<Integer, List<KeyValue>> output = new HashMap<>();
        for (int p = 0; p < partitionCount; p++) {
            output.put(p, new ArrayList<>());
        }

        for (Sale sale : input) {
            int target = partitionFor(sale.customerId(), partitionCount);
            output.get(target).add(new KeyValue(sale.customerId(), sale.amount()));
        }
        return output;
    }

    static Map<String, Long> reducePartition(List<KeyValue> records) {
        Map<String, Long> totals = new HashMap<>();
        for (KeyValue record : records) {
            totals.merge(record.key(), record.value(), Math::addExact);
        }
        return totals;
    }

    public static void main(String[] args) {
        int reducers = 3;

        // Each list represents an input partition of one map worker.
        List<List<Sale>> mapInputs = List.of(
                List.of(new Sale("C1", 100), new Sale("C2", 50)),
                List.of(new Sale("C1", 75), new Sale("C3", 80)),
                List.of(new Sale("C2", 25), new Sale("C3", 20), new Sale("C1", 25))
        );

        List<Map<Integer, List<KeyValue>>> mapOutputs = new ArrayList<>();
        for (List<Sale> input : mapInputs) {
            mapOutputs.add(mapAndPartition(input, reducers));
        }

        // Shuffle exchange: reducer p fetches block p from every map worker.
        for (int reducer = 0; reducer < reducers; reducer++) {
            List<KeyValue> received = new ArrayList<>();
            for (Map<Integer, List<KeyValue>> mapOutput : mapOutputs) {
                received.addAll(mapOutput.get(reducer));
            }

            Map<String, Long> result = reducePartition(received);
            System.out.println("reducer-" + reducer + " -> " + result);
        }
    }
}
```

Output yields customer totals `C1=200`, `C2=75`, `C3=100`. All records for the same customer go to the same reducer because the partitioner uses the same hash function and partition count.

### What Does This Simulation Omit?

- Does not serialize data to bytes or transmit over sockets/network.
- No compression, block indexes, checksums, retries, or worker failures.
- Map outputs remain in one process's memory.
- `String.hashCode()` suits a single-runtime Java example; multi-language systems need canonical key encoding and a stable hash contract.
- Does not handle hot keys or adaptive partitioning.

The purpose of the example is to clarify the routing flow: **map produces key/value → partitioner selects reducer → exchange gathers blocks → reducer groups/aggregates**.

## 12. Push Exchange, Pull Exchange, and Shuffle Services

Data can move over the network under different models. The main differences lie in who initiates sending, who requests blocks, and who manages intermediate storage.

| Model | How It Works | Advantages | Trade-offs |
| --- | --- | --- | --- |
| **Push-based** | Mappers push blocks to reducers or an exchange service as produced | Can reduce fetch wait after the map stage; fits pipelined streaming exchanges. | Reducers can be overwhelmed if upstream pushes fast; needs flow control and buffering. |
| **Pull-based** | Reducers request blocks from mappers when ready to process | Reducers pace fetching by capacity; easier to bound in-flight data. | More request/metadata traffic; reducers may wait for map outputs to finish. |
| **Hybrid** | Mappers write blocks to storage/service; reducers pull in batches or service pushes notifications | Decouples storage from workers and balances fetches. | Adds an operational component and failure modes. |

### Direct Worker Exchange

Mappers keep map outputs on local disk and reducers fetch directly from workers. This leverages worker resources, but reducers depend on live workers and reachable network endpoints. If a worker terminates or a disk fails, the runtime must recompute or use replicas.

### Remote Shuffle Service

A dedicated shuffle service receives and stores intermediate blocks outside the lifecycle of compute workers. Compute workers can restart while blocks remain intact within retention windows. This reduces local-disk/worker coupling, but adds network hops, storage quotas, service availability dependencies, and operational cost. Block ownership, replication, cleanup, and authorization must be defined.

### Choosing a Model by Workload

- Large batch where the map stage finishes before reduce: pull-based fetch from local/remote shuffle storage is usually easier to control.
- Streaming/low-latency exchanges: push or hybrid can emit blocks early, provided backpressure is enforced.
- Ephemeral workers or frequent autoscaling: a remote shuffle service helps decouple compute lifecycles from intermediate data.
- Cross-zone networks or multi-tenancy: enforce bandwidth limits, quotas, and placement so one job does not saturate the network.

## 13. Estimating Shuffle Cost

A simple cost model can separate components:

\[
T_{shuffle} \approx T_{serialize} + T_{write} + T_{network} + T_{fetch} + T_{merge} + T_{spill}
\]

Components can overlap in asynchronous pipelines, so the formula is an analytical framework rather than an exact sum in every runtime.

Given `D` bytes of intermediate data after compression and effective network bandwidth `BW`, an ideal lower bound for transfer time is:

\[
T_{network} \ge \frac{D}{BW}
\]

For example, transferring 120 GB over an effective 2 GB/s network has a lower bound of roughly 60 seconds, excluding contention, protocol overhead, retries, disk I/O, and serialization/deserialization time. If map-side combining cuts data down to 30 GB, the lower bound drops to around 15 seconds at the same bandwidth.

### Local Bytes vs. Network Bytes

Not all map output must cross the network: blocks on the same host as the reducer can be read locally, depending on the scheduler/runtime. Conversely, replication or a remote shuffle service can make transferred/stored bytes exceed the logical payload. When measuring, distinguish:

- Logical output bytes before serialization.
- Serialized bytes before compression.
- Compressed shuffle bytes.
- Remote bytes fetched over the network.
- Local bytes read.
- Spill bytes read/written on disk.

Do not cite a single `shuffle bytes` number without knowing which layer it measures; comparing jobs or frameworks can mislead if metric definitions differ.

## 14. Observing and Diagnosing Shuffles

Commonly useful metrics:

| Metric | Meaning |
| --- | --- |
| `shuffle_write_bytes{stage}` | Map output bytes written. |
| `shuffle_read_remote_bytes{stage}` | Bytes reducers fetch over the network. |
| `shuffle_read_local_bytes{stage}` | Bytes read locally. |
| `shuffle_blocks_total{stage}` | Number of blocks/segments created or fetched. |
| `shuffle_fetch_wait_seconds{stage}` | Time reducers spend waiting to fetch blocks. |
| `shuffle_spill_bytes{stage}` | Bytes spilled to disk. |
| `shuffle_compression_ratio{stage}` | Compressed/uncompressed ratio as defined by the metric. |
| `shuffle_partition_records{partition}` | Record count per partition to detect skew. |
| `shuffle_retry_total{stage,reason}` | Number of fetch/task retries. |
| `shuffle_in_flight_bytes{worker}` | Bytes currently in transit/buffered. |

### Interpreting Symptoms

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Map stage fast, reduce stage slow | Network fetch, skew, merge, or spill | Remote bytes, fetch wait, partition sizes, and spills. |
| One reducer markedly slower | Hot key or skewed range boundaries | Key distribution and bytes/records per partition. |
| Many small blocks | Partition count too high or fragmented map output | Block count, task count, and metadata overhead. |
| High network, low CPU | Large payloads, low compression, or huge fan-out | Compressed bytes, codec, and map-side combine. |
| High CPU, low network | CPU-bound serialization, compression, or merging | CPU profile, allocations, and codec cost. |
| Rising fetch retries | Unstable workers/network/storage | Timeouts, endpoint health, disk, and retry reasons. |
| Heavy spill and rising GC | Memory buffers/sort state exceed budget | Task memory, partition size, concurrency, and record width. |

Keep metric labels bounded to stage, worker pool, and finite reason groups. Do not attach individual `customerId`, `recordId`, or block IDs as labels because cardinality can explode with data size.

## 15. Workflow for Designing a Shuffle Stage

Before introducing a shuffle into a pipeline, follow these steps:

1. **Identify the dependency:** which key must downstream group/join/sort on; is repartitioning truly needed?
2. **Choose the partitioner:** hash for key distribution, range for ordering/intervals, broadcast if one side is small.
3. **Choose the partition count:** base on post-combine/compression bytes, memory, workers/cores, block size, and overhead.
4. **Reduce data before shuffling:** projection, filtering, map-side combining, or pre-aggregation if semantics allow.
5. **Choose encoding/codec:** compatible schema, efficient serialization, and compression balancing CPU/network.
6. **Set bounds:** in-flight bytes, concurrent fetches, per-host connections, buffers, and spill budgets.
7. **Design skew strategy:** measure key distributions; decide on salting, adaptive partitioning, or a hot-key branch.
8. **Define recovery:** regenerable or durable map output; task retries, attempt commits, checkpoints, and sink idempotency.
9. **Measure end-to-end:** remote bytes, fetch wait, spills, partition skew, reducer duration, and network saturation.

### When Should Shuffling Be Avoided?

- If downstream only transforms records independently, keep current partitions and use narrow transformations.
- If only local aggregation followed by further aggregation is needed, use map-side combining to shrink bytes.
- If one join side is small and fits in memory, consider broadcast.
- If only top-k is needed, use a top-k algorithm rather than globally sorting all data.
- If key partitioning must be preserved across multiple subsequent operations, reuse the partitioner while semantics and partition counts still match.

Avoiding shuffles is not an absolute goal. An intentional shuffle can balance data better and make multiple downstream operations more efficient. Base decisions on total graph cost, not a single stage.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using different partitioners on two join sides | Same key lands in different partitions, causing missed matches or requiring another shuffle | Use the same partitioning contract, key normalization, and partition count. |
| Unstable hashing across workers/languages | Same key routed inconsistently | Canonical encoding and a versioned hash algorithm. |
| Choosing too few partitions | Large tasks, spilling, low parallelism, and stragglers | Increase partitions or adaptively split by actual bytes. |
| Choosing too many partitions | Small blocks, higher metadata and scheduling overhead | Tune to data volume and target block size. |
| Ignoring hot keys | One reducer receives most of the data | Salting, two-stage aggregation, or skew-aware joins. |
| Combining averages by averaging local averages | Wrong result when mappers have different record counts | Combine `(sum,count)` and compute average in the final reducer. |
| Unbounded buffers/fetches | OOM, connection exhaustion, or network congestion | Bounded buffers, in-flight byte limits, and backpressure. |
| Non-idempotent sink writes on retry | Duplicate results when a reduce attempt reruns | Commit protocol, transactions, or idempotency keys. |
| Deleting intermediate blocks too early | Reducers/retries cannot fetch data | Manage retention by stage completion/checkpoint. |
| Looking only at total shuffle bytes | Misses skew or a single straggler partition | Inspect per-partition bytes/records, p50/p95/max, and task durations. |

## 17. Self-Check Exercises

**Question 1.** Why do `groupByKey` or keyed joins usually create wide dependencies and shuffles?

**Answer:** Records with the same key can live in many upstream partitions. They must be transferred to a common target partition to group/join, so one downstream partition needs data from multiple upstream partitions.

**Question 2.** There are 120 map tasks and 80 reduce partitions. Under a model where each mapper creates up to one block per reducer, how many potential blocks exist?

**Answer:** `120 × 80 = 9,600` blocks, before accounting for empty blocks or runtime coalescing into segments.

**Question 3.** When does hash partitioning still suffer skew despite a well-distributed hash function?

**Answer:** When a single key appears at very high frequency. All records for that key must still reach the same partition for correct keyed aggregation/joining; a good hash does not split one key across multiple reducers.

**Question 4.** Two mappers produce averages of 10 and 100 respectively. Can you take `(10+100)/2` as the global average?

**Answer:** No, if the two mappers have different record counts. You must combine `(sum,count)` and divide total sum by total count.

**Question 5.** Why can increasing the reducer count make a shuffle slower?

**Answer:** Potential block count `M×R`, metadata, requests, and task scheduling can grow; too many tiny partitions incur more overhead than payload.

**Question 6.** Map output on local disk is lost along with a worker. What can the runtime do?

**Answer:** If input and computation are replayable, rerun the map task to regenerate the blocks; or fetch from remote/durable shuffle storage if the runtime stored a durable copy.

**Question 7.** A reducer receives data faster than it can merge. What should be bounded?

**Answer:** Concurrent fetches, in-flight bytes, per-host connections, and receive buffers; use backpressure to pause fetching when downstream lacks capacity.

**Question 8.** The same key may be hashed on two workers using `hashCode()` of a custom object. What conditions must be guaranteed?

**Answer:** Consistent `equals` and `hashCode`, keys remain immutable after hashing, and implementation/encoding must be stable across workers. Multi-language systems should use canonical encoding and a shared hash contract.

## Takeaways

- **Shuffling** redistributes records across partitions to satisfy downstream grouping, joining, sorting, or state ownership.
- **Wide dependencies** usually create stage boundaries and network exchanges; narrow transformations can usually preserve partitions and pipeline.
- **Partitioners** must be consistent; hash distributes keys, range preserves order intervals, and broadcast fits when one side is small.
- **All-to-all** exchanges have roughly `M × R` potential blocks; too many partitions also incur metadata and scheduling costs.
- **Serialization, compression, spilling, and map-side combining** govern CPU, disk, and network costs; combining is only valid when merge semantics permit.
- **Data skew/hot keys** can bottleneck a single reducer; hash partitioning does not split a single hot key on its own.
- **Backpressure** must limit fetches, in-flight bytes, and buffers to protect reducers/workers.
- **Retries/checkpoints** must coordinate block metadata, task attempts, and sink idempotency; local map outputs may require recomputation on worker loss.
- **Measuring per-partition distributions** matters more than looking at total bytes alone: examine skew, fetch wait, spills, and task durations.

When designing network data exchanges, determine **which worker each record must reach, whether the partitioner is stable, how many bytes will move, and how the system throttles and recovers**. Optimizing from map-side combining through reducer fetching and sink commits as a unified flow makes shuffles far more predictable in performance, reliability, and cost.
