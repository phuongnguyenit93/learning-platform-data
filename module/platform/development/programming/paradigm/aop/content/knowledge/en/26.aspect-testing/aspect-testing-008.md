# Testing Asynchronous Tasks and Propagated Context in Aspects (AOP)

## 1. Why does asynchronous testing differ from synchronous advice testing?

In **Aspect-Oriented Programming (AOP)**, aspects modularize cross-cutting concerns such as tracing, audit logging, metrics, authorization, and execution-time policies. Pointcuts select join points; advice fires wherever the AOP mechanism genuinely intercepts, such as **method execution** or **method call**.

With a synchronous method, the call finishes when a value returns or an exception is thrown. However, an asynchronous method can **return a handle before the task completes**:

~~~text
Caller thread                  Worker thread
     |                               |
     |-- processAsync() ------------>|
     |<-- CompletionStage ---------- |
     |                               |-- execute business logic
     |                               |-- return value / emit error
     |<------ completion signal -----|
~~~

If around advice only wraps `processAsync()`, `after returning` may reflect only **returning the stage/future**, not background work succeeding. Returning a handle quickly and failing 5 seconds later **is not a successful business operation** simply because the method returned normally.

Beyond timing, **context**—such as trace ID, correlation ID, authenticated principal, tenant, locale, deadline, or policy snapshot—can be lost, misapplied, or leaked when crossing threads. An aspect storing `ThreadLocal` on the caller thread does not automatically have that data on worker threads.

**Testing goal:** confirm the aspect selects the right join points; preserve business semantics across success/error/cancel/timeout; capture/propagate/restore/clean up context at exact boundaries; bind metrics/logs/traces to the right operations; avoid duplicate terminal events; never block workers; and never leak context across reused pool threads.

This lesson covers **general AOP from fundamentals to advanced topics**, independent of any specific AOP framework. Java 17+ examples use JDK dynamic proxies as illustrative around-advice interception; testing principles must still be applied with weaving/interceptors/decorators per your tool's actual join point capabilities.

## 2. Four distinct lifecycles to separate

Never collapse all timestamps into one `finished` flag.

| Lifecycle | Start | End milestone | What to measure |
| --- | --- | --- | --- |
| **Method invocation** | Caller enters join point | Method returns stage/handle or throws immediately | Prep/scheduling time, synchronous errors |
| **Logical operation** | API accepts processing request | Logical result decided: success, failed, cancelled, timed-out, unknown | Status observed by the caller |
| **Physical worker** | Worker actually picks up/runs task | Worker stops and cleans up resources | CPU/I/O/resources, cooperative cancellation |
| **Observation/export** | Advice records event | Telemetry confirmed per contract | Metric/span export latency, drops/export failures |

For instance, a caller times out at `t=100 ms` while a worker calling a remote API continues until `t=900 ms`. If advice labels "worker cancelled" at `t=100 ms`, it lies: **caller timeout** may only end caller waiting, without proving side effects stopped.

A stage may complete with `CompletionException` wrapping a business cause; cancellation can complete the handle exceptionally while physical cancellation is managed elsewhere. Contracts must specify **which layer is tested** and **which layer's terminal events are counted**.

### 2.1. Questions tests must answer

1. Which start point does the aspect observe: invocation, submit, worker-start, or completion?
2. When a method returns `CompletionStage`, does advice observe the **final outcome** or merely the handle object?
3. Where and when is context captured, and does it come from a trusted source?
4. Which thread runs completion callbacks? Does running immediately on the calling thread change behavior?
5. Are both synchronous error paths (before returning a future) and asynchronous error paths (after returning a future) handled?
6. When timeout/cancel occurs, who owns resources, workers, and cleanup?
7. When completion races with timeout, is terminal outcome finalization performed exactly once?
8. If the exporter throws, do original results/exceptions remain intact?
9. Do reused thread-pool threads carry stale context from earlier requests?
10. Does the selected join point set cover real callbacks/workers or only the submit API?

## 3. What is context propagation?

A **context** is the set of metadata meaningful for a logical operation. Common items:

- **Trace ID / span context:** links causally related units of work.
- **Correlation / operation ID:** tracks one request across steps.
- **Principal and tenant:** authenticated identity/scope, if policy allows propagation.
- **Deadline/budget:** expiration timestamp or remaining time budget.
- **Locale/time zone:** formatting rules.
- **Audit metadata:** command origin and attribution details.

Context is **not** the entire request body, access tokens, passwords, or large domain objects. Capture only minimal required fields with clear security rules and lifecycles; avoid holding large references inside closures.

### 3.1. Three essential operations

**Capture:** take an exact context snapshot at the submit boundary while the caller still holds valid context.

**Install/propagate:** establish context on the worker/callback for the task's scope; if the caller had no context, policy must clear/leave empty or fail explicitly, **never inherit a prior request's value**.

**Restore/cleanup:** always restore the previous context in `finally`, even when the task throws. With thread-reusing executors, skipping this causes **correlation ID or tenant leaks across tasks**.

~~~text
caller: ctx=A
    |
    +-- capture(A) --> enqueue --> worker: old ctx=X
                                      |
                                 install(A)
                                      |
                                task success/error
                                      |
                                  finally
                                      |
                                  restore(X)
~~~

Restoring the previous value rather than calling `remove()` unconditionally preserves behavior when a task runs nested inside an existing context. When old context was `null`, `ThreadLocal.remove()` is cleaner than `set(null)` in many context stores.

### 3.2. `ThreadLocal` does not cross threads automatically

In Java, `ThreadLocal` stores data per thread. Setting it on the caller thread does not expose it to pool workers. `InheritableThreadLocal` is not a general pool solution: pool threads are usually created once and reused, leaving creation-time inherited values stale or leaking across requests.

`CompletableFuture` callbacks may also run on the completing thread, the registering thread (if already completed), or a specified executor for `*Async` variants. **Never write tests assuming a callback always runs on a particular thread** unless the API explicitly guarantees it.

### 3.3. Defining context by contract

| Property | What must be specified | Test example |
| --- | --- | --- |
| Source | Trusted caller identity or arbitrary header? | Spoofed header cannot alter authenticated principal |
| Snapshot | Captured at submit or worker start? | Caller mutates ctx after submit; worker sees snapshot |
| Propagation | Via executor wrapper, callback, or explicit param? | Nested async tasks receive right trace |
| Isolation | Between requests and tenants | After A finishes, B never sees A's context |
| Restoration | End-of-task cleanup | Reused thread pool starts with empty ctx |
| Retention | Does context hold sensitive data? | No tokens/secrets logged; closures do not pin full requests |
| Deadline | Absolute timestamp or fresh duration? | Does not accidentally reset timeouts across hops |
| Error semantics | What happens when context is missing? | Per contract, never silently assign a fake identity |

Especially for **principal/authorization**, propagation does not automatically imply "authorized". Permissions can be revoked while queued; policy must state whether checks run at submit, execution, or both, and which trusted sources require revalidation.

## 4. Designing an asynchronous test matrix

| Scenario | Expected context | Expected outcome | What must not happen |
| --- | --- | --- | --- |
| Submit and complete normally | Caller snapshot at submit | One success event | Logging success before task actually finishes |
| Task throws exception | Context intact during run/callback | One failure event and original error | Swallowing error into success |
| Method throws before returning future | Caller context intact | Synchronous failure per API | Waiting for a callback that will never arrive |
| Callback runs on another thread | Context explicitly propagated | Event carries right trace/operation | Reading empty or foreign `ThreadLocal` |
| Future already completed before attaching callback | Snapshot/metadata still intact | Callback observes once | Assuming callbacks always run asynchronously |
| Caller times out while worker still runs | Separate context per lifecycle | Caller timed out; worker may still run | Falsely logging "worker stopped" |
| Future cancelled | Per propagation contract | Handle reflects cancelled | Assuming `cancel(true)` always interrupts workers |
| Completion races timeout | One terminal outcome for logical op | Single winner via atomic state | Closing span/metric twice |
| Executor rejects submit | Caller context intact | Synchronous/exceptional rejection per API | Context leak or missed counter |
| Thread reused | Request B sees B or empty | Each task isolated | Request B sees A's principal/tenant |
| Async fan-out/fan-in | Children carry parent trace | Aggregates per policy | One branch failing skips cleanup on others |
| Telemetry exporter throws | Business outcome preserved per contract | Observation error counted separately | Replacing business error with exporter error |

For every row, state **which join point advice intercepts** and **the unit of measurement**. Counting raw log lines can be distorted by sampling or async queues: use an unsampled recorder in tests.

## 5. Separating three test layers

### 5.1. Advice logic unit tests

Give a fake target returning a controllable future:

- Invocation counter increments right at the method call.
- Terminal success/failure counters increment only when the stage completes.
- `proceed`/target call happens once unless an explicit retry policy exists.
- Return values and error causes stay unaltered per contract.
- Observer callbacks touch only telemetry and cleanup.
- While future is pending, no premature success is reported.

Real threads are unnecessary for every test. A manually created `CompletableFuture` driven by `complete`/`completeExceptionally` tests each state deterministically.

### 5.2. Executor and context integration tests

Use a real thread-reusing executor; capture context A, run request A, clean up; set context B, run B. Check:

- B never sees A.
- Even when A throws, the thread is restored.
- Post-completion callbacks carry the right correlation ID via explicit capture.
- When intermediate steps invoke `supplyAsync` or `thenApplyAsync`, every boundary propagates properly.
- Shutdown or rejection does not leave tasks unrecorded without status.

### 5.3. Weaving/interception integration tests

Run using the application's real AOP mechanism:

- Pointcuts intercept the expected **method execution/call**.
- With proxies, self-calls may skip wrappers; with execution weaving, woven methods still intercept self-calls.
- When advice wraps only future-returning methods, tests prove callbacks observe terminal completion.
- Whether calls inside workers/executors get intercepted depends on weaving scope and classloaders.
- Load-time weaving or compiler mismatches can leave methods unintercepted even when advice unit tests pass.

**Never take a passing unit test as proof that every thread, class, and classloader in production passes through the aspect.**

## 6. Java 17+ example: propagating context and observing real completion

This standalone example uses:

1. `ThreadLocal<RequestContext>` to model per-thread context.
2. `ContextExecutor` to capture on `execute`, install on worker start, and restore in `finally`.
3. `TaskApi` returning `CompletionStage<String>` and running business logic asynchronously on a worker.
4. `ObservingAdvice` using JDK dynamic proxy to intercept invocations, attach completion callbacks, and separate success/error.
5. A reused single-worker pool to verify zero context leaks.

**Demo limitations:** principals/trace IDs are test stubs; production systems must obtain them from trusted authentication sources. This models a basic around advice, not a universal propagation library for all schedulers/executors.

### 6.1. Complete code: `AsyncContextAspectDemo.java`

~~~java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

public class AsyncContextAspectDemo {
    record RequestContext(String traceId, String actor) { }

    private static final ThreadLocal<RequestContext> CONTEXT =
            new ThreadLocal<>();

    interface TaskApi {
        CompletionStage<String> handle(String command);
    }

    static final class ContextExecutor implements Executor {
        private final Executor delegate;

        ContextExecutor(Executor delegate) {
            this.delegate = delegate;
        }

        @Override
        public void execute(Runnable command) {
            RequestContext captured = CONTEXT.get();

            delegate.execute(() -> {
                RequestContext previous = CONTEXT.get();
                try {
                    if (captured == null) {
                        CONTEXT.remove();
                    } else {
                        CONTEXT.set(captured);
                    }
                    command.run();
                } finally {
                    if (previous == null) {
                        CONTEXT.remove();
                    } else {
                        CONTEXT.set(previous);
                    }
                }
            });
        }
    }

    static final class TaskService implements TaskApi {
        private final Executor executor;

        TaskService(Executor executor) {
            this.executor = executor;
        }

        @Override
        public CompletionStage<String> handle(String command) {
            return CompletableFuture.supplyAsync(() -> {
                RequestContext context = CONTEXT.get();
                if (context == null) {
                    throw new IllegalStateException("context missing");
                }

                System.out.println("worker trace=" + context.traceId()
                        + " actor=" + context.actor());

                if ("bad".equals(command)) {
                    throw new IllegalArgumentException("bad request");
                }
                return "accepted:" + command;
            }, executor);
        }
    }

    static final class ObservingAdvice implements InvocationHandler {
        private final TaskApi target;
        private final AtomicInteger successes = new AtomicInteger();
        private final AtomicInteger failures = new AtomicInteger();

        ObservingAdvice(TaskApi target) {
            this.target = target;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            RequestContext snapshot = CONTEXT.get();

            final Object value;
            try {
                value = method.invoke(target, args);
            } catch (InvocationTargetException ex) {
                // Error occurred before target returned a future.
                throw ex.getCause();
            }

            @SuppressWarnings("unchecked")
            CompletionStage<String> stage = (CompletionStage<String>) value;

            // Return stage after callback: joining this stage waits for observer.
            return stage.whenComplete((result, error) -> {
                try {
                    String trace = snapshot == null
                            ? "none" : snapshot.traceId();
                    if (error == null) {
                        successes.incrementAndGet();
                        System.out.println("observe trace=" + trace
                                + " outcome=ok");
                    } else {
                        failures.incrementAndGet();
                        System.out.println("observe trace=" + trace
                                + " outcome=error");
                    }
                } catch (RuntimeException observationFailure) {
                    // Telemetry errors must not alter business outcome.
                }
            });
        }

        String summary() {
            return "successes=" + successes.get()
                    + " failures=" + failures.get();
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService raw = Executors.newSingleThreadExecutor();

        try {
            // Initialize worker and prove ThreadLocal does not propagate by itself.
            CONTEXT.set(new RequestContext("t-0", "setup"));
            RequestContext unwrapped = raw.submit(CONTEXT::get).get();
            System.out.println("unwrapped context=" + unwrapped);
            CONTEXT.remove();

            TaskService target = new TaskService(new ContextExecutor(raw));
            ObservingAdvice advice = new ObservingAdvice(target);
            TaskApi observed = (TaskApi) Proxy.newProxyInstance(
                    TaskApi.class.getClassLoader(),
                    new Class<?>[] { TaskApi.class },
                    advice);

            CONTEXT.set(new RequestContext("t-1", "alice"));
            CompletionStage<String> ok = observed.handle("ok");
            CONTEXT.remove();
            System.out.println("caller=" + ok.toCompletableFuture().join());

            CONTEXT.set(new RequestContext("t-2", "bob"));
            CompletionStage<String> bad = observed.handle("bad");
            CONTEXT.remove();

            try {
                bad.toCompletableFuture().join();
            } catch (CompletionException ex) {
                System.out.println("caller error="
                        + ex.getCause().getMessage());
            }

            boolean cleared = raw.submit(() -> CONTEXT.get() == null).get();
            System.out.println("worker context cleared=" + cleared);
            System.out.println("observed " + advice.summary());
        } finally {
            CONTEXT.remove();
            raw.shutdownNow();
        }
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 AsyncContextAspectDemo.java
java AsyncContextAspectDemo
~~~

**Exact stdout** of the program:

~~~text
unwrapped context=null
worker trace=t-1 actor=alice
observe trace=t-1 outcome=ok
caller=accepted:ok
worker trace=t-2 actor=bob
observe trace=t-2 outcome=error
caller error=bad request
worker context cleared=true
observed successes=1 failures=1
~~~

Why output is deterministic in this demo:

- `raw` is a single-worker pool; each call is joined before submitting the next.
- The `whenComplete` callback lives on the stage returned to the caller, so when `join` on the derived stage completes, the callback has already executed.
- Even if the business stage finishes rapidly before advice registers the callback, `whenComplete` runs on registration; the callback uses the **explicit snapshot** rather than reading an arbitrary thread's `ThreadLocal`.
- `raw.submit(() -> CONTEXT.get() == null)` runs on the same worker after both tasks, confirming cleanup restored context.
- On the error path, `CompletionException` is the wrapper from `join`; the test checks the underlying `IllegalArgumentException`, without turning business errors into success.

**Two crucial production caveats:**

1. Advice returns a **derived stage** from `whenComplete`, not the exact original handle object. This ensures the callback runs before the caller sees completion, yet can alter **cancellation** semantics, object identity, and propagation. To preserve exact `Future`/`CompletionStage` contracts, decide explicitly whether wrapping is allowed or if observers attach only as side listeners on the original stage. Never assume `cancel(true)` on a derived stage stops upstream workers.
2. Callbacks inside `whenComplete` may run on a worker thread or synchronously on the registering thread if already complete. Heavy I/O or serialization inside callbacks impacts latency. The demo uses `println` only; production systems need bounded sinks/queues and controlled telemetry failure handling. `catch RuntimeException` wraps only observation logic, never swallowing business errors.

Demo `TaskService` illustrates **a single submit step**. If the worker spawns another task on a different executor, context must be captured/propagated at **the new boundary**; wrapping the first executor does not carry `ThreadLocal` across every downstream scheduler.

## 7. Testing missing context and wrong context propagation

A test seeing request A succeed does not guarantee absence of leaks.

### 7.1. Negative test: remove the wrapper

Replacing `new ContextExecutor(raw)` with `raw` when constructing `TaskService` causes workers to read `CONTEXT.get() == null`, throwing "context missing". This proves context does not cross thread boundaries automatically.

Never write production code replacing `null` with a high-privilege default principal. When context is mandatory, fail per contract or receive valid context from a trusted path.

### 7.2. Two-request isolation test

A strong verification for thread-reusing pools:

~~~text
A: caller ctx trace-A, tenant-A
  -> worker receives trace-A/tenant-A
  -> task throws
  -> finally restores previous context

B: caller ctx trace-B, tenant-B
  -> worker receives trace-B/tenant-B
  -> task succeeds
  -> finally restores previous context

C: task without context
  -> worker must see neither A nor B
~~~

Case A must deliberately throw **inside the worker**, because leaks often occur when exception paths bypass cleanup. Run all cases on the same worker or configure the pool so the exact same thread is reused. On multi-thread pools, random submissions might not hit the thread holding stale context.

### 7.3. Capture by snapshot, not mutable request reference

If a closure holds a reference to a mutable context object, mutating tenant/trace ID after submit alters the meaning of queued work. Prefer immutable records/value objects; for complex metadata, decouple snapshots cleanly from mutable inputs.

If the contract demands live updates (such as permission revocation), that is a separate problem: use **policy revalidation**, never unsynchronized mutable shared context across threads.

## 8. Callbacks on stages already completed before attachment

A common race:

~~~text
Thread A: method returns CompletionStage
Thread B: stage completes immediately
Thread A: advice attaches whenComplete(...)
~~~

`CompletionStage.whenComplete` still observes an already-completed stage; the callback may run synchronously on the registering thread. Tests must cover:

- **Pending stage:** advice registers first, test calls `complete(...)` afterward.
- **Already completed:** target returns `CompletableFuture.completedFuture(value)`.
- **Already exceptionally completed:** target returns a failed stage.
- **Concurrent completion racing registration:** callback runs exactly once regardless of who wins the race.

Never check `if (!stage.isDone())` before registering callbacks; the stage can complete right after the check and before registration. Register callbacks directly through APIs built to handle that race safely.

If callbacks open new spans from `ThreadLocal`, tests will catch missing context when callbacks run on unexpected threads. A robust approach **captures required metadata directly in advice** and passes it to callbacks; if code inside a callback needs a ThreadLocal, install/restore it locally with `try/finally`.

## 9. Timeout, cancellation, and completion are distinct events

### 9.1. Caller timeout does not prove worker stopped

Suppose a payment call was dispatched externally. Caller timeout can trigger after the remote system already executed the side effect but before the reply arrived. An aspect logging "transaction definitely failed and rolled back" at timeout could trigger unsafe retries and duplicate side effects.

Tests must separate:

- **Deadline reached:** waiting budget expired.
- **Logical operation timed out:** API marks result as timed out.
- **Cancellation requested:** a cancel signal was issued.
- **Worker observed cancellation:** worker saw the signal.
- **Worker physically stopped:** background code genuinely halted and finished cleanup.
- **Outcome unknown:** insufficient evidence to assert whether side effects succeeded or failed.

`CompletableFuture.cancel(boolean)` is a future-level cancellation representation. For standard `CompletableFuture`, `mayInterruptIfRunning` **does not turn cancellation into a guarantee to interrupt workers**. Interruption/stopping depends on execution mechanisms and cooperative task policies.

### 9.2. Second Java 17+ example: controlled terminal-winner testing

This example **does not simulate a live worker thread**. It uses two independent futures to model "caller-observed outcome" and "physical work outcome", highlighting the difference and ensuring only one logical handle completion occurs.

Create `AsyncTerminalStateDemo.java`:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

public class AsyncTerminalStateDemo {
    public static void main(String[] args) {
        CompletableFuture<String> caller = new CompletableFuture<>();
        CompletableFuture<String> worker = new CompletableFuture<>();
        AtomicInteger terminalEvents = new AtomicInteger();

        caller.whenComplete((value, error) ->
                terminalEvents.incrementAndGet());

        boolean timeoutWon = caller.completeExceptionally(
                new TimeoutException("deadline"));
        boolean lateResultAccepted = caller.complete("too late");

        System.out.println("timeout won=" + timeoutWon);
        System.out.println("late caller result accepted=" + lateResultAccepted);
        System.out.println("logical terminal events=" + terminalEvents.get());
        System.out.println("worker done at timeout=" + worker.isDone());

        worker.complete("late worker result");
        System.out.println("worker result=" + worker.join());

        CompletableFuture<String> cancelHandle = new CompletableFuture<>();
        boolean cancelAccepted = cancelHandle.cancel(true);
        System.out.println("cancel accepted=" + cancelAccepted);
        System.out.println("cancelled flag=" + cancelHandle.isCancelled());
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 AsyncTerminalStateDemo.java
java AsyncTerminalStateDemo
~~~

**Exact stdout:**

~~~text
timeout won=true
late caller result accepted=false
logical terminal events=1
worker done at timeout=false
worker result=late worker result
cancel accepted=true
cancelled flag=true
~~~

Key takeaways:

- `completeExceptionally` wins the caller future's state; `complete("too late")` cannot overwrite an already-decided completion.
- `whenComplete` records **one terminal completion** on the caller future.
- The separate worker future remains incomplete at caller timeout and later finishes with a late result. This is state modeling, **not proof that a worker thread or I/O ran**.
- `cancel(true)` flips handle state in this example; it does not prove a real worker was interrupted.

For real implementations, test **the bridge between logical timeout/cancel and physical cancellation signals** using executors, cancellation tokens, interrupt handling, I/O resources, and managed cleanup.

## 10. Handling races between success, failure, timeout, and cancellation

When multiple sources can report terminal outcomes, tests should enforce the **single-winner** rule:

~~~text
          PENDING
         /   |   \
     SUCCESS ERROR TIMEOUT
         \   |   /
       one terminal decision
             |
       close metrics/span ONCE
~~~

This simplified diagram does not imply systems only have three states; `CANCELLED`, `REJECTED`, or `UNKNOWN` may also exist. Implementations typically use a **state machine** and atomic operations such as `compareAndSet` to pick exactly one logical operation completion.

Illustrative pseudocode:

~~~java
// Illustrative snippet, not a standalone program.
if (state.compareAndSet(PENDING, TERMINAL)) {
    publishLogicalOutcome(outcome);
    closeLogicalSpan();
}
~~~

If timeout won, a late success must not emit a second logical terminal event. However, systems may still track **physical late completion** or run separate reconciliation when side effects matter.

Tests should force competing branches using `CountDownLatch`/`Phaser`, run multiple rounds, and assert: single winner, one logical event, zero resource leaks. Never use `Thread.sleep` assuming two threads run in a predictable order.

### 10.1. Critical race cases

| Race | Expectation to verify |
| --- | --- |
| Success vs timeout simultaneously | One logical terminal outcome; late outcome handled per policy |
| Failure vs cancellation simultaneously | Cannot emit both "success" and "cancelled" for one logical operation |
| Cancellation before submit | Do not allocate context/resources when work will not run |
| Cancellation after submit, before worker-start | Task skipped or receives cancellation per executor contract |
| Cancellation while worker cleans up | Do not close resources twice; cleanup is safe and idempotent |
| Timeout followed by caller retry | Idempotency/budgets prevent extra side effects outside contract |
| Completion before late callback registration | Observer still sees terminal outcome once |
| Telemetry callback fails | Does not change business outcome per contract |

If APIs provide `orTimeout` or `completeOnTimeout`, check **which future gets modified/completed** and **whether workers keep running**. Never infer rollback or interruption directly from an operator's name.

## 11. Context propagation across stage chains and fan-out/fan-in

### 11.1. Stage chains

Consider:

~~~java
// Illustrative snippet, not a standalone program.
CompletionStage<Result> stage = loadAsync(id)
    .thenApply(this::validate)
    .thenApplyAsync(this::enrich, anotherExecutor)
    .thenCompose(this::writeAsync);
~~~

Steps can run on different threads or executors. If `validate` relies on the prior worker's `ThreadLocal` while `enrich` switches to a new executor, context can vanish. Tests must tag each step with trace IDs and caller snapshots, verifying which boundaries own capture/restore.

Never call `ThreadLocal.get()` inside callbacks expecting it always sees the registration-time request context. Non-Async `thenApply` may execute on the thread finishing the prior stage, or immediately on the registering thread if already complete. Callback context contracts must hold regardless of scheduling.

### 11.2. Fan-out / fan-in

An operation can dispatch two child tasks and aggregate them:

~~~text
              parent trace
                  |
              submit work
               /       \
         child A       child B
               \       /
                aggregate
                   |
              terminal result
~~~

Tests need to verify:

- Both children A/B receive the right parent trace while maintaining separate child identities/spans if tracing policy demands it.
- B failing does not corrupt A's cleanup, even if policy cancels remaining branches.
- Parent completes per aggregation policy (all-success, partial-success, fail-fast, quorum...); never assume one default policy fits every case.
- Parent timing out does not prove both children stopped.
- When a child finishes slowly or cancels, its context is restored when its worker actually finishes.
- Child events link via exact correlation IDs without mutable global state.

With `CompletableFuture.allOf`, understand that the aggregate future summarizes completion per API semantics without cancelling remaining children. Cooperative cancellation requires designing and testing explicit cancellation propagation paths.

## 12. Testing synchronous vs asynchronous errors

Two distinct error paths exist:

**Synchronous error creating the stage:** `TaskApi.handle()` throws immediately due to invalid input, missing executor, or submission failure. Around advice sees the exception directly at method execution. Advice inspecting only `stage.whenComplete` after method return has no stage to attach callbacks to on this path.

**Asynchronous error on worker completion:** method returned a stage; worker throws and future completes exceptionally. Advice cannot rely solely on `catch` around the method call to see this error—it must observe stage completion or actual worker boundaries.

Tests must verify counters distinguish:

- `invocations_total`: every call entering the pointcut.
- `submission_failures_total`: errors right at prep/submit (if distinguished by API).
- `operations_succeeded_total`: logical operations succeeding.
- `operations_failed_total`: logical operations failing.
- `operations_timed_out_total` and `operations_cancelled_total`: per state machine semantics.
- `physical_workers_stopped_total`: increments only when workers actually stop, if tracked.

Do not sum these counters as if mutually exclusive when an operation can both logically time out and have its worker finish late. Pick clear measurement units, define mutually exclusive terminal labels, and keep label cardinality low.

### 12.1. Preserving meaningful exceptions

`CompletableFuture.join()` typically throws `CompletionException` when a future fails; `get()` throws `ExecutionException`. Advice/metrics should unwrap wrappers to inspect **root causes** for meaningful error codes, without stripping stacks/causes returned to callers.

Never translate `CancellationException` into a business "invalid input" error. Never log unredacted exception messages that might leak secrets. With `whenComplete`, an observer throwing exceptions can affect derived stages unexpectedly; test faulty exporters and preserve outcomes per design.

## 13. Ownership, cleanup, and preventing context leaks

When an aspect adds callbacks, context wrappers, or deadline schedulers, it owns cleanup for resources **it created**.

| Resource | Likely owner | How to test cleanup |
| --- | --- | --- |
| ThreadLocal context installed by wrapper | Wrapper/scope helper | After success/error/cancel, worker sees prior value or null |
| Logical operation span | Observer lifecycle | Span closes once at terminal outcome |
| Scheduled timeout handle | Deadline owner | Cancel timer on completion; no accumulation |
| CompletableFuture listener/closure | Stage/observer | Does not retain full large requests/payloads indefinitely |
| Database connection | Worker/transaction boundary | Closed only when unused, not at caller pseudo-timeout |
| Executor/task queue | Service runtime | Shutdown/rejection/bounded queues per policy |
| Physical cancellation token | Worker owner | Signal received, task cleanup finishes or flagged active |

Never close a database connection in the `finally` block of advice wrapping a stage-returning method while workers still use it. Similarly, a caller-timeout callback must not prematurely free buffers still being read by a worker.

### 13.1. Context restoration traps

Wrong:

~~~java
// Anti-pattern illustration, not a standalone program.
CONTEXT.set(captured);
command.run();
CONTEXT.remove(); // Skipped if command throws.
~~~

Structurally right:

~~~java
// Structural illustration; requires declaring CONTEXT/captured/command.
Context previous = CONTEXT.get();
try {
    CONTEXT.set(captured);
    command.run();
} finally {
    if (previous == null) CONTEXT.remove();
    else CONTEXT.set(previous);
}
~~~

When `captured == null`, a general helper can call `remove()` instead of `set(null)`. Test cases where `previous` is non-null during nested runs, not only blank threads.

## 14. Testing with fake clocks, latches, and recorders

Tests relying on `sleep(50)`, 100 ms timeouts, and "hoping callbacks ran" flake in CI. Better tools:

1. **Fake clock / injected ticker:** drive deadlines without waiting in real time. Within a process, use a monotonic clock like `System.nanoTime()` or an abstract ticker.
2. **Manual executor:** queue `Runnable` tasks and let tests decide when they run; great for checking capture-at-submit, cleanup, and rejection.
3. **Controllable future:** keep `CompletableFuture` pending, then explicitly call `complete`/`completeExceptionally`/`cancel` at exact steps.
4. **Latches/barriers:** in integration tests with real threads, pause workers at chosen points to force races.
5. **Deterministic recorder:** capture events (operation ID, thread, lifecycle, outcome) without filtering/sampling.
6. **Fake telemetry sink:** intentionally throw, block, slow down, or fill queues to verify business isolation.
7. **Constrained executor:** one worker to verify thread reuse; multiple workers to test concurrent isolation.

A sleep-free capture-at-submit test sequence:

~~~text
1. Hold manual executor so queued tasks do not start yet.
2. Caller sets context A and submits.
3. Caller switches to context B or clears context.
4. Release manual executor to run the queued task.
5. Assert task observes snapshot A.
6. Assert caller and executor contexts restore properly.
~~~

A timeout-vs-success test sequence:

~~~text
1. Create pending operation and recorder counting terminal events.
2. Hold worker on a barrier right before completion.
3. Trigger timeout via fake scheduler.
4. Release worker to complete late with success.
5. Assert only one logical terminal event, while physical event
   may follow later; zero resource leaks.
6. Flip order: success first, timeout arrives late.
7. Repeat across interleavings without sleeping.
~~~

**Note:** these are test plans, not standalone runnable code. Abstractions like fake schedulers/manual executors must be supplied or selected from your test toolkit; the JDK lacks a single built-in fake clock for all schedulers.

## 15. Security aspects of context propagation

### 15.1. Context is not permanent authorization

If a background task is submitted while a principal holds permission, yet permission is revoked before the worker runs, which decision applies? There is no single answer across all domains.

Contracts may choose:

- **Authorization at submit:** allow tasks using permissions verified at submission, if business semantics permit.
- **Authorization at execution:** recheck permissions when the worker actually accesses resources.
- **Two-tier checks:** fail fast upfront, then revalidate resource/tenant and current state at the operation boundary.

Propagation aspects only carry context; **authorization policies** and trusted permission sources must be tested separately. Never grant default admin rights when workers lack a principal.

### 15.2. Preventing tenant leaks across thread pools

A worker serving tenant A followed by tenant B is far more severe than dropping a trace ID. If `ThreadLocal<TenantContext>` is not reset, the next query can run under the wrong tenant.

Tests must force **A -> B -> contextless request** on the exact same thread, including A throwing. For real data, enforce checks at trusted/datastore layers as well; relying solely on aspect-level ThreadLocals is easily bypassed if code skips wrappers.

### 15.3. Keeping secrets out of context

Never capture raw access tokens or whole request objects in long-lived closures/futures merely to log correlation IDs. Context should be small and immutable, containing only needed metadata with explicit retention and logging rules. When propagating principals, ensure telemetry consumers cannot read privileged fields beyond scope.

## 16. Advice order, retry, and context in one logical operation

A system may stack multiple aspects:

~~~text
Tracing -> Retry -> Context -> Task
~~~

or:

~~~text
Retry -> Tracing -> Context -> Task
~~~

Ordering determines:

- Whether traces represent **one logical operation** or **each attempt**.
- Whether deadlines reset per attempt or share one absolute budget.
- Whether context is captured once or per attempt.
- Whether metrics count logical calls, attempts, failures, or cancellations.
- Which branch's callbacks close spans and when.

With asynchronous retries, **attempts can finish at different times**. If attempt 1 times out while its worker keeps running, attempt 2 can duplicate side effects. Propagating the same context does not provide idempotency; pair it with idempotency keys and matching operation contracts.

An integration test should deliberately stall attempt 1, fire attempt 2 per policy, then let attempt 1 complete late. Verify only one logical terminal outcome publishes, attempt metrics reflect true runs, and side effects never duplicate against contract.

## 17. Verifying asynchronous pointcut accuracy

A pointcut might target `enqueue(...)`, `submit(...)`, or `process(...)`; each carries different semantics. If an aspect intends to "measure total processing" yet only intercepts `enqueue`, it measures only queue-submission time.

Build a boundary table:

| Join point / method | Purpose | Expectation |
| --- | --- | --- |
| `submitTask` | Measure intake latency | Handle return recorded; no business success emitted |
| `worker.executeTask` | Measure physical execution | Worker-start/worker-stop on actual worker thread |
| `CompletionStage` terminal callback | Measure logical outcome | Success/error/cancel per contract |
| `executor.execute` | Capture/install context on submit | Never leaks stale context |
| `thenApplyAsync`/nested submit | Propagate across new executor | Context intact in downstream callbacks |
| `timeout watcher` | Signal deadline state | Does not free physical resources prematurely |

With proxy AOP, direct internal calls bypass interception. With method-execution weaving, self-calls to woven methods still trigger advice. Neither automatically intercepts third-party library callbacks outside instrumentation scope. Test against the real mechanism without assuming advice covers every execution path.

Key question: "After `processAsync` returns a future, does the aspect still retain context to observe completion?" If not, callbacks may fail to correlate operations. Test by clearing caller context immediately after submit and completing the task later.

## 18. Metrics, tracing, and audit require distinct definitions

For traces:

- **Invocation span:** starts at method entry, ends when returning the handle.
- **Logical operation span:** starts at request intake, ends at logical terminal outcome.
- **Worker span:** tracks physical task execution lifecycle.
- **Attempt span:** tracks one retry policy attempt.

Do not create a single span and mark it successful at every milestone. Once a logical span closes on timeout, a late worker should emit a separate **physical late completion** span/metric rather than reopening the closed span.

For metrics:

~~~text
async_calls_total               -> invocations received
async_submit_failures_total     -> errors at submit step
async_logical_completed_total   -> logical outcomes by label
async_worker_finished_total     -> workers actually finishing
async_context_missing_total     -> missing context at required boundaries
async_observer_failures_total   -> telemetry/export failures
~~~

Not every metric is required everywhere; pick low-cardinality metrics answering concrete operational questions. Never put trace IDs or principals in metric labels, which explodes time-series counts.

When **audit events** require guaranteed completeness and durability, never substitute sampled debug logs or callbacks dropped on process exit. Audit success/failure may affect business contracts under their own policy; never blindly apply "drop telemetry errors".

## 19. Common mistakes

| Mistake | Consequence | Fix/test |
| --- | --- | --- |
| Treating `after returning` as business completion | Logs success before async failure | Test pending and completion stages |
| Expecting `ThreadLocal` to cross executors | Workers lack or carry wrong context | Test raw executor vs context wrapper |
| Missing restore in `finally` | Tenant/trace leak on thread reuse | Test A fails then B runs on same worker |
| Assuming callbacks always run on workers | Flaky or lost context on completed stages | Test pending and already-completed stages |
| Treating future timeout as worker stopped | Premature resource cleanup, late side effects | Test logical vs physical lifecycles |
| Assuming `cancel(true)` interrupts workers | Misreported cancellation | Test real cancellation mechanism |
| Using `sleep` to force races | Flaky tests | Manual executors, latches, fake schedulers |
| Using non-atomic boolean for terminal state | Double metric/span close on race | Atomic transitions and interleaving tests |
| Returning derived stage without checking cancel | Breaks original Future contract | Test identity and cancel propagation |
| Telemetry callback throwing | Can fail derived stage | Catch telemetry errors in narrow blocks |
| Sharing mutable context | Post-submit edits corrupt queued work | Immutable snapshots and post-submit edit tests |
| Assuming all async steps share one executor | Context lost in nested stages | Test every submit/thenApplyAsync boundary |
| Logging whole context | Leaks principals/tokens/secrets | Allowlist/redaction and negative tests |
| Retrying writes after ambiguous timeout | Duplicate side effects | Test idempotency and late completion |
| Testing advice without testing weaving | Workers/callbacks unintentionally unwoven | Integration tests on real artifacts/runtime |
| Equating sync errors with async errors | Skewed error rates and durations | Separate submission failures from terminal failures |

## 20. Pre-release testing checklist

1. **Right join points:** intercepting method entry/return, task start, or terminal completion? Any bypass paths?
2. **Clear completion contract:** how are result, exception, timeout, cancellation, and unknown outcomes defined?
3. **Capture-at-submit:** is context captured at the right instant and immutable while queued?
4. **Full boundary propagation:** initial executor, nested executors, async callbacks, scheduled jobs, and fan-out/fan-in?
5. **Guaranteed cleanup:** `finally`, previous restoration, and thread-reuse tests across success/error/cancel?
6. **Context security:** trusted principal/tenant, no default privileges, no sensitive data logged?
7. **Right observer milestone:** logical outcome counters increment only at completion, never at handle return?
8. **Already-completed stages:** late callbacks fire once regardless of execution thread?
9. **Controlled races:** completion vs timeout/cancel enforces single-winner without double close?
10. **Timeout vs physical stop:** resources freed only when owners/workers finish; late completion tested?
11. **Intact exceptions:** synchronous rejections, asynchronous failures, and CompletionException/cancellation categorized clearly?
12. **Result stage semantics:** if wrapping original stages, do cancellation/identity/propagation match API contracts?
13. **Telemetry load and faults:** slow/broken exporters do not alter business outcomes; queues bounded?
14. **Composition:** ordering of retry, transaction, tracing, and context advice tested?
15. **Stable CI:** fake clocks, manual executors, latches, and recorders; no arbitrary sleeps?
16. **Real runtime tests:** accurate classpath, weaving/proxies, classloaders, async executors, and deployment config?

**Conclusion:** testing asynchronous aspects means more than confirming "advice ran". You must prove **start and completion milestones are interpreted accurately, context is captured and restored across all execution boundaries, errors/cancellations/timeouts are never conflated, and concurrent races never corrupt data or double-close resources**. Tests that actively drive state, futures, and executors catch these defects far more reliably than log- and sleep-based tests.
