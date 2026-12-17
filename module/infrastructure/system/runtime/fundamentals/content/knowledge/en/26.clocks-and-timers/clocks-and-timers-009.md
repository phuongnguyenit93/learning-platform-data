# Timer Cancellation and Races with Completing Operations

## 1. Why Can Cancelling a Timer Create a Race?

A timer is registered to signal that a deadline has arrived or a duration has elapsed. Before the timer fires, the program may change its mind and wish to cancel it: the request finished, the user left the screen, the parent task was cancelled, or the service is shutting down.

However, a timer does not have only "pending" and "cancelled" states. When the program calls cancel, the timer may have just expired, its callback may already be sitting in an event queue, or the callback may already be executing. Consequently, a cancel call can arrive too late to prevent the callback.

A common scenario:

- An operation starts and registers a timeout.
- The operation completes right around when the timeout expires.
- One side tries to publish success; the other side tries to publish timeout.
- Without arbitration rules, the callback may execute after resources were freed, or both success and timeout may be published.

**Timer cancellation** is a request to prevent a future trigger according to API semantics. **Operation cancellation** is a request to stop the work that the timer may have triggered or monitored. The two are related, not synonymous.

This lesson belongs to the **Clocks and Timers** chapter of **RUNTIME_FUNDAMENTALS — Understanding Language-Agnostic Runtime Concepts**. "Runtime" here refers to the runtime of programs and software in general, not specific to any single programming language. The principles apply to OS timers, runtimes, event loops, worker schedulers, job schedulers, and services; exact API details depend on the platform.

After this lesson, learners will be able to:

- Describe the timer lifecycle from registration through cancellation or callback completion.
- Distinguish timer cancellation from cancelling the operation associated with the timer.
- Understand why cancellation can fail or fail to suppress an already-scheduled callback.
- Design arbitration rules between timeout and completion.
- Use a single terminal state and generation IDs to discard stale callbacks.
- Manage resources referenced by callbacks and wait for timers to reach quiescence.
- Avoid deadlocks when synchronously cancelling a timer.
- Select cancellation policies for one-shot and periodic timers.
- Check semantic differences across timer APIs and platforms.

## 2. Lifecycle of a Timer

A timer typically passes through multiple stages:

- **Created:** The timer object or handle has been created.
- **Armed/Scheduled:** The timer has been registered with a deadline.
- **Expired:** The deadline has been reached on the timer's clock.
- **Queued:** The callback or notification has been placed into an execution queue.
- **Running:** The callback is currently executing.
- **Completed:** The callback has finished.
- **Cancelled:** The timer has been cancelled according to the API contract.

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Armed: schedule
    Armed --> Cancelled: cancel before expiration
    Armed --> Expired: deadline arrives
    Expired --> Queued: enqueue callback
    Queued --> Cancelled: suppress if API supports
    Queued --> Running: scheduler dispatch
    Running --> Completed: callback return
    Completed --> [*]
    Cancelled --> [*]
~~~

This is a conceptual model. An API may combine Expired and Queued, disallow cancelling callbacks once enqueued, or add states such as Disarmed, Pending, Closing, and Destroyed.

Crucially, **expiration does not necessarily mean the callback has run**. The timer subsystem can detect that the deadline arrived and then wake the scheduler; the callback may still wait for an available event loop or worker.

## 3. What Can Cancelling a Timer Mean?

The word "cancel" is used for several distinct guarantees:

| Guarantee | Meaning |
| --- | --- |
| **Disarm** | Prevent the timer from generating future triggers. |
| **Remove pending timer** | Remove the timer from wait structures if it has not yet expired. |
| **Suppress queued callback** | Prevent a callback that is queued but not yet started from running. |
| **Request callback stop** | Signal an already-running callback to stop at a safe point. |
| **Wait for quiescence** | Wait until guaranteed the callback is not running and will never start again. |
| **Destroy timer** | Free the object/handle once no references or callbacks remain. |

No single API necessarily provides all of these guarantees. Some cancel APIs only disarm future triggers; some return whether the timer was cancelled before callback start; some cancel and block until an in-flight callback finishes.

When using a timer, read the contract carefully: can cancel stop a pending callback, can a running callback be halted, and when is it safe to free data accessed by the callback?

## 4. Cancelling Before Expiration

This is the simplest case. The timer is still armed and the deadline has not arrived. If cancel succeeds per the API, the timer is removed from the scheduler and no callback will be produced by that registration.

~~~text
timer = schedule(deadline, callback)

if operation completes before deadline:
    cancel(timer)
    publish operation result
~~~

Even here, consider the race between checking "did the operation complete?" and timer expiration. Both events can happen nearly simultaneously; you cannot rely on the order of two lines in the caller if the timer callback runs on another thread.

## 5. Cancelling After Expiration but Before Callback Execution

The timer may have expired and its callback placed into the event queue while the event loop has not yet dispatched it. Some APIs can remove the pending callback; others can only disarm future triggers while the already-enqueued callback still executes.

~~~mermaid
sequenceDiagram
    participant T as Timer subsystem
    participant Q as Event queue
    participant A as Application
    T->>Q: Enqueue callback on expiration
    Note over Q: Callback waiting for dispatch
    A->>T: Request cancel
    T-->>A: Result per API semantics
    alt API can suppress pending callback
        T->>Q: Remove / mark cancelled
    else Callback already committed for dispatch
        Q->>A: Callback may still run
    end
~~~

If the callback can still run, it must inspect operation state or a generation token before performing any side effects. Cancelling the timer handle alone does not protect resources the callback may touch.

## 6. Cancelling Once the Callback Has Started Running

Once the callback is running, the timer has already fired. Cancelling the timer usually cannot automatically halt executing callback code. At best, it stops subsequent iterations of a periodic timer.

If work inside the callback needs to stop, the callback must participate in a separate cancellation protocol:

- Accept a cancellation token or status flag.
- Poll at safe checkpoints.
- Stop initiating new sub-work.
- Clean up acquired resources.
- Publish final state according to shared rules.

Do not treat timer cancellation as a mechanism to force-kill a callback. A callback may hold locks, mutate state, or perform I/O; forced termination can leave inconsistent state behind.

## 7. The Race Between Timer and Completing Operation

A timeout typically terminates an operation if it fails to complete in time. Yet the operation can finish at the exact moment the timer expires.

~~~mermaid
flowchart TD
    A["Operation running"]
    B["Completion event"]
    C["Timer expiration"]
    D["Two competing events"]
    E["Completion wins"]
    F["Timeout wins"]
    G["One single terminal outcome"]
    A --> B
    A --> C
    B --> D
    C --> D
    D --> E
    D --> F
    E --> G
    F --> G
~~~

If completion wins, a late-arriving timeout callback must become a no-op. If timeout wins, a late-arriving completion must not overwrite the timeout outcome or settle a promise/future a second time. Without this rule, an application can invoke callbacks twice, double-free resources, or return contradictory results.

## 8. Linearization Point: Where the Winner Is Arbitrated

A design needs one logical point where the operation is committed as completed or timed out. This point can be an atomic state transition, an operation guarded by a mutex, or a serialized event-loop decision.

Example using a `Pending` state:

~~~text
state = Pending

on_completion(result):
    if transition Pending -> Completed succeeds:
        cancel timeout timer
        publish success(result)
    else:
        handle as late completion

on_timeout():
    if transition Pending -> TimedOut succeeds:
        request operation cancellation
        publish timeout
    else:
        ignore timeout that lost the race
~~~

This is pseudocode. In a real implementation, ensure result data is ready before publishing `Completed` and cleanup never runs twice concurrently. When state transitions use atomic compare-and-set, only one side can successfully transition from `Pending` to a terminal state.

### 8.1. Do Not Rely on Callback Execution Order

A timer callback may be dispatched before a completion callback even if the operation finished earlier at the I/O layer and its completion notification was delayed. If business rules require comparing actual completion times, use timestamps/sequences from the same clock domain with clear semantics; most systems treat the moment terminal state is recorded as the arbitration point.

### 8.2. Timeout May Be the Caller's Outcome, Not the Operation's

A wrapper may stop waiting and return a timeout while a background operation continues running. If the wrapper chooses `TimedOut` as the caller's outcome, the background operation must still be tracked, cancelled, or have its late result reclaimed per contract. Never drop the handle of a still-running operation.

## 9. Cancelling a Timer Differs from Cancelling an Operation

Suppose a timer is used to launch a task after 5 seconds:

~~~text
timer callback:
    start_background_operation()
~~~

If the timer is cancelled before the callback runs, the operation was likely never created. But once the callback runs and starts the operation, cancelling the timer does not stop that operation.

A timed operation typically involves two distinct entities:

1. The timer responsible for signaling the time limit.
2. The operation responsible for executing the work.

When timeout wins, the application may cancel the timer (to avoid extra triggers) and also ask the operation to stop. When the operation finishes before the deadline, the application cancels the timer; the operation needs no cancellation because it already finished.

## 10. Timeout Wrappers and Background Operations

A wrapper racing a future against a timer commonly looks like:

~~~text
timer = schedule(deadline, on_timeout)

on_operation_complete(result):
    if claim_terminal(Completed):
        cancel(timer)
        deliver(result)
    else:
        dispose_late_result(result)

on_timeout:
    if claim_terminal(TimedOut):
        request_cancel(operation)
        deliver(timeout_error)
~~~

The wrapper must maintain clear ownership over both operation and timer. If the timer wins, the wrapper can deliver the timeout promptly while still monitoring the operation until it stops or handing ownership off to a supervisor.

If completion wins, cancelling the timer may fail to prevent an already-enqueued callback. The timeout callback must check terminal state and exit without side effects.

## 11. Timer Cancellation and Callback Queues

An event loop usually maintains at least two logical structures:

- Timer queue: stores timers ordered by deadline.
- Ready queue: stores callbacks that have become eligible to run.

When a deadline arrives, the timer subsystem may move the callback from the timer queue to the ready queue. From that moment onward, cancelling the timer may have no effect unless the API supports removing pending callbacks.

~~~mermaid
flowchart LR
    A["Timer queue"]
    B["Deadline arrives"]
    C["Ready callback queue"]
    D["Event loop dispatch"]
    E["Callback running"]
    A --> B --> C --> D --> E
~~~

This is a common model, not a mandatory structure across every runtime. Some systems use completion ports, kernel timers, worker queues, or direct callbacks. Regardless of architecture, distinguish waiting timers from callbacks already handed off to execution.

## 12. Synchronous Cancel vs. Asynchronous Cancel

Timer cancellation APIs can offer different semantics:

| Cancel Kind | Typical Behavior | What Callers Must Watch For |
| --- | --- | --- |
| **Non-blocking cancel** | Records request or disarms timer and returns immediately. | Queued or running callbacks may continue. |
| **Synchronous cancel** | Blocks until the callback is no longer running and cannot start per contract. | Can block; avoid holding locks needed by the callback. |
| **Async cancel** | Returns an operation/future signaling when cancellation completes. | Caller must await/join if quiescence is required. |
| **Best-effort cancel** | Attempts cancellation without guaranteeing suppression of dispatched callbacks. | Callback must still validate state itself. |

Never infer semantics solely from the function name `cancel`. An API might return a boolean, a status enum, a future, or nothing; read documentation to know what "success" guarantees.

## 13. Waiting for Callbacks to Finish: Quiescence

**Quiescence** is the state where a callback is no longer executing and the system guarantees that timer's callback will not start again. This matters when the callback holds references to objects, buffers, or resources that the caller intends to free.

A safe sequence can be:

1. Mark the timer as no longer permitted to initiate new work.
2. Issue cancel/disarm.
3. Wait for any in-flight callback to finish if supported by the API.
4. Confirm no pending callbacks remain.
5. Free state and resources referenced by the callback.

Only once quiescence is reached per contract can callback resources safely be assumed unreferenced.

## 14. Avoiding Deadlocks During Synchronous Cancel

A subtle deadlock happens when the caller holds a mutex and calls a synchronous cancel. The cancel waits for the callback to finish; the callback needs the exact same mutex to complete. Both wait on each other.

~~~mermaid
sequenceDiagram
    participant A as Caller
    participant L as Mutex
    participant C as Timer callback
    A->>L: lock
    C->>C: start callback
    A->>A: synchronous cancel, wait for callback
    C->>L: need lock to finish
    Note over A,C: Caller waits on callback; callback waits on mutex
~~~

How to avoid this:

- Never call cancel-and-wait while holding a lock the callback might acquire.
- Separate disarming from waiting for callback completion.
- Mark state under the lock, release the lock, and then wait for quiescence.
- Design callbacks not to depend on locks held by callers during cancellation.

## 15. Generation IDs and Stale Callbacks

A timer may be cancelled and re-registered on the same object or slot. An old callback may already have been enqueued before cancellation and execute after the new timer is created. If the callback checks only shared state, it may mistake itself for the new registration's callback.

One safeguard is a monotonically increasing **generation ID** or token:

~~~text
schedule():
    generation += 1
    my_generation = generation
    register_timer(callback = () => on_timer(my_generation))

on_timer(callback_generation):
    if callback_generation != generation:
        return  // stale callback
    process current timer firing

cancel_or_reschedule():
    generation += 1
    cancel(previous_timer)
~~~

Whenever generation changes, any callback carrying an older generation becomes a stale callback and must perform no side effects. Synchronize generation checks if multiple threads can schedule or cancel concurrently.

### 15.1. Generation IDs Do Not Replace Lifetime Management

Old callbacks can still be invoked and need to read the generation field to exit cleanly. Therefore, the object holding the generation must stay alive until no callback can possibly access it. Generations prevent stale logic from executing erroneously, but do not by themselves prevent use-after-free.

## 16. Timer Handle Reuse and the ABA Problem

Some schedulers or libraries reuse slots or numeric handles after a timer is cancelled. If a stale callback holds only a numeric handle, that handle might already be reassigned to a brand-new timer. The stale callback could inadvertently act on the new object.

This is a form of the ABA problem: the identifier looks identical, yet the underlying registration changed. Generation counters, unique operation IDs, or lifetime-managed object references distinguish distinct registrations.

Never rely solely on a small reusable timer ID as proof that a callback belongs to the current scheduling.

## 17. Resources Referenced by Callbacks

A callback may capture or hold references to:

- Business objects.
- Data buffers.
- Socket/file handles.
- Request contexts.
- Promises/futures or completion states.
- Timer handles and schedulers.

When cancelling a timer, clarify who owns these resources and when freeing them is safe. If a callback is already queued or running, freeing an object immediately after a non-blocking cancel risks use-after-free.

Common strategies:

- Wait for callback quiescence before releasing.
- Use shared ownership/reference counting so resources outlive the callback.
- Use weak references and verify object existence inside the callback.
- Use generations/tokens to drop stale callbacks.
- Defer cleanup to the final completion handler.

No strategy replaces understanding exactly when a callback can begin or finish.

## 18. One-Shot vs. Periodic Timers

A one-shot timer has a single expiration. A periodic timer fires repeatedly on a schedule or scheduler policy.

Cancelling a periodic timer typically requires answering:

- Does it prevent the next activation?
- Does the current tick's callback keep running?
- If the next tick is already enqueued, is it suppressed?
- Does the timer re-arm automatically before or after the callback?
- What are the semantics when cancel is called from inside the callback itself?

Some APIs stop only future ticks; the current callback must still return. If callbacks run longer than the period, ticks may overlap or coalesce depending on the API.

## 19. Fixed-Rate and Fixed-Delay Timers

Periodic timers typically compute schedules in two ways:

- **Fixed-rate:** Deadlines derive from the initial time plus multiples of the period.
- **Fixed-delay:** The next deadline is calculated from when the previous callback finished plus a delay.

| Policy | Next Target Calculation | Consequence |
| --- | --- | --- |
| Fixed-rate | Previous target + period | Preserves cadence phase; may require catch-up/skip when late. |
| Fixed-delay | Callback completion time + delay | Prevents execution overlap, but schedule can drift. |

Cancelling a periodic timer must prevent re-arming or future ticks per contract. If callbacks schedule the next run themselves, cancelling just the old timer handle may not suffice; use a shared cancellation flag across the whole chain.

## 20. Cancelling from Inside the Callback

A callback may decide no further activations are needed and cancel its own timer. Distinguish among:

- The running callback cancelling its own current timer.
- A callback cancelling a different timer.
- A callback instructing the scheduler not to re-arm after returning.
- A callback cancelling the operation it just triggered.

Some APIs allow non-blocking self-cancellation; synchronous cancel APIs can deadlock if the callback waits on itself to return. Never call a cancel-and-wait function from within the callback unless the API explicitly defines safe self-cancellation.

## 21. Timer Cancellation During Shutdown

When a runtime or service shuts down, timers may still exist:

- Request timeout timers.
- Retry/backoff timers.
- Periodic status-update timers.
- Cleanup or lease-renewal timers.
- Timer callbacks already enqueued but not yet run.

A typical shutdown sequence needs to:

1. Stop accepting new work.
2. Mark the scope/service as closing so callbacks do not spawn new work.
3. Disarm unneeded timers.
4. Request cancellation of timer-started operations if appropriate.
5. Wait for callbacks and operations to reach a safe state within the shutdown deadline.
6. Free the scheduler, timer handles, and contexts.

Never destroy the scheduler before callbacks that might access it have finished. If shutdown has a deadline, define how callbacks that fail to stop in time are handled.

## 22. Differences Across Timer APIs and Platforms

A function named `cancel` does not reveal its guarantees. APIs differ on whether pending callbacks are removed, running callbacks are awaited, timers auto-re-arm, and handles are reused.

| API Family | Model Example | What to Verify |
| --- | --- | --- |
| POSIX timers | OS timers with signal/thread notifications. | Pending signals, notification delivery, and deletion semantics. |
| Linux `timerfd` | Expirations read as a counter from a file descriptor. | Reading expiration counts, disarming, and descriptor lifetime. |
| Event loops | Timer callbacks inside a loop. | Whether a callback already in the ready queue can be cancelled. |
| Managed runtimes | Timer objects / cancellation tokens. | Running callbacks, dispose semantics, and thread safety. |
| Thread-pool schedulers | Callbacks submitted to a worker queue. | Whether cancel drops queued work or only prevents future scheduling. |
| Embedded/RTOS | Software or hardware timers. | ISR context, task context, callback restrictions, and timing guarantees. |

These are illustrative categories, not APIs with identical semantics. Always consult documentation for the specific platform and runtime version in use.

## 23. Diagnosing Races and Timer Cancellation Bugs

When callbacks run after cancel or timeouts win erroneously, collect:

| Information | Question |
| --- | --- |
| Timer ID and generation | Which registration does the callback belong to? |
| Scheduled deadline | When was the timer due and on which clock domain? |
| Expiration time | When did the timer subsystem observe expiration? |
| Enqueue time | Did the callback enter the ready queue before cancel? |
| Callback start/end | Did the callback run or is it still running? |
| Cancel request/result | Did cancel merely disarm or guarantee quiescence? |
| Operation terminal state | Did completion, timeout, or cancellation win? |
| Resource lifetime | Were context/buffers alive while the callback accessed them? |
| Lock ownership | Was cancel-and-wait holding a lock the callback needed? |
| Periodic re-arm | Did the callback schedule a subsequent tick? |

### 23.1. Symptoms and Investigation Directions

- **Callback runs after cancel:** Timer already expired/enqueued or cancel API does not suppress pending callbacks.
- **Callback runs twice:** Duplicate registrations, overlapping periodic ticks, or unprotected terminal state.
- **Both success and timeout returned:** Completion and timeout lacked an atomic arbitration point.
- **Crash after cancel:** Context freed before pending/running callbacks finished.
- **Shutdown hangs:** Synchronous cancel waiting on a callback blocked on a lock held by shutdown.
- **Old timer corrupts new data:** Missing generation ID or reused handles.
- **Periodic callbacks keep appearing:** Only the current tick was cancelled while the callback re-armed the next one.
- **Cancel returns success yet callback runs:** Contract only disarms future triggers, without guaranteeing quiescence.

## 24. Common Misconceptions

**"Cancel returned, so the callback definitely won't run."** No. The API may only disarm future triggers; enqueued or running callbacks may proceed.

**"If the timer expired, the callback has already run."** No. The callback may still be sitting in the ready queue awaiting the scheduler.

**"Cancelling the timer also cancels the operation it triggered."** No. The operation needs its own cancellation mechanism.

**"Once cancel is called, callback context can be freed immediately."** Only if the API guarantees quiescence or the caller waited for pending/running callbacks to complete.

**"If the timeout callback ran first, the operation definitely did not finish."** No. Completion may already have occurred with its notification undispatched; an explicit arbitration point is needed.

**"A single `cancelled` boolean suffices across reschedules."** No. An old callback may execute after a new registration; generation IDs distinguish registrations.

**"Synchronous cancel is always safe."** No. It can deadlock if the caller holds a lock needed by the callback or calls it from within the callback itself.

**"Cancelling a periodic timer always stops the current callback."** No. Usually it prevents only future ticks; the active callback has its own lifetime.

**"Timer handles are never reused."** No. Some schedulers reuse IDs/slots; use generations or strong identities.

**"Timer expiration and callback execution happen simultaneously."** No. The scheduler and event loop can dispatch callbacks later.

## 25. Self-Check Scenarios

**Scenario A — Cancel before deadline.** The timer is still Armed and cancel succeeds per API. What is prevented? **The future trigger of that registration**, according to the API contract.

**Scenario B — Callback already queued.** The deadline arrived and the callback sits in the ready queue. The caller cancels the timer. Is the callback guaranteed not to run? **No.** Check whether the API supports suppressing pending callbacks.

**Scenario C — Callback currently running.** Timer cancel is called while the callback executes. Does cancel immediately halt callback code? **Usually no.** A separate operation cancellation protocol is needed.

**Scenario D — Timeout race.** Completion and timeout both try to transition `Pending`. What ensures only one outcome? **A linearization point**, such as an atomic transition or serialized decision.

**Scenario E — Timer vs. operation.** The timer already fired and the operation began. Does cancelling the timer stop the operation? **No.** Request operation cancellation separately.

**Scenario F — Synchronous cancel.** Caller holds mutex M and waits for the callback to finish; the callback needs M. What can happen? **Deadlock.** Release the lock before waiting for quiescence.

**Scenario G — Reschedule.** An old timer is cancelled while its callback is queued; the same object reschedules a timer. How do you prevent the old callback from mutating new state? **Attach a generation ID to each registration and ignore callbacks carrying older generations.**

**Scenario H — Periodic timer.** The callback registers the next tick itself. Does cancelling the current tick's handle stop the chain? **Not necessarily.** Use shared cancellation state or cancel subsequent registrations.

**Scenario I — Resource lifetime.** A callback holds a reference to a buffer. Non-blocking cancel returns; can the buffer be freed immediately? **No**, unless the API guarantees the callback can no longer access the buffer.

**Scenario J — Shutdown.** A service destroys its event loop while timeout callbacks are queued. What is the risk? **Callbacks may access a freed scheduler or context.** Shutdown must drain or wait for quiescence per contract.

## 26. Key Takeaways

A timer may be scheduled, expired, have its callback enqueued, or be running. Cancelling before expiration usually prevents the trigger; cancelling after the callback is queued or running depends on API semantics. **Cancelling a timer does not cancel the operation** started by the callback, and cancel returning does not necessarily guarantee callback quiescence.

Define the cancel contract explicitly, establish a single arbitration point between completion and timeout for one terminal state, use generation IDs to discard stale callbacks after rescheduling, and keep resources alive until callbacks can no longer access them. Avoid synchronous cancel while holding locks needed by callbacks; for periodic timers, ensure no new re-arms occur once the scope is closing. These principles apply to program and software runtimes in general, independent of programming language.
