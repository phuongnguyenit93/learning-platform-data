# Assuming Every Pipeline Has Full Dataflow Semantics

A pipeline is often drawn as consecutive steps: a source reads data, stages transform it, and a sink writes results. However, the shape of a pipeline only tells you which steps data or work passes through. It does not automatically guarantee that steps are scheduled by dependencies, run in parallel, preserve ordering, propagate backpressure, maintain state, handle event time, recover after failure, or deliver data exactly once.

This is a common confusion when the term "dataflow" is applied to many different kinds of tools. A synchronous function chain, a CompletableFuture graph, a Reactive Streams flow, a distributed stream processor, and a workflow orchestrator can all be called pipelines, yet their semantics and guarantees differ significantly.

In the **DATAFLOW_PROGRAMMING** module, it is essential to distinguish clearly between:

- **Pipeline topology:** the nodes/stages and the connections between them.
- **Dataflow semantics:** the rules determining when a node runs, what data is transferred, what state is maintained, how errors are handled, and when the entire graph is considered complete.
- **Runtime guarantees:** the specific behaviors an implementation commits to under normal conditions, overload, cancellation, restarts, and distributed execution.

Do not infer guarantees from a product name, a graph diagram, or the fact that an API has functions named `map`, `filter`, or `flatMap`. Define the contract, read the version-specific documentation, and verify with tests.

## 1. Pipeline Topology Does Not Equal Dataflow Semantics

A pipeline is a way of organizing stages and the connections between them. Dataflow semantics govern how data and dependencies drive execution.

Example topology:

```mermaid
flowchart LR
    S["Source"] --> V["Validate"]
    V --> T["Transform"]
    T --> W["Write"]
```

This diagram does not answer:

- Does a stage run immediately upon receiving an item or wait for a full batch?
- Does the next stage run on a different thread?
- How many items are processed concurrently?
- If Validate fails, is the item dropped, retried, or does it stop the entire pipeline?
- If Write is slow, is Source paused?
- When the process restarts, from where is data re-read?
- Does completion of Write mean the request was sent or the data was durably committed?

Two implementations with identical topology can still produce different outcomes regarding ordering, timing, failure, and recovery.

### Linear pipelines, DAGs, and feedback graphs

| Structure | Characteristics | What to verify |
| --- | --- | --- |
| Sequential pipeline | Stages run one after another in the same control flow | Blocking, exception propagation, and resource lifecycle |
| DAG | Nodes have directed dependencies without cycles | Readiness, scheduling, fan-out/fan-in, and failure policy |
| Cyclic/feedback graph | Data can flow back to an earlier node | Iteration boundaries, termination, state, and deadlock |
| Distributed graph | Nodes run across multiple workers/processes | Partitioning, serialization, networking, checkpoints, and consistency |

A library that supports function composition is not necessarily a DAG scheduling runtime. A workflow engine with a task DAG does not necessarily process individual events continuously either.

### Static dataflow and dynamic dataflow

In static/synchronous dataflow (SDF), the number of tokens each actor consumes and produces per firing is fixed in advance. The runtime can use these production/consumption rates to verify balance and construct a static schedule. When the graph and rates are fixed, certain scheduling decisions can be precomputed.

In dynamic dataflow, item counts or dependencies can depend on data and runtime state. The scheduler must track token readiness, conditional branches, fan-out, or tasks spawned at runtime.

For an SDF edge, if actor A produces \(p\) tokens per firing and actor B consumes \(c\) tokens per firing, the repetition counts \(q_A\), \(q_B\) must satisfy:

\[
q_A \times p = q_B \times c
\]

For example, if A produces 2 tokens and B consumes 3 tokens, a minimal repetition vector is \(q_A=3\), \(q_B=2\). This balance condition is the basis for finding a static schedule, yet the graph still needs checks for deadlock, initial tokens, and buffer capacity. Having fixed rates does not by itself prove every schedule is feasible.

Two concepts must be kept separate:

- **Synchronous dataflow** refers to the token/rate model and the graph's schedulability.
- **Synchronous/blocking API** refers to how a call waits for a result on the calling thread.

An SDF system does not have to use blocking I/O; an asynchronous API does not automatically turn a graph into SDF.

## 2. False Assumption: Declaring a Graph Means the Runtime Automatically Knows Order and Dependencies

A diagram showing A connected to C and B connected to C only states that C depends on A/B topologically. The runtime must have a mechanism to track completion of both branches and run C only when readiness conditions are satisfied.

### Data dependency and control dependency

- **Data dependency:** a node needs the output value of a preceding node.
- **Control dependency:** a node is only allowed to run after an event/state, even if it does not need the preceding node's payload.

If you describe only data dependencies while ignoring control dependencies, the pipeline may execute in the wrong business order—for example, sending a notification before a transaction commits.

### Join dependency example

```mermaid
flowchart TD
    A["Load profile"] --> J["Join"]
    B["Load permissions"] --> J
    J --> C["Build response"]
```

The Build response node is ready only when both profile and permissions have valid results. You must verify whether the runtime provides join/all-of semantics or if application code must combine both results itself.

### Checking readiness

- Does the node run when all required dependencies complete, or only one branch?
- Do optional branches have timeouts/fallbacks?
- Does a failed dependency fail the graph immediately or wait for remaining branches?
- Can the node run multiple times when upstream emits multiple items?
- Is there a distinction between a single task run and multiple records flowing through an operator?

Do not use a DAG diagram to infer execution counts. A node might run once for the whole job, once per partition, or once per item.

## 3. False Assumption: Every Stage Runs Asynchronously and in Parallel

A pipeline written in chaining style does not necessarily run in parallel. Many APIs only express composition; execution policy depends on how stages are created, executors, and implementation.

### CompletableFuture example

```java
ExecutorService ioPool = Executors.newFixedThreadPool(8);

CompletableFuture<Profile> profile =
    CompletableFuture.supplyAsync(() -> loadProfile(userId), ioPool);

CompletableFuture<Permissions> permissions =
    CompletableFuture.supplyAsync(() -> loadPermissions(userId), ioPool);

CompletableFuture<Response> response =
    profile.thenCombine(
        permissions,
        (p, auth) -> buildResponse(p, auth)
    );
```

The two source tasks are submitted independently to the executor so they can overlap. The combining stage runs only once both results are ready.

Conversely, `thenApply` on an already-completed future may execute the callback immediately on the thread registering the continuation; `thenApplyAsync` moves the callback to an executor. Do not assume every continuation gets its own thread.

### What to check

- Is the API lazy or eager in execution?
- Does the stage run inline, on the caller thread, on the common pool, or on a specified executor?
- Are there worker and queue limits?
- Can blocking callbacks occupy critical event loops/workers?
- Is callback ordering guaranteed?
- How are cancellation or rejections during executor shutdown handled?

### Common mistake

Creating multiple CompletableFutures with `thenApply` and concluding they run in parallel. Chaining only expresses dependency; whether tasks actually run in parallel depends on source scheduling and the executor.

## 4. False Assumption: Pipelines Are Always Eager or Always Lazy

Some pipelines begin executing immediately upon subscribe/submit; others only run when demand arrives or a terminal operation is invoked.

| Execution style | Typical start time | Question |
| --- | --- | --- |
| Eager | Upon task creation/submission | Can tasks run before the consumer is ready? |
| Lazy | Upon terminal operation/subscribe | Can a pipeline be discarded without executing? |
| Cold publisher | Each subscription typically creates an independent execution | Will multiple subscribers read the source multiple times? |
| Hot publisher | Source emits independently of subscribers | Will late subscribers miss items? |
| Scheduled workflow | Upon trigger/schedule firing | How are duplicate triggers, retries, and backfills handled? |

Do not equate lazy with backpressure. Lazy only says when computation starts; backpressure says the producer adjusts its rate based on the consumer's demand/capacity.

## 5. False Assumption: Every Stream Has Event Time, Watermarks, and Windows

A stream is simply a sequence of items emitted over time. That alone does not provide event-time semantics.

### Three concepts of time

- **Processing time:** when the runtime processes the event.
- **Ingestion time:** when the system receives the event.
- **Event time:** the timestamp attached to the event where it occurred.

If an event is delayed by network issues or retries, processing order can differ from event-time order. An ordinary reactive API does not inherently know about watermarks, late events, or window aggregations.

### Example

A device sends an event with timestamp 10:00, but due to a connection drop, the event reaches the server at 10:07. If the pipeline uses processing time, the event may land in the 10:07 window. If it uses event time, it belongs to the 10:00 window and may be treated as late.

### What to verify

- Does the runtime have an event-time clock?
- Are watermarks generated at the source or an operator?
- Can watermarks go backward?
- Are late events dropped, sent to a side output, used to update windows, or triggers for corrections?
- Are windows tumbling, sliding, or session?
- Until when is window state retained?

If the requirement is simply to process each item as it arrives, there is no need to choose an event-time stream engine just because data arrives continuously. If analytics by event occurrence time is needed, choose a runtime with the corresponding semantics.

## 6. False Assumption: Every Pipeline Automatically Maintains and Restores State

A pure transformation may keep no state across items. A stateful operator needs defined state scope and lifecycle.

### Different kinds of state

| State | Example | Scope |
| --- | --- | --- |
| Local variable | Counter inside a callback | Single invocation |
| Process state | In-JVM cache | Single process |
| Operator state | Operator buffer/aggregate state | One operator instance/partition |
| Keyed state | Total amount per customer ID | One key/partition |
| Durable state | Database or persistent state backend | Across restarts per storage/runtime guarantees |

Using a map inside a lambda does not create distributed keyed state. If tasks run across multiple workers, each worker may have its own map instance.

### What to verify

- Is state tied to a task, worker, key, or job?
- Is state thread-safe?
- Is state checkpointed/snapshotted?
- Does state have TTL/cleanup?
- Upon rescaling, how is state redistributed?
- Are state schema changes compatible?
- Does restarting from a checkpoint also restore source positions?

Do not treat a local cache as durable state. Do not treat an operator checkpoint as proof that source and sink share a consistent snapshot.

## 7. False Assumption: Input Order Is Always Preserved at the Output

Ordering depends on scope: one producer, one partition, one key, one subscription, or the entire graph.

For example, a stage receives events 1, 2, 3 and processes them in parallel. Event 3 may finish before event 1 if work durations differ. If outputs are emitted upon completion, the order may be 3, 2, 1.

### Ordering levels

- FIFO within a queue;
- Ordering within a partition;
- Per-key ordering;
- Per-source ordering;
- System-wide total ordering.

Total ordering in a distributed system typically incurs coordination costs and reduces parallelism. Many workloads only need per-key ordering.

### What to verify

- Is the queue FIFO?
- Do multiple workers process the same partition concurrently?
- Is completion order or input order used when emitting?
- Can retries cause an older record to appear after a newer record?
- Does join/fan-in require a reorder buffer?

If ordering is required, write a concrete invariant—for example, "all events for the same account keep increasing sequence numbers"—rather than saying vaguely "the pipeline must be ordered".

## 8. False Assumption: Every Pipeline Has Backpressure

Backpressure requires the consumer to communicate demand/capacity upstream and the producer to obey that signal.

A pipeline with a queue between two stages where the producer still submits unboundedly does not have backpressure; it only has a buffer.

### Reactive Streams demand

In Reactive Streams/Java Flow, a subscriber requests a number of items via `Subscription.request(n)`. The publisher must respect subscription demand. However, an adapter connected to a source whose rate cannot be controlled may still need its own buffer or policy.

### Overload mechanisms are not identical

| Mechanism | Meaning |
| --- | --- |
| Backpressure | Consumer lowers demand; producer throttles emission |
| Bounded queue | Limits waiting items |
| Rate limit | Limits items/requests over time |
| Concurrency limit | Limits in-flight operations |
| Drop/reject | Discards or rejects items under overload |
| Durable buffer | Writes backlog to storage/broker |

### What to verify

- Is the buffer bounded?
- When full, does it block, reject, drop, or spill?
- Does the demand signal propagate through adapters to the source?
- Can blocking stall an event loop?
- Does one slow subscriber slow down other subscribers?
- Are there metrics for queue depth, lag, demand, and dropped/rejected items?

Do not call a pipeline reactive just because an API returns a Publisher or Flux. Verify demand propagation across source, operators, adapters, and sink.

## 9. False Assumption: Retry Equals Exactly-Once

Retrying makes it possible for a single logical item to execute across multiple attempts if an operation can be re-run after a timeout or ambiguous error; attempts can produce duplicate side effects. Only call it at-least-once delivery when the source/retry policy actually guarantees the item will be redelivered until acknowledged or routed to an intentional error-handling mechanism. Exactly-once effect requires coordinating source position, processing state, and sink commit, or using idempotency.

### Guarantees to distinguish

| Guarantee | General meaning | Risk |
| --- | --- | --- |
| At-most-once | No retries; items may be dropped on error before acknowledgment | Possible data loss |
| At-least-once | Source/retry policy continues redelivering until acknowledged or routed to error per contract | Possible duplicates |
| Exactly-once state processing | Runtime restores state/position to a consistent checkpoint within supported scope | Does not automatically guarantee external side effects |
| Exactly-once effect | Observed effect at the sink happens only once per contract | Requires transactions/idempotency and clear boundaries |

### Ambiguous outcome example

A client sends a payment request. The server commits successfully, but the response is lost. The client times out and retries. Without an idempotency key, the payment may be recorded twice even though the pipeline had only one logical item.

### What to verify

- Is retry at the item, batch, task, or job level?
- Are there exponential backoff, jitter, and a retry budget?
- Does a timeout mean the server did not commit, or that the outcome is unknown?
- Does the sink support transactions/idempotency keys?
- Do source offset and sink commit share a transaction boundary?
- Do dead-letter/replay paths preserve the original identity?

Do not use the phrase exactly-once if documentation only states that operator state is checkpointed. Clearly document the scope of the guarantee and which external systems lie outside the transaction.

## 10. False Assumption: An Error at One Node Always Stops or Always Isolates the Entire Pipeline

Failure policy depends on the graph type and runtime:

- An error may fail-fast the entire job;
- A malformed record may be rejected to a side output;
- A stage may retry independently;
- One branch may fail while another continues;
- A workflow task may be retried without re-running already-succeeded tasks.

### Distinguishing errors

| Error | Example | Policy to define |
| --- | --- | --- |
| Data error | Bad schema, missing field | Reject, quarantine, or fail |
| Transient error | Network timeout, rate limit | Bounded retry |
| Infrastructure error | Worker/node crash | Restart, reschedule, restore |
| Programming error | Null bug, invariant violation | Fail, alert, do not retry blindly |
| Partial batch error | One invalid record in a batch | Partial commit, split, or fail the entire batch |

### What to verify

- Does the error preserve record identity and context?
- Does retry repeat side effects?
- Does one branch failing cancel other branches?
- Are there timeouts and terminal error signals?
- Does the dead-letter queue have retention/replay policies?
- Does cleanup run if an error occurs inside the error handler?

A pipeline without an error contract easily turns data errors into silent data loss or retry storms.

## 11. False Assumption: Cancellation Automatically Stops All Computation

Cancellation may only change future state or send a stop request. Blocking operations, native calls, or HTTP requests can continue running if there is no actual cancellation mechanism.

For example, `CompletableFuture.cancel(true)` does not guarantee interrupting the background computation that created the future. In `CompletableFuture`'s contract, the `mayInterruptIfRunning` parameter is not used to interrupt the background computation. If you need to stop a task created by `ExecutorService`, you must retain and cancel that task's `Future<?>` or call the client's cancellation API. Cancelling a `CompletableFuture` only transitions the future to a cancelled/exceptional state per contract.

Reactive Streams `Subscription.cancel()` is an asynchronous cancellation request. A subscriber should not treat the method returning as proof that the underlying publisher, transport, or side effects have finished cleaning up; signals or work may still be in-flight racing with cancellation.

### What to verify

- Does cancellation prevent new tasks from being submitted?
- Does it interrupt threads or call the client's cancellation API?
- Are already-sent in-flight requests cancelled?
- Can outputs be emitted after terminal cancellation?
- Are resources/permits released when the task actually stops or immediately when the future changes state?
- Does cancelling one subscriber affect other subscribers?

Distinguish clearly between cancel-requested, cancelled future, and actually stopped operation.

## 12. False Assumption: Pipeline Completion Means Data Is Durable

A stage may complete when:

- It has accepted the item;
- It has placed the item into a queue;
- It has submitted an async request;
- It has received a response;
- It has committed a transaction;
- It has fsynced/received broker confirmation per durability policy.

These milestones are not equivalent.

### Completion boundary

```mermaid
flowchart LR
    A["Accepted"] --> Q["Queued"]
    Q --> P["Processed"]
    P --> S["Sent to sink"]
    S --> C["Committed"]
    C --> D["Durable confirmation"]
```

Identify which milestone a future/callback API represents. If the future completes right after a request is submitted, callers must not interpret that as a durable commit.

### What to verify

- Does source completion mean read or acknowledged?
- Does operator completion mean output emitted or downstream processed?
- Does the sink return success before or after transaction commit?
- Does checkpointing wait for sink transactions to finish?
- Does shutdown flush buffers and await durable acknowledgments?

## 13. False Assumption: A Distributed Graph Behaves Like a Single Shared-Memory Process

When a graph runs across multiple workers, edges may need to serialize data, transmit over the network, partition, and retry. A Java object reference cannot naturally be shared between two processes.

### Differences when distributed

| In-process | Distributed |
| --- | --- |
| Function call/reference | Serialization/network message |
| Shared heap or object reference | Separate heap per process |
| Local executor queue | Remote queue/broker/shuffle |
| Local exception | Remote failure/timeout/ambiguous response |
| Single process restart | Worker restart, reschedule, partial failure |
| Local clock | Clocks between nodes can skew |

### What to verify

- Partition keys and partition counts;
- Data locality and network shuffles;
- Serialization format/schema evolution;
- Retries when a message was sent but acknowledgment was lost;
- Worker loss and state reassignment;
- Clock skew and event-time semantics;
- Network partitions and split-brain behavior;
- Resource isolation and multi-tenancy.

A graph expressed in code does not prove the runtime has a distributed scheduler. A distributed scheduler also does not guarantee every operator scales linearly.

## 14. False Assumption: Graphs Are Deterministic and Can Be Replayed Identically

Results can be nondeterministic when depending on:

- Wall-clock time or random numbers;
- Thread completion order;
- Shared mutable state;
- Changing external APIs/databases;
- Nondeterministic iteration order;
- Retry timing and races;
- Floating-point aggregation in different orders.

### Ways to reduce nondeterminism

- Inject clocks and random seeds;
- Use immutable inputs and deterministic keys;
- Record source offsets, schema versions, and configuration;
- Avoid non-idempotent side effects inside transformations;
- Document ordering guarantees explicitly;
- Use replay fixtures with controlled inputs, timing, and external responses.

Replaying the same inputs does not guarantee identical outputs if the pipeline calls external services or depends on time-varying state.

## 15. False Assumption: Every Transformation Is Pure and Safe to Retry

A pure transformation (pure function) depends only on its inputs and produces no observable side effects. Real stages, however, may write to a database, send emails, update caches, or call APIs.

### Pure transformations and side effects

| Stage type | Example | Safe to retry? |
| --- | --- | --- |
| Pure map/filter | String normalization, field calculation | Usually yes, given identical input |
| Read-only lookup | Reading a profile | Possible, though returned data may change |
| Idempotent write | Upsert by stable key | Possible per contract |
| Non-idempotent write | Increment balance, create new payment | No without idempotency |
| External notification | Sending email/SMS | May send duplicates |

### What to verify

- What side effects does the stage have?
- Do side effects have idempotency keys?
- Is there a clear transaction boundary?
- Can a retry run concurrently with an earlier attempt that has not stopped?
- Are deduplication windows and retention adequate?

Do not place arbitrary side effects inside callbacks and assume the runtime will roll them back when downstream fails.

## 16. False Assumption: Every Pipeline Has the Same Lifecycle and Ownership

One stage may own an executor/client/publisher; another stage may merely borrow them. Closing in the wrong order can cause continuations to be rejected or callbacks to use already-closed resources.

### Lifecycle questions to clarify

1. When does the source start accepting data?
2. Who is responsible for stopping admission?
3. Who closes the publisher and waits for terminal signals?
4. Who waits for in-flight tasks to drain?
5. Who shuts down the executor?
6. Who closes clients, connection pools, and state stores?
7. What are the shutdown deadline and forced cancellation policy?

A workflow orchestrator may mark a task complete when a process returns exit code 0; that alone does not prove downstream consumers have processed the data that the task emitted.

## 17. False Assumption: Every Pipeline Manages Schemas and Data Contracts Automatically

Connecting two systems with a pipeline does not mean their schemas are compatible. A field changing type, an enum gaining a value, or a timezone change can break downstream stages.

### Contract checks

- Schema format and version;
- Required/optional fields;
- Default values and null semantics;
- Backward/forward compatibility;
- Serialization/coder compatibility;
- Validation boundaries;
- Malformed record policy;
- Data classification, privacy, and retention.

Validate contracts at ingress or clear boundaries. When a schema is incompatible, quarantine the record and log the reason rather than passing invalid data deep into the graph.

## 18. False Assumption: Having a Graph Means Full Execution Observability

An execution graph only describes topology or a plan. It may not reveal queue waits, pending tasks, retries, backpressure, state size, or remote dependencies.

### Essential signal set

| Signal | Question answered |
| --- | --- |
| Per-stage throughput | Which stage processes less than its input? |
| Queue depth/lag | Where is data waiting? |
| Queue wait and processing time | Is slowness due to waiting or computation? |
| In-flight/concurrency | Are too many operations open? |
| Retries/errors/rejections | Which stage is failing or overloaded? |
| Checkpoint/restore | Is state saved and restored properly? |
| Partition skew | Is one worker/key hot? |
| End-to-end trace | Which path did an item take through the graph? |

Do not measure only job RUNNING status. You need to know whether the graph is making progress and whether data reaches the completion boundary.

## 19. Comparison Table: Which Pipeline Has Which Semantics?

The table below describes common tendencies only; actual guarantees depend on API, version, configuration, and adapters.

| Tool category | Dependency composition | Backpressure | Durable state/recovery | Event time/window | Distributed scheduling |
| --- | --- | --- | --- | --- | --- |
| Sequential in-app functions | Code-controlled | Not by default | Not by default | Not by default | No |
| CompletableFuture | Completion dependency | Not a demand protocol | Not by default | No | No |
| Reactive Streams/Flow | Operator/subscription graph | Has demand contract | Not by default | Not by default | No |
| Broker consumer pipeline | Offset/message flow | Application usually coordinates pause/resume, poll size, and quotas | Broker stores messages/offsets per config | Not by default | Consumer group/partition coordination |
| Distributed stream processor | DAG/operator graph | Usually has flow control | May have checkpoints/state recovery | Engine-dependent | Yes |
| Workflow orchestrator | Task dependency DAG | Not item-level backpressure by default | Stores task/run metadata; data state varies by system | Schedules/triggers, not equivalent to event time | Can distribute tasks |

Do not use this table to replace product documentation. Use it to ask category-appropriate questions before choosing a tool.

## 20. Procedure for Verifying Semantics Before Designing

### Step 1: Describe the workload

Specify batch vs. stream, item rate, payload size, bursts, key distribution, latency budget, ordering, state, external side effects, and failure expectations.

### Step 2: Write contracts for each stage and edge

Each stage must answer:

- Input/output schema;
- Triggering and scheduling;
- Concurrency/parallelism;
- Ordering;
- State scope;
- Error/retry handling;
- Cancellation;
- Completion boundary;
- Resource ownership.

Each edge must answer buffer capacity, byte budget, backpressure, drop/reject policy, and durability.

### Step 3: Distinguish default capabilities from configured capabilities

Mark each capability as:

- Built-in per contract;
- Available, requires enabling/configuration;
- Requires adapter/custom code;
- Unsupported;
- Unverified.

Do not treat "we can code it ourselves" as a built-in runtime capability. Workarounds need an owner, tests, and maintenance cost accounting.

### Step 4: Verify with small tests

| Test | What to prove |
| --- | --- |
| Dependency gate | Join node runs only when required dependencies are met |
| Thread/executor | Which executor a stage runs on and whether it blocks |
| Ordering | Output order holds within the required scope |
| Slow consumer | Bounded buffers and overload policy behave properly |
| Late event | Event-time/window behavior works if required |
| Restart | State/source positions are restored |
| Retry | Duplicates and side effects are controlled |
| Cancellation | Tasks/network/resources actually stop per contract |
| Shutdown | Drain, flush, and durable completion |
| Schema change | Compatibility and malformed-record policy |

### Step 5: Record evidence and limits

For each guarantee, record documentation/version, configuration, test results, and known limitations. If there are only marketing claims or simple demos, mark it unverified.

## 21. Example: Same Topology, Different Semantics

Suppose two pipelines share the same topology:

```mermaid
flowchart LR
    S["Source"] --> M["Map"]
    M --> F["Filter"]
    F --> W["Sink"]
```

### Implementation A: Sequential functions

```java
for (Event event : source.readAll()) {
    Event mapped = map(event);
    if (isValid(mapped)) {
        sink.write(mapped);
    }
}
```

Stages run along the loop's control flow. If `sink.write` blocks, the loop stops reading further items. There may be implicit backpressure due to blocking, but that does not mean there is a Reactive Streams demand protocol, distributed checkpointing, or event-time windowing.

### Implementation B: CompletableFuture

```java
CompletableFuture<Result> result =
    CompletableFuture.supplyAsync(source::readOne, ioExecutor)
        .thenApplyAsync(this::map, cpuExecutor)
        .thenApplyAsync(this::filterAndValidate, cpuExecutor)
        .thenCompose(this::writeAsync);
```

This is an asynchronous completion chain for a single logical item. The snippet is an illustrative example assuming the methods and executors are declared. It does not automatically create bounded stream buffers, define event time, persist durable state, or guarantee exactly-once retries. Processing multiple items concurrently requires a separate admission/concurrency policy.

### Key takeaway

The topology is identical, yet execution, buffering, concurrency, failure, and recovery differ. Compare semantics against requirements rather than comparing pipeline diagrams.

## 22. Questions to Ask Before Trusting a Pipeline

1. Which dependencies are data dependencies and which are control dependencies?
2. Does a node run once, once per partition, or once per item?
3. Is execution eager, lazy, push, or pull?
4. On which thread/executor does each stage run?
5. Are queues, bytes, and in-flight counts bounded?
6. When the consumer is slow, what feedback does the source receive?
7. Within what scope is ordering guaranteed?
8. Are event time, watermarks, and late-data policies present?
9. Where is state stored and what is its scope?
10. Do checkpoints cover source positions and sink commits?
11. Can retries produce duplicate side effects?
12. Does cancellation actually stop computations and I/O?
13. Does completion mean accepted, processed, committed, or durable?
14. Do restarts/rescales restore state and partitions properly?
15. How are schema evolution and malformed records handled?
16. Are there metrics/traces to observe queues, lag, retries, and in-flight work?

## 23. Self-Check Exercises

**Question 1.** An API has `map`/`filter`/`flatMap` functions. Can you conclude it supports distributed dataflow?

*Answer:* No. This may only be single-process operator composition. You must check distributed scheduling, partitioning, state, networking, and recovery.

**Question 2.** Two branches connect to a join node. What must be verified?

*Answer:* Whether the join waits for all or one branch, behavior when a branch fails/times out/cancels, and whether the node runs once or multiple times per item/partition.

**Question 3.** Why doesn't a CompletableFuture chain automatically provide backpressure?

*Answer:* CompletionStage expresses result dependencies; it does not define a demand protocol or bound how many futures are created. The application must manage admission and in-flight counts.

**Question 4.** Does continuous data arrival mean the runtime supports event time?

*Answer:* No. Event time requires timestamp semantics, watermarks, windows, and a late-event policy.

**Question 5.** What can retrying a request after a timeout produce?

*Answer:* The original request may have committed while the response was lost. Retrying can duplicate side effects without idempotency or transactions.

**Question 6.** Why is a local HashMap inside an operator not distributed state?

*Answer:* Each process/worker can have its own map instance, without automatic partitioning, checkpointing, or consistent restoration.

**Question 7.** A publisher sent onComplete. Can you conclude the sink durably committed every item?

*Answer:* No. onComplete is only a terminal signal per the publisher contract. You must track work offloaded by the subscriber and sink commit/durability separately.

**Question 8.** What should be recorded when a capability has not been proven?

*Answer:* Mark it unverified, record version/configuration, required tests, owner, and limits/risks; do not assume it exists.

## Key Takeaways

Topology is the shape; dataflow semantics are the execution contract. Not every pipeline has a dependency scheduler, asynchronous parallelism, demand/backpressure, event time, keyed state, ordering, distributed checkpointing, exactly-once effect, or full cancellation.

Ask when each stage runs, on which executor, and with how many in-flight items; ask how each edge bounds its buffers; ask at which boundaries state, retries, ordering, and completion are defined. Distinguish built-in capabilities from workarounds, verify with tests, and document version/configuration limits. Only when semantics match the workload and evidence is established is a pipeline a trustworthy foundation for a dataflow system.
