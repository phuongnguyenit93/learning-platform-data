# Concurrency

## 1. Concurrency in DSL Execution

A Domain-Specific Language (DSL) often describes workflows consisting of multiple steps: reading data, checking conditions, calling services, updating state, or generating outputs. As workload scale grows, the system may need to carry out multiple tasks within the same time window to utilize CPU, I/O, or distributed resources.

**Concurrency** is the ability to structure multiple tasks so their progress can interleave or advance together over a period of time. If the hardware has multiple cores or processors, some tasks can also execute truly simultaneously; that is **parallelism**.

The two concepts are related but not synonymous:

- Concurrency describes how a program structures multiple tasks making progress.
- Parallelism describes multiple tasks actually executing at the exact same instant on different processing resources.

A single-threaded runtime can support concurrency by switching between tasks while one waits for I/O. A multi-core runtime can achieve both concurrency and parallelism.

Hypothetical DSL example:

~~~text
workflow "daily-report" {
    task load_orders {
        read "orders.csv"
    }

    task load_customers {
        read "customers.csv"
    }

    task build_report {
        depends_on load_orders
        depends_on load_customers
        join_data
        write "report.csv"
    }
}
~~~

The two independent data-reading tasks can be scheduled concurrently. The `build_report` task starts only after both inputs are ready. The DSL describes dependency relationships; the runtime decides when and on which resources each task runs.

Concurrency is part of execution semantics. The DSL must clearly define which tasks can run concurrently, which data is shared, how coordination works, how errors are handled, and what state counts as completed.

## 2. Concurrency and Parallelism

Two tasks can be concurrent without running in parallel. For example, on a single thread, the runtime starts task A, switches to B while A waits on the network, and returns to A when data arrives. Both progress over time, yet at any single instant only one thread executes instructions.

Conversely, when A and B run on two different CPU cores, they can execute simultaneously.

| Criterion | Concurrency | Parallelism |
|---|---|---|
| Meaning | Multiple tasks making progress | Multiple tasks truly executing simultaneously |
| Typical goal | Managing many waiting or active tasks | Increasing throughput or reducing computation time |
| Hardware requirement | Can run on a single core | Requires multiple simultaneous execution resources |
| Example | An event loop coordinating multiple I/O requests | Splitting a computation across multiple cores |
| Risks | State contention, unpredictable event ordering | Adds race conditions and synchronization overhead |

A DSL can expose a concurrency level independent of core count. For example, `max_parallelism 8` caps the number of simultaneously active tasks; the runtime might run them on fewer than eight threads depending on resources.

One must not assume declaring things concurrent always makes a program faster. If tasks depend on each other, contend for the same resource, or are too small relative to coordination overhead, concurrent execution can increase overhead.

## 3. Why Do DSLs Need Concurrency Support?

Common use cases:

1. **Independent I/O tasks:** reading multiple files, querying multiple services, or waiting on multiple network responses.
2. **Batch processing:** processing independent records or partitions.
3. **Workflows:** running multiple independent branches before merging results.
4. **Computation:** splitting large work into parts executable in parallel.
5. **Interactive responsiveness:** handling many requests or sessions without blocking the entire runtime.
6. **Streaming pipelines:** ingesting, transforming, and emitting data across multiple stages.
7. **Background tasks:** carrying out long-running work while other tasks continue.

For instance, a DSL might describe multiple sources:

~~~text
parallel {
    fetch inventory
    fetch prices
    fetch promotions
}
combine inventory, prices, promotions
~~~

If the three fetch operations are independent, the runtime can launch them together. The `combine` step waits for sufficient results according to the declared policy.

Concurrency support must come with explicit limits and rules. If a DSL allows spawning unbounded tasks, the system can run out of memory, exhaust connections, or overwhelm external services.

## 4. Concurrent Execution Models

No single model suits every DSL. A runtime may choose one model or combine several.

### 4.1. Thread-Based Concurrency

Each task or group of tasks runs on a thread. Threads can run across multiple cores.

Advantages:

- Fits blocking libraries and certain CPU-bound workloads.
- Familiar programming model across many platforms.
- Leverages multiple cores when work is independent.

Limitations:

- Each thread incurs stack and management overhead.
- Shared memory introduces race conditions.
- Too many threads cause context switching and resource pressure.
- Deadlocks can arise when locks are misused.

### 4.2. Event Loop

An event loop typically uses one or a small number of threads to process ready events. When a task awaits asynchronous I/O, the event loop can handle other tasks.

Advantages:

- Can serve many I/O tasks with few threads.
- Reduces the need to allocate a thread per request.
- Easy to structure when all operations support non-blocking APIs.

Limitations:

- A long blocking callback or computation can stall the event loop.
- Requires managing asynchronous state and errors.
- Code can become hard to read if callback chains are poorly structured.

### 4.3. Task-Based Concurrency

A task is a unit of work managed by a scheduler. Tasks do not have to be pinned to specific threads; the scheduler picks an available worker thread when a task becomes ready.

The task model fits DSLs well because users describe work and dependencies, while the runtime manages thread pools, queues, and execution schedules.

### 4.4. Actor Model

An actor is an entity with private state that receives messages. Actors do not directly mutate each other's internal state; they communicate via messages.

This model reduces direct memory sharing. However, message ordering, mailboxes, actor failures, and system lifecycles still require handling.

### 4.5. Data Parallelism

Data parallelism partitions data into chunks and applies the same transformation to each chunk:

~~~text
parallel_map orders {
    calculate_total(order)
}
~~~

The runtime splits `orders` into partitions, processes each partition, and merges results according to rules. This fits batch and large-data workloads, though output ordering, element failure handling, and properties of the applied function must be defined.

### 4.6. Distributed Execution

Tasks can run across multiple processes or machines. In that case, the runtime must manage data transfer, retries, network failures, serialization, partitioning, and remote task status.

Distributed execution can share the DSL's task model, yet assumptions about shared memory and communication costs change significantly.

## 5. Declaring Concurrency in a DSL

A DSL can express concurrency through various syntactic constructs. Constructs should reflect domain meaning rather than forcing users to manage threads directly.

### 5.1. `parallel` Blocks

~~~text
parallel {
    task_a()
    task_b()
    task_c()
}
~~~

The block can instruct the runtime to launch child tasks concurrently and wait for completion before continuing. It must be specified whether the block returns results and how errors are aggregated.

### 5.2. Asynchronous Tasks and `await`

~~~text
let response = await fetch_customer(customer_id)
process response
~~~

`await` denotes a point where the current task needs a result. If the result is not ready, the runtime can suspend the task so other work progresses. `await` does not necessarily block a thread; that depends on implementation.

### 5.3. Futures or Promises

~~~text
let inventory_future = fetch_inventory()
let price_future = fetch_price()

let inventory = await inventory_future
let price = await price_future
calculate(inventory, price)
~~~

A Future/Promise represents a value that may become available later. Launching both calls before awaiting gives them an opportunity to progress concurrently.

### 5.4. Fork and Join

~~~text
let left = fork calculate_left()
let right = fork calculate_right()

let result = join(left, right)
~~~

`fork` spawns an independent unit of work; `join` waits for results or completion states. The DSL must specify whether `join` waits indefinitely or supports timeouts, and how errors from a branch propagate upward.

### 5.5. Parallel Map

~~~text
results = parallel_map(records, max_workers = 4) {
    transform(record)
}
~~~

The runtime applies the same transformation across multiple elements. Result ordering, worker limits, behavior when one element fails, and cancellation of remaining elements must be defined.

The examples above use hypothetical syntax. An actual DSL can choose a smaller set of constructs to avoid having multiple ways to express the same meaning.

## 6. Task Models and Dependency Relationships

A concurrent workflow is often represented as a directed task graph. Each node is a task; an edge `A -> B` means `B` depends on `A`.

Example:

~~~text
          Load Orders
              |
              v
          Validate
              |
              v
           Enrich
              |
              v
            Output

Load Customers -----> Enrich
~~~

`Load Orders` and `Load Customers` can run concurrently. `Enrich` runs only after both complete successfully. `Output` waits for `Enrich`.

### 6.1. Dependency Edges

A dependency can mean:

- `B` can start only after `A` completes.
- `B` needs `A`'s output as input.
- `B` runs only if `A` succeeds.
- `B` runs when `A` ends regardless of success or failure, e.g., cleanup.

All relationship types should not be lumped into a single untyped edge. A workflow DSL may need to distinguish success dependencies, completion dependencies, and data dependencies.

### 6.2. DAGs and Cycles

Many workflows are designed as DAGs (Directed Acyclic Graphs)—directed graphs with no cycles. A DAG lets the scheduler determine feasible orderings and identify ready tasks.

If a dependency cycle exists, such as `A` waiting on `B` and `B` waiting on `A`, neither task can start. The compiler or workflow validator should detect cycles before execution, unless the DSL has separately defined loop or feedback-loop semantics.

### 6.3. Ready Queue

A task is ready when all required dependency conditions are satisfied. The scheduler can enqueue that task into a ready queue. When a worker is idle, it picks an eligible task to execute.

### 6.4. Critical Path

The critical path is the dependency path with the longest total duration in a DAG according to an estimated timing model. This path sets a lower bound on workflow completion time without extra resource constraints.

Traces and metrics help identify which tasks govern overall completion time. However, estimated duration does not guarantee actual duration due to queueing, contention, and system variance.

## 7. Schedulers and Scheduling Policies

The scheduler decides which task runs, when, and on which worker.

### 7.1. Thread Pools

A thread pool maintains a set of worker threads to execute tasks. Tasks enter a queue; idle workers claim the next task.

Benefits:

- Caps thread counts.
- Reuses workers.
- Centralizes queue and shutdown management.

A single pool may not suit every workload type. CPU-bound and I/O-bound tasks have different characteristics; the system can use separate pools or a classification-aware scheduler.

### 7.2. Concurrency Limits

A DSL can allow:

~~~text
execution {
    max_parallelism 8
}
~~~

This limit controls how many tasks execute concurrently within the specified scope. It must be clarified whether it applies to a block, a workflow, a process, or the whole system.

### 7.3. Fairness

A fair scheduler tries to prevent one task or group of tasks from monopolizing all resources for long periods. Policies can be based on round-robin, priority, quotas, or weighted scheduling.

High priority can help critical work finish earlier, yet without bounds, low-priority tasks can suffer starvation.

### 7.4. Priority

~~~text
task "urgent-alert" priority high {
    send_alert()
}
~~~

Priority acts as a hint or constraint for the scheduler depending on design. One should not promise that `priority high` always runs ahead of all other tasks if the scheduler must also respect dependencies, quotas, and fairness.

### 7.5. Work Stealing

In some schedulers, idle workers can steal tasks from another worker's queue. This helps balance load when branches have uneven durations. It suits many small tasks, though locality, task affinity, and migration overhead must be addressed.

### 7.6. Task Granularity

Tasks that are too small incur creation, queueing, and synchronization overhead larger than the actual work. Tasks that are too large reduce load-balancing ability and responsiveness to cancellation. The DSL or runtime must choose partition sizes and task granularity fitting the workload.

## 8. Shared State and Race Conditions

A race condition occurs when outcomes depend on the order or timing with which tasks access and mutate shared state.

Example:

~~~text
shared counter = 0

parallel {
    repeat 1000 {
        counter = counter + 1
    }
    repeat 1000 {
        counter = counter + 1
    }
}
~~~

If incrementing is not atomic, two tasks can read the same value and overwrite each other's result. The final value may be less than 2000.

### 8.1. Read-Modify-Write

Incrementing typically consists of three steps:

1. Read `counter`.
2. Add 1.
3. Write the result.

If two tasks interleave these steps, an update can be lost. A single line in a DSL looking like one statement does not guarantee the runtime executes it atomically.

### 8.2. Data Races

A data race is typically described as two threads accessing the same memory location, at least one being a write, without proper synchronization. Depending on the memory model, behavior can be undefined or violate the language contract.

Not every race condition is a data race. A system can use a memory-safe message queue yet still have a logic race, such as two tasks both reserving the last unit of inventory for an order.

### 8.3. Immutable Data

One way to reduce races is using immutable data after creation. Multiple tasks can read the same value without coordinating writes.

~~~text
let config = immutable {
    region = "ap-southeast"
    retries = 3
}

parallel {
    deploy_service_a(config)
    deploy_service_b(config)
}
~~~

If the configuration cannot change, two tasks can share it with no write contention.

### 8.4. Ownership

Another model gives each task ownership over its own state. Tasks pass results to other tasks only via messages or return values. Restricting write permissions lets the compiler or runtime catch conflicts earlier.

### 8.5. Local State

Local variables belonging to a single task execution can remain private to that task. However, if a variable references a shared mutable object, local reference privacy alone does not eliminate race conditions.

## 9. Synchronization

Synchronization coordinates state access or ordering among tasks.

### 9.1. Mutexes and Locks

A mutex ensures only one task or thread holds the lock at a time:

~~~text
with lock account_lock {
    balance = balance - amount
}
~~~

The protected block cannot be executed concurrently by parties using the same lock. Locks must be released in both success and failure cases; `with/finally` or RAII constructs help enforce this.

### 9.2. Semaphores

A semaphore limits how many tasks can access a resource simultaneously:

~~~text
with semaphore database_slots(5) {
    query_database()
}
~~~

This example allows up to five concurrent tasks inside the database access region. A counting semaphore differs from a mutex: it allows multiple holders simultaneously.

### 9.3. Atomic Operations

An atomic operation performs an update as a unit that cannot be observed in a half-completed state under the corresponding memory model:

~~~text
atomic_increment(counter)
~~~

Atomics suit small operations like counters or simple state updates. For multi-field invariants, a single atomic operation may be insufficient.

### 9.4. Barriers

A barrier makes tasks wait at a point until the required group of tasks arrives:

~~~text
parallel {
    compute_partition_a()
    compute_partition_b()
    compute_partition_c()
    barrier
    merge_partitions()
}
~~~

Barriers are useful when a phase requires all prior parts to complete. If one task fails or never reaches the barrier, other tasks could hang; error and timeout policies are needed.

### 9.5. Condition Variables

A condition variable allows a task to wait until a state condition is satisfied. Waiting must be paired with a mutex or corresponding synchronization mechanism, and the condition must be rechecked upon wakeup.

High-level DSLs should generally provide abstractions like `await condition` or `wait_for` rather than exposing raw primitives if the domain does not need such low-level detail.

### 9.6. Channels and Message Passing

Channels pass messages between producers and consumers:

~~~text
channel orders capacity 100

parallel {
    producer {
        send orders, read_next_order()
    }
    consumer {
        for each order from orders {
            process(order)
        }
    }
}
~~~

Channels reduce direct memory sharing. It must be defined whether a channel is FIFO, whether `send` blocks when full, how `close` is handled, and how consumers receive errors.

## 10. Deadlock, Livelock, and Starvation

Synchronization can introduce states where work fails to progress as intended.

### 10.1. Deadlock

Deadlock occurs when tasks wait on each other in a resource dependency cycle.

Example:

~~~text
Task A holds lock X and waits for lock Y
Task B holds lock Y and waits for lock X
~~~

Neither task can proceed because each holds a resource the other needs.

Ways to reduce risk:

- Establish a consistent lock acquisition order.
- Minimize lock-holding regions.
- Avoid waiting on I/O while holding locks.
- Use timeouts or try-lock where appropriate.
- Limit nested locks.

Timeouts do not automatically fix every deadlock; they only let an operation exit an indefinite wait if post-timeout state can be handled safely.

### 10.2. Livelock

Livelock occurs when tasks remain active and react to one another yet make no progress—for example, two tasks repeatedly yielding a lock to each other and retrying simultaneously.

Randomized backoff with jitter or arbitration mechanisms can reduce this phenomenon.

### 10.3. Starvation

Starvation occurs when a task continually fails to receive resources or be selected by the scheduler. Unfair priorities, lock contention, or poorly designed queues can cause this.

Metrics on wait time, deferral counts, and task age help detect starvation.

### 10.4. Dependency Deadlock

In workflows, one task may wait for another task that depends back on the first. The validator can detect dependency cycles in the DAG before the scheduler runs.

## 11. Memory Model and Visibility

When multiple threads access memory, not only operation order but also update visibility matters.

One thread may write a value, yet another thread lacking an appropriate synchronization relationship might not observe the update as expected by the author. Compilers and CPUs can also reorder certain operations when permitted by the memory model.

### 11.1. Happens-Before

Happens-before is an ordering relationship guaranteeing that operations before a synchronization point are properly visible to operations after that point.

For instance, if task A writes data and publishes a message over a channel with synchronization guarantees, task B receiving the message can rely on the channel's contract to see the published data.

### 11.2. Visibility vs. Atomicity

- Visibility concerns whether an update from one task becomes visible to another task.
- Atomicity concerns whether an operation can be observed in an intermediate state.

A `volatile` field can support visibility per the platform's model, yet does not make a multi-step increment atomic. Conversely, an atomic increment ensures an atomic update yet does not automatically protect complex multi-field invariants.

### 11.3. DSL Abstractions

If the DSL exposes shared state, it must specify the memory model and valid synchronization mechanisms. If the DSL targets domain users who are not concurrency specialists, sharing mutable state can be restricted in favor of immutable values, task inputs/outputs, or channels.

## 12. Determinism and Result Ordering

A concurrent program can yield different results across runs if results depend on scheduler timing or update order.

### 12.1. Deterministic Execution

Deterministic execution means that given the same inputs and specified conditions, the program produces the same observable outcome. Some DSLs need determinism for reproducibility, auditing, or testing.

### 12.2. Completion Order vs. Output Order

Suppose `parallel_map` processes elements in input order:

~~~text
results = parallel_map([A, B, C]) {
    slow_transform(item)
}
~~~

Task B might finish before A. The DSL must specify whether `results` preserves input order or reflects completion order.

Two common policies:

- Ordered results: preserve source element order even when tasks finish out of order.
- Completion order: emit results immediately as tasks complete.

Ordered results are convenient for determinism, though completed results may have to be buffered while waiting for slower elements.

### 12.3. Races in Aggregations

If multiple tasks add into a shared variable, update order may be nondeterministic. With floating-point numbers, addition is not strictly associative due to rounding; changing order can produce small result discrepancies.

An alternative is each task producing its own subtotal and the runtime combining them via a reduction tree or fixed order. The reduction policy should be published if results must be reproducible.

### 12.4. Deterministic Scheduling

A runtime can offer a deterministic scheduling mode for debugging or replay. However, locking execution order can reduce performance and does not necessarily replay every external factor such as network latency.

### 12.5. Intentional Nondeterminism

Some applications accept nondeterministic completion order to maximize throughput. In such cases, the DSL should make explicit where results may be unordered and provide a way to request ordering when needed.

## 13. Async, Futures, and Promises

Async/await expresses asynchronous work using structures resembling sequential code.

### 13.1. Async Tasks

An async function returns an object representing a future result rather than returning the result immediately:

~~~text
async function load_customer(id) {
    return await customer_service.get(id)
}
~~~

Calling the function may start or create a task depending on DSL semantics. The specification must clarify whether work begins on call, on `await`, or when the scheduler claims the task.

### 13.2. Await

~~~text
let customer = await load_customer(customer_id)
~~~

`await` pauses the current task until the result is ready. A non-blocking runtime can free the thread to run other tasks.

### 13.3. Launching Multiple Futures

~~~text
let inventory = fetch_inventory()
let pricing = fetch_pricing()
let promotions = fetch_promotions()

let values = await all(inventory, pricing, promotions)
calculate_quote(values)
~~~

Tasks are launched before awaiting the combined result. `all` can complete when all succeed or fail according to defined policy.

### 13.4. Sequential Await vs. Concurrent Launch

If written as:

~~~text
let a = await fetch_a()
let b = await fetch_b()
~~~

and calls only start when awaited, the two operations may run sequentially. If calling starts the task immediately, they can progress concurrently even though awaited in sequence. This distinction must be stated explicitly in DSL semantics.

### 13.5. Future Composition

Futures can be combined using:

- `all`: wait for all.
- `any`: wait for the first task completing per criteria.
- `race`: return the first result per policy.
- `map`: transform the result when ready.
- `recover`: turn errors into fallback results.

Names and semantics differ across libraries. The DSL must specify whether remaining futures are cancelled or continue running when another future wins.

## 14. Structured Concurrency

Structured concurrency scopes child tasks to the lifetime of a parent task. The parent task typically cannot complete normally while child tasks remain active and unhandled.

Example:

~~~text
task "prepare-report" {
    parallel {
        load_orders()
        load_customers()
    }
    build_report()
}
~~~

The `parallel` block is a scope. When the scope exits, child tasks must have completed, failed, or been cancelled according to policy.

Benefits:

- Task lifetimes are easy to follow.
- Child task errors can propagate to the parent task.
- Cancellation can propagate down the task tree.
- Reduces orphaned tasks running after parent workflows finish.
- Simplifies resource management and cleanup.

### 14.1. Task Scopes

Each scope can hold child tasks, a cancellation token, a deadline, and an error policy. The scope finishes only when child tasks reach terminal states per contract.

### 14.2. Unstructured Tasks

A task launched and detached from the caller's scope can outlive the workflow that spawned it. This may be needed for background work, yet must be managed explicitly by a service or supervisor with a clear lifecycle.

### 14.3. Parent-Child Cancellation

When a parent task is cancelled, the runtime can propagate cancellation signals to child tasks. Child tasks must cooperate by checking cancellation or calling cancellation-aware APIs.

Cancellation does not guarantee every external operation stops. A network request may already have been processed by the server even if the client stops waiting.

## 15. Error Handling in Concurrent Tasks

When multiple tasks run concurrently, errors can arise in one or more branches. The DSL must define how outcomes are aggregated.

### 15.1. Fail-Fast

When one task fails, the scope marks failure and requests cancellation of remaining tasks:

~~~text
parallel fail_fast {
    load_orders()
    load_customers()
    load_products()
}
~~~

Fail-fast suits cases where the result is valid only if every branch succeeds. The runtime still needs to await or safely reclaim child tasks before exiting the scope.

### 15.2. Collect All Errors

Another scope awaits all tasks to finish and aggregates every error:

~~~text
parallel collect_errors {
    validate_customers()
    validate_orders()
    validate_products()
}
~~~

This helps when checks are independent and users need to see all issues in a single pass.

### 15.3. Partial Success

In batch processing, some partitions may succeed while others fail. The runtime can return a partial success status alongside per-partition results and errors.

An entire workflow should not be reported as succeeded if data was skipped without recording it. Final status must reflect actual completion.

### 15.4. Exception Aggregation

If multiple tasks fail, the runtime can retain the first error as the primary error and attach remaining errors, or return a structured collection. Errors from other tasks should not be dropped merely because one was detected first.

### 15.5. Retries

Retries can apply to transient failures, but must bound attempts and duration. If tasks have side effects, idempotency keys or pre-execution state checks are needed.

### 15.6. Cleanup

Tasks may need to close files, release locks, or return connections to pools on success, error, or cancellation. Cleanup should be guaranteed via `finally`, `defer`, or equivalent resource scopes.

## 16. Cancellation, Timeouts, and Deadlines

A concurrent task may need to stop before completing.

### 16.1. Cancellation

Cancellation is a request to stop work. It can come from users, parent tasks, timeouts, or system policies.

~~~text
let task = start long_operation()
cancel task
~~~

The runtime must define whether cancellation is cooperative or preemptive. Cooperative cancellation is generally safer: tasks check signals at appropriate points and stop themselves cleanly.

### 16.2. Timeouts

~~~text
let result = await fetch_data() timeout 5s
~~~

Timeouts cap wait time. When time expires, the future may be cancelled, or the caller receives a timeout while the background task continues. These two behaviors must be clearly distinguished.

### 16.3. Deadlines

A deadline is an absolute timestamp by which a task or scope must finish. Child tasks can inherit the same deadline or a share of remaining time budget.

### 16.4. Cancellation and Side Effects

Cancelling a task does not automatically undo operations already executed. If a task has written data or sent service requests, transactions, compensation, or idempotency are required to restore state.

### 16.5. Cleanup on Cancellation

The runtime should:

- Stop dispatching new work to cancelled tasks.
- Propagate cancellation to child tasks per policy.
- Close or release resources.
- Record `CANCELLED` separately from `FAILED`.
- Collect cleanup errors if any occur.

## 17. Backpressure and Queue Limits

In streaming pipelines, producers can generate data faster than consumers process it. Unbounded queues grow continually and can exhaust memory.

Backpressure is the mechanism throttling producer speed to match consumer intake capacity.

### 17.1. Bounded Queues

~~~text
channel events capacity 500
~~~

When the queue is full, `send` can wait, reject data, or apply a drop policy. The DSL must state this behavior clearly.

### 17.2. Policies When Full

- Block producer until space is available.
- Reject message and return an error.
- Drop newest.
- Drop oldest.
- Spill data to storage.
- Slow down or pause upstream.

Each policy affects data completeness and latency differently.

### 17.3. Demand-Based Flow

Consumers can request the number of elements they are ready to process. Producers emit data only per demand. This controls memory usage and makes data pacing explicit.

### 17.4. Buffering and Batching

Batching groups multiple elements to reduce overhead. Overly large batches raise latency and memory; overly small batches increase call counts and coordination costs.

### 17.5. Metrics

Observe queue depth, wait times, dropped message counts, throughput, consumer lag, and retry rates to detect ineffective backpressure.

## 18. Resources and Concurrency Limits

Concurrency consumes shared resources such as threads, connections, file handles, memory, CPU, and service quotas.

### 18.1. Resource Pools

A pool manages a finite number of resources:

~~~text
database_pool {
    max_connections 20
}
~~~

Tasks must acquire a connection before querying and return it afterward. Pools prevent opening unbounded connections.

### 18.2. Semaphores for Quotas

If an API allows at most ten concurrent requests, a semaphore can cap active requests.

### 18.3. CPU-Bound vs. I/O-Bound

CPU-bound tasks consume processing time; I/O-bound tasks mostly wait on devices or services. Appropriate worker counts differ. Adding too many workers for CPU-bound tasks may only increase context switching; I/O-bound tasks can benefit from many pending tasks if the runtime is non-blocking or has sufficient workers.

### 18.4. Resource Leaks

If a task is cancelled or fails without releasing connections, locks, or files, resources remain leaked. Over many runs, pools can exhaust even if individual workflows look small.

### 18.5. Admission Control

Admission control decides whether to accept additional tasks based on load and quotas. The runtime can reject, queue, or defer new tasks to protect the system.

## 19. Transactions and Consistency Under Concurrency

When multiple tasks update data concurrently, transactions and isolation levels affect outcomes.

### 19.1. Lost Updates

Two tasks read the same value, each computes a new value, and both write back. One write overwrites the other. This is a lost update.

### 19.2. Isolation

Databases provide different isolation levels such as read committed, repeatable read, or serializable. Each offers different guarantees regarding changes observable across transactions.

A DSL should not completely obscure isolation levels if users need to understand workflow consistency. Policies can be declarable or use documented defaults.

### 19.3. Optimistic Concurrency Control

An operation reads the current version and writes only if the version has not changed. On conflict, the task can re-read and retry per policy.

### 19.4. Serializable Workflows

A workflow may require outcomes equivalent to some serial order, even when executed concurrently. This is a strong guarantee and may require appropriate locks or transactions.

### 19.5. Distributed Transactions

When tasks update multiple independent services, a single ACID transaction usually cannot span the whole system. Sagas with compensating operations can be used, though compensation is not a perfect rollback.

### 19.6. Side-Effect Ordering

If two tasks send notifications or update resources, ordering can matter. The DSL must express dependencies when order is a business requirement rather than leaving it to arbitrary scheduler decisions.

## 20. Deterministic Reduction and Parallel Data Processing

A reduce operation aggregates results from multiple parts:

~~~text
total = parallel_reduce(amounts, sum)
~~~

For a reduction to be safely distributed, the combining operation generally needs associativity and an appropriate identity element. For bounded integers, overflow can break associativity in semantics. For floating-point numbers, rounding error can make combination order alter results.

### 20.1. Associative Operations

An associative operation satisfies:

~~~text
(a op b) op c = a op (b op c)
~~~

When this holds, the runtime can partition data, compute subtotals, and combine them in a tree.

### 20.2. Commutative Operations

A commutative operation satisfies:

~~~text
a op b = b op a
~~~

Commutativity reduces sensitivity to element order, yet does not replace associativity when the runtime regroups operations.

### 20.3. Order-Sensitive Aggregations

Operations like string concatenation, taking the first element, or building lists can depend on order. The runtime must preserve ordering or require users to pick aggregations with deterministic semantics.

### 20.4. Stable Partitioning

If the same key always routes to the same partition via a stable rule, the system can reduce communication and produce more consistent results. However, changing partition counts or hash strategies changes data placement; partition IDs should not serve as business identifiers.

## 21. Observability and Debugging Concurrency

Concurrency bugs are hard to reproduce because they depend on timing, load, and scheduler schedules. Task lifecycles and dependencies must be observable.

### 21.1. Task IDs and Parent IDs

Each task should have an ID; child tasks can retain a parent ID or scope ID. This groups events belonging to the same workflow.

### 21.2. Timelines

Timelines show when tasks were created, queued, started, waited, resumed, and finished. They separate actual execution time from scheduler or I/O wait time.

### 21.3. Trace Context

Context can propagate across asynchronous calls to correlate logs and traces between tasks. When tasks migrate across workers, trace context must still be preserved.

### 21.4. Metrics

Useful indicators:

- Running and waiting task counts.
- Queue depth and queue wait time.
- Task throughput.
- Duration by task type.
- Timeout, retry, and cancellation counts.
- Lock wait time and contention.
- Active connection counts.
- Tasks rejected due to quotas.

### 21.5. Race Detectors and Stress Testing

Some runtimes or tools can detect data races. Stress testing increases concurrency levels and repeats workloads to surface rare interleavings.

Not seeing a race in a single run does not prove a program is race-free. Combine analysis, ownership design, and testing.

### 21.6. Deterministic Replay

A runtime can record an event log detailed enough to replay an execution. Replay aids debugging, though it is challenging for systems relying on networks, wall-clock time, random sources, or external services. Relevant nondeterministic sources must be recorded or mocked.

## 22. Testing Concurrent DSLs

Concurrency testing must verify outputs as well as ordering guarantees, resource limits, cancellation, and failures.

### 22.1. Dependency Tests

Verify dependent tasks never start before dependency conditions are satisfied. Simultaneously, verify independent tasks can run without waiting for one another.

### 22.2. Concurrency Limit Tests

Use an active-task counter to confirm counts never exceed `max_parallelism` or configured quotas.

### 22.3. Race Condition Tests

Run many tasks updating data concurrently under load and check invariants. For shared state, verify locks, atomics, or ownership per design.

### 22.4. Ordering Tests

If the DSL promises input ordering, create tasks with varying completion times and confirm outputs match source order. If semantics use completion order, confirm consumers receive results under that policy.

### 22.5. Cancellation Tests

Cancel workflows while tasks are waiting on I/O, computing, or holding resources. Confirm child tasks receive proper signals, cleanup runs, and final states are recorded accurately.

### 22.6. Concurrent Failure Tests

Make multiple tasks fail closely together and verify:

- Which errors are retained.
- Whether remaining tasks are cancelled.
- Whether cleanup completes.
- Whether partial success is reported accurately.
- Whether retries cause duplicate side effects.

### 22.7. Deadlock and Starvation Tests

Test timeouts and instrumentation can detect overly long waits, lock cycles, or tasks starved by the scheduler.

### 22.8. Load and Backpressure Tests

Drive producers faster than consumers and verify queues do not grow unboundedly, data is handled per policy, and the system recovers once load subsides.

## 23. Implementing Task Concurrency in Java

Java provides abstractions such as `ExecutorService`, `Future`, `CompletableFuture`, `synchronized`, `Lock`, `Semaphore`, and other concurrency APIs. A DSL can map task constructs onto these abstractions.

### 23.1. ExecutorService

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

ExecutorService executor = Executors.newFixedThreadPool(4);

Future<String> orders = executor.submit(() -> loadOrders());
Future<String> customers = executor.submit(() -> loadCustomers());

String orderData = orders.get();
String customerData = customers.get();

buildReport(orderData, customerData);
executor.shutdown();
~~~

Both tasks are submitted before the caller retrieves results. The thread pool has up to four workers in this example. Illustrative code must handle exceptions, timeouts, and shutdown inside `finally` or appropriate resource management constructs.

### 23.2. CompletableFuture

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Orders> orders =
    CompletableFuture.supplyAsync(this::loadOrders);

CompletableFuture<Customers> customers =
    CompletableFuture.supplyAsync(this::loadCustomers);

CompletableFuture<Report> report =
    orders.thenCombine(customers, this::buildReport);

Report result = report.join();
~~~

`thenCombine` combines both results when both futures complete. Choose an appropriate executor and handle exceptional completion per application requirements.

### 23.3. State Synchronization

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger counter = new AtomicInteger();

Runnable work = counter::incrementAndGet;
~~~

`AtomicInteger` provides atomic increment operations for counters. It does not replace locks or transactions when invariants span multiple fields.

### 23.4. Semaphore

~~~java
import java.util.concurrent.Semaphore;

Semaphore permits = new Semaphore(5);

void query() throws InterruptedException {
    permits.acquire();
    try {
        queryDatabase();
    } finally {
        permits.release();
    }
}
~~~

This example limits simultaneous calls to five. Releasing inside `finally` prevents holding permits when a query throws an error.

### 23.5. Mapping from DSL

The compiler or runtime can map:

| DSL Construct | Potential Java Abstraction |
|---|---|
| Task | `Callable`, `Runnable`, or `CompletableFuture` |
| Parallel scope | `ExecutorService` or structured task scope |
| Await | `Future.get`, `join`, or equivalent async API |
| Channel | `BlockingQueue` or message abstraction |
| Semaphore | `Semaphore` |
| Atomic counter | `AtomicInteger`/`AtomicLong` |
| Lock scope | `Lock` with `try/finally` or `synchronized` |

These are implementation options, not mandatory mappings. DSL semantics must be specified independently so other backends can be supported.

## 24. Rules for Designing Concurrency Semantics in a DSL

When defining concurrency, answer these questions clearly:

1. Does a task call start immediately or only when awaited?
2. Do tasks run on threads, an event loop, a worker pool, or a distributed runtime?
3. Which scope owns child tasks?
4. When a scope exits, are still-running child tasks allowed to survive?
5. Does a dependency mean wait for completion, wait for success, or wait for data?
6. Is result order preserved or determined by completion order?
7. Can mutable state be shared across tasks?
8. Which synchronization mechanisms are supported?
9. When one task fails, do others continue, cancel, or get awaited?
10. How do timeouts and cancellation affect background tasks?
11. Are there caps on tasks, threads, queues, connections, and memory?
12. Do retries require idempotency?
13. How are side effects and transactions handled?
14. Within what scope does the runtime guarantee deterministic execution?
15. How do diagnostics and tracing correlate errors to tasks and source spans?

These questions should never be left to incidental backend behavior. If two backends execute the same DSL with differing semantics, programs can produce unpredictable outcomes.

## 25. Common Mistakes

### 25.1. Equating Concurrency with Parallelism

A runtime can manage many tasks on a single thread. Conversely, having multiple workers does not guarantee workloads are distributed effectively. Distinguish coordination models from true simultaneous execution.

### 25.2. Running Tasks Unboundedly

Launching unbounded tasks can exhaust threads, memory, connections, or quotas. Limit concurrency and queues.

### 25.3. Sharing Mutable State Without Rules

Multiple tasks reading and writing shared data can cause races. Favor immutable data, ownership, or message passing; if sharing is needed, define synchronization mechanisms.

### 25.4. Holding Locks Too Broadly

Holding locks for long durations or across I/O waits cuts concurrency and raises deadlock risk. Keep lock regions short and establish lock acquisition ordering.

### 25.5. Sequential Awaiting When Concurrency Was Intended

If tasks start only at `await` time, awaiting each call individually serializes work. Launch independent tasks first before awaiting combined results.

### 25.6. Failing to Manage Child Tasks

Orphaned tasks can keep writing data after a parent workflow has finished. Structured concurrency or a supervisor with a clear lifecycle manages this.

### 25.7. Cancelling Without Cleanup

Cancellation does not automatically free every resource or undo side effects. Design cleanup, transactions, or compensation.

### 25.8. Assuming Completion Order Equals Input Order

Fast tasks can finish ahead of earlier-launched tasks. If output order matters, the DSL must track indices or use ordered collections.

### 25.9. Ignoring Backpressure

Producers faster than consumers can cause unbounded queue growth. Use bounded buffers and explicit throttling policies.

### 25.10. Retrying Non-Idempotent Operations

Retrying a task that already submitted a payment or created a resource can duplicate side effects. Use idempotency keys, status checks, or compensation.

### 25.11. Not Measuring Wait Times

Measuring only execution duration hides how long tasks waited on schedulers, locks, or queues. Track timelines and metrics for every phase.

### 25.12. Treating One Passing Test as Proof of No Races

Rare interleavings may surface only under load or in different environments. Combine design analysis, stress tests, race detectors, and invariant checks.

## 26. Concurrency Design and Implementation Process

A practical process:

1. **Characterize the workload.** Distinguish CPU-bound, I/O-bound, batch, streaming, and distributed workflows.
2. **Model tasks.** Define work units, inputs, outputs, and lifecycles.
3. **Declare dependencies.** Build DAGs or appropriate dependency structures; detect invalid cycles.
4. **Select execution model.** Thread pool, event loop, actors, task scheduler, or distributed workers.
5. **Set limits.** Task counts, workers, queues, connections, memory, and quotas.
6. **Define ownership.** Specify which data is immutable, local, or shared.
7. **Define synchronization.** Choose locks, atomics, semaphores, channels, or transactions when needed.
8. **Specify ordering.** Define result order, reductions, and side effects.
9. **Design errors and cancellation.** Pick fail-fast, collect-errors, partial success, timeouts, and cleanup.
10. **Add backpressure.** Control data rates and buffer sizes.
11. **Add observability.** Task IDs, timelines, trace context, and metrics.
12. **Test concurrency.** Cover dependencies, races, ordering, cancellation, failures, deadlocks, and load.
13. **Verify semantics across backends.** Ensure backends uphold the same DSL concurrency contract.

Include in the DSL only the abstractions domain users genuinely need. A workflow language might need only tasks, dependencies, and parallel scopes; a systems-oriented DSL might also need channels, locks, or atomic operations.

## 27. Self-Assessment Questions

1. Distinguish concurrency and parallelism with an example.
2. Name common concurrent execution models and scenarios fitting each.
3. How does task-based concurrency differ from thread-based concurrency?
4. How do dependency graphs and DAGs help the scheduler identify ready tasks?
5. How do race conditions and data races differ?
6. Why can immutable data and ownership reduce concurrency bugs?
7. Distinguish mutexes, semaphores, atomic operations, barriers, and channels.
8. What are deadlock, livelock, and starvation?
9. How does happens-before relate to visibility?
10. How do ordered results differ from completion order?
11. How do Futures, Promises, async, and await help structure asynchronous work?
12. How does structured concurrency manage child tasks and cancellation?
13. When a task inside a parallel scope fails, what policies can a DSL apply?
14. What problem does backpressure solve in streaming pipelines?
15. Why do timeouts or cancellations not mean side effects have been undone?
16. What conditions allow parallel reductions to yield accurate, reproducible results?
17. Propose a concurrency model for a workflow that reads three independent sources, merges data, and writes a report; state dependencies, resource limits, and error policies.
