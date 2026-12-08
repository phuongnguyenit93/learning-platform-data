# Timeouts and Limits on Stopping Tasks in AOP

## 1. The problem: applying time policies at the right execution boundary

Aspect-Oriented Programming (AOP) allows separating cross-cutting policies such as latency measurement, rejecting expired tasks, propagating deadlines, recording timeouts, requesting cancellation, and managing resources from business logic. An around advice can check preconditions before a call, invoke the target method, observe outcomes, and handle errors per the defined contract.

However, wrapping a call with advice does not automatically give the advice the power to interrupt an executing Java method. Suppose `readData()` blocks on I/O for 30 seconds. A rule stating “maximum time 2 seconds” can carry multiple meanings:

- **Caller wait limit:** after 2 seconds, the caller receives a timeout notification and stops waiting. Background work may continue.
- **Cancellation request:** after 2 seconds, the runtime sends a cancel/interrupt/token. The task may stop if cooperative or if resource APIs support it.
- **Confirmation that the task stopped:** requires an actual completion signal or proper termination mechanism. Receiving a timeout or seeing a future marked canceled is not proof.
- **Total operation time limit:** includes queuing time, multiple child calls, retries, callbacks, and cleanup per contract. Granting each step a fresh 2 seconds can push total time far over budget.
- **Resource usage limits:** thread counts, connections, pending tasks, or queues must be controlled independently; the caller stopping its wait does not mean resources were released.

In this lesson, we distinguish **detecting expiration**, **enforcing timeout for the caller**, **sending cancellation signals**, and **ensuring work termination**. These are distinct responsibilities belonging to the aspect, runtime, business code, and resource-management libraries.

> Foundational rule: TIMEOUT, CANCEL REQUESTED, CANCELED FUTURE, and TASK TERMINATED must never be collapsed into a single state.

## 2. Terms that must be used precisely

**Join point:** an execution point observed/intercepted by an aspect, typically a method invocation. An entry/exit join point does not necessarily span asynchronous work spawned by the call.

**Around advice:** code wrapping a join point. It can record timestamps before/after, check input conditions, or transform results or errors per a published policy.

**Timeout:** maximum duration allowed for waiting or executing under a specific definition, e.g., connect timeout, socket read timeout, lock wait, future retrieval, or overall business deadline. Never use the word timeout without specifying what is bounded.

**Deadline:** the expiration timestamp/endpoint of an operation's time budget. Child steps should consume the **remaining time** rather than each step getting the full budget anew.

**Cancellation:** a request not to continue work. This can be a token, interrupt, `Future.cancel()`, subscription cancellation, closing a request handle, or sending a message to a task supervisor.

**Cooperative cancellation:** the task actively checks cancellation signals or uses interruptible APIs, thereby exiting and releasing resources.

**Termination acknowledgment:** a sufficiently reliable signal showing the task has exited managed execution or finished cleaning up required resources. Depending on requirements, this signal is completely different from a future being marked canceled.

**Soft limit vs. hard limit:** a soft limit may only warn or stop waiting; a hard limit promises strict enforcement on behavior/resources. AOP within the same JVM cannot safely force-stop arbitrary uncooperative Java code while keeping shared data intact.

## 3. Distinguishing end of waiting from end of execution

A common state diagram:

~~~text
Caller                 Around advice           Worker / resource
  |                           |                         |
  | invoke operation          |                         |
  +-------------------------->| submit work             |
  |                           +------------------------>|
  |                           | wait for result         | running
  |                           |                         |
  |                           | timed out               | may still be running
  |<--------------------------+ Timeout                 |
  |                           | request cancellation    |
  |                           +------------------------>|
  |                           |                         | observes or ignores signal
  |                           |                         | cleanup / completion
~~~

| Observed event | What can be asserted | What cannot yet be asserted |
| --- | --- | --- |
| `Future.get(timeout)` throws `TimeoutException` | Caller waited past the specified duration to retrieve result | Task was canceled or actually stopped |
| `Future.cancel(true)` returns `true` | Request to transition future to canceled was accepted per contract | Thread finished; I/O closed; side effects rolled back |
| `Future.isCancelled()` returns `true` | Future status is canceled | Worker finished cleanup |
| Thread receives interrupt | A Java interrupt signal was delivered | Uncooperative code was forced to stop |
| Completion observer receives timeout error | Observed object holds timeout error status | Underlying actual operation also stopped |
| Task reports terminated/cleanup complete | Monitored work actually ended per signal contract | Every unmanaged subtask also terminated |

If a caller times out after 100 ms while the task keeps running for 10 seconds and writes data, the caller must not assume “timeout = no side effects”. This is especially critical for payments, database writes, messaging, file operations, or retries lacking idempotency.

## 4. Measuring elapsed time after the call is not enforcing a timeout

A synchronous advice can measure duration like this:

~~~java
// Illustrative fragment: invokeTarget and recordLatency already exist.
long started = System.nanoTime();
try {
    return invokeTarget();
} finally {
    long elapsed = System.nanoTime() - started;
    recordLatency(elapsed);
}
~~~

If `invokeTarget` hangs indefinitely, the `finally` block never even runs. Checking elapsed time after the target returns only **measures elapsed duration**; it does not interrupt the target at the deadline.

Another mistake is throwing an exception upon noticing the target was too slow after it already finished:

~~~java
// Anti-pattern unless business logic explicitly accepts these semantics.
long begin = System.nanoTime();
Result result = target();
if (System.nanoTime() - begin > budgetNanos) {
    throw new RuntimeException("late");
}
return result;
~~~

If the target already transferred funds or sent a message, this artificial error can induce the caller to retry and trigger side effects again. If policy requires **observe-only**, record the SLO breach without altering the outcome. If policy requires reporting lateness post-completion, establish beforehand whether the caller is allowed to interpret it as a business failure.

## 5. Execution policy levels

| Policy | Function | Guarantee scope |
| --- | --- | --- |
| Observe-only | Record latency and emit alerts when overdue | Does not bound actual duration |
| Pre-invocation admission | Reject before starting if deadline already expired | Prevents launching new work through that join point |
| Bounded wait | Limit how long caller waits on future or signal | Frees caller from waiting indefinitely |
| Cooperative cancellation | Send token/interrupt/cancel handle, task exits itself | Stops only when task and resource APIs cooperate |
| API-native timeout | Configure timeout/deadline directly on I/O/client/driver | Behavior governed by that API |
| External isolation | Run hang-prone code in a terminable process/container | Can reclaim resources within isolation boundary; external side effects still need management |

Choose the lowest level that meets the actual requirement. If the goal is merely latency metrics, offloading every call onto a worker pool to enforce timeouts is unnecessary and can alter semantics. If the requirement is that the caller always stops waiting after 200 ms, bounded wait is one tool; if CPU must be reclaimed within the limit, bounded wait alone is insufficient.

## 6. Java interruption is a cooperative request to stop

In Java, `Thread.interrupt()` is commonly used to deliver an interruption request. When a thread is waiting in an interruptible API such as `Thread.sleep()`, `CountDownLatch.await()`, `BlockingQueue.take()`, or `Object.wait()`, the wait may abort with `InterruptedException`. For CPU-bound code that never checks the interrupt flag, that signal may not change control flow at all.

A computational task actively checking the signal:

~~~java
// Fragment example that can sit in a Java 17 class.
static long calculateUntilCancelled() {
    long result = 0;
    while (!Thread.currentThread().isInterrupted()) {
        result++;
        if (result == 1_000_000) {
            break; // Normal stop point for illustration only.
        }
    }
    return result;
}
~~~

For longer computations, code must pick an appropriate polling cadence: checking too rarely slows cancellation responsiveness; checking too often adds overhead. For APIs throwing `InterruptedException`, there are two standard options:

- Propagate `InterruptedException` when signature/contract allows.
- If it must be handled locally, restore the interrupt flag via `Thread.currentThread().interrupt()` before returning or letting upper layers handle it.

Example:

~~~java
// Illustrating a Runnable waiting on a blocking queue.
try {
    queue.take();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    return;
}
~~~

This snippet expects a `queue` variable from surrounding code. Never swallow `InterruptedException` and re-enter an infinite loop if the task is expected to be cancellable. Never use `Thread.stop()` to force termination: stopping a thread at an arbitrary point is unsafe and can corrupt shared state and object invariants.

Some I/O or native libraries have their own timeout/close/cancel mechanisms; interrupts do not always stop them. An aspect can supply the deadline, while the I/O implementation must translate it into the API's real cancellation/timeout mechanism.

## 7. Runnable Java 17+ example: wait expiration, cancel request, and interrupt confirmation

The example below uses `ExecutorService` and `CountDownLatch` to create a task that **genuinely blocks**. Three signals are verified separately: caller timeout, future status accepting a cancel request, and worker code receiving `InterruptedException`.

Create file **TimeoutPolicyDemo.java**:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class TimeoutPolicyDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch interruptSeen = new CountDownLatch(1);
        CountDownLatch neverReleased = new CountDownLatch(1);

        Future<String> task = executor.submit(() -> {
            started.countDown();
            try {
                neverReleased.await();
                return "COMPLETED";
            } catch (InterruptedException interrupted) {
                interruptSeen.countDown();
                Thread.currentThread().interrupt();
                return "STOPPED";
            }
        });

        try {
            if (!started.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Worker did not start");
            }

            try {
                task.get(30, TimeUnit.MILLISECONDS);
                throw new AssertionError("Unexpected completion");
            } catch (TimeoutException expected) {
                System.out.println("WAIT TIMED OUT");
                boolean accepted = task.cancel(true);
                System.out.println("CANCEL ACCEPTED: " + accepted);
            }

            if (!interruptSeen.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Worker did not acknowledge interrupt");
            }

            System.out.println("TASK SAW INTERRUPT");
            System.out.println("FUTURE CANCELED: " + task.isCancelled());
        } finally {
            executor.shutdownNow();
        }
    }
}
~~~

Compile and run:

~~~bash
javac TimeoutPolicyDemo.java
java TimeoutPolicyDemo
~~~

Output under normal execution conditions:

~~~text
WAIT TIMED OUT
CANCEL ACCEPTED: true
TASK SAW INTERRUPT
FUTURE CANCELED: true
~~~

**Analysis:**

1. `started.await` ensures the worker has started before the caller begins its 30 ms wait. The task awaits an unreleased latch, so the future cannot complete normally.
2. `Future.get(30, MILLISECONDS)` throws `TimeoutException`. This is a **wait-operation error**, not proof that the worker stopped.
3. `cancel(true)` requests transitioning the future to canceled and attempts to interrupt the running worker. For an interruptibly waiting task, the cancel request is accepted.
4. `interruptSeen.await(...)` verifies **worker code observed `InterruptedException`**. If the worker were uncooperative, this signal would never arrive even though the future reports canceled.
5. `task.isCancelled()` inspects future state; it is a distinct signal from the worker entering its interrupt handler.
6. `shutdownNow()` in `finally` requests stopping remaining tasks and does not by itself guarantee an arbitrary task has died.

The example uses finite 5-second waits so it does not hang in resource-starved environments. If the worker is not scheduled or fails to receive the interrupt within 5 seconds, the program throws `IllegalStateException`; therefore do not interpret the stdout above as a hard timing guarantee across all environments.

In the example, the worker may return `"STOPPED"` after catching interrupt, yet the future is already canceled, so the caller cannot obtain that value via `Future.get()`. Future state and task-code lifecycle are two distinct things. This program illustrates mechanisms an advice can coordinate with an executor, not a complete AOP weaving implementation.

## 8. `Future.get` timeout is not the same as `Future.cancel`

An API like `Future.get(timeout, unit)` returns the result if the future finishes within the wait duration. If expired, it throws `TimeoutException`. By contract, a timed wait operation itself **does not automatically cancel** the work.

~~~java
// Illustrative fragment; future, processValue, and recordTimeout already exist.
try {
    String value = future.get(200, TimeUnit.MILLISECONDS);
    processValue(value);
} catch (TimeoutException timeout) {
    recordTimeout();
    // Only consider future.cancel(true) depending on policy.
}
~~~

`Future.cancel(true)` attempts to request interruption if the task is running; `cancel(false)` requests canceling the future without interrupting a running task. The boolean returned by `cancel` indicates whether cancellation was accepted according to future state; it is not a promise that the task stopped CPU/I/O or cleaned up. A future might not be backed by `FutureTask`, so cancellation details depend on implementation.

A `get` call can throw `InterruptedException` if **the waiting thread itself** is interrupted; it can also throw `ExecutionException` if the task terminated with an exception. Advice must distinguish all three branches: wait timeout, caller interruption, and genuine task failure. Never convert every exception into `TimeoutException`.

## 9. `CompletableFuture.orTimeout` alters the future's outcome, not force-stopping the worker

In Java 17, `CompletableFuture.orTimeout(timeout, unit)` arranges for **that `CompletableFuture` instance** to complete exceptionally with `TimeoutException` if not already completed in time. It makes no commitment to send interrupts to stop background work producing the future.

~~~java
// Illustrative fragment; startAsyncWork creates CompletableFuture<String>.
CompletableFuture<String> stage = startAsyncWork();
stage.orTimeout(100, TimeUnit.MILLISECONDS);
~~~

Important consequences:

- The future may hold an exceptional timeout state even while the executing thread continues processing.
- Calling `completeOnTimeout(value, timeout, unit)` can give the future a fallback value even before real work finishes; that is **changing the visible outcome**, not canceling work.
- When background work later completes, the already-terminal future will not accept the new result, yet external side effects may already have occurred.
- If an aspect invokes `orTimeout` on a future returned by the target, the aspect **is mutating the original future's state**, not merely observing. Contractual permission is required.
- Cancelling a dependent stage does not automatically propagate cancellation to upstream tasks. Verify specific API contracts.

Brief comparison:

| API/mechanism | What changes on expiration | Does it truly stop the work? |
| --- | --- | --- |
| `Future.get(t, unit)` | Caller stops waiting; receives `TimeoutException` | No |
| `Future.cancel(true)` | Requests cancel flag and sends interrupt if applicable | Not guaranteed |
| `CompletableFuture.orTimeout` | `CompletableFuture` may complete exceptionally with `TimeoutException` | No |
| `CompletableFuture.completeOnTimeout` | `CompletableFuture` may complete with fallback value | No |
| HTTP/socket/driver timeout | I/O operation receives deadline per resource contract | Depends on API and execution layer |
| Task polling cancellation token | Task can exit itself and clean up | Depends on cooperative code |

Thus, if an aspect wants to **measure timeouts** without changing the contract, observe rather than inadvertently calling `orTimeout`. If the caller must receive `TimeoutException` on expiration, document this in the policy and decide separately whether to request work cancellation.

## 10. Shared deadlines across nested calls

Suppose an operation has an 800 ms budget:

~~~text
request: total deadline 800 ms
   |
   +-- validate input       100 ms
   +-- call service A       450 ms
   +-- call service B       ~250 ms remaining, minus overhead
   +-- cleanup / respond    reserve budget per policy
~~~

If each child step gets a fresh 800 ms, total duration far exceeds the deadline. An entry aspect can establish a budget context; child advices read the **remaining** time, or reject immediately when insufficient budget remains.

Within the same JVM, `System.nanoTime()` is suited for measuring elapsed durations because it does not shift with wall-clock adjustments:

~~~java
// Illustrative fragment; nextCall is declared in surrounding program.
long budgetNanos = TimeUnit.MILLISECONDS.toNanos(800);
long startedNanos = System.nanoTime();

// ... run some steps ...
long elapsedNanos = System.nanoTime() - startedNanos;
long remainingNanos = budgetNanos - elapsedNanos;

if (remainingNanos <= 0) {
    throw new IllegalStateException("Deadline exceeded before next step");
}
nextCall(remainingNanos, TimeUnit.NANOSECONDS);
~~~

When implementing, guard against zero/negative budgets, nanosecond unit conversions, overflow during addition/conversion, and rounding down to timeout 0. `nanoTime` is meaningful for comparing **durations within one JVM**, not a calendar timestamp that can be sent between machines.

When propagating deadlines across networks/processes, do not send the current JVM's raw `nanoTime` value assuming another machine shares the same origin. Transfer remaining budget or a real-time deadline with a clock-skew handling policy, then re-anchor to a monotonic clock upon entering each process.

If an operation has an 800 ms deadline while a child method has a 300 ms limit, the effective wait is `min(parent remaining time, 300 ms)`. A child method must never accidentally extend the parent deadline. Account for queuing, retries, backoff, and, if needed, reserve time for cleanup/response.

## 11. Deadlines across asynchronous boundaries

A method call may return a `CompletionStage`, `Future`, callback handle, task ID, or `Publisher` before work completes. Around advice on this call only knows **the invocation returned**. Observing real completion requires hooking the right mechanism:

| Model | Boundary for tracking deadline/cancel |
| --- | --- |
| `CompletionStage` | Completion callback and timeout policy on the appropriate stage |
| `ExecutorService` | Submission, task execution wrapper, future lifecycle |
| Callback API | Wrapper callback receiving result/error, timer and deregistration per contract |
| Stream/`Publisher` | Each subscription, terminal signals, cancellation handle |
| Queue/fire-and-forget | Consumer, operation ID, completion event, or task supervisor |
| Specialized I/O | API request/read/connect timeouts or cancel handles |

Example timeline:

~~~text
t0: around advice begins call that creates future
t1: target returns pending future; advice returns future
t2: operation deadline expires; caller receives timeout
t3: worker still runs; may or may not receive cancel request
t4: worker stops or completes late; cleanup executes
~~~

Measuring `t0 → t1` and calling it “business duration” yields a wrong metric. To know when the task actually finishes, attach a completion hook or lifecycle signal. If the system allows timing out at `t2`, record **caller timed out** separately from **work terminated at t4**, without collapsing them into one timestamp.

### Context propagation

The caller's `ThreadLocal` does not automatically follow tasks onto another executor/callback. An aspect can capture deadline/correlation ID at submission, pass it into the task or callback, restore it during execution, and clean up in `finally`. Never let an old request's context leak onto a subsequent request on a thread pool.

A practical technique is passing an explicit cancellation token via context object or task parameter. The token must be thread-safe, and long-running work must check it periodically. If the caller already left, late callbacks must check whether emitting results is still appropriate and handle races via a state machine.

## 12. Do not wrap synchronous calls in an executor unconditionally

Wrapping every synchronous target by offloading it to an executor and waiting via `get(timeout)` changes execution semantics:

1. **Thread identity:** target runs on a different thread; code relying on current thread can break.
2. **Locking:** caller holding a lock while waiting for a worker needing the same lock can deadlock.
3. **`ThreadLocal`/context:** transaction context, tracing, security identity, and locale may not propagate.
4. **Exceptions:** checked exceptions from tasks are typically wrapped in `ExecutionException` when consuming futures; throw contracts are not preserved automatically.
5. **Scheduling:** side-effect ordering may shift or interleave with other calls.
6. **Cancellation:** `cancel(true)` does not force the worker to stop if code does not cooperate.
7. **Lifecycle:** caller may close resources after timeout while the worker is still using them.
8. **Load:** pending/running tasks can pile up even when callers time out quickly.
9. **Reentrancy:** nested method calls and multi-layer aspects can spawn redundant tasks/executors, or even cycle-wait.
10. **Idempotency:** caller retrying while the old worker has not stopped can execute the same side effect multiple times.

Prefer placing timeouts on the I/O API or the async mechanism that natively owns the task. Whenever thread switching is truly needed to bound wait time, explicitly define the contract shift, cap worker/queue counts, and manage cleanup.

Weaving can give AOP more join points, yet cannot automatically make arbitrary code cancellable. Stoppability still depends on the task and executing resource.

## 13. Cancel does not mean rollback or no side effects

Suppose a funds-transfer task:

~~~text
0 ms:  send transfer command to external system
100ms: caller wait timeout expires
120ms: future cancellation requested
300ms: external system confirms transfer succeeded
~~~

At `t2` the caller may receive a timeout, yet the command sent at `t0` still gets processed externally. Retrying immediately can transfer money again if idempotency is absent. Therefore:

- Use an operation ID/idempotency key on repeatable business operations.
- When timing out at a network boundary, allow an **unknown outcome** state if confirmation is missing.
- Provide APIs to query/reconcile true state when needed.
- Retry only under a policy that accounts for idempotency and retry budget.
- Never claim cancellation rolled back a transaction.
- If a task holds exclusive resources, wait for proper termination/cleanup signals before reallocating them.

If code cannot cooperate and must not hang the JVM, isolation in a resource-managed process/container may fit better. Even then, killing a process does not automatically roll back side effects in databases or remote systems.

## 14. Cooperative cancellation should follow an explicit protocol

In high-safety systems, cancellation is a workflow rather than a single command:

1. **Request:** deadline watcher/caller requests cancellation.
2. **Delivery:** interrupt, token, or native cancellation signal reaches the worker.
3. **Acknowledgment:** worker reports receiving the request, if supported by protocol.
4. **Quiescence:** the work being stopped is no longer executing.
5. **Cleanup:** resources are safely closed or handed off.
6. **Final status:** final outcome is published: succeeded, failed, canceled, timeout, or unknown.

Races occur when a task finishes near the timeout. `cancel` can return `false` because work finished, or the future is marked canceled before cleanup completes. Policy must decide how near-deadline completion is prioritized, what outcome the caller sees, and how compensation/reconciliation is executed.

If the caller timed out and cannot wait indefinitely, it can issue a cancel request and return to the caller while a supervisor continues tracking cleanup. When work fails to stop after a bounded grace period, report “timeout; termination not confirmed” instead of logging “canceled and stopped”.

Do not substitute this protocol with merely reading `Future.isCancelled()`.

## 15. Appropriate advice and hook placement

| Insertion point | What to do | Pitfalls to avoid |
| --- | --- | --- |
| Before method invocation | Check deadline and decide whether to admit call | Assuming arbitrary running targets can be interrupted |
| Around/after-returning | Measure invocation latency and preserve result | Confusing method returned with async operation completed |
| After-throwing | Record genuine synchronous error | Classifying every exception as timeout |
| Submit task | Attach context/token, record queue timestamp | Treating submit accepted as task success |
| Task wrapper | Check cancel before running; measure execution; clean up | Releasing permit on caller timeout while worker still runs |
| Future completion | Observe real success/failure/cancellation on chosen stage | Assuming stage timeout stops the worker |
| Callback invocation | Note when callback runs; preserve error channel | Assuming callbacks always run on another thread |
| Stream subscription | Observe `onNext`/`onError`/`onComplete`/`cancel` per protocol | Subscribing extra times to measure and triggering side effects |
| Resource-native API | Configure read/connect/request deadlines | Setting timeout only on outer advice without bounding I/O |

If the AOP engine supports pointcuts matching multiple methods, the policy must also define **ignoring/merging nested deadlines** and avoid instrumenting the aspect's own timer, logging, and scheduler infrastructure, which causes reentrancy.

## 16. Retry, circuit breaker, bulkhead, and resource limits

Timeout interacts with other execution policies without replacing them.

**Retry:** if an operation has an 800 ms budget, each retry must consume only the remaining budget after previous attempts, network latency, and backoff. Do not allow unbounded retries when the prior task's termination is uncertain; avoid retrying operations with non-idempotent side effects.

**Circuit breaker:** can reject new calls when a dependency repeatedly fails/slows down. It does not stop already-running tasks. Opening a breaker and cancelling work are distinct functions.

**Bulkhead/concurrency limit:** caps concurrent workers, connections, or operations. If a permit represents a worker occupying a resource, release the permit when **the worker actually finishes**, not when the caller times out.

**Queue limit:** prevents pending tasks from growing without bound. A full queue can make an executor throw `RejectedExecutionException` synchronously at submit time; that is an admission error, not an execution timeout.

**Rate limiter:** controls only request acceptance rate, not per-request execution duration.

**Fallback:** returning an alternative value after timeout is a business policy that can mask still-running workers and mislead callers. Emit distinct telemetry for fallbacks and verify side effects.

A system can look fast because callers always time out after 100 ms, while 1,000 background tasks keep running for 30 seconds and exhaust every worker. Therefore measure both wait-timeouts and in-flight work, queue depth, non-stopped tasks, late completions, accepted/ignored cancels, and cleanup duration.

## 17. Preserving exceptions and results per policy

Timeout-related advice easily alters method contracts if exception handling lacks precision.

| Situation | Meaning | Decision needed |
| --- | --- | --- |
| Target throws `RuntimeException` | Synchronous business error | Rethrow per contract; do not auto-wrap as timeout |
| `Future.get` throws `TimeoutException` | Caller waited past limit | Report timeout; request cancel only if policy dictates |
| Caller receives `InterruptedException` | Waiting thread itself interrupted | Propagate or restore interrupt flag and exit per contract |
| Task fails; `get` throws `ExecutionException` | Exceptional work outcome | Inspect cause, propagate/transform intentionally |
| Future canceled; `get` throws `CancellationException` | Future cancellation state | Classify as cancellation; do not treat as success |
| Executor rejects task | Admission/scheduler failure | Handle per capacity/backpressure policy |
| Telemetry observer fails | Instrumentation error | Isolate per observation policy; avoid masking business outcome |

Do not catch `Throwable` and label everything `DeadlineExceeded`. When logging/metrics advice throws after a target succeeded, it can turn a successful call into a failure; isolate instrumentation failures separately. When a `CompletionStage` observation callback throws, dependent stages may fail even though the source stage succeeded. Measurement hooks should preserve future semantics unless contractually permitted to alter them.

If an API exposes timeout as a checked exception, the call signature must permit it or have a published conversion policy. Do not abuse a new unchecked exception to bypass the contract and leave callers unsure when retrying is safe.

## 18. Callbacks and multi-event streams

A callback does not necessarily run asynchronously; it may be invoked inline during registration. A one-shot callback system must arbitrate terminal state when timeout and result race closely: only one branch is published if the contract demands single completion. Ignoring a late callback on the caller side does not stop worker side effects.

For streams/`Publisher`s, timeout can mean several things:

- Waiting too long for the first element.
- Idle gap between two elements exceeding a limit.
- Total duration of a subscription exceeding a limit.
- Subscription canceled by the consumer.
- Total lifecycle of a multi-subscription event source.

These meanings differ and must bind to corresponding stream hooks/operators. An around advice on a function returning a `Publisher` only sees the `Publisher` object created, not when anyone subscribes or finishes. Never subscribe from inside advice just to await data; doing so can trigger extra work and alter side effects.

## 19. Mistakes to avoid

**Mistake 1: Checking elapsed time after return and treating it as timeout enforcement.** That is post-hoc measurement and can throw after side effects already completed.

**Mistake 2: Receiving `TimeoutException` from `Future.get` and logging “worker stopped”.** Only the caller's wait expired; the worker may still be running.

**Mistake 3: Calling `cancel(true)` and immediately reallocating exclusive resources.** A canceled future does not guarantee the worker finished cleanup.

**Mistake 4: Using `Thread.stop` to force a deadline.** Unsafe for shared data; prefer cooperative cancellation or isolation.

**Mistake 5: Creating an executor on every advice invocation.** Alters thread context, locks, side-effect order, and risks overload.

**Mistake 6: Giving each downstream call a fresh full timeout.** Causes total duration to exceed the deadline; pass remaining budget instead.

**Mistake 7: Treating timeout as rollback.** Task or external side effects may still occur; use idempotency and reconciliation.

**Mistake 8: Catching `InterruptedException` and continuing the loop.** Can disable cancellation/shutdown.

**Mistake 9: Assuming `orTimeout` stops the supplier.** A `CompletableFuture` can finish exceptionally on timeout while the supplier keeps running.

**Mistake 10: Monitoring only caller latency, ignoring still-running tasks.** Hung workers and queued tasks can pile up even when all callers “time out fast”.

## 20. Important test scenarios

Test cases that clearly distinguish these behaviors:

1. Target finishes before deadline; caller receives exact value and normal state.
2. Task blocks past limit; `get` times out without canceling task: worker can still complete later.
3. Cooperative task: `cancel(true)` accepted, worker handles interrupt and emits termination signal.
4. Uncooperative task: future reports canceled while worker keeps running; must not falsely report terminated.
5. Task completion and cancel race: caller/worker states remain consistent per contract.
6. Task canceled before scheduler starts it: execution callback may never run.
7. Caller interrupted before timeout: distinguish `InterruptedException` from `TimeoutException`.
8. I/O call has native timeout shorter than total deadline: shorter limit takes effect.
9. Nested calls and retries: total budget does not accidentally reset.
10. Caller times out after a side effect; retry uses idempotency or reconciliation.
11. Logger/observer throws: does not mask business error or alter stage outcome outside policy.
12. Slow task cleanup: future canceled state appears before cleanup; permits stay held until appropriate.
13. Overloaded executor: rejects submission, not misreported as execution timeout.
14. Context crosses threads: deadline/cancellation token propagates and cleans up properly.
15. Multi-subscription stream: each subscription has independent timers, cancellation, and terminal state.

Tests should not merely assert a `TimeoutException`; observe both **caller state** and **execution/resource lifecycle**. Under strict timing/resource requirements, also measure resilience when many tasks fail to cooperate.

## 21. Self-assessment questions

**Question 1.** Around advice invokes the target directly on one thread; after the target returns, it sees 2 seconds elapsed despite a 1-second budget. Did it enforce the timeout on time?

**Answer:** No. It only measured after the target finished. Throwing timeout after side effects can induce mistaken caller retries. Real enforcement requires task- and resource-supported cancellation/deadlines, or bounded caller waits under an explicit contract.

**Question 2.** `Future.get(200, MILLISECONDS)` throws `TimeoutException`. Has the task stopped?

**Answer:** Cannot be concluded. The future is not automatically canceled merely because `get` timed out. The caller must decide separately whether to request cancellation and observe termination if needed.

**Question 3.** `Future.cancel(true)` returns `true`, yet the worker runs a CPU loop without checking interrupts. Is anything guaranteeing the worker stops?

**Answer:** No. The future can be canceled while the worker keeps running. Cooperative checks or appropriate isolation/resource-native cancellation are required.

**Question 4.** Total deadline is 800 ms, and step A took 650 ms. How much timeout should step B receive?

**Answer:** No more than the remaining time (roughly 150 ms minus overhead and response/cleanup budget per policy), never a fresh 800 ms.

**Question 5.** A `CompletableFuture` completed exceptionally via `orTimeout`, yet the worker still sends data afterward. What risk does caller retry carry?

**Answer:** Duplicate side effects because timing out the future does not stop the work. Idempotency, operation state, and destination confirmation are required.

**Question 6.** An advice offloads a synchronous call to a worker thread for timeout enforcement. The caller holds a lock the worker needs. What is the issue?

**Answer:** Deadlock risk: caller waits for worker, worker waits for caller's lock. Switching threads can also drop `ThreadLocal`s and alter ordering; never offload execution arbitrarily.

**Question 7.** A task was canceled and `future.isCancelled()` is `true`. Can resources dedicated exclusively to that task be reused immediately?

**Answer:** Not necessarily. You must verify the worker has stopped and finished cleanup, especially when the resource might still be accessed after the future became canceled.

**Question 8.** A stream emits continuously without a normal `onComplete`. Are whole-subscription timeout and next-element wait timeout the same?

**Answer:** Different. Define the timer type and stream hook explicitly: total subscription lifetime, inter-element idle gap, or first-element wait.

## Conclusion

In AOP, **time limits are a policy; stopping a task is a capability of the execution code and the async/resource model**. Around advice can establish and propagate deadlines, reject calls whose budget expired, measure latency, bound how long callers wait, and request cancellation. However, advice cannot safely force-stop uncooperative Java code on its own. Distinguish timeouts, cancel requests, canceled futures, and actual termination; apply deadlines through task/resource-native mechanisms; govern context, retries, concurrency, and side effects; and verify both caller outcomes and worker lifecycles.