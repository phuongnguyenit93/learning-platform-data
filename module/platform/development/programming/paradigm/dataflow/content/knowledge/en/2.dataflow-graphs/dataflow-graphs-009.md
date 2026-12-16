# Logical Graphs and Physical Execution Graphs

In **dataflow programming**, we describe a processing pipeline as a graph: **nodes** represent data sources, transformations, joins, or result sinks; **edges** represent how data or dependencies flow from one node to another. However, the graph used to **express the problem** is not necessarily the same graph the system **actually executes** across CPUs, threads, processes, or servers.

Two levels of representation must be distinguished:

- **Logical dataflow graph:** expresses *what* processing must occur semantically and which steps each result depends on.
- **Physical execution graph:** expresses *how* operators are realized as concrete tasks: how many replicas, which algorithms, which steps are fused or split, how data is partitioned and transferred, and which executors or workers run them.

This is foundational for understanding pipeline design, dependency-based scheduling, throughput optimization, backpressure, and distributed processing. Libraries like Java `CompletableFuture` and Reactive Streams systems reflect part of the relationship between dependency definitions and execution; the degree of automatic graph optimization depends on the framework.

## 1. Why Are Two Graph Levels Needed?

Consider an order-invoicing task. Inputs consist of **orders** and **customers**. The process must:

1. Read and normalize order records.
2. Drop invalid orders.
3. Join each order with customer info by `customerId`.
4. Compute the discounted amount.
5. Write invoices.

This business description suffices to specify inputs, outputs, and dependencies. It **does not yet answer** how many workers perform reads, whether the join uses hash or sort-merge, how many times data crosses the network, or whether each node gets its own thread.

```mermaid
flowchart LR
    O["Orders"] --> P["Parse / Normalize"]
    P --> V["Validate / Filter"]
    V --> J["Join by customerId"]
    C["Customers"] --> J
    J --> A["Compute invoice"]
    A --> S["Write results"]
```

That is the **logical graph**. As long as the join, filter, and pricing results remain unchanged, the system can organize execution differently to fit data and resources.

> **Core point:** The logical graph answers *what must be computed and how steps depend on each other*; the physical graph answers *with which tasks, resources, and data-transport paths that computation runs*.

## 2. Components and Characteristics of a Logical Graph

A logical graph can be denoted \(G_L = (V_L, E_L)\):

- \(V_L\): set of meaningful operators or tasks, e.g. `filter`, `map`, `join`, `aggregate`, `sink`.
- \(E_L\): set of dependency or dataflow relationships between operators.
- Each node may carry a **data contract**: type/schema, input conditions, transformation, output emission conditions, and retained state.

For the invoicing pipeline:

| Logical Node | Purpose | Required Dependencies |
| --- | --- | --- |
| `ReadOrders` | Provide orders | Orders source |
| `Normalize` | Normalize order data | `ReadOrders` |
| `ValidOrders` | Keep valid orders | `Normalize` |
| `ReadCustomers` | Provide customer info | Customers source |
| `JoinByCustomerId` | Match orders with corresponding customers | `ValidOrders` and `ReadCustomers` |
| `ComputeInvoice` | Compute invoice per discount rules | `JoinByCustomerId` |
| `WriteInvoices` | Persist results | `ComputeInvoice` |

In **bounded** (batch) data, `join` may mean joining two tables. In **streaming**, the label `join` alone is insufficient: you must specify key matching, data versions, time intervals, windows, state, and late-event handling. These belong to **logical semantics** because they can alter results.

The logical graph is typically decoupled from:

- Available threads or machines.
- Intermediate queue sizes.
- Number of operator replicas.
- Network data-exchange methods.
- Implementation algorithm choices and task placement.

This separation allows the same business pipeline to run on a local laptop or a distributed cluster without redefining the processing logic.

## 3. What Does a Physical Execution Graph Represent?

A **physical execution graph** concretizes a logical graph into schedulable, operational units of work. Physical nodes may be **operator instances**, **tasks**, **stages**, **processes**, or fused operator groups; naming and granularity depend on the system.

For instance, the runtime decides to:

- Read orders using **4 tasks** covering four data partitions.
- Fuse `Normalize` and `ValidOrders` into the same processing chain per task.
- Read customers using **2 tasks**.
- **Redistribute (shuffle/exchange)** both sources by `customerId` so records sharing a key land in the same join group.
- Run **4 join tasks**, each also computing invoices.
- Use **4 writer tasks**; exact counts may differ in a real deployment.

```mermaid
flowchart TD
    O["Scan orders<br/>(4 tasks)"] --> F["Normalize + Filter<br/>(4 tasks, chainable)"]
    F --> XO["Hash partition / Exchange<br/>(4 partitions)"]
    C["Scan customers<br/>(2 tasks)"] --> XC["Hash partition / Exchange<br/>(4 partitions)"]
    XO --> J["Join + ComputeInvoice<br/>(4 tasks)"]
    XC --> J
    J --> S["WriteInvoices<br/>(4 writers)"]
```

This diagram **groups multiple tasks into one block for readability**; at runtime there are individual task instances and separate data-exchange channels. Edges crossing `Exchange` may involve network transfer, buffering, or temporary spills; edges between chained operators inside one worker may simply be function calls or in-memory handoffs.

The physical graph answers questions the logical graph cannot: which task is waiting for data, where network boundaries lie, how many parallel replicas exist, where memory buffers sit, and which workers bear load.

## 4. Mapping from Logical to Physical Is Not Necessarily One-to-One

| Scenario | In the Logical Graph | In the Physical Graph |
| --- | --- | --- |
| Parallel execution | One `Filter` node | Multiple `Filter` tasks across partitions |
| Operator fusion/chaining | `Parse → Filter → Map` as three nodes | One processing chain inside the same task |
| Inserting transport steps | `Orders → Join` as one edge | `Orders → Exchange → Join` |
| Algorithm selection | One `Join` node | Hash join, sort-merge join, or another strategy |
| Replicating data | One customer stream entering `Join` | Broadcast a small table to all join tasks |
| Staged scheduling | Sequence of transformations | Multiple stages separated by shuffle or materialization |

Consequently:

- **One logical node → many physical nodes:** an operator is replicated to exploit data parallelism.
- **Many logical nodes → one physical task:** operators are chained/fused to cut data-transfer, task-creation, and scheduling overhead.
- **One logical edge → many physical components:** a connection may require serialization, partitioning, network exchange, and buffering.
- **One logical node → many implementations:** algorithm choice, state storage strategy, or read pattern may vary by config and statistics.

Not every runtime performs all these transformations automatically. With `CompletableFuture`, developers usually specify dependencies and executors manually; features like broadcast joins or optimizer-chosen hash joins belong to specialized data-processing engines, **not Java futures automatically**.

## 5. From Logical Graph to Execution Plan

In systems with a planner/optimizer, preparing to execute typically involves these steps:

```mermaid
flowchart TD
    A["Business requirements / pipeline"] --> B["Logical graph"]
    B --> C["Analyze dependencies and schema"]
    C --> D["Valid rewrites / optimizations"]
    D --> E["Select execution strategy"]
    E --> F["Physical graph: tasks, stages, exchanges"]
    F --> G["Scheduler allocates resources and launches"]
    G --> H["Collect metrics / adapt if supported"]
```

**Step 1 – Define semantics.** What does each operator consume and emit? Are computations stateful or side-effecting? Which join type applies? For streaming, how are lateness and event order defined?

**Step 2 – Analyze dependencies.** Identify branches that can run concurrently, join points requiring complete inputs, and longest dependency chains. Data constraints dictate valid orderings.

**Step 3 – Optimize safely.** Fuse consecutive transforms, push filters earlier, project fewer columns, or pick suitable join algorithms. Every rewrite must **preserve the semantics** defined in the contract.

**Step 4 – Choose physical plan.** Determine partition counts, parallelism, hash/broadcast/shuffle strategies, state placement, and stage boundaries.

**Step 5 – Execute.** The scheduler queues eligible tasks; executors/workers run them, emit outputs, and update dependent tasks' readiness.

**Step 6 – Observe and adapt.** Runtimes supporting adaptive execution can adjust partitions or strategies mid-flight; others require pre-run configuration. Do not assume every framework supports adaptive optimization.

When a system lacks a general optimizer, developers still make the equivalent choices manually by structuring pipelines, selecting executors, partitioning data, and bounding task counts.

## 6. Partition, Shuffle, and Broadcast: Three Key Physical Decisions

### 6.1 Partition: splitting work by data

Processing 1 million records can be split into 4 partitions, with each task handling one slice. Actual parallelism remains bounded by CPU, I/O, partition count, and resources.

When grouping by `customerId`, records with the same key typically must reach a processing unit with access to the same state. A common approach is:

```text
partition(customerId) = hash(customerId) mod num_partitions
```

This is an illustrative example; the hash function, partition assignment, and null-key handling are system decisions. Changing the partition count moves many keys to different partitions, incurring data and state redistribution costs.

### 6.2 Shuffle/exchange: redistribution cost

A `join` or `groupBy` may require routing data from source workers to target workers by key. **Shuffle** can add:

- Serialization/deserialization cost.
- Buffering in memory or spilling to intermediate disk.
- Network transfer.
- Synchronization across tasks or stages.

Shuffle is useful when colocating matching keys for joins/aggregations; however, if two sources are already **co-partitioned** on the same key with compatible partitioning schemes, part of that redistribution cost can be avoided.

### 6.3 Broadcast: trading network cost for local joins

If the `customers` table is tiny compared to `orders`, an alternative physical plan **broadcasts** `customers` to every task processing `orders`. Each task keeps a local copy of the small table and performs a local join:

```mermaid
flowchart LR
    C["Small Customers"] --> B["Broadcast to workers"]
    O["Partitioned Orders"] --> J["Local join on each partition"]
    B --> J
    J --> R["Invoices"]
```

This pays off only when the broadcast table is small enough, memory allows, updates are managed properly, and join semantics match. If `customers` grows large, broadcasting copies strains network and memory. The logical join **does not change**, yet physical topology and cost shift dramatically.

## 7. Operator Fusion/Chaining and Stage Boundaries

If `Normalize → Filter → ComputeSimpleField` require no inter-worker data exchange, the runtime can run them sequentially inside the same task:

```text
Logical:   [Normalize] --> [Filter] --> [ComputeField]

Physical:  [Task 0: Normalize -> Filter -> ComputeField]
           [Task 1: Normalize -> Filter -> ComputeField]
           [Task 2: Normalize -> Filter -> ComputeField]
           [Task 3: Normalize -> Filter -> ComputeField]
```

Fusion/chaining usually reduces scheduling overhead, intermediate object allocation, and data transfer. On the flip side, it can reduce independent scaling of individual operators, make isolating a slow step harder, and hold resources longer per task. Moreover, fusion must never violate ordering boundaries, synchronization points, or failure semantics.

Conversely, an **exchange/shuffle boundary** can split a pipeline into stages. Upstream stages must supply data per framework mechanics for downstream stages to process; not every engine requires an *entire* prior stage to finish before starting the next. In streaming, stages run concurrently and continuously exchange items over controlled channels.

## 8. Scheduling Viewed from Both Graph Levels

In the logical graph, the `orders` and `customers` branches are independent; `join` depends on both. In the physical graph, however, a single join task may only need data **belonging to its own partition** instead of waiting for every other task in the system.

Example with 4 partitions:

```text
Orders p0 --\         /--> Join p0
Customers p0 --[exchange]
Orders p1 --\         /--> Join p1
Customers p1 --[exchange]
...                   ...
Orders p3 --\         /--> Join p3
Customers p3 --[exchange]
```

The arrows above illustrate routing matching keys to the same partition after exchange; one source partition can send data to **multiple** join partitions, so do not read each `p0` pair as a one-to-one link.

A physical-graph scheduler typically tracks:

1. **Data readiness:** have the required data or signals arrived for the task?
2. **Resource readiness:** are workers, slots, CPU, memory, connections, or quotas available?
3. **Dependency and placement:** does the task need data locality, specific state, or a checkpoint version?
4. **Fairness/priority:** are multiple pipelines competing for resources?
5. **Failure:** if a task fails, which slice re-runs, on which worker, and from what state?

A task with sufficient data waiting for a slot is **ready but not yet running**. Feeding more input data will not speed up execution if the executor is already saturated.

### Critical path, throughput, and latency

In a finite DAG, the **critical path** is the dependency chain with the longest cumulative duration under the chosen plan. It is the lower bound on ideal completion time, even with unlimited workers. On the physical graph, real latency also includes queuing, network exchange, serialization, and retries.

For streaming pipelines, looking only at one DAG's completion time is insufficient. You must examine **throughput**, per-event latency, queue sizes, worker utilization, backlogged partitions, and the balance between source and sink rates.

## 9. Backpressure and Buffers Live in the Physical Graph

The logical graph shows `Source → Transform → Sink`. Yet if the source emits **1,200 items/second** and the sink handles only **900 items/second**, the system accumulates an average of **300 items/second** while rates remain constant. After 60 seconds, the backlog grows by roughly **18,000 items** if unbounded and unthrottled.

The problem manifests in **physical channels**: inter-task queues, network buffers, memory holding unconsumed results, and open I/O requests. Thus, define whether each data edge uses **push**, **pull**, or **demand-driven** transfer, and how upstream reacts when downstream slows down.

Practical mechanisms include:

| Mechanism | Application | Trade-offs to Account For |
| --- | --- | --- |
| Bounded queues | Prevent holding unbounded pending items | Must specify wait, reject, or external spill when full |
| Demand-based backpressure | Slow upstream when downstream is unready | External sources might not support slowing down |
| In-flight task limits | Prevent opening too many concurrent requests | May limit throughput if set too low |
| More partitions/workers | Increase capacity of parallel stages | Limited by key skew, I/O, and hardware resources |
| Controlled batching/buffering | Amortize per-item processing cost | Increases latency and memory demand |

In **Reactive Streams**, a `Subscriber` advertises demand via `Subscription.request(n)`, and a compliant `Publisher` limits `onNext` emissions to unfulfilled demand. This is an execution-level flow-coordination mechanism; **Reactive Streams itself does not choose worker counts or automatically partition data**.

In Java, `CompletableFuture` can express an asynchronous dependency network, yet **provides no Reactive Streams-style backpressure for continuous data sources**. Spawning unbounded futures can still flood the scheduler and exhaust memory.

## 10. Java `CompletableFuture`: One Logical Graph, Multiple Execution Options

The following example uses Java 17+. We fetch an order and customer info independently, then calculate the invoice and output the result.

**Logical relationships:**

```mermaid
flowchart LR
    A["Load order"] --> J["Join and calculate price"]
    B["Load customer"] --> J
    J --> W["Output invoice"]
```

**Physical execution choice:** place the two fetch tasks on `ioPool` and the calculation on `cpuPool`. This example shows only **assigning task types to executors**, not optimizers, shuffles, or distributed execution.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class LogicalPhysicalGraphDemo {
    record Order(String id, String customerId, long subtotal) {}
    record Customer(String id, int discountPercent) {}
    record Invoice(String orderId, long total) {}

    static Order loadOrder() {
        return new Order("ORD-001", "CUS-42", 100_000);
    }

    static Customer loadCustomer() {
        return new Customer("CUS-42", 10);
    }

    static Invoice calculate(Order order, Customer customer) {
        if (!order.customerId().equals(customer.id())) {
            throw new IllegalArgumentException("Mismatched customerId");
        }
        long total = order.subtotal() * (100 - customer.discountPercent()) / 100;
        return new Invoice(order.id(), total);
    }

    public static void main(String[] args) {
        ExecutorService ioPool = Executors.newFixedThreadPool(4);
        ExecutorService cpuPool = Executors.newFixedThreadPool(2);

        try {
            CompletableFuture<Order> orders =
                    CompletableFuture.supplyAsync(
                            LogicalPhysicalGraphDemo::loadOrder, ioPool);

            CompletableFuture<Customer> customers =
                    CompletableFuture.supplyAsync(
                            LogicalPhysicalGraphDemo::loadCustomer, ioPool);

            CompletableFuture<Invoice> invoice =
                    orders.thenCombineAsync(customers,
                            LogicalPhysicalGraphDemo::calculate, cpuPool);

            CompletableFuture<Void> output = invoice.thenAcceptAsync(
                    System.out::println, ioPool);

            output.join();
        } finally {
            ioPool.shutdown();
            cpuPool.shutdown();
        }
    }
}
```

Output when run:

```text
Invoice[orderId=ORD-001, total=90000]
```

Save as `LogicalPhysicalGraphDemo.java`, compile and run with `javac LogicalPhysicalGraphDemo.java` then `java LogicalPhysicalGraphDemo` on JDK 17 or later.

Distinguish:

- **Logical dependency:** `calculate` requires both `orders` and `customers` to complete successfully before running.
- **Physical assignment:** `supplyAsync(..., ioPool)` picks the pool for data retrieval; `thenCombineAsync(..., cpuPool)` picks the pool for calculation; `thenAcceptAsync(..., ioPool)` picks the pool for output.
- **Parallelism potential:** the two source futures can run concurrently because they share no dependency; actual concurrency depends on worker count and load.
- **Ordering guarantee:** `thenCombineAsync` runs the combining function only once both futures succeed; completion timing of each branch can vary across runs.
- **Example limitation:** `loadOrder` and `loadCustomer` are simulated functions here. In real applications, blocking I/O must be bounded by connection/thread limits, timeouts, and cancellation.

Moving `calculate` to `ioPool` or using a shared executor keeps the **logical dependency graph identical** while changing the physical execution path. Conversely, if `customer` can only be looked up from the `customerId` returned after reading the order, the logical relationship itself must change to **`LoadOrder → LoadCustomer → Calculate`**; that is not merely a pool change.

## 11. Preserving Semantics During Physical Optimization

Two physical plans are equivalent only when both satisfy the specified **logical contract**. An invalid optimization can yield wrong results even if the system runs faster.

### Places where results easily change

**Operator ordering:** pushing a `Filter` before a `Join` is often a worthwhile optimization, yet you must check filter predicates, join types (inner/outer), nulls, and references to columns on the other side. Never push arbitrary filters across arbitrary joins automatically.

**Stateful computation:** e.g., `runningTotal` must update in the required order. Splitting a sequence across partitions without a proper state-merging mechanism produces wrong answers.

**Non-commutativity:** `A - B` is not equal to `B - A`. Similarly, merge order or picking the first element can change outputs under parallel execution.

**Side effects:** sending emails, charging payments, or writing files may re-execute when a worker fails. Retries do not guarantee once-only execution; use idempotency keys, transactions, or deduplication if the business requires it.

**Time in streaming:** windows, watermarks, late-event handling, and per-key ordering are often part of semantics. Re-partitioning or out-of-order execution can alter output timing or values without compensation mechanisms.

**Arithmetic:** summing floating-point numbers across partitions changes addition order and can introduce rounding differences. Financial applications must specify exact numeric types and reconciliation rules.

Thus, valid optimizations depend not just on topology: **schemas, side effects, state, ordering, and failure semantics** all dictate which rewrites are legal.

## 12. Physical Cost: Choose Plans Using Data, Not Just Node Counts

Suppose there are **10 million orders** and **10,000 customers**. We have at least two choices:

| Plan | How It Executes | When Worth Considering |
| --- | --- | --- |
| Hash shuffle join | Both sides are partitioned by `customerId` and joined on matching workers | Both datasets are large or both sides need distribution |
| Broadcast hash join | Send the small `customers` table to every worker processing `orders` | `customers` is small enough to fit in memory and broadcast |

The logical graph has the exact same number of nodes, yet a broadcast plan avoids shuffling `orders` at the cost of replicating `customers` to multiple workers. Plan selection depends on **actual post-filter sizes**, worker counts, key distribution, and memory—not raw node counts.

Key **physical costs** to estimate or measure:

- **CPU:** parsing, arithmetic, hashing, comparisons, serialization.
- **Memory:** buffered records, hash tables, state size, concurrent tasks.
- **Network:** shuffled bytes, broadcasts, latency, connection counts.
- **Disk/storage:** source reads/writes, spills when RAM is tight, checkpoints.
- **Scheduling overhead:** task creation, queue wait time, context switching.
- **Skew:** hot keys sending far more records to one partition, making it lag behind the rest.

For example, raising parallelism from 4 to 16 can accelerate independent CPU work, yet also increase broadcast traffic, coordination overhead, and memory pressure. If **90% of orders belong to one `customerId`**, hash partitioning on `customerId` funnels most orders into a single partition while other workers sit idle. That is **data skew**: a physical-plan bottleneck even when the logical graph is sound.

## 13. Observability and Debugging: Is the Bug Logical or Physical?

When a pipeline produces **wrong results**, inspect dependencies, filter/join conditions, join keys, schemas, state, and ordering. When a pipeline produces **right results slowly**, inspect the physical plan, queues, shuffles, parallelism, placement, and resource bounds.

| Symptom | Which Level to Suspect? | How to Verify |
| --- | --- | --- |
| Invoices have wrong amounts | Logic or semantics-breaking optimization | Compare input data, per-operator outputs, join predicates |
| Join drops records | Join logic, data quality, or partitioning/state | Inspect join type, keys, partitions, and missing records |
| One task hits extreme lag | Physical: skew, I/O, placement | Inspect record counts and durations per partition |
| Long waits at shuffle boundaries | Physical: network, spill, workers | Measure shuffle bytes, wait time, disk spills |
| Queues grow continuously | Physical: rate mismatch | Measure input/output rates, queue depth, backpressure |
| Low CPU yet slow pipeline | Physical or upstream input dependency | Inspect wait time, network latency, blocking I/O |
| Duplicate invoices appear after retries | Failure semantics and side effects | Check idempotency, checkpoints, and sink writes |

Good observability links **logical operator IDs** to **physical task IDs, partitions, attempts, workers, and execution timestamps**. Without that mapping, it is hard to answer: "Is this business join slow because of the algorithm, partitioned data skew, or the network?"

Useful example metrics: `records_in`, `records_out`, `task_queue_wait_ms`, `task_run_ms`, `shuffle_bytes`, `spill_bytes`, `buffer_occupancy`, `retry_count`, and `backpressure_time_ms`. Exact names depend on the framework.

## 14. Design Checklist and Case Exercise

When reading or designing a dataflow pipeline, ask in order:

1. **Logic:** what are the exact inputs, outputs, operator types, and dependencies?
2. **Semantics:** batch or stream? Are there ordering, state, time-windowed joins, side effects, or deduplication requirements?
3. **Parallelism:** which operations can be partitioned without changing results?
4. **Data exchange:** do we need shuffle, broadcast, or can we exploit co-partitioning?
5. **Cost:** where is the critical path or bottleneck? Is there data skew?
6. **Resources:** what CPU, memory, I/O, and connection counts does each task need?
7. **Data flow:** when downstream is slow, how are bounded queues and backpressure enforced?
8. **Operations:** how do logical operators map to physical tasks for monitoring, retries, scaling, and recovery?

### Case exercise

**Context:** pipeline `Events → Parse → Filter → GroupBy(userId) → Count → Dashboard` receives 100,000 events/minute across 8 workers. In practice, one user generates 40% of all events.

**Question 1.** Which parts are logical and which are physical?

*Hint:* `GroupBy(userId)` and the counting definition are logical; choosing hash partitioning, task counts, and which workers hold state are physical.

**Question 2.** Why might adding more workers fail to reduce latency?

*Hint:* Under hash partitioning by `userId`, all events for the same user land on one partition. The worker holding that hot key becomes the bottleneck; you must revisit the physical plan and the semantic rules of counting.

**Question 3.** Can the hot key be split into multiple parts and summed afterward?

*Hint:* For **counting over a defined time window**, you can pre-aggregate locally and sum partials if windows align and duplicate/failure/emission semantics are preserved. For ordered state updates or side effects, you cannot apply that blindly.

**Question 4.** If Dashboard consumes only 1,000 records/second while Count can emit faster, what must be checked?

*Hint:* Emission and consumption rates, physical channels, buffers, and backpressure—not just logical dependencies.

## 15. Knowledge Summary

The logical graph and physical execution graph are **two views of the same dataflow processing system**. The logical graph defines transformations, outputs, and dependencies; the physical graph decomposes transformations into tasks, partitions data, fuses or splits operators, specifies data-exchange paths, and assigns execution resources.

The key mindset is **get the logic right first, then choose a physical plan suited to data and resources**. Evaluating a system requires looking at both sides simultaneously: verifying correctness against the logical contract, and measuring latency, throughput, load, communication cost, backpressure, and recovery at the physical level.
