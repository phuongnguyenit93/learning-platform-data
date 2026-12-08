# Context Limits When Work Moves to Another Thread or Task

In **Aspect-Oriented Programming (AOP)**, a pointcut can select join points based on **execution context**: the running method, target object, arguments, control flow, request-attached info, or state supported by the AOP tool. These conditions are straightforward within a synchronous call chain, yet important limits arise when work is **handed off to another thread, executor, callback, future, or task**.

**Central principle:** *The context of the current call does not automatically become the context of work executing elsewhere.* Advice seeing info when submitting a task does not mean advice running when the task executes also sees it. Which **join point**, at **what time**, on **which thread** a pointcut is evaluated, and what data **crosses boundaries**, determine the outcome.

For example, while a method processes request `REQ-17`, it submits a task to a thread pool. Advice on the submitting method sees `REQ-17`; advice running on the worker thread may not see this ID, even though the task belongs to the same business request. If the worker thread is reused, it may even carry **stale context** if the author fails to clean up properly.

> This lesson analyzes AOP at a general model level, covering fundamentals and advanced topics. No single context-propagation mechanism or pointcut language is universal across all AOP tools. The Java 17+ example demonstrates practical limits using Java SE APIs and a small interceptor, clearly distinguishing pointcut logic from guards inside advice.

## 1. First: what is “context” in AOP?

A **join point** is a point AOP can intercept, such as a method call or execution, if supported by the tool. A **pointcut** selects join points; **advice** executes additional behavior there. When speaking of “contextual pointcuts”, we want selection based on data tied to an execution moment/path rather than purely static metadata like class name and signature.

We can distinguish these groups of information:

| Context group | Example | Changes across task handoff? |
| --- | --- | --- |
| **Static join point** | Signature `process(String)`, declared type | Does not change merely by switching threads, though the new execution point may be another method |
| **Object/method** | Target, receiver, executing method | Can persist if references are passed; does not automatically guarantee thread safety |
| **Arguments** | `OrderCommand`, order ID | Can be passed to the task; mutable data may change before the worker reads it |
| **Control flow** | Inside the call chain of `checkout()` | Synchronous call stacks do not automatically span to another thread |
| **Thread-local** | Trace ID, correlation ID, authenticated identity | Bound to a thread by default; other threads do not see it automatically |
| **Task context** | Deadline, cancellation, request context | Available only when intentionally passed or restored by APIs/runtime |
| **Distributed context** | Trace headers, correlation ID on messages | Must be serialized/transmitted across process boundaries; requires verifying trusted data |

Distinguish **information passed as arguments** from **information implicitly attached to the execution environment**. A function receiving `requestId` directly still knows the request ID on another thread; however, `ThreadLocal.get()` accesses only the current thread's value.

### Call context is not “all data currently in the application”

An aspect does not automatically know every caller local variable, entire stack frame, or all live objects. It sees only what the **join point kind, tool APIs, and context-propagation mechanisms** supply. Even with *control-flow* pointcuts, “being inside a call flow” usually applies to the active synchronous call chain, not automatically covering work scheduled for later.

## 2. Crucial boundaries: call stack, thread, and task

Consider a synchronous program:

```text
Thread A
  Controller.handle()
    -> Service.process()
       -> Repository.save()
          -> return
       -> return
    -> return
```

If an AOP mechanism supports selecting by **dynamic control flow**, a join point inside `Repository.save()` can be treated as lying inside the call chain originating from `Controller.handle()`, depending on tool semantics.

Now replace the direct call with task submission:

```text
Thread A                               Thread B
Controller.handle()
  -> Executor.submit(task)
  <- Future returned
  -> continues or returns                task.run()
                                          -> Service.process()
                                             -> Repository.save()
```

There is no **continuous synchronous call stack** between the two sides. Thread A executes task submission; Thread B executes `task.run()` independently. Even though business intent links them causally, that relationship does not automatically become an AOP stack relationship.

Hence three concepts must remain separate:

- **Call stack:** chain of active invocation frames on one thread.
- **Execution context:** data and conditions observable at a specific join point.
- **Causal/request context:** information linking work belonging to the same request, capable of spanning threads or processes when explicitly propagated.

A pointcut “running inside call chain X” may fail to match on the worker, whereas a condition “request ID transferred to the worker starts with Y” can still match if the AOP runtime supports inspecting that request context.

## 3. What does ThreadLocal solve, and what does it not solve?

In Java, `ThreadLocal<T>` lets each thread store an independent value under the same `ThreadLocal` variable. This holds implicit context that code on the **same thread** can read without passing it through every parameter.

Conceptual example:

```java
// Illustrative code, placed inside an appropriate class.
static final ThreadLocal<String> TRACE_ID = new ThreadLocal<>();

TRACE_ID.set("REQ-17");
String currentTrace = TRACE_ID.get(); // "REQ-17" on the current thread.
TRACE_ID.remove();
```

Key facts to understand:

1. Calling `set` on Thread A does not set the value for Thread B.
2. `get` on Thread B can return `null` if Thread B has no value set.
3. With thread pools, **Thread B is reused** across multiple tasks. If an earlier task fails to clean up `ThreadLocal`, a later task can misread stale data.
4. `remove()` clears the current thread's binding; inside a temporary scope that had an earlier value, you must **restore that prior value properly** rather than clearing unconditionally.
5. Storing a mutable object in `ThreadLocal` does not make that object thread-safe if it is shared with other threads through another path.

Therefore, using `ThreadLocal` to support advice does not mean **context propagation** is solved. It only solves context access **within a single thread**.

### A quick check question

If `AuditAspect` selects behavior based on `TRACE_ID.get() != null`, what happens when calling the exact same target method from a thread pool? The answer depends not only on method signature: it depends on **whether the executing thread has that binding** at the exact moment advice is evaluated.

## 4. Context propagation: what must cross the boundary?

**Context propagation** is the act of **capturing, transporting, restoring, and cleaning up** required context parts when work moves to another execution environment.

A safe lifecycle typically has four stages:

```text
Caller thread                 Task queue                Worker thread
     |                            |                           |
  Capture                      enqueue                  Restore context
  snapshot  --------------------> task ---------------------> enter advice
     |                                                        |
 caller continues                                        run target
                                                              |
                                                        finally restore
                                                        previous context
```

Clearly decide **when to capture context**: when creating the `Runnable`, when calling `submit`, when registering a callback, or when emitting an event? If context values change between moments, capture timing alters results.

**Do not automatically copy all ThreadLocal variables of a thread.** Many values are unsuitable for transfer: connections, transactions, thread-bound resources, sensitive identity data, or mutable-state objects. Usually a **small, intentional, immutable snapshot** suffices—carrying only correlation IDs, trace parent, deadlines, or permitted attributes.

### Snapshot vs. shared reference?

If context holds a reference to a mutable object, “capturing context” may copy only the **reference**, not its state. If the caller mutates the object after submitting work, the worker can observe new contents or a race condition. An immutable `record` holding simple data makes semantics clearer; nested mutable objects still require true snapshots or guarantees against mutation.

## 5. Runnable Java 17+ example: advice losing context on an executor

This example models a contextual aspect: when a `perform(...)` call goes through the proxy, the handler prints an advice line only if the **current thread's ThreadLocal** contains a trace ID starting with `REQ-`. The example tests two execution paths: submitting a task directly to an executor vs. submitting a task wrapped to carry context.

It uses **Java SE** with no frameworks. The handler is **context-guarded interception**, not an engine supporting a full dynamic pointcut language.

Save file **`AopContextHandoffDemo.java`** (UTF-8):

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class AopContextHandoffDemo {
    record RequestContext(String traceId) { }

    static final ThreadLocal<RequestContext> CURRENT = new ThreadLocal<>();

    interface TaskAction {
        void perform(String label);
    }

    static final class TaskActionImpl implements TaskAction {
        @Override
        public void perform(String label) {
            System.out.println("target " + label + " " + currentTrace());
        }
    }

    static String currentTrace() {
        RequestContext context = CURRENT.get();
        return context == null ? "NONE" : context.traceId();
    }

    static void setContext(RequestContext context) {
        if (context == null) {
            CURRENT.remove();
        } else {
            CURRENT.set(context);
        }
    }

    // Illustrates advice depending on context on the executing thread itself.
    static TaskAction withAdvice(TaskAction target) {
        return (TaskAction) Proxy.newProxyInstance(
                TaskAction.class.getClassLoader(),
                new Class<?>[] { TaskAction.class },
                (proxy, method, args) -> {
                    RequestContext context = CURRENT.get();
                    if (method.getDeclaringClass() == TaskAction.class
                            && method.getName().equals("perform")
                            && context != null
                            && context.traceId().startsWith("REQ-")) {
                        System.out.println(
                                "advice " + context.traceId() + " " + args[0]);
                    }

                    try {
                        return method.invoke(target, args);
                    } catch (InvocationTargetException error) {
                        throw error.getCause();
                    }
                });
    }

    // Capture when creating wrapper; restore prior context after task.
    static Runnable carryContext(Runnable task) {
        RequestContext captured = CURRENT.get();

        return () -> {
            RequestContext previous = CURRENT.get();
            try {
                setContext(captured);
                task.run();
            } finally {
                setContext(previous);
            }
        };
    }

    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newSingleThreadExecutor();

        try {
            setContext(new RequestContext("REQ-17"));
            TaskAction action = withAdvice(new TaskActionImpl());

            System.out.println("caller " + currentTrace());
            action.perform("direct");

            // No context transfer: worker has its own ThreadLocal.
            pool.submit(() -> action.perform("no-transfer")).get();

            // Wrapper captures REQ-17 on caller, restores on worker.
            pool.submit(carryContext(
                    () -> action.perform("propagated"))).get();

            // Worker is reused, yet wrapper already cleaned up context.
            pool.submit(() -> action.perform("after")).get();
        } finally {
            setContext(null);
            pool.shutdown();
        }
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac -encoding UTF-8 AopContextHandoffDemo.java
java AopContextHandoffDemo
```

Standard output:

```text
caller REQ-17
advice REQ-17 direct
target direct REQ-17
target no-transfer NONE
advice REQ-17 propagated
target propagated REQ-17
target after NONE
```

### Why these exact lines?

**`direct` call:** the main thread has `REQ-17` set. Both handler and target run on the main thread; the handler sees context and prints `advice`, and the target prints the same trace ID.

**`no-transfer`:** the task is submitted to the single-thread executor. The worker does not automatically inherit `ThreadLocal` values from main; the handler sees no context and prints no `advice` line. The target prints `NONE` even though the caller held `REQ-17`.

**`propagated`:** `carryContext(...)` is **created on the caller**, capturing `REQ-17` into `captured`. When the worker runs the wrapper, it sets this context for the worker thread itself before invoking the target. Both handler and target see `REQ-17`.

**`after`:** the wrapper ran `finally` and restored the worker's prior thread-local value (`null` in the example). The subsequent task on the same worker sees no stale context and prints `NONE`.

**Why is the output deterministic?** `newSingleThreadExecutor()` uses one worker at a time; each `Future.get()` waits for the prior task to finish before submitting the next. Neither thread IDs nor timestamps are printed, avoiding variable output.

### What pointcut model is simulated?

The handler filter has two layers:

1. **Static:** interested only in `TaskAction.perform`.
2. **Environmentally dynamic:** prints advice only when `CURRENT.get()` on the running thread holds a valid trace ID.

In the example, the handler is still entered on `no-transfer` and `after`, while the guard decides not to print. An AOP tool with true dynamic pointcuts may decide whether to activate advice at point evaluation time; exact effects and overhead depend on the engine. The example does not turn `ThreadLocal` into a standard pointcut syntax.

### What is guaranteed, and what is not?

The example guarantees **along calls passing through the proxy** that the worker has the right context when wrapped, and the wrapper restores prior state upon completion or exception. It does **not** guarantee direct calls to the target run advice; does not cross processes; does not automatically propagate transactions/resources; does not implement cancellation/deadlines; and does not replace access-control checks.

## 6. Why restore prior context instead of merely calling remove?

A worker might already hold valid context from an *outer scope*. If a wrapper always called `remove()` in `finally`, it would destroy the prior binding.

Consider nesting:

```text
Worker already has context = OUTER
  -> temporary step needs context = INNER
      -> inner advice/target reads INNER
  <- temporary step ends
Worker must return to context = OUTER
```

The right pattern for a temporary scope is:

1. Save the current thread's prior context value.
2. Set the value for the current task.
3. Execute the body.
4. In `finally`, **restore the prior value** (or remove if none existed).

A real system also needs to manage nested scopes, exceptions, and cancellation states. Calling `remove()` at the **final lifecycle boundary** of a request/task remains essential so thread pools never retain context from completed requests.

### Data leaks between tasks

If a worker runs request A then request B, and A's context is not cleaned up, a context-based pointcut may apply advice using A's trace ID while processing B. This causes wrong logs/audits, data leaks, bogus metrics, or misapplied policies. This is **cross-task contamination**; it is more severe than merely “missing a trace ID”.

Do not test only “context was propagated”. Also test “after completion, does the worker still retain wrong context?”.

## 7. Does InheritableThreadLocal solve this automatically?

`InheritableThreadLocal` lets a **newly created child thread** inherit values from its parent thread at creation time under Java mechanics. Yet it is **not a general context-propagation solution for executors**:

- Thread pools normally **reuse** workers created long before the current request arrived.
- New threads inherit values at **thread creation time**, not automatically updating on each `submit`.
- Inherited values may point to the same mutable object without proper copying.
- Inheritance rules across thread types and thread factories may have different configurations/limits; do not rely on it to assume every task gets context.
- Inherited context lacks a clear request start/end boundary without cleanup.

For propagation across task pools, rely on **explicit context-transfer contracts at task submission and execution**, or use a runtime API with clear context semantics. Never assume `InheritableThreadLocal` works reliably across all thread pools.

## 8. ExecutorService: a task is work, a thread is where it runs

`ExecutorService.submit(...)` accepts a `Runnable` or `Callable`, and scheduling may execute it on another thread. `Future.get()` lets the caller wait for completion, yet **waiting does not transfer ThreadLocal** from caller to worker.

Common misconceptions:

- `submit` may return a `Future` before the task runs or completes.
- Tasks may sit in a queue, so context when the worker runs may differ from caller state at submission.
- Two tasks for the same request can run on two different workers.
- Two different requests can run sequentially on the same worker.
- Canceling a `Future` or interrupting a thread does not automatically clean up all resources/context if `finally` is missing.
- `execute(Runnable)` and `submit(Runnable)` report errors differently to callers, yet neither carries a general guarantee to propagate arbitrary user context.

To instrument AOP at the **task submission point**, advice can wrap the submit call and build a context-carrying wrapper if supported. Yet understand **submission point** and **execution point** differ. Timing `submit` alone does not measure task execution time; logging solely on the worker does not automatically link it to the caller.

### Capture timing matters

Suppose:

```text
t0: traceId = A
t1: create wrapper and capture A
t2: caller changes traceId = B
t3: submit wrapper
t4: worker runs wrapper
```

If the wrapper captures at `t1`, the worker sees **A**, regardless of caller holding B at `t3`. If the requirement is to capture at submission time, the wrapper must be created at `t3`. No single timing is “automatically right” across all apps: your system contract must specify which context the task belongs to.

## 9. CompletableFuture and callbacks: execution is not always the caller

With `CompletableFuture` or similar async APIs, callbacks may run:

- On the thread that completed the previous stage.
- On the thread registering the callback in certain situations.
- On the provided executor.
- On the default executor for async variants, per API contract.

Hence **never hard-assume** callbacks always run on the same thread that created the future.

Conceptual **standalone fragment illustrating an idea, not a complete Java program**:

```java
CompletableFuture<String> stage =
        CompletableFuture.supplyAsync(() -> "data", executor);

CompletableFuture<Integer> mapped =
        stage.thenApplyAsync(String::length, executor);
```

Even when `supplyAsync` and `thenApplyAsync` use the same executor, the callback may still execute on a worker previously used for other work. Caller context is not automatically readable from the worker's `ThreadLocal`.

If propagation is required, wrap **suppliers, functions, consumers, or runnables** with appropriate capture/restore wrappers. Distinguish when a callback is **registered**, when it is **scheduled**, and when it **runs**. Also test success, exception, and cancellation branches.

### A future chain has multiple boundaries

```text
Caller (context A)
  -> submit stage 1
       worker X: stage 1
          -> complete
       worker Y: stage 2 callback
          -> complete
       worker Z: stage 3 callback
```

Even though stages belong to the same pipeline, there is no simple guarantee that worker X's `ThreadLocal` transfers to Y or Z. A context-propagation system must define how data travels across **each scheduler/callback boundary**.

### Do not confuse call return with task completion

Timing advice around a method **returning `CompletableFuture`** usually finishes when the future **is returned**, not when the future **completes**. To measure end-to-end latency, correlate activity at future completion with the start timestamp while handling normal completion, failure, and cancellation. This cannot be inferred solely from the initial method execution.

## 10. Dynamic control-flow pointcuts

Some AOP models provide pointcuts based on **dynamic control flow**: selecting join points occurring within the call flow of another join point. Conceptual example:

```text
Select calls to Repository.save(...)
if occurring inside synchronous control flow
starting from Checkout.placeOrder(...)
```

*Control flow* is typically defined along the call chain on the current thread, depending on DSL and weaving. If `Checkout.placeOrder` **submits** a task and returns, the worker handling `Repository.save` runs on a different stack. **The relationship “task spawned by checkout” is not automatically a cflow relationship.**

If the requirement is “every task originating from checkout”, you may need to carry an explicit **causal marker** or request context to the worker, then let worker advice select based on that marker if the engine supports it. Do not mentally stretch cflow pointcut semantics merely because business operations are causally related.

### Control flow differs from trace context

- **Control flow:** frame/call relationship at execution time.
- **Trace context:** metadata describing relationships between activities, propagatable across threads/processes.
- **Business transaction:** commit/rollback scope, which may differ from both concepts above.

A trace span continuing on a worker does not prove the worker still sits on the caller's stack or shares the same resource-managing transaction. Separating these three contexts prevents attaching pointcuts or resource handling at the wrong boundary.

## 11. Calls via proxy and internal calls

An interceptor using a **proxy** observes only calls passing through the proxy. Even once a worker receives the right context, calling **the target directly** still skips proxy advice.

```text
Thread A -> proxy -> target       [if matched, interceptor can run]
Thread B -> proxy -> target       [depends on B's context at evaluation]
Thread B ----------> target       [bypasses proxy, even if B has context]
target -> this.internalMethod()   [may bypass proxy interception]
```

This demonstrates that **propagation** and **weaving coverage** are two independent concerns. Valid request context does not fix a call path bypassing interception; a valid pointcut does not make context magically appear on workers.

An AOP technique weaving bytecode directly can see join points that proxies miss. Even then, where interception actually applies depends on which classes are woven, classloaders, compile/load scope, and tool limitations.

## 12. Argument context and mutable state across work handoff

Not all “context loss” involves `ThreadLocal`. Suppose a method receives `MutableRequest` and submits it to a worker:

```java
// Illustrative idea, not a complete Java program.
MutableRequest request = ...;
executor.submit(() -> process(request));
request.setPriority("LOW");
```

The worker holds a reference to the same object. If `request` is modified while the worker reads it, values inspected by an argument-based pointcut may differ from values at submission time, or even cause a race condition. This is the difference between:

- **Capture by reference:** keeping the object and reading state later.
- **Immutable snapshot:** capturing permitted fields at a defined moment.
- **Re-read in worker:** deciding using the latest state with an appropriate contract and synchronization.

If an AOP condition checks a value before submission while the target re-checks after receipt, both sides may observe different states (**time-of-check/time-of-use**). Business/security invariants require enforcement at trusted boundaries; pointcuts do not automatically lock objects or create atomicity.

## 13. Security context and identity require trusted boundaries

Data like **trace IDs** is observational metadata; **authorization** data deciding who can do what is far more sensitive. Never automatically copy an identity or “authenticated” flag from the current thread to every task and treat it as sufficient proof for operations.

When a task acts on behalf of a user, specify:

- Is the task still authorized to use that identity/delegation at execution time?
- What are the permission scope and expiration time?
- Must permissions be re-verified at the boundary?
- Across long-lived queues or separate processes, how is received data authenticated?
- Should tokens, passwords, or personal info ever enter context/logs?

**Propagation is not equivalent to authorization.** A marker transferred to a worker only proves we transported a value; it does not prove that value is trustworthy or still valid. Never use caller `ThreadLocal` as the sole security mechanism when unprotected execution paths exist.

## 14. Tracing/logging context and observation limits

A logging aspect may read a request ID to attach to every log line. If context is not propagated:

- Caller logs show `REQ-17`.
- Worker logs lack correlation IDs or wrongly pick up the prior task's ID.
- Observability systems lose the ability to correlate events belonging to the same request.

When propagating context, transfer only genuinely needed metadata per policy:

- Use correlation IDs or trace IDs with valid formats and trusted sources.
- Bound context/baggage size to prevent uncontrolled payload growth.
- Never automatically log full arguments, tokens, sessions, or sensitive data.
- Avoid high-cardinality user/order IDs as metric labels without an intentional strategy.
- Clean up context immediately at task boundaries to prevent cross-request mixups.

If logging frameworks use a thread-bound diagnostic map (such as *mapped diagnostic context*), the same rules as `ThreadLocal` generally apply: **capture permitted fields, restore on worker, then clean up**. Do not assume all logging libraries propagate identically.

## 15. Context across queues and process boundaries

When work travels to a **message queue, background job, or another service**, `ThreadLocal` values have even less chance of appearing automatically at the receiver. Define an explicit **context envelope** or message metadata transferred explicitly.

```text
Process A                               Process B
  request context
      |
      +-- encode allowed metadata
      |
      +--> message / protocol headers ------> decode / validate
                                               |
                                               +--> create local task context
                                               |
                                               +--> invoke target/advice
                                               |
                                               +--> cleanup
```

Considerations include:

1. **Serialization:** send only representable, necessary, and safe fields.
2. **Versioning:** handle newer/older fields when sender and receiver run different versions.
3. **Trust:** receivers must never blindly trust all fields supplied by external sources.
4. **Lifetime:** deadlines and permissions may expire while messages sit in queues.
5. **Retries:** a message may be redelivered, so business behavior needs idempotency or deduplication.
6. **Observability:** link causal relationships via trace/correlation metadata, not assumptions about shared stacks/threads.
7. **Privacy:** minimize header data to prevent sensitive info from spreading across services.

Restoring context in Process B creates a **new local context** from validated data—not “literally restoring Process A's thread”.

## 16. Common context-propagation approaches and trade-offs

| Approach | Advantages | Limitations |
| --- | --- | --- |
| **Direct parameter passing** | Clear contract, visible at call sites and tests | May require threading through many layers; affects interface design |
| **Immutable context snapshot** | Reduces races, convenient when submitting tasks | Must define capture timing and allowed fields |
| **Wrapper around Runnable/Callable/callback** | Captures/restores at the right boundaries | Easy to miss a callback/executor branch if applied inconsistently |
| **Well-scoped thread-local** | Convenient for synchronous calls on the same thread | Does not cross tasks automatically; prone to leaks on thread pools |
| **Runtime API with native context support** | May natively handle scopes, propagation, and cleanup | Must follow contract; do not assume availability across all APIs |
| **Message/protocol metadata** | Crosses process/machine boundaries | Requires serialization, validation, security, and versioning |

AOP can help apply wrappers at selected boundaries or read context to drive advice decisions. Yet the **context carrier** belongs to the execution model; interception points are merely where that behavior attaches. Avoid turning aspects into hidden machinery copying every thread variable indiscriminately.

## 17. Cancellation, timeouts, and deadlines are also context

Beyond trace IDs, tasks may need **deadlines**, **cancellation tokens**, or **resource limits**. These values affect advice and target execution conditions, yet must not be wrapped in overly simplistic assumptions.

For example, if a caller submits a task and times out:

- The worker may not have started or may still be running.
- `Future.cancel(true)` is a cancellation request attempting to interrupt the thread; it is no guarantee every computation stops immediately.
- If cleanup runs only on success without `finally`, context can linger after failure/interruption.
- Deadlines must be checked at appropriate moments on the worker; capturing a boolean “not expired” on the caller does not prove the task remains within deadline upon starting.

An aspect can record deadlines and cancellation state, yet actual interruption/cancellation behavior depends on APIs and execution code. **Do not use a contextual pointcut to replace full cancellation policies or resource guarantees.**

## 18. When is a contextual pointcut unreliable?

Questions that uncover faulty assumptions:

- Does the pointcut require **caller stack** while the target runs on another worker?
- Does context rely on **ThreadLocal** without propagation?
- Are workers **reused** for other tasks without consistent cleanup?
- Are context values captured at the **right business moment**?
- Is an argument a mutable object modified after enqueuing?
- Is advice actually woven on **real call paths** or merely declared?
- Can a callback execute on a **different executor** than expected?
- Do **exception, cancellation, or retry** branches fail to restore context?
- Does propagated data contain **security identities** or sensitive info?
- Does the AOP tool truly support dynamic predicates/cflow on the chosen join point kind?

If any answer is unclear, test across a real boundary instead of reasoning from a simple synchronous call.

## 19. Process for designing an AOP policy across async boundaries

### Step 1: Identify the concern

For instance, “all document-save operations for request X need logs with correlation ID”, or “measure total duration of background tasks”. Those two goals may require different observation points.

### Step 2: Identify the real join points

Do you want to intercept:

- The `submit` call from the caller?
- When `Runnable.run` or `Callable.call` begins?
- Business method execution inside the worker?
- When a future/callback completes?
- Message send/receive boundaries between two processes?

Not every tool provides all join point kinds. **Sharing a method name does not make two boundaries the same.**

### Step 3: List data required at that point

For example trace ID, operation name, and deadline. For each field, specify who owns it, when it is captured, whether it is mutable, whether it may cross threads/processes, and whether it is trusted.

### Step 4: Choose propagation mechanism

Use direct parameters, immutable snapshots, or wrappers created at exact boundaries. Across multiple callback stages or queues, identify where context keeps transferring across each boundary.

### Step 5: Define scope and cleanup

Save the worker's prior context, set new context, execute, restore in `finally`; ensure new requests' work never reads stale context. Across processes, validate metadata on receipt.

### Step 6: Test along real execution paths

Do not merely unit-test predicates. Run through real executors/pools/callbacks/queues (or equivalent test environments) and verify logs, pointcuts, results, exceptions, cleanup, and cancellation.

### Step 7: Measure overhead

Lightweight wrappers may be negligible; cloning large object graphs, parsing data, or blocking synchronization inside advice on every submit can raise latency. Measure under realistic load, task counts, and contention.

## 20. Test matrix for context-aware pointcuts

| Scenario | What to prove |
| --- | --- |
| Synchronous call on same thread | Advice sees valid set context |
| Task submitted to pool without carrier | Never mistakenly assume caller ThreadLocal propagated |
| Task with carrier | Advice reads accurate context on worker |
| Subsequent task on same worker | No context leak from prior task |
| Nested scope with existing value | Restores original value after inner scope |
| Target throws exception | `finally` still restores context |
| Callback on different executor | Context present only when propagated onward properly |
| Task canceled or timed out | Cleanup and terminal state follow contract |
| Mutable argument changes between submit/run | Predicate and target do not observe unintended conflicting data |
| Caller changes trace ID after capture | Worker reads snapshot matching intended capture timing |
| Direct target call bypassing proxy | Coverage reflects actual interception limits |
| Multiple concurrent contexts | Request data never mixes across workers |
| Message across different processes | Metadata serialized/validated and creates local context |
| Task retry | Correlation stays meaningful, business side effects do not duplicate against contract |

**The most important test is not only “was trace ID propagated”, but also “is there zero stale trace ID when a new task starts”.**

### Separating three test types

- **Predicate unit tests:** do context A/B/null cause guards or dynamic pointcuts to return expected results?
- **Integration tests:** when actually crossing threads/callbacks, do carriers and AOP mechanisms operate along designed paths?
- **Behavioral tests:** does the target run the exact number of times, return proper results/exceptions, avoid unintended business changes, and leak zero context?

## 21. Common mistakes

1. **Assuming new threads always receive caller ThreadLocal.** Standard `ThreadLocal` is thread-bound.
2. **Using InheritableThreadLocal to propagate per pool submission.** Thread pool reuse invalidates this assumption.
3. **Setting context on a worker while forgetting `finally`.** Leaks stale request info.
4. **Always calling remove after an inner scope.** Can accidentally wipe valid outer-scope context.
5. **Capturing a mutable object and calling it a snapshot.** Data can change or race before the worker reads it.
6. **Assuming cflow crosses executors.** Synchronous stack relationships do not equate to causal relationships between tasks.
7. **Assuming a returned future means work is done.** It may represent only a future-completing result.
8. **Wrapping submit while missing callbacks.** Context gets lost at subsequent stages.
9. **Assuming propagation makes proxies intercept every call.** Valid context does not substitute for weaving coverage.
10. **Copying authorization without boundary validation.** May rely on expired permissions or untrusted sources.
11. **Logging full request context.** Easily leaks tokens, PII, and creates huge metric cardinality.
12. **Not testing failed/canceled/retried tasks.** Cleanup and execution counts can differ from happy paths.
13. **Using thread context to infer transactions.** Transactions/resources have independent lifecycles and semantics.
14. **Selecting pointcuts by name without accounting for runtime context.** Matching signatures do not ensure matching request conditions.

## 22. Practice exercises

1. Run `AopContextHandoffDemo.java` and explain why `no-transfer` prints no `advice` line despite main setting `REQ-17`.
2. Remove the `finally` block in `carryContext` and rerun with the same single-thread executor. Predict and observe `after`; explain the context-leak risk.
3. Add nested `carryContext` calls with two different trace IDs and confirm the outer scope is restored accurately.
4. Replace `RequestContext` with a mutable object and mutate its value after creating the wrapper; identify what is snapshotted and what remains a shared reference.
5. Chain two async tasks with `CompletableFuture`. Wrap callbacks at each boundary, then demonstrate how omitting one wrapper can lose the trace.
6. Design a `Callable<T>` wrapper with capture/restore equivalent to `Runnable`, without swallowing exceptions or altering return types.
7. Add a branch where the target throws `IllegalArgumentException`. Verify the wrapper always restores context while the handler preserves the target's exception.
8. Distinguish a “`submit` duration” metric from a “task completion duration” metric. Identify the two interception/observation points needed.
9. Simulate a message from process A to B carrying only three permitted context fields. Describe how B validates, restores, and cleans up.
10. Write a test table with at least three tasks from two requests sharing one worker to prove there is no cross-task contamination.

**Self-check:** If a pointcut sees `ThreadLocal` on the caller, does it automatically see the same value on the worker? Why is `Future.get()` not a propagation mechanism? When should you restore prior context vs. remove it? Does a dynamic control-flow pointcut automatically extend to another thread? If trace context propagates properly, does a direct call to the target automatically trigger proxy advice?

## Conclusion

**AOP context is always tied to a specific execution point.** When work moves from synchronous calls to executors, futures, callbacks, tasks, or other processes, call stacks and thread-bound state **do not follow along automatically**. For an aspect to keep selecting join points accurately by context, understand pointcut semantics, identify what data must travel, propagate intentionally via clear contracts, restore at the execution site, and clean up on every exit path. Simultaneously verify actual weaving/interception coverage, capture timing, mutable state, and security boundaries. Separating these concerns prevents both **context loss** and **cross-task context leaks**—two notoriously subtle bugs in asynchronous systems.
