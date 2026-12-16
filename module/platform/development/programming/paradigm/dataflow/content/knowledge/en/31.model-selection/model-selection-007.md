# Choosing a Local Executor or a Distributed Platform

## 1. Objective and the Decision Question

When building a dataflow application, you must choose where to schedule and execute the graph's nodes. Two common directions are:

- **Local executor:** tasks are scheduled within a single process/JVM, typically using executors, thread pools, `CompletableFuture`, or Reactive Streams.
- **Distributed dataflow platform:** the graph is split into tasks/partitions running across multiple processes or hosts, with a coordinating runtime, network data transfer, and typically state management, checkpointing, or recovery.

A local executor can still run concurrently across multiple threads and utilize multiple cores. “Local” refers to the scope of coordination and execution within a process, not sequential or single-threaded execution. A distributed platform expands execution scope across multiple processes/hosts; in return, the system must handle serialization, networking, partitioning, coordination, deployment, and cluster operations.

The goal of this lesson is to select a model suited to workload, latency, throughput, state, failure semantics, recoverability, cost, and operational capacity. No single choice fits every system; choices must be verified via benchmarks and failure tests.

```mermaid
flowchart TD
    A["Workload and requirements"] --> B{"Fits one process<br/>and one failure domain?"}
    B -->|Yes| C{"Need durable distributed state,<br/>replay or multi-host recovery?"}
    B -->|No| D["Evaluate distributed platform"]
    C -->|No| E["Local executor"]
    C -->|Yes| F["Hybrid or distributed runtime"]
    D --> G{"Network, partitioning,<br/>and operations budget available?"}
    G -->|Yes| H["Distributed platform"]
    G -->|No| I["Reduce scope, partition workload,<br/>or add durable queue first"]
    E --> J["Benchmark and failure test"]
    F --> J
    H --> J
    I --> J
```

## 2. Context in the DATAFLOW_PROGRAMMING Module

The **DATAFLOW_PROGRAMMING** module helps you understand the dataflow programming paradigm, where tasks execute according to data flow and dependencies represented as graphs. You learn pipeline design, stream merging, scheduling, backpressure, distributed processing, and implementations with `CompletableFuture` or Reactive Streams.

This lesson belongs to the **Model Selection** chapter. It ties together graph execution, scheduling, state, failure/recovery, and distributed execution into an architectural decision framework.

After this lesson, you will be able to:

- Distinguish a local executor from a distributed dataflow runtime.
- Identify constraints regarding processes, hosts, failure domains, and networks.
- Compare latency, throughput, scaling, state, recovery, and operational complexity.
- Choose a model based on SLOs, RPO/RTO, ordering, and delivery semantics.
- Assess hidden costs of network shuffles, serialization, coordination, and state movement.
- Design a local executor with bounded concurrency and backpressure.
- Recognize when to transition from local to distributed or hybrid execution.
- Plan benchmarks, rollouts, migrations, and rollbacks.

## 3. Definitions and Scope

### 3.1. Local Executor

A local executor accepts tasks from the graph and runs them within one process. One JVM can have separate executors for CPU-bound work, blocking I/O, or scheduling. Tasks typically exchange results via object references, futures, queues, or internal streams.

Common characteristics:

- No need to serialize objects when passing between tasks in the same process.
- Scheduling and handoff can have low overhead.
- Shared memory enables fast state access, but requires concurrency control.
- Process crashes typically lose in-memory-only state.
- Horizontal scaling requires adding partitioning, routing, and cross-process coordination.

### 3.2. Distributed Dataflow Platform

A distributed platform coordinates tasks across multiple processes or hosts. The runtime typically provides capabilities such as graph deployment, partitioning, network transport, task scheduling, checkpointing, state backends, retries/restarts, and metrics. Support varies by platform; verify specific contracts instead of assuming all features exist.

Common characteristics:

- Can scale by adding workers or partitions if the workload is partitionable.
- Networking, serialization, and remote coordination become real costs.
- A single worker failure does not necessarily halt the entire job if the runtime supports recovery.
- State must be partitioned, persisted, or reconstructed via runtime mechanisms.
- Higher operational complexity: clusters, quotas, deployments, version compatibility, and observability.

### 3.3. Hybrid Architecture

Hybrid combines local execution with distributed infrastructure. For example: a broker durably stores data; each consumer process uses a local executor to run CPU/I/O steps in parallel; sinks use idempotency to tolerate replay. Another option is a distributed runtime running a large graph where each worker still maintains local thread pools for operators.

Hybrid can keep latency low locally while using durable sources and partitioning to scale. It also introduces boundaries that must be managed: local queues, broker lag, retries, ordering, and consistency.

## 4. Start from Workload and SLOs

Do not choose a platform before describing the workload. Document:

| Attribute | Questions to Answer |
|---|---|
| Arrival rate | What are the average, peak, and burst events/s? |
| Payload | Average, p95, and max sizes? |
| Compute | CPU-bound, I/O-bound, or mixed? |
| Parallelism | How many independent keys/partitions exist? |
| State | Stateless, keyed state, or window/timer state? |
| Ordering | Global, per-key, or no ordering required? |
| Latency | Target end-to-end p95/p99? |
| Durability | How much data loss is acceptable? |
| Recovery | RPO/RTO and replay window? |
| Availability | Must processing continue if a host/zone fails? |
| Growth | Expected load growth per month/quarter? |
| Operations | Who deploys, monitors, and handles incidents? |

### 4.1. Workload Classification

- **Short request/response:** a request spawns a few tasks and needs fast response; a local executor usually fits if one process meets capacity.
- **Background jobs:** tasks can run in batches and retry from durable queues; local workers or hybrid are usually good starting points.
- **Continuous event streams:** continuous, stateful, partitioned data requiring replay; distributed runtimes merit consideration when requirements exceed one process.
- **Large-scale batch:** large datasets with scan/shuffle/aggregate; distributed engines fit if data and computations are partitionable.
- **Low-latency in-memory graphs:** small graphs with data co-located in one process; local executors avoid network overhead.

### 4.2. SLOs Are Binding Constraints

Examples:

- p99 completion latency under 300 ms;
- sustained throughput of 5,000 events/s;
- zero loss of acknowledged events;
- RPO near 0 per chosen contract;
- RTO under 5 minutes;
- continued availability when a worker/host fails.

These goals can conflict. A local executor may deliver low latency, yet cannot inherently survive host loss. A distributed runtime can improve recovery and scale, yet adds network hops, coordination, and latency. SLOs must be evaluated together rather than optimizing a single metric in isolation.

## 5. Execution Boundaries and Failure Domains

This is one of the highest-weighted criteria.

### 5.1. Local Process

If all tasks reside in a single process:

- a process crash can wipe out in-memory queues and state;
- JVM failures or memory exhaustion affect the entire graph;
- rolling restarts require draining or replaying from durable sources;
- shared heap and GC can impact all operators simultaneously.

Risks can be mitigated with durable sources, out-of-process checkpoints, idempotent sinks, and restart policies, but those mechanisms must be built or integrated separately.

### 5.2. Multiple Processes/Hosts

A distributed runtime can isolate tasks per worker and recover failed tasks/partitions. However:

- network partitions can isolate workers from the coordinator;
- host loss can lose unpersisted local state;
- the coordinator/control plane can still be a single failure domain;
- recovery may require restoring state and replaying data;
- zone/region failures require dedicated design, not merely running multiple workers.

### 5.3. Asking the Right Questions

Do not merely ask “how many workers?”. Ask:

- If one process is lost, which events are affected?
- If a host or zone is lost, does the graph continue?
- Where does state reside and can it be restored on another worker?
- Can the source replay from offsets/checkpoints?
- Is the sink idempotent or transactional?
- Who coordinates recovery and what retry limits apply?

## 6. Latency and Communication Cost

### 6.1. Local Handoff

Within the same process, tasks can pass object references or place items into in-memory queues. Overhead is primarily scheduling, synchronization, allocation, and context switching.

### 6.2. Remote Handoff

When tasks cross the network, the system may need to:

1. Serialize the record or batch.
2. Copy data into network buffers.
3. Send over the network and wait for the receiver.
4. Deserialize at the target worker.
5. Enqueue into downstream tasks/channels.
6. Handle retries/timeouts if transport fails.

For large payloads or many tiny messages, this cost can be substantial. Batching lowers per-message overhead, but adds latency waiting for batches to fill.

### 6.3. End-to-End Latency

Roughly decomposed as:

\[
T_{e2e}=T_{queue}+T_{compute}+T_{network}+T_{state}+T_{sink}
\]

This is a conceptual model; some phases can overlap. Measure with traces/histograms rather than summing individual percentiles.

### 6.4. When Local Is No Longer Fast

A local executor can slow down due to shared locks, GC pauses, executor queues, blocking I/O, or contention. Distributed execution is not automatically faster; if workloads are small and communication dominates, remote scheduling can increase latency.

## 7. Throughput, Scaling, and Partitionability

### 7.1. Scale-Up

A local executor can leverage additional cores, memory, and I/O bandwidth on the same host. Scale-up is simpler if the workload fits, though bounded by hardware limits and a single failure domain.

### 7.2. Scale-Out

A distributed platform can add workers, but only helps if the graph can be partitioned and work distributed evenly. A hot key or global aggregation can turn a single partition into a bottleneck.

### 7.3. Amdahl's Law

If the parallelizable fraction of work is P and the serial fraction is 1-P, ideal speedup with N workers is:

\[
Speedup(N)=\frac{1}{(1-P)+\frac{P}{N}}
\]

When P = 0.9 and N = 8:

\[
Speedup(8)=\frac{1}{0.1+\frac{0.9}{8}}\approx4.71
\]

This is an idealized bound before accounting for networking, serialization, skew, coordination, and resource contention.

### 7.4. Partitionability

A workload suits scale-out when:

- clear partition keys or ranges exist;
- most computations are independent per partition;
- state can be partitioned and restored;
- cross-partition shuffles have acceptable cost;
- ordering requirements are scoped per key/partition.

If every event must synchronously update a single global counter or perform a global join, distributed execution can bottleneck on coordination.

## 8. State and Data Locality

### 8.1. Local State

In-memory state in a local process offers fast access and simple code. However, process restarts lose state unless persisted; snapshots must be written to durable storage if recovery is required.

### 8.2. Distributed Keyed State

Distributed runtimes typically partition state by key/partition. When parallelism changes, state may need redistribution or restoration from checkpoints/savepoints. Serializers and key definitions become operational contracts.

### 8.3. Data Locality

If data already resides on the same host, local execution avoids data movement. Distributed platforms can exploit locality if the scheduler knows data placement; otherwise, remote shuffles increase costs.

### 8.4. State Size and Access Patterns

Evaluate:

- state bytes/partition;
- read/write rates;
- key cardinality and hot keys;
- TTL/window/timer counts;
- snapshot duration/size;
- restore throughput;
- state migration when changing parallelism.

Do not pick distributed merely because state is large; first determine whether state is partitionable, which backend fits, and remote access costs.

## 9. Failure, Retry, and Recovery

| Capability | Local Executor | Distributed Platform |
|---|---|---|
| Task exception | Future/stage fails exceptionally; app decides retry | Runtime can restart tasks per policy |
| Process crash | Entire process stops | Other workers can continue if supported by runtime |
| In-memory state | Lost on process death | Can be restored if checkpoints/state backend suffice |
| Replay | Needs durable source/queue or separate log | Often integrates source offsets/partition recovery, connector-dependent |
| Retry | Usually application-controlled | Runtime and application coordinate |
| Sink consistency | App must design idempotency/transactions | Still requires appropriate sink protocols |
| Network partition | Rarely relevant in one process | A failure mode that must be handled |

### 9.1. Exactly-Once Is Not a Checkbox

Checkpoints do not automatically guarantee end-to-end exactly-once. Examine:

- whether source positions are snapshotted consistently with operator state;
- which records replay can re-emit;
- whether operators perform external side effects;
- whether the sink supports transactions or idempotency;
- whether retries can repeat side effects;
- whether external APIs support idempotency keys.

Both local and distributed can implement at-most-once, at-least-once, or stronger protocols depending on design. Never choose distributed merely to get "exactly-once".

### 9.2. RPO and RTO

- **RPO:** maximum data or processing time acceptable to lose under the recovery contract.
- **RTO:** target duration to restore the service.

A local executor with a durable source and checkpoints can meet certain RPO/RTO targets; a distributed runtime reduces custom plumbing yet still requires restore tests. Measure actual recovery times rather than inferring from marketing claims.

## 10. Backpressure and Admission Control

Both local executors and distributed runtimes must bound pending work.

### 10.1. Local

- bounded thread pool queues;
- semaphores limiting in-flight work;
- source pause or rejection when queues fill;
- separating CPU pools from blocking I/O pools;
- timeout and cancellation policies;
- metrics for queue depth/age and rejections.

### 10.2. Distributed

- upstream/downstream flow control;
- partition-level queues and network buffers;
- source demand/pausing;
- spilling or durable backlogs;
- task parallelism and operator capacity;
- bounded autoscaling with stabilization windows.

### 10.3. Backpressure Is Not Autoscaling

Backpressure protects downstream by throttling rates or keeping backlogs at controlled boundaries. Autoscaling adds capacity, but takes time to warm up and may not solve hot keys, global locks, or downstream dependency quotas. The two mechanisms complement each other.

## 11. Operational Complexity and Team Capability

Local executors are usually easier to run and debug:

- a single process or service;
- fewer control-plane components;
- simpler deployment and rollback;
- direct JVM profiling;
- fewer network boundaries.

However, the application must handle bounded queues, admission control, state persistence/recovery, replay/deduplication/retries, partition coordination if scaling across processes, graceful shutdown, and deployment overlaps.

Distributed platforms reduce some coordination code, yet require operating clusters/control planes, worker lifecycles, resource quotas, scheduling/capacity, checkpoint storage, networking/shuffles, upgrade compatibility, dashboards, alerts, incident response, cost allocation, and security boundaries.

If the team lacks on-call capacity for clusters, operational cost can outweigh scale-out gains. If the organization already has a platform team and standard runtime, marginal operational costs of distributed execution can be lower than rebuilding those mechanisms per app.

## 12. Security, Compliance, and Data Residency

Local execution can keep data inside a single process/host boundary, yet must still protect memory dumps, logs, credentials, and host access.

Distributed execution widens the trust boundary:

- data traverses the network;
- workers and control plane require identity/authentication;
- encryption in transit and at rest;
- access permissions to checkpoint/object storage;
- multi-tenant isolation and resource quotas;
- data residency when workers span zones/regions;
- audit logs for deployments, replays, and state access.

Choose models per verified policies. Distributed is not inherently insecure, nor is local inherently secure; both require threat modeling and access control.

## 13. Cost and Total Cost of Ownership

Do not compare only VM/worker prices. TCO includes:

| Component | Local Executor | Distributed Platform |
|---|---|---|
| Compute | One or more service instances | Worker fleet and control plane |
| Memory | Heap, off-heap, local caches | Worker memory and state backends |
| Network | Mostly external dependencies | Additional shuffle/remote transport |
| Storage | Durable source/checkpoints if needed | Checkpoint/state storage and metadata |
| Engineering | Building retries, recovery, partitioning | Integrating and operating the runtime |
| On-call | Application/service incidents | Application + platform/cluster incidents |
| Scaling | Instance scaling or custom partitioning | Worker/partition scaling, quotas |
| Migration | Often simpler initially | State/schema/job compatibility |

### 13.1. Modeling by Workload

Estimate:

\[
TCO=Compute+Storage+Network+Platform+Engineering+Operations
\]

Include development time, on-call, and incident effort in the model. A solution with cheaper infrastructure that demands heavy operational labor can cost more over its lifecycle.

### 13.2. Avoid Overprovisioning and Underprovisioning

Local scale-up can yield a large host with headroom yet remain a single failure domain. A distributed cluster can be overprovisioned for small workloads or few partitions. Use load profiles and capacity tests to determine operating points.

## 14. Comprehensive Comparison Matrix

| Criterion | Local Executor | Distributed Platform |
|---|---|---|
| Execution scope | Single process | Multiple processes/hosts |
| Parallelism | Multi-thread / multi-core | Multi-process / multi-host |
| Handoff | In-memory | Networking/serialization usually needed |
| Baseline latency | Usually lower | Usually adds remote overhead |
| Scale-up | Yes | Possible, depending on workers |
| Scale-out | Requires app/platform additions | Core capability, with conditions |
| Shared state | Easy to access, needs synchronization | Needs partition/remote state protocols |
| Fault isolation | Process boundary | Worker/task boundary, runtime-dependent |
| Recovery | App designs/integrates | Runtime typically supports parts of it |
| Backpressure | App queues/admission control | Flow control + queues/partitions |
| Operations | Simpler initially | More complex cluster/runtime operations |
| Best fit | Small/medium graphs, single failure domain | Partitionable, stateful workloads needing multi-host scale/recovery |

These are general trends. Actual outcomes depend on implementation, hardware, runtime, connectors, and workloads.

## 15. Conditional Decision Framework

### 15.1. Choose a Local Executor When

- the graph runs within one service/process and needs no cross-host task placement;
- the workload fits CPU, memory, and I/O of a single instance with headroom;
- latency is highly sensitive to network hops;
- state is small or can be persisted/rebuilt by application mechanisms;
- failure/recovery requirements are met via durable sources, suitable checkpoints, and idempotent sinks;
- the team wants minimal operational complexity and can manage in-app concurrency.

### 15.2. Choose a Distributed Platform When

- throughput or state exceeds one process even after optimization;
- the workload is partitionable and scales out effectively;
- execution must continue when a worker/host fails;
- centralized checkpoints, replay, state redistribution, or scheduling are required;
- the graph involves large shuffles/aggregations and the runtime supports those patterns;
- the team has platform/on-call capacity and cluster budget.

### 15.3. Choose Hybrid When

- durable ingress/replay is needed while each worker processes locally;
- part of the graph needs distributed state while other parts are CPU-local computations;
- you want separate failure/scaling boundaries for ingestion, processing, and serving;
- you want an incremental migration path from local to distributed.

### 15.4. Insufficient Data to Decide

If peak rate, p99, state size, partition skew, recovery targets, or operational costs are unknown, do not decide by intuition. Add instrumentation, load tests, and failure drills before committing to an architecture.

### 15.5. Three Reference Scenarios

| Scenario | Initial Candidate | Conditions to Verify |
|---|---|---|
| API aggregating two services, short graph, stateless | Local executor | Peak concurrency, timeouts, queue bounds, process failure, and p99 |
| Continuous stream, large keyed state, replay on worker loss | Distributed platform | Partitionability, checkpoint/restore, hot keys, source/sink semantics, and on-call |
| Durable broker, multiple consumer processes, few local steps per event | Hybrid | Offset commits, partition assignment, local in-flight bounds, idempotent sinks, and state recovery |

These are starting points for investigation, not fixed conclusions. For example, an API may need distributed execution if running active-active across zones; a large stream may still fail to scale out if every event contends on global state.

## 16. Practical Decision Tree

1. **Is multi-host availability or recovery required?** If yes, evaluate distributed/hybrid and define checkpoint/replay semantics.
2. **Is the workload partitionable?** If not, scale-out may not help; resolve global bottlenecks first.
3. **Can one process handle peak load with headroom?** If yes, local may be simpler and faster.
4. **Can state be persisted/rebuilt and restored within RTO?** If not, add state/recovery design before choosing a runtime.
5. **Does network/serialization overhead fit within the latency budget?** Benchmark data movement.
6. **Can the team operate the platform?** If not, consider managed platforms or hybrid; account for real operational costs.
7. **Is there measured evidence?** Run the same workload and compare SLOs, TCO, and failure behavior.

```mermaid
flowchart TD
    A["Start: define SLO and workload"] --> B{"Single process meets<br/>peak + headroom?"}
    B -->|Yes| C{"Single failure domain<br/>acceptable?"}
    B -->|No| D{"Workload partitionable?"}
    C -->|Yes| E["Local executor candidate"]
    C -->|No| D
    D -->|No| F["Fix serial/global bottleneck;<br/>consider redesign or vertical scale"]
    D -->|Yes| G{"Need built-in durable state,<br/>replay or worker recovery?"}
    G -->|Yes| H["Distributed platform candidate"]
    G -->|No| I["Hybrid: durable queue + local workers"]
    E --> J["Benchmark + failure drill + TCO"]
    H --> J
    I --> J
    F --> J
```

## 17. Weighted Decision Matrix

When multiple stakeholders are involved, use a scoring matrix to clarify trade-offs. Choose weights based on system requirements; 1–5 scores merely record assessments, not objective measurements.

| Criterion | Example Weight | Local Score | Distributed Score |
|---|---:|---:|---:|
| Latency | 5 | 5 | 3 |
| Multi-host recovery | 5 | 2 | 4 |
| Scale-out | 4 | 2 | 5 |
| State durability/redistribution | 4 | 2 | 4 |
| Operational simplicity | 3 | 5 | 2 |
| Network/data locality | 3 | 5 | 2 |
| Team platform maturity | 3 | 4 | 3 |
| TCO for projected workload | 4 | 4 | 3 |
| **Example Total Score** |  | **109** | **104** |

Weighted total score:

\[
Score=\sum_i Weight_i\times Rating_i
\]

Scores in the table merely illustrate a workload prioritizing latency and operational simplicity. For systems needing multi-host recovery and scale-out, weights/ratings shift. Never use total score to bypass mandatory constraints: if RPO/RTO fails, the option is disqualified regardless of a high total score.

### 17.1. How to Use the Matrix

1. Pick 5–10 criteria tied to real SLOs and risks.
2. Assign weights before scoring to avoid bias.
3. Document evidence for each score: benchmarks, failure tests, cost estimates, or current operations.
4. Flag hard constraints separately.
5. Run sensitivity checks: vary weights and see if the winner flips.
6. Mark `UNKNOWN` instead of guessing scores when data is missing.

## 18. Java 17: Bounded Local Executor

The example below models a local pipeline with two independent I/O branches, followed by combining results on a CPU executor. Two thread pools are separated so blocking I/O does not exhaust CPU workers. Both queues are bounded with explicit rejection.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

record Order(String orderId, String customerId, String sku) {}
record Customer(String id, String tier) {}
record Stock(String sku, int available) {}
record EnrichedOrder(Order order, Customer customer, Stock stock) {}

final class LocalOrderPipeline implements AutoCloseable {
    private final ExecutorService ioPool = new ThreadPoolExecutor(
            16, 16, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(256),
            new ThreadPoolExecutor.AbortPolicy());

    private final ExecutorService cpuPool = new ThreadPoolExecutor(
            4, 4, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(128),
            new ThreadPoolExecutor.AbortPolicy());

    CompletableFuture<EnrichedOrder> process(Order order) {
        CompletableFuture<Customer> customer =
                CompletableFuture.supplyAsync(
                        () -> loadCustomer(order.customerId()), ioPool);

        CompletableFuture<Stock> stock =
                CompletableFuture.supplyAsync(
                        () -> loadStock(order.sku()), ioPool);

        return customer.thenCombineAsync(
                stock,
                (c, s) -> new EnrichedOrder(order, c, s),
                cpuPool);
    }

    private Customer loadCustomer(String id) {
        // Replace with an I/O client with timeouts and connection limits.
        return new Customer(id, "STANDARD");
    }

    private Stock loadStock(String sku) {
        // Replace with an I/O client with timeouts and connection limits.
        return new Stock(sku, 12);
    }

    @Override
    public void close() {
        shutdown(ioPool);
        shutdown(cpuPool);
    }

    private static void shutdown(ExecutorService executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) {
        try (LocalOrderPipeline pipeline = new LocalOrderPipeline()) {
            Order order = new Order("ord-42", "cust-9", "sku-17");
            EnrichedOrder result = pipeline.process(order).join();
            System.out.println(result);
        } catch (CompletionException failure) {
            System.err.println("Order processing failed: "
                    + failure.getCause());
        }
    }
}
```

### 18.1. What the Example Demonstrates

- Inventory/customer lookups can run concurrently.
- `thenCombineAsync` combines only after both futures succeed.
- Blocking I/O and CPU work have separate pools.
- Queues have bounded capacity; when full, submissions are rejected.
- Shutdown allows draining time before interrupting remaining tasks.

### 18.2. What the Example Does Not Yet Solve

- No durable queue or checkpoints.
- Process crash loses in-flight tasks.
- No retries, timeouts, circuit breakers, or idempotent sinks.
- No pipeline-wide admission control; per-pool queue bounds do not replace capping total in-flight requests.
- Load functions are synchronous stubs; real clients need timeouts, connection pools, and proper cancellation.

In production, catch `RejectedExecutionException` at the admission boundary and signal overload appropriately; do not retry infinitely inside the same process. When using `CompletableFuture` with asynchronous clients, avoid tying up I/O threads blocking on responses.

## 19. Distributed Platform: Capabilities to Evaluate

Do not pick a platform merely by product name. Evaluate runtime and connector contracts.

### 19.1. Graph Scheduling

- Does it support DAGs, operator chaining, and configurable parallelism?
- How does the scheduler handle task placement and restarts?
- Can resources be bounded per job/operator?
- Are rolling updates and savepoint/state migrations supported?

### 19.2. Partitioning and Shuffle

- Where are partition keys/ranges defined?
- Are rebalancing, rescaling, and hot-key mitigation supported?
- Does shuffle support spilling, compression, or backpressure?
- At what level is ordering guaranteed?

### 19.3. State and Recovery

- Where does the state backend reside?
- How does checkpoint consistency cover source positions and operator state?
- Are incremental snapshots/restores supported?
- What is actual restore time at real state sizes?
- Is state compatible across runtime/serializer upgrades?

### 19.4. Delivery and Sinks

- Which replay/offset semantics do source connectors support?
- Do sinks integrate transactions or idempotency?
- Can retries and restarts create duplicate side effects?
- Within what scope do exactly-once claims apply?

### 19.5. Operations

- Who manages the control plane and workers?
- Are quotas, autoscaling, and resource isolation available?
- Are metrics/traces/logs sufficient per job/operator/partition?
- Have upgrades, rollbacks, and incident responses been rehearsed?

## 20. Hybrid Pattern and Boundaries

A hybrid architecture typically uses durable ingress to retain events, after which a local executor in each worker executes a group of tasks:

```mermaid
flowchart LR
    P["Producers"] --> B["Durable broker"]
    B --> C1["Consumer process A"]
    B --> C2["Consumer process B"]
    C1 --> L1["Local executor"]
    C2 --> L2["Local executor"]
    L1 --> S["Idempotent sink"]
    L2 --> S
```

Benefits:

- broker decouples producer speed from consumer speed;
- partitions can be distributed across multiple processes;
- local executors reduce overhead for internal tasks;
- replay can resume from stored offsets;
- sink idempotency protects against duplicate delivery.

Risks:

- consumer groups/partition assignments must be operated;
- local queues can fill even when the broker still has capacity;
- committing offsets at the wrong time can lose or duplicate events;
- scaling consumers beyond partition count adds no useful parallelism;
- local state needs checkpointing or rebuilding when consumers move hosts.

Hybrid does not eliminate distributed systems complexity; it places complexity at the broker/consumer boundary and requires clear contracts.

## 21. When Should You Migrate from Local to Distributed?

Do not migrate simply because the system “feels big”. Use measurable signals:

- CPU/memory/I/O of a single process approaches limits with no sensible scale-up left;
- queues/lag grow at peak despite operator tuning and bounded concurrency;
- multi-host failure recovery per RTO/RPO cannot be achieved with the current design;
- state size or replay time exceeds budget;
- the workload has enough independent partitions to scale out;
- deploying/releasing a single process creates too large a blast radius;
- multiple teams need to run independent jobs with quotas/isolation.

### 21.1. Do Not Migrate Yet If

- the bottleneck is a global lock or an unaddressed hot key;
- source/sink dependencies are already saturated;
- the workload is too small to offset network/cluster overhead;
- there is no durable data contract or idempotency;
- metrics are lacking to identify the true bottleneck;
- nobody is available to operate the cluster or managed service.

### 21.2. Optimize Locally First

Before migrating, inspect thread pool sizing and queue wait; blocking I/O on CPU pools; allocations/GC and object copying; lock contention; batching and serialization; source/sink throughput; application-level partitioning; and backpressure/admission control.

## 22. Controlled Migration Plan

1. **Instrument baseline:** measure offered/accepted/completed rates, p95/p99, queues, CPU, memory, state, and recovery.
2. **Isolate business operations:** clarify input/output contracts, pure computations, and side effects.
3. **Define partition keys:** ensure ordering/state semantics hold when distributed.
4. **Add durable boundaries:** source logs/queues, offsets, and replay policies.
5. **Idempotent sinks:** guard against retries and dual processing.
6. **Choose state strategy:** local state, remote state, checkpoints, and restoration.
7. **Run shadow/canary:** process mirrored or subset traffic, comparing outputs and latency.
8. **Test failures:** kill workers, interrupt networks, restore checkpoints, simulate sink outages.
9. **Cutover:** shift traffic per batch/partition with explicit rollback conditions.
10. **Decommission local path:** only after correctness, recovery, and operational ownership are confirmed.

### 22.1. Dual-Run and Consistency

When running local and distributed side by side, avoid letting both emit uncontrolled side effects. Use shadow outputs, separate sinks, or well-designed idempotency/deduplication keys. Compare outputs by event ID and version, not just throughput.

### 22.2. Rollback

Rollback must know which source offsets were committed; which state/checkpoints are compatible with the older version; which events hit the sink; whether replay can run without duplicates; and whether partition-key changes are reversible.

Do not treat rolling back binaries as rolling back state.

## 23. Benchmarking and Validation Before Deciding

Compare local and distributed on the exact same workload:

| Test Group | Measurements |
|---|---|
| Baseline | Throughput, p50/p95/p99, CPU, memory |
| Peak/burst | Queues, lag, backpressure, rejections |
| Payload size | Serialization, network bytes, allocations |
| Key skew | Per-partition throughput/lag |
| State growth | State bytes, checkpoint duration/size |
| Dependency slowdown | Timeouts, retries, in-flight count |
| Worker failure | RPO, RTO, replay volume |
| Network degradation | Retries, duplicates, recovery |
| Long soak | Memory/state growth, compaction, drift |
| Cost | Compute, storage, network, platform, and on-call |

### 23.1. Measure End-to-End at the Right Boundaries

Latency must start at source acceptance and end at sink commit/ack if that defines business completion. Do not compare local enqueue latency against distributed sink completion latency.

### 23.2. Verify Correctness

- no record loss outside policy;
- duplicates do not produce duplicate side effects;
- per-key ordering preserved if required by contract;
- state/checkpoint restore is consistent;
- late events/replay behave deterministically;
- outputs between the two models match business invariants.

### 23.3. Verify Capacity Headroom

Do not choose an option that barely suffices at average load. Test peak, burst, dependency degradation, checkpointing, and worker failures. Sustainable capacity must meet SLOs with defined headroom.

## 24. Selection Anti-Patterns

| Anti-pattern | Why It Is Wrong | Fix |
|---|---|---|
| Choosing distributed because of “big data” | Ignores partitionability and network cost | Benchmark and analyze graph |
| Choosing local for “low latency” | Ignores failure/recovery and scale | Set SLOs/RPO/RTO |
| Using worker count as capacity proxy | Hot keys/global stages still bottleneck | Measure per-stage/per-partition |
| Treating checkpoints as exactly-once | Sink/source protocols may not be atomic | Verify end-to-end semantics |
| Unbounded queues | Memory grows until OOM | Bounded queues/admission control |
| Scaling out when dependencies are saturated | More workers overload downstream | Rate limits and capacity budgets |
| Running non-idempotent dual-writes | Duplicate side effects | Shadow output or deduplication |
| Omitting on-call from TCO | True costs are underestimated | Account for engineering/operations |
| Migrating without testing restore | Code runs, but state fails to recover | Recovery drills |

## 25. Model Selection Checklist

Before deciding, confirm:

- [ ] Described workload average, peak, burst, and growth.
- [ ] Defined latency SLOs and end-to-end boundaries.
- [ ] Defined RPO, RTO, and failure domains.
- [ ] Evaluated partitionability and hot-key risks.
- [ ] Measured CPU, memory, queues, network, and dependencies.
- [ ] Understood state size, state access, and restore costs.
- [ ] Defined ordering, replay, retries, and sink idempotency.
- [ ] Defined backpressure and admission policies.
- [ ] Calculated platform/engineering/on-call TCO.
- [ ] Confirmed operational capability and ownership.
- [ ] Benchmarked local/distributed on equivalent workloads.
- [ ] Tested worker/process failures and recovery.
- [ ] Prepared a migration/rollback plan if switching models.

## 26. Self-Practice Exercises

**Exercise 1 — API aggregation.** An API receives requests, calls two services in parallel, and returns a result within 200 ms. Peak load is 300 requests/s, and no state needs retention after the response. Which model is the first candidate? What must be verified?

**Exercise 2 — Continuous stream.** A pipeline processes 2 million events/minute with large keyed state, requiring replay and recovery on worker loss. Which criteria lean toward a distributed platform?

**Exercise 3 — Hot key.** A cluster has 30 workers, yet one partition receives 40% of traffic. Why might adding workers fail to improve throughput?

**Exercise 4 — Local executor overload.** CPU remains low, yet executor queues and p99 are rising. List possible causes and metrics to check.

**Exercise 5 — Exactly-once.** A runtime has checkpoints, yet the sink calls an external payment API. Why can we not conclude exactly-once yet?

**Exercise 6 — Hybrid.** Design a broker + local executor setup. Identify where offsets are stored, local in-flight bounds, and how sink idempotency is ensured.

**Exercise 7 — TCO.** A distributed platform increases compute costs by 20% while reducing custom-recovery operations by 2 FTEs. Which components belong in the comparison?

**Exercise 8 — Migration trigger.** A local process hits 90% CPU at peak, yet the workload cannot be partitioned. Should we migrate to distributed immediately? Why or why not?

**Exercise 9 — RPO/RTO.** A local executor has durable source replay, yet state restore takes 25 minutes; RTO requires 5 minutes. List design directions to evaluate.

**Exercise 10 — Benchmark.** Design a test comparing local and distributed without mistakenly comparing enqueue latency against sink completion latency.

### Answer Hints

- **Exercise 1:** A local executor is the first candidate because the graph is small, stateless, and latency-sensitive; benchmark peak concurrency, timeouts, connection pools, queue bounds, failure behavior, and instance headroom.
- **Exercise 2:** Distributed merits consideration due to throughput, keyed state, replay, and worker recovery; inspect partitionability, checkpoint/restore, hot keys, storage, RPO/RTO, and operations.
- **Exercise 3:** The hot partition still runs sequentially or is bound to one worker; adding workers cannot split a single key if semantics require single ordering/state. Address key skew or redesign state/aggregation.
- **Exercise 4:** Blocking I/O on the pool, lock contention, task submission bursts, low queue capacity, downstream waits, or thread starvation. Inspect queue wait, thread states, in-flight counts, dependency latency, rejections, and CPU per thread.
- **Exercise 5:** The payment API can perform the side effect while the response is lost; retries can double-charge. Needs idempotency keys/transaction protocols and reconciliation.
- **Exercise 6:** The broker stores events/offsets; commit offsets after sink outcomes are confirmed per contract; semaphores/bounded queues limit in-flight tasks; sinks deduplicate by eventId or idempotency key.
- **Exercise 7:** Compute, storage, network, licenses/managed services, platform team, engineering, on-call, incident risk, migration, and cost of downtime/recovery.
- **Exercise 8:** Not necessarily. An unpartitionable workload gains little from scale-out; profile serial sections, optimize algorithms, scale up, reduce payloads, or redesign the workload first.
- **Exercise 9:** Reduce state restore time via snapshot/restore parallelism, state backends, incremental checkpoints, controlled local recovery, or changing the state model; test real RPO/RTO and failure domains.
- **Exercise 10:** Use identical source acceptance timestamps and sink commit/ack boundaries, identical payloads/key distributions/state, and identical arrival profiles; measure offered/accepted/completed rates, p95/p99, queues, resources, errors, and correctness.

## 27. Summary

A local executor fits when a graph can run within one process at low latency, state and resources fit within limits, and the application can satisfy recovery contracts. A distributed platform fits when workloads are partitionable, require scale-out, multi-host state/replay/recovery, and the team can operate the runtime. Hybrid approaches combine durable ingress or distributed partitioning with local execution to keep scale and latency boundaries clear.

In **DATAFLOW_PROGRAMMING**, start from workloads, SLOs, failure domains, and data contracts. Measure queues, compute, networking, state, and recovery; identify partitionable work; and include engineering and on-call in TCO. Select a model only after benchmarking and failure testing under identical conditions while proving ordering, replay, idempotency, and rollback remain correct.
