# Dynamic Task Creation and On-Demand Graph Expansion in Dataflow

In a static dataflow graph, nodes and edges are typically determined before execution begins. However, many problems only reveal what work needs to be done **after reading or processing part of the data**: how many chapters a document has, which services a request must call, which files a directory contains, or how many branches a computation should split into. In such cases, the system must support **runtime task creation and on-demand graph expansion** (*dynamic task creation / dynamic graph expansion*).

This lesson belongs to the **Dynamic Dataflow** chapter of the **DATAFLOW_PROGRAMMING** module. We examine how a node discovers subtasks, registers dependencies, submits new tasks to the scheduler, joins results, and determines when all work is complete. Examples connect to pipelines, fan-out/fan-in, scheduling, backpressure, distributed processing, and Java `CompletableFuture` or Reactive Streams.

## 1. Why Are Dynamic Graphs Needed?

Consider a pipeline processing a document. Initially we only know there is one input document; the number of sections to analyze is discovered only after reading the table of contents.

~~~mermaid
flowchart TD
    A["Receive document"] --> B["Read table of contents"]
    B --> C{"Discover sections"}
    C --> D1["Analyze section 1"]
    C --> D2["Analyze section 2"]
    C --> D3["Analyze section N"]
    D1 --> E["Combine results"]
    D2 --> E
    D3 --> E
    E --> F["Generate report"]
~~~

Before reading the table of contents, the system does not know how many analysis tasks to create. Once the section list is available, it spawns child tasks, lets them run independently, and combines results upon completion.

Other real-world examples:

- A compiler reads a module and discovers dependent modules that need compilation.
- A workflow receives a request and generates approval steps depending on transaction type.
- An image-processing system splits a large image into tiles based on resolution and regions of interest.
- A crawler discovers new links and creates tasks to fetch and analyze subsequent pages.
- An ETL pipeline reads a manifest and creates tasks for each data partition.
- A recursive computation divides a problem into smaller subproblems and combines their results.
- An event-processing workflow creates new branches when specific event types or states are detected.

In these cases, the execution graph cannot be fully described by a fixed set of nodes upfront. Part of the graph is constructed **while the system is running**.

## 2. Static Graphs vs. Dynamic Graphs

| Aspect | Static graph | Dynamic graph |
| --- | --- | --- |
| Nodes and edges | Known before execution | Can be added at runtime |
| Task count | Usually predetermined | Depends on data or intermediate results |
| Dependencies | Declared upfront | Can be discovered or newly created |
| Scheduler | Picks from a known task set | Must accept new tasks and update state |
| Completion | Can be determined from the initial DAG | Must know no further tasks can be spawned |
| Load control | Limits queues and concurrency of the DAG | Must bound both expansion and pending tasks |
| Example | Building fixed steps | Building additional modules as dependencies are discovered |

A dynamic system can still use a DAG. The difference is that **the DAG expands in stages**, rather than having all nodes and edges known prior to execution.

A dynamic graph also does not necessarily contain cycles. Many systems create tasks dynamically while preserving the directed acyclic graph (DAG) invariant. If a problem requires looping or feedback, express the loop via a bounded control construct rather than inadvertently adding cycle-forming edges to the DAG.

## 3. Common Graph Expansion Mechanisms

### 3.1. Fan-out: one task creates many child tasks

A parent task receives input and emits a list of child jobs:

~~~mermaid
flowchart TD
    P["Parent task: read manifest"] --> C{"Spawn child tasks"}
    C --> A["Task A"]
    C --> B["Task B"]
    C --> N["Task N"]
    A --> J["Join task"]
    B --> J
    N --> J
~~~

Example: task `ReadManifest` discovers 120 partitions. The scheduler creates 120 `ProcessPartition` tasks. Child tasks can run in parallel, but the number of concurrently running tasks must be bounded by CPU, memory, database connections, and downstream capacity.

Fan-out can create:
- **0 child tasks:** nothing to process.
- **1 child task:** only one unit of work.
- **N child tasks:** splitting data or work into multiple units.
- **A conditional set of tasks:** creating only branches matching discovered content.

### 3.2. Fan-in: waiting for child tasks to combine results

After child tasks finish, an aggregation task receives the results:

~~~mermaid
flowchart LR
    A["Task A"] --> J["Aggregate"]
    B["Task B"] --> J
    C["Task C"] --> J
    J --> O["Result"]
~~~

Fan-in must specify:
- Wait for **all** child tasks or only a required subset?
- If one child fails, does the whole group fail, fall back, or allow partial results?
- Are results combined by input order, completion order, or key?
- Can a child task be retried and emit results multiple times?

Fan-out and fan-in often appear together, but they are separate rules: spawning subtasks does not automatically guarantee an aggregator waits properly for all work.

### 3.3. Recursive expansion

A child task can continue spawning grandchild tasks:

~~~mermaid
flowchart TD
    A["Analyze root node"] --> B["Discover sub-branches"]
    B --> C["Analyze branch 1"]
    B --> D["Analyze branch 2"]
    C --> E["Discover deeper branches"]
    E --> F["Leaf task"]
    E --> G["Leaf task"]
~~~

This is common in tree processing, dependency graphs, query splitting, or nested structure analysis. Stopping conditions, depth limits, maximum node counts, and duplicate/cycle detection must be defined to prevent unbounded expansion.

### 3.4. Conditional task creation

A parent task may spawn only the appropriate branches:

~~~text
if document.requiresOCR:
    spawn(OCRTask(document))

if document.requiresIndex:
    spawn(IndexTask(document))

if document.isSensitive:
    spawn(SecurityReviewTask(document))
~~~

This is conditional expansion. The contract must specify what result the parent completes with when zero branches are spawned, and when multiple conditions hold simultaneously, whether they run as independent tasks or only the highest-priority task is chosen.

### 3.5. Task creation by loop or retry

A step may spawn the next execution if a condition is not yet met:

~~~text
attempt = 1
while not completed:
    result = runTask()
    if result.success:
        completed = true
    else if retryable(result) and attempt < maxAttempts:
        attempt = attempt + 1
    else:
        fail
~~~

A retry creates a **new attempt** for the same logical unit of work, not necessarily a new business node. Distinguish a stable `taskId` from a per-run `attemptId` for tracking, deduplication, and side-effect control.

## 4. Lifecycle of a Dynamic Task

A dynamic task typically passes through these states:

~~~mermaid
stateDiagram-v2
    [*] --> Discovered
    Discovered --> Registered: Register and validate
    Registered --> Ready: Dependencies satisfied
    Ready --> Running: Scheduler allocates resources
    Running --> Succeeded: Completed
    Running --> Failed: Error
    Running --> Cancelled: Cancelled
    Failed --> Ready: Retry accepted
    Succeeded --> [*]
    Cancelled --> [*]
~~~

Meaning of each stage:

1. **Discovered:** the system uncovers work from data or intermediate results.
2. **Registered:** the task is added to the runtime graph with ID, inputs, dependencies, and execution policy.
3. **Ready:** all required dependencies have completed per conditions.
4. **Running:** the scheduler assigns a worker or resources.
5. **Succeeded / Failed / Cancelled:** the task enters the corresponding terminal state.
6. **Retry:** on a retryable error, the runtime creates a new attempt or returns the task to ready per policy.

A newly discovered task does not necessarily run immediately. It may wait on dependencies, workers, concurrency slots, or queue space.

### 4.1. Task ID and parent-child relationships

Assign stable identifiers to tasks:

| Field | Meaning | Example |
| --- | --- | --- |
| `taskId` | Logical unit-of-work identifier | `doc-42/section-03` |
| `parentTaskId` | Task that created this task | `doc-42/manifest` |
| `attempt` | Execution attempt number | `2` |
| `inputKey` | Data or partition key | `section-03` |
| `graphVersion` | Expansion rule version | `extract-v4` |
| `traceId` | Links steps within the same request | `trace-abc` |

Stable IDs help the runtime recognize when the same task is discovered twice due to retries or duplicate events. Generating random IDs on every discovery without deduplication can process a partition multiple times.

### 4.2. Dependencies of dynamic tasks

A new task may depend on:
- The parent task's output.
- A set of sibling tasks.
- An external resource or condition.
- An existing task in the graph.
- A barrier or task group.

Before registering a new edge, the runtime must validate source/target nodes, dependency state, resource ownership, and cycle rules. If the graph requires a DAG, edges that introduce cycles must be rejected or loops must be expressed via another mechanism.

## 5. Orchestration Algorithm for On-Demand Graph Expansion

A dynamic scheduler typically needs these structures:

- `readyQueue`: tasks eligible to run.
- `taskRegistry`: maps `taskId` to status and metadata.
- `dependencyCount`: count of incomplete required dependencies.
- `runningCount`: number of currently executing tasks.
- `pendingExpansion`: number of tasks currently authorized to discover or register child tasks.
- `resultStore`: results of completed tasks.
- `failureStore`: errors and attempts for retrying or reporting.

Simple pseudocode:

~~~text
register(task):
    if taskId already exists:
        handle as duplicate or update per contract
        return

    validate schema, dependencies, and graph constraints
    taskRegistry[taskId] = task
    dependencyCount[taskId] = number of incomplete dependencies

    if dependencyCount[taskId] == 0:
        readyQueue.add(taskId)

schedulerLoop:
    while ready tasks exist and capacity remains:
        task = readyQueue.remove()
        runningCount += 1
        execute(task)

onTaskSuccess(task, result):
    store result

    // Task may discover more work
    children = expand(task, result)
    register all children

    update downstream dependencies
    mark task complete
    runningCount -= 1
    wake scheduler

onTaskFailure(task, error):
    retry per policy or mark failed
    handle downstream dependencies per failure policy
    runningCount -= 1
    wake scheduler
~~~

This pseudocode illustrates structure only. In a concurrent implementation, registering child tasks, updating counters, and completing the parent task must be synchronized or committed atomically across a clear boundary.

### 5.1. Completion detection is harder than in static graphs

In a static DAG, the scheduler knows the node count from the start. In a dynamic graph, an empty `readyQueue` is **not sufficient** to conclude the entire workflow has finished. There may still be:
- Running tasks about to spawn child tasks.
- Discovered tasks not yet registered.
- External events that can expand the graph.
- Retries waiting on a timer or condition.
- Tasks waiting on outputs of unfinished dependencies.

A finite workflow typically completes only when:
1. No ready tasks remain.
2. No running tasks remain.
3. No expansion is in progress and no task retains authority to spawn nodes.
4. No unresolved retries or dependencies remain.
5. Task-producing sources have signaled completion.
6. All required tasks are in terminal states permitted by policy.

If the system receives continuous events, the notion of "workflow complete" may not apply to the whole graph; instead, track completion per request, partition, or window.

### 5.2. Avoiding race conditions between parent and child tasks

A subtle bug: the parent task finishes, the scheduler sees `runningCount = 0` and an empty `readyQueue` and marks the workflow complete; immediately afterward, a callback registers child tasks. The system reported completion prematurely.

How to prevent this:
- Keep the parent task in an expansion-open state until all children are registered.
- Register children before decrementing the parent's active-work counter.
- Use atomic counters or barriers for both running tasks and expanding tasks.
- If external events exist, conclude completion only after sources close or emit a completion signal.

This is why `pendingExpansion` or an equivalent mechanism is so useful.

## 6. Java 17 Example: Discovering and Spawning Child Tasks with CompletableFuture

Suppose a document is split into sections. The section count is known only after reading the manifest. Each section is analyzed asynchronously; once all sections finish, results are combined into a report.

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class DynamicTaskGraph {
    record Document(String id, String content) {}
    record Section(String id, String content) {}
    record SectionResult(String sectionId, int wordCount) {}
    record Report(String documentId, List<SectionResult> sections,
                  int totalWords) {}

    static List<Section> discoverSections(Document document) {
        // Demo: the runtime learns the child task count only after reading the document.
        return List.of(
            new Section("intro", "Dataflow basics"),
            new Section("graph", "Dynamic task graph"),
            new Section("runtime", "Scheduling and completion")
        );
    }

    static SectionResult analyze(Section section) {
        int words = section.content().split("\\s+").length;
        return new SectionResult(section.id(), words);
    }

    static CompletableFuture<Report> process(
            Document document, Executor executor) {
        return CompletableFuture
            .supplyAsync(() -> discoverSections(document), executor)
            .thenCompose(sections -> {
                // Expand graph: create one future for each discovered section.
                List<CompletableFuture<SectionResult>> children =
                    sections.stream()
                        .map(section -> CompletableFuture.supplyAsync(
                            () -> analyze(section), executor
                        ))
                        .toList();

                CompletableFuture<Void> allChildren =
                    CompletableFuture.allOf(
                        children.toArray(CompletableFuture<?>[0])
                    );

                // Fan-in: combine the report only after all children complete.
                return allChildren.thenApply(ignored -> {
                    List<SectionResult> results = children.stream()
                        .map(CompletableFuture::join)
                        .toList();

                    int totalWords = results.stream()
                        .mapToInt(SectionResult::wordCount)
                        .sum();

                    return new Report(
                        document.id(), results, totalWords
                    );
                });
            });
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(4);
        try {
            Document document = new Document(
                "doc-42", "Content discovered at runtime"
            );

            Report report = process(document, executor)
                .orTimeout(5, TimeUnit.SECONDS)
                .join();

            System.out.println(report);
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Expected output:

~~~text
Report[documentId=doc-42, sections=[
  SectionResult[sectionId=intro, wordCount=2],
  SectionResult[sectionId=graph, wordCount=3],
  SectionResult[sectionId=runtime, wordCount=3]
], totalWords=8]
~~~

### 6.1. Reading the graph from the code

1. `discoverSections` runs first and discovers the list of sections.
2. `thenCompose` receives that list and creates the child futures.
3. Each child future is an independent analysis task that can run concurrently.
4. `allOf` creates a barrier waiting for all child futures to complete.
5. Once the barrier completes, `thenApply` reads the ready results and builds the report.

Here `join()` sits after `allOf`, so the child futures have already completed; it is not blocking a worker waiting on unstarted child tasks. In production code, different aggregation structures may be used for clearer error typing and cancellation.

### 6.2. What remains unsolved in this example?

- `newFixedThreadPool(4)` bounds concurrent threads but defaults to an unbounded work queue; waiting tasks can still grow large.
- If a manifest discovers millions of sections, creating all futures at once can consume substantial memory.
- `orTimeout` limits result wait time, yet does not guarantee stopping background tasks or I/O.
- If one child fails, `allOf` completes exceptionally; partial results, retries, and sibling cancellation policies must be designed separately.
- The example expands one level; recursive expansion needs depth limits, node caps, and cycle detection.

## 7. Recursive Expansion and Stopping Conditions

Some problems divide into smaller pieces until each piece is small enough to process directly, such as splitting a dependency tree into sub-branches.

General pattern:

~~~text
process(node):
    if isLeaf(node):
        return compute(node)

    children = discoverChildren(node)
    childResults = parallel process(child) for each child
    return combine(childResults)
~~~

Stopping conditions must be explicitly defined:
- No remaining children.
- Data size below a threshold.
- Depth limit reached.
- Deadline or work budget exhausted.
- Node detected as already processed by identity.
- Cancelled by workflow request.

Without stopping conditions or cycle deduplication when data has cycles, the graph can expand indefinitely.

### 7.1. Preventing duplicate nodes and cycles

Suppose task `A` discovers dependency `B`, and `B` discovers dependency `A`. If every discovery creates a new task with a random ID, the graph keeps growing.

Best practices:
- Use stable keys for logical nodes, e.g., `(resourceId, operation, version)`.
- Check `taskRegistry` before registering a task.
- Store dependency edges separately from node identity.
- Detect cycles if the model requires a DAG.
- For dependency graphs with legitimate business cycles, use a fixed-point algorithm or explicitly defined cycle-handling semantics.

**Deduplication does not mean ignoring every re-discovery.** The same logical node may need to rerun under a new version or new attempt; separate `nodeKey`, `taskId`, `attemptId`, and `graphVersion`.

## 8. Bounding Expansion: Concurrency, Queues, and Backpressure

Dynamic graphs easily spawn too many tasks. If every parent creates 1,000 child tasks, and every child creates 1,000 grandchild tasks, theoretical node counts grow rapidly.

Example with a 10x branching factor per level:
- Level 0: 1 task.
- Level 1: 10 tasks.
- Level 2: 100 tasks.
- Level 3: 1,000 tasks.
- Level 4: 10,000 tasks.

That totals 11,111 tasks across 5 levels, excluding retries. Therefore, you must control **breadth**, **depth**, **pending tasks**, and **running tasks**.

### 8.1. Layers of bounds

| Bound | Purpose | Example |
| --- | --- | --- |
| `maxDepth` | Prevent overly deep recursive expansion | At most 12 levels |
| `maxNodes` | Stop graph from exceeding budget | Max 50,000 nodes/request |
| `maxChildrenPerTask` | Limit single-task fan-out | Max 100 children |
| `maxInFlight` | Limit currently executing tasks | 32 concurrent tasks |
| `queueCapacity` | Limit queued tasks in memory | 500 tasks |
| `deadline` | Bound workflow duration | 30 seconds |
| `retryLimit` | Limit attempt count | Max 3 attempts |
| `perTenantLimit` | Prevent one tenant from starving others | 20 concurrent tasks/tenant |

These numbers are examples only. Choose limits based on processing time, payload size, memory, CPU, I/O, and SLAs.

### 8.2. Backpressure when new tasks are spawned

Backpressure in a dynamic graph applies not only to input streams, but also to **permission to spawn more tasks**.

Policies:

- **Admission control:** accept new requests only when node budget or slots remain.
- **Bounded ready queue:** when the queue is full, pause expansion, reject, or persist work durably.
- **Demand-based expansion:** create the next batch of children only when the scheduler has capacity.
- **Lazy expansion:** store subtask descriptions and instantiate tasks just before execution.
- **Fair scheduling:** partition slots across workflows/tenants so one large graph does not monopolize all workers.
- **Persisted queue:** offload pending tasks to a broker or database when memory limits would be exceeded.

A bounded queue alone only prevents unbounded memory growth; it still needs full-queue behavior. If a parent task holds resources while waiting to add children into a full queue, resource or buffer deadlock can occur. Design child registration so parents can release slots or the scheduler can keep making progress.

### 8.3. Limiting task count is not limiting thread count

`fixedThreadPool(4)` bounds only active worker threads. It does not by default bound waiting tasks in the queue. A source can create millions of futures while only four tasks execute at a time.

For full control, combine:
- An in-flight task quota.
- A bounded-capacity queue.
- A mechanism to pause or reject expansion.
- Appropriate batch sizes.
- Retry policies that do not inject unbounded load.

## 9. Dynamic Task Creation in Reactive Streams

Reactive Streams describes publishers/subscribers and demand. When an event arrives, an operator may discover multiple subtasks to create. However, **Java `Flow` does not provide built-in `flatMap` or a dynamic graph scheduler**; libraries like Reactor/RxJava or stream engines provide operators with their own semantics.

General model:

~~~mermaid
flowchart LR
    P["Publisher<ParentEvent>"] --> S["Split / discover"]
    S --> C1["Child task 1"]
    S --> C2["Child task 2"]
    S --> CN["Child task N"]
    C1 --> M["Merge child results"]
    C2 --> M
    CN --> M
    M --> O["Publisher<ParentResult>"]
~~~

Each parent event can create 0..N child events. If N varies, the router must cap the total number of in-flight children. Do not call `request(Long.MAX_VALUE)` and spawn unbounded tasks when downstream is slow.

### 9.1. Demand and child task count

Suppose a downstream subscriber requests 10 more results. That does not necessarily mean upstream needs to emit 10 parent events: each parent may generate 0, 1, or 100 children. The runtime must track:
- Parent events received.
- Number of discovered children.
- Number of running children.
- Number of emitted child results.
- Remaining downstream demand.
- Number of parents whose children have all finished.

If one parent creates 100 children while downstream has only 5 remaining demand, the system must buffer within bounds, pause expansion, or persist pending state. Fan-out rules directly determine how demand translates across stages.

### 9.2. Pseudocode for a demand-driven expanding processor

~~~text
onSubscribe(upstream):
    requestParentOnlyWhenCapacityAvailable()

onNext(parent):
    children = discoverChildren(parent)
    register parent as expanding

    for child in children:
        schedule child only if inFlight < maxInFlight
        otherwise keep child in bounded pending queue

onChildComplete(child, result):
    emit result when downstream demand permits
    release inFlight slot
    schedule next pending child

when all children of parent are terminal:
    mark parent complete
    request another parent if capacity permits
~~~

This is pseudocode, not compilable `Flow` API code. In an implementation, races among `request`, `cancel`, `onError`, completion, and child callbacks must be handled; Reactive Streams callbacks must follow signal serialization rules.

## 10. Errors, Retries, and Cancellation in Dynamic Graphs

When a graph expands at runtime, a failure in one node can affect nodes not yet created or already running.

### 10.1. Error strategies

| Policy | Behavior | When appropriate |
| --- | --- | --- |
| Fail-fast | One task failure fails the workflow, cancelling remaining work if possible | Complete results are required and every part is mandatory |
| Continue-on-error | Record child errors and continue remaining children | Reports may include failed sections |
| Partial result | Aggregate successful children alongside an error list | Partial data still has value |
| Retry | Spawn a new attempt for transient failures | Timeouts, network errors, service limits |
| Fallback | Switch to an alternative task | A business-approved fallback exists |
| Dead-letter | Isolate unprocessable tasks | Investigation or data repair is needed |

Do not infinitely retry schema errors or permanent business errors. Retries require attempt limits, backoff, jitter, and classification of retryable failures.

### 10.2. Cancelling a workflow

When a user cancels a request or a deadline expires:
- Stop creating new child tasks.
- Mark pending tasks as cancelled or skipped per policy.
- Send cancellation signals to running tasks.
- Release semaphores, slots, queues, and resources.
- Decide whether committed outputs are kept or compensated.
- Ensure late completion callbacks do not resume graph expansion.

Cancelling a `CompletableFuture` does not guarantee all I/O or background threads stop immediately. Tasks must check cancellation/deadlines and use I/O APIs that support timeouts or cancellation.

### 10.3. Parent fails after creating some children

For example, a parent discovers 10 children, registers 6, and fails before registering the remaining 4. You must know the workflow's state:
- Do the 6 registered children continue?
- Does retrying the parent duplicate those 6 children?
- Are the remaining 4 children recovered from a manifest?
- Does the final join know the originally expected child set?

A safe approach is recording an **expansion manifest**: the list of children or child-generation rule, version, and registration state. On retry, the runtime can idempotently register the same children rather than spawning arbitrary new tasks.

## 11. Dynamic Graphs in Distributed Environments

Within a single process, the scheduler can keep the task registry in memory. In a cluster, tasks may execute on other workers, and state must survive crashes/restarts.

~~~mermaid
flowchart TD
    R["Graph coordinator"] --> Q["Durable task queue"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    Q --> WN["Worker N"]
    W1 --> S["Task state store"]
    W2 --> S
    WN --> S
    S --> R
    R --> O["Workflow completion"]
~~~

### 11.1. Persisting child task registration reliably

A worker processing a parent task might:
1. Generate the child list.
2. Write children and dependencies to the task store.
3. Record the parent's expansion state.
4. Enqueue children into the queue.
5. Confirm the parent finished expanding.

These steps require transactions or an equivalent mechanism. If a worker crashes between steps 2 and 4, children may be stored without being enqueued. If enqueued before saving state, another worker might pick up a task lacking valid dependencies.

A transactional outbox or a scheduler polling pending state from the database helps bridge this boundary.

### 11.2. Leases, retries, and worker crashes

Tasks are assigned to workers via time-limited leases. If a worker fails to renew or complete, the task can be re-queued. Therefore:
- Tasks need idempotency keys.
- State updates must check attempt/version.
- Outputs must avoid duplicate commits.
- Child registration must be idempotent.
- A late-completing old worker must not overwrite a new attempt's result if it no longer holds the lease.

### 11.3. Graph identification and versioning

If expansion rules change while a workflow is running, the same input could yield a different set of children. Record:
- `workflowId`
- `graphVersion`
- `parentTaskId`
- `expansionVersion`
- `childTaskId`
- `attemptId`
- `idempotencyKey`

During replay, the system must decide whether to use the old version to reproduce the original graph or the new version to re-evaluate. Do not let this decision depend arbitrarily on whichever worker version happens to be running.

## 12. Observing and Diagnosing Graph Growth

Dynamic graphs need extra metrics beyond standard latency and throughput:

| Metric | Meaning |
| --- | --- |
| `tasks_discovered_total` | Total tasks discovered |
| `tasks_registered_total` | Total tasks successfully registered |
| `tasks_running` | Currently running tasks |
| `tasks_pending` | Currently waiting tasks |
| `tasks_failed_total` | Failed tasks |
| `tasks_retried_total` | Number of retry attempts |
| `graph_nodes_per_workflow` | Number of nodes in a workflow |
| `expansion_depth` | Graph depth |
| `children_per_parent` | Average or percentile fan-out |
| `pending_expansions` | Number of currently expanding parents |
| `ready_queue_depth` | Ready tasks not yet executing |
| `workflow_age` | Workflow age since start |

Watch for warning signs:
- Discovered nodes growing faster than completed nodes.
- A single parent creating an abnormal number of children.
- `pending_expansions` failing to decrease.
- Workflows not finishing despite an empty ready queue.
- One tenant consuming most workers.
- Retries causing loops or load spikes.
- Graph versions changing mid-workflow.

Do not use high-cardinality `taskId`, `workflowId`, or `customerId` values as metric labels. Use structured logs/traces to inspect individual workflows.

## 13. Testing Dynamic Graphs

Do not test only final outputs; test **graph shape and expansion progress** as well.

| Scenario | Expected verification |
| --- | --- |
| Parent creates 0 children | Workflow completes cleanly without waiting on a pointless barrier |
| Parent creates 1 child | Child is registered and result joined properly |
| Parent creates N children | Each child is registered once by task identity |
| Children complete out of order | Aggregate still joins by key or contract order |
| Parent discovers duplicate child | Deduplication prevents duplicate logical task creation |
| Graph contains a cycle | Runtime rejects it or handles it via supported cycle semantics |
| Exceeds `maxNodes` | Expansion stops or fails cleanly under control |
| Queue full | Backpressure/admission policy activates |
| One child fails | Failure policy is applied accurately |
| Parent retries mid-expansion | Already registered children are not duplicated |
| Cancelled while children run | No new tasks are spawned; resources are released |
| Worker crashes after saving children | Recovery finds pending children and re-enqueues them |
| No ready tasks yet parent still runs | Workflow is not marked complete prematurely |

### 13.1. Useful invariants

For a finite workflow:
- Each logical `taskId` has at most one registration per chosen identity/version.
- Every child has a valid parent or is a root task.
- Required dependencies must be registered before a child transitions to Ready.
- A task cannot be both Running and Succeeded simultaneously.
- A cancelled task must not create new children once cancellation takes effect.
- A workflow completes only when no task or expansion can generate additional work.
- Task count and depth never exceed configured budgets.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating all children upfront even when unnecessary | Memory and queue explosion | Lazy/batched expansion |
| Assuming a fixed thread pool bounds waiting tasks | Default queue can still grow unboundedly | Bound queues and admission |
| Marking parent complete before registering children | Workflow reports completion prematurely | Track expansion state |
| Missing stable task IDs | Retries spawn duplicate tasks | Derive identity from workflow/input/version |
| Allowing cycle-forming edges in a DAG | Scheduler cannot determine dependency readiness | Validate cycles or use dedicated loop semantics |
| Calling `join()` in a worker to await children on the same pool | Thread-pool starvation deadlock | Asynchronous composition |
| Retrying all errors indefinitely | Graph bloat and downstream overload | Classify errors, backoff, retry limits |
| Cancelling parent while leaving children running indefinitely | Resource waste and unwanted outputs | Propagate cancellation/deadlines |
| Concluding workflow finished because queue is empty | Misses running tasks or open expansions | Global completion detection |
| Uncontrolled new rules during replay | Same input yields a different graph | Version expansion rules |
| Observing only completed task count | Fails to notice rapid graph growth | Track discovered, pending, depth, and fan-out |

## 15. Practice Exercises

**Exercise 1 — Task count calculation.**

A root task creates 4 child tasks. Each child creates 3 grandchild tasks, and grandchildren do not expand further. How many logical tasks are in the graph in total?

*Hint:* 1 root + 4 children + 4 × 3 grandchildren = **17 tasks**.

**Exercise 2 — Completion detection.**

The ready queue is empty, `runningCount = 0`, yet `pendingExpansions = 1`. Can the workflow be marked complete?

*Hint:* No. A parent still holds authority to discover or register child tasks. Wait for expansion to close or be cancelled per policy.

**Exercise 3 — Bounded concurrency.**

A manifest discovers 2,000 partitions, and the system allows at most 20 concurrent tasks. Should you create all 2,000 futures immediately?

*Hint:* No, unless queue and memory are bounded. Create them in batches or maintain a bounded pending queue, submitting more only when slots open.

**Exercise 4 — CompletableFuture.**

A `discover()` step returns `CompletableFuture<List<Section>>`; each section is processed by `CompletableFuture<Result>`. Why use `thenCompose` to create the child task group?

*Hint:* The callback receives the list of sections and returns a future aggregating the children. `thenCompose` flattens nested futures into a single `CompletableFuture<Report>`.

**Exercise 5 — Retrying mid-expansion.**

A parent registered 5 out of 8 children and then the worker crashed. When retrying the parent, how do you avoid duplicating the 5 already-registered children?

*Hint:* Use stable child task IDs, idempotent registration, and persisted expansion manifests/child states; retry adds only missing children.

**Exercise 6 — Cycle detection.**

Task A creates B, B creates C, and C in turn requires A. If the runtime supports only DAGs, what should be done?

*Hint:* Check identities and dependencies before adding edges; reject cycles or express the problem with a separately supported bounded loop/fixed-point construct.

**Exercise 7 — Flow and fan-out.**

A parent event creates 50 child events, yet downstream has demand for only 5 events. What should the router do?

*Hint:* Do not emit unboundedly. Keep pending children in a bounded buffer, limit in-flight tasks, pause requesting new parents, and resume as downstream demand/capacity opens up.

## Conclusion

**Dynamic task creation** lets a system discover new work from data or intermediate results; **on-demand graph expansion** adds nodes and dependencies while the workflow is running. This approach fits fan-out, recursive processing, conditional workflows, and pipelines whose workload volume is known only after reading the data.

For dynamic graphs to run properly, manage task identities and dependencies, child registration order, completion detection, fan-out/depth/concurrency limits, backpressure, retries, and cancellation. `CompletableFuture` can chain asynchronous tasks and join results; Reactive Streams can throttle input/output events, though dynamic task creation and graph-growth limits still require explicit design. In distributed environments, persisting expansion state and making child registration idempotent allows workflows to recover safely after crashes or replays.
