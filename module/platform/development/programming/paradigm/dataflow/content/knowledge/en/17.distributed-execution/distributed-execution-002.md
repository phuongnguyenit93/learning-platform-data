# Splitting Operators into Parallel Execution Instances

## Learning Objectives

After this lesson, learners can:

- Distinguish between a logical operator, a parallel execution instance (subtask), a task, a worker, and a running process.
- Explain operator parallelism and how one operator is split into multiple execution instances processing data concurrently.
- Choose data distribution strategies such as forward, round-robin/rebalance, broadcast, and key-based partitioning.
- Design source parallelism, downstream parallelism, and data exchange points between operators.
- Ensure records with the same key go to the right partition when processing keyed state.
- Analyze processing order, data skew, hot keys, bottlenecks, and speedup limits.
- Understand how changing parallelism affects partitions, state, checkpoints, and rescaling.
- Implement a Java 17 example that partitions records by key across multiple workers and aggregates the results.

In **Dataflow Programming**, a pipeline is represented as operators connected via data streams. As data grows, a single operator instance may not keep up with the input rate. One way to scale is to create multiple execution instances of the same operator so they process different parts of the data concurrently. This organization is called **operator parallelism**.

For example, a pipeline receives transactions, normalizes them, sums by account, and writes results. If there is only one normalization instance, every transaction must go through the same worker. If there are four normalization instances, data can be distributed across four subtasks. However, increasing the number of execution instances only helps when data is partitioned properly, resources are sufficient, and each subtask's state is managed consistently.

## 1. From a Logical Operator to Multiple Execution Instances

An operator in a logical diagram describes a transformation, such as map, filter, aggregate, or join. At deployment time, the runtime can create one or more subtasks to execute that same logic.

```mermaid
flowchart LR
    SRC["Source"] --> MAP["Normalize"]
    MAP --> AGG["Aggregate"]
    AGG --> SINK["Sink"]
```

If `Normalize` has a parallelism of 4, the execution graph can be deployed as follows:

```mermaid
flowchart LR
    SRC["Source partitions"] --> M1["Normalize 0"]
    SRC --> M2["Normalize 1"]
    SRC --> M3["Normalize 2"]
    SRC --> M4["Normalize 3"]
    M1 --> AGG["Downstream exchange"]
    M2 --> AGG
    M3 --> AGG
    M4 --> AGG
    AGG --> SINK["Sink"]
```

The four `Normalize` instances perform the same transformation but process different records. They do not necessarily run on four different machines: the runtime may place multiple subtasks in the same process or distribute them across multiple worker hosts.

### 1.1. Concepts to Distinguish

| Concept | Meaning |
| --- | --- |
| **Logical operator** | Processing operation in a dataflow, e.g., Normalize or Aggregate |
| **Parallelism** | Number of logical execution instances of an operator |
| **Subtask** | A concrete execution instance of an operator, processing a portion of data |
| **Task** | Execution unit scheduled by the runtime; how operators are grouped into tasks depends on the engine |
| **Worker / task slot** | Execution capacity allocated to a task or subtask |
| **Process / container** | Operating system process or environment running one or more workers |
| **Operator chain** | A group of operators that the runtime can fuse/run together to reduce data exchange |

Exact names and packaging differ across frameworks. You should not assume one subtask always corresponds to one process, one container, or one machine.

### 1.2. Parallelism Degree

Let P be the parallelism degree of an operator. When P = 1, the operator has one execution instance. When P = 4, the runtime creates four subtasks that can process concurrently if there are enough workers and data.

Parallelism is a configuration of the number of execution instances, not a guarantee that the system will be P times faster. Efficiency also depends on:

- The ability to split data into independent parts.
- The cost of data exchange between subtasks.
- How balanced the partitions are.
- CPU, memory, network, disk, or GPU capacity.
- Sequential portions of work and source/sink bottlenecks.

## 2. Distributing Data Between Subtasks

When an upstream operator has P execution instances and a downstream operator has Q execution instances, the runtime needs a rule to determine which downstream instance receives a record from a given upstream instance. This rule is called **partitioning** or a **data exchange strategy**.

```mermaid
flowchart TD
    UP["Upstream subtasks"] --> EX["Partitioning / exchange"]
    EX --> D0["Downstream 0"]
    EX --> D1["Downstream 1"]
    EX --> D2["Downstream 2"]
```

### 2.1. Forward / Point-to-Point

Forward sends data from an upstream subtask to the corresponding downstream subtask according to the defined topology. It is typically appropriate when the two operators have compatible parallelism and each partition can continue along the same branch.

Advantages:

- Low routing and network overhead.
- Can preserve locality and reduce serialization.
- Suitable for consecutive steps processing the same partition.

Limitations:

- Does not automatically balance load across downstream instances.
- May not work when parallelism differs between the two ends or when keys need to be redistributed.
- A slow upstream subtask can slow down its corresponding downstream branch.

### 2.2. Rebalance / Round-Robin

Rebalance distributes records in rotation or via a similar balancing mechanism to downstream subtasks:

```text
record 1 -> downstream 0
record 2 -> downstream 1
record 3 -> downstream 2
record 4 -> downstream 0
record 5 -> downstream 1
```

Suitable when records are independent, keeping the same key on one subtask is not needed, and the goal is to split record counts evenly. Rebalance can increase network traffic and does not guarantee balanced processing time if records have vastly different costs.

### 2.3. Key-Based Partitioning

Key-based partitioning routes records by key, typically using a hash:

\[
partition(key)=floorMod(hash(key),P)
\]

Every record with the same key goes to the same partition if the hash function, serialization, and parallelism mapping are consistent.

```mermaid
flowchart LR
    EVENTS["Events"] --> HASH["Hash by accountId"]
    HASH --> P0["Partition 0"]
    HASH --> P1["Partition 1"]
    HASH --> P2["Partition 2"]
    P0 --> A0["State for assigned keys"]
    P1 --> A1["State for assigned keys"]
    P2 --> A2["State for assigned keys"]
```

For example, transactions with `accountId` equal to `account-17` are all routed to the same subtask. That subtask can hold the balance total state for `account-17` without needing distributed locks across workers.

Key-based partitioning is suitable for:

- Aggregating by `customerId`/`accountId`.
- Joining two streams on the same key.
- Stateful processing per device or user.
- Preserving relative ordering of events with the same key if the exchange and operator guarantee it.

### 2.4. Broadcast

Broadcast sends each record to all downstream subtasks. It is appropriate when every subtask needs the same configuration or small reference data to process its local partition.

For example, a policy update needs to reach every worker processing transactions. Broadcast multiplies total traffic by the number of downstream subtasks:

\[
traffic_{broadcast}\approx P_{downstream}\times inputTraffic
\]

Do not broadcast a large data stream indiscriminately, as it duplicates network traffic and can cause every worker to hold duplicate state.

### 2.5. Global / Single Destination

Global partitioning sends every record to a single downstream subtask. It is useful for steps that require sequential processing or global aggregation, but it creates a bottleneck and limits that stage's throughput.

### 2.6. Strategy Comparison

| Strategy | Distribution Method | Keeps Same Key on One Subtask? | Suitable Use Cases |
| --- | --- | --- | --- |
| Forward | Corresponding branch | Not automatically guaranteed if topology changes | Point-to-point pipelines |
| Rebalance | Alternating/balanced by record | No | Independent records, load balancing |
| Key-based | Hash/partition by key | Yes, within the same mapping | Keyed state, aggregation, joins |
| Broadcast | Every record to every subtask | Every subtask gets a copy | Configuration or small reference data |
| Global | All records to one subtask | All keys go to the same place | Sequential/global steps, used with caution |

The strategy names here describe common semantics. A specific framework may have different API names or constraints; always check the contract of the engine in use.

## 3. Sources and Sinks Also Have Parallelism

It is not only mid-pipeline operators that are split. Sources and sinks can also have multiple execution instances.

### 3.1. Parallel Source

Source parallelism depends on how the source can be split:

- Files can be divided into multiple splits or byte ranges.
- Message brokers can be split by partition.
- Database scans can be split by range/key if queries and snapshots support it.
- APIs can be split by shard, tenant, or cursor if the service allows it.

If a source has only one partition or allows only one active consumer, increasing source parallelism to 16 does not create 16 independent read streams. Subtasks may sit idle or contend for the same source.

### 3.2. Parallel Sink

A sink can write concurrently to multiple partitions, shards, or output files. However, you must check:

- Does the sink support concurrent writes?
- Are there connection or quota limits?
- Does write ordering matter?
- Can multiple subtasks write duplicate keys or to the same file?
- Can commits/checkpoints coordinate multiple writers?

A single-threaded sink can become the bottleneck even if all upstream operators are scaled massively.

### 3.3. Parallelism Does Not Equal Partition Count

The number of source partitions and the number of operator subtasks can differ. For example, if a broker has 12 partitions and the operator has 6 subtasks, each subtask can read multiple partitions; if the operator has 24 subtasks, some subtasks may receive no partitions or the engine must use another split mechanism.

When designing, distinguish between:

- Source partition/split: the unit of data a source can assign independently.
- Operator subtask: an execution instance of a processing step.
- Key group/state partition: the unit for distributing keyed state.
- Sink partition: the target unit for writing results.

## 4. Keyed State and Consistency During Distribution

When an operator stores state by key, all events with the same key must be routed consistently so that state is not unintentionally split into multiple independent copies.

For example:

```text
account-17 -> subtask 2 -> balance state
account-42 -> subtask 0 -> balance state
account-17 -> subtask 2 -> balance state
```

If the third record for `account-17` is routed to a different subtask, state can be split and aggregated incorrectly.

### 4.1. Requirements for Key Partitioning

- The same key must produce the same partition within the same mapping.
- The hash function and key serialization must be stable across workers.
- Application versions must interpret key semantics identically.
- Null keys, missing keys, or invalid keys must be handled explicitly.
- If keys are normalized, normalization must be identical before partitioning.

Do not rely on default object hash codes for custom objects if they depend on object identity or are unstable across processes. Define immutable keys and explicit serialization/hash contracts.

### 4.2. Key Groups and Rescaling

Some runtimes do not assign keys directly to subtasks via simple modulo division. Instead, the runtime divides the key space into stable **key groups**, then distributes key groups across subtasks. When parallelism changes, key groups can be moved to different subtasks along with their corresponding state.

```mermaid
flowchart TD
    KEYS["Keys"] --> GROUPS["Stable key groups"]
    GROUPS --> OLD["Parallelism 2"]
    OLD --> A["Subtask 0: groups 0,1,2"]
    OLD --> B["Subtask 1: groups 3,4,5"]
    GROUPS --> NEW["Parallelism 3 after rescale"]
    NEW --> C["Subtask 0: groups 0,1"]
    NEW --> D["Subtask 1: groups 2,3"]
    NEW --> E["Subtask 2: groups 4,5"]
```

This is a conceptual illustration. Actual mapping depends on the engine and how it defines key groups. The benefit of key groups is decoupling the identity of a state partition from the current worker count, enabling rescaling without changing key semantics.

### 4.3. Operator State and Keyed State

- **Keyed state:** state accessed by key, such as transaction totals per account.
- **Operator state:** state belonging to a subtask, not necessarily accessed by a business key; for example, offsets, lists of file splits being processed, or writer metadata.

When parallelism changes, keyed state is typically redistributed by key/key group. Operator state requires a policy such as split, union, or redistribute; you cannot assume the same transfer mechanism as keyed state.

## 5. Processing Order and Determinism

Splitting an operator into multiple subtasks changes the global completion order.

### 5.1. Per-Key Order vs. Stream-Wide Order

If records with the same key are sent to the same subtask and the subtask processes sequentially, their order can be preserved according to the order received from the exchange. However:

- Records of different keys can be processed concurrently.
- Outputs from multiple subtasks can interleave depending on completion times.
- Networking, retries, and scheduling can alter the globally observed order.
- Key-based partitioning only guarantees per-key routing; it does not automatically guarantee ordering if an operator executes multiple callbacks concurrently or if the source emits out of order.

If business logic requires global ordering, an explicit sequencing/serialization mechanism is needed. Funneling all records into one subtask preserves order but sacrifices scalability.

### 5.2. Deterministic vs. Nondeterministic Execution

A pure computation independent across partitions typically yields the same logical result even if subtasks complete in different orders. However, operations like floating-point addition, updating shared mutable state, reading the current timestamp, or calling external services can make results depend on execution scheduling.

To improve determinism:

- Avoid unsynchronized shared mutable state.
- Use key partitioning for per-key state.
- Define a merge order if operations are non-commutative/non-associative.
- Use decimal/fixed-point arithmetic for monetary calculations requiring decimal precision.
- Attach event IDs/versions and handle duplicates.

### 5.3. Parallel Aggregation

For associative and commutative aggregations like non-overflowing integer summation, partial aggregates can be computed on each subtask and then merged:

\[
Total=\sum_{i=0}^{P-1}Partial_i
\]

With floating-point numbers, addition is not strictly associative due to rounding; changing the merge order can introduce small discrepancies. For operations that cannot be safely split and merged, you cannot simply increase parallelism while preserving identical semantics.

## 6. Data Skew and Hot Keys

Key partitioning keeps the same key on the same subtask, but it can cause imbalanced load. If one key accounts for most of the traffic, the subtask owning that key becomes a bottleneck even while other subtasks are idle.

```mermaid
flowchart LR
    INPUT["Events"] --> PART["Hash partition by key"]
    PART --> P0["Subtask 0: 10%"]
    PART --> P1["Subtask 1: 12%"]
    PART --> P2["Subtask 2: 68% hot key"]
    PART --> P3["Subtask 3: 10%"]
```

### 6.1. Signs of Skew

- One subtask has significantly higher records-in or busy time.
- Backpressure appears on the branch with the hot key.
- One partition's queue grows while other partitions are empty.
- Checkpoints are delayed by one slow subtask.
- CPU or memory is unevenly distributed across workers.

### 6.2. Mitigations

**Key salting:** add a distribution suffix to a hot key to split the work into multiple subgroups, then merge the results. This works for associative aggregations.

**Two-stage aggregation:** compute partial aggregates by `(key, salt)`, then aggregate partial results by the original key:

```text
Stage 1: (account-17, salt-0) -> partial sum
         (account-17, salt-1) -> partial sum
         (account-17, salt-2) -> partial sum

Stage 2: account-17 -> sum(all partial sums)
```

**Isolating hot keys:** route hot keys into a separate processing branch with dedicated parallelism/capacity.

**Throttling at the source:** rate-limit producers or enforce quotas on keys/tenants generating bursty load.

Not every operation can be salted. For state requiring strict ordering per key, splitting a key across multiple salts can break semantics. A merge step or sequencer that preserves business correctness is required.

## 7. Increasing Parallelism and Speedup Limits

Adding subtasks can increase throughput until a resource or a sequential portion becomes the bottleneck.

### 7.1. Amdahl's Law

If the parallelizable fraction of work is p and the number of workers is N, the ideal speedup is bounded by:

\[
Speedup(N)=\frac{1}{(1-p)+\frac{p}{N}}
\]

For example, if 90% of the work is parallelizable (p = 0.9) and 10% is sequential:

- With 4 workers, ideal speedup is about 3.08x.
- With 8 workers, ideal speedup is about 4.71x.
- As workers approach infinity, speedup still cannot exceed 10x in this model.

In reality, serialization, network exchange, lock contention, GC, and scheduling overhead also exist, so actual speedup is usually lower.

### 7.2. Throughput and Latency

Increasing parallelism usually targets throughput. Latency for a single record may drop if queues are divided evenly and workers have sufficient resources, but it can also increase because:

- Records must traverse a network exchange.
- Queues and buffers across more subtasks are larger.
- One partition suffers from skew.
- Checkpoints or barriers must wait for the slowest subtask.
- Workers contend for CPU, memory bandwidth, or connection pools.

Do not use worker count as the sole proxy for performance. Measure throughput, p95/p99 latency, busy time, queue depth, network bytes, and checkpoint duration.

### 7.3. Resource Budget

If an operator has parallelism 32 but the cluster only has 8 available slots, the runtime may have to stack multiple subtasks on the same worker, or some subtasks will wait for resources depending on the framework. Setting parallelism too high can add overhead without adding actual CPU.

Consider:

- Actual CPU cores and worker slots.
- Memory/state per subtask.
- Network bandwidth and number of connection channels.
- Downstream connection pools/API quotas.
- GPU/accelerator availability if applicable.
- Maximum parallelism supported by the source/sink.

## 8. Rescaling and Work Redistribution

Rescaling changes the number of execution instances of an operator while the system is running or between deployments.

### 8.1. Scale Out

Increasing parallelism can:

- Create additional subtasks.
- Reassign partitions or key groups.
- Transfer state to new subtasks.
- Create additional network channels and buffers.
- Increase load on sinks or external services.

Scaling out is not just launching more workers. The runtime must determine how new data will be routed and who owns existing state.

### 8.2. Scale In

Decreasing parallelism requires merging partitions/state. You must determine:

- Where does the state of removed subtasks move?
- How are unprocessed source splits reassigned?
- Are there in-flight records?
- Are sink commits and checkpoints safe when the topology changes?

### 8.3. Rescaling with State

For keyed state, key groups or an equivalent mechanism help the runtime redistribute state. For operator state, split/union/redistribute semantics are required. If state cannot be safely split or merged, a stop-and-restore, migration job, or rebuild from a canonical source may be needed.

### 8.4. Rebalance Does Not Replace Rescaling

Rebalance is a way of distributing records within the current topology. Rescaling changes the number of subtasks and the execution mapping. Rebalance can help balance data when the worker count stays constant; it does not add CPU capacity or migrate state to a new topology.

## 9. Checkpointing, Failures, and Processing Semantics

When multiple subtasks process data concurrently, checkpoints must capture a consistent state of the graph, including state and processed data positions.

### 9.1. Consistent Checkpoint

A checkpoint may need to store:

- State of each subtask.
- Consumed source offsets/splits.
- Metadata for network channels or in-flight records if the snapshot mechanism requires it.
- Sink/writer state or open transaction details.
- Mapping between operators, subtasks, and state partitions.

If you only snapshot state without coordinating input/output positions, restoring can lose or duplicate records.

### 9.2. At-Least-Once and Exactly-Once

- **At-least-once:** records may be reprocessed after retry/recovery; the sink or computation must tolerate duplicates.
- **Exactly-once processing semantics:** the system coordinates checkpointing, replay, and commits so that each logical result is reflected exactly once within the contract scope.

Exactly-once does not mean operator code only executes once. After a failure, a task may re-run; what must be guaranteed is that observed state/results are not duplicated under the committed semantics. For external side effects, transactional sinks, idempotency keys, or an appropriate commit protocol are required.

### 9.3. A Subtask Fails

When a subtask fails, the runtime can restore from a checkpoint and restart part or all of the task graph. When doing so, it must:

- Restore state for the right partitions.
- Replay input from the corresponding offset/checkpoint.
- Prevent stale workers from continuing to commit results.
- Ensure the sink does not write duplicates beyond its semantics.
- Monitor retry loops and backpressure after recovery.

## 10. Java 17: Partitioning Records by Key Across Multiple Workers

The following example simulates an operator aggregating by account. Data is split into four partitions using the hash of `accountId`. Each partition is processed sequentially in a separate task; four tasks run concurrently on an executor. Because the same `accountId` is always assigned to the same partition, per-account total state is not split across workers during this run.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class ParallelOperatorDemo {
    record Event(String accountId, long amountCents) {}

    static int partitionFor(String key, int parallelism) {
        return Math.floorMod(key.hashCode(), parallelism);
    }

    static Map<String, Long> processPartition(
        int partitionId,
        List<Event> events
    ) {
        Map<String, Long> totals = new HashMap<>();
        for (Event event : events) {
            totals.merge(event.accountId(), event.amountCents(), Long::sum);
        }
        System.out.printf(
            "subtask-%d processed %d events%n",
            partitionId, events.size()
        );
        return totals;
    }

    public static void main(String[] args) throws Exception {
        int parallelism = 4;
        List<Event> input = List.of(
            new Event("account-17", 1_000),
            new Event("account-42", 2_500),
            new Event("account-17", 700),
            new Event("account-99", 1_200),
            new Event("account-42", 500),
            new Event("account-17", 300),
            new Event("account-08", 900),
            new Event("account-99", 800)
        );

        List<List<Event>> partitions = new ArrayList<>();
        for (int i = 0; i < parallelism; i++) {
            partitions.add(new ArrayList<>());
        }

        for (Event event : input) {
            int partition = partitionFor(event.accountId(), parallelism);
            partitions.get(partition).add(event);
        }

        ExecutorService workers = Executors.newFixedThreadPool(parallelism);
        try {
            List<Callable<Map<String, Long>>> tasks = new ArrayList<>();
            for (int i = 0; i < parallelism; i++) {
                final int partitionId = i;
                final List<Event> partitionEvents = partitions.get(i);
                tasks.add(() -> processPartition(partitionId, partitionEvents));
            }

            List<Future<Map<String, Long>>> futures = workers.invokeAll(tasks);
            Map<String, Long> finalTotals = new TreeMap<>();

            for (Future<Map<String, Long>> future : futures) {
                future.get().forEach(
                    (account, amount) ->
                        finalTotals.merge(account, amount, Long::sum)
                );
            }

            System.out.println("Final totals (cents): " + finalTotals);
        } finally {
            workers.shutdown();
        }
    }
}
```

Run with JDK 17 or higher:

```bash
javac ParallelOperatorDemo.java
java ParallelOperatorDemo
```

Aggregated output:

```text
{account-08=900, account-17=2000, account-42=3000, account-99=2000}
```

The order of subtask logs may vary because workers run concurrently. The per-account totals remain deterministic because each account goes to the same partition and integer addition in the example does not overflow.

### 10.1. What the Example Does Not Simulate

- This is a single run inside one JVM, not a multi-machine cluster.
- Partitions are held in RAM; there is no broker, network shuffle, or source split.
- Parallelism is fixed at 4; there is no rescaling or state migration.
- `String` hash is used within a single Java run; real distributed systems need stable key serialization/hash contracts across processes and versions.
- If an account has many events, the partition containing that account can become a hot partition.
- The example does not implement checkpointing, retries, deduplication, or a transactional sink.

## 11. Workflow for Designing Operator Parallelism

1. **Identify the operation:** is the operator stateless or stateful? Can data be split independently?
2. **Choose the partition key:** if state is keyed, choose a key that reflects the business consistency unit.
3. **Evaluate the source:** are there enough source partitions/splits to feed the subtasks?
4. **Choose initial parallelism:** based on CPU, worker slots, state size, network, and target throughput.
5. **Choose the exchange strategy:** forward, rebalance, key-based, broadcast, or global.
6. **Determine ordering:** is global order, per-key order, or no order required?
7. **Check for skew:** are key distributions and per-record costs balanced?
8. **Check downstream:** can the sink, database, API, and connection pools handle the new concurrency?
9. **Design state/recovery:** what semantics do checkpoints, key groups, operator state, and rescaling need?
10. **Benchmark and tune:** measure throughput, latency, busy time, backpressure, queues, network, and checkpoint duration.

## 12. Common Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Increasing parallelism when the source cannot split | Subtasks sit idle or contend on the same source | Check source splits/partitions first |
| Using round-robin for keyed state | Same key reaches multiple subtasks, fragmenting state | Use key-based partitioning |
| Unstable key hashing across workers | Same key routes to different partitions | Standardize key serialization/hashing |
| Broadcasting a large stream | Multiplies network and memory by subtask count | Only broadcast small, infrequently changing data |
| Global partitioning too early | One subtask becomes a bottleneck | Only gather globally at steps that truly need it |
| Ignoring hot keys | One worker chokes while others sit idle | Salting/two-stage aggregation or isolated handling |
| Assuming parallelism P yields P-times speedup | Ignores sequential portions and overhead | Measure speedup, efficiency, and bottlenecks |
| Ignoring sink quotas | Downstream overloads, times out, and retries | Limit concurrency, batch, or scale sink appropriately |
| Changing parallelism without migrating state | Lost state or wrong results after rescaling | Use checkpointing and state redistribution |
| Assuming output order equals global input order | Wrong business results when merging multiple subtasks | Define an explicit ordering contract |

## 13. Observability and Testing

Useful metrics per operator/subtask:

| Metric | Question to Answer |
| --- | --- |
| `operator_parallelism` | How many subtasks does the operator currently have? |
| `records_in_total` / `records_out_total` | How many records does each subtask receive and emit? |
| `busy_time_ratio` | What fraction of time is the subtask busy processing? |
| `idle_time_ratio` | Is the subtask frequently starved for data? |
| `backpressured_time_ratio` | How long is the subtask blocked by downstream? |
| `queue_depth` | Is backlog at the exchange/channel growing or shrinking? |
| `partition_lag` | Which partition is falling behind? |
| `bytes_in` / `bytes_out` | What are the network and serialization costs? |
| `state_size` | How large is each subtask's state? |
| `checkpoint_duration` | Are checkpoints being delayed by a slow subtask? |
| `records_per_key` or key histogram | Are there hot keys/data skew? |

These are suggested metric names; actual names depend on the engine. Avoid using unique keys as labels with unbounded cardinality. Use logs/traces to investigate specific keys.

### 13.1. Test Scenarios

- Parallelism = 1 as a baseline.
- Gradually increasing P and measuring throughput/latency.
- Source having fewer partitions than operator parallelism.
- One key receiving most of the traffic.
- One record having a much higher processing cost than others.
- A slow worker or one restarted mid-checkpoint.
- Scaling out/scaling in when state already holds data.
- Sink reaching connection or quota limits.
- Duplicates/replays after recovery.
- Verifying that the same key always routes to the same partition within a mapping.

## 14. Practice Exercises

### Exercise 1: Counting Execution Instances

A pipeline has Source parallelism 8, Normalize parallelism 4, Aggregate parallelism 2, and Sink parallelism 1.

1. How many subtasks are there for each operator?
2. Why can't you conclude the entire pipeline has 15 physical workers?
3. Which operator risks becoming a bottleneck if every record must pass through one execution instance?

### Exercise 2: Choosing Partitioning

Choose the suitable strategy for each case:

1. Normalizing each record independently and wanting to distribute records evenly.
2. Summing transactions by `accountId` with keyed state.
3. Sending a small policy to all workers.
4. Gathering global results into one final step.

### Exercise 3: Key-Based Routing

Given parallelism 4 and partition function:

```text
partition(key) = floorMod(hash(key), 4)
```

1. Why are two records with the same key routed to the same partition?
2. What can happen if workers serialize/hash keys differently?
3. Why can increasing parallelism from 4 to 8 change the mapping?

### Exercise 4: Hot Keys

An operator has 4 subtasks. One account generates 70% of total events, while the remaining three key groups share 30%.

1. Why doesn't rebalancing records necessarily solve skew if keyed state is needed?
2. Describe two-stage aggregation with salting.
3. Give a case where keys should not be salted.

### Exercise 5: Speedup Limits

90% of work is parallelizable, 10% must be sequential.

1. Calculate ideal speedup with 4 workers using Amdahl's Law.
2. Calculate ideal speedup with 8 workers.
3. Why doesn't increasing from 8 to 16 workers double the speed?

### Exercise 6: Stateful Rescaling

A keyed aggregate operator currently has parallelism 4, then scales up to 8.

1. Why can't you simply launch four more processes and distribute records randomly?
2. What does the runtime need to transfer?
3. How do key groups help?

### Exercise 7: Ordering

Two subtasks process two partitions. Record A arrives before record B at the source, but B's subtask processes faster and emits output first.

1. Does this violate global order?
2. Can per-key ordering be preserved while running in parallel?
3. If the business requires global order, what trade-off is required?

### Reference Answers

- **Exercise 1:** Source has 8, Normalize has 4, Aggregate has 2, and Sink has 1 subtask. The total logical subtask count is 15, but the runtime can colocate multiple tasks in one process/host or distribute them across workers; a subtask does not equal a physical worker. The single global Sink can become a bottleneck.
- **Exercise 2:** (1) Rebalance; (2) Key-based by `accountId`; (3) Broadcast; (4) Global/single destination if global gathering is truly required.
- **Exercise 3:** The same hash and modulo produce the same partition for the same key. If serialization/hashing differs, the same key can have its state split. Increasing P changes the modulo/mapping so many keys can switch partitions; the runtime needs state redistribution.
- **Exercise 4:** Rebalance can scatter the same account across multiple subtasks, breaking keyed state semantics. Salting splits the hot account into partial keys and merges partial aggregates back to the original account. Do not salt when strict ordering is required or state lacks a valid merge operation.
- **Exercise 5:** With P=4, speedup = `1/(0.1+0.9/4) ≈ 3.08`. With P=8, speedup = `1/(0.1+0.9/8) ≈ 4.71`. The sequential portion and overhead cap speed; adding workers to the already parallelized portion cannot eliminate the sequential part.
- **Exercise 6:** Consistent key-state mapping must be preserved without losing state. The runtime needs checkpoints, source offsets/splits, keyed state/key groups, operator state, and appropriate in-flight/commit info. Key groups are a unit of state more stable than subtasks, allowing redistribution when P changes.
- **Exercise 7:** Emitting B before A does not necessarily violate the contract if only unordered parallel processing is guaranteed. Per-key ordering can be preserved by partitioning the same key together and processing sequentially within the partition. Global ordering usually requires a sequencer or single sequential processing point, reducing throughput and increasing latency.

## Summary

Splitting an operator into multiple subtasks allows processing data partitions concurrently. Effectiveness depends on record distribution, source/sink splittability, keyed state, skew levels, and actual resources. Rebalance fits independent records; key-based partitioning preserves per-key state; broadcast duplicates data; global gathers to one point and can create a bottleneck. When increasing or decreasing parallelism, the runtime must redistribute data and state via checkpoints/rescaling while preserving ordering and processing semantics. Choose parallelism through benchmarking and monitor individual subtasks instead of assuming more execution instances always yield proportional speedup.
