# Reading the Execution Model Instead of Inferring from the Pipeline UI

## Lesson Objectives

Pipelines drawn with nodes and connectors can look identical yet execute in vastly different ways. A connector may represent a direct function call, an in-memory queue, a message channel, a network shuffle, or a durable log. A node may run on an event loop, a thread pool, a task slot, or distributed workers. A graphical interface typically shows logical structure; it does not reveal the full execution model.

In **Dataflow Programming**, you must read how the runtime triggers operators, schedules work, transfers data, bounds buffers, manages state, and recovers from failures. This lesson presents an analytical framework for understanding how a pipeline actually runs before tuning configurations or deploying to production.

After this lesson, learners can:

- Distinguish a logical graph from a physical execution plan.
- Identify how sources trigger a pipeline: push, pull, polling, scheduling, or demand.
- Analyze whether nodes run synchronously, asynchronously, on an event loop, or on a thread pool.
- Identify whether edges are direct calls, in-memory queues, network channels, or durable logs.
- Read parallelism, concurrency, task scheduling, and operator chaining.
- Check buffers, backpressure, queue capacities, and overflow policies.
- Determine ordering, partition keys, event time, and state ownership.
- Understand failure boundaries, retries, checkpoints, replay, and delivery semantics.
- Compare execution models across Node-RED, Apache NiFi, KNIME, Beam, and Flink.
- Validate assumptions using configuration, metrics, tracing, and load testing.

## 1. A Pipeline UI Is Not the Execution Model

A logical graph might be drawn as:

~~~mermaid
flowchart LR
    S["Source"] --> V["Validate"]
    V --> E["Enrich"]
    E --> A["Aggregate"]
    A --> O["Sink"]
~~~

The diagram shows data dependencies from Source to Validate, Enrich, Aggregate, and Sink. Yet it does not answer:

- Does Source push records into Validate, or does Validate actively pull data?
- Does Enrich run on Source's thread, a thread pool, or a separate worker?
- Is there a queue on the edge between Validate and Enrich?
- How many records or bytes is that queue bounded to?
- When Enrich slows down, does Validate block, pause, or keep accumulating data?
- Does Aggregate hold per-key/window state, or evaluate each record independently?
- When Sink fails, are records retried, sent to a DLQ, or does the whole graph stop?
- Do nodes run on a single machine or across multiple workers?

### Logical Graph vs. Physical Execution Plan

A **logical graph** describes the transformations and dependencies requested by the application. A **physical plan** describes how the runtime executes that graph using concrete tasks, threads, queues, network channels, partitions, operator chains, and state backends.

~~~mermaid
flowchart TD
    subgraph L["Logical graph"]
      A["Map"] --> B["Filter"]
      B --> C["Aggregate"]
    end
    subgraph P["Possible physical plan"]
      X["Task 1: Map + Filter"] --> Q["Network / buffered edge"]
      Q --> Y["Task 2: keyed Aggregate"]
    end
    L -. "compiled / translated" .-> P
~~~

The runtime may fuse `Map` and `Filter` into one task, split `Aggregate` across partitions, or insert network boundaries between stages. Consequently, the number of nodes visible on a canvas does not equal the number of running threads, processes, or tasks.

### One Connector Can Mean Many Different Things

| Visual Element in Editor | Possible Execution Mechanism | What to Verify |
|---|---|---|
| Wire between two nodes | Direct callback invocation | Can the caller block? |
| Connection | In-memory queue | Capacity, ordering, and overflow policy? |
| Edge between workers | Network channel | Serialization, retries, and network backpressure? |
| Stream input | Demand-based subscription | How many elements does the consumer request? |
| Source to sink | Durable log or broker | Offsets, retention, replay, and ACKs? |

Never infer behavior from connector shapes. Read the runtime documentation, configuration, and observed behavior.

## 2. Reading How a Pipeline Is Triggered

The first thing to locate is the trigger: what causes an operator to start or continue processing?

### Push

The producer actively emits data when events occur:

~~~text
event arrives
  -> source emits record
  -> downstream callback is invoked
~~~

Push suits message/event integration and callbacks. When the producer outpaces the consumer, the runtime must buffer, pause, reject, or apply backpressure.

### Pull

The consumer actively requests the next item of data:

~~~text
while source has data:
  record = source.next()
  process(record)
~~~

Pull gives the consumer control over read pacing. Iterators and many batch engines use this model or an internal pull mechanism.

### Polling and Scheduled Triggers

A source or processor can be invoked periodically by the runtime:

- Poll a database every few seconds.
- Scan a directory for new files.
- Run a job on a cron schedule.
- Trigger batches on a calendar interval.

Polling intervals affect latency, query frequency, and source load. Distinguish a poll returning empty from a source having permanently completed.

### Demand-Driven

Reactive Streams expresses demand explicitly via `Subscription.request(n)`. A publisher may emit at most the remaining requested demand. A subscriber can withhold requests to slow upstream emission.

Demand-driven does not equate to queue capacity. Demand is the element count a consumer permits; a buffer is the data currently held by the runtime.

### Eager vs. Lazy

- Eager: work starts immediately when the graph or operation is constructed/submitted.
- Lazy: work starts only when an action demands output or a consumer begins reading.

A workflow editor might merely save a graph until the user clicks Execute. A stream runtime might run continuously after deployment. Determine exactly when tasks are created and when sources begin reading.

## 3. Reading Scheduler, Task, and Thread Models

A node in a graph does not necessarily correspond to one thread. A runtime can execute many nodes on one worker, or one node across many workers.

### Common Models

| Model | Characteristics | Questions to Ask |
|---|---|---|
| Caller thread | Node runs on the thread invoking it | Can I/O block the caller? |
| Event loop | One thread handles many events/callbacks | Which nodes could block the event loop? |
| Thread pool | Multiple tasks share a worker group | Pool size, queue bounds, and rejection policy? |
| Dedicated worker | Node or stage has dedicated workers | Worker lifecycle and concurrency limits? |
| Distributed task | Tasks run across multiple processes/machines | Partitioning, network shuffles, and recovery? |

### Thread-Per-Node Is Not the Default

A canvas with 20 nodes does not mean the runtime spawns 20 threads. The runtime may:

- Run multiple node callbacks on a single event loop.
- Run synchronous operators inside one task chain.
- Share a pool across many processors.
- Split one operator into multiple parallel subtasks.
- Fuse multiple operators into one task to cut overhead.

Look up concepts such as threads, workers, tasks, task slots, executors, schedulers, parallelism, and concurrency in your tool's documentation.

### Parallelism vs. Concurrency

- **Parallelism:** multiple tasks executing simultaneously across multiple CPU cores or workers.
- **Concurrency:** multiple tasks making overlapping progress, potentially interleaved on the same thread.

An event loop can juggle thousands of concurrent connections while running only one JavaScript callback on that thread at any instant. A thread pool can run multiple tasks in parallel when sufficient workers exist.

### CPU-Bound vs. I/O-Bound

CPU-bound operators spend CPU cycles computing. I/O-bound operators spend most of their time waiting on databases, networks, or files.

- CPU-bound: adding too many workers increases context switching and CPU contention.
- I/O-bound: concurrency higher than core count can help, yet connections and downstream quotas must be bounded.
- Blocking I/O on an event loop: can stall unrelated callbacks across the entire loop.

### Async Does Not Mean Non-Blocking

An API returning a future or accepting a callback can still invoke blocking I/O underneath. Inspect the actual implementation and execution threads rather than trusting the word "async" in a node or method name.

## 4. Reading How Data Crosses Edges

Edges can be implemented via several mechanisms:

1. Direct function call: low overhead, though the caller usually absorbs the callee's latency.
2. In-memory queue: decouples producer/consumer, introducing buffering and synchronization.
3. Async mailbox: messages are scheduled for an actor or event handler.
4. Network channel: data is serialized and sent across workers.
5. Durable log: data is persisted for offset-based consumption and replay.

### Direct Call

~~~mermaid
sequenceDiagram
    participant A as Operator A
    participant B as Operator B
    A->>B: process(record)
    B-->>A: result
~~~

Direct calls are simple, yet couple call stacks and latency. If B blocks, A typically blocks too.

### Buffered Edge

~~~mermaid
flowchart LR
    A["Producer A"] --> Q[("Bounded queue")]
    Q --> B["Consumer B"]
~~~

Queues absorb bursts and decouple execution timing. When full, the producer must wait, pause, reject, or apply an overflow policy. A queue alone does not make the consumer faster.

### Network Edge

When two operators sit on different workers, an edge may require:

- Serializing/deserializing records.
- Partitioning or shuffling by key.
- Network buffers and flow control.
- Handling disconnects, retries, and duplicates.
- Metrics for bytes, queues, and network latency.

Distributed graphs incur higher edge overhead than direct calls. Runtimes may chain operators in the same task to avoid serialization and network hops.

### Durable Edge

A durable log stores data independently of consumer process lifecycles. Consumers can resume from offsets after restarts. However, durability, retention, and ACK/commit semantics must be configured explicitly.

Do not confuse an in-memory queue with a durable message broker. If a process crashes, an in-memory queue typically loses its entire unprocessed backlog.

## 5. Reading Buffers, Backpressure, and Overload Policies

When the producer outpaces the consumer, backlogs grow. The execution model must clarify where buffers live and how the system responds when full.

### Bounded vs. Unbounded Buffers

| Type | Behavior | Risk |
|---|---|---|
| Bounded | Has a maximum capacity | Producer must wait or apply an overflow policy |
| Unbounded | No practical limit | Backlog can grow until memory/storage exhausts |
| Windowed/batched | Holds data per batch or window | Latency and state scale with window size |
| Durable queue | Stores data outside process memory | Requires managing retention, disk, and replay |

### How Can Backpressure Manifest?

- Block: producer waits for consumer to free capacity.
- Pause/resume: source temporarily pauses polling or reading.
- Demand propagation: downstream requests more only when ready.
- Reject: refuses new items and returns errors to callers.
- Spill: moves backlog out to disk storage.
- Drop: discards records under an approved policy.

Dropping fits only when business semantics tolerate data loss, such as best-effort telemetry. For transactions or critical events, use blocking, pausing, durable handoffs, or retried rejections.

### Estimating Backlog Growth

If a source emits 12,000 records/second and a consumer processes 9,000 records/second, the backlog grows by roughly 3,000 records/second under sustained load.

With a buffer capacity of 30,000 records, if that rate gap persists, the buffer fills in roughly:

\[
30.000 / (12.000 - 9.000) = 10 \text{ seconds}
\]

Capacity only absorbs short bursts. When long-term input exceeds output, reduce input rates, scale consumer capacity, or spill to appropriately sized storage.

### Little's Law

In a stable system:

\[
L = \lambda W
\]

`L` is the average number of items in the system, `λ` is throughput, and `W` is the average time an item spends in the system. Use this formula to estimate average in-flight counts; do not use it in place of measuring p95/p99 latency or sizing for bursts.

### Do Not Look Only at Queue Depth

Monitor as well:

- Queue utilization and oldest record age.
- Producer blocked duration.
- Outstanding demand and request rates.
- Retry queue depth.
- In-flight records/bytes.
- Consumer processing latency.

Low queue depth paired with high oldest age can indicate a stuck record or head-of-line blocking.

## 6. Reading Ordering, Partitioning, and Data Locality

Concurrency can alter processing order. Clarify the ordering contract:

- Global FIFO.
- FIFO within a partition.
- FIFO per key.
- Event-time order within watermark/window bounds.
- No ordering guarantee.

### Partition Keys

If all events for a customer must update state sequentially, runtimes typically route by `customerId` so matching keys land on the same logical partition.

~~~mermaid
flowchart TD
    S["Events"] --> P["Partition by customerId"]
    P --> A["Partition 0"]
    P --> B["Partition 1"]
    P --> C["Partition 2"]
    A --> W0["Worker 0"]
    B --> W1["Worker 1"]
    C --> W2["Worker 2"]
~~~

Key partitioning preserves data locality and state ownership, yet key skew can overload one partition. Adding parallelism does not fix a hot key while all events for that key must still route to one owner.

### Input vs. Output Ordering

A FIFO queue guarantees only enqueue order. Multiple consumers can finish records out of dequeue order. A distributed runtime may preserve per-key ordering without preserving global ordering.

If downstream requires ordering, define sequence numbers, reorder buffers, gap policies, and head-of-line blocking handling.

### Event Time vs. Processing Time

Event time comes from the data's timestamp. Processing time is when the runtime processes the record. With late events, windows and triggers may emit provisional results and update them later. Check how the runtime supports watermarks, allowed lateness, and late-data corrections.

## 7. Reading State, Checkpoints, and Recovery

Stateless graphs process each record independently. Stateful graphs retain state across records:

- Window aggregations.
- Keyed counters.
- Stream joins.
- Deduplication state.
- Session or workflow state.

When reading an execution model, determine:

1. Does state belong to an operator, a partition, or a key?
2. Does state live in memory, local disk, or an external state backend?
3. When is state checkpointed?
4. Are source offsets and sink commits consistent with checkpoints?
5. On restart, how does the runtime restore state and replay records?
6. When modifying the graph or schema, is state migration supported?

### Checkpoints and Replay

Checkpoints save state required to resume after failure. Yet checkpoints are meaningful only when coordinated properly with source positions, in-flight data, and sink commits.

At-least-once can reprocess records after restarts; sinks require idempotency if side effects must not repeat. Exactly-once effects require an appropriate commit protocol or transactional sink; never infer them solely from the presence of runtime checkpoints.

### State Migration

Changing partition keys, operator identities, or state schemas can prevent old checkpoints from restoring directly. Establish versioning and migration plans, and test restoring from snapshots before upgrading.

## 8. Reading Failure Boundaries and Retries

Ask what scope a failure affects:

| Failure Boundary | Example | Questions |
|---|---|---|
| Record | Invalid payload | Is there a side output/DLQ? |
| Operator | Processor throws an exception | Restart node, task, or entire graph? |
| Partition | Worker handling a key group fails | Where does the partition recover from? |
| Process | JVM/container crashes | Which queues and states survive? |
| Cluster | Worker disconnects | How are tasks rescheduled? |
| External system | Database/broker unavailable | Retry, circuit breaker, or pause? |

### Retry Scope

Retrying the entire graph can re-run operators that already succeeded. Retrying a single operator can lose intermediate state if not durable. Retries are safe only when:

- Operations are idempotent or carry idempotency keys.
- Side effects use transactions or outboxes.
- Sources can replay records.
- Retry budgets and deadlines are bounded.
- Permanent errors route separately.

### Dead-Letter and Quarantine

A DLQ should preserve event identity, source position, schema version, operator/stage, and failure reason. If writing to the DLQ fails too, never silently ACK the record as succeeded.

### Cancellation and Shutdown

The execution model must specify how to stop sources, drain in-flight records, flush state/sinks, commit checkpoints, and close resources. Canceling a callback does not automatically roll back already committed side effects.

## 9. How to Read Execution Models in Common Tools

There is no single execution model shared by all tools with a pipeline UI. The examples below illustrate what to inspect in each runtime.

### Node-RED

Node-RED uses a flow-based editor and a Node.js runtime. Messages pass between nodes over wires. Many nodes process messages via event-driven callbacks; nodes may finish synchronously or asynchronously depending on implementation.

When reading a Node-RED flow, check:

- Which nodes execute immediately in callbacks and which invoke async APIs?
- Do custom nodes block the event loop with synchronous I/O?
- Do nodes invoke `send`/`done` following lifecycle rules?
- Are messages cloned or passed by mutable reference?
- Is context stored in memory or a persistent store?
- When a node fails, are messages caught via Catch nodes or does the flow stall?
- Are there queues or concurrency limits on integration nodes?

Do not assume every wire is an independent queue or every node has its own thread. The event loop can stall if a node performs lengthy synchronous work.

### Apache NiFi

NiFi designs flows using Processors and Connections. Connections hold FlowFiles in queues between processors. The runtime schedules processors and allows configuring concurrent tasks and backpressure thresholds.

When reading a NiFi flow, check:

- Processor scheduling strategy and scheduling period.
- Concurrent tasks and effective parallelism.
- Connection queue thresholds by FlowFile count and data size.
- Backpressure behavior when queues reach thresholds.
- Whether prioritizers alter processing order.
- How `success`/`failure`/retry relationships are routed.
- Where FlowFile provenance, content, and FlowFile repositories are stored.
- How cluster load balancing and node failures affect partitions/queues.

A connection on the NiFi canvas has more explicit queue semantics than a callback wire, though durability and recovery still depend on repositories, cluster settings, and processor behavior.

### KNIME

KNIME describes workflows with nodes and ports, typically operating on data tables or analytical objects. The workflow engine coordinates nodes by dependencies; a node normally waits for all required inputs before running. Some nodes support streaming or loops, yet you should not assume the entire workflow is a continuous stream.

When reading a KNIME workflow, check:

- Do nodes materialize full tables or support streaming execution?
- Is intermediate data materialized to memory/disk?
- Which nodes bottleneck due to materialization or full-table scans?
- Can independent nodes run in parallel per configuration?
- What state and iteration semantics do loops/components have?
- Can the workflow run headless/server-side or does it require a desktop session?
- How are caching, execution state, and restarts managed?

KNIME excels at analytics/ETL workflows, yet materialization costs and production deployment capabilities must be examined closely.

### Apache Beam

Beam defines pipelines via PCollections and transforms. The SDK describes a logical graph; the runner translates it into a physical execution plan on a specific backend.

When reading a Beam pipeline, check:

- Which runner is active and what capabilities it supports.
- Which transforms fuse into stages.
- How windows, triggers, watermarks, and allowed lateness are configured.
- How state and timers are supported by the runner.
- What checkpoint, replay, and commit semantics sources/sinks provide.
- Costs of side inputs, shuffles, and partitions.
- Which semantics or capabilities are runner-dependent.

Do not infer a physical plan solely from transform order in code. Runners fuse, distribute, and schedule differently.

### Apache Flink

Flink builds an execution graph from sources, transformations, and sinks. The runtime can chain operators into the same task, distribute tasks across task slots, and exchange data over network edges.

When reading a Flink job, check:

- Operator parallelism and task slot allocation.
- Operator chaining and network shuffle boundaries.
- Partitioning/`keyBy` and data skew.
- Buffer/network backpressure.
- Checkpoint mode, interval, timeout, and storage.
- State backend and checkpoint restore.
- Event time, watermarks, windows, and late events.
- Restart strategy, failover regions, and sink commit semantics.

Flink provides a runtime for distributed stateful stream processing; the UI or DataStream code shows only part of the picture, while the `JobGraph`, scheduling, networking, and checkpoints reveal actual execution.

### Quick Comparison

| Runtime / Tool | Execution Units to Inspect | Buffers / Flow Control to Inspect | State / Recovery to Inspect |
|---|---|---|---|
| Node-RED | Node callbacks, event loop, async ops | Node behavior, context, integration queues | Context stores, external persistence |
| NiFi | Processors, concurrent tasks, scheduling | Connection queues, backpressure thresholds | Repositories, provenance, cluster state |
| KNIME | Workflow nodes, execution dependencies | Materialization, streaming nodes, caches | Workflow execution state, data caches |
| Beam | Transforms, stages, runner tasks | Runner buffering, shuffles, flow control | Runner state, timers, checkpoint support |
| Flink | Operators, chains, tasks, slots | Network buffers and backpressure | Keyed state, checkpoints, restarts |

## 10. A Workflow for Reading Any Pipeline Before Deployment

Apply the same steps to every tool.

### Step 1: Identify the Logical Graph

- List sources, operators, branches, joins, and sinks.
- Document input/output types or schemas for each node.
- Identify stateless vs. stateful nodes.
- Define keys, timestamps, and ordering contracts.

### Step 2: Locate Physical Execution Units

- Which threads run each node?
- Does the runtime create dedicated tasks/workers?
- Which operators are chained/fused?
- Where are network or process boundaries?
- Is parallelism configured per node, stage, or job?

### Step 3: Inspect Edge Implementations

- Direct call, callback, queue, mailbox, or network channel?
- Is there durable storage or strictly in-memory buffering?
- What is the capacity in records and bytes?
- What happens when the producer or consumer slows down?

### Step 4: Inspect Lifecycle and Scheduling

- Are sources triggered by events, pulls, polling, or schedules?
- Does the job run continuously or per submission?
- Is there lazy evaluation or materialization?
- Which component owns resources and when are they closed?

### Step 5: Inspect Failure and Recovery Contracts

- What are the error routes and retry boundaries?
- When are source ACKs/offsets committed?
- How is state checkpointed and restored?
- Are sinks idempotent or transactional?
- How do graceful shutdown and forced cancellation behave?

### Step 6: Measure Instead of Guessing

- Thread/task counts.
- Queue depth, oldest age, and backpressure time.
- CPU, memory, network, and disk.
- Throughput and p50/p95/p99 latency.
- Retries, failures, duplicates, and recovery duration.

## 11. Example Analysis of a Telemetry Pipeline

Consider the graph:

~~~mermaid
flowchart LR
    S["MQTT source"] --> V["Validate"]
    V --> N["Normalize"]
    N --> K["Key by device"]
    K --> W["5-minute window"]
    W --> A["Average"]
    A --> O["Alert + storage"]
~~~

The UI shows only logical order. Before deploying, fill in the execution model:

| Question | Example Decision Needed |
|---|---|
| Source trigger | MQTT push or runtime poll? |
| Validate | Synchronous callback or worker task? |
| Normalize | Pure map or external service lookup? |
| Key by | Device ID, partition count, and ownership? |
| Window | Event-time or processing-time? |
| Buffer | Capacity between normalize and window? |
| Backpressure | Pause MQTT, bounded queue, or durable broker? |
| Ordering | Per-device FIFO or tolerate out-of-order? |
| State | Where is window state stored and how is it checkpointed? |
| Sink | Do alert and storage commit independently? |
| Failure | Invalid records to DLQ; how do sink timeouts retry? |
| Completion | Continuous stream or finite batch? |

### Same Graph, Two Different Execution Models

**Single-process design:**

- MQTT callback receives events.
- Nodes invoke one another via callbacks or in-memory queues.
- State lives in memory.
- On process restart, the source must replay or queued data may be lost.
- Backpressure relies on pausing the source or bounded queues.

**Distributed design:**

- A broker stores events durably.
- The runtime partitions by device ID.
- Window state is checkpointed.
- Sink commits coordinate with checkpoints or idempotency.
- Workers can restart and recover from checkpoints.

Both designs can share the same logical graph while differing dramatically in reliability, latency, cost, and operations.

## 12. Validating the Execution Model Through Experiments

Do not rely solely on product marketing descriptions. Design small experiments to verify assumptions.

### Testing Scheduling

- Record timestamps on entry/exit at each node.
- Log thread names or worker IDs.
- Run two independent branches with different delays to see if they overlap.
- Check whether blocking one node stalls unrelated nodes.

### Testing Buffering and Backpressure

- Artificially slow the consumer.
- Observe queue depth and producer wait times.
- Ramp up source rate until hitting capacity.
- Verify whether the system blocks, pauses, rejects, spills, or drops.
- Confirm buffers do not grow without bound.

### Testing Ordering

- Attach sequence numbers per source or key.
- Introduce variable processing delays per record.
- Compare arrival, processing, and completion order.
- Verify per-key ordering after increasing parallelism.

### Testing Failure and Recovery

- Kill a worker while records are in flight.
- Force a sink timeout after a potential commit.
- Restart processes or tasks.
- Verify duplicates, replay, and checkpoint restoration.
- Make the DLQ unavailable to confirm the source does not wrongly ACK failed records.

### Testing State

- Build state across multiple records.
- Trigger a checkpoint and restart.
- Compare restored state against expected state.
- Change parallelism or schemas and test migration.

## 13. Operational Symptoms and How to Interpret Them

| Symptom | Likely Possibilities to Investigate |
|---|---|
| Queue grows continuously | Consumer capacity is lower than input rate or downstream is blocked |
| Low queue depth yet high latency | One slow task, head-of-line blocking, or I/O latency |
| Low CPU yet low throughput | Waiting on I/O, lock contention, or capped concurrency |
| High CPU and growing queues | Compute bottleneck or excessive serialization |
| One partition stays hot | Key skew or imbalanced partition key |
| Higher parallelism runs slower | Shuffle, contention, sink limits, or scheduling overhead |
| Restarts cause duplicates | At-least-once replay paired with non-idempotent sink |
| Prolonged checkpoints | Large state, slow storage, or backpressure |
| Late events alter results | Watermark/allowed lateness and correction semantics |
| One node stalls entire flow | Shared event loop, tiny worker pool, or synchronous edge |

Never conclude from a single metric. Cross-reference traces, queue age, thread dumps, task metrics, and source/sink behavior.

## 14. Common Mistakes When Reading a Pipeline UI

| Misconception | Why It Is Wrong | What to Check |
|---|---|---|
| Every node is a thread | Runtimes can chain nodes or use an event loop | Thread/task mapping |
| Every wire is a queue | Wires may be direct calls or network edges | Edge implementation |
| A node labeled async is non-blocking | Callbacks may still perform blocking I/O | Threads and client behavior |
| Higher parallelism always increases throughput | May increase shuffles, contention, or sink overload | End-to-end benchmarks |
| Larger buffers solve overload | Only delays saturation when sustained input exceeds output | Rates, backlog, and oldest age |
| FIFO queues guarantee output order | Multiple consumers can finish out of order | Completion order and sequences |
| Checkpoints mean exactly-once | Sink commits and source offsets may fall out of sync | Transaction/idempotency protocols |
| `onComplete` means the sink committed | Downstream may still be flushing or committing | Completion barriers |
| Canvas depicts the physical plan | Runtimes may fuse/partition/chain | Physical execution graph |
| Idle job means completed | Streams may simply be waiting for new events | Terminal signals and source lifecycle |

## 15. Practice Exercises

### Exercise 1 — Logical or Physical?

A canvas displays 12 nodes and 14 connections. List at least six pieces of information needed before concluding the system runs 12 threads or 14 queues.

### Exercise 2 — Event Loop Analysis

A Node-RED flow contains a synchronous HTTP node and an asynchronous HTTP node. Predict the impact on the event loop if the first endpoint takes 5 seconds to respond. Propose how to verify this.

### Exercise 3 — NiFi Queues

A NiFi connection defines backpressure thresholds by both FlowFile count and data size. Explain why both thresholds are needed and which metrics expose queue congestion.

### Exercise 4 — KNIME Batch Execution

A workflow reads a 20 GB CSV, filters, and aggregates. Identify questions regarding materialization, memory, streaming execution, and parallelism to answer before scaling up data volume.

### Exercise 5 — Beam Runners

Two runners execute the same Beam pipeline yet differ in support for state, timers, and window triggers. Build a capability checklist to verify before switching runners.

### Exercise 6 — Flink Physical Plan

A graph has `map → filter → keyBy → window aggregate`. Identify which nodes can chain, which edges trigger shuffles, and which metrics reveal backpressure.

### Exercise 7 — Failure Recovery

A sink committed a write, then the worker crashed before committing the source offset. Predict replay behavior and propose an idempotency key or transaction protocol.

### Exercise 8 — Execution Model POC

Design a POC for a telemetry pipeline covering workload, data shape, concurrency, fault injection, checkpoints, queue saturation, metrics, and acceptance criteria.

### Execution Model Reading Checklist

- Have logical graph and physical execution plan been distinguished?
- Is the source trigger push, pull, polling, scheduled, or demand?
- Do operators run on caller threads, event loops, pools, or distributed tasks?
- Are async operations genuinely non-blocking?
- Are edges direct calls, queues, mailboxes, network channels, or durable logs?
- Are queues/buffers bounded by both record count and bytes?
- Are backpressure, pause, reject, spill, and drop policies clear?
- Are parallelism, concurrency, task chaining, and partitioning clear?
- Is ordering global, per-partition, per-key, or event-time?
- Are state ownership, checkpoints, replay, and migration supported?
- Are error boundaries, retries, DLQs, ACKs, and sink idempotency clear?
- Does shutdown drain, flush, commit, and clean up?
- Do metrics/tracing measure queue age, task latency, and end-to-end behavior?
- Have critical assumptions been verified via load and fault tests?

Reading the execution model is essential before trusting a pipeline. The visual UI shows computations and logical connections; the runtime determines triggers, schedulers, threads/tasks, edge transport, buffers, ordering, state, and recovery. Once execution boundaries are identified and validated with metrics and experiments, designers can accurately predict throughput, latency, backpressure, and failure behavior.
