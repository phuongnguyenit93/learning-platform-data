# Comparing Dataflow with Imperative Control and Shared Memory

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish the imperative control model, shared-memory model, and dataflow model.
- Explain why these three models lie on different design axes and can be combined.
- Compare how dependencies, state, communication, ordering, and concurrency are represented.
- Identify the limitations of sequential code when independent computations exist.
- Understand the role of locks, atomic operations, visibility, and happens-before in shared-memory concurrency.
- Describe how a scheduler activates a node once its inputs are ready.
- Use the same problem to implement sequential execution, shared state across workers, and dependency composition with CompletableFuture.
- Select a model based on workload, latency, state, scale, and operational requirements.

In **Dataflow Programming**, a program is described through computations and the data relationships between them. Each node receives inputs, produces outputs, and forwards outputs to nodes that need them. When a node has sufficient inputs and resources, the runtime can schedule that node for execution.

To understand where dataflow fits, we must distinguish three concepts often mistaken for mutually exclusive alternatives:

- **Imperative control flow** describes which statement the program executes next: calling functions, branching, looping, handling errors.
- **Shared-memory concurrency** describes multiple threads exchanging data through the same memory region and how access to that memory is synchronized.
- **Dataflow** describes which computation needs which output from another computation; the scheduler uses dependencies to determine which nodes are ready.

These three concepts are not mutually exclusive. Imperative code can construct a dataflow graph. A dataflow graph can be executed by multiple threads sharing a heap within the same process. Conversely, a shared-memory program can use sequential control without any dataflow scheduler.

## 1. Three Models Answer Three Different Questions

| Model | Primary Question | Organizing Unit | Common Coordination Mechanisms |
| --- | --- | --- | --- |
| Imperative control | Which statement or block runs next? | Statement, function, loop, branch | Call stack, conditions, loops, exceptions |
| Shared memory | Which thread reads/writes shared state and when? | Thread, shared object, critical section | Locks, monitors, volatile, atomics, concurrent collections |
| Dataflow | Which values does an operation need and where do they come from? | Node/operator and dependency edge | Value passing, futures, queues, streams, schedulers |

### 1.1. Imperative Control

In the imperative style, developers describe a sequence of actions. State is typically updated via variables and function calls. Execution order is explicit in the code.

This model is easy to read and debug for sequential logic and fits well when steps tightly depend on prior results. When there are multiple independent operations, sequential code may fail to exploit concurrency unless reorganized.

### 1.2. Shared Memory

In the shared-memory model, multiple threads can access the same object or memory region. Threads communicate by reading and writing shared state.

This model avoids serializing data just to pass it between threads in the same process, but developers must manage:

- Atomicity: is the operation executed as a single indivisible unit?
- Visibility: do other threads observe the written changes?
- Ordering: are the compiler/CPU/runtime allowed to reorder operations?
- Mutual exclusion: is it necessary to prevent two threads from modifying state simultaneously?
- Lifetime: is the object/buffer still valid while another thread uses it?

### 1.3. Dataflow

In dataflow, dependencies are represented by edges. Nodes do not have to execute in the order they appear in source code; a node can run once its required inputs are ready.

Dataflow makes independent work, fan-out/fan-in, pipelines, and backpressure visible. However, a graph does not automatically solve every state, resource, ordering, or failure problem. Those semantics still need to be defined.

## 2. Using the Same Problem for Comparison

Suppose we need to generate a quote by:

1. Loading customer information from `customerId`.
2. Loading inventory from `sku`.
3. Combining both results to create a `Quote`.

The two read operations do not use each other's outputs. `calculateQuote` requires both results.

```mermaid
flowchart TD
    CID["customerId"] --> LC["loadCustomer"]
    SKU["sku"] --> LI["loadInventory"]
    LC --> C["Customer"]
    LI --> I["Inventory"]
    C --> Q["calculateQuote"]
    I --> Q
    Q --> OUT["Quote"]
```

The graph shows that `loadCustomer` and `loadInventory` are data-independent; they can be launched concurrently if services, connections, rate limits, and resources allow. `calculateQuote` must wait for both.

## 3. Imperative Control Implementation

Sequential code:

```java
Customer customer = customerService.load(customerId);
Inventory inventory = inventoryService.load(sku);
Quote quote = calculateQuote(customer, inventory);
return quote;
```

Characteristics:

- Function call order is directly visible.
- Values are passed via local variables.
- No locks are needed if only one thread executes this code.
- Errors normally propagate along the call stack and standard exception handling.
- Both load operations run one after another despite having no data dependency between them.

### 3.1. When Is This Approach Suitable?

- Small workloads or negligible processing time.
- Steps are genuinely sequentially dependent.
- Simplicity and debuggability matter more than concurrency.
- Downstream systems do not allow multiple concurrent requests.
- There is no performance evidence that sequential execution is a bottleneck.

### 3.2. Limitations

If both load operations take substantial I/O time and could run concurrently, execution time approaches the sum of both operations. Imperative code can still be structured asynchronously, but the sequential code above does not express that.

## 4. Shared-Memory Implementation

One way to parallelize is to spawn workers to load customer and inventory. Two workers write results into a shared object; the coordinator thread waits for both to finish and then reads the state to calculate the quote.

```mermaid
flowchart TD
    MAIN["Coordinator thread"] --> SUBMIT["Submit two workers"]
    SUBMIT --> W1["Worker 1: load customer"]
    SUBMIT --> W2["Worker 2: load inventory"]
    W1 --> S1["Shared customer slot"]
    W2 --> S2["Shared inventory slot"]
    S1 --> WAIT["CountDownLatch / wait"]
    S2 --> WAIT
    WAIT --> CALC["Calculate quote"]
```

Java 17 example:

```java
import java.util.concurrent.CompletionException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executor;
import java.util.concurrent.atomic.AtomicReference;

public final class SharedMemoryQuote {
    public record Customer(String id, String tier) {}
    public record Inventory(String sku, int available) {}
    public record Quote(String customerId, String sku, int available) {}

    public interface CustomerService {
        Customer load(String customerId);
    }

    public interface InventoryService {
        Inventory load(String sku);
    }

    private static final class SharedSlots {
        Customer customer;
        Inventory inventory;
    }

    private static Quote calculateQuote(Customer customer, Inventory inventory) {
        return new Quote(customer.id(), inventory.sku(), inventory.available());
    }

    private static void submit(
        Executor executor,
        Runnable action,
        CountDownLatch ready,
        AtomicReference<RuntimeException> failure
    ) {
        try {
            executor.execute(() -> {
                try {
                    action.run();
                } catch (RuntimeException error) {
                    failure.compareAndSet(null, error);
                } finally {
                    ready.countDown();
                }
            });
        } catch (RuntimeException rejected) {
            failure.compareAndSet(null, rejected);
            ready.countDown();
        }
    }

    public static Quote load(
        String customerId,
        String sku,
        CustomerService customers,
        InventoryService inventory,
        Executor executor
    ) throws InterruptedException {
        SharedSlots slots = new SharedSlots();
        CountDownLatch ready = new CountDownLatch(2);
        AtomicReference<RuntimeException> failure = new AtomicReference<>();

        submit(
            executor,
            () -> slots.customer = customers.load(customerId),
            ready,
            failure
        );
        submit(
            executor,
            () -> slots.inventory = inventory.load(sku),
            ready,
            failure
        );

        ready.await();

        if (failure.get() != null) {
            throw new CompletionException(failure.get());
        }

        return calculateQuote(slots.customer, slots.inventory);
    }
}
```

### 4.1. What Makes This Example Visibility-Safe?

The two workers write to two separate fields of `SharedSlots`. Each worker calls `countDown()` in `finally`. By the memory consistency guarantees of `CountDownLatch`, actions before `countDown()` happen-before actions following a successful `await()` on the coordinator thread. Therefore, the coordinator thread sees the written values.

The example uses `AtomicReference` to capture the first error and does not read results before both workers finish. This is still shared mutable state; if the latch or synchronization mechanism is omitted, the coordinator thread could read state prematurely.

### 4.2. Costs and Risks

- Must design a shared holder and rules for who can read/write each field.
- Requires synchronization to guarantee visibility and ordering.
- Failures, timeouts, cancellation, and executor rejections must be handled.
- If multiple threads write to the same field, appropriate atomic operations or locks are needed.
- Large shared objects can cause contention or retain memory longer.
- A latch only works for a known number of workers; dynamic graphs need different coordination mechanisms.

### 4.3. Shared Memory Does Not Express Dependencies on Its Own

The `SharedSlots` object merely stores data. The coordinator thread must explicitly know to wait for both workers, know which fields are required before computing, and know how to handle a worker failure. The dependencies live inside coordination logic and synchronization protocols.

## 5. Dataflow Implementation with CompletableFuture

With dataflow, the two load operations are represented as two independent futures. The quote calculation step is attached to both futures:

```mermaid
flowchart TD
    CID["customerId"] --> CF["Customer future"]
    SKU["sku"] --> IF["Inventory future"]
    CF --> JOIN["thenCombineAsync"]
    IF --> JOIN
    JOIN --> Q["Quote"]
```

Java 17 example:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public final class DataflowQuote {
    public record Customer(String id, String tier) {}
    public record Inventory(String sku, int available) {}
    public record Quote(String customerId, String sku, int available) {}

    public interface CustomerService {
        Customer load(String customerId);
    }

    public interface InventoryService {
        Inventory load(String sku);
    }

    private static Quote calculateQuote(Customer customer, Inventory inventory) {
        return new Quote(customer.id(), inventory.sku(), inventory.available());
    }

    public static CompletableFuture<Quote> load(
        String customerId,
        String sku,
        CustomerService customers,
        InventoryService inventory,
        Executor ioExecutor,
        Executor computeExecutor
    ) {
        CompletableFuture<Customer> customerFuture =
            CompletableFuture.supplyAsync(
                () -> customers.load(customerId),
                ioExecutor
            );

        CompletableFuture<Inventory> inventoryFuture =
            CompletableFuture.supplyAsync(
                () -> inventory.load(sku),
                ioExecutor
            );

        return customerFuture.thenCombineAsync(
            inventoryFuture,
            DataflowQuote::calculateQuote,
            computeExecutor
        );
    }
}
```

### 5.1. Where Are Dependencies Represented?

`customerFuture` represents the result of `loadCustomer`; `inventoryFuture` represents the result of `loadInventory`. `thenCombineAsync` declares that the final computation needs both results. There is no need for a shared holder to store both values and manually wait on a latch.

### 5.2. What Remains Up to the Runtime?

The dataflow graph indicates that the two branches are independent, but does not guarantee they run at the exact same instant. `ioExecutor` might have only one worker, its queue might be full, or a downstream service might limit concurrency. The scheduler executes the graph within actual capacity.

### 5.3. CompletableFuture Is Not a Complete Dataflow Engine

`CompletableFuture` provides dependency composition for asynchronous tasks within one process. It does not automatically provide all capabilities of a stream-processing engine such as durable checkpoints, distributed state, replay, watermarks, Reactive Streams backpressure, or distributed topology management.

For CPU-bound continuations, use a dedicated compute executor as in the example to control where computations run. Continuations without the `Async` suffix may run on the thread that completed the preceding future; do not assume they always run on a fixed executor.

## 6. Direct Comparison

| Criterion | Imperative Control | Shared Memory | Dataflow |
| --- | --- | --- | --- |
| Dependencies | Usually expressed via call order and variables | Usually embedded in thread coordination protocols | Expressed via edges/value dependencies |
| State | Local variables and mutated objects | Shared mutable objects are central | Prefers explicit inputs/outputs; stateful operators can still exist |
| Communication | Function calls, parameter passing | Reading/writing the same heap | Futures, messages, streams, queues, or value edges |
| Parallelism | Must actively organize concurrency | Spawn threads/tasks and synchronize state | Scheduler can activate nodes when inputs are ready |
| Synchronization | Minimal if single-threaded | Critical when state is shared | Can reduce shared-state coordination but still needs state/resource handling |
| Ordering | Usually clear from code sequence | Must be defined via locks, latches, atomics, or protocols | Only ordered according to declared dependency/stream contracts |
| Failure | Call stack / exceptions | Workers must publish errors and coordinator must check | Stages/futures can complete exceptionally and propagate errors along dependencies |
| Backpressure | Can use pull/loops and manual limits | Queues, semaphores, and bounded buffers | Can integrate demand, bounded buffers, and flow control |
| Determinism | Predictable if sequential and independent of external state | Can be sensitive to races and thread ordering | Can be deterministic with pure nodes and deterministic ordering; state/side effects still need contracts |
| Scale | Simple within one process | Primarily within a single shared address space | Can run locally or distributed depending on runtime |
| Debugging | Easy to trace call sequence | Harder when races/interleavings occur | Requires observing graphs, stages, edges, queues, and traces |

No single column is always best. Choose based on correctness requirements, workload, resource limits, and operability.

## 7. State and Consistency

A major difference lies in how state is shared and updated.

### 7.1. Imperative State

In sequential code, a local variable is updated by a single control flow, making reasoning relatively straightforward. When moving to multiple threads, that variable becomes shared state and requires concurrency control.

### 7.2. Shared-Memory State

Multiple threads can view the same object. This is convenient, but raises questions:

- Who has permission to write?
- Can threads read while a write is occurring?
- Do updates to multiple fields need to be atomic like a transaction?
- How is visibility guaranteed?
- When is an object allowed to be reused or freed?

`volatile` guarantees visibility and ordering for certain variable accesses, but does not make a read-modify-write sequence atomic. `AtomicInteger.incrementAndGet()` provides atomicity for a single increment, while multi-field invariants may still require locks or a different design.

### 7.3. Dataflow State

Dataflow generally encourages making state explicit as inputs/outputs or encapsulating it inside stateful operators. For example, per-key aggregation maintains separate state per key. This allows the runtime to partition and checkpoint state according to contract.

However, dataflow does not eliminate state on its own. Deduplication, window aggregations, joins, and feedback all require state. To recover from failures, state must be snapshotted and restored alongside source positions according to runtime semantics.

### 7.4. Immutability Helps All Three Models

Immutable values can be shared across multiple threads without worrying about one side mutating another side's data. It also gives dataflow edges clear contracts and supports replay and deterministic testing. Immutability is not free if it requires deep-copying object graphs constantly; choose boundaries appropriately.

## 8. Scheduling and Performance

### 8.1. Imperative Control

Sequential code avoids scheduling and coordination overhead. If the workload is small or dependencies are nearly completely sequential, this can be the fastest and simplest approach.

### 8.2. Shared Memory

Shared-memory concurrency fits when there are many independent tasks in one process that can coordinate via threads/locks/atomics. However, lock contention, false sharing, context switching, and oversubscription can degrade performance.

### 8.3. Dataflow

Dataflow helps the runtime see ready nodes and balance tasks. However, task creation, queueing, scheduling, serialization, and merging also carry overhead. A graph with many tiny nodes can be slower than a sequential loop or batch.

### 8.4. The Critical Path Still Exists

If node B needs output A, B must wait for A in all three models. Dataflow makes dependencies more visible, but it does not eliminate the computation time along the critical path.

### 8.5. Locality and Data Movement

Shared memory can avoid network serialization within the same process, yet still incurs cache-coherence and memory-bandwidth costs. Distributed dataflow may require shuffling data. Optimization must consider both computation and where data resides.

## 9. Failure, Cancellation, and Retry

| Scenario | Imperative | Shared Memory | Dataflow |
| --- | --- | --- | --- |
| A step fails | Exception propagates along call stack | Worker must publish error and coordinator must check | Stage/future can complete exceptionally and propagate error along dependencies |
| Work cancellation | Usually uses interrupts/flags or cancel APIs | Must wake waiting threads and coordinate workers | Can cancel stage/subscription; cancellation propagation depends on API/runtime |
| Retry | Code re-invokes failed step | Must know which worker/state has changed | Can retry node/partition, but must consider state and side effects |
| Partial results | Self-defined | Must synchronize already-written results | Can represent completed/failed branches, though sink contracts still govern |
| Exactly-once | Not automatic | Not automatic | Not automatic; requires appropriate checkpoints/transactions/idempotency |

No model automatically makes external side effects exactly-once. If a payment API already processed a request but the client timed out, retrying may charge again unless an idempotency key or reconciliation is used.

## 10. Backpressure and Flow Control

### 10.1. Imperative

A loop that reads and processes items one by one can create simple pull-based flow. When processing in batches, code must bound batch size and pending operations.

### 10.2. Shared Memory

Bounded queues, semaphores, and worker pools can limit in-flight items. With unbounded queues, a producer faster than consumers will cause memory to grow continuously.

### 10.3. Dataflow

A stream runtime can propagate demand from downstream to upstream, bound buffers, and regulate rates. With future-only APIs, you must explicitly cap outstanding futures; creating millions of futures does not create backpressure.

## 11. When to Choose Which Model?

| Context | Appropriate Starting Point | Rationale |
| --- | --- | --- |
| Small script/batch, linear logic | Imperative | Readable, minimal overhead |
| CPU algorithm partitionable within one process | Shared memory or parallel collections | Distributes work across cores and uses local/merged state |
| Multiple independent I/O requests merged into one result | Async composition / dataflow | Clear dependencies, overlapping wait times |
| Multi-stage pipeline, fan-out/fan-in, and continuous stream | Dataflow / stream processing | Graph structure, flow control, and operator composition |
| Keyed aggregation, windows, and failure recovery | Stateful dataflow engine | Runtime-managed state, checkpoints, and event time |
| Multiple threads updating small state with low latency | Shared memory with clear synchronization | Avoids serialization across process boundaries |
| Sequential tasks with tightly coupled side effects | Imperative orchestration | Order and failure flow are easy to express |
| System distributed across a network | Dataflow/message-driven or workflow | Dependencies and data-transfer boundaries are explicitly modeled |

### 11.1. Choose Imperative When

- The execution flow is primarily sequential.
- There are few independent branches.
- Tasks are small and concurrency overhead is unwarranted.
- Ease of debugging and maintainability matter more than flexible scheduling.

### 11.2. Choose Shared Memory When

- Tasks run within the same process/address space.
- Large data needs to be shared where copying/serialization is unsuitable.
- Clear ownership and synchronization can be designed.
- The workload fits a thread pool and machine capacity.

### 11.3. Choose Dataflow When

- Dependencies between computations are complex or involve significant fan-out/fan-in.
- Pipelines need stage-level composition, scheduling, and observability.
- Streams, backpressure, or stateful operators are involved.
- You want to decouple computation logic from thread orchestration details.

### 11.4. Combine When Necessary

A real-world system can:

- Use imperative code inside an operator to process a single record.
- Use a dataflow graph to connect operators.
- Use a shared-memory worker pool to execute operators concurrently on a node.
- Use a message broker/network to connect graphs across processes.
- Use a database/transaction for durable state and sinks.

## 12. Migration Path from Imperative Code to Dataflow

You do not need to convert an entire application to dataflow all at once. Proceed step by step:

1. **Measure baseline:** establish latency, throughput, and bottlenecks of existing code.
2. **Inventory operations:** extract steps into functions with clear inputs/outputs.
3. **Draw dependencies:** connect producers to consumers based on data actually used.
4. **Find independent branches:** inspect side effects, shared state, and resource constraints.
5. **Isolate pure transformations:** prefer pure functions that do not mutate inputs.
6. **Choose async boundaries:** convert to futures/streams only where beneficial.
7. **Define error semantics:** exceptions, retries, timeouts, cancellation, and partial results.
8. **Limit concurrency:** bounded executors, demand, or in-flight limits.
9. **Test equivalence:** compare outputs and invariants against the old implementation.
10. **Observe production:** stage latency, queue depth, error rates, and resource saturation.

## 13. Common Misconceptions

| Misconception | Reality | Correct Understanding |
| --- | --- | --- |
| Dataflow completely replaces imperative code | Operators can still be written imperatively | Dataflow organizes dependencies between computations |
| Shared memory means no synchronization is needed | Multiple threads still face races and visibility issues | Use happens-before, atomics, locks, or clear ownership |
| Dataflow always runs in parallel | Schedulers are constrained by workers, resources, and the critical path | A graph only exposes opportunities for parallel execution |
| Dataflow is stateless | Stateful operators still need state and lifecycle management | Clarify keys, owners, checkpoints, and restoration |
| `CompletableFuture` is a distributed dataflow engine | It composes async stages within a process | Lacks built-in checkpoints, replay, or stream backpressure |
| Future completion guarantees a side effect ran only once | Retries/timeouts can still repeat side effects | Use appropriate idempotency/transactions |
| Shared objects are always faster than message passing | Lock contention and cache coherence can be expensive | Benchmark based on payload and workload |
| Having a graph removes the need to think about ordering | Side effects and stream contracts still need ordering | Express ordering constraints when business rules require them |
| Adding threads always increases throughput | Oversubscription and downstream saturation can reduce throughput | Bound concurrency according to capacity |
| Immutable means always copying everything | Immutable objects can be shared safely | Choose immutable boundaries, avoid unnecessary copies |

## 14. Practice Exercises

### Exercise 1: Model Classification

A program uses a `for` loop to read records, update a sum variable, and then write the result.

1. Which control model is being used?
2. Is shared-memory synchronization needed if only one thread runs?
3. What dependency exists between successive updates to the sum?

### Exercise 2: Shared State

Two workers simultaneously increment a plain `int counter` variable.

1. Why can the result be wrong?
2. Which mechanisms can protect the increment?
3. When are partition-local counters followed by a merge better than a single shared atomic counter?

### Exercise 3: Dataflow Dependencies

Two API calls A and B are independent; C needs results from both A and B.

1. What shape does the DFG have?
2. What are `thenCombine`/`thenCombineAsync` used to express?
3. Which resource conditions can still prevent A and B from running concurrently?

### Exercise 4: Model Selection

A pipeline processes millions of events by key, requiring window aggregations, backpressure, and recovery after worker failures.

1. Why might a single imperative loop struggle to meet these requirements?
2. What mechanisms does a shared-memory thread pool lack if running distributed?
3. What capabilities must the dataflow engine provide?

### Exercise 5: Combining Models

A dataflow graph runs inside one JVM; each operator uses multiple threads to process partition-local data.

1. What does the graph represent?
2. Where is the shared-memory model used?
3. Why do these two concepts not conflict?

### Exercise 6: Failure and Retry

A stage writes data to an external API, receives a timeout, and is retried.

1. Why does a timeout not prove the request wasn't processed?
2. Which mechanism is needed to prevent duplicate side effects?
3. Does a dataflow engine automatically guarantee exactly-once for external APIs?

### Reference Answers

- **Exercise 1:** This is sequential imperative control. With a single thread, no cross-thread synchronization is required. Each update to the sum depends on the sum from the previous iteration; this is a loop-carried dependency.
- **Exercise 2:** `counter++` is a non-atomic read-modify-write, which can cause lost updates. Use `AtomicInteger`, locks, or `LongAdder` depending on semantics. Partition-local counters followed by a merge fit when updates are frequent and an instantaneous global sum is not needed after every update.
- **Exercise 3:** A and B receive independent inputs and both connect into C. `thenCombine` expresses that C requires both results; `thenCombineAsync` lets you choose the executor for the continuation. Worker count, connection pools, rate limits, locks, or I/O capacity can still limit concurrency.
- **Exercise 4:** It requires managing keyed state, event-time/windows, demand/backpressure, checkpoints, and replay. A local thread pool does not automatically provide distributed state/recovery. The dataflow engine needs partitioned state, checkpoint/restore, source offset coordination, flow control, and sink semantics.
- **Exercise 5:** The graph represents dependencies between operators. Shared-memory threads execute operators/partitions within the same JVM and can communicate via heap/queues. One concept describes dependencies; the other describes the memory/communication model.
- **Exercise 6:** The server may have performed the side effect while the response was lost. Use idempotency keys, transactions/outbox, or reconciliation. A dataflow engine guarantees semantics only within the scope of its supported source/state/sink protocols; external APIs need their own contracts.

## Summary

Imperative control, shared memory, and dataflow solve different problems. Imperative code describes statement sequences; shared memory describes how threads access shared state; dataflow describes data relationships between computations. An application can use all three: imperative code inside operators, shared-memory executors to run operators on a node, and a dataflow graph to organize pipeline-wide dependencies. When choosing a model, evaluate dependency complexity, workload type, state, synchronization, backpressure, failure semantics, and deployment scope. Dataflow makes dependencies visible and supports flexible scheduling, but does not automatically guarantee parallelism, consistency, or exactly-once semantics. Start from clear graphs and contracts, then measure performance and verify correctness before scaling concurrency.
