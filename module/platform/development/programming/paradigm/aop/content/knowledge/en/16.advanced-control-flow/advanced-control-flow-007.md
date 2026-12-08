# Asynchronous Flows, Callbacks, and Limits of Inferring Call Relationships in AOP

> **Learning Objectives:** Understand the differences among synchronous calls, asynchronous tasks, callbacks, continuations, and dynamic control flow in Aspect-Oriented Programming (AOP). Distinguish **callback registration** from **callback execution**, **a method returning a Future** from **task completion**, and **call-stack relationships** from **logical causal relationships**. Recognize the limits of control-flow pointcuts when hopping threads; know how to use explicit correlation metadata, clean up context, handle errors, and write tests. This article discusses general basic/advanced Aspect concepts, not tied to a specific AOP framework. Two standalone Java 17 programs include run commands and deterministic output.

## 1. Why Does Asynchronous Execution Change How We Interpret "Who Calls Whom"?

In a synchronous call stack, when A calls B, we can observe:

~~~text
A enters
    B enters
    B returns
A returns
~~~

In an asynchronous model:

~~~text
Thread T1:
    A submits task
    A returns

Thread T2:
    task starts later
    task performs B
    task completes

Some callback:
    observes completion
~~~

B may still belong to the same logical request as A, yet when B executes, **A's stack frame may have already vanished**. The fact that A submitted the task does not prove B is running beneath A's dynamic call stack.

Therefore, separate three questions: **who schedules the work**, **who is currently executing on the present thread**, and **how the logical/causal relationship between the two steps is represented**.

## 2. Foundational AOP Concepts

A **join point** is a kind of point/event in the execution model that the tool can recognize. A **pointcut** is a condition selecting points. **Advice** is additional behavior at selected points. **Weaving or interception** is the mechanism combining advice with the program.

Some models have pointcuts based on **dynamic control flow**: selecting join points lying within the active dynamic scope of another join point. That does not automatically equate to logical flow across multiple threads.

Not every AOP tool supports callback registration, callback execution, task submission, constructors, field accesses, or method calls with the same coverage. Verify the **join point model** and **runtime path** before concluding an event can be observed by advice.

## 3. Four Types of Relationships to Distinguish

| Relationship | Meaning | Example |
|---|---|---|
| **Synchronous call** | Call on the current call stack | handle calls validate |
| **Submission** | Handing work off to a scheduler | executor.submit |
| **Completion dependency** | Later stage depends on completion of earlier stage | thenApply after supplyAsync |
| **Logical correlation** | Two operations tagged with the same request context | same traceId |

Sharing a traceId **does not prove** two operations have a direct caller/callee relationship. A completion dependency **does not prove** the callback shares a stack with the method that registered it.

A proper AOP diagram must identify **which evidence backs each kind of relationship**, rather than collapsing everything into "flow."

## 4. Synchronous: `cflow` Scope Remains on the Stack

Diagram:

~~~text
process()
   validate()
      check()
   load()
process() returns
~~~

If the AOP tool has control-flow pointcuts, join points for validate, check, or load can be selected under process's scope **while process is active**, strictly per the tool's definition.

Notes:

- A control-flow pointcut is a **dynamic** condition, not just looking at a static call graph.
- Unexecuted branches do not produce corresponding runtime join points.
- Recursive/nested calls have multiple invocations of the same method.
- An outer around advice can short-circuit, preventing inner points from occurring.
- Some models distinguish including the flow-opening point from selecting only points below it, typically via expressions like cflow/cflowbelow.

The names and semantics of such expressions **are not a universal API across every AOP runtime**.

## 5. Thread Hop: `cflow` Does Not Inherently Follow the Task

When A submits a Runnable and then returns:

~~~text
T1 stack: A → executor.submit(...) → return
T2 stack: workerLoop → task.run() → work()
~~~

The task running on T2 has a **different call stack**. A pointcut dynamically observing A's cflow on T1 does not automatically extend to T2 simply because the task was created by A.

An engine might provide an extension supporting async context, yet you must check that extension's contract. Otherwise, you need explicit **correlation/scope propagation**, independent of call-stack semantics.

**Logical request lifetime can outlive the lifetime of individual method invocations or individual threads.**

## 6. Method Call Differs from Method Execution

In asynchronous code, there are distinct events:

~~~text
Caller calls executor.submit(task)
Executor processes submission
Worker later calls task.run()
Task executes work()
~~~

If the model supports both method call and method execution, each event can have its own join point. An aspect on the **method call of submit** is not automatically an aspect on the **method execution of run**.

A proxy wrapping an executor can observe submission without necessarily observing code inside the Runnable. A method-execution weaving mechanism can observe task.run if that bytecode was woven, yet still cannot automatically infer the parent request from another thread.

Hence **interception coverage** and **assigning causal relationships** are two independent problems.

## 7. Callback Registration Differs from Callback Execution

Consider:

~~~text
future.thenApply(callback)   // registration
...
callback.apply(value)        // execution
~~~

Registration does not mean execution. The callback may run later, on another thread, or a success-branch callback may never run if the upstream future completes exceptionally.

When writing advice, ask:

1. Am I selecting the API call that registers the callback?
2. Am I selecting the method execution of the callback?
3. Am I selecting the future completion event?
4. Am I selecting the final outcome of the entire chain?

These four events cannot substitute for one another. A "callback registered" log does not prove the callback ran, let alone that it succeeded.

## 8. Callbacks Are Not Guaranteed to Always Get a New Thread

With CompletableFuture, non-Async dependent actions may run on a thread participating in completion or performing dependent registration per the API contract. Async variants use the designated facility/executor.

Do not assume:

- thenApply always runs on the registering thread.
- thenApplyAsync always spawns a brand-new thread for every callback.
- Whichever callback is registered first is guaranteed to execute first.
- A running callback has the same ThreadLocal context as the caller.
- If a callback is registered once, its body is guaranteed to be entered once across all completion outcomes.

Use actual executors and completion boundaries to determine what conclusions are valid.

## 9. Method Returning Future Is Not Task Completion

An operation can:

~~~text
submitAsync()
    schedules task
    returns CompletableFuture immediately

later:
    task starts
    task finishes
    future completes
~~~

Advice around method submitAsync may see a **normal return** as soon as the handle is returned. If the task later throws an exception, an after-throwing advice solely around submitAsync will not necessarily see that error.

Distinguish:

- **Submission latency:** time spent by the caller making the scheduling call.
- **Execution duration:** time spent by the worker actually running the task.
- **End-to-end latency:** time from root boundary to defined logical completion.

Do not name a metric end-to-end if advice measures only up to the Future return.

## 10. ThreadLocal Does Not Automatically Become Async Request Context

Java ThreadLocal attaches values to the **current thread**. If caller T1 sets requestId=R1 and then submits a task for T2, a normal ThreadLocal on T2 does not automatically hold R1.

~~~text
T1: context=R1
    submit task

T2: context may be absent
    execute task
~~~

T2 can also carry **stale context from a previous task** if code forgets cleanup on a thread pool.

Therefore:

- Capture an allowed snapshot at the submission boundary.
- Pass the snapshot explicitly to the task/callback.
- Have the worker install scope on the executing thread itself.
- Have the worker clean up scope in finally or an equivalent mechanism upon completion.
- Do not try to remove the worker's entry from the caller thread.

A properly copied correlation ID does not mean a dynamic cflow pointcut expanded across threads.

## 11. Java 17 Example #1: ThreadLocal Limits Across an Executor

This program uses a single-worker executor so output order is deterministic. It shows synchronous calls see context, unwrapped tasks do not automatically see it, and snapshot-wrapped tasks install context properly and then remove it.

This is plain Java, **not a weaving engine**.

Save **`AsyncBoundaryDemo.java`**:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class AsyncBoundaryDemo {
    private static final ThreadLocal<String> CONTEXT =
            new ThreadLocal<>();

    static void synchronousWork() {
        System.out.println("[sync] context=" + CONTEXT.get());
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            CONTEXT.set("REQ-1");
            try {
                System.out.println("[main] context=" + CONTEXT.get());
                synchronousWork();

                executor.submit(() ->
                    System.out.println("[worker-unwrapped] context="
                            + CONTEXT.get())
                ).get();

                String snapshot = CONTEXT.get();
                executor.submit(() -> {
                    CONTEXT.set(snapshot);
                    try {
                        System.out.println("[worker-wrapped] context="
                                + CONTEXT.get());
                    } finally {
                        CONTEXT.remove();
                        System.out.println("[worker-wrapped] cleared="
                                + CONTEXT.get());
                    }
                }).get();

                System.out.println("[main] after-submit="
                        + CONTEXT.get());
            } finally {
                CONTEXT.remove();
                System.out.println("[main] cleared=" + CONTEXT.get());
            }
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Run with JDK 17:

~~~bash
javac AsyncBoundaryDemo.java
java AsyncBoundaryDemo
~~~

**Exact stdout:**

~~~text
[main] context=REQ-1
[sync] context=REQ-1
[worker-unwrapped] context=null
[worker-wrapped] context=REQ-1
[worker-wrapped] cleared=null
[main] after-submit=REQ-1
[main] cleared=null
~~~

### 11.1. Reading the Output

The `synchronousWork` call uses **the same main thread** and therefore sees REQ-1. The unwrapped task runs on another worker and lacks main's ThreadLocal. The wrapped task receives the snapshot via the lambda and explicitly sets it on the worker.

The worker's remove does not affect main's ThreadLocal entry, because each thread has its own binding. Main removes in its own finally block.

### 11.2. Limitations of the Demo

The wrapped task uses simple set/remove because the worker initially had no valid parent context. If a nested scope has a previous context, you must **restore previous**, rather than blindly removing.

The example passes only a non-sensitive String. In practice, snapshots should be immutable, small, and contain only permitted data. Logical context needs its own lifecycle if the task outlives the initial request.

## 12. Root Scope and Nested Scope Must Not Clean Up Identically

A root scope:

~~~text
before: no context
enter A
execute
close A: remove
~~~

A nested scope:

~~~text
enter A
    enter B
    close B: restore A
close A: remove
~~~

If every advice always calls remove at the end, inner B can destroy A's context on the same call stack.

A scope abstraction should record:

1. Previous value before enter.
2. Owner thread.
3. Installed value.
4. Closed status.
5. LIFO closing rule.

**Calling `ThreadLocal.remove` from another thread affects only the calling thread**, not the worker. For async, each execution boundary should open/close its own scope.

## 13. `InheritableThreadLocal` Does Not Solve Per-Task Propagation

InheritableThreadLocal can initialize values for a child thread when the thread is created. Thread pools, however, keep workers alive long-term and dispatch many tasks to them afterward.

A value inherited at worker creation time **does not reliably represent the current request** when the worker runs its ten-thousandth task.

Do not treat InheritableThreadLocal as a default per-submit context propagation mechanism. Check thread creation timing, task boundaries, capture, cleanup, and data sources.

## 14. `CompletableFuture` Has Multiple Completion Boundaries

A chain:

~~~text
Caller registers supplier
    |
supplyAsync returns future F
    |
Worker executes supplier
    |
F completes normally or exceptionally
    |
dependent callback becomes eligible
    |
callback executes
    |
downstream future G completes
~~~

Important facts:

- F returning to the caller before F completes is normal.
- A callback being **registered** does not mean it ran.
- A success-branch callback may never execute when F is exceptional.
- A callback can fail itself, making G exceptional even though F was normal.
- A recovery callback can make G normal even though F was exceptional.
- G has its own outcome, not merely "an extra log" for F.

To measure a logical request, pick the exact future/stage representing the completion boundary to observe.

## 15. TraceId, SpanId, and Parent Are Not Automatically Inferred from Cross-Thread Stacks

An observability model may have:

~~~text
traceId = T-1
root span = R
task span = A, parent=R
callback span = C, parent=A
~~~

Parent relationships are **explicitly modeled**, not automatically emerging from tasks sharing the same traceId.

Two events sharing a traceId prove only that they were tagged with the same correlation ID in data. From that, do not infer:

- The first event directly called the second event.
- They ran on the same thread.
- They belong to the same dynamic control-flow pointcut.
- They have a parent-child relationship.
- Both succeeded.
- The metadata came from a trusted source.

With fan-in, an event can depend on multiple sources and need **links** or another dependency model instead of arbitrarily assigning a single parent.

## 16. Java 17 Example #2: Callbacks and Explicit Causal Metadata

This example uses an immutable record carrying traceId/spanId/parentSpanId across stages, then illustrates exceptional completion and recovery.

Save **`AsyncCallbackTraceDemo.java`**:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class AsyncCallbackTraceDemo {
    record Trace(String traceId, String spanId, String parentSpanId) {}

    record StepResult(String value, Trace trace) {}

    static String describe(Trace t) {
        return "trace=" + t.traceId()
                + " span=" + t.spanId()
                + " parent=" + t.parentSpanId();
    }

    static Throwable unwrap(Throwable error) {
        if (error instanceof CompletionException
                && error.getCause() != null) {
            return error.getCause();
        }
        return error;
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Trace root = new Trace("T-1", "root", "-");
            System.out.println("[caller] " + describe(root));

            CompletableFuture<StepResult> task =
                    CompletableFuture.supplyAsync(() -> {
                        Trace child = new Trace("T-1", "task", "root");
                        System.out.println("[task] " + describe(child));
                        return new StepResult("OK", child);
                    }, executor);

            CompletableFuture<String> callback =
                    task.thenApplyAsync(result -> {
                        Trace next = new Trace(
                                result.trace().traceId(),
                                "callback", result.trace().spanId());
                        System.out.println("[callback] "
                                + describe(next));
                        return result.value() + "-DONE";
                    }, executor);

            System.out.println("[caller] result=" + callback.join());

            CompletableFuture<String> failed =
                    CompletableFuture.supplyAsync(() -> {
                        System.out.println("[failed-task] execute");
                        throw new IllegalStateException("boom");
                    }, executor);

            CompletableFuture<String> recovered =
                    failed.handleAsync((value, error) -> {
                        if (error != null) {
                            Throwable cause = unwrap(error);
                            System.out.println("[error-callback] "
                                    + cause.getClass().getSimpleName()
                                    + ": " + cause.getMessage());
                            return "RECOVERED";
                        }
                        return value;
                    }, executor);

            System.out.println("[caller] error-result="
                    + recovered.join());
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Compile and run on JDK 17:

~~~bash
javac AsyncCallbackTraceDemo.java
java AsyncCallbackTraceDemo
~~~

**Exact stdout:**

~~~text
[caller] trace=T-1 span=root parent=-
[task] trace=T-1 span=task parent=root
[callback] trace=T-1 span=callback parent=task
[caller] result=OK-DONE
[failed-task] execute
[error-callback] IllegalStateException: boom
[caller] error-result=RECOVERED
~~~

### 16.1. Parent–Child Is Designed Metadata

Task has parent=root **because the code set it so**; callback has parent=task **because StepResult passed metadata from task to callback**. Nothing inferred it from main's call stack to the worker.

This is an example of building an **intentional correlation model**, not proof that every async callback must be a child span of the future supplier.

### 16.2. Why Does the Error Callback See `boom`?

The supplier failed, so the failed future completed exceptionally. `handleAsync` receives `error`, unwraps one `CompletionException` layer if present, and logs `IllegalStateException: boom`.

After `handleAsync` returns `RECOVERED`, **the downstream future completes normally**. That does not mean the original task "never failed."

Separate **attempt failure** from **recovered final outcome**.

### 16.3. Why Is Stdout Deterministic?

The single-thread executor runs scheduled tasks sequentially; the caller joins on the downstream future before scheduling the error branch. Hence line ordering in the example is deterministic without guessing thread scheduling.

Do not infer from this that callbacks in every library or tasks across multiple workers always share a fixed order.

## 17. `CompletionException` and `ExecutionException`

In Java, calling `CompletableFuture.join` can throw `CompletionException` wrapping the root error. `Future.get` can throw `ExecutionException` along with other checked exceptions per API.

If advice logs only the wrapper class, readers may not know which task or callback actually originated the error.

Inspect the **cause chain** properly, while also recognizing that a new exception may be thrown in a callback and become the cause of a downstream failure.

Do not use an outer method's normal return to conclude there was no async exception. **Task exceptions are usually stored on the future or passed to completion callbacks**, rather than exiting through the caller's stack at submission time.

## 18. Recovery and Observability Must Distinguish Boundaries

Suppose a task throws IOException E; a recovery callback reads the error and returns a fallback.

~~~text
Task A: FAILED(E)
    |
Recovery callback: returns FALLBACK
    |
Request result stage: NORMAL(FALLBACK)
~~~

An observer of the task may record failed, while an observer of the final stage records recovered success. The two conclusions do not conflict if named clearly.

However, a fallback must make business sense. A callback must not "swallow errors" merely to reduce log counts if callers need the exception to roll back, retry, or fail fast.

## 19. Fan-Out Creates Multiple Branches Without a Direct Caller

A request can submit two independent tasks:

~~~text
            Request R
             /     \
          Task A   Task B
             \     /
             Combine
~~~

Task A does not necessarily call Task B. Even if log A appears before log B, log order does not prove a direct call relationship.

The Combine step depends on both A and B, so a single-parent model cannot represent all dependencies. You can use links or an appropriate causal graph.

Do not use timestamps alone to invent causal edges: scheduling, buffering, clock accuracy, and synchronization all affect observed order.

## 20. Fan-In, `allOf`, and Completion Conditions

When multiple futures are combined, distinguish:

- Whether each task has **started**.
- Whether each future has **completed**.
- Whether outcomes were normal or exceptional.
- Whether the aggregate step actually ran.
- Whether aggregate runs only when dependencies are normal.
- Which future the caller awaits: one branch or the combined result?

Advice observing Task A's submission is not enough to prove Task B completed, nor enough to mark the end-to-end request successful.

If the aggregate future is exceptional, inspect causes from dependencies or callbacks rather than attributing the error to the submit method.

## 21. Multiple Callbacks Are Not Inherently a Chain

A single future can have callbacks A, B, C **registered independently**. They can be three dependent actions on the same upstream stage, not A calling B and B calling C.

~~~text
Future F
  +-- callback A
  +-- callback B
  +-- callback C
~~~

Do not assign parent spans from the log order A, B, C and infer an A→B→C chain. If they are sibling dependencies, the model must reflect that relationship.

A callback object registered in multiple places also differs from **one specific execution** of that callback.

## 22. Retries Can Produce Multiple Task Attempts

A logical request R can have:

~~~text
R
 +-- Attempt 1: throws E
 +-- Attempt 2: returns OK
 +-- Final outcome: OK
~~~

If metrics count requests and task attempts, the two numbers can differ.

An around advice outside retry may run once, whereas advice inside retry is entered multiple times. With async retries, attempts can run on different threads and produce distinct futures.

A failed attempt does not prove all its side effects were rolled back. Retries require clear idempotency and exception classification policies.

## 23. Timeouts and Cancellation Do Not Prove a Task Stopped

The caller may time out at T1, while the task keeps running until T2.

~~~text
Caller stops waiting at T1
Worker finishes at T2
T1 precedes T2
~~~

Do not assume that once `Future.cancel` is called, all join points inside the task stop occurring immediately.

If a policy uses ThreadLocal on the worker, cleanup must execute when the **worker scope actually finishes**, not by calling `ThreadLocal.remove` from the caller thread.

Tracing should distinguish events such as `cancel_requested`, `task_cancelled`, and `task_completed_after_timeout` when appropriate.

## 24. Happens-Before Is Not Call-Stack Ancestry

Some Java concurrency APIs have **memory consistency guarantees**; for instance, `Future.get` on `ExecutorService` makes memory effects visible after task completion per contract.

However:

- **Happens-before** is a relation in the Java Memory Model.
- **Completion dependency** is an API-level stage relationship.
- **Stack ancestry** is an active caller/callee relationship.
- **Trace parent/link** is a designed observability model.

They do not substitute for one another. A task can publish a result safely to a caller without ever sitting on the same call stack as the caller.

## 25. Proxy/Weaving and Callback Coverage

A proxy intercepting `executor.submit` may observe only **submission**. If `task.run` does not go through a proxy, proxy advice on submit will not automatically record execution inside the task.

A bytecode weaving engine may observe `task.run` if the class and method execution kind are supported, yet that still does not tell **which logical request created the task**.

In particular, self-invocation, final/static/private methods, and class loading can affect different proxy or weaving mechanisms differently. Do not apply a single blanket rule across all engines.

Test the **actual call paths**, not just pointcut expressions.

## 26. Security and Context Data

Trace context may carry actor or tenant info. A snapshot sent to a worker must be vetted:

- Do not automatically copy tokens, cookies, or raw payloads unnecessarily.
- Actor/tenant must come from an authenticated source.
- Do not use matching traceIds as evidence of authorization.
- Do not retain large object graphs across long-lived futures.
- Do not use a static mutable `currentRequest` in a singleton aspect.
- Do not let request B inherit stale context from A via thread pool reuse.
- Do not put per-event `requestId` into metrics labels with unbounded cardinality.

Immutable records reduce shared-mutation risks yet **do not by themselves guarantee the metadata source is trustworthy**.

## 27. Mandatory Test Matrix

| Scenario | What to test |
|---|---|
| Synchronous A calls B | Stack relationship valid at runtime |
| A submits task then returns | Task execution differs from submission |
| Method returning Future | Not equated with task completion |
| Callback registration | Not counted as callback execution |
| Default worker ThreadLocal | Caller context not auto-copied |
| Task wrapper with snapshot | Worker sees proper context |
| Worker finally cleanup | Next task sees no stale context |
| Callback registered on failed future | Success transform not marked as having run |
| handle recovery | Upstream failed, downstream normal |
| Callback throws error itself | Downstream future exceptional |
| Fan-out A/B | Do not invent A as B's parent |
| Fan-in aggregate | Multi-dependency relations represented |
| Retry with two attempts | Request count differs from attempt count |
| Timeout before task stops | Task not falsely recorded as finished |
| Callback on another executor | Scope opens/closes on proper thread |
| Direct target call | Not assumed to pass through proxy |
| Sensitive context data | Minimal snapshot, trusted source |
| Nested context | Restores previous cleanly in LIFO order |

In concurrent tests, avoid asserting a total order not guaranteed by the API. Assert **guarantees actually provided** and business-meaningful data.

## 28. Diagnostic Procedure When Call Relationships Are Wrong

1. Determine whether the event is call, execution, submit, registration, callback invocation, or completion.
2. Check join point kinds supported by the engine.
3. Verify the call passes through a proxy or woven bytecode.
4. Identify which thread runs each event.
5. Identify which futures/stages are upstream/downstream.
6. Check when the callback was registered and whether it actually ran.
7. Check the executor and Async/non-Async callback variant.
8. Locate where context is captured and propagated.
9. Check scope cleanup and stale ThreadLocals.
10. Distinguish traceId from spanId and parent/link.
11. Check fan-out/fan-in and multiple dependencies.
12. Distinguish attempt failure from final outcome.
13. Inspect exception causes and completion wrappers.
14. Check cancellation/timeout while tasks keep running.
15. Write a reproducible test with explicit executor/scope.

Do not just tweak logging order to look "right" while causal edge metadata remains wrong.

## 29. Common Misconceptions

**Misconception 1:** callback registration means the callback ran.

**Misconception 2:** a method returning a Future means the task is done.

**Misconception 3:** the caller's dynamic control flow automatically spans across thread pools.

**Misconception 4:** ThreadLocal automatically carries context to workers.

**Misconception 5:** InheritableThreadLocal automatically passes the right value for each pooled task.

**Misconception 6:** sharing a traceId proves direct caller/callee relation.

**Misconception 7:** logging A before B proves A created B.

**Misconception 8:** every callback on a future has the previous callback as its parent.

**Misconception 9:** intercepting submit suffices to measure task execution duration.

**Misconception 10:** after-returning on a submit method proves logical work succeeded.

**Misconception 11:** after-throwing around submit automatically sees exceptions thrown later by the task.

**Misconception 12:** retries repeat only business logic, not inner advice.

**Misconception 13:** Future.cancel guarantees the task stops immediately.

**Misconception 14:** happens-before relationships automatically define trace parents.

**Misconception 15:** woven task.run automatically possesses parent request metadata.

These mistakes share one root cause: **equating different boundaries**.

## 30. Design Checklist for Advice in Asynchronous Systems

- [ ] Have I defined the exact event I need to observe?
- [ ] Does the pointcut select only join point kinds supported by the tool?
- [ ] Have I distinguished submission from task start and completion?
- [ ] Have I distinguished callback registration from execution?
- [ ] Have I distinguished method return from Future completion?
- [ ] Am I using dynamic cflow within its bounds, without assuming arbitrary cross-thread extension?
- [ ] Is a context snapshot created and passed at the right boundary?
- [ ] Does the worker open and clean up context on the right thread?
- [ ] Does nested context restore previous cleanly in LIFO order?
- [ ] Have I distinguished parent from link and correlation?
- [ ] Are fan-out/fan-in dependencies modeled accurately?
- [ ] Are recovery and retry counted properly by attempts/outcomes?
- [ ] Are exceptional completions and causes tracked?
- [ ] Are timeouts/cancellations not treated as instant task stops?
- [ ] Am I avoiding logging sensitive data or excessive raw context?
- [ ] Do tests avoid unfounded thread-scheduling/ordering assumptions?
- [ ] Is there an integration test verifying actual proxy/weaving coverage?

## 31. Self-Check Questions

### Question 1: cflow and Executors

A submits a task and returns. The task runs on another thread later. Does the task belong by default to A's active dynamic cflow?

**Answer:** no. Scheduling relationships and call-stack extent are two different concepts.

### Question 2: Callbacks

Logs show `thenApply` was registered, yet the upstream future completed exceptionally. Does that prove the transform ran?

**Answer:** no. Normal callbacks are usually not entered on exceptional paths.

### Question 3: Method Return

Advice around `submitWork` observes a normal Future return. Is the work guaranteed done?

**Answer:** no. The task may run later and fail.

### Question 4: TraceId

A and B have traceId=T1. Did A necessarily call B directly?

**Answer:** no. You need evidence-backed parent/link or causal edges.

### Question 5: ThreadLocal

Caller sets context=R1, and worker uses the same ThreadLocal key. Does worker automatically receive R1?

**Answer:** ThreadLocal usually does not transfer values across threads automatically. Appropriate propagation is needed.

### Question 6: Fan-in

A callback combines two futures A/B. Must the callback have only parent=A because A logged before B?

**Answer:** no. It depends on both; links/dependency graphs may be needed.

### Question 7: Recovery

Task throws an error, and a handle callback returns RECOVERED. Did the task succeed?

**Answer:** no. Upstream failed, downstream recovered.

### Question 8: Retry

A request retries three attempts. Must request count and attempt count be equal?

**Answer:** no.

### Question 9: Timeout

Caller times out before worker stops. Can the task be marked completed right when caller times out?

**Answer:** no if the metric defines actual task completion.

### Question 10: Proxy

A proxy intercepts submit, yet the callback executes outside the proxy. Does advice on submit automatically measure callback execution?

**Answer:** no. Instrumentation at the actual execution boundary is needed.

### Question 11: Happens-before

`Future.get` completes and provides memory guarantees. Does that automatically prove the worker was on the caller's stack?

**Answer:** no. Memory ordering differs from call-stack ancestry.

### Question 12: Cleanup

Task A leaves ThreadLocal=R1 on a pool worker. Task B runs afterward. What is the risk?

**Answer:** B can read stale context R1. `finally`/scoped cleanup on the worker is required.

## 32. Summary

**Asynchronous flows, callbacks, and continuations change how call relationships are interpreted**: a logical request can continue after the calling method has returned and across different threads. One should not use call-stack relationships on one thread to infer every causal edge of scheduled tasks.

Key principles:

- **Registration, execution, and completion are three separate boundaries.**
- **A method returning a Future does not mean the Future has completed.**
- **Dynamic cflow does not follow async tasks across threads by default.**
- **ThreadLocal requires explicit propagation and cleanup at every execution boundary.**
- **Sharing a traceId is only correlation, not proof of parent–child.**
- **Fan-out/fan-in create dependency graphs, not always a caller/callee tree.**
- **Retries, recovery, exceptions, cancellation, and timeouts make per-layer outcomes differ.**
- **Pointcut/weaving coverage and causal metadata must be verified independently.**
- **Tests should prove event boundaries, task counts, callback execution, causes, and scope isolation**, not just two log lines sharing one requestId.

**Critical question before writing an async aspect:** *Am I observing a synchronous call, a scheduling event, a task execution, a callback invocation, or logical completion — and what evidence permits me to connect this event to the rest of the work?*
