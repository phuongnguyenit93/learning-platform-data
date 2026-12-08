# Controlled Context Propagation Across Asynchronous Tasks in AOP

In **Aspect-Oriented Programming (AOP)**, advice often needs information about the current processing run: correlation/trace ID, observability span, operation name, deadline, verified tenant, or the policy applying to a call. This data is commonly called **execution context**. In a **synchronous** call flow on a single thread, it can be passed directly via parameters, local variables, or a carefully managed context holder.

However, a business method may **dispatch a task to an executor**, return a `Future` or `CompletionStage`, and continue actual work on a **different thread**. When that happens, caller context **does not automatically appear** in the thread running the task. If advice merely sets a `ThreadLocal` value on the initial thread and assumes async tasks can read it, the result can be lost traces, wrong tenants, stale data from an older request, or audits attributed to the wrong actor.

A controlled solution consists of these steps:

1. **Capture:** take a snapshot of allowed context at the **task creation/submission boundary**.
2. **Propagate:** attach that snapshot to the task via a wrapper, parameter, or supporting API.
3. **Install/activate:** install the snapshot into the running thread's execution scope **while the task actually executes**.
4. **Execute:** let business logic and context-requiring advice run inside that scope.
5. **Restore/clear:** in `finally`, restore the prior value or clear context, including on exceptions/cancellation.
6. **Verify:** test normal tasks, nested tasks, errors, thread pool reuse, and other async branches.

**Two core rules:** context must belong to the **exact invocation/logical operation**, not a shared aspect field; and you must **deliberately define boundaries, allowed fields, timing, and TTL**, rather than passing full request objects or credentials out of habit.

This lesson covers **general basic and advanced AOP**, without imposing a specific framework. The plain Java 17 example uses a wrapper class simulating advice at scheduling time; it is not a universal weaver intercepting every call or a generic pointcut mechanism.

## 1. Types of context to distinguish

| Data type | Example | Auto-propagate? | Conditions |
| --- | --- | --- | --- |
| Correlation/trace ID | `trace-42` | Possible | Valid format, bounded length, prevent sensitive data |
| Span/operation context | Parent trace/span, sampling flag | Possible | Respect span semantics and completion timing |
| Verified tenant identity | Tenant ID | Only when business needs it | From trusted source; never trust arbitrary client strings |
| Auth principal/token | Credential, access token | **Not by default** | Clear security design, least privilege, expiry/revocation |
| Deadline/cancellation | Deadline, cancel signal | Usually needs its own model | Propagate and check at proper points |
| Locale/timezone | Formatting locale | When affecting contract outcomes | Immutable or explicit snapshot |
| Transaction context | Transaction ID, connection | **Do not copy blindly** | Transactions have dedicated ownership/thread binding and commit rules |
| Logging context | Approved operation/category | Possible | Clean up, limit fields, no PII |
| Mutable request/response object | Full HTTP request, payload | Avoid | Lifetime, thread safety, access control, retention |

**There is no "one-size-fits-all context."** A trace ID correlates events; it **does not authenticate a user**. A tenant ID supplied by a caller is not permission to access that tenant's data. Security advice must always verify identity/authorization at trusted boundaries per contract.

### 1.1 Join point context vs. business context

AOP can expose values to advice:
- `args`: arguments of the current invocation.
- `target`: the target object at the point when applicable.
- `this`: the executing object, depending on join point kind and model.
- Method/signature metadata.
- Context specific to a trace or logical operation.

Not all data at a join point belongs in an async task. Passing full `args`, `target`, or a proxy object to deferred execution can **keep objects alive longer than needed**, leak information, or break thread safety. Copy only permitted fields actually used by the task.

### 1.2 Context differs from shared aspect state

A shared aspect may handle thousands of concurrent invocations. If it has a `currentTraceId` field, T2 can overwrite it before T1 finishes. When carrying context to a task:
- **Wrong:** store current trace/tenant in a shared aspect field.
- **Better:** capture an **immutable** object for the invocation, then pass it across the wrapper/task boundary.
- If state must persist across a workflow, give it an explicit scope, key, and lifecycle instead of an arbitrary global variable.

## 2. Why does ThreadLocal not propagate context automatically?

`ThreadLocal<T>` in Java provides a **separate value per Java thread**. When caller T1 runs:

~~~text
Thread T1 (request handler):
    ThreadLocal.trace = "A"
    executor.submit(task)
~~~

The task may run on worker T2:

~~~text
Thread T2 (executor worker):
    read ThreadLocal.trace
    => does not automatically have "A"
~~~

A thread in a pool usually existed beforehand or was created at a time unrelated to the caller. **There is no guarantee T1's `ThreadLocal` is copied to T2.**

### 2.1 Thread pool reuse is even riskier than losing context

If a task sets `trace=A` on a worker and **does not clear it**:
1. Task A finishes.
2. Executor reuses **that same worker** for task B.
3. Task B reads `trace=A` despite not belonging to request A.

Data can then get **mis-attributed correlation, wrong tenant, or wrong audit subject**, causing hard-to-detect security or tracing bugs. Reusing one worker for many tasks is the purpose of a thread pool, not an executor bug.

### 2.2 Do not equate per-thread with per-request

A logical request:
- Can span **multiple threads** via async fan-out, callbacks, timeout handlers.
- Can spawn **multiple child tasks** running in parallel.
- Can finish on a different thread than it started on.

A thread:
- Can serve **many requests** sequentially.
- Can execute nested flows with different temporary contexts.
- Can run a task after the original request has expired.

Therefore **request context should be modeled around the logical operation**, while `ThreadLocal` (if used) is only a **mechanism for temporarily attaching it to the current thread's scope**.

## 3. Capture → wrap → restore: controlled propagation protocol

A basic protocol:

~~~text
Caller T1                            Executor worker T2
    |                                       |
    | context A (verified & minimal)        |
    |                                       |
    | capture snapshot A                    |
    | ---- submit(wrapped task A) --------> |
    |                                       | save previous context P
    |                                       | install snapshot A
    |                                       | run task + applicable advice
    |                                       | finally restore P (or remove)
    |                                       |
    | <----------- Future result --------- |
    | caller scope exits; restore caller    |
~~~

Crucial distinctions:
- **Capture** happens on the **caller thread at scheduling time**, not when the task starts running.
- **Install** happens on the **worker thread when the task begins executing**.
- **Restore** happens in `finally` on the worker itself.
- Restoring on the caller **does not** clean context on the worker; each side owns its own scope.
- When work spans multiple threads or splits into child tasks, every boundary needs designed propagation.
- Propagating the right context **does not automatically ensure** the task is still authorized to act at execution time; policies with expiry/revocation must be re-checked if the contract requires.

### 3.1 Why snapshot?

If advice holds a reference to a mutable `currentContext` map and submits:
- The caller or invocation B can mutate the map before task A begins.
- A task can see half-old, half-new fields.
- An expired request object or invalid data may be shared.

An immutable object holding **a deliberate set of fields** creates a cleaner boundary. Snapshotting does not mean "copy the whole object graph"; select fields, validate them, and avoid holding uncontrolled mutable references.

### 3.2 Why restore instead of always clear?

Suppose a worker is already running under context P (for example, a nested call) and temporarily runs a block under context A. When A ends, it must **restore P**, not always call `remove`:

~~~text
worker initially: P
  enter nested scope A
    current: A
  exit nested scope A
worker current again: P
~~~

If there was no prior context, `remove()` makes sense. If prior context existed, `set(previous)` preserves nested scopes. This is the same **state push/pop** principle rather than blindly wiping outer scopes.

### 3.3 Exception and cancellation scope

`try/finally` is the minimum requirement: tasks can return, throw, or clean up. For cancellation:
- If the task **has not run yet**, the wrapper did not install `ThreadLocal`; nothing needs clearing on the worker.
- If the task **is running and gets interrupted**, cleanup in `finally` runs when control leaves the scope; never assume `cancel(true)` kills the task instantaneously.
- If the task **ignores interruption or stalls**, context can remain on the worker while the task continues running. Proper timeouts, interruption handling, and task ownership are needed.
- For async callbacks registered later, the current scope closing **is not sufficient** to retain context for the callback; handle that boundary directly.

## 4. Standalone Java 17: propagated, unpropagated, nested, and exception cases

The example below uses:
- `TraceContext` as an immutable Java record holding only **traceId** and a **mock tenantId**.
- `ContextScope` managing `ThreadLocal` via `with(snapshot, Callable)` with **restore in `finally`**.
- `PropagationAdvice.prepare` **capturing context at task submission** and returning a wrapped `Callable`.
- `Executors.newSingleThreadExecutor()` to **reuse the same worker**, proving no context leaks.
- `Future.get()` and printing only on the main thread so **stdout is deterministic**, independent of print scheduling across tasks.
- Cases for an unwrapped raw task, wrapped task, nested scope, throwing task, and a subsequent context-free task.

This pattern simulates how **advice at a scheduling boundary** can wrap a task. It **does not automatically weave bytecode** into every `Executor.submit`; callers must apply the wrapper (or an appropriate instrumentation mechanism) at chosen boundaries.

Create file `AsyncContextAdviceDemo.java`:

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class AsyncContextAdviceDemo {
    record TraceContext(String traceId, String tenantId) {}

    static final class ContextScope {
        private static final ThreadLocal<TraceContext> CURRENT =
                new ThreadLocal<>();

        static TraceContext current() {
            return CURRENT.get();
        }

        static String describe() {
            TraceContext c = current();
            if (c == null) {
                return "trace=none tenant=none";
            }
            return "trace=" + c.traceId() + " tenant=" + c.tenantId();
        }

        static <T> T with(TraceContext next, Callable<T> task)
                throws Exception {
            TraceContext previous = CURRENT.get();

            if (next == null) {
                CURRENT.remove();
            } else {
                CURRENT.set(next);
            }

            try {
                return task.call();
            } finally {
                if (previous == null) {
                    CURRENT.remove();
                } else {
                    CURRENT.set(previous);
                }
            }
        }
    }

    // Simulated advice at the task submission boundary.
    static final class PropagationAdvice {
        static <T> Callable<T> prepare(Callable<T> task) {
            TraceContext snapshot = ContextScope.current();
            return () -> ContextScope.with(snapshot, task);
        }
    }

    public static void main(String[] args) throws Exception {
        TraceContext a = new TraceContext("A", "alpha");
        TraceContext b = new TraceContext("B", "beta");

        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            String sync = ContextScope.with(
                    a, ContextScope::describe);
            System.out.println("SYNC " + sync);

            Future<String> raw = ContextScope.with(
                    a, () -> pool.submit(
                            () -> "RAW " + ContextScope.describe()));
            System.out.println(raw.get());

            Future<String> wrapped = ContextScope.with(
                    a, () -> pool.submit(
                            PropagationAdvice.prepare(
                                    () -> "SAFE "
                                            + ContextScope.describe())));
            System.out.println(wrapped.get());

            Future<String> nested = ContextScope.with(
                    a, () -> pool.submit(
                            PropagationAdvice.prepare(() -> {
                                String before = ContextScope.describe();
                                String inner = ContextScope.with(
                                        b, ContextScope::describe);
                                String after = ContextScope.describe();
                                return "NESTED before=[" + before
                                        + "] inner=[" + inner
                                        + "] after=[" + after + "]";
                            })));
            System.out.println(nested.get());

            Future<String> failure = ContextScope.with(
                    a, () -> pool.submit(
                            PropagationAdvice.<String>prepare(() -> {
                                throw new IllegalStateException("boom");
                            })));

            try {
                failure.get();
            } catch (ExecutionException error) {
                Throwable cause = error.getCause();
                System.out.println("ERROR "
                        + cause.getClass().getSimpleName()
                        + ":" + cause.getMessage());
            }

            Future<String> following = pool.submit(
                    () -> "POST " + ContextScope.describe());
            System.out.println(following.get());
        } finally {
            pool.shutdownNow();
        }

        System.out.println("MAIN " + ContextScope.describe());
    }
}
~~~

Compile and run with **JDK 17 or higher**:

~~~bash
javac AsyncContextAdviceDemo.java
java AsyncContextAdviceDemo
~~~

Deterministic stdout:

~~~text
SYNC trace=A tenant=alpha
RAW trace=none tenant=none
SAFE trace=A tenant=alpha
NESTED before=[trace=A tenant=alpha] inner=[trace=B tenant=beta] after=[trace=A tenant=alpha]
ERROR IllegalStateException:boom
POST trace=none tenant=none
MAIN trace=none tenant=none
~~~

### 4.1 Explaining `RAW`: worker does not inherit ThreadLocal

Caller T1 had context A when submitting `raw`, yet `raw` was unwrapped. The executor's thread has **its own** `ThreadLocal`, initially empty, so it prints:

~~~text
RAW trace=none tenant=none
~~~

This is **correct Java `ThreadLocal` behavior**, not an executor bug. Do not infer from the worker's missing context that the caller lost its context; the two threads have distinct holders.

### 4.2 Explaining `SAFE`: capture on caller, install on worker

`PropagationAdvice.prepare` is invoked **inside the caller's `ContextScope.with(a, ...)`**, so it captures `TraceContext("A", "alpha")`. It returns a new callable that, when run by the worker:
1. Saves the previous context (`null` here).
2. Sets context A.
3. Executes the business callable.
4. Restores `null` via `remove()` in `finally`.

Result:

~~~text
SAFE trace=A tenant=alpha
~~~

Thus context is not "magically copied" by `ThreadLocal`; **the wrapper actively carries it across the task boundary**.

### 4.3 Explaining nested: restoring outer context

Inside task A, `ContextScope.with(b, ...)` temporarily swaps A for B and runs a block. When scope B closes, `finally` restores A. Thus the same worker prints:
- Before: A.
- Inner: B.
- After: A.

This is especially important when advice inside a request needs a temporary **secondary observation scope** without leaking it into the rest of the request.

### 4.4 Explaining error: cleanup still happens

The failing task throws `IllegalStateException("boom")`. `Future.get()` reports `ExecutionException` wrapping the cause. Even when the target throws, `ContextScope.with(...)` executes `finally`.

The next task on the same **single-thread executor worker** prints `POST trace=none tenant=none`. This verifies cleanup in the demo. If the wrapper omitted `finally`, the next task would accidentally observe A.

### 4.5 Explaining MAIN: caller also restores

`ContextScope.with(a, ...)` on the caller restored the previous value after submitting each task. Hence after the entire demo, `main` holds neither A nor B:

~~~text
MAIN trace=none tenant=none
~~~

**Both sides need proper scoping:** worker cleanup does not replace caller cleanup, and vice versa.

### 4.6 Limitations of the example

- Uses **plain Java 17 wrappers**, without pointcuts/weavers automatically matching every submit call.
- Context contains **mock data** only; never put real access tokens/credentials into `ThreadLocal`.
- No propagation across processes or networks.
- `ExecutorService` merely runs tasks; it does not take over application security/tracing duties.
- `shutdownNow()` at the end is called after `Future.get()` in the demo; in production, manage executor lifecycle via its owner rather than shutting down a shared pool after each request.
- The example catches `ExecutionException` for illustration; `InterruptedException`, `CancellationException`, and stalled tasks must be handled per real policy.
- Does not keep context automatically across a full `CompletionStage` chain; each downstream boundary needs explicit propagation.

## 5. AOP boundary: intercept at submission or execution?

There are at least two distinct moments:

**A. Scheduling/submission boundary:** the caller invokes `submit(task)`, and advice can capture **caller context** and wrap `task`. This is the right moment to take the snapshot.

**B. Worker execution boundary:** the task begins running. Advice can install the snapshot on the worker, run the task, and clear context in `finally`.

If you only instrument `Runnable.run()` or a method execution occurring **on the worker** without carrying a snapshot over, advice sees only **the worker's existing context**, with no automatic knowledge of which caller submitted the task.

~~~text
Caller (T1)              Task queue              Worker (T2)
  context A
     |
     | capture A
     v
  wrap task(A)  ----------> queued  ----------> activate A
                                                  |
                                                  v
                                             business + advice
                                                  |
                                                  v
                                             restore previous
~~~

### 5.1 Each join point kind exposes different context

In some AOP models, pointcuts select method-call join points on the caller side or method-execution join points on the callee side. A proxy/wrapper may also receive only calls passing through the intermediary.

If a scheduling call bypasses the proxy, advice on the proxy `submit` **does not run**; if a task runs through an uninstrumented path, execution advice does not appear either. You must verify **the matched join point set and actual call paths**.

### 5.2 Do not confuse `this`, `target`, and `args` with propagated context

`this` and `target` carry join-point-specific meanings; `args` are invocation parameters. A callable can capture a target object via closure, yet that does not mean everything inside that object is **valid execution context to carry to another thread**.

Retaining a large target reference in a task can:
- Extend object and resource lifetimes.
- Retain a closed request session/context.
- Expose an un-thread-safe object to concurrent access.
- Cause identity confusion if work runs after target state changed.

Constrain context to a **dedicated propagation contract** rather than treating any captured reference as "context."

## 6. CompletableFuture and callbacks: every stage is a boundary

An asynchronous flow can look like:

~~~text
Caller
  |
  +--> supplyAsync(task1)
             |
             +--> thenApply(transform)
             |
             +--> thenApplyAsync(transform2, executorB)
             |
             +--> whenComplete(audit)
~~~

You cannot assume **every stage runs on the same thread**:
- A non-`Async` stage may run on the thread that completes the prior stage or the thread attaching the continuation per API contract.
- An `Async` stage uses its supplied executor or the default asynchronous execution facility.
- When a callback is attached relative to when the prior stage finishes can affect which thread executes the callback.

Therefore **the `ThreadLocal` active in an earlier stage does not automatically become the next stage's context**.

### 6.1 Approach for async stages

At each continuation needing context:
1. **Capture** an approved snapshot at the stage-wiring boundary.
2. Wrap the lambda/callback to **install/restore** when the callback runs.
3. Pass an explicit executor when a specific execution policy is required.
4. Define child task context: inherit parent trace or start a child span?
5. Do not share unsynchronized mutable tracing state across sibling branches.
6. Clean up across completion, error, and cancellation.

Conceptual example:

~~~text
snapshot = captureAllowedContext()
stage = async(task)
stage2 = stage.thenApplyAsync(
    value -> withContext(snapshot, () -> transform(value)),
    chosenExecutor
)
~~~

This is **pseudocode**, not a standalone Java snippet. When using Java APIs with checked exceptions, lambda adapters must map errors appropriately for `CompletionStage` (e.g., `CompletionException`) rather than throwing checked exceptions out of `Function`.

### 6.2 Do not blindly read context from the thread registering a callback

Suppose a callback is registered **after the original request already finished**. If that thread is now handling a different request, "capturing current `ThreadLocal`" at registration time grabs **the wrong context**. Stage context should bind to the **logical operation** or be captured at the exact architecturally defined time.

For instance, when fanning out from request A to three tasks, use an explicit snapshot of A so each child can create its own child span (if the tracing model requires), rather than reading whatever `ThreadLocal` happens to sit on a worker when it picks up work.

### 6.3 Returning a Future differs from completing the work

A method can return `CompletionStage` very quickly while business work keeps running. For an around advice:

~~~text
before
result = proceed()   // returns stage
after-returning       // runs as soon as stage is returned
~~~

`after-returning` scoped to **the call returning the stage** does not record the **final success of the work**. To report async success or failure, observe **completion** and map exceptions/cancellation accurately.

Do not park `startTime` or `lastFuture` in a shared aspect field waiting for the task, as concurrent requests will overwrite them. Use local/immutable operation context or lifecycle-managed state keyed by logical operation.

## 7. Fan-out, fan-in, and parent/child context

A request can dispatch multiple child tasks:

~~~text
Request A [trace A]
      |
      +--> Task A1 [parent A, child span 1]
      +--> Task A2 [parent A, child span 2]
      +--> Task A3 [parent A, child span 3]
      |
      v
   join results
~~~

Children can share the parent's **trace correlation**, yet that does not mean sharing **one mutable active span** or a **`currentChild` variable** on a shared aspect. Each child should have its own context per tracing semantics with explicit parent/child linkage.

At fan-in, decide:
- Is the combiner's context the parent context or a new span?
- Does computation continue if one child fails or cancels?
- If a child finishes after a timeout, may it still emit events?
- Is error aggregation a single combined error or a list of child errors?
- Who cleans up state belonging to the parent request?

**A correlation ID does not answer these questions.** It only links events; it does not grant a child unrestricted access to the parent's identity or permissions.

## 8. Context across remote service boundaries

Propagating context across a **network/process boundary** differs from copying `ThreadLocal`:
- Allowed metadata must be serialized into the protocol.
- Receivers must validate format, version, size, and source.
- External trace context can be forged by clients; never treat it as an authentication token.
- Authentication/authorization must rely on an independent trusted mechanism.
- Never forward raw access tokens, session objects, or personal data simply because the caller held them in context.
- Receivers must enforce tenant and permission policies from trusted data.

A helpful rule: **propagate correlation, revalidate authority**. If an identity is authenticated and delegated, use a formal delegation mechanism bounded by audience/scope/expiry rather than trusting a tenant ID string sent in trace headers.

### 8.1 Baggage/metadata must have a budget

Some systems carry many extra fields in context. Accepting arbitrary fields lets payloads grow unboundedly across hops, bloating requests or leaking secrets afar. Enforce:
- Key allowlist.
- Total size and value-length caps.
- Valid encoding.
- No arbitrary object graphs, stack traces, or response bodies.
- TTL/hop budgets when business rules require.
- Drop policies for low-priority fields if budget is exceeded.

## 9. Designing APIs without implicit reliance on ThreadLocal

A testable alternative is passing context **explicitly**:

~~~java
// ILLUSTRATIVE SNIPPET, not a standalone runnable program.
record OperationContext(String traceId, String tenantId) {}

interface AsyncOperation {
    java.util.concurrent.CompletionStage<String> run(
            OperationContext context, String requestId);
}
~~~

Pros:
- Callers see the context dependency in the signature.
- No guessing worker threads.
- Each child task receives its own snapshot.
- Easy to test identity, deadlines, and trace propagation.
- Low risk of thread pools leaking prior request state.

Cons:
- Parameters must thread through multiple layers.
- Some library/legacy API signatures cannot be changed.
- Needs an abstraction to avoid pushing context unnecessarily into pure domain functions.

When AOP is used to reduce boilerplate, the advice is not "always pass every context manually," but rather **design an explicit context contract**, then choose among explicit parameters, scoped context holders, wrappers, or framework support so boundaries are managed consistently.

### 9.1 Context objects should be immutable

Java records are convenient for reference-immutable fields. However, a record containing a mutable `List` or `Map` can still have its contents mutated. When a snapshot contains collections, create **immutable copies** or use contractually immutable types.

Do not store references to request bodies, streams, connections, or short-lived objects in a long-lived context. Doing so can cause leaks, operations on closed resources, or use of data after permissions expire.

## 10. Propagation policies by concern

### 10.1 Tracing

- Capture trace context at the right operation boundary.
- Create valid parent/child spans on fan-out.
- Finish spans at **async completion**, not future return, when measuring full operations.
- Ensure a span is not closed twice by racing callbacks and timeouts.
- Avoid a global `currentSpan` field on a shared aspect.

### 10.2 Logging

- Pass only a few safe fields like `traceId` and `operationName`.
- Never print raw `args`, tokens, or payloads.
- Clear logging context on workers in `finally`.
- Prevent logging advice from instrumenting its own sink and triggering recursion.
- Pair with structured events and correlation IDs rather than relying on log line order across threads.

### 10.3 Authorization

- Never treat `traceId`/`tenantId` from context as authentication proof.
- If delegation is needed for background work, use a delegation model with least privilege, expiry, and explicit revocation.
- Revalidate permissions when the task executes if policy demands.
- If the request ends/cancels before a child runs, determine whether the child may still proceed.
- Never hold `lastAuthorizedUser` in a shared aspect field for child tasks.

### 10.4 Transactions

- Transaction contexts may bind to threads/resources with dedicated lifecycles.
- Never blindly copy transaction `ThreadLocal` across executors: connections, locks, and transaction managers may forbid concurrent cross-thread access.
- Consider a **new** transaction boundary for async tasks or platform-supported propagation contracts.
- Define rollback/error rules when parent and child complete at different times.

### 10.5 Retry, deadlines, and cancellation

- Correlation context can carry across retries, yet each attempt needs distinct events/IDs.
- A deadline can propagate as an absolute timestamp or governed budget; avoid resetting the deadline on each hop so requests do not run forever.
- Context propagation does not cancel tasks automatically. Provide cancellation signals, interruption handling, and cleanup.
- If retrying a task on another worker, ensure **the same valid logical operation context** is used, rather than accidentally capturing a retry worker's `ThreadLocal`.

## 11. Common implementation bugs

| Symptom | Likely cause | How to verify | Fix direction |
| --- | --- | --- | --- |
| Async task loses trace ID | Not captured at submission | Compare caller vs. worker context | Wrap task with valid snapshot |
| Task B carries A's trace | Forgot restore/clear `ThreadLocal` | Run two tasks sequentially on same pool worker | `finally` restores previous/removes |
| Nested task loses parent context | Always `remove()` on child exit | Check before/inner/after | Save/restore `previous` |
| One child gets wrong tenant | Shared mutable field | Concurrent fan-out test | Immutable per-invocation context |
| Context stays on caller after submit | Caller sets without restoring | Assert context after submit | Use `try/finally` scope |
| Trace closes too early | After-returning when stage returns | Measure stage completion time | Hook completion properly |
| Downstream stage callback loses context | Continuation not wrapped | Check each stage boundary | Propagate at each needed callback |
| Stale context after timeout | Task keeps running or missing cleanup | Test timeout/cancel/interrupt | Cancellation policy and `finally` |
| Wrong user logged | Identity taken from trace metadata | Multi-tenant security test | Use trusted auth source |
| RAM climbs under heavy load | Context retains large request/target | Heap/retention analysis | Minimal immutable fields, release |
| Context from another thread invisible | `ThreadLocal` doesn't cross executors | Raw vs. wrapped task | Explicit wrapper/context API |
| Wrong advice call counts | Proxy bypass or nested advice | Trace submission/execution join points | Verify actual interception scope |
| Async error not recorded | Only synchronous after-returning | Test failing future/stage | Observe completion/error |
| Mixed request context | Captured mutable reference | Interleaved stress test | Immutable snapshots |
| Expired security conditions | Permission snapshot held too long | Test revocation while queued | Revalidate at execution if needed |

## 12. Evidence-based propagation testing

Asserting "a log line contained trace A once" is not enough. Verify **exact boundaries, scopes, lifetimes, and zero leakage to other tasks**.

| Case | Expected outcome |
| --- | --- |
| Caller has context A, raw task on pool | Worker does not see A by default |
| Caller has A, wrapped task | Worker sees A inside task |
| Caller switches to B after scheduling A | Task A keeps using snapshot A if so designed |
| Two parallel children A1/A2 | Each keeps its own context with right parent |
| Nested scope B inside task A | After B, A is restored |
| Task throws exception | Worker cleans up; caller sees original cause |
| Task canceled before running | No context installed on worker |
| Task canceled while running | Cleanup happens when task exits scope |
| Pool reuses worker | Context-free task sees no old context |
| `CompletionStage` chain | Each continuation requiring context gets it intentionally |
| Retry on another worker | Valid correlation preserved; attempts distinguished |
| Expired deadline | No policy-violating actions proceed |
| Multi-tenant | Identities/tenants never mix across requests |
| Sensitive context | Unneeded tokens/secrets are not propagated |
| Logging sink fails | No recursion or context leak |
| Parent request ends | Child has clear ownership/lifetime |
| Direct/proxy calls | Know which calls actually receive advice |

### 12.1 Testing ordering without relying on the scheduler

Use `Future.get()` or task coordination primitives to assert **post-completion results**, without requiring logs from T1/T2 to print in identical order on every machine. In concurrency tests, focus on:
- Worker context matching the submission snapshot.
- No context remaining after exiting scope.
- Zero cross-request contamination.
- Concurrency/security invariants holding unconditionally.

### 12.2 Test failure paths, not just the happy path

Many bugs surface only on failure branches:
- Callback throws and skips clear.
- Task gets interrupted while waiting on I/O.
- Retry creates a new task from a worker without carrying the right context.
- Logging sink throws, causing advice to skip `finally` improperly.
- Async stage completes exceptionally while audit hooked only the success path.

Place cleanup inside the `finally` of the scope that installed context, not merely after the `return` statement on the success path.

## 13. Reentrancy, pointcuts, and advice scope

An aspect can trigger itself when propagation code calls a helper API also matched by the pointcut. For example:

~~~text
Business call
    -> Advice captures context
        -> Logger/TaskWrapper helper
            -> Pointcut also matches helper
                -> Advice captures context again
                    -> ...
~~~

This is a **reentrancy/cycle** issue, not missing `ThreadLocal` visibility. Fix by:
- Choosing pointcuts with clear business scope.
- Excluding internal helpers/infrastructure from general observation concerns when permitted.
- Separating event/sink channels with one-way dependencies.
- Avoiding unbounded wrapper recursion.
- Testing recursion/stack depth instead of patching with a shared global boolean.

If a reentrancy guard is necessary, scope it properly, restore in `finally`, and **never use it to skip mandatory security/auditing**.

### 13.1 Proxy bypass vs. lost context

When a caller holds a raw target and calls directly, proxy advice may never run. When advice does run yet submitted tasks are unwrapped, workers lose context. Two distinct causes:
1. **Advice was never triggered at the boundary.**
2. **Advice triggered yet failed to propagate to the next boundary.**

To diagnose accurately, record minimal events at **submission interception** and **worker execution**, rather than reading only business task logs.

## 14. Multi-thread safety of shared aspects

A shared aspect instance may prepare tasks for requests A and B concurrently. Mistake:

~~~text
sharedAspect.currentContext = contextA
submit(taskA)

sharedAspect.currentContext = contextB
submit(taskB)

taskA reads sharedAspect.currentContext  // may become B
~~~

Never use a shared mutable field to hold a request-specific snapshot. A `Callable` wrapper created per submission capturing a **`final`/effectively `final` reference to an immutable snapshot** naturally isolates A and B.

If the context holds a mutable map even via a `final` reference, both children can still mutate it. Use immutable copies or define synchronization/ownership.

### 14.1 Policy updates while requests are in flight

AOP configuration can change dynamically. Context A snapshotted at submission will not automatically reflect the newest policy if the task runs an hour later. Decide:
- Which fields are snapshotted for consistency across **one logical operation**.
- Which fields must **be re-read at execution** for permissions, rate limits, or safety.
- Whether policy version or expiry belongs in the context.
- Whether queued tasks must be canceled if an operation is revoked.

This is a **business semantics** decision, not just choosing `AtomicReference` or `ThreadLocal`.

### 14.2 Multiple processes

`ThreadLocal` and in-JVM context objects do not cross processes or networks. Over message queues, serialize minimal metadata in the envelope, validate on the consumer, and pair with trusted protocol authentication. Never treat self-asserted trace baggage from a sender as authority.

## 15. Performance and lifecycle

Every task wrapper/context snapshot incurs cost:
- Allocating wrappers and snapshots.
- Setting/removing `ThreadLocal` or activating an equivalent context mechanism.
- Managing queues, callbacks, and retention.
- Attaching spans/events at boundaries.
- Increasing memory leak risk if closures retain large objects.

Usually this cost is small compared to task I/O, yet never claim it is "free." With high volumes of tiny tasks, measure real overhead and propagate only **required fields**.

A queued task may sit long before running. If closures retain request objects, response streams, large user entities, or sessions, requests are blocked from GC. Store **small IDs/contexts with explicit TTL and ownership**, closing dedicated resources before returning.

### 15.1 Context lifetime differs from task lifetime

Notice the sequence:
1. Request received.
2. Task scheduled.
3. Caller request returns response.
4. Task finally starts executing.
5. Task completes/cancels.

If the task runs at (4) after (3), clarify whether it is still permitted to work **after the request completed**. For background auditing/notifications with independent ownership, this can be valid; for operations needing transaction/request-bound resources, it may not. Context propagation is a data transport mechanism; **it does not decide task survival policy**.

## 16. Misconceptions to avoid

1. **"Caller's `ThreadLocal` goes to every executor worker automatically."** No.
2. **"One request always runs on one thread."** Async can switch threads.
3. **"Thread pools always spawn a new thread per request."** Pools typically reuse threads.
4. **"Just set context on the worker; no need to clear."** Risks leaking into the next task.
5. **"Clearing to null fits every scope."** Nested scopes must restore `previous`.
6. **"Copying the whole request object is fastest."** Can violate lifetime, thread safety, and privacy.
7. **"Trace ID proves the user is logged in."** No, it is correlation metadata.
8. **"Tenant ID from baggage is enough for authorization."** No, trusted identity/policy is required.
9. **"Wrapping the first task gives every callback context."** No, every async stage has its own boundary.
10. **"After-returning on a method returning a Future signals task success."** Not by default.
11. **"`cancel(true)` always stops a task instantaneously."** Not guaranteed.
12. **"`InheritableThreadLocal` solves thread pools."** Unsuitable by default with reused workers and separate lifecycles.
13. **"Stateless aspects need not worry about context."** They may still call dependencies needing invocation data.
14. **"Put context in a shared aspect field for children to read."** Causes races and cross-request contamination.
15. **"All async errors surface on the submit thread."** Usually represented through Future/Stage completion.
16. **"Just pass transaction connections across threads."** Unsafe without specific transaction/resource contracts.
17. **"Context reaching a worker means authorization was granted."** Propagation is not authorization.
18. **"Seeing one trace ID in logs proves it works."** Must verify trace matches the right request and never leaks to other tasks.
19. **"`finally` on the caller cleans the worker."** The two threads have independent scopes.
20. **"Adding context fields is free."** Adds overhead, retention, and secret-leak risks.

## 17. Checklist for implementing AOP async propagation

- [ ] Identify **join points** and boundaries that truly need context capture/activation.
- [ ] Separate **submission** from **execution** on another thread.
- [ ] Design a **minimal immutable context** with approved fields.
- [ ] Never treat correlation IDs as security identities.
- [ ] Capture at scheduling time matching the right logical operation.
- [ ] Wrap `Runnable`/`Callable`/callbacks/stages appropriately; never assume automatic propagation.
- [ ] Install context on the worker and restore `previous` in `finally`.
- [ ] Remove `ThreadLocal` when no `previous` exists; prevent thread pool leaks.
- [ ] Test nested scopes, fan-out/fan-in, and callbacks on different threads.
- [ ] Define Future/Stage outcomes separately from synchronous return.
- [ ] Test exceptions, cancellation, timeouts, retries, and interruption.
- [ ] Never pass thread-bound transactions/resources without explicit support.
- [ ] Obtain identity/tenant from trusted sources and re-check policy when needed.
- [ ] Enforce expiry, revocation, and ownership on queued/background tasks.
- [ ] Serialize only allowed metadata across networks/message queues.
- [ ] Test worker reuse: context-free tasks never see prior task data.
- [ ] Avoid shared mutable `currentContext` fields inside aspects.
- [ ] Ensure pointcuts do not match helpers/sinks and cause reentrancy.
- [ ] Bound baggage, sizes, retention, and sensitive data.
- [ ] Test coverage: tasks via proxy/advice and direct/bypass paths.
- [ ] Measure overhead of context wrappers, logging, metrics, and memory.
- [ ] Write regression tests verifying accurate per-invocation context.

## 18. Self-check exercises

**Question 1.** Caller sets trace A in `ThreadLocal` and submits a raw `Callable` to a thread pool. Is the worker guaranteed to see A?

**Answer:** No. `ThreadLocal` belongs to the thread; for the worker to see A, propagate it across the boundary via a designed mechanism.

**Question 2.** Task A installs context A on a worker and then throws an exception. Without cleanup, what can task B on the same worker encounter?

**Answer:** B can see leftover context A, causing wrong tracing or cross-request data leaks. Restore/remove in `finally`.

**Question 3.** Why capture at submit time instead of reading `ThreadLocal` when the worker starts?

**Answer:** When the worker starts, the worker thread's context may be `null` or belong to another task; the logical operation's snapshot must be transferred from the caller via a task wrapper/metadata.

**Question 4.** Why is `restore previous` safer than always calling `remove` for nested scopes?

**Answer:** If an outer scope holds context P, child scope A must return control with context P intact; `remove` would erase the outer scope's valid context.

**Question 5.** Can `traceId` serve as an authorization key instead of an authenticated principal?

**Answer:** No. `traceId` is correlation metadata and can be forged. Authorization must rely on trusted identity and policy sources.

**Question 6.** An AOP method returns `CompletionStage`; `after-returning` runs as soon as the stage returns. Has it measured actual task completion?

**Answer:** Not necessarily. To measure completion, attach observation to stage completion, distinguishing success, exceptions, and cancellation.

**Question 7.** If a root task fans out to three tasks on another executor, is propagating context only at the root task enough?

**Answer:** Not by default. Deliberate propagation is required at every boundary needing context, establishing appropriate parent/child semantics.

**Question 8.** Should full access tokens and raw request objects be placed in tracing baggage sent to remote systems?

**Answer:** No. Propagate only minimal allowlisted metadata; verify authority through a dedicated security protocol.

**Question 9.** In the Java demo, why does `POST` print `trace=none` right after a failing task?

**Answer:** `ContextScope.with` cleans up context in `finally`, so the worker does not retain A for the next task even though the prior task threw.

**Question 10.** A shared aspect uses a `currentContext` field for tasks to read later. Why is this dangerous?

**Answer:** Concurrent invocations can overwrite the field; task A ends up reading context B. Capture an immutable per-submission snapshot instead.

## 19. Conclusion

**Controlled context propagation across asynchronous tasks** is a problem of **data scope and lifecycle bound to a logical operation**, not merely "setting a `ThreadLocal`."

A sound design must:
1. **Capture** minimal, authorized data at the scheduling boundary.
2. **Propagate** the snapshot across tasks/callbacks under an explicit contract.
3. **Activate** it on the worker while the task actually executes.
4. **Restore/clear** accurately in `finally`, including nested and exception paths.
5. **Distinguish tracing from security**, synchronous from async, stage return from completion, and local threads from remote processes.
6. **Test against context leaks**, alongside correctness, authorization, timeouts, cancellation, and retention.

Remember: **AOP helps separate the context-propagation concern from business logic**, yet it is safe only when every selected boundary and every propagated field **has explicit scope, ownership, access rules, and cleanup mechanisms**.
