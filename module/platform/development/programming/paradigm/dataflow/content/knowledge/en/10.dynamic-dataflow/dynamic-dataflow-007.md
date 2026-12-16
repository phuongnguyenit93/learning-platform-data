# Orchestration When Output Cardinality Is Unknown Upfront

In **dataflow programming**, an actor or operator receives data, performs a computation, and emits results to downstream nodes. In simple pipelines, the output count per execution can be known ahead of time: one input always produces one output, or a firing always consumes and emits a fixed number of tokens. However, many problems only determine their output count **once the actual data arrives**.

For example, an order has a varying number of line items; a file has an unknown record count until read; an event may spawn 0, 1, or hundreds of subtasks; a query may return a data-dependent number of pages. The scheduler cannot compute a complete static schedule upfront. It must **expand the graph at runtime**, track spawned tasks, bound resources, and determine precisely when a branch or the entire execution completes.

This lesson explains how to orchestrate when **output cardinality** is unknown beforehand, covers dynamic fan-out/fan-in, state management, and completion detection, and presents backpressure, errors, retries, and a Java `CompletableFuture` example.

## 1. What Is Unknown Output Cardinality?

Consider an operator receiving element \(x\). In a one-to-one model, the operator always produces one result:

\[
x \longrightarrow y
\]

In a dynamic output-cardinality model, one input can produce:

\[
x \longrightarrow [y_1,y_2,\ldots,y_k],\qquad k\geq 0
\]

The value \(k\) depends on the data or the outcome of a runtime computation. It can be 0, 1, or a large number; before processing \(x\), the system does not necessarily know \(k\).

Examples:

| Input | Processing rule | Output count |
| --- | --- | ---: |
| Order with no line items | Spawn inventory check tasks per line item | 0 |
| Order with 1 line item | Spawn 1 check task | 1 |
| Order with 20 line items | Spawn 20 independent check tasks | 20 |
| Variable-size file | Spawn one task per chunk read | Unknown beforehand |
| Control event | Select processing branches by content | 0 or more branches |

The key point is that **the logical graph can be described upfront, yet the number of task instances in the physical graph emerges only at runtime**.

## 2. Why Static Schedules Are Insufficient

In Synchronous Dataflow (SDF), each actor has fixed production/consumption rates. From those rates, a repetition vector and periodic schedule can be computed prior to execution. That assumption breaks down when an actor emits a token count depending on data content.

For instance, actor `ExpandOrder` receives an order and emits one task per line item:

```text
Order A: 2 lines  -> ExpandOrder emits 2 tasks
Order B: 0 lines  -> ExpandOrder emits 0 tasks
Order C: 7 lines  -> ExpandOrder emits 7 tasks
```

No single fixed production rate applies to every firing of this actor. Scheduling with an average of 3 tasks/order still fails when a 7-line order needs 7 tasks and an empty order needs none.

```mermaid
flowchart TD
    I["Receive Order"] --> X["ExpandOrder"]
    X --> T{"Line item count at runtime"}
    T -->|"0"| Z["Spawn no child tasks"]
    T -->|"1"| A["Child task 1"]
    T -->|"N"| B["Child tasks 1..N"]
    A --> J["Join results"]
    B --> J
    Z --> J
    J --> O["Produce order result"]
```

The scheduler must create new tasks once output count is known, enqueue them, track each task's state, and trigger the convergence point only when completion criteria are satisfied.

## 3. Dynamic Fan-Out and Fan-In

**Fan-out** is one task spawning multiple subtasks or branches. **Fan-in** is the point where results from those branches converge. When branch count is unknown beforehand, both operations must handle dynamic counts.

Typical workflow:

1. Receive an input element.
2. Analyze the data to determine how many subtasks to spawn.
3. Register the subtasks with the scheduler.
4. Execute tasks within resource limits.
5. Collect each task's result, error, or cancellation status.
6. Once all required tasks complete, merge results and emit output.

Order-processing example:

```mermaid
flowchart TD
    O["Order"] --> E["Expand into N line tasks"]
    E --> A["Check inventory"]
    E --> B["Calculate tax"]
    E --> C["Apply promotion"]
    A --> J["Join by lineId"]
    B --> J
    C --> J
    J --> R["Aggregate OrderResult"]
```

This diagram illustrates fan-out/fan-in only. In real systems, each line item may spawn a distinct group of subtasks; the scheduler must know precisely which group belongs to which order so results are never mixed across orders.

### Conditions at the convergence point

If an expansion spawns \(N\) required subtasks, the convergence point can usually emit once:

- The full set of subtasks for that expansion has been registered.
- Every required subtask has succeeded or been handled under an allowed error policy.
- No related subtasks or messages belonging to that convergence remain in-flight.

When \(N=0\), the condition "all subtasks are done" holds immediately once expansion is confirmed closed. This case is easily mishandled if the scheduler only waits for a callback from a child task when no child was created.

## 4. How Does the Scheduler Track Dynamic Work?

A common implementation gives each expansion a **task group** or **scope**. The scope manages the child task set, results, errors, and cancellation. New tasks must register with the scope before the scope can be considered complete.

Conceptual task states:

| State | Meaning |
| --- | --- |
| `CREATED` | Task created but not yet scheduled |
| `READY` | All inputs satisfied and eligible to run |
| `RUNNING` | Executing on a worker |
| `WAITING_CHILDREN` | Parent task spawned child branches and awaits them |
| `SUCCEEDED` | Completed successfully |
| `FAILED` | Terminated with an unhandled error |
| `CANCELLED` | Cancelled per policy |

The `WAITING_CHILDREN` state is critical. A parent task may finish its own computation yet remain responsible for awaiting child tasks and merging results. Marking the parent complete right after spawning children can end the pipeline prematurely.

### Active work counter

A straightforward technique maintains an `outstanding` counter per scope:

- Increment when registering a new task.
- Decrement when a task finishes (succeeded, failed, or cancelled under consistent rules).
- The scope can complete only when the task-spawning source is closed and `outstanding = 0`.

The condition "task-spawning source is closed" is mandatory. As long as a parent can still spawn children, the counter temporarily hitting 0 does not mean the scope has ended.

```text
scope:
  expansionClosed = false
  outstanding = 0

register(child):
  outstanding += 1
  schedule(child)

childCompleted(child):
  outstanding -= 1

closeExpansion():
  expansionClosed = true

scopeCompleted:
  expansionClosed == true AND outstanding == 0
```

This is a conceptual model. In distributed systems, the counter must update safely when multiple workers concurrently register and complete tasks; non-atomic updates risk premature completion or hanging forever.

## 5. Completion Detection Is Not Just Checking an Empty Queue

In dynamic graphs, the queue may be empty while a running task is about to spawn child tasks. Conversely, the queue may contain tasks unrelated to a specific scope. Thus, **an empty queue at an instant in time does not prove the entire pipeline is finished**.

To conclude a finite run has completed, the runtime must verify:

1. All finite sources have signaled termination or stopped producing new inputs.
2. Every expanding task has closed its ability to spawn more children.
3. No required tasks remain waiting, running, or delivering results.
4. Convergence points have received sufficient results or applied error policies.
5. Required sinks have written/committed per contract.

In an unending streaming pipeline, global completion may never happen. Instead, the runtime tracks completion per event, task group, window, or checkpoint.

### Child tasks spawning further child tasks

A task can keep expanding:

```mermaid
flowchart TD
    P["Parent task"] --> A["Child A"]
    P --> B["Child B"]
    A --> C["Grandchild C"]
    A --> D["Grandchild D"]
    B --> E["Grandchild E"]
    C --> J["Join across whole scope"]
    D --> J
    E --> J
```

The scope must track descendants as well. Counting only direct children of the parent fails if child tasks can spawn further work.

## 6. Java Example: Line Count Known Only After Loading the Order

The example below uses Java 17+ and `CompletableFuture`. Loading an order returns a list of line items; the item count is known only once loading completes. Each line spawns an inventory-check task. Tasks run in batches to bound in-flight work.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.stream.IntStream;

public class DynamicFanOutDemo {
    record Line(String lineId, String sku, int quantity) {}
    record Order(String orderId, List<Line> lines) {}
    record LineCheck(String lineId, boolean available) {}

    static Order loadOrder(String orderId) {
        // Line item count is known only after loading the data.
        return new Order(orderId, List.of(
                new Line("L1", "SKU-A", 2),
                new Line("L2", "SKU-B", 1),
                new Line("L3", "SKU-C", 4),
                new Line("L4", "SKU-D", 1)
        ));
    }

    static LineCheck checkInventory(Line line) {
        // Simulates an I/O call; a real app calls an inventory service.
        boolean available = !line.sku().equals("SKU-C");
        return new LineCheck(line.lineId(), available);
    }

    static CompletableFuture<List<LineCheck>> checkAllLines(
            Order order, ExecutorService ioPool) {
        final int batchSize = 2;
        List<Line> lines = order.lines();
        CompletableFuture<List<LineCheck>> chain =
                CompletableFuture.completedFuture(new ArrayList<>());

        for (int start = 0; start < lines.size(); start += batchSize) {
            final int from = start;
            final int to = Math.min(start + batchSize, lines.size());

            chain = chain.thenCompose(results -> {
                List<CompletableFuture<LineCheck>> batch =
                        IntStream.range(from, to)
                                .mapToObj(i -> CompletableFuture.supplyAsync(
                                        () -> checkInventory(lines.get(i)),
                                        ioPool))
                                .toList();

                CompletableFuture<Void> all = CompletableFuture.allOf(
                        batch.toArray(CompletableFuture[]::new));

                return all.thenApply(ignored -> {
                    batch.stream()
                            .map(CompletableFuture::join)
                            .forEach(results::add);
                    return results;
                });
            });
        }

        return chain.thenApply(List::copyOf);
    }

    public static void main(String[] args) {
        ExecutorService ioPool = Executors.newFixedThreadPool(4);
        try {
            CompletableFuture<List<LineCheck>> result =
                    CompletableFuture.supplyAsync(
                            () -> loadOrder("ORD-100"), ioPool)
                    .thenCompose(order -> checkAllLines(order, ioPool));

            result.thenAccept(checks -> {
                long available = checks.stream()
                        .filter(LineCheck::available)
                        .count();
                System.out.println("checked=" + checks.size());
                System.out.println("available=" + available);
                System.out.println("results=" + checks);
            }).join();
        } finally {
            ioPool.shutdown();
        }
    }
}
```

Save as `DynamicFanOutDemo.java`, compile, and run on JDK 17 or higher:

```text
javac DynamicFanOutDemo.java
java DynamicFanOutDemo
```

Output:

```text
checked=4
available=3
results=[LineCheck[lineId=L1, available=true], LineCheck[lineId=L2, available=true], LineCheck[lineId=L3, available=false], LineCheck[lineId=L4, available=true]]
```

### What is being orchestrated?

- The order-loading future completes before `thenCompose` invokes `checkAllLines`; subtask count is determined from the actual list.
- Each line item spawns an independent check future. Tasks within the same batch can run in parallel on `ioPool`.
- `allOf` forms the batch convergence point; batch results are collected only after all futures in the batch succeed.
- The `chain` proceeds to the next batch after the previous batch finishes. Because `batchSize=2`, in-flight checks generated by this demo never exceed two.
- Empty lists are handled as well: the `for` loop creates zero tasks and the future completes with an empty list.

This example preserves result order matching the original line-item order because futures are stored by index and collected in list order, even though completion times may differ.

**Limitations:** this is a finite fan-out from an already-loaded list. If the list holds millions of lines, loading everything into RAM still consumes high memory; read by page/chunk or stream instead. If one child future fails, the batch `allOf` completes exceptionally and subsequent batches are not scheduled down the `thenCompose` chain. Retries, timeouts, and per-item error handling must be designed to match business needs.

## 7. When the Data Source Is Continuous and Output Count Remains Unknown

In streaming, one event can spawn a dynamic number of outputs:

```text
Event A -> 0 child
Event B -> 3 child
Event C -> 120 child
Event D -> 1 child
...
```

Do not spawn unbounded futures or tasks immediately upon receiving each event. When each event spawns many children, work growth can far outpace downstream processing speed.

Reactive Streams provides a demand protocol:

- The subscriber calls `request(n)` to signal demand.
- The publisher must not emit beyond remaining demand.
- Expansion operators must account for how many child items each parent produces.
- Queues and running child tasks still require separate bounds.

If one parent creates 100 children, one input request does not mean downstream receives only one item. The adapter/processor must manage output counts, remaining demand, and buffers to stay within the contract.

### Bounding fan-out

Strategies:

| Strategy | How it works | When appropriate |
| --- | --- | --- |
| Fixed-size batching | Create at most N children per round | Finite or chunkable sources |
| Semaphore / concurrency limit | Limit simultaneously running tasks | Calling APIs, DBs, or external services |
| Bounded queue | Cap waiting tasks | Asynchronous pipelines |
| Demand propagation | Fetch more parents only while downstream has capacity | Backpressure-capable reactive streams |
| Per-key quota | Cap fan-out per customer or tenant | Prevent one key from exhausting resources |
| Durable work queue | Store pending jobs in a broker/storage | Bursty load and long-running work |

**Backpressure and concurrency limits solve related but distinct problems.** Demand controls how many elements may flow; concurrency limits control how many tasks actively execute. A system may need both.

## 8. Dynamic Fan-In: Knowing When Enough Results Have Arrived

A convergence point must know the expected result count or have another rule establishing when no more results can arrive.

Cases:

| Case | Convergence condition |
| --- | --- |
| Known finite list | All corresponding futures finish |
| Parent expands into N children | Expansion closed and all required children/descendants terminal |
| Paginated source | No next page remains and all pages processed |
| Windowed stream | Watermark/trigger satisfies window close condition per contract |
| Unending stream | No global completion; completes only per event/window/scope |

For pagination, you cannot conclude completion just because the current page returned fewer records than the page size. Rely on the cursor, next-page token, or end-of-input signal defined by the API.

For a query with a dynamic page count, each page can discover the next cursor and spawn a new page-read task. The scope closes only once the final page is confirmed and all spawned pages finish. This is a classic example of **tasks spawning tasks**.

### Avoiding race conditions when closing a scope

In a multithreaded runtime, this scenario can happen:

1. The `outstanding` counter is 1 because the parent is the sole task.
2. The parent finishes its work and decrements the counter to 0.
3. The scheduler marks the scope complete.
4. A parent callback then registers child tasks.

This is a premature-completion bug. Ensure **child registration and closing expansion capability** are synchronized within the same protocol. One approach keeps scope ownership with the parent until all children are registered; only then does it close expansion and release the parent's count. In distributed systems, registration/state commits must be consistent rather than relying on isolated local counters.

## 9. Errors, Retries, and Cancellation in Dynamic Graphs

When subtask count is unknown beforehand, a failure in one branch can occur while many other branches are still running. The runtime needs clear policies:

- **Fail-fast:** one child error cancels remaining children and marks the scope failed.
- **Collect-all:** wait for all children to finish, then aggregate partial successes/failures.
- **Retry:** rerun failed children with limits and backoff; prevent duplicate side effects.
- **Partial result:** allow partial results if business rules accept them.
- **Cancel:** propagate cancellation signals to child tasks and active resources; do not assume all I/O halts immediately.

| Issue | Question to answer |
| --- | --- |
| Child fails | Does the whole scope fail or do other children continue? |
| Child retries | Is task ID stable to prevent duplicate writes? |
| Parent cancelled | Do already-spawned children continue? |
| Timeout | Does one child time out or the entire scope? |
| Partial results | Is the sink allowed to write if some children are missing? |
| Worker dies | From where are in-flight tasks recovered or replayed? |

If a child calls a payment API, sends an email, or writes external data, retries can repeat side effects. Use idempotency keys, transactions, or reconciliation per the target service's contract.

## 10. Observability and Diagnostics

With dynamic output cardinality, measuring only average runtime is insufficient. Useful metrics:

| Metric | Meaning |
| --- | --- |
| `children_created_total` | Total child tasks spawned |
| `fanout_per_parent` | Distribution of child count per parent |
| `outstanding_tasks` | Tasks currently waiting or running |
| `ready_queue_depth` | Eligible tasks not yet assigned a worker |
| `in_flight_tasks` | Currently executing tasks |
| `scope_completion_time` | Time from expansion start to scope completion |
| `child_failure_total` | Failed child tasks |
| `retry_total` | Retry attempt count |
| `backpressure_time` | Time upstream spent throttled |
| `fan_in_wait_time` | Time the convergence point waited on remaining children |

For example, if `fanout_per_parent` spikes alongside `ready_queue_depth` and `outstanding_tasks`, an input type may be spawning excessive work. If child tasks finished yet `fan_in_wait_time` stays high, check for unregistered/unclosed children, stuck callbacks, or unclosed scope expansion.

Avoid using order IDs, event IDs, or task IDs as high-cardinality metric labels. Use logs/traces to inspect individual scopes; metrics should use bounded dimensions such as task type, source, tenant tier, or status.

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming one output per input | Misses 0 or multiple branches | Determine dynamic cardinality from runtime data |
| Spawning all children at once | Memory and queue explosion | Batching, concurrency limits, bounded queues |
| Waiting only for an empty queue | Scope may still spawn more children | Track expansion closure and outstanding tasks |
| Marking parent complete too early | Pipeline finishes before descendants | Use task groups/scopes and child registration rules |
| Failing to handle the 0-child case | Fan-in waits forever | Complete scope immediately when expansion closes and outstanding equals 0 |
| Using `allOf` on an unbounded list | Unknown total futures and high memory usage | Process in batches or streams |
| Non-idempotent retries | Duplicate side effects | Idempotency keys/transactions/reconciliation |
| Confusing errors with filter-outs | Loss of incident visibility | Categorize rejected, failed, and cancelled separately |

## 12. Practice Exercises

### Exercise 1 — Data-driven expansion

A file has an unknown number of lines. Each valid line spawns a validation task. Can you determine the task count before reading the file?

**Hint:** No, unless reliable metadata provides the line count. The scheduler spawns tasks as data is read and must cap waiting/running tasks.

### Exercise 2 — Fan-out of 0

A parent task inspects an order and finds zero line items. What condition lets the scope complete?

**Hint:** The parent closed expansion and has zero outstanding children/descendants. Fan-in can then return an empty result list or a contractual default.

### Exercise 3 — Empty queue

The `READY` queue is currently empty, yet a `RUNNING` task may discover 5 more pages. Is the pipeline done?

**Hint:** No. The `RUNNING` task can still spawn new work; wait for it to finish and close the scope.

### Exercise 4 — Concurrency limit

An order has 10,000 line items; the system allows at most 40 concurrent inventory calls. How should this be orchestrated?

**Hint:** Process in batches of at most 40 or use a bounded semaphore/worker pool, admitting the next batch only when slots free up. Do not instantiate 10,000 pending I/O tasks needlessly.

### Exercise 5 — One child fails

Out of 20 children, 19 succeed and 1 times out. Should the order result be written?

**Hint:** Depends on the business contract. If every line check is mandatory, the scope must retry or fail. If partial results are permitted, explicitly record the missing status rather than marking the whole order successful.

## 13. Dynamic Orchestration Design Checklist

Before implementing, verify:

1. **Cardinality:** can each input create 0, 1, or N outputs? At which step is N known?
2. **Expansion boundary:** when is the parent task guaranteed to spawn no more children?
3. **Task scope:** are children and descendants grouped by event, request, batch, or workflow?
4. **Fan-in rule:** do we need all results, the first result, a quorum, or partial results?
5. **Resource limit:** what are the caps on running children, queues, and external service calls?
6. **Backpressure:** how is upstream told to slow down or stop admitting new data?
7. **Completion:** does scope completion account for running tasks, callbacks, and in-flight messages?
8. **Failure:** how are retries, timeouts, cancellation, and idempotency handled?
9. **Recovery:** if a worker dies, how are tasks and expansion state recovered?
10. **Observability:** can you observe fan-out size, outstanding tasks, queue depth, and fan-in wait time?

## 14. Summary

When output cardinality is unknown beforehand, the scheduler cannot rely solely on a repetition vector or static schedule. It must **expand the graph at runtime**, spawn and register child tasks, cap fan-out, track descendants, and merge results under explicit rules.

Two points are especially critical: **closing expansion capability** and **counting all outstanding work**. Neither an empty queue nor a finished parent task alone suffices to conclude a scope has ended. For long-running streams, define completion per event, window, or scope; for finite sources, complete only when all inputs, subtasks, and required outputs have finished per contract.

Combining dynamic orchestration with backpressure, concurrency bounds, safe retries, and strong observability lets pipelines handle variable-structure data while controlling resources and preserving correctness.
