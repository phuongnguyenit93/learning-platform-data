# Keeping Data Close to Computation and Minimizing Transfers

## Lesson Objectives

In **Dataflow Programming**, a distributed pipeline splits work into nodes running across multiple processes or machines. Data often has to cross the network between nodes. If every step pulls all data to one place for processing, transfer, serialization, and network wait costs can exceed the computation cost itself.

**Data locality** is the principle of placing computation close to where data resides, or moving data to an appropriate worker when moving data is more advantageous. The goal is to reduce bytes transferred, shuffle counts, latency, and network pressure while keeping load distribution sufficiently balanced.

After this lesson, learners can:

- Explain why moving data is often more expensive than processing in place.
- Distinguish process-local, node-local, rack-local, and remote access.
- Choose appropriate partition keys and partitioning strategies.
- Recognize shuffles and design co-partitioning for joins.
- Push filters, projections, and aggregations closer to the source.
- Use local combining, map-side joins, and broadcast joins in the right scenarios.
- Detect data skew and mitigate hot keys.
- Evaluate trade-offs among locality, load balance, replication, and scheduler delay.
- Measure shuffle bytes, network wait, and local processing efficiency.

## 1. Why Keep Data Close to Computation?

Suppose a transaction analytics pipeline has the following steps:

~~~mermaid
flowchart LR
    S["Source partitions"] --> F["Filter"]
    F --> G["Group / aggregate"]
    G --> J["Join customer"]
    J --> R["Report"]
~~~

If the source spans many workers but every record is sent to a single coordinator for filtering, grouping, and joining, the coordinator becomes a bottleneck. The network ends up transferring records that will be discarded and columns that are never used.

A locality-aware design executes filtering and aggregation on the workers owning the partitions, then sends only the required partial results:

~~~mermaid
flowchart TD
    subgraph W1["Worker 1"]
      A1["Local data"] --> F1["Filter + local aggregate"]
    end
    subgraph W2["Worker 2"]
      A2["Local data"] --> F2["Filter + local aggregate"]
    end
    subgraph W3["Worker 3"]
      A3["Local data"] --> F3["Filter + local aggregate"]
    end
    F1 --> M["Merge partial results"]
    F2 --> M
    F3 --> M
    M --> O["Final result"]
~~~

### Cost of a Data Transfer

Transferring data over a network typically involves:

- Serializing objects or encoding into a wire format.
- Copying data into transport buffers.
- Waiting on the network and handling congestion/retries.
- Deserializing at the receiving worker.
- Holding in-flight buffers and potentially spilling to disk under memory pressure.
- Synchronizing or waiting for other partitions to reach the same stage.

Actual cost depends on payload size, hop count, bandwidth, latency, serialization format, compression, network contention, and parallelism.

A simple cost model:

\[
T_{total} = T_{compute} + T_{serialize} + T_{network}
          + T_{queue} + T_{deserialize}
\]

The network is not always the largest term. If computation is very heavy, sending data to a worker with a powerful CPU can make sense. If payloads are small while computation needs heavy CPU/GPU, compute locality can outweigh data locality.

### Estimation Example

Suppose 8 workers each read 1,000,000 events, with an average payload of 100 bytes per event:

~~~text
Total source data:
8 × 1,000,000 × 100 bytes = 800 MB
~~~

If all events are sent to a single coordinator to sum across 1,000 product keys, the network must move roughly 800 MB of payload (excluding protocol overhead). If each worker aggregates locally and sends at most 1,000 partial records of 32 bytes each:

~~~text
Partial data:
8 × 1,000 × 32 bytes = 256,000 bytes ≈ 250 KiB
~~~

This is a favorable case where the number of group keys is much smaller than the number of events. If every event has a unique key, local aggregation may not reduce data volume significantly.

## 2. Levels of Locality

Locality can be classified into multiple levels. Exact naming depends on the cluster and runtime, but the cost order is generally as follows:

| Level | Where Data and Task Live | Characteristics |
|---|---|---|
| **Process-local** | Same process | Can access memory directly without crossing the network |
| **Node-local** | Same machine, different processes | Can use shared memory or loopback; still has IPC/copying |
| **Rack-local** | Different machines on the same rack/network segment | Involves a network hop, usually better latency and bandwidth than cross-rack |
| **Remote** | Different rack, zone, or region | Higher latency, transfer cost, and network limits |

Do not assume node-local is always free. Two processes on the same machine can still copy payloads, compete for memory bandwidth, and pay serialization costs.

### Data Locality vs. Compute Locality

- **Data locality:** placing a task near the partition, file block, or state it needs to read.
- **Compute locality:** placing a task on a worker with suitable CPU, GPU, memory, or accelerators.
- **Network locality:** placing heavily communicating tasks close together to reduce hops and cross-rack traffic.

The scheduler must balance all three. A worker close to data that lacks RAM or is overloaded can be slower than another worker with ample resources.

### Locality Does Not Mean Every Task Must Run Where Data Lives

Some computations are very cheap to move, whereas data is huge. For instance, instead of transferring 50 GB of data to a coordinator to run a tiny filter, you can ship the small executable/config to workers and return only the filtered results.

Conversely, if a model weighs tens of GB while input data is only a few KB, moving the data to a node with the cached model can be reasonable.

## 3. Partitioning: Putting Data in the Right Place

**Partitioning** divides a relation or stream into parts for parallel processing. The partition key determines which partition records land in.

### Hash Partitioning

~~~text
partition = hash(key) mod partitionCount
~~~

Records with the same key are typically sent to the same partition. This fits:

- Group-by by key.
- Stateful processing per user/account/order.
- Equality joins when both sides use the same partitioning rule.

Hash partitioning distributes well when the hash is uniform and key frequencies are fairly balanced. It does not solve hot keys automatically: millions of records for the same customer still land in one partition.

### Range Partitioning

~~~text
partition 0: key < 1000
partition 1: 1000 <= key < 2000
partition 2: key >= 2000
~~~

Range partitioning is useful when sorting, range scanning, or processing ordered ranges. If boundaries do not match the actual distribution, one partition can receive most of the data.

### Round-Robin Partitioning

Records are distributed across partitions in turn:

~~~text
r1 -> P0
r2 -> P1
r3 -> P2
r4 -> P0
~~~

This balances record counts when records have similar processing costs. It does not keep same-key records together, making it unsuitable directly for stateful aggregation or keyed equality joins without a subsequent repartition step.

### Strategy Comparison

| Strategy | Keeps Same Key Together | Load Distribution | Suitable Cases |
|---|---|---|---|
| Hash | Yes | Good if keys and hash are balanced | Group-by, state, equality join |
| Range | By key interval | Depends on boundaries and distribution | Sort, range queries, ordered processing |
| Round-robin | No | Balances record count relatively well | Stateless workloads, uniform record cost |
| Broadcast | Every worker gets a copy | Does not partition small data | Joins with small dimensions |

### The Partition Key Must Reflect the Computation

If aggregating by `customerId`, partitioning by `customerId` keeps all events for a customer on the same logical partition. Partitioning by `eventId` scatters a customer's events and requires an extra shuffle to regroup them.

Choosing too coarse a key causes skew; choosing too fine a key increases partitions, state, and metadata. A good key reflects the unit of state/join while keeping distribution reasonably balanced or paired with dedicated hot-key handling.

### Hash Partitioning Must Be Stable

Workers and runtime versions must agree on the hash algorithm, key normalization, encoding, and partition count. If two join inputs use different rules, the same key can land in different partitions and a local join will miss matches.

In polyglot distributed systems, do not rely on each runtime's default hash. Define a stable partitioner and version it if changes are needed.

## 4. Co-Partitioning to Avoid Shuffles in Joins

Suppose there are two streams:

- Orders partitioned by `customerId`.
- Customers also partitioned by `customerId`.

If both use the same partitioner and partition count, records with the same `customerId` reside in the same logical partition. Joins can execute locally:

~~~mermaid
flowchart LR
    O0["Orders P0"] --> J0["Local join P0"]
    C0["Customers P0"] --> J0
    O1["Orders P1"] --> J1["Local join P1"]
    C1["Customers P1"] --> J1
    O2["Orders P2"] --> J2["Local join P2"]
    C2["Customers P2"] --> J2
~~~

This is **co-partitioning**. It eliminates shuffles because each worker only joins data within its own partitions.

Conditions for a correct local join:

- The join predicate uses the exact partition key or an equivalent mapping.
- Both sides use the same partitioner and partition mapping.
- Partition counts and assignments are compatible.
- Records are processed under consistent semantics, especially for stateful/time-bounded stream joins.
- During rebalancing, state and both sides move to new assignments consistently.

If Orders is partitioned by `customerId` while Customers is partitioned by `customerId` with a different hash function, matching keys may live on different workers. The runtime must repartition/shuffle at least one side.

### When the Partition Count Changes

Changing partition counts can remap keys to different workers. State must be transferred, routing metadata updated, and both sides of the join coordinated. Do not change the partition count on only one input and continue running local joins.

Some systems use virtual partitions or consistent hashing to reduce movement scope when worker counts change. Even then, state migration and checkpointing must be handled.

## 5. Bringing Computation to Data: Pushdown and Local Combining

The most effective way to reduce transfers is often **not sending unnecessary data at all**.

### Predicate Pushdown

Push filter conditions down to the source or storage engine:

~~~sql
SELECT customer_id, amount
FROM orders
WHERE status = 'PAID'
  AND event_date >= DATE '2026-12-01';
~~~

If storage supports partition pruning and filter pushdown, workers only read matching partitions/dates and records.

### Projection Pushdown

Read only needed columns. If a query only needs `customerId` and `amount`, there is no reason to transfer `description`, `address`, `notes`, or large payloads.

~~~sql
SELECT customer_id, amount
FROM orders;
~~~

With columnar storage, projection pushdown can avoid even reading unused columns. With row-oriented storage, it still shrinks payloads serialized and sent downstream.

### Local Aggregation / Combiner

Instead of sending every record over the network, each worker merges records with the same key first:

~~~text
Worker 1:
  (A, 10), (A, 20), (B, 5)
  -> (A, sum=30, count=2), (B, sum=5, count=1)

Worker 2:
  (A, 7), (B, 8), (B, 2)
  -> (A, sum=7, count=1), (B, sum=10, count=2)

Network transfers only partial aggregates.
The final reducer merges partial state by key.
~~~

Local combining suits aggregations with mergeable state, such as sum, count, average via `(sum, count)` pairs, min/max on insert-only streams, or sketches with defined merge operations.

With deletes/retractions, partial aggregates must carry signed changes and keep enough state to retract contributions. A sum-only combiner cannot remove a value without knowing the old value.

### Which Operations Can Be Pushed Down to the Source?

| Operation | Can Push Down? | Conditions |
|---|---|---|
| Filter | Usually yes | Source understands predicates and corresponding null/collation semantics |
| Projection | Usually yes | Only selected columns are needed |
| Count/sum | Possible | Aggregations and numeric types have compatible semantics |
| Partial group-by | Possible | Partial states can be merged |
| Sort | Partially | Needs merging of sorted runs or global ordering |
| Limit | Conditionally | Must not alter global semantics |
| User-defined function | Depends | Runtime/source supports identical logic and version |

Pushdowns must preserve semantics. For instance, `limit 100` on each partition is not equivalent to a global `limit 100` without an appropriate merge/order step.

## 6. Join Strategies and Transfer Costs

Not every join should repartition both sides. The choice depends on sizes, key distributions, indexes, and update frequencies.

| Strategy | Method | When Suitable | Primary Cost |
|---|---|---|---|
| Co-partitioned join | Local join on matching partitions | Both sides already share the partition key | Maintaining partition alignment |
| Shuffle hash join | Shuffle both sides by join key, then hash join | Both sides are large and not co-partitioned | Network shuffle of both sides |
| Broadcast join | Send copy of small side to every worker holding large side | One side is small enough to fit in memory | Replicating small data to many workers |
| Map-side join | Each worker uses a local index/cache of one side | Dimension is already replicated/cached | Cache synchronization and freshness costs |
| Sort-merge join | Sort by key and merge | Data is already sorted or range order is needed | Sorting, spilling, and shuffling if unpartitioned |

### Broadcast Join

If the `Customers` table is only 20 MB while `Orders` is 200 GB spread across 20 workers, broadcasting `Customers` can be cheaper than shuffling all of `Orders` and `Customers`:

~~~mermaid
flowchart TD
    C["Small Customers table"] --> B["Broadcast"]
    B --> W1["Worker 1 + Orders P1"]
    B --> W2["Worker 2 + Orders P2"]
    B --> W3["Worker 3 + Orders P3"]
~~~

Broadcast transfer cost is roughly the small table size times the receiving worker count, excluding replication, retries, and protocol overhead. Make sure the small table fits in every worker's memory and does not change so rapidly that caches go stale.

### Map-Side Join

If the dimension table is already stored locally on each worker or has a local index, workers can join their large partition with the local dimension copy in place. This eliminates shuffles per job, but requires update, version, and invalidation mechanisms for dimension caches.

### When Is a Shuffle Necessary?

If data is not partitioned by the join key and both sides are large, shuffling may be necessary to bring matching keys to the same worker. The goal is not eliminating all shuffles, but cutting redundant shuffles, minimizing bytes moved, and avoiding repeating the same repartition across multiple stages.

## 7. Data Skew and Hot Keys

Hash partitioning does not ensure balanced workloads when key distributions are skewed. For example:

~~~text
customer-A: 40% of total events
customer-B:  0.1%
customer-C:  0.1%
...
~~~

If `customer-A` hashes to `P3`, `P3` processes far more than other partitions. Remaining workers finish early while the stage waits on `P3`.

### Signs of Skew

- Certain tasks have disproportionately large input bytes or record counts.
- One worker shows high CPU/network utilization while others are idle.
- A partition has persistently high queue depth or processing time.
- Shuffle read/write is heavily imbalanced.
- Stage completion is governed by a few slowest tasks.

### Mitigating Hot Keys with Salting

For associative aggregations, a hot key can be split into multiple subkeys:

~~~text
original key = customer-A

salted keys:
  customer-A#0
  customer-A#1
  customer-A#2
  customer-A#3
~~~

Stage 1 aggregates by salted key. Stage 2 removes the salt and merges partial aggregates back to `customer-A`.

~~~mermaid
flowchart LR
    E["Hot key events"] --> S["Add salt"]
    S --> P["Parallel partial aggregates"]
    P --> R["Remove salt / final merge"]
    R --> O["Result by original key"]
~~~

Salting increases intermediate groups and adds a merge step. It suits sum/count and aggregations with a merge function. For order-dependent computations or per-key state machines, splitting one key across multiple workers can break semantics.

### Other Approaches

- **Skew-aware partitioner:** uses statistics to distribute hot keys specially.
- **Two-stage aggregation:** local combine before shuffle, then final combine.
- **Adaptive repartitioning:** re-splits partitions when skew is detected.
- **Range boundary sampling:** chooses boundaries based on observed distributions.
- **Dedicated hot-key path:** handles hot keys in a separate pipeline.

Do not salt every key. Apply salting only to measured hot keys; otherwise, you needlessly increase partition counts and merge overhead.

## 8. Locality-Aware Scheduling

Once data is partitioned, the scheduler selects a worker to run each task. A task may have preferences:

- The worker holding the partition or cached state.
- A node on the same machine as the data block.
- A node in the same rack.
- Any worker with sufficient available resources.

The scheduler can wait briefly for a data-local worker to become free, or launch immediately elsewhere to avoid idle time.

### Locality Wait and Trade-Offs

~~~mermaid
flowchart TD
    T["Task ready"] --> L{"Local worker available?"}
    L -->|"Yes"| R["Run locally"]
    L -->|"No"| W["Wait within locality budget"]
    W --> A{"Budget expired?"}
    A -->|"Not yet"| L
    A -->|"Yes"| N["Run on another worker"]
~~~

Waiting too long for locality lowers utilization and raises latency. Running remotely right away can raise network traffic. The scheduler needs a budget based on data size, network topology, expected wait time, and congestion levels.

### A Placement Cost Model

\[
Cost(w) =
ComputeCost(w) + DataTransferCost(w)
 + QueueWait(w) + StateMoveCost(w)
\]

Where:

- `ComputeCost` reflects CPU/GPU and memory capacity.
- `DataTransferCost` reflects bytes read over the network and the network path.
- `QueueWait` reflects worker wait time.
- `StateMoveCost` reflects the cost of transferring state or cache if the task does not run where state currently lives.

The best placement is not necessarily the worker closest to the data; it is the option with the best overall cost and risk profile for the SLA.

### Locality and Fairness

Always prioritizing tasks with local data can starve tasks lacking good locality. Schedulers must balance locality against fairness, priority, deadlines, and tenant isolation.

## 9. Shrinking Byte Volume Before Transfer

Beyond keeping tasks near data, you can reduce the size of data crossing the network.

### Projection and Columnar Encoding

Transfer only fields needed downstream. For tabular data, columnar formats read only requested columns and compress efficiently per column.

### Compression

Compression reduces transferred bytes at the cost of CPU for compression/decompression. Use compression when the network is the bottleneck and spare CPU exists; if CPU is already saturated, heavy compression can reduce throughput.

### Batching

Group multiple records into one request to lower per-message overhead, syscalls, and protocol framing. Overly large batches increase memory, latency, and retry cost; bound both count and bytes.

### Binary Serialization

Compact wire formats with explicit schemas cut size and encode/decode overhead compared to large object graphs or verbose JSON. Schema versioning, compatibility, and data validation are required.

### Caching and Replication

Caching dimension or reference data at workers avoids repeated remote lookups. In return, you need:

- TTL or invalidation policies.
- Version/epoch checks to detect stale data.
- Memory bounds and eviction.
- Warm-up mechanisms on worker restarts.
- Clear query consistency requirements.

Replication cuts remote reads at the cost of storage, write amplification, and synchronization overhead. Frequently changing data may not suit wide replication.

## 10. Data Locality for Stateful Dataflows

For stateful operators, state is typically partitioned by key. When an event arrives, the runtime routes it to the worker owning that key's state.

~~~mermaid
flowchart LR
    E["Event key=customer-A"] --> P["Partitioner"]
    P --> W["Worker owns partition"]
    W --> S["Local keyed state"]
    S --> O["Updated output"]
~~~

This avoids reading/writing state from a remote store on every event. However, state locality must be coordinated with:

- Partition and key ownership.
- Checkpoints/changelogs.
- Rebalancing when adding/removing workers.
- State migration and restoration.
- Backpressure when a worker holds too many keys or large state.

### Rebalancing and State Migration

When a worker fails or the cluster scales:

1. The scheduler detects partitions needing an owner change.
2. The runtime locates the latest checkpoint or changelog.
3. State is restored on the new worker.
4. Routing metadata is updated by epoch/version.
5. New events route to the new owner once state is ready.

During transitions, prevent two workers from writing the same partition's state simultaneously without fencing/versioning. Otherwise, outputs can be duplicated or updates lost.

### Locality Must Not Break Consistency

A worker caching stale state can be fast yet wrong. For data with consistency requirements, enforce versions, leases, epochs, or transactional ownership. Optimize network costs only after read/write semantics are solid.

## 11. Observing and Measuring Locality Effectiveness

Do not judge locality solely by the percentage of tasks running on the same node. Measure bytes, time, and load distribution as well.

| Metric | Meaning |
|---|---|
| `local_read_bytes` | Bytes read from local storage/cache |
| `remote_read_bytes` | Bytes read over the network |
| `shuffle_write_bytes` | Bytes sent by a stage to other partitions |
| `shuffle_read_bytes` | Bytes received by a stage from shuffles |
| `network_wait_seconds` | Time spent waiting on the network |
| `serialization_seconds` | Time spent encoding/decoding |
| `locality_level` | Process/node/rack/remote placement |
| `task_input_records` | Number of records received per task |
| `task_duration_seconds` | Runtime of each task |
| `partition_skew_ratio` | Input imbalance ratio across partitions |
| `cache_hit_ratio` | Rate of successful cache lookups |
| `state_restore_bytes` | Volume of state moved during rebalancing |

Some useful comparisons:

~~~text
remote_read_ratio =
  remote_read_bytes / (local_read_bytes + remote_read_bytes)

shuffle_amplification =
  shuffle_write_bytes / source_input_bytes
~~~

These are diagnostic metrics, not targets that must always be 0. An intentional repartition can increase shuffle bytes while cutting skew and lowering total processing time.

### How to Investigate a Slow Stage

1. Compare input bytes and record counts across tasks.
2. Inspect shuffle read/write and network wait times.
3. Inspect serialization/compression time.
4. Check which workers suffer queue wait or lack CPU/memory.
5. Identify hot keys or imbalanced partitions.
6. Check data locality of sources, state, and caches.
7. Try pushdown, local combining, co-partitioning, or broadcast where appropriate.
8. Compare end-to-end latency and resource usage after changes.

## 12. Java 17: Local Combining Before Merging

The example below simulates three workers reading transaction shards. Each worker computes partial count and sum per product locally, then merges only partial records into the final result.

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

record Sale(String productId, long amount) {}

record Partial(long count, long sum) {
    Partial plus(Partial other) {
        return new Partial(
            Math.addExact(count, other.count),
            Math.addExact(sum, other.sum)
        );
    }
}

public class LocalCombineDemo {
    private static Map<String, Partial> aggregateLocally(List<Sale> shard) {
        Map<String, Partial> local = new HashMap<>();

        for (Sale sale : shard) {
            Partial contribution = new Partial(1, sale.amount());
            local.merge(sale.productId(), contribution, Partial::plus);
        }
        return local;
    }

    public static void main(String[] args) {
        Map<Integer, List<Sale>> workerShards = Map.of(
            0, List.of(
                new Sale("P1", 10),
                new Sale("P1", 20),
                new Sale("P2", 5)
            ),
            1, List.of(
                new Sale("P1", 7),
                new Sale("P2", 8),
                new Sale("P2", 2)
            ),
            2, List.of(
                new Sale("P1", 3),
                new Sale("P3", 9)
            )
        );

        Map<String, Partial> finalResult = new HashMap<>();

        for (Map.Entry<Integer, List<Sale>> shard : workerShards.entrySet()) {
            Map<String, Partial> local = aggregateLocally(shard.getValue());

            // In a distributed system, only these partial records are sent.
            System.out.println(
                "Worker " + shard.getKey() + " sends " + local
            );

            local.forEach((productId, partial) ->
                finalResult.merge(productId, partial, Partial::plus)
            );
        }

        System.out.println("Final result: " + finalResult);
    }
}
~~~

Final output:

~~~text
P1: count=4, sum=40
P2: count=3, sum=15
P3: count=1, sum=9
~~~

The example uses sum/count so partial states merge via addition. In real deployments, each worker sends partial records over the network to the reducer owning the corresponding product key. If the number of product keys approaches the record count, local combining saves fewer bytes; evaluate additional filtering, projection, compression, or partitioning strategies.

### Limitations of the Example

- Shard data is simulated inside a single process; the code opens no sockets or RPCs.
- No retries, checkpoints, or duplicate handling.
- Map iteration order is unspecified, though sum/count merges are associative and commutative in the non-overflowing range.
- Bounded integers throw on overflow with `Math.addExact`; applications must choose appropriate numeric types and error handling.
- With deletes/updates, partial aggregates must carry signed deltas and old values.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Pulling all data to a coordinator | Network bottleneck and overloaded coordinator | Pushdown, local processing, and local combining |
| Partitioning by a key unrelated to computation | Requires reshuffling before group/join | Choose partition key matching state and join predicates |
| Two join sides using different partitioners | Matches reside on different workers | Co-partitioning or intentional repartitioning |
| Broadcasting too large a table | Every worker runs out of memory | Measure serialized size and cap broadcasts |
| Hash partitioning while ignoring hot keys | One worker becomes a straggler | Skew-aware partitioning or two-stage aggregation |
| Salting every key | Inflates state and merge overhead | Salt only measured hot keys |
| Waiting too long for local workers | Idle tasks and higher latency | Locality wait budgets and fallbacks |
| Running tasks remotely without accounting for state moves | Raises network and restore costs | Cost model including data and state locality |
| Caches without versions/invalidation | Stale results | Versions, TTLs, and consistency contracts |
| Rebalancing without fencing old owners | Two workers write the same state | Epochs/leases and ownership transitions |
| Heavy compression when CPU is saturated | CPU becomes the new bottleneck | Measure CPU/network and pick appropriate codecs/levels |
| Evaluating only by local-task ratio | Misses actual byte volume and runtime | Measure local/remote bytes, shuffles, wait times, and skew |

## 14. Practice Exercises

### Exercise 1 — Calculating Transfer Volume

There are 12 workers, each reading 500,000 events of 120 bytes each. If all events are sent to one reducer, estimate the payload to transfer. If each worker locally combines into 2,000 partial records of 40 bytes each, what is the total partial payload? Calculate the reduction percentage.

**Hint:** raw data is 720 MB; partial data is `12 × 2,000 × 40 = 960,000` bytes, roughly 0.96 MB. Reduction is approximately 99.87%, excluding protocol overhead.

### Exercise 2 — Choosing a Partition Key

A pipeline computes total revenue by `customerId` and then joins with `Customers` on `customerId`. Propose a partition key and explain why round-robin cannot preserve local state/joins. State the conditions for co-partitioning two inputs.

### Exercise 3 — Broadcast or Shuffle Join?

`Orders` is 500 GB, `Customers` is 15 MB, and the cluster has 30 workers. Compare broadcasting `Customers` against shuffling both sides. What factors could make broadcast unsuitable?

### Exercise 4 — Hot Key

One customer accounts for 35% of events. Hash partitioning makes one worker much slower. Propose two-stage aggregation with salting and state which aggregation types can be merged safely.

### Exercise 5 — Locality-Aware Scheduling

A task needs to read 8 GB of local data, but the worker holding the partition is busy for another 12 seconds. A remote worker is idle immediately and the network can transfer the data in 4 seconds. Which placement should be chosen assuming equal compute times? Also analyze the case where the local worker is free in just 2 seconds.

### Exercise 6 — Stateful Rebalance

A partition holding state for many customers is moved to a new worker. Describe checkpointing, restoring, fencing the old owner, and updating routing to neither lose nor duplicate updates.

### Exercise 7 — Reading Metrics

A stage has high shuffle writes, high network wait, and one partition receives 10x the median input. Outline an investigation sequence and at least two ways to cut costs while preserving semantics.

### Checklist Before Optimizing Data Locality

- Does the task read data process-local, node-local, rack-local, or remotely?
- Can filters, projections, or partial aggregates be pushed down to the source?
- Does the partition key match group-by, state keys, and join predicates?
- Do join inputs share the same partitioner and partition assignment?
- Is the broadcast side small enough to replicate safely?
- Are hot keys or range skew turning one worker into a straggler?
- Is locality wait stalling tasks for too long?
- Does placement factor in CPU, memory, queue wait, and state movement?
- Do compression/batching reduce network usage without hurting CPU or latency?
- Do caches/replicas have explicit versioning and consistency policies?
- Do rebalances have checkpoints, fencing, and routing epochs?
- Do metrics track bytes, shuffles, wait times, skew, and end-to-end latency?

Keeping data close to computation starts with aligning partitions to the unit of computation, then pushing filters, projections, and aggregations to the workers owning the data. Co-partitioning and local joins avoid shuffles when inputs align; broadcast fits when one side is small; salting and adaptive partitioning address hot keys. Schedulers must balance locality with resources, fairness, and wait times. Measure bytes transferred, shuffles, queue waits, and partition skew to verify which optimizations genuinely improve the whole pipeline.
