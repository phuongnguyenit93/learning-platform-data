# Waking Work When Data, Signals, or Resources Become Available

A unit of work cannot always run immediately when created. It may have to wait for incoming data, an event, a lock to be released, buffer space to free up, or an I/O operation to complete. When the wait condition changes, the runtime needs to make the work eligible to continue and the scheduler needs to place it back into the runnable state.

This process is commonly called a **wake-up**. Waking up does not mean the work immediately runs on the CPU; it usually only means the wait condition may have changed and the work needs to be checked or placed into a ready queue. The scheduler decides when and on which worker/CPU the work is executed.

This lesson belongs to the **Scheduling** chapter of **RUNTIME_FUNDAMENTALS**. Here, runtime refers to the runtime of programs and software in general, not tied to any single programming language. Examples include OS threads, user-level tasks, event loops, worker pools, processes, and devices; specific APIs depend on the platform.

## 1. Why Must Work Wait?

A unit of work may not yet be eligible to proceed:

- A socket has no data to read yet.
- A queue is empty and a consumer must wait for a message.
- A buffer is full and a producer must wait for a consumer to drain some data.
- A mutex is currently held by another thread.
- A file read or device request has not completed yet.
- A timer has not yet expired.
- A worker is busy and a task must wait for an execution resource.
- A process is waiting for a signal or state change from another process.

If work cannot make progress, the runtime can place it into a **waiting/blocked** state instead of letting it consume CPU continuously. When the condition changes, a notification or wake-up mechanism informs the runtime that the unit needs attention.

### 1.1. Waiting vs. Continuous Polling Loops

A simple yet often CPU-expensive approach is polling:

```text
while queue_is_empty():
    check_again()
process_next_item()
```

When no data is present, the CPU continuously performs checks. This can cause busy waiting, consume CPU cycles, and increase memory contention.

With a notification-based wait mechanism:

```text
while queue_is_empty():
    wait_for_notification()
process_next_item()
```

The runtime can run other workers while the consumer waits. When the producer publishes data and emits a notification, the consumer is woken up to re-check the condition.

Polling can still be appropriate in certain ultra-low-latency systems or when wait times are extremely short, but CPU usage, power, fairness, and contention must be measured and weighed.

## 2. Work States in the Waiting Lifecycle

A simple model:

| State | Meaning |
| --- | --- |
| Created | Work has been created but is not yet ready to run |
| Runnable/Ready | Eligible to run if the scheduler grants a CPU/worker |
| Running | Currently being executed |
| Waiting/Blocked | Waiting for data, an event, a lock, or a resource |
| Completed | Finished |
| Cancelled | Cancelled per protocol |
| Failed | Terminated due to an error |

A common state transition diagram:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Runnable: Ready to start
    Runnable --> Running: Scheduler dispatch
    Running --> Waiting: Wait on data/signal/resource
    Waiting --> Runnable: Condition may have changed
    Running --> Runnable: Preempt / yield
    Running --> Completed: Finished
    Running --> Failed: Unrecoverable error
    Waiting --> Cancelled: Cancellation accepted
    Runnable --> Cancelled: Cancelled before running
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

Waking up usually transitions work from **Waiting** to **Runnable**. Scheduler dispatch transitions it from Runnable to Running. These two steps can be separated in time because CPUs are busy running other work, or due to priorities, affinity, or worker limits.

## 3. What Can Wake Up Work?

Three common categories of sources:

### 3.1. Data Arrives

- A producer pushes a message into a queue.
- A socket receives new bytes.
- A pipe has data available to read.
- A buffer is filled with a complete record.
- A shared memory region is updated and publishes a READY state.

### 3.2. A Signal or Event Occurs

- A timer expires.
- A device raises an interrupt.
- An I/O operation reports completion.
- A process sends a signal/notification.
- A future/promise transitions to fulfilled or failed.
- A cancellation or shutdown event is broadcast.

### 3.3. A Resource Becomes Available

- A mutex is released.
- A semaphore gains a permit.
- A queue gains free space.
- A connection pool receives a returned connection.
- A worker pool has an idle worker.
- Memory or a slot in a ring buffer is freed.

A wake-up source only states that a condition may have changed. The work still needs to verify the actual condition before using the data or resource.

## 4. The Wait Condition Is the Source of Truth

A key principle is that **a notification does not replace the state or condition being waited upon**.

For example, a consumer waits for a queue to become non-empty. The true condition is that the queue contains at least one item. A notification only indicates that a producer may have just added data. It does not guarantee that the data is still there when the consumer runs, that only one consumer is waiting, or that the queue holds exactly one item.

Another consumer may take the item first; the queue may become empty again. Therefore, after waking up, the consumer must re-check the predicate—the expression describing the condition required to proceed.

### 4.1. Predicate-Based Waiting

Conceptual pattern:

```text
lock(queue_mutex)
while queue_is_empty():
    condition_wait(queue_changed, queue_mutex)
item = queue_pop()
unlock(queue_mutex)
process(item)
```

The `while` loop is intentional. When the wait returns, the consumer re-checks the condition under the same synchronization mechanism protecting the queue. If the queue is still empty, it continues waiting.

Do not write logic as if each wake-up strictly corresponds to one item. Notifications can be coalesced, multiple consumers can race for the same data, and some primitives permit wake-ups unrelated to the awaited condition.

## 5. Condition Variables: Waiting for a Predicate to Change

A **condition variable** is a synchronization primitive that allows one or more threads to wait until a condition may have changed. It is usually paired with a mutex protecting the state.

Conceptual operations:

- **wait:** atomically registers the wait and releases the mutex per the primitive's semantics; when woken up, reacquires the mutex before returning control to the caller.
- **signal/notify_one:** wakes one eligible waiter.
- **broadcast/notify_all:** wakes all waiters waiting on the condition.

### 5.1. Why Must Wait Coordinate Atomically with Releasing the Lock?

If a program releases the mutex first and only then registers to wait, a lost wake-up can occur:

1. Consumer checks that the queue is empty.
2. Consumer releases the mutex.
3. Producer adds data and emits a notification.
4. No waiter is registered yet, so the notification is not remembered.
5. Consumer then begins waiting and may sleep even though the queue already has data.

Standard condition variables resolve this race window by coordinating mutex release and entering the wait state according to the primitive's contract. The caller must still check the predicate in a loop.

### 5.2. Producer-Consumer Pseudocode

```text
Shared:
    queue
    mutex
    not_empty

Producer:
    item = create_item()
    lock(mutex)
    queue.push(item)
    signal(not_empty)
    unlock(mutex)

Consumer:
    lock(mutex)
    while queue.empty():
        wait(not_empty, mutex)
    item = queue.pop()
    unlock(mutex)
    process(item)
```

This pseudocode illustrates the basic pattern. You must follow the contract of your platform's condition variable, especially the ordering of predicate updates, locking, and notifications.

### 5.3. Why Use `while` Instead of `if`?

A waiter may wake up while the predicate is no longer true:

- Another consumer already took the data first.
- The primitive allows spurious wake-ups.
- A notification only signals that state may have changed, without guaranteeing the condition still holds.
- Another event altered the predicate before the waiter reacquired the mutex.

Therefore, the waiter must re-check the predicate after acquiring the lock.

## 6. Lost Wake-Ups and Spurious Wake-Ups

These two phenomena are frequently confused:

### 6.1. Lost Wake-Up

A **lost wake-up** occurs when a wake-up event happens during a window in which no valid waiter receives or records it, causing work to sleep even though the condition is already satisfied.

The typical root cause is failing to coordinate predicate checking, lock release, and wait registration properly.

### 6.2. Spurious Wake-Up

A **spurious wake-up** occurs when a waiter wakes up without a corresponding notification or even while the predicate remains false, as permitted by primitive/platform semantics.

Spurious wake-ups are not program bugs as long as the caller obeys the contract by re-checking the predicate. A wait loop is the logical safeguard.

### 6.3. Comparison Table

| Phenomenon | What Happens? | Prevention/Handling |
| --- | --- | --- |
| Lost wake-up | Notification occurs before waiter registers wait and is not remembered | Use wait primitives that coordinate atomically with lock/predicate; design durable state |
| Spurious wake-up | Waiter wakes up even though condition is false | Always re-check the predicate in a loop |
| Excess wake-ups | Many waiters wake up yet fewer resources exist than waiters | Each waiter re-checks condition; choose notify_one/all appropriately |
| Coalesced notifications | Multiple changes are represented by a single signal | Inspect state/queue/counter to process all remaining work |

## 7. Semaphores: Waking Based on Permit Counts

A **semaphore** maintains a permit counter. A wait/acquire operation consumes a permit; if none are available, the caller must wait. A post/release operation adds a permit and may wake a waiter.

Semaphores fit when the condition to represent is a count of resources or events:

- Available slots in a buffer.
- Items ready to be popped from a queue.
- Available connections in a pool.
- Completed tasks needing processing.

Example of a bounded queue with N slots:

```text
Producer:
    empty_slots.acquire()
    lock(queue_mutex)
    queue.push(item)
    unlock(queue_mutex)
    full_slots.release()

Consumer:
    full_slots.acquire()
    lock(queue_mutex)
    item = queue.pop()
    unlock(queue_mutex)
    empty_slots.release()
    process(item)
```

Semaphores and condition variables are not the same:

- A semaphore has a permit counter; a release can be recorded even when no waiter is present yet.
- A condition variable is not an event counter; notifications generally do not accumulate as permits when no waiter exists.
- Condition variables are typically used with a predicate protected by a mutex.
- Semaphores can directly represent resource counts, though data structures still need protection when multiple operations are involved.

Choose the primitive based on the semantics of the state you need to represent, not just because a primitive happens to have "signal" in its name.

## 8. Event Loops and Wake-Ups via I/O Events

An **event loop** usually waits on multiple event sources instead of dedicating a separate thread per connection. When the OS reports that a socket or handle is ready, the event loop queues the corresponding handler for execution.

General flow:

```mermaid
flowchart TD
    A["Event loop waits on event sources"] --> B["OS/runtime reports event"]
    B --> C["Identify handle and event type"]
    C --> D["Enqueue handler/task into ready queue"]
    D --> E["Scheduler selects handler"]
    E --> F["Read/write or process state"]
    F --> G{"More immediate work possible?"}
    G -->|Yes| F
    G -->|No, need to wait again| A
```

### 8.1. Readiness Notification

A readiness notification signals that an operation on a handle can proceed without prolonged blocking—for example, a socket has data to read or capacity to write more bytes. It does not necessarily mean an entire message has arrived.

After being notified of readiness, the handler must perform I/O in non-blocking mode and check the result. Data may arrive only partially; the operation may return would-block if state changed before the handler ran.

### 8.2. Completion Notification

A completion notification signals that an asynchronous operation has finished or produced a result. For instance, a previously submitted read request may complete and return the number of bytes read or an error.

Readiness vs. completion:

| Model | What Does the Notification Say? | Next Action |
| --- | --- | --- |
| Readiness | The handle may be ready for an I/O operation | Handler performs the operation and checks the result |
| Completion | The I/O operation has been executed and has a result | Handler retrieves the completion result and continues |

Do not treat completion as readiness or vice versa. The API model determines who performs the I/O and when buffers can be reused.

### 8.3. Level-Triggered and Edge-Triggered

Some event APIs provide two notification modes:

- **Level-triggered:** the event continues to be reported as long as the ready condition remains true. If a handler does not read all available data, the next wait may continue receiving notifications.
- **Edge-triggered:** notifications focus on the transition from not-ready to ready. Handlers typically must drain until the operation returns a not-ready status (such as would-block) to avoid missing remaining data.

Edge-triggered mode can reduce notification counts, but requires handlers to adhere more strictly to protocol rules. Details depend on the API; not all platforms use identical terminology or semantics.

## 9. Interrupts and Deferred Work

In hardware systems, devices can raise an **interrupt** to signal events such as arriving data, DMA completion, or timer expiration.

Interrupt handlers usually need to execute quickly:

1. Identify the interrupt source.
2. Capture minimal required information or record state.
3. Clear/acknowledge the interrupt condition per device rules.
4. Schedule deferred work or wake a worker to perform heavy processing.

Long work, blockable locks, or slow I/O should not run directly in interrupt context if the platform forbids it. Some systems use bottom halves, tasklets, work queues, deferred procedure calls, or worker threads to process the remaining work.

General control flow:

```text
Device raises interrupt
        |
        v
Interrupt handler records event
        |
        v
Mark work to process / wake worker
        |
        v
Scheduler runs worker
        |
        v
Process data and update state
```

An interrupt is an event source; it does not directly decide which worker runs next. Waking and scheduling still follow system mechanisms.

## 10. Waking When a Resource Is Returned

Work may wait not for data, but for permission to use a resource.

For example, a connection pool has a limit of 20 connections. When all 20 connections are checked out, new requests must wait. When a request returns a connection, the pool can wake a waiter.

```mermaid
sequenceDiagram
    participant A as Request A
    participant P as Connection pool
    participant B as Waiting Request B
    A->>P: Return connection
    P->>P: Mark connection available
    P-->>B: Wake waiter
    B->>P: Check and acquire connection
    P-->>B: Grant resource if still available
```

Waking does not necessarily transfer ownership of the resource immediately. Another waiter might claim the connection first; the resource might be revoked or become unsuitable. Therefore, acquiring the resource must still confirm ownership atomically.

### 10.1. Do Not Wake Before Publishing State

Conceptually safe order:

1. Update resource state to available or push the item into the queue.
2. Publish the update using an appropriate synchronization mechanism.
3. Emit the notification / wake the waiter.

If you wake before the state is published, the waiter may run, check, and still see the resource unavailable. It might then go back to sleep and miss the update if the protocol is flawed.

### 10.2. Reservation and Fairness

Some pools mark a resource as reserved for a specific waiter before waking it. This reduces contention, though it requires handling cases where the waiter is cancelled or fails to claim the resource.

If you simply wake every waiter at once, waiters race for the resource. That can create contention and cause certain waiters to lose repeatedly. Pools need fairness policies, FIFO queues, priorities, or reservations aligned with system goals.

## 11. Notify One, Notify All, and Thundering Herd

When a condition changes, the runtime must decide how many waiters to wake.

- **Notify one:** wakes one waiter. Appropriate when one new item or permit satisfies only one unit of work.
- **Notify all:** wakes all waiters. Appropriate when a change may satisfy multiple waiters at once or when broadcasting a shutdown state.

If too many waiters are woken when few resources exist, all of them may run, contend on locks, check predicates, and go back to waiting. This is a **thundering herd**.

Consequences:

- Increased context switches.
- Increased contention on mutexes/queues.
- Increased CPU usage as many waiters wake up without accomplishing useful work.
- Higher latency for the work that actually can make progress.

Mitigations:

- Use `notify_one` when one resource satisfies one waiter.
- Partition waiters by event or resource type.
- Use reservations/queues to grant ownership orderly.
- Batch notifications when multiple items are pushed into a queue.
- Avoid broadcasting on every minor update unless needed.
- Still require waiters to check predicates because even `notify_one` does not guarantee the condition still holds when the waiter runs.

## 12. Coalescing Notifications and Processing Multiple Events

Some systems intentionally coalesce multiple updates into a single notification to reduce wake-up overhead. For example, a producer pushes 100 items into a queue yet sends only one "queue non-empty" signal.

This works well if the consumer, upon waking, processes all available items or drains the queue until empty/would-block.

Do not assume one notification equals one unit of work. Distinguish between:

- **Event counter:** number of times events were recorded.
- **State notification:** signals that state changed; the receiver reads the latest state.
- **Message queue:** each message is a distinct unit of data per queue contract.
- **Completion queue:** each entry corresponds to one completion record.

If event counts matter, use a counter or queue capable of storing counts or records. If the notification is only a wake-up signal, the state/queue itself is the source of truth.

## 13. Timers, Timeouts, and Deadlines

Timers can wake work when a deadline expires:

- Retrying after a backoff interval.
- Expiring a socket or lock wait.
- Flushing buffers periodically.
- Triggering heartbeats.
- Enforcing a request deadline.

A timeout does not necessarily mean the background operation has stopped. For instance, a caller times out waiting for I/O; the operation may still be running and complete later. You must clearly define whether a timeout merely ends the wait or also cancels the underlying work.

### 13.1. Timeouts in a Wait Loop

```text
deadline = monotonic_now() + timeout
lock(mutex)
while not predicate():
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        unlock(mutex)
        return TIMEOUT
    condition_wait_for(condition, mutex, remaining)
unlock(mutex)
return READY
```

Use a monotonic clock for relative durations if supported by the platform; wall-clock time can jump forward or backward. After every wake-up, recompute the remaining duration and check the predicate.

### 13.2. Deadlines and Priorities

If work has a deadline, the scheduler can use the deadline for ordering or prioritization. However, timely wake-up does not guarantee completion before the deadline: it still depends on run-queue wait time, CPU contention, I/O, locks, and processing time.

## 14. Cancellation and Shutdown While Waiting

Work can be cancelled while waiting for data or resources. The runtime must ensure waiters have a way to detect cancellation requests:

- Wake waiters when the cancellation flag changes.
- Combine a cancellation token with events/conditions.
- Use timeouts or close handles to unblock waiting operations.
- On shutdown, wake all waiting workers so they can exit their loops.

Pseudocode:

```text
while not shutdown_requested:
    lock(mutex)
    while queue.empty() and not shutdown_requested:
        wait(queue_changed, mutex)
    if shutdown_requested:
        unlock(mutex)
        break
    item = queue.pop()
    unlock(mutex)
    process(item)
cleanup()
```

Shutdown must update the predicate under synchronization and wake the waiters. Simply setting a stop flag without waking workers sleeping indefinitely may prevent workers from ever checking the flag.

If an operation has already been submitted to the OS or a device, cancellation may only be a cancellation request; the completion/cancellation result may arrive later. Buffers and object lifetimes must be managed until no party is using them anymore.

## 15. What Does the Scheduler Do After Work Is Woken Up?

After a wake-up, work is usually placed into a run queue or ready queue. The scheduler can:

1. Choose a target worker/CPU.
2. Enqueue the work into the runnable queue.
3. Consider priority, deadlines, affinity, and fairness.
4. Preempt currently running work if policy permits.
5. Dispatch the work once an eligible worker/CPU becomes free.

### 15.1. Wake-Up Does Not Mean Immediate Execution

A unit of work can be runnable yet not running because:

- CPUs are busy.
- The worker pool has reached its limit.
- Higher-priority work exists.
- Affinity restricts which CPUs it may run on.
- The scheduler is load balancing or performing work stealing.
- The runtime enforces a concurrency limit on active tasks.

Therefore, measure **wake-up latency** and **run-queue delay** separately when investigating slow responses.

### 15.2. Local Queues and Work Stealing

A runtime with multiple workers can maintain a separate run queue per worker. When a worker becomes idle, it can pull work from a shared queue or steal work from another worker.

Wake-ups can target sleeping workers. Waking the wrong worker or too many workers can create unnecessary migrations and contention. Some runtimes try to wake a worker close to the data or most capable of picking up the work quickly.

### 15.3. Priority Inversion

If a waiter has high priority yet a resource is held by low-priority work, waking up does not resolve the bottleneck. This situation can lead to **priority inversion**. Some systems use priority inheritance or ceiling protocols to mitigate the issue, though appropriate primitives and policies are required.

## 16. Example: Consumer Waiting for Data in an Order-Processing Service

Suppose an API pushes order-creation requests into a queue, while order-processing workers pull items from the queue.

### 16.1. When the Queue Is Empty

A worker checks the empty-queue predicate, registers to wait on a condition/semaphore, and yields the CPU. It does not continuously poll the queue.

### 16.2. When the API Pushes a New Request

The API writes the message into the queue under a lock or via a synchronized queue primitive. After publishing the data, the API emits a notification. A waiting worker is woken up and placed into the ready queue.

### 16.3. When the Worker Runs

The worker acquires the lock or permit, checks the queue, and pops an item. If multiple items exist, the worker may drain a batch before waiting again. If another consumer already claimed the item, the worker checks the predicate and resumes waiting.

### 16.4. On Shutdown

The service sets the shutdown state and broadcasts/notifies to wake workers. Workers check the state, finish or reject remaining work per policy, release resources, and exit.

```mermaid
sequenceDiagram
    participant API as API producer
    participant Q as Work queue
    participant W as Worker
    participant S as Scheduler
    W->>Q: Check queue
    Q-->>W: Empty
    W->>W: Register wait and block
    API->>Q: Write message
    API->>Q: Publish state / notify
    Q-->>S: Worker becomes runnable
    S-->>W: Dispatch when worker/CPU available
    W->>Q: Check predicate and pop item
    W->>W: Process order
```

## 17. Measuring and Diagnosing Wake-Ups

Useful metrics:

| Metric | Meaning |
| --- | --- |
| Wait duration | Time work spends in the waiting state |
| Wake-up count | Number of times work is woken up |
| Ineffective wake-ups | Number of wake-ups where the predicate is not satisfied, if measurable |
| Wake-up-to-run latency | Time from notification until the work actually runs |
| Run-queue delay | Time runnable without yet being dispatched |
| Queue depth | Number of work items waiting to be processed |
| Resource contention | Wait counts on locks, permits, connections, or slots |
| Context switch rate | Frequency of switching execution units |
| Thundering-herd activity | Number of waiters waking up without receiving a resource/work |
| Timeout/cancellation count | Number of waits ending via timeout or cancellation |

### 17.1. Symptoms and Possible Causes

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Worker sleeps despite data in queue | Lost wake-up or unsynchronized predicate/notify | Check update ordering, locks, and wait registration |
| Worker wakes repeatedly with no work | Spurious wake-ups, redundant notifies, or wrong predicate | Count ineffective wake-ups and check predicate loop |
| CPU spikes despite low workload | Busy polling or thundering herd | Check wait primitives, `notify_all`, and worker count |
| Data arrives yet processing is slow | Long run queue or scarce workers | Measure wake-up-to-run latency, queue depth, CPU saturation |
| Some waiters wait too long | Starvation, fairness, or priority policy | Check queue ordering, priority inversion, and reservations |
| Shutdown does not finish | Workers waiting without being woken | Check shutdown predicate and broadcast |
| Resource granted twice | Non-atomic acquire or check-before-reserve | Check ownership transitions and locks/atomics |
| I/O events missed | Wrong readiness/completion contract or edge-trigger handling | Check drain-to-would-block, completion lifecycle, and re-arming |

### 17.2. Investigation Procedure

1. Identify the true condition the work is waiting on.
2. Identify who mutates the condition and who emits the notification.
3. Verify ordering: state update, publication, notification, and wait registration.
4. Confirm waiters always re-check the predicate after wake-up.
5. Measure time from condition change to notification.
6. Measure time from notification to runnable, and from runnable to running.
7. Compare how many waiters are woken versus actual available work/resources.
8. Test under concurrency, timeouts, cancellation, and shutdown.

## 18. Safe Design Principles

- **State is the source of truth:** notifications only signal that state should be re-checked.
- **Publish before waking:** update data and predicates under synchronization before notifying.
- **Predicate-based waiting:** always verify conditions inside a loop.
- **Register waits without lost-event windows:** use primitives that coordinate checks, lock release, and waiting properly.
- **Wake an appropriate number of waiters:** `notify_one` when one item/permit serves one job; `notify_all` when all waiters must observe a shared change.
- **Acquires must be atomic:** waking does not automatically grant resource ownership.
- **Support timeouts and cancellation:** prevent waiters from hanging indefinitely if a condition never arrives.
- **Wake waiters on shutdown:** ensure sleeping workers can observe stop requests.
- **Distinguish readiness and completion:** handle I/O according to the exact API contract.
- **Measure wake-up latency and run-queue delay separately:** pinpoint the exact layer causing slowdowns.

## 19. Common Misconceptions

**“Notify means the work immediately runs.”** False. Notify usually only makes work runnable; the scheduler decides when to dispatch it.

**“One notify corresponds to one item.”** Not necessarily. Notifications can be coalesced or merely indicate state changed; the queue/counter tells the item count.

**“Condition variables remember notifications if no waiter is present.”** Typically false. A condition variable is not a semaphore; the predicate must live in shared state and waits must coordinate with a mutex.

**“Wait returning means the condition is definitely true.”** False. Spurious wake-ups can occur or another waiter may have claimed the resource first.

**“Notify all is always safer than notify one.”** False. It can trigger thundering herds and contention when little new work exists.

**“Lost wake-ups can be fixed by notifying an extra time.”** Not a durable fix. You must fix the protocol among the predicate, wait registration, and notification.

**“Interrupt handlers should do all the work.”** Not necessarily. Heavy work is usually deferred to deferred work/workers to keep interrupt handling brief.

**“Timeout means the background operation was cancelled.”** False. A timeout may only end the caller's wait; background operations need their own cancellation protocol.

## 20. Self-Check

**Question 1.** A worker is waiting on an empty queue. The producer adds one item and notifies. Can the woken worker safely assume the queue definitely still has an item?

**Answer:** No. Another consumer might take the item first or state might change. The worker must re-check the predicate under appropriate synchronization.

**Question 2.** Why are condition variables typically used with a mutex and a `while` loop?

**Answer:** The mutex protects the predicate and atomically coordinates lock release/wait registration; the `while` loop handles spurious wake-ups and cases where the condition no longer holds when the waiter runs.

**Question 3.** What is the main difference between a semaphore and a condition variable?

**Answer:** A semaphore has an accumulative permit counter; a condition variable only signals that a predicate may have changed and typically does not retain notifications when no waiter is waiting.

**Question 4.** Wake-up latency is low yet requests are still slow. What else should be checked?

**Answer:** Run-queue delay, worker availability, CPU saturation, priorities, lock contention, and processing time after dispatch.

**Question 5.** When a queue receives 100 items, must 100 notifications necessarily be sent?

**Answer:** Not necessarily. Notifications can be coalesced if consumers check/drain the queue per protocol upon waking; if exact event counts are required, use a queue or counter.

**Question 6.** Why must shutdown wake workers that are waiting indefinitely?

**Answer:** If a worker only checks the shutdown flag after `wait` returns, it could sleep forever. You must update the predicate and emit a notification so workers wake up, check it, and exit.

**Question 7.** Is a readiness notification the same as a completion notification?

**Answer:** No. Readiness reports that an operation can proceed; completion reports that an operation has finished and has a result. How the handler proceeds depends on the API contract.

**Key takeaway:** When data, signals, or resources change, the runtime uses notifications to move waiting work back to a runnable state. **The predicate is the source of truth; wake-up only asks to re-check.** You must coordinate state publication and wait registration in the right order, handle lost/spurious wake-ups, choose `notify_one`/`notify_all` sensibly, and distinguish wake-up from scheduler dispatch. These principles help event loops, worker pools, threads, and processes coordinate safely in program/software runtimes in general.
