# Mapping a Logical Graph to Execution Processes and Machines

> **Key takeaway:** A logical graph describes which operations data passes through and the dependencies between them. When running in a distributed environment, the runtime must turn that graph into a physical execution graph: splitting operators into tasks/subtasks, deciding how data moves across each edge, assigning tasks to processes and machines, allocating resources, and coordinating data transfer and failure recovery. The same logical graph can produce many different physical plans depending on workload, parallelism, locality, state, and infrastructure constraints.

This lesson belongs to the **Distributed Execution** chapter of the **DATAFLOW_PROGRAMMING** module. It connects graph mapping with pipelines, scheduling, stream merging, backpressure, distributed processing, and implementations using Java `CompletableFuture` or Reactive Streams. The focus is on understanding the boundary between the logical model and deployment, choosing partitioning/data exchange strategies, and evaluating the impact of placing tasks across different processes and machines.

## 1. From Logical Graph to Execution Graph

A dataflow graph typically has two components:

- **Vertex/operator:** a processing step such as reading a source, filtering, transforming, joining, aggregating, or writing to a sink.
- **Edge:** a dependency relationship and data transfer path between operators.

A logical graph focuses on processing semantics. For example, a pipeline that counts orders per store:

~~~mermaid
flowchart LR
    S["Order source"] --> V["Validate"]
    V --> F["Filter valid orders"]
    F --> E["Enrich store data"]
    E --> G["Group by store"]
    G --> K["Write summary"]
~~~

This graph does not yet specify how many workers exist, which task runs on which machine, how data is sent over the network, or where state is stored.

At deployment time, the runtime builds a **physical execution graph**. An operator can be multiplied into multiple subtasks running in parallel; a logical edge can become one or more data transfer channels; and the scheduler assigns tasks to processes and machines with suitable resources.

~~~mermaid
flowchart TB
    subgraph M1["Machine A"]
      A1["Process 1<br/>Source subtask"]
      A2["Process 1<br/>Validate subtask"]
    end
    subgraph M2["Machine B"]
      B1["Process 2<br/>Filter subtask 0"]
      B2["Process 2<br/>Filter subtask 1"]
    end
    subgraph M3["Machine C"]
      C1["Process 3<br/>Aggregate subtask 0"]
      C2["Process 3<br/>Aggregate subtask 1"]
    end
    A1 --> A2
    A2 --> B1
    A2 --> B2
    B1 --> C1
    B2 --> C2
~~~

The physical diagram is just one illustrative task placement. The runtime can place multiple subtasks in the same process, split them across multiple processes, or distribute them across multiple machines.

### Learning Objectives

After this lesson, you can:

1. Distinguish between a logical graph and a physical execution graph.
2. Explain operator, task, subtask, process, worker, and machine.
3. Choose parallelism and data exchange strategies on edges.
4. Partition by key, round-robin, range, or broadcast consistently with semantics.
5. Evaluate locality, network cost, resource placement, and data skew.
6. Understand state ownership, rescaling, checkpointing, and recovery in distributed systems.

## 2. Conceptual Layers at Deployment

Terminology varies across frameworks, but you can think in terms of the following layers:

| Concept | Role | Example |
| --- | --- | --- |
| **Logical operator** | A processing step according to business semantics | Filter orders |
| **Logical edge** | Data relationship between two operators | Filter sends results to Enrich |
| **Physical task/subtask** | A concrete execution instance of an operator | Enrich subtask 0 |
| **Execution slot/resource** | The share of resources allocated to a task | CPU quota, memory, slot |
| **Process/worker** | Execution space running one or more tasks | JVM worker process |
| **Machine/node** | Physical machine or VM/container host | Worker node A |
| **Cluster/runtime** | Component for scheduling, coordination, and monitoring | Job manager + workers |

An operator can be executed by multiple subtasks. For example, a Filter operator with parallelism 4 creates four subtasks. Each subtask processes a portion of the input stream.

A process is the execution and failure boundary at the OS/container level. One process can contain multiple tasks if the framework supports runtime sharing. One machine can run multiple processes; multiple machines form a cluster.

You should not equate the number of operators, tasks, processes, and machines. They are different levels of abstraction.

## 3. Parallelism: Splitting Work into Multiple Subtasks

There are three common forms of parallelism:

- **Data parallelism:** multiple subtasks execute the same operation on different data partitions.
- **Pipeline parallelism:** different stages run concurrently; data from an earlier stage can flow to the next stage as soon as it is ready.
- **Task parallelism:** independent branches of the graph run concurrently.

~~~mermaid
flowchart LR
    I["Input"] --> A0["Filter 0"]
    I --> A1["Filter 1"]
    I --> A2["Filter 2"]
    A0 --> B0["Aggregate 0"]
    A1 --> B0
    A2 --> B0
~~~

In the example, three Filter subtasks process different portions of the data. Aggregate receives results from all three branches.

If the source has a rate of \(\lambda\) records/s and divides them evenly across \(p\) subtasks, the average load per subtask is approximately:

\[
\lambda_{\text{subtask}} \approx \frac{\lambda}{p}.
\]

This is only an estimate when partitions are evenly distributed and the processing cost per record is similar. If a hot key exists or one partition contains more expensive records, the actual load can be heavily skewed.

### 3.1. Parallelism Does Not Automatically Make the System Faster

Increasing parallelism can increase processing capacity, but it also increases:

- The number of tasks, threads, and scheduler overhead.
- Network connections and the number of channels.
- Shuffle, serialization, and coordination costs.
- Memory reserved for buffers and state.
- Pressure on shared databases or APIs.

If the bottleneck is a database that only allows 200 queries/s, increasing from 8 workers to 64 workers may only overload the connection pool and the database.

Measure each stage and identify resource limits before increasing parallelism.

## 4. Edges in the Physical Graph: How Does Data Flow?

A logical edge does not necessarily correspond to a single physical connection. The runtime must choose how to exchange data between producer subtasks and consumer subtasks.

Common patterns:

| Pattern | Transfer Method | When to Use |
| --- | --- | --- |
| **Forward / point-to-point** | Upstream subtask sends to the corresponding downstream subtask | Preserve partition mapping, no repartition needed |
| **Round-robin / rebalance** | Distribute records across consumers in turn | Load balancing when key affinity is not needed |
| **Rescale** | One upstream subtask sends to a group of downstream consumers | Adjust parallelism according to topology |
| **Keyed shuffle** | Hash or partition by key so the same key reaches the same owner | Aggregation, join, or keyed state |
| **Broadcast** | Every consumer receives a copy of the data | Small reference tables or control events |
| **Gather / global** | Multiple producers send to one consumer or a small group | Global ordering, final aggregation |
| **All-to-all shuffle** | Every producer can send data to multiple consumers | Complex sorting, joining, repartitioning |

### 4.1. Forward

Forward preserves a one-to-one mapping between subtasks. It usually reduces repartitioning cost, but it does not guarantee that data is in the same thread or process; that depends on the runtime and placement plan.

### 4.2. Rebalance

Rebalance distributes records in turn or using a balancing mechanism across consumers. This is useful when records are independent and there is no need to keep the same key on the same subtask.

If downstream needs to update state by `customerId`, round-robin can send two records for the same customer to two different workers and scatter state incorrectly with respect to semantics.

### 4.3. Keyed Shuffle

Keyed shuffle determines the owner of a record from its key:

\[
partition = hash(key) \bmod P
\]

Where \(P\) is the number of target partitions/subtasks. All records with the same key must be routed to the same partition under the same mapping rule.

~~~mermaid
flowchart LR
    A["Orders"] --> H["Partition by customerId"]
    H --> P0["Partition 0"]
    H --> P1["Partition 1"]
    H --> P2["Partition 2"]
    P0 --> W0["Worker 0"]
    P1 --> W1["Worker 1"]
    P2 --> W2["Worker 2"]
~~~

Keyed shuffle supports stateful operators, but it generates network traffic if the producer and owner reside on different machines. A key with an excessive volume of data can also become a hot key.

### 4.4. Broadcast and Gather

Broadcast sends a copy of each record to every consumer. It is suitable for configuration or small reference tables. If a large stream is broadcast, network traffic grows proportionally to the number of consumers.

Gather collects data into a single point. It is useful for final results or operations requiring a single aggregation point, but it can create a bottleneck because one subtask must receive the entire load.

## 5. Example: Mapping a Pipeline onto Three Machines

Suppose a system receives 12,000 orders/s, needs to validate them, enrich by `storeId`, and then aggregate revenue per store.

Logical graph:

~~~mermaid
flowchart LR
    S["Source"] --> V["Validate"]
    V --> E["Enrich"]
    E --> A["Aggregate by storeId"]
    A --> K["Sink"]
~~~

A hypothetical physical plan:

| Operator | Parallelism | Placement | Exchange |
| --- | ---: | --- | --- |
| Source | 2 | Machine A, process P1 | Forward |
| Validate | 4 | Machines A and B | Rebalance |
| Enrich | 4 | Machines B and C | Keyed lookup/cache |
| Aggregate | 4 | Machines A, B, C | Keyed shuffle by storeId |
| Sink | 2 | Machine C | Gather by sink partition |

The table is only a design example. In practice, Enrich can use broadcast reference data if the store table is small; if it calls an external service, concurrency limits and caching are needed. Sink can be partitioned instead of gathering everything into a single task.

~~~mermaid
flowchart TB
    subgraph A["Machine A"]
      S0["Source 0"]
      V0["Validate 0"]
      G0["Aggregate 0"]
    end
    subgraph B["Machine B"]
      S1["Source 1"]
      V1["Validate 1"]
      V2["Validate 2"]
      E0["Enrich 0"]
      G1["Aggregate 1"]
    end
    subgraph C["Machine C"]
      V3["Validate 3"]
      E1["Enrich 1"]
      E2["Enrich 2"]
      E3["Enrich 3"]
      G2["Aggregate 2"]
      G3["Aggregate 3"]
      K["Sink partitions"]
    end
    S0 --> V0
    S1 --> V1
    S1 --> V2
    V0 --> E0
    V1 --> E1
    V2 --> E2
    V3 --> E3
    E0 --> G0
    E1 --> G1
    E2 --> G2
    E3 --> G3
    G0 --> K
    G1 --> K
    G2 --> K
    G3 --> K
~~~

The diagram shows that logical operators are instantiated into multiple subtasks and placed across multiple machines. An edge can be a local channel if both endpoints share a process, IPC if they are in different processes on the same host, or a network channel if they are on different hosts.

## 6. Placement: Choosing Processes and Machines for Tasks

The scheduler needs to decide where tasks run. The goal is not just to find a machine with spare CPU, but also to balance multiple factors:

- CPU, memory, disk, and network capacity.
- Data locality: where the data or state already resides.
- Network bandwidth and latency between machines.
- GPUs or specialized hardware if an operator requires them.
- Affinity: tasks should be placed close to another task/dataset.
- Anti-affinity: critical replicas should reside in different failure domains.
- Security, tenant, or deployment-zone constraints.
- Reserve resources for checkpointing, recovery, and bursts.

A scheduler may prefer placing consecutive operators in the same process to reduce network hops. However, packing everything into one process means a single process failure can halt multiple stages at once and increase resource contention.

### 6.1. Locality and Data Movement Cost

Suppose operator A produces 100 MB/s and operator B consumes that stream:

- Same process: can pass via an internal queue, avoiding network serialization.
- Different processes on the same machine: requires IPC or local transport, still incurring copy/serialization overhead.
- Different machines: requires serialization, sending over the network, and deserialization.

Good locality reduces network traffic and latency. However, placing solely for locality can overload a machine or place multiple replicas in the same failure domain. Locality must be balanced against capacity and resilience.

### 6.2. Affinity and Anti-Affinity

- **Affinity** helps tasks that communicate heavily be placed close together.
- **Anti-affinity** keeps critical replicas separated across hosts/racks/zones to reduce correlated failure risk.

For example, two replicas of a stateful service should not both depend on a single machine if the availability requirement must tolerate machine failures.

## 7. Network Exchange, Serialization, and Backpressure

When an edge crosses the network, records must be encoded into bytes, sent over a transport, and decoded at the consumer. Costs include:

- Serialization/deserialization.
- Network latency and bandwidth.
- Buffering and batching.
- Memory copies, compression, and encryption.
- Retries on connection failures.
- Waiting queues when downstream is slow.

If records are small and numerous, per-message overhead can be substantial. Batching multiple records into a single network frame reduces fixed overhead, but overly large batches can increase latency and memory usage.

### 7.1. Backpressure Across Machine Boundaries

If the consumer processes slower than the producer, the queue between the two tasks grows. A runtime can propagate demand upstream, pause reading, or limit the number of open buffers.

~~~mermaid
flowchart LR
    P["Producer task"] --> Q["Bounded network queue"]
    Q --> C["Consumer task"]
    C -. "demand / credits" .-> Q
    Q -. "slow down or stop sending" .-> P
~~~

If the source cannot pause, the system must choose an overflow policy such as a durable queue, rejection, business-rule dropping, or spill-to-disk. Unbounded buffers merely shift the problem to memory exhaustion.

## 8. Data Partitioning and Load Balancing

Partitioning determines which subtask processes which record. Choosing a partition key requires considering:

- Is the key evenly distributed?
- Is per-key ordering required?
- Does any key generate disproportionately high data volume?
- Do multiple streams need to be joined on the same key?
- When parallelism increases, how does the key-to-worker mapping change?

### 8.1. Hash Partitioning

Hash partitioning distributes keys based on a hash function. This is simple and supports colocation of records with the same key. However, changing the number of partitions typically causes many keys to change owners.

### 8.2. Range Partitioning

Range partitioning divides the key space into contiguous intervals. It is useful for range queries or when sorting is required, but skewed distributions can cause one range to receive far more data than others.

### 8.3. Hot Keys and Skew

If 40% of orders belong to one large store, that store's partition can become a bottleneck while other partitions sit idle.

Some mitigation approaches:

- Split the hot key into sub-shards and merge the results afterward.
- Use local pre-aggregation before the keyed shuffle.
- Choose a composite partition key if business logic permits.
- Rate-limit load by tenant/key.
- Increase parallelism only when state and semantics can be split.

Splitting a hot key can break the "same key on one owner" property, so a final merge step is required and you must define how to preserve exact result semantics.

## 9. Stateful Operator Mapping and State Ownership

For stateful operators, mapping is not only about where code runs. It also determines which subtask owns the state of a key or partition.

For example, aggregating revenue by `storeId` requires maintaining a total for each store. If every event for a store is sent to the same keyed partition, state can be managed locally at that subtask.

When parallelism changes, keys can move to different subtasks. The runtime must transfer state or restore state from a checkpoint according to the new mapping.

Some frameworks divide state into key-groups or partitions smaller than the worker count to support rescaling. A key-group is a unit of state that can be redistributed when the number of subtasks changes.

### 9.1. Why Can't You Just Change the Worker Count?

Suppose there are 128 key-groups and currently 4 subtasks, each owning 32 key-groups. When scaling up to 8 subtasks, the runtime can redistribute the key-groups according to the new mapping.

If you simply add workers without migrating state, the new workers may lack historical data for the keys routed to them. Aggregation results would start from an empty state and be wrong.

Therefore, rescaling a stateful graph requires coordination:

1. Pause or establish a consistent point.
2. Persist state along with source positions.
3. Compute the new key-group mapping.
4. Distribute state to the new subtasks.
5. Resume reading from the appropriate offset/sequence.
6. Verify there is no data loss or out-of-policy duplicate processing.

## 10. Checkpointing and Recovery When Tasks or Machines Fail

A distributed graph must anticipate that tasks, processes, or machines can stop unexpectedly.

A consistent checkpoint typically stores:
- Operator/subtask state.
- Source offsets or sequences.
- Metadata needed to restore windows, timers, and channels.
- Sink transaction or commit information if supported by the runtime.

When a failure occurs, the runtime restarts tasks on processes/machines with available resources, loads the checkpoint, and resumes reading data from the appropriate position.

~~~mermaid
flowchart TD
    R["Running graph"] --> C["Create consistent checkpoint"]
    C --> S["Persist state + source offsets"]
    S --> F{"Task or machine fails?"}
    F -->|No| R
    F -->|Yes| P["Schedule replacement tasks"]
    P --> L["Load checkpoint"]
    L --> O["Restore source positions"]
    O --> R
~~~

Checkpointing alone does not guarantee that all external side effects occur only once. The sink needs transactions, idempotency, or a commit mechanism coordinated with the runtime. If a task makes an HTTP call and crashes before recording the result, a retry may invoke the HTTP call again.

### 10.1. Failure Domains

Do not just count machines. Check whether machines share:

- A rack or switch.
- An availability zone.
- A storage backend.
- A power supply.
- A control plane or network path.

Anti-affinity and replication are only useful if replicas are genuinely separated from failure domains that can fail together.

## 11. Task Scheduling and Deployment Lifecycle

A distributed runtime typically executes these steps:

1. Receive the logical graph and parallelism configuration.
2. Optimize the graph and build the physical execution graph.
3. Choose an exchange strategy for each edge.
4. Split operators into tasks/subtasks.
5. Compute resource requirements for tasks.
6. Select processes/machines based on capacity, locality, and constraints.
7. Initialize tasks, connect channels, and load required state.
8. Start sources, coordinate backpressure, and monitor progress.
9. On scale or failure, reschedule and recover state.

Runtimes implement these steps differently: some use a job manager and workers, while others use actors, container schedulers, or task executors. The key principle is separating logical plan decisions from placement/execution plan decisions.

### 11.1. Static vs. Dynamic Placement

- **Static placement:** locations or parallelism are pre-configured. Easy to predict, but less adaptable when load changes.
- **Dynamic scheduling:** the runtime can reallocate tasks, scale, or move workloads based on resources and load. More flexible, but requires controlling state migration, warm-up, and network churn.

Not every framework supports migrating running tasks. Some can only restart the job with new parallelism.

## 12. Example Physical Plan Configuration

The snippet below is pseudo-configuration illustrating deployment intent, not a configuration file for a specific framework:

~~~yaml
job: order-revenue
operators:
  source:
    parallelism: 2
    state: stateless
  validate:
    parallelism: 4
    state: stateless
  enrich:
    parallelism: 4
    state: reference-cache
  aggregate:
    parallelism: 8
    partition_by: storeId
    state: keyed
  sink:
    parallelism: 2
    delivery: idempotent-upsert

edges:
  source-validate:
    exchange: forward
  validate-enrich:
    exchange: rebalance
  enrich-aggregate:
    exchange: keyed-shuffle
    key: storeId
  aggregate-sink:
    exchange: partitioned-output

placement:
  aggregate:
    spread_across_hosts: true
  sink:
    network_zone: internal
~~~

The configuration specifies parallelism, state types, exchanges, and placement constraints. The runtime still must validate actual resources, machine limits, slot counts, and topology feasibility.

Do not copy this pseudo-configuration into production. Exact syntax, semantics, and options depend on the engine in use.

## 13. Java: Explicit Key Partitioning

A small example showing how to compute the target partition from a key:

~~~java
public final class KeyPartitioner {
    private KeyPartitioner() {}

    public static int partition(String key, int partitionCount) {
        if (key == null || partitionCount <= 0) {
            throw new IllegalArgumentException();
        }

        return Math.floorMod(key.hashCode(), partitionCount);
    }

    public static void main(String[] args) {
        int count = 4;
        System.out.println(partition("store-17", count));
    }
}
~~~

This function demonstrates hash partitioning in a Java program. In a real distributed system:

- All producers and consumers must use the same hash/partition mapping rule.
- The partition count must not be changed arbitrarily if state is bound to partitions.
- A migration/rescaling strategy is needed when the mapping changes.
- Across multiple languages, do not assume each runtime's default hash is identical.
- If a stable mapping is required when adding nodes, consider consistent hashing or runtime-managed key-group mapping.

Java's `String` hash has deterministic rules, but using modulo partition count directly still causes many keys to switch partitions when the count changes.

## 14. CompletableFuture and Distributed Execution Boundaries

`CompletableFuture` helps compose asynchronous steps within a single JVM. It does not automatically turn a local `Executor` into a distributed scheduler.

Example:

~~~java
CompletableFuture<Result> result =
    CompletableFuture.supplyAsync(
        () -> localTransform(input),
        localExecutor
    );
~~~

This snippet only runs the task on the provided `Executor`. To execute on another machine, the application needs a mechanism to submit tasks over RPC/a message broker or use a distributed runtime that manages the graph.

An application-level abstraction can represent remote task submission:

~~~java
import java.util.concurrent.CompletionStage;

interface RemoteTaskClient {
    CompletionStage<PartitionResult> submit(
        String workerId,
        PartitionTask task
    );
}

record PartitionTask(String partitionId, String inputLocation) {}
record PartitionResult(String partitionId, long processedCount) {}
~~~

The interface only describes an asynchronous contract. The implementation requires serialization, transport, timeouts, authentication, retries, idempotency, and task ID tracking. Do not treat `CompletionStage` as a guarantee that a task ran in another process.

## 15. Evaluating a Physical Plan

A good physical plan must balance throughput, latency, resource cost, and resilience.

| Criterion | Evaluation Question |
| --- | --- |
| Throughput | How many records/s can each subtask process? |
| Latency | How much time do edge queues and network hops add? |
| CPU | Are some tasks saturating CPU while others are idle? |
| Memory | Do buffers, caches, and state exceed limits? |
| Network | Does shuffling create heavy traffic or hotspots? |
| Skew | Which partition receives more records/bytes? |
| Locality | Can tasks be placed closer to data/state to reduce transfer? |
| Availability | Are replicas separated across failure domains? |
| Recovery | How long does checkpoint restore and replay take? |
| Rescaling | Can state be safely transferred to a new parallelism? |

Useful metrics:

- Records/s and bytes/s per operator/subtask.
- Queue depth, backpressure time, and busy/idle time.
- Network bytes, retransmissions, and serialization time.
- CPU/memory per process and host.
- State size, checkpoint duration/size.
- Restart count, recovery duration, and failed tasks.
- Per-key/per-partition traffic to detect skew.

Do not look only at job-wide throughput. A congested subtask can be hidden by the operator's average.

## 16. Common Design Mistakes

### 16.1. Gathering Too Early

Collecting all data into a single subtask before a large aggregation step creates a bottleneck. Aggregate locally first, then send only partial results to a global merge step if semantics permit.

### 16.2. Broadcasting Large Data

Broadcasting a large table to every worker increases network and memory usage proportionally to the number of consumers. Consider a partitioned join, a refreshable cache, or a distributed lookup service.

### 16.3. Partitioning on a Skewed Key

One key accounting for most of the load overloads a single subtask. You can split the hot key into sub-shards and merge them, while preserving exact result semantics.

### 16.4. Scaling Without Considering State

Increasing parallelism without migrating keyed state can lose history or produce inconsistent results. Compatible checkpointing and state mapping are required.

### 16.5. Placing Replicas in the Same Failure Domain

Multiple replicas on the same host do not protect against host failure. Placement must consider host, rack, and zone according to availability requirements.

### 16.6. Ignoring Network Serialization

A light-CPU operator can be bottlenecked by serialization and network transfer when placed far from the producer. Measure bytes/s, record size, and network hops before concluding CPU is insufficient.

## 17. Practice Exercise: Mapping an Order Aggregation Graph

A pipeline receives 20,000 orders/s with the logical graph:

~~~mermaid
flowchart LR
    S["Source"] --> V["Validate"]
    V --> F["Filter"]
    F --> E["Enrich by store"]
    E --> A["Aggregate by store"]
    A --> K["Sink"]
~~~

The infrastructure has three worker machines. Each machine has 8 CPU cores and 16 GB RAM. The Validate operator can handle 6,000 orders/s per subtask; Enrich can handle 4,000 orders/s per subtask; Aggregate needs to maintain state by `storeId`. One large store generates 35% of total orders.

Design:

1. Parallelism for Source, Validate, Enrich, and Aggregate.
2. Exchange strategy on each edge.
3. Which operators should be colocated to reduce network traffic?
4. How to detect and mitigate the large store's hot key?
5. When scaling Aggregate from 6 to 9 subtasks, how must state be handled?
6. If one worker machine fails, which tasks need to restart and which checkpoint must be restored?
7. Which metrics help determine whether the bottleneck is CPU, network, state, or skew?

<details>
<summary>Solution Hints</summary>

Total load is 20,000 orders/s. Validate needs at least 4 subtasks at 6,000/s per subtask, before accounting for overhead and headroom. Enrich needs at least 5 subtasks at 4,000/s. You can choose higher parallelism for headroom, but you must check CPU, network, and lookup service limits.

Source can be partitioned; Validate and Filter use forward or rebalance depending on mapping and load. Enrich can use caching/broadcast if the store reference table is small. Before Aggregate, use keyed shuffle by `storeId` so the same key goes to the same state owner. The large store creates a hot key; you can use local pre-aggregation or shard the key and merge results for that store.

When scaling Aggregate, you must checkpoint state and source offsets, then redistribute key-groups/state according to the new mapping. When a worker fails, the runtime restarts affected subtasks and restores the appropriate checkpoint. Monitor per-subtask records/s, queue/backpressure, CPU, network bytes, state size, and checkpoint/recovery time.

This is a baseline outline; final parallelism and placement must be validated by benchmarking on a representative workload.

</details>

### Self-Check Questions

1. **How does a logical graph differ from a physical graph?** A logical graph describes operations and dependencies; a physical graph describes actual tasks/subtasks, exchanges, and placement.
2. **Can a single operator create multiple subtasks?** Yes; that is how data parallelism is implemented.
3. **When do you use keyed shuffle?** When records with the same key must reach the same owner to join or update keyed state.
4. **What is the drawback of broadcast?** Network traffic and memory scale with the number of consumers.
5. **Why is locality not the only criterion?** It can overload a single host or place replicas in the same failure domain.
6. **What is needed when scaling a stateful operator?** Checkpointing and redistributing state according to the new mapping.
7. **Does `CompletableFuture` automatically execute on another machine?** No; it requires remote transport or a distributed runtime.

## 18. Key Terms

| Term | Meaning |
| --- | --- |
| **Logical graph** | Graph of operators and dependencies by processing semantics |
| **Physical execution graph** | Graph of actual tasks/subtasks, channels, and placement |
| **Operator** | A processing step in a dataflow |
| **Task/subtask** | An execution instance of an operator over a portion of data |
| **Parallelism** | Number of subtasks processing an operator concurrently |
| **Exchange** | Mechanism for transferring/distributing data between operators |
| **Keyed shuffle** | Partitioning records by key |
| **Broadcast** | Sending a copy of each record to every consumer |
| **Gather** | Collecting multiple streams to one point or a small group |
| **Placement** | Decision of which process/machine runs a task |
| **Data locality** | Degree to which a task runs near the data/state it needs |
| **Data skew** | Uneven load distribution across partitions |
| **Key-group** | Unit of state redistributed during rescaling |
| **Checkpoint** | Snapshot of state and progress for recovery |
| **Failure domain** | Scope of resources that can be affected together by a single failure |
| **Rescaling** | Changing parallelism and redistributing tasks/state |

## 19. Conclusion

Mapping a logical graph to execution processes and machines is the step that turns a dataflow model into a system capable of running in a cluster. The runtime splits operators into subtasks, chooses exchanges for each edge, partitions data, assigns tasks to processes/machines, and coordinates resources, network, state, and checkpointing.

An effective physical plan must match the workload and data semantics. Keyed shuffle preserves per-key state; rebalance helps distribute load; broadcast supports small reference data; locality reduces network cost but must be balanced with capacity and failure domains. When rescaling or recovering, state and source positions must be coordinated so results are neither lost nor duplicated out of policy. Measuring metrics per subtask, partition, and edge helps pinpoint bottlenecks and tune the graph with evidence.
