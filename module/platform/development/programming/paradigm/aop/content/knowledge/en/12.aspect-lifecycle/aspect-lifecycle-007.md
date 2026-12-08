# Storing State per Invocation Instead of Shared State in Aspects

## 1. The Problem: Who Owns Advice State?

In **Aspect-Oriented Programming (AOP)**, aspects encapsulate **pointcuts** and **advice** for cross-cutting concerns such as logging, tracing, timing, access control, or auditing. Many advice implementations need short-lived data: start timestamps, correlation IDs, original argument values, intermediate results, or a flag indicating whether cleanup occurred.

The critical question is: **does that data belong to a single join-point execution, a target object, a request, a thread, or the entire aspect?**

If one aspect instance is shared across many calls, storing **per-call** data in **aspect fields** can produce wrong results even with zero syntax errors:

```java
// Illustrates the bug; not a standalone program.
final class IncorrectTimingAspect {
    private long startNanos;

    void before() {
        startNanos = System.nanoTime();
    }

    void after() {
        long elapsed = System.nanoTime() - startNanos;
        record(elapsed);
    }
}
```

With two overlapping calls, the second call can overwrite `startNanos` before the first call runs `after`. The first call's duration gets measured from the second call's timestamp. Using `volatile long` does not fix mistakenly assigning **one shared timestamp** to **two invocations**.

**Principle:** *Data meaningful only during a single advice/join-point execution should be kept within that execution's private scope; only data genuinely belonging to a shared scope should live in shared aspect state, with matching concurrency rules.*

> **Scope:** This article discusses foundational and advanced AOP in general, independent of any single tool. “Shared aspect,” “around advice,” “before/after advice,” “join point context,” “control flow,” and “proxy” are used conceptually. Each AOP system may have its own APIs and instantiation policies; the Java 17+ examples below illustrate state management principles rather than universal pointcut syntax.

## 2. Three Axes to Distinguish

An accurate analysis separates:

1. **Aspect instance lifecycle:** shared, per-target, per-flow, per-invocation, or another scope.
2. **Data lifecycle:** per-call timestamps, shareable metadata, target state, request context, session, or cache.
3. **Interception/weaving scope:** which calls actually pass through advice, such as proxy invocations or woven method executions.

```text
Aspect instance: shared
    |
    +--> Invocation A  -> InvocationState[A]
    |
    +--> Invocation B  -> InvocationState[B]
    |
    +--> Invocation C  -> InvocationState[C]

MetadataCache: shared, immutable/thread-safe
```

**A shared aspect does not force using shared invocation state.** The advice instance may be long-lived while each method call still has **its own stack frame and local variables**.

Conversely, **a new aspect instance per invocation** does not guarantee solving every problem if it uses a `static` mutable field or an unthread-safe singleton dependency.

### Scope is semantics, not just a technical storage location

| Data category | Typical appropriate scope | Do not default to |
| --- | --- | --- |
| Method start timestamp | Single invocation | Shared `start` field |
| Temporary args/result for one advice | Local/invocation context | `currentArguments` field |
| Total service-wide call count | Thread-safe shared metric recorder | Per-invocation counter never aggregated |
| Fixed method metadata | Properly keyed immutable shared cache | Repeating expensive Reflection every call |
| Target-specific state | Per-target or identity-keyed | Per-request if the target is shared |
| Trace/correlation ID | Properly propagated request/task context | Shared field or assuming `ThreadLocal` always follows tasks |
| Retry attempt count | Local to the retrying invocation | Singleton aspect's `currentAttempt` |
| Session/user context | Authenticated and properly cleaned scope | Thread or default singleton aspect |

Not every concern needs state. Advice checking argument values directly can be completely stateless.

## 3. Why Shared Fields Fail: Two Kinds of Overlap

### 3.1. Concurrency between two threads

Suppose a shared aspect has a `currentId` field:

```text
Thread A                         Thread B
-----------------------------------------------
before(A):
  currentId = "A"
                                 before(B):
                                   currentId = "B"
after(A):
  log(currentId)   // Logs "B": wrong
                                 after(B):
                                   log(currentId)
```

Reads and writes on the same field can suffer **data races** without synchronization. Even if synchronization fixes memory visibility, knowing “which ID belongs to which invocation” still demands separate state. If a lock protects only individual get/set calls, another thread can overwrite the field right after the lock is released.

### 3.2. Reentrancy on a single thread

**Reentrancy** occurs when an advice or target triggers another join point handled by the advice **before the outer invocation completes**. Multiple threads are not required.

```text
before(outer): currentId = outer
  target.outer()
    -> before(inner): currentId = inner
       target.inner()
       after(inner): currentId = inner
after(outer): currentId = inner   // Wrong even on one thread
```

Keeping a shared `currentId` field causes the outer call to lose its info within a single synchronous call chain. Wrapping each read/write in `synchronized` does not recover the outer ID. Even a reentrant lock around the whole chain still lets the same thread enter the inner call; if there is only one slot for data, it still gets overwritten.

**You need entry/exit-scoped state, not just locking.**

### 3.3. Why `volatile` and atomics do not solve correlation

`volatile` helps cross-thread visibility, not turning one field into multiple slots for multiple invocations. `AtomicReference<String>` allows atomic updates of a reference, yet still holds **only one shared reference**. Neither tells A's `after` to read snapshot A rather than snapshot B.

This is a **data model flaw**, not merely a non-atomic write.

## 4. Preferred Solution: Local State Inside Around Advice

When an **around advice** wraps the entire call and the API supports `proceed` or equivalent, state should be declared **inside the advice invocation**:

```java
// Java pseudocode for around advice; not a standalone compilable file.
Object around(ProceedingJoinPoint joinPoint) throws Throwable {
    long start = System.nanoTime();       // Private local per call.
    String operation = joinPoint.name();   // Private local per call.
    try {
        return joinPoint.proceed();
    } finally {
        recordDuration(operation, System.nanoTime() - start);
    }
}
```

`ProceedingJoinPoint` here is a **hypothetical interface name to express the principle**, not a standard Java SE API. In a real tool, substitute its corresponding invocation/proceed API.

Each advice call gets its own stack frame:

```text
around(A):
  start_A, operation_A
  proceed(A)

around(B):
  start_B, operation_B
  proceed(B)
```

Two calls can run concurrently or nestedly, yet `start_A` and `start_B` are **not the same variable**.

### Why `finally`?

If the goal is **closing a scope or recording duration on both success and failure**, `finally` usually expresses the intent directly: cleanup runs on both return and throw paths per Java/AOP semantics.

However, an **exception from cleanup itself** can mask the target's exception. For auxiliary logging/metrics, isolate sink errors under a suitable policy. For mandatory auditing, a recording failure may need to alter the outcome. Never default to `catch(Throwable) {}` swallowing all errors.

### Where should `start` be captured?

Capture `start` before `proceed` to measure **the duration covered by around**. If placed after `proceed`, you measure only post-processing, not target execution. If an outer advice retries, duration covers all retries; if the advice is inside retry, per-attempt durations can differ. Nesting position and ordering affect metric meaning.

## 5. Choosing Which Data May Be Shared

Not every mutable field is wrong. A shared aspect can hold **valid shared state**:

- `LongAdder` counting total calls.
- An immutable policy snapshot or safely published reference to updated configuration.
- Method/type metadata cache with proper keys and synchronization.
- A logger or audit sink designed to be thread-safe.
- A rate limiter holding shared state matching policy.
- Shared circuit breaker state if required by the fault-control contract.

However, fields like `currentUser`, `currentRequestId`, `currentResult`, `startTime`, `lastThrowable`, or `retryAttempts` are usually **unsuitable** when serving only one invocation.

### Example of properly scoped total metrics

```java
// Simple Java helper; can reside in an appropriate class.
final class InvocationCounter {
    private final java.util.concurrent.atomic.LongAdder total =
            new java.util.concurrent.atomic.LongAdder();

    void increment() {
        total.increment();
    }

    long count() {
        return total.sum();
    }
}
```

`LongAdder` works well for high-contention counters; `sum()` is not necessarily a strict atomic snapshot while concurrent updates continue. That is fine for approximate point-in-time metrics, yet unsuitable if strict transactional counter consistency is required.

**Using local state for per-call data and shared concurrency-safe components for totals** is usually a clean separation of concerns.

## 6. Runnable Java 17+ Example: Shared Field Breaks Immediately on Nested Calls

This example uses **Java Dynamic Proxy** as a minimal AOP interceptor with no external AOP libraries. It builds two proxies over the same target:

1. **Shared-field proxy** attempts to keep `currentId` in a shared handler field; nested outer and inner calls overwrite the field.
2. **Invocation-local proxy** keeps `id` in a local variable per handler call; outer and inner keep separate state.
3. **Error branch** shows local state still works when the target throws an exception and `finally` always runs.

To create nested intercepted calls explicitly, the target is given a **self reference pointing to the proxy** and explicitly calls `self.execute("inner")`. This is an **intentional demo choice**. In common proxy-wrapper models, `this.execute("inner")` inside a raw target usually **does not** re-enter the proxy; without passing through the proxy, inner advice never runs either. The two phenomena must be distinguished.

### 6.1. File `InvocationStateDemo.java`

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class InvocationStateDemo {

    interface Service {
        String execute(String id);
    }

    static final class Target implements Service {
        private Service self;

        void setSelf(Service self) {
            this.self = self;
        }

        @Override
        public String execute(String id) {
            System.out.println("target.enter " + id);

            if ("outer".equals(id)) {
                self.execute("inner");
            }

            if ("fail".equals(id)) {
                throw new IllegalArgumentException("rejected");
            }

            System.out.println("target.exit " + id);
            return "result:" + id;
        }
    }

    static Object proceed(Method method, Object target, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapped) {
            throw wrapped.getCause();
        }
    }

    // Intentionally WRONG: shares a single state slot across all invocations.
    static final class SharedFieldHandler implements InvocationHandler {
        private final Service target;
        private String currentId;

        SharedFieldHandler(Service target) {
            this.target = target;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            currentId = (String) args[0];
            System.out.println("shared.before " + currentId);

            try {
                Object result = proceed(method, target, args);
                System.out.println("shared.after " + currentId);
                return result;
            } catch (Throwable error) {
                System.out.println("shared.error " + currentId);
                throw error;
            } finally {
                System.out.println("shared.finally " + currentId);
            }
        }
    }

    // CORRECT: separate local variable for each handler execution.
    static final class InvocationLocalHandler
            implements InvocationHandler {
        private final Service target;

        InvocationLocalHandler(Service target) {
            this.target = target;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            String id = (String) args[0];
            System.out.println("local.before " + id);

            try {
                Object result = proceed(method, target, args);
                System.out.println("local.after " + id);
                return result;
            } catch (Throwable error) {
                System.out.println(
                        "local.error " + id + " "
                        + error.getClass().getSimpleName());
                throw error;
            } finally {
                System.out.println("local.finally " + id);
            }
        }
    }

    static Service proxy(Service target, InvocationHandler handler) {
        return (Service) Proxy.newProxyInstance(
                Service.class.getClassLoader(),
                new Class<?>[] { Service.class },
                handler);
    }

    public static void main(String[] args) {
        System.out.println("== shared field ==");
        Target badTarget = new Target();
        Service bad = proxy(
                badTarget, new SharedFieldHandler(badTarget));
        badTarget.setSelf(bad);
        System.out.println("caller " + bad.execute("outer"));

        System.out.println("== invocation local ==");
        Target goodTarget = new Target();
        Service good = proxy(
                goodTarget, new InvocationLocalHandler(goodTarget));
        goodTarget.setSelf(good);
        System.out.println("caller " + good.execute("outer"));

        System.out.println("== exception ==");
        try {
            good.execute("fail");
        } catch (IllegalArgumentException error) {
            System.out.println("caller caught " + error.getMessage());
        }
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 InvocationStateDemo.java
java InvocationStateDemo
```

**Exact expected standard output:**

```text
== shared field ==
shared.before outer
target.enter outer
shared.before inner
target.enter inner
target.exit inner
shared.after inner
shared.finally inner
target.exit outer
shared.after inner
shared.finally inner
caller result:outer
== invocation local ==
local.before outer
target.enter outer
local.before inner
target.enter inner
target.exit inner
local.after inner
local.finally inner
target.exit outer
local.after outer
local.finally outer
caller result:outer
== exception ==
local.before fail
target.enter fail
local.error fail IllegalArgumentException
local.finally fail
caller caught rejected
```

### 6.2. Why is the shared-field proxy wrong?

When `bad.execute("outer")` is called, the handler sets `currentId = "outer"`. Target receives `outer` and calls `self.execute("inner")` — the `self` reference was set to the **proxy**. The handler runs again and writes `currentId = "inner"`. When `inner` exits, the field stays `"inner"`.

After returning to `outer`, `SharedFieldHandler` reads **the same field** again and prints:

```text
shared.after inner
shared.finally inner
```

Whereas those last two lines actually belong to **the `outer` execution**. This is a correlation bug caused by **reentrancy**, without needing a second thread.

### 6.3. Why is the local proxy right?

In `InvocationLocalHandler.invoke`, each call creates **its own local `id` variable** from that call's argument. Outer retains `"outer"` and inner retains `"inner"`. When inner returns, outer's local variable **is not overwritten**.

Therefore:

```text
local.after inner
local.finally inner
...
local.after outer
local.finally outer
```

accurately reflects both invocations. The handler is still **a single shared instance** across both calls, yet the state requiring correlation lives on each stack frame.

### 6.4. Does the error branch lose state?

`good.execute("fail")` throws `IllegalArgumentException("rejected")`. Reflection can wrap errors in `InvocationTargetException`, so `proceed` unwraps it to propagate the original `Throwable`. The handler prints `local.error fail IllegalArgumentException` then `local.finally fail`. The caller ultimately receives `rejected`.

The example neither swallows errors nor alters return values, nor relies on shared fields to figure out which invocation an error belongs to.

### 6.5. Meaning of `target.setSelf(proxy)`

We **intentionally** had the target call a reference pointing to the proxy to produce **two nested advice invocations**. If you replace `self.execute("inner")` with `this.execute("inner")` inside the target while using only a proxy wrapper, the inner call usually bypasses the handler. The demo then produces no nested advice, which is an **interception coverage** issue, distinct from shared-field correctness.

A bytecode weaver supporting execution join points can intercept nested executions differently. Do not generalize that every AOP model handles self-invocation like Java Dynamic Proxy.

### 6.6. Limitations of the example

- Single Java SE file with an interface proxy, **not a full AOP engine or pointcut DSL**.
- The shared-field handler is intentionally broken to demonstrate reentrancy; do not use it in production.
- The example uses one thread for deterministic output; shared-field also fails under multithreading.
- Logging uses only `System.out.println`; real metrics/auditing require proper sinks, redaction, and error policies.
- `id` and string results are trivial; complex mutable state still needs ownership/synchronization.
- No retry, context propagation, or timing is implemented in the main demo.
- Do not make a `self` proxy circular dependency a default habit just to get nested advice; the demo uses it deliberately to expose the bug.

## 7. Separate Before and After: Do Two Advice Methods Automatically Share Local State?

Around advice ideally keeps state between “before” and “after” in **the same stack frame**. However, in some AOP systems, developers may only have **before advice** and **after advice** as two separate Java methods.

```text
before(joinPoint) -> creates start
target(...)
after(joinPoint)  -> needs to read start back
```

A local variable declared **inside `before`** does not automatically become a local variable **inside `after`**. The two advice calls have two separate stack frames. A **correlation mechanism** is needed if state must pass from `before` to `after`.

### Available options

1. **Around advice:** keeps state inside a single invocation wrapping the target, if supported by the tool.
2. **Invocation context object:** the engine supplies a container bound specifically to that call; `before` puts values in, `after` retrieves from that same container.
3. **Explicit scoped state:** a wrapper or pipeline creates a state object and passes it between hooks by invocation ID.
4. **Thread-bound flow stack:** usable if the entire scope runs synchronously on one thread, with balanced push/pop order.
5. **Per-request/task context:** fits if state needs sharing across multiple join points of the same request, not just one method.

**Do not assume you can accurately pair `before` and `after` using only method name, target object, or thread ID.** A method can be called recursively, nestedly, concurrently, or on the same thread executing consecutive requests.

### Correlation keys must uniquely identify the call

A `(target, method)` key can collide between two calls to the same method on the same target. A `threadId` key cannot distinguish two nested calls on the same thread. A `requestId` key can conflate multiple method executions within the same request.

If you need to store “timestamp of call X,” it is best to have an **invocation identity** or a stack/scope preserving nesting structure. Do not use a broader-scoped identifier as a stand-in for individual method-call identity.

## 8. Scoped Stack for Nested Calls

If a runtime provides only before/after and the whole chain runs synchronously on one thread, a thread-bound stack correlates much better than a single field:

```text
before outer  -> push State(outer)
before inner  -> push State(inner)
after inner   -> pop State(inner)
after outer   -> pop State(outer)
```

**LIFO order** is essential. If `after` does not run in strict nested order, or async callbacks exist, a thread stack may not apply.

### Illustrative pseudocode

```java
// Conceptual illustration, not a standalone program.
ThreadLocal<Deque<InvocationState>> stack = ...;

void before(JoinPoint point) {
    stack.get().push(new InvocationState(point.id()));
}

void afterFinally(JoinPoint point) {
    InvocationState state = stack.get().pop();
    verifyMatch(state, point);
    if (stack.get().isEmpty()) {
        stack.remove();
    }
}
```

`JoinPoint` and `InvocationState` are used **conceptually**. With a real engine, verify:

- Is `before` advice guaranteed to run before the corresponding `after-finally`?
- Can an exception thrown inside `before` skip `pop`?
- Can advice be skipped by an outer `around`?
- Do recursive calls / nested join points obey LIFO?
- If the target switches to async, which thread runs `after`?
- If cleanup throws, is the stack still restored?

**Unless these conditions are proven, do not treat a `ThreadLocal` stack as a universal mechanism to simulate per-invocation state.**

## 9. `ThreadLocal` Is Thread-Scoped Storage, Not Automatically Per-Call

`ThreadLocal<T>` gives each thread its own value per `ThreadLocal` object. It avoids some cross-thread interference, yet does not automatically provide invocation IDs or request lifecycles.

```java
// Illustrative snippet; can live inside a class.
private static final ThreadLocal<String> CURRENT =
        new ThreadLocal<>();
```

If `before` sets `CURRENT.set("A")` and an inner advice on the same thread sets `"B"`, then after inner finishes, outer sees `"B"` unless restored. That is the reentrancy bug in another disguise.

### Scoped restore must handle prior values too

A safer pattern when a single slot per thread suffices:

```java
// Illustrative snippet given Runnable work and ThreadLocal<String> CURRENT.
String previous = CURRENT.get();
try {
    CURRENT.set("current");
    work.run();
} finally {
    if (previous == null) {
        CURRENT.remove();
    } else {
        CURRENT.set(previous);
    }
}
```

This protects the outer scope's value during nested flows **on the same thread**, yet does not automatically distinguish invocations when callers intentionally hold parallel/async scopes. If `null` is a meaningful value distinct from “unset,” you need a dedicated presence representation.

### Why is `remove()` vital in thread pools?

Thread pools reuse workers. If request R1 stores context in `ThreadLocal` and forgets to clear it, request R2 on the same worker can accidentally read R1's state. This can cause **data leaks** and corrupted audit/authorization context.

`remove()` prevents holding unneeded references and prevents contamination, yet when nested scopes have a prior value, you must **restore** rather than unconditionally removing.

## 10. Asynchrony and Executors: An Invocation Can Outlive the Current Stack

A method may return `CompletableFuture<T>` immediately while actual work executes on another thread:

```java
// Illustrative Java, not a standalone file.
CompletableFuture<String> future =
        CompletableFuture.supplyAsync(() -> compute());
```

If around advice measures from `before` until **the method returns the future object**, it measures **initiation/scheduling time**, not necessarily time until computation finishes. Local `System.nanoTime()` is still accurate for the synchronous scope of method return, yet may **not be the business metric intended**.

### Separating method return from task completion

```text
Caller invokes asyncMethod()
    |
    +-- Method returns CompletableFuture<T> --------> around ends?
              |
              +-- Worker executes later
                          |
                          +-- Future completes with T / error
```

To measure **latency until completion**, attach callbacks/stages explicitly per contract. Attaching a new callback and returning a mapped/observed future may alter certain semantics regarding identity or cancellation; choose the right API and test.

### Capturing local state for callbacks

A callback can capture an **immutable invocation context**:

```java
// Illustrative snippet where CompletableFuture<T> future exists.
long start = System.nanoTime();
String operation = "fetch";
return future.whenComplete((value, error) -> {
    recordCompletion(operation, System.nanoTime() - start, error);
});
```

This snippet illustrates logic, **not a standalone program**; return types and behavior depend on the declared method contract. `whenComplete` returns a dependent stage with its own semantics; it does not mean every failure/cancellation behaves like a synchronous return. Measurement code must also prevent errors in `recordCompletion` from unexpectedly altering completion.

**Capturing locals in a callback** avoids a shared `currentOperation`; yet captured context must still be controlled for lifetime, security, and size.

## 11. Propagation: Which State Should Cross Threads/Tasks?

An **invocation-local timer** may be needed only within the synchronous stack. Yet a **request's trace ID** may need to travel across many methods and tasks. The two states do not share the same scope.

| State | Where should it usually live? | When moving to a worker? |
| --- | --- | --- |
| Sync method timing mark | Local inside around | No need to pass if metric ends at return |
| Async operation timing mark | Immutable context/callback state | Capture/propagate deliberately |
| Request trace ID | Request/task context | Must propagate via supported mechanism |
| Current transaction/resource scope | Boundary managed by resource owner | Does not transfer automatically; needs explicit contract |
| Service total counter | Shared metric component | Use shared thread-safe component |
| Retry attempts of one call | Local inside retry around | Follows retry flow |
| Authorization context | Authenticated, time-bounded context | Propagate and verify access at proper boundaries |

**Do not try to pass the entire aspect instance** just to carry a trace ID. That can retain object graphs, resources, and mutable state not belonging to the new task. Pass a **minimal, immutable context or snapshot with clear ownership**.

### One request with many nested calls

Request R may call method A, then B, then C. Sharing one trace ID across all three makes sense; however, **start timestamps for A, B, and C must differ**. Using one request-level `startTime` field to measure all three breaks because they overlap.

## 12. Per-Invocation State Differs from Per-Target State

An aspect may be instantiated per target: Target X uses Aspect[X], Target Y uses Aspect[Y]. That isolates state **between targets**, yet two invocations on the same X still share Aspect[X].

```text
Target X
   |
   +--> Invocation X1
   +--> Invocation X2
           |
        Aspect[X] (target's shared state)
```

If Aspect[X] has `currentId`, X1 and X2 can still overwrite each other. **Per-target does not substitute for invocation-local state.**

Conversely, creating a new aspect per invocation isolates instance state, yet requires weighing allocation cost, static fields, and shared dependencies. In many cases, shared aspect + local variables is **simpler** while preserving exact semantics.

### When does per-target fit?

A counter of total operations **specific to target X**, a per-target metadata cache, or configuration tied to X's identity can fit per-target. Yet knowing “which execution is currently in the after phase” usually still requires local/correlated invocation state.

## 13. Static Fields and Singleton Dependencies Break Isolation If Misused

```java
// Illustrative example:
final class PerInvocationAspect {
    private static String LAST_ID;

    void before(String id) {
        LAST_ID = id;
    }
}
```

Even though a new `PerInvocationAspect` is created each time, `LAST_ID` remains a **static field** scoped to class identity, shared across all instances. Thus the correlation bug persists.

Similarly, a fresh aspect instance may hold a reference to **the same shared mutable helper**. If the helper has a `currentRequest` field, changing the aspect's scope does not eliminate the bug in the helper.

### Inspect the whole object graph

Ask:

- Which scope do fields on the aspect belong to?
- Are dependencies created fresh or shared?
- Do static/global caches store per-request data?
- Do closures/lambdas capture mutable objects living beyond the scope?
- Is there a map storing invocation context that never removes entries on completion?
- Is a data structure unintentionally shared on the target side?

**Isolation is a property of reference paths and ownership**, not merely how an aspect class is named.

## 14. Immutability and Snapshots for Per-Call State

State can be represented with a Java 17+ record:

```java
// Illustrates a record used as per-invocation data.
record InvocationContext(
        String operation,
        String traceId,
        long startedAtNanos
) { }
```

Such a record is **shallowly immutable** since its components cannot be mutated via setters. However, if a component is a mutable `List`, the record still points to a mutable collection; **records do not automatically deep-copy data**.

An immutable invocation context helps:

- Reduce the risk of advice silently mutating another call's information.
- Pass/capture context cleanly across callbacks.
- Write deterministic input tests.
- Avoid a mutable “current invocation” field on a singleton.

Yet it does not automatically create transactions, guarantee authorization, or propagate context across every executor.

### Minimal context

Do not copy entire argument lists or user objects for every invocation. Keep only genuinely needed fields: operation name, non-sensitive correlation ID, timestamp, policy flags. Storing return objects or Throwables in long-lived contexts can prolong lifetimes of large data and sensitive details.

## 15. Accurate Timing: Units and Clocks

For durations within a single JVM, `System.nanoTime()` is typically suitable because it measures **elapsed time**, not wall-clock calendar time. The absolute `nanoTime` value is not a UNIX timestamp and should not be stored as a date/time.

```java
// Illustration inside around advice.
long start = System.nanoTime();
try {
    return proceed();
} finally {
    long elapsedNanos = System.nanoTime() - start;
    timer.record(elapsedNanos);
}
```

If another invocation writes `start` into a shared field mid-flight, `elapsedNanos` can be wrong even though subtraction uses the right API.

### Questions about duration semantics

- Measure before validation or only the business method body?
- Measure each attempt or total across retries?
- Include other logging/audit advice?
- Method returns a future: measure until return or completion?
- Measure when the target throws an exception?
- Output units: nanos, microseconds, or milliseconds?
- Include lock/IO wait times?
- Does metric sink overhead affect timing?

**Local state ensures timestamps belong to the right invocation; advice placement and contracts determine what the metric measures.**

## 16. State for Retries Must Not Be Shared

An around advice capable of calling `proceed` multiple times can perform retries. The attempt counter should belong to **the outer retrying call**:

```java
// Pseudocode, not a standalone program.
int attempt = 0;
while (true) {
    attempt++;
    try {
        return proceed();
    } catch (TransientFailure error) {
        if (attempt >= maxAttempts) {
            throw error;
        }
    }
}
```

If `attempt` lives in a shared field, two concurrent retrying invocations interfere with each other; caller A might abort due to caller B's attempt count.

**Additional caveat:** Retries are safe only with proper error/timeout/idempotency policies. The target object may have caused side effects before throwing a timeout; correct per-invocation state does not by itself make retrying business-safe.

## 17. State for Audit/Tracing: Correlation Must Be Semantic

An audit event may need:

- Operation kind.
- Target or entity ID.
- Success/failure status.
- Trace/correlation ID.
- Start/end timestamps.
- Specific permitted data fields.

Each field has its own scope. For instance, a **trace ID** can span a request, while a **span ID** attaches to one operation. Never use a `lastTraceId` field on a singleton aspect to connect callbacks.

### Mistakes that leak information

`System.out.println(args)` inside advice can accidentally print credentials, tokens, or PII. Switching from shared fields to per-call context **does not automatically solve data-protection policy**. You still need redaction, retention limits, and approved destination sinks.

A large captured per-call context holding a request object inside a long-lived callback can keep sensitive data alive longer than intended. Smaller, immutable contexts with explicit TTL/cleanup are easier to control.

## 18. Same Thread, Multiple Flows: Stack and Cleanup

A server thread can handle R1 then R2 sequentially, or one request can invoke nested flows:

```text
Thread T:
  enter R1
     enter nested operation
     exit nested operation
  exit R1

  enter R2
  exit R2
```

If using one `ThreadLocal` slot and forgetting to restore during the nested operation, R1 can see the nested operation's value. If forgetting `remove()` after R1, R2 can receive R1's data.

Thus a scoped context should consider:

1. **Push/replace** on entry.
2. **Restore previous** on exit.
3. **Remove** when no scope remains.
4. **Cleanup in `finally`** even if the target throws.
5. **No implicit propagation** across task boundaries without policy.
6. **Never reuse** an ended context.

**A local variable in `around`** needs none of this thread management if used solely within one advice invocation. Prefer the simplest solution fitting the scope.

## 19. Do Not Assume All Advice Runs on the Same Thread

Some AOP models observe synchronous method execution right on the target's thread; however, callback/event/interceptor systems may dispatch work to another thread or schedule it after the method returns.

If `before` runs on thread A and a cleanup callback runs on thread B, A's `ThreadLocal` will not automatically give B access to the right state. You need an explicit carrier or engine-guaranteed correlation.

**Never design around “before always sets ThreadLocal and after always retrieves it” as a universal truth** without knowing the exact AOP runtime/hooks in use.

### CompletableFuture completion

A future can complete normally, exceptionally, or by cancellation. Completion callbacks may run on the completing thread or a thread chosen by the API/executor. Advice measuring async operations must handle each outcome and avoid holding scope after completion.

If callbacks attach multiple times or retries reuse state, define **exactly-once completion recording** per desired event semantics. Do not abuse a shared `finished` boolean across invocations; if a flag is needed, it belongs to a specific context or per-operation-ID state machine.

## 20. Exceptions: Do Not Let Cleanup Unintentionally Alter Outcomes

Suppose the target throws `IllegalArgumentException`, yet advice tries to record a metric and the sink also throws:

```text
Target throws OriginalError
   |
Advice.finally -> MetricSink throws SinkError
   |
Caller may see SinkError instead of OriginalError
```

If the metric is auxiliary observability, sink errors may need isolation under an appropriate policy. If auditing is mandatory, failing the operation may be required. There is no single rule for every concern; choose according to requirements.

### Local state stays accurate when exceptions occur

With around advice:

```java
// Pseudocode for an around advice.
String id = currentInvocationId();
try {
    return proceed();
} catch (Throwable error) {
    recordFailure(id, error);
    throw error;
} finally {
    closeScope(id);
}
```

Local `id` still belongs to that exact invocation on the throw path. If replaced by a shared field, a nested advice could cause `recordFailure` to attach the outer error to the inner ID.

**Never catch `Throwable` and swallow all errors** just to avoid disrupting business flow; watch out especially for serious errors that must not be turned into fake successes.

## 21. Per-Target State Does Not Automatically Solve Concurrency

Target instance X used by two threads:

```text
Thread A --> Target X --> Aspect[X]
Thread B --> Target X --> Aspect[X]
```

If the per-target aspect has a `start` or `currentId` field, both threads still contend. Per-target only isolates **between X and Y**, not **between concurrent calls to X**.

A per-control-flow aspect also has different semantics: it isolates by an engine-defined dynamic flow, usually tied to the call stack. An async flow does not automatically bridge across an executor.

**Rule:** State scope must match **the logical entity the state describes**, not merely a convenient nearby point like target or thread.

## 22. Benefits of Shared Aspect + Local State

1. **Less shared state to synchronize:** each invocation has its own local variables.
2. **Avoids contamination:** invocation A cannot misread invocation B's context.
3. **Lower lifecycle cost:** no need to allocate a new aspect object just to store a timestamp.
4. **Easier testing:** invocations have independent inputs/outcomes.
5. **Reentrancy support:** nested calls get separate stack frames.
6. **Compatible across weaving models:** if the engine runs the same advice method on a shared instance, Java locals remain per-call.
7. **Clear failure reasoning:** `try/catch/finally` inside one invocation defines boundaries cleanly.
8. **Reduced memory retention risk:** avoids keeping request objects in long-lived fields.

These benefits do not mean a shared aspect is **always right**. If a concern genuinely needs per-target or per-flow state, use the matching scope. Yet when data lives for only one call, local state is a strong default.

## 23. Cases Where Local State Alone Is Not Enough

### 23.1. Before and after are two separate methods

Locals of `before` are not in scope in `after`. You need an invocation context or scope manager.

### 23.2. Async callbacks need data after method return

Locals can be captured by lambdas, yet the closure's lifecycle/lifetime must fit the async operation, not just the synchronous stack.

### 23.3. Multiple join points belong to the same request

A request's trace ID is shared across many invocations; each advice can read from the request context without copying mutable state into singleton fields.

### 23.4. State must persist across multiple calls to the target

A per-target counter must outlive one invocation; locals reset. Use per-target or a shared map with the right key and cleanup.

### 23.5. Results need multithreaded aggregation

An isolated local counter does not replace a multi-thread metric total. A thread-safe aggregator component is required.

**Do not turn “state per invocation” into a demand that all data be local.** The true goal is classifying data and assigning the right lifecycle to each piece.

## 24. Placing State into an Explicit Context Object

When multiple per-invocation variables exist or must be passed to helpers, creating a context object improves readability:

```java
// Java 17+ illustrative immutable data holder.
record CallInfo(
        String operation,
        String correlationId,
        long startedAtNanos
) { }
```

An around advice can create a `CallInfo` and pass it to timing/logging helpers. For mutable data strictly inside one invocation, a private state object works, provided you **never publish that object to other invocations**.

### Ownership checks

- Who creates the context?
- Who is allowed to mutate it?
- Is the context thread-safe if passed across multiple tasks?
- Is a snapshot/copy needed to prevent mutation?
- When does the context expire?
- Does it contain secrets?
- Does it retain references to large targets or return values longer than needed?

**A context object does not become per-invocation merely by being named `InvocationContext`.** If you store one context instance in a shared field and reuse it, it is still shared state.

## 25. Correlation Keys: Join Point Identity Is Not Enough

Two calls `Service.save("A")` and `Service.save("B")` can share:

- The same method signature.
- The same target object.
- The same thread (nested or sequential).
- The same request ID.
- The same pointcut match.

Yet they are **two distinct invocations**. If storing each call's start time, the key must tell them apart. A method metadata key suits **caching reflection metadata**, not **storing an active timer for one call**.

### Identity and memory

If building a shared `Map<InvocationId, State>` to link `before`/`after`, you need:

- IDs unique within the required scope.
- Map/thread safety.
- Cleanup on all return/throw/cancellation paths.
- Timeouts for orphaned state.
- Memory bounds and limits on in-flight calls.
- Avoiding early ID reuse causing collisions.

In a synchronous call with around advice, **local state eliminates much of this complexity**.

## 26. Testing Concurrency via Controlled Ordering, Not Luck

A test saying “spawn 100 threads and hope a race appears” is unreliable. Use primitives like `CountDownLatch` or `CyclicBarrier` to force interleaving order.

Example scenario to catch shared-field bugs:

```text
Task A: before(A) -> signal ready -> wait for B
Task B: wait for A ready -> before(B) -> signal done
Task A: after B done -> after(A) -> check if ID is still A?
```

If the aspect uses a `currentId` field, the test can observe B inside `after(A)`. After switching to local/invocation context, `after(A)` still sees A.

Do not rely on fixed-duration `Thread.sleep(...)` as the sole way to trigger races; differing schedulers make tests flaky.

### Testing reentrancy is even cheaper

The `InvocationStateDemo.java` example reproduces the bug **deterministically on a single thread**. That is an important test even when an app appears synchronous.

## 27. Per-Invocation State Test Matrix

| Test case | What to prove |
| --- | --- |
| Two sequential calls | State does not leak into the next call |
| Two concurrent calls | Each invocation's ID/start/result is independent |
| Nested call on same thread | Outer state preserved after inner finishes |
| Multi-level recursion | Each depth has separate state and unwinds properly |
| Target succeeds | Advice uses right state and passes return per contract |
| Target throws | Error log bound to right invocation, cleanup runs |
| Advice itself throws | No leaked context into subsequent calls |
| After/cleanup throws | Outcome handled per policy |
| Around skips proceed | State still cleaned up when target is skipped |
| Around proceeds multiple times | Attempt count differs from outer invocation count |
| Separate before/after | Correlation key/stack matches scope |
| Nested ThreadLocal | Previous values restored in right order |
| Thread pool reuses worker | No leftover context from prior request |
| Async future | Measures until method return or completion as intended |
| Cancelled callback | Context released and outcome recorded properly |
| One target, multiple proxies | Does aspect state belong to proxy, target, or invocation? |
| Per-target aspect | Two calls on same target still isolate invocation state |
| Raw target bypasses proxy | Do not mistake missing advice for state bug |
| Shared metric counter | Aggregate total accurate, not using per-call field |
| Class loader/plugin reload | Caches/contexts do not retain old resources/loaders |
| Sensitive arguments | Logs do not expose data even with correct per-call state |

Tests should compare **before and after state**, **advice run counts**, **target execution counts**, **what results/exceptions callers observe**, and **whether unwanted references remain after completion**.

## 28. Diagnosing Bugs: Wrong State or Advice Didn't Run?

When logs show the wrong ID or missing lines, classify the issue:

**Case A — Advice ran, wrong state.** E.g., `currentId` field overwritten by an inner invocation. Fix state ownership/scope.

**Case B — Advice did not run.** Calls may be bypassing the proxy, pointcut didn't match, aspect wasn't woven, or an outer around advice skipped `proceed`. Local state cannot help advice that was never invoked.

**Case C — Advice ran, state right, sink didn't emit log.** Logging/metrics might be disabled, sampled, or failing. Separate “entered advice” from “emitted event.”

**Case D — Advice ran on a different thread.** Context propagation is missing, even though proxy/weaving coverage is fine.

Debugging steps:

1. Identify invocation path and target.
2. Identify aspect instance identity/lifecycle.
3. Identify state storage location, owner, and key.
4. Check reentrancy/concurrency.
5. Check return/throw/`finally` and cleanup.
6. Check async handoff and context carriers.
7. Check output sinks and data masking.
8. Check scope managers/caches and memory retention.

Do not rush to slap `synchronized` around all business logic to fix a bug that should be solved with a local variable.

## 29. Common Misconceptions

1. **“A singleton aspect must use singleton state for everything.”** A shared instance still gets fresh local state per invocation.
2. **“With only one thread, nothing can go wrong.”** Nested/reentrant advice can still overwrite fields.
3. **“`volatile` makes `currentId` per-call.”** Volatile does not create per-invocation slots.
4. **“`AtomicReference` fixes mixed request logs.”** Atomicity does not solve correlation.
5. **“A per-target aspect is per-invocation.”** One target can be called concurrently many times.
6. **“`ThreadLocal` is the same as request scope.”** Thread pools and asynchrony separate those scopes.
7. **“`ThreadLocal` doesn't need `remove` because threads exit.”** Worker threads can live for a very long time.
8. **“`remove` alone suffices for nested flows.”** You must restore previous context appropriately.
9. **“`before` local variables automatically exist in `after`.”** Two advice methods have separate stack frames.
10. **“Method name is an invocation ID.”** Many calls share the same method and target.
11. **“Per-invocation aspect isolates static fields per call.”** Static belongs to class identity.
12. **“Capturing the whole request object in a callback is harmless.”** It can prolong lifetimes and expose data.
13. **“Method returning a future means the work is done.”** Method return differs from future completion.
14. **“A local timer definitely measures end-to-end.”** Depends on advice nesting and async boundaries.
15. **“A shared aspect cannot hold a cache.”** Shared caches are valid if keys and concurrency are right.
16. **“Adding locks fixes all state bugs.”** Locks do not fix mis-scoped state.
17. **“Audit failures are just log failures.”** Mandatory audits may require failing closed.
18. **“One proxy equals one aspect invocation.”** One proxy can be called many times; handlers may hold shared state.
19. **“Having scope context automatically grants security.”** Context can be stale or forged; permissions must be checked at trusted boundaries.
20. **“Using per-call state always saves memory.”** Captured contexts or uncleaned maps can retain data for a long time.
21. **“If the outer call goes through a proxy, internal calls also go through it.”** With wrapper proxies, `this.inner()` usually bypasses.
22. **“Every AOP engine provides an invocation context map.”** Verify actual APIs or manage scope manually.
23. **“A record guarantees deep immutability.”** Components can reference mutable objects.
24. **“Correct correlation ID means accurate metrics.”** You must also choose the right start/end points, retry boundary, and completion event.

## 30. Hands-On Exercises

1. Run `InvocationStateDemo.java` and match every line of stdout.
2. Explain why `shared.after inner` appears **twice** even though the outer call has finished.
3. Change `self.execute("inner")` to `this.execute("inner")` and explain why nested proxy advice disappears; does this conclusion apply to every bytecode weaving engine?
4. Add a call `good.execute("single")`. Predict the local logs and outcome.
5. Add recursion `level3 → level2 → level1`. Compare shared field vs. local state.
6. Change `SharedFieldHandler.currentId` to `volatile String`. Why does the logic bug remain unchanged?
7. Switch to `AtomicReference<String>`. Re-test reentrancy and explain why it is still wrong.
8. Write an around advice timing `System.nanoTime` via a local variable in `try/finally`; measure both success and throw paths.
9. Simulate separate `before` and `after` using `ThreadLocal<Deque<State>>`. Add tests for nesting + exception + cleanup.
10. Use a single-thread executor to run two sequential requests; deliberately leave `ThreadLocal` from the first request, observe the second, then fix with restore/remove.
11. Create two worker threads sharing the same aspect. Control interleaving with a latch to prove shared `currentId` fails while local `id` succeeds.
12. Create a `LongAdder` totaling advice invocations in a shared component; compare with a local attempt counter.
13. Design an invocation context holding operation, trace ID, and timestamp, without holding passwords/tokens.
14. A method returns `CompletableFuture<String>`. Compare a timer measuring until future return vs. until completion.
15. Add a callback error path and define how to prevent metric sink exceptions from masking business exceptions.
16. Design a retry around advice with a local attempt count, retry limit, deadline, and idempotency key.
17. Given target X with a per-target aspect, let two threads call X concurrently; which state must still be per-invocation?
18. Add a static field `lastId` to a per-invocation aspect and explain why it breaks isolation.
19. Build an `InvocationId → State` map for before/after correlation. Specify cleanup for return, throw, timeout, cancellation, and memory bounds.
20. Sketch the flow of request R traversing an executor and callback. Distinguish per-request context from per-method-invocation state.
21. Write tests distinguishing calls not matching the pointcut, calls bypassing the proxy, and advice that ran while logging was disabled.
22. Propose a safe auditing design when result data contains sensitive info across concurrent invocations.
23. Compare a local `long start` variable against a shared `Map<Thread, Long>` for a synchronous around advice; why is the local variable simpler and more accurate?
24. Replace a shared mutable `lastThrowable` field by passing the current invocation's Throwable directly into the failure recorder; observe the impact on reentrancy.
25. Design a three-tier test: **correct instance/lifecycle**, **correct state correlation**, **correct caller outcome**.

**Self-check:** Why can a singleton aspect still use local variables? Can a single thread still go wrong? Why does `ThreadLocal` not automatically become per-invocation under recursion? With separate before/after, what mechanism is needed to link state properly? Why does `CompletableFuture` change the meaning of the end milestone? If a per-target aspect has multiple threads calling the same target, is per-call state already isolated?

## Conclusion

**Storing state per invocation instead of in shared fields is a cornerstone principle for making aspects work accurately under concurrency, recursion, and reentrancy.** With synchronous around advice, **local variables plus `try/finally`** are usually the simplest and most reliable solution for timers, temporary correlation IDs, and retry attempts. When before/after are split or execution crosses async/task boundaries, you must use **invocation contexts, scope stacks, or explicit-contract propagation**, along with complete restore/cleanup mechanisms.

Not all state belongs to an invocation: aggregate metrics, immutable config, or metadata caches can be shared when thread-safe; target- or request-bound state needs its corresponding lifecycle. Good design **explicitly identifies each piece of data's owner, lifetime, relationship to nested invocations, concurrency exposure, and cleanup path**, then verifies them across execution paths including success, exceptions, and async handoffs. This lets AOP deliver cross-cutting benefits while keeping independent operations free from data contamination.
