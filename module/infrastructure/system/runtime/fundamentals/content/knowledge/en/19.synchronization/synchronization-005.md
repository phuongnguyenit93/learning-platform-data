# Synchronization Events, Barriers, and Waiting for a Group to Complete

In concurrent systems, a task often must wait for a condition before continuing: data is ready, a component has finished initializing, a group of workers has completed its work, or all subtasks have finished. Using a continuous polling loop can waste CPU; signaling under the wrong protocol can leave tasks waiting forever or proceeding before the condition actually holds.

Runtimes offer several coordination mechanisms such as **events**, **condition variables**, **latches**, **barriers**, **joins**, and **wait-for-all**. Their purposes overlap yet their semantics differ: some remember a signaled state, some only emit transient notifications, some count completions, and some require a group to reach a synchronization point together.

This lesson belongs to the **Synchronization** chapter of **RUNTIME_FUNDAMENTALS**: exploring the runtime of programs and software in general, independent of any specific programming language. The focus is understanding each primitive's contract, avoiding lost signals, and coordinating multiple execution units within a process or system.

## Learning Objectives

After this lesson, learners can:

1. Explain synchronization events and distinguish stored state from transient notifications.
2. Distinguish events, condition variables, semaphores, latches, and barriers.
3. Describe predicate-based waiting and why predicates must be rechecked after waking.
4. Explain phase-based barriers, participant counts, and behavior when a participant fails to arrive.
5. Distinguish waiting for one task, waiting for any of several tasks, and waiting for all tasks to complete.
6. Analyze memory visibility and happens-before relationships established by synchronization primitives.
7. Design timeouts, cancellation, and error handling to prevent infinite waits.
8. Identify deadlocks, lost wakeups, spurious wakeups, and barrier participant mismatches.
9. Choose appropriate primitives for initialization, producer-consumer, worker groups, and pipelines.
10. Build tests covering completion, failure, cancellation, and shutdown paths.

## 1. Why Are Wait and Signal Primitives Needed?

An execution unit cannot always proceed immediately. For example:

- A consumer needs to wait for a producer to enqueue data.
- A thread needs to wait for another worker to finish loading configuration.
- A group of workers must complete a phase together before starting the next phase.
- A parent task must wait for child tasks before returning a result.
- Shutdown logic must wait for active borrowers and running callbacks to finish.
- An asynchronous I/O operation must wake its continuation once results are ready.

Polling can solve this:

```text
while not condition_is_true():
    check again after an interval
```

However, polling has drawbacks:
- Burns CPU checking even when the condition has not changed.
- Introduces latency dependent on the polling period.
- Many polling tasks can generate unnecessary load.
- The window between check and action can still contain races.
- Hard to coordinate accurately when waiting on multiple conditions.

Synchronization primitives allow a task to enter a waiting state and be woken when an appropriate event or condition occurs. The scheduler can allocate CPU to other tasks while a task waits.

### 1.1. Basic Pattern: Wait and Signal

A conceptual model has two roles:

- **Waiter:** checks the condition; if unsatisfied, waits.
- **Signaler:** changes state or announces that the condition may have changed.

```mermaid
sequenceDiagram
    participant W as Waiter
    participant S as Sync state
    participant P as Signaler
    W->>S: Check condition
    S-->>W: Condition not met
    W->>S: Register wait
    P->>S: Update state
    P->>S: Emit signal
    S-->>W: Wake waiter
    W->>S: Recheck condition
    S-->>W: Condition met
    W->>W: Continue work
```

A crucial point is that a signal typically means "recheck the state," not necessarily that the business condition is guaranteed to remain true when the waiter resumes.

## 2. Synchronization Events

An **event** is a primitive representing a state or occurrence that one or more execution units can wait on. An event API typically provides operations equivalent to:
- Create an event in an unsignaled state.
- Set/signal to indicate the event.
- Wait for the signaled state.
- Reset to return the event to an unsignaled state, if resetting is supported.

Exact semantics differ across runtimes and operating systems. Check whether the event stores state or only notifies, wakes one or many waiters, and coalesces or counts signals.

### 2.1. Stateful Events vs. Transient Notifications

A **stateful event** retains its set state. If signaling happens before a waiter begins waiting, a later waiter can still observe the signaled state. This property helps prevent missed signals in certain protocols.

A **stateless notification** informs only waiters already waiting at the moment it fires. If no waiters exist, the notification may not be remembered. Condition variables generally have such notification semantics; the condition state must be stored separately in a predicate.

Never assume every API named "event" shares identical semantics.

### 2.2. Manual-Reset Events

In the common manual-reset model:
- Setting the event transitions it to signaled.
- All current waiters can be woken.
- Later waiters can pass right through while the event stays signaled.
- The event returns to nonsignaled only when a component explicitly calls reset.

This suits signals like "initialization ready" or "system shutdown started," where multiple parties observe the same state.

```mermaid
flowchart TD
    A["Event: nonsignaled"] --> B["Set"]
    B --> C["Event: signaled"]
    C --> D["Wake multiple waiters"]
    C --> E["Later waiters pass through"]
    D --> F["Remain signaled"]
    E --> F
    F --> G["Reset"]
    G --> A
```

Resetting too early can leave waiters that have not yet observed the signal waiting. Thus, reset authority and timing must belong to a clear ownership protocol.

### 2.3. Auto-Reset Events

In the common auto-reset model:
- Set transitions the event to signaled.
- One waiter is woken or one wait is satisfied.
- Once a waiter consumes the signal, the event automatically returns to nonsignaled.
- If no waiter is present, the signaled state may remain latched for one future waiter.

Many auto-reset APIs coalesce multiple sets into a single signaled state rather than counting each set. Consequently, an auto-reset event is not automatically equivalent to a counting semaphore or message queue.

```mermaid
sequenceDiagram
    participant P as Producer
    participant E as Auto-reset event
    participant W1 as Waiter 1
    participant W2 as Waiter 2
    P->>E: Set
    E-->>W1: Wake one waiter
    Note over E: Automatically returns nonsignaled
    P->>E: Set again
    E-->>W2: Another waiter can receive signal
```

If a producer fires multiple signals while the event is already signaled, some sets may be coalesced. If exact item or permit counts must be preserved, use a queue or counting semaphore.

### 2.4. One-Shot vs. Reusable Events

A one-shot event marks a single milestone, such as "initialization complete." A reusable event can be reset and reused across phases. Reuse increases the risk of an old waiter mistaking a new phase's signal or resetting at the wrong time.

Generation/epoch numbers can distinguish phases:
- Each phase has a generation.
- Waiters wait for a specific generation.
- Signaler publishes the new generation.
- Waiters proceed only upon observing the matching generation.

This is especially helpful when the same synchronization object is reused repeatedly.

## 3. Condition Variables and Predicates

A **condition variable** lets a task sleep until notified that a condition may have changed. The condition variable itself usually stores no business condition; the condition is represented by one or more state variables protected by a mutex or equivalent synchronization protocol.

For example, whether a queue has data is a predicate; the condition variable merely lets waiters sleep and wake when a producer modifies the queue.

### 3.1. Waiting on a Predicate in a Loop

Standard pattern:

```text
lock(mutex)

while not predicate():
    wait(condition, mutex)

consume_or_update_state()

unlock(mutex)
```

Wait typically performs two steps under an atomic protocol:
1. Places the waiter into the waiting state.
2. Releases the mutex so a signaler can update state.

Upon waking, the waiter reacquires the mutex and rechecks the predicate. A loop is required because:
- Spurious wakeups may occur.
- Another waiter may consume the resource first.
- A signal may indicate only that state changed, not guarantee the predicate remains true.
- Multiple waiters may wake simultaneously when only one can consume an item.

### 3.2. Lost Wakeups

A lost wakeup occurs when a waiter sees the condition as false, a signaler updates the condition and signals, and the waiter starts waiting only after the signal has passed. If the protocol does not safely tie predicate checking to wait registration, the waiter may sleep forever even though the condition is true.

```mermaid
sequenceDiagram
    participant W as Waiter
    participant P as Producer
    participant Q as Queue
    W->>Q: Check queue empty
    Q-->>W: Empty
    P->>Q: Add item
    P->>W: Signal before waiter sleeps
    W->>W: Begin wait
    Note over W: May sleep despite queue having an item
```

Using a shared mutex to protect the predicate and the wait operation under the condition variable contract closes this race window. Calling signal alone without coordinating with state/predicate is insufficient.

### 3.3. Spurious Wakeups

Some condition variables allow waiters to wake without a corresponding signal or while the business condition remains unsatisfied. This is why `while` must be used instead of `if`.

Never treat waking up as proof that an item is in the queue, a lock is free, or work has finished. Only the predicate checked under the synchronization protocol determines whether the waiter can proceed.

### 3.4. Signal One Waiter or Broadcast?

Depending on the situation:
- Signal/notify-one typically wakes one waiter.
- Broadcast/notify-all wakes multiple waiters so each checks the predicate.

Notify-one fits when a new item needs only one consumer. Notify-all fits when a state change affects multiple waiters, such as shutdown or a global condition. Overusing broadcast can trigger a thundering herd: many waiters wake, contend for the mutex, and most return to sleep.

### 3.5. A Condition Variable Is Not a Queue

If each event or item must be stored, use a queue or counting structure. A condition variable is solely a wait coordination mechanism; it stores no payload and does not guarantee a 1-to-1 match between notifies and executions.

## 4. Semaphores and Permit Counters

A **semaphore** manages a permit counter. Wait/acquire decrements permits if available; otherwise the caller waits. Signal/release increments permits and can wake a waiter.

Semaphores generally fit when limiting concurrent operations or counting available work units/resources.

### 4.1. Counting Semaphores

For a pool with at most N slots:
- Initialize the semaphore with N permits.
- Each worker acquires before using a slot.
- Worker releases when returning the slot.
- If permits are exhausted, workers wait.

```mermaid
flowchart TD
    A["Semaphore: N permits"] --> B["Worker acquire"]
    B --> C{"Permits left?"}
    C -->|Yes| D["Decrement permit and use slot"]
    C -->|No| E["Wait"]
    D --> F["Complete, release"]
    F --> A
    E --> F
```

Counting semaphores maintain a permit count, unlike boolean events which usually represent only signaled/nonsignaled. Still, a semaphore does not identify which specific resource is granted; callers must manage slots or items separately.

### 4.2. Binary Semaphores and Events

A binary semaphore restricts its counter to two logical states, yet waiter and ownership semantics can differ from events or mutexes. Some binary semaphores lack ownership; one task can release a permit acquired by another. Mutexes usually have stricter owner rules.

Choose primitives by required contract, not just because both have wait and signal.

## 5. Latches and Countdown Latches

A **latch** is a primitive holding a state or counter until a completion condition is met. A **countdown latch** typically starts at count N; each participant completing a step decrements the count; when the count hits 0, all waiters are released.

### 5.1. Waiting for N Operations to Complete

Suppose work is divided across four workers. A coordinator task waits until all four workers report completion.

```mermaid
flowchart TD
    S["Countdown latch = 4"] --> A["Worker A completes: count 3"]
    A --> B["Worker B completes: count 2"]
    B --> C["Worker C completes: count 1"]
    C --> D["Worker D completes: count 0"]
    D --> E["Release all waiters"]
    E --> F["Coordinator continues"]
```

### 5.2. Latches Are Typically One-Shot

Once the count reaches 0, a latch usually stays open permanently and cannot be reset for reuse. When multiple phases with the same group of participants are needed, a barrier is usually better suited.

### 5.3. Latches Do Not Automatically Know If Workers Succeeded

Counting down usually only indicates "the participant reached the completion point." It does not necessarily mean the worker succeeded. If a worker fails without counting down, the coordinator may wait forever; if a worker counts down despite failing, the coordinator needs a separate channel to receive the error.

Designs should specify:
- Who is responsible for counting down?
- Do workers count down on every exit path?
- Where are errors recorded?
- How does the coordinator distinguish success, failure, and cancellation?
- If a worker never starts, who adjusts the count or aborts the latch?

## 6. Barriers and Phase-Based Synchronization

A **barrier** is a synchronization point that a group of participants must all reach before any participant may advance to the next phase. When a participant arrives at the barrier, it waits until the required participant count or completion condition is met.

Barriers are commonly used in:
- Multi-phase computations.
- Time-stepped simulations.
- Matrix or partitioned data processing.
- Pipelines with phase boundaries.
- Multi-worker synchronization tests.
- Parallel algorithms requiring all workers to finish the current step before the next step.

### 6.1. Single-Phase Barrier

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant C as Worker C
    participant G as Barrier
    A->>G: Arrive
    Note over A: Wait
    B->>G: Arrive
    Note over B: Wait
    C->>G: Arrive
    G-->>A: Release
    G-->>B: Release
    G-->>C: Release
    Note over A,C: Proceed together into next phase
```

A barrier does not necessarily make participants resume at the exact same physical instant. It guarantees only that no participant crosses the synchronization point before the barrier condition is satisfied; the scheduler still determines subsequent execution order.

### 6.2. Reusable Barriers and Phase Numbers

A barrier can be reused across multiple rounds. Once enough participants arrive, the barrier completes the current phase and advances to the next phase.

```mermaid
flowchart TD
    A["Phase 0: participants work"] --> B["All participants arrive"]
    B --> C["Barrier releases phase 0"]
    C --> D["Phase 1: participants work"]
    D --> E["All participants arrive"]
    E --> F["Barrier releases phase 1"]
    F --> G["Phase 2..."]
```

Reusable barriers must distinguish which phase a participant belongs to. A late participant from a prior phase must not be miscounted in a new phase. Runtimes typically manage generation/phase internally; if built manually, a generation counter or equivalent protocol is required.

### 6.3. Barrier Actions

Some barriers allow running an action when a phase completes, before participants continue. Examples:
- Aggregating local results.
- Swapping current and next buffers.
- Updating shared parameters.
- Preparing data for the next phase.

A barrier action must have a clear contract regarding executing thread, exceptions, and state access. If the action fails, it must be clear whether the barrier becomes broken, continues, or reports an error to all participants.

### 6.4. Participant Departure

A fixed-count barrier can hang if a participant is cancelled or exits before reaching the barrier. Systems may support:
- Dropping a participant to lower the count for future phases.
- Aborting/breaking the barrier to wake waiters with an error.
- Timeouts to break infinite waits.
- Cancellation groups to terminate the whole group.

If a participant can skip the barrier, all remaining participants must be notified of the membership change, or the barrier will wait on a participant that never arrives.

### 6.5. Barrier vs. Latch

| Criterion | Countdown Latch | Barrier |
| --- | --- | --- |
| Goal | Wait for a group to hit a completion milestone. | Synchronize a group across one or more phases. |
| Counter | Usually counts down to 0. | Usually counts arriving participants per phase. |
| Reusability | Usually one-shot. | Often supports multiple phases. |
| Participants | Can be independent finishing tasks. | Usually a group proceeding together across computation rounds. |
| When a member leaves | Must handle so count does not stall. | Must drop, resize, or break per contract. |

## 7. Waiting for a Group to Complete

Many workflows must wait for a set of tasks or threads to finish before aggregating results, returning a response, or freeing shared data.

Common mechanisms:
- Joining a thread.
- Awaiting a task.
- Wait-all on a collection of handles.
- Countdown latch.
- Task group or structured concurrency scope.
- Future/promise or completion object.

### 7.1. Joining an Execution Unit

Join usually waits for a single thread or task to finish. When join returns, the caller knows that unit has terminated per the API contract. Verify whether join propagates errors/results or only signals termination.

```text
start(worker)
do_other_work()
join(worker)
collect_worker_result()
```

Joining a thread does not automatically join other threads spawned by that worker unless the architecture or API specifies it.

### 7.2. Wait-All

Wait-all waits for every element in a set to finish or reach a defined state.

```text
tasks = start_all(work_items)
wait_all(tasks)

for each task in tasks:
    collect_result_or_error(task)
```

Wait-all must handle cases where a task:
- Never finishes.
- Is cancelled.
- Fails.
- Waits on another task that is waiting on the parent.
- Holds resources the parent plans to release.

Waiting on all tasks without a timeout or cancellation policy can hang the system indefinitely.

### 7.3. Wait-Any

Wait-any returns as soon as at least one element finishes or one condition in a set is satisfied. It fits when:
- Taking the first response.
- Waiting on one of several data sources.
- Racing alternative strategies.
- Handling events across multiple handles.

Once one task finishes, remaining tasks may still be running. The caller must decide whether to cancel them, wait for them, or use their results later.

### 7.4. Futures and Promises

A **promise** represents the side that completes and publishes a result; a **future** is the handle allowing another party to observe that result. A future may permit:
- Waiting for completion.
- Retrieving the result.
- Receiving errors.
- Registering continuations.
- Combining multiple futures via all/any.

Names and semantics vary across runtimes. A future may simply represent a result; it is not necessarily a running thread or task.

### 7.5. Task Groups and Structured Concurrency

A task group bundles child tasks under a shared ownership scope. When the scope ends, the parent typically must wait for child tasks to finish or cancel them per policy. This prevents child tasks from outliving parent-owned data.

A task group contract should define:
- Are child tasks allowed to outlive the parent?
- Does one task's failure cancel remaining sibling tasks?
- How are children handled if the parent is cancelled?
- Are task count and wait timeouts bounded?
- In what order are results aggregated?

## 8. Wait-All vs. Barrier

Both wait-all and barriers can make one party wait on multiple others, yet their purposes differ.

- **Wait-all:** a coordinator waits for a set of independent tasks to finish; tasks usually do not synchronize across multiple phases.
- **Barrier:** multiple participants pause together at a phase boundary; once the group arrives, all participants proceed to the next phase.

Examples:
- Send 10 independent requests and await all 10 responses: wait-all.
- 10 workers compute a simulation round, aggregate state after each round, then start the next round: barrier.
- Spawn 5 workers and wait once for all to finish initializing: countdown latch or wait-all.
- Multiple workers repeat multiple phases with identical sync boundaries: reusable barrier.

| Scenario | Typically Appropriate Primitive |
| --- | --- |
| Wait for one thread to exit | Join. |
| Wait for one task to return a result | Future/task await. |
| Wait for all independent tasks | Wait-all or task group. |
| Need only the first task to complete | Wait-any / select. |
| Count N workers completing once | Countdown latch. |
| N workers synchronize across multiple phases | Barrier. |
| Wait for a predicate on mutable state | Condition variable. |
| Wait for a retained state signal | Event. |
| Bound N resource permissions | Counting semaphore. |

## 9. Memory Visibility and Synchronization Ordering

Synchronization primitives do more than wake tasks. Many establish memory relationships enabling one task to observe data published by another.

For example, a worker writes a result and signals completion; the coordinator waits on an event/latch/future and reads the result. If the primitive has proper synchronization semantics, writes prior to publication are guaranteed visible to the reader after the wait completes.

```mermaid
sequenceDiagram
    participant W as Worker
    participant S as Sync primitive
    participant C as Coordinator
    W->>W: Write result
    W->>S: Signal / complete (release)
    C->>S: Wait (acquire)
    S-->>C: Wait completes
    C->>C: Read published result
```

Distinguish carefully:
- An API that only sends a notification might not protect shared data without a memory-order contract.
- Mutexes, events, latches, futures, or barriers can carry specific visibility semantics.
- Use the exact signal/wait or release/acquire pair specified by the API.
- Do not rely on timing or "wait has returned" if the primitive's contract does not establish the required ordering.

## 10. Timeouts, Cancellation, and Participant Failures

Infinite waiting can stall a system's forward progress. Waiting primitives typically need pairing with timeouts, cancellation, or wait-breaking mechanisms.

### 10.1. Timeouts

Timeouts bound waiting duration. Upon expiration, the waiter must handle the timeout outcome per contract:
- Retry.
- Cancel the task group.
- Return an error to the caller.
- Switch to a fallback.
- Record an undetermined state and recover.

A timeout does not prove the remote/other task failed. The task may finish right after the timeout, or external side effects may have happened with a delayed response.

### 10.2. Cancellation

Cancellation usually starts with a cancel request. A task may need to reach a safe point to observe the request and clean up. Distinguish:
- Cancel requested.
- Cancellation observed.
- Task stopped.
- Resources released.

Do not reclaim buffers or close resources still in use by a task merely because a cancel signal was sent.

### 10.3. Participant Failure Before a Barrier

If a barrier expects 4 participants and one worker errors out before arriving, the other three workers may wait forever. A policy is needed:
- Break the barrier and wake all waiters.
- Decrement the participant count if the worker is proven to have left the group.
- Cancel the entire phase.
- Retry the worker and track phase generation.
- Report failure to the coordinator.

Never decrement the count merely on a timeout if the old participant could still return and arrive late; doing so can corrupt participant counts or mix phases.

### 10.4. Failure Propagation in Task Groups

A task group should specify how child errors affect the parent and siblings. Options:
- Wait for all children and aggregate all errors.
- First failure triggers cancellation of siblings.
- Allow some children to fail if remaining results suffice.
- Retry failed children within limits.
- Return partial results with explicit status.

Policy must align with side effects. If a child already issued an external request before being cancelled, retrying can duplicate side effects without idempotency.

## 11. Deadlocks and Common Waiting Bugs

### 11.1. Wait Cycles

Deadlocks can arise when units wait on each other cyclically:
- Task A waits on Task B.
- Task B waits on Task C.
- Task C waits on A.

Or a parent holds a resource while waiting for a child that needs the exact resource the parent holds.

```mermaid
flowchart LR
    A["Parent holds lock L"] -->|"waits for child"| C["Child task"]
    C -->|"needs lock L"| L["Lock L"]
    L --> A
```

Risk mitigation:
- Do not hold locks while joining/awaiting tasks that might need those locks.
- Avoid synchronous waits on the same event loop thread.
- Establish waiting orders and lock orders.
- Use recoverable timeouts.
- Analyze the task dependency graph.

### 11.2. Waiting on the Same Single-Thread Executor

If a task running on a single-worker executor submits a child task to that same executor and blocks waiting for the child, the child has no worker to run on. The parent occupies the worker while waiting for the child.

This is a form of starvation/deadlock caused by executor configuration and wait style. Avoid it using async continuations, dedicated executors, never blocking synchronously on the same pool, or provisioning sufficient execution capacity.

### 11.3. Lost Wakeups

A waiter checks a predicate outside the locking protocol, the signaler updates and signals before the waiter actually sleeps. If signals are not retained, the waiter may sleep forever.

### 11.4. Barrier Mismatch

Participants fail to call the barrier consistently by phase, or participant count is wrong. Some may arrive at the barrier a second time while another is still in the prior phase, causing cross-generation mismatches.

### 11.5. Thundering Herd

A broadcast wakes too many waiters simultaneously. They contend for a mutex or resource and most go right back to waiting. This spikes CPU load and latency even though only a few can advance.

## 12. Waiting in Event Loops and Asynchronous Environments

In an event loop, instead of blocking a thread to wait, a task registers a continuation and yields control back to the loop. When the event completes, the continuation is enqueued as runnable.

```mermaid
sequenceDiagram
    participant T as Task
    participant L as Event loop
    participant E as I/O / timer
    T->>L: Register event wait
    L->>E: Start async operation
    L-->>T: Suspend task, yield worker
    Note over L: Process other callbacks
    E-->>L: Event completes
    L->>T: Enqueue continuation
    T->>T: Resume after await
```

An async wait does not necessarily spawn a new kernel thread. It can save continuation/task state and let the worker execute other work. Conversely, calling a blocking wait on an event loop thread can stall the entire loop from processing callbacks.

Distinguish:
- **Blocking wait:** current thread cannot proceed until the condition completes.
- **Async wait:** task suspends; worker can process other tasks.
- **Busy wait:** keeps running and polling the condition continuously.
- **Yield:** relinquishes scheduling turn without necessarily waiting on a specific condition.

## 13. Choosing Primitives by Contract

Before selecting a primitive, specify what must be guaranteed:

1. Must signals be retained if emitted before the waiter arrives?
2. Should one waiter or all waiters be woken?
3. Must individual signals/permits be counted?
4. Is there a compound predicate over multiple variables?
5. Is the participant group fixed or can membership change?
6. Is waiting one-time or multi-phase?
7. Are per-task results and errors needed?
8. What happens on timeout, cancellation, or participant failure?
9. Does the primitive establish required memory visibility?
10. Can waiting be asynchronous without blocking workers?

### 13.1. Quick Selection Table

| Need | Primitive to Consider | Key Verification Point |
| --- | --- | --- |
| Signal ready state to many waiters | Manual-reset event or state + condition | Who resets and when? |
| Signal one waiter per turn | Auto-reset event | Are signals coalesced? |
| Wait on a condition over mutable state | Condition variable + mutex | How is the predicate protected? |
| Limit slot count | Counting semaphore | Are acquire/release calls balanced? |
| Wait for N jobs to finish once | Countdown latch / wait-all | Do all error paths report completion? |
| Synchronize a group across rounds | Barrier | How are participant count and phases managed? |
| Wait for one thread | Join | Where are results/errors retrieved? |
| Wait for a task and get its result | Future / task await | Cancellation and exception semantics? |
| Wait for child tasks within scope | Task group / structured concurrency | Can children outlive the parent? |
| Wait for async events | Event loop / async wait | Is blocking the loop avoided? |

## 14. Comprehensive Example: Worker Group Processing Data in Phases

Suppose a large job is split across four workers, each handling one partition. After all workers finish the current phase, the coordinator aggregates results and starts the next phase.

### 14.1. Using a Barrier for Multiple Phases

```text
create barrier(participants = 4)

for each phase:
    worker computes its partition
    worker arrives at barrier
    wait until all four participants arrive
    continue with next phase
```

A barrier fits because the same group synchronizes across multiple phases. If one worker fails, the coordinator must break/cancel the phase rather than leaving the remaining three waiting indefinitely.

### 14.2. Using a Latch for One-Time Initialization

Before starting, each worker must load configuration and allocate buffers. The coordinator can use a countdown latch initialized to 4. Each worker reports initialization complete; when the count hits 0, the coordinator begins the first phase.

### 14.3. Using Wait-All for Independent Tasks

If the four workers merely process four independent partitions and return final results with no intermediate synchronization phases, the coordinator can await all futures/tasks to finish, then aggregate results or handle individual task errors.

### 14.4. Comparison Table

| Stage | Primitive | Rationale |
| --- | --- | --- |
| Wait once for workers to initialize | Countdown latch or wait-all | Single completion milestone. |
| Synchronize after each computation round | Barrier | Same group across multiple phases. |
| Collect final results per worker | Future/task group | Need individual task results and errors. |
| Broadcast shutdown to multiple workers | Manual-reset event or cancellation token | Multiple parties must observe the same stop state. |
| Wait for queue to have items | Condition variable or suitable event | Predicate is non-empty queue. |

## 15. Testing and Observability

Synchronization primitives must be tested both when everything goes smoothly and when a participant stalls or fails.

### 15.1. Scenarios to Test

- Signal occurs before the waiter begins waiting.
- Multiple waiters wait on one event.
- Event is reset before or after a waiter wakes.
- Condition variable wakes while the predicate is still false.
- Producer signals right as the waiter transitions into waiting.
- A latch participant fails before counting down.
- A barrier participant is cancelled or times out.
- A barrier is reused across multiple generations.
- Wait-all includes a task that never completes.
- Wait-any returns when one task finishes while others remain running.
- Parent is cancelled while children still access parent data.
- Blocking wait is accidentally called on an event loop.
- Cleanup starts while callbacks or workers are still running.

### 15.2. Tools and Metrics

Monitor:
- Number of waiters waiting on each primitive.
- Average and high-percentile wait durations.
- Counts of timeouts, cancellations, and broken barriers.
- Arrived participant count per generation.
- Completed, failed, and pending task counts.
- Queue depth and age of oldest task.
- Time from signal until waiter actually runs.
- Broadcast count and spurious/false-predicate wakeup count.
- Related thread/task IDs and traces/spans.

Metric names and instrumentation capabilities depend on the runtime. Do not just log "signal called"; observe whether waiters woke up, predicates held, and work actually finished.

### 15.3. Schedule-Controlled Testing

To test lost wakeups or barrier mismatches, use auxiliary barriers, latches, or test hooks to control ordering:
1. Pause the waiter right after checking the predicate.
2. Let the signaler modify state.
3. Resume the waiter and verify the protocol does not miss the state change.
4. Repeat with signal-before-wait, signal-during-wait, and multiple waiters.
5. Inject errors/cancellations at each phase transition.

Do not rely on fixed sleeps as the primary synchronization mechanism in tests since timing depends on hardware and load.

## 16. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| "Signals are always stored for future waiters." | Only stateful primitives guarantee this; condition variable notifications can be lost without a backing predicate. |
| "One signal maps to exactly one execution." | Events may coalesce signals; semaphores or queues are better when counting/preserving every item. |
| "Wait returning means the predicate is definitely true." | Must recheck the predicate; spurious wakeups or another waiter consuming the resource can occur. |
| "A condition variable stores the condition state itself." | The predicate resides in protected data; the condition variable only coordinates waiting and waking. |
| "A barrier makes all workers resume at the exact same moment." | A barrier only prevents crossing phases early; the scheduler still decides actual execution timing. |
| "Latches and barriers are the same." | Latches typically wait for one count to reach 0; barriers synchronize a group across phases and are often reusable. |
| "Wait-all and barriers are identical." | Wait-all awaits a set of tasks to finish; a barrier creates a rendezvous among participants before the next phase. |
| "Cancelling a task means it has already stopped." | A cancellation request may take time for the task to observe and clean up. |
| "When wait-any finishes, other tasks stop automatically." | Remaining tasks may keep running; callers must explicitly cancel, drain, or continue tracking them. |
| "A barrier timeout affects only the timed-out participant." | The barrier may need to transition to broken/aborted to release all waiting participants. |
| "Async wait always creates a new thread." | Async wait typically suspends the task and yields the worker; no new thread is inherently spawned. |
| "You can safely join a child directly on a single worker." | The parent may occupy the sole worker, preventing the child from ever running. |

## 17. Self-Check Exercises

### Exercise 1. Events and Notifications

A producer sets an event before a consumer begins waiting.

- Can the consumer observe the signal afterward under a stateful event model?
- What differs if using a stateless notification?
- If 5 distinct items must be recorded, should you choose an event or a queue/semaphore?

**Hint:** Stateful events retain signaled state; transient notifications may not. Boolean events can coalesce multiple signals; a queue or counting semaphore is better when counts must be preserved.

### Exercise 2. Condition Variables

A waiter uses `if` to check for an empty queue and then waits.

- Why is `while` needed?
- What is a spurious wakeup?
- How are the predicate and condition variable protected?

**Hint:** Waiters must recheck the predicate after waking; use a shared mutex to protect state and the wait operation under an atomic release-and-wait protocol.

### Exercise 3. Latch or Barrier?

Four workers must report initialization complete once, then run 20 computation rounds together synchronizing after every round.

- Which primitive fits the initialization step?
- Which primitive fits the 20 rounds?
- What happens if one worker fails in round 7?

**Hint:** Countdown latch for one-time initialization; reusable barrier for the rounds. Must break/cancel the phase and wake remaining waiting workers if a participant fails.

### Exercise 4. Wait-All and Wait-Any

A system sends a request to three replicas and needs the first valid response.

- Is wait-all or wait-any suitable?
- After receiving the first result, how are the other two requests handled?
- Are idempotency or cancellation needed?

**Hint:** Wait-any/select fits. Remaining requests can be cancelled or drained; if they trigger side effects, idempotency and a policy for late responses are required.

### Exercise 5. Barrier Mismatch

A barrier is created with 5 participants, but one worker returns early upon error.

- What can happen to the remaining four workers?
- How should the error be communicated to the barrier?
- Why can't the count simply be decremented arbitrarily?

**Hint:** The four workers may wait forever. Abort/break or drop the participant via the API and generation tracking; the old worker might arrive late, so improper count reduction can corrupt phases.

### Exercise 6. Deadlock on a Single-Thread Executor

A task running on a single-worker executor submits a child task to the same executor and blocks waiting for the child to finish.

- Why doesn't the child run?
- Is this a scheduler configuration issue or a wait primitive bug?
- Propose fixes.

**Hint:** The parent occupies the sole worker while waiting; the child sits in the queue. Use async continuations, avoid blocking the worker, or use an executor with adequate capacity.

### Exercise 7. Visibility After Completion

A worker writes a result and signals completion on a latch; a coordinator waits on the latch and reads the result.

- What must be known about the latch's memory semantics?
- Why is relying on timing alone insufficient?
- How do you verify this contract?

**Hint:** The latch must establish synchronization/visibility between writes before count-down and reads after await per API. Check the memory model/API contract and use proper primitives.

### Exercise 8. Shutting Down Multiple Workers

A service emits a shutdown event, waits for workers to finish, and then closes shared queues and buffers.

- What semantics should the event have if multiple workers must observe it?
- How should wait-all/join be combined with cancellation?
- When is it safe to close the buffers?

**Hint:** Manual-reset or stored cancellation state fits multiple observers. Stop accepting new work, signal shutdown, cancel/drain, join/await all workers, and only then close queues/buffers once no borrowers remain.

## Key Takeaways

- Synchronization primitives help tasks wait on conditions or coordinate at milestones; **signals are not always retained**, so exact semantics must be known.
- Events can be manual-reset or auto-reset; a boolean event does not necessarily count individual signals.
- Condition variables coordinate waiting; the predicate holds the business state and must be rechecked in a loop under the locking protocol.
- Semaphores count permits; countdown latches wait for a single completion milestone; barriers synchronize a group across one or more phases.
- Join, wait-all, wait-any, futures, and task groups serve different completion/result-waiting models.
- Barriers do not guarantee all participants resume simultaneously; they guarantee only that no participant advances past a phase before criteria are met.
- Timeouts, cancellation, participant failures, and shutdown must include policies to break waits and release resources.
- Synchronization primitives can establish memory visibility; rely on the memory model contract rather than timing.
- Avoid holding locks while joining/awaiting tasks that might need those locks; avoid blocking waits on event loops or constrained executors.
- Test signal-before-wait, lost wakeups, spurious wakeups, barrier mismatches, cancellation, and non-terminating tasks.
- These principles apply to **the runtime of programs and software in general**, independent of any specific programming language.
