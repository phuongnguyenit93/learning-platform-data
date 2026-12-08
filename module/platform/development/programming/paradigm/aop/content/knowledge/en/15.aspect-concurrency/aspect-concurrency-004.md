# Thread-Local State and Its Limits with Thread Pools in Aspect/AOP

In **Aspect-Oriented Programming (AOP)**, an **aspect** often needs data to execute advice: an invocation's correlation ID, a start timestamp for measuring duration, tracing metadata, a reentrancy guard flag, or whether a scope has been opened. When multiple calls run concurrently, the key question is: **which state belongs to a single invocation, which belongs to a thread, and which is shared?**

A common choice for holding thread-bound information on the JVM is **`ThreadLocal<T>`**. Each thread accessing the same `ThreadLocal` object gets **its own value for that thread**. As a result, advice can read data set by an outer step on the **same thread** without adding parameters to every method. However, `ThreadLocal` is **not an automatic request scope**, not a per-invocation object, and does not propagate context automatically across executors, futures, or arbitrary asynchronous work.

This becomes even more critical when using **thread pools**: workers are typically long-lived and **reused across many distinct tasks**. If advice or an interceptor places data into `ThreadLocal` without clearing it afterward, a later task can read the prior task's data. This is both a correctness bug and a risk of retaining references in memory and leaking data between requests.

**Guiding principle:** choose state lifecycle according to **the unit of work needing protection**, rather than conflating **thread**, **advice invocation**, **dynamic control flow**, **logical request**, or **transaction**. When `ThreadLocal` must be used, identify the scope owner, support nested calls, **restore/remove in `finally`**, and define explicit async/thread-pool boundaries.

This lesson covers **general basic and advanced Aspect/AOP**. Instantiation and weaving mechanisms differ across technologies. The example uses Java 17 and JDK dynamic proxies to illustrate one proxy-based AOP implementation; it does not represent every join point kind or a specific bytecode weaver.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the differences between **shared aspect-instance state**, **local state of one advice invocation**, and **per-thread state**.
2. Understand that `ThreadLocal` stores data by **thread identity**, not by HTTP request or business task.
3. Distinguish **per-thread**, **per-control-flow**, **per-target/per-this**, and **per-invocation** when an AOP model supports those policies.
4. Describe what happens when worker threads in a pool are reused, especially when `set()` lacks `remove()`.
5. Design scopes following **save previous value → set new value → execute → restore** on both return and throw paths.
6. Understand the limits of `InheritableThreadLocal`, executors, callbacks, `CompletableFuture`, parallel processing, and async models.
7. Decide when to pass an immutable **context snapshot** or correlation ID across task boundaries instead of sharing a whole mutable object.
8. Identify race conditions caused by singleton aspect fields, memory retention through thread pools, and security risks of leftover data.
9. Run a Java 17 example featuring a JDK proxy, nested scopes, business errors, reused workers, and explicit propagation.
10. Design tests for per-thread state, nested scopes, cleanup timing, and join-point coverage.

## 2. Separate three kinds of state before picking a tool

### 2.1. Local variables per advice invocation

A timing around advice can declare a local variable:

```text
around invocation:
    start = monotonicClock()
    try:
        return proceed()
    finally:
        record(monotonicClock() - start)
```

This is **pseudocode**, not a complete Java API. The `start` variable belongs to **one advice execution**; two concurrent calls do not share the local variable of the same stack frame.

If you only need a single call's duration, **local variables** are usually simpler than `ThreadLocal`: there is no attaching/detaching context on workers and no risk of accidentally passing data to other calls.

### 2.2. Fields on an aspect instance

If a shared aspect has:

```java
final class UnsafeAspect {
    String currentRequestId;

    void before(String id) {
        currentRequestId = id;
    }
}
```

This is an **illustrative class**, without `main` or an automatic AOP API. If one instance is used by two threads, A sets `currentRequestId="A"`, B sets `"B"`, and then A reads the field, A may observe `"B"`. This is a race condition and a context-mixing hazard.

A shared aspect still fits **truly shared state**, such as a thread-safe counter with a clear policy; it is not suitable for holding a single "current request" across all threads.

### 2.3. Per-thread state

With:

```java
private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();
```

Thread A can `set("A")` and thread B can `set("B")`; each thread reads back its own value. On the **same thread**, multiple consecutive methods or advice executions can read that shared context.

**Limitation:** if thread A finishes request A without calling `remove()` and then handles request C, C can read A's value. Not mixing with **thread B** does not prevent mixing between **two sequential tasks on thread A**.

### 2.4. Comparing scopes

| Storage location | Unit data is bound to | Pros | Limits |
| --- | --- | --- | --- |
| Advice local variable | One advice invocation | Natural isolation, cleans up with call stack | Not automatically shared across multiple join points |
| Explicit parameter/context | Call or logical operation | Clear ownership and API visibility | Must pass data through intermediate layers |
| Singleton aspect field | One long-lived instance | Fits synchronized aggregate state | Race risk and unintended request retention |
| `ThreadLocal` | One thread | Convenient for synchronous call stacks on one thread | Thread pool reuse; async thread hops do not see it automatically |
| Per-target/per-this aspect | Corresponding object if model supports | Per-object state | Not equivalent to per-request |
| Per-control-flow aspect | A selected dynamic flow if model supports | Can hold state per root entry | Does not propagate by default across async/other threads |
| Per-task/request context | A defined business unit | Fits async when propagation is wired | Must design capture, restore, ownership, expiry |

**No single option wins for all state.** Start with local variables or explicit context; promote state to a longer-lived mechanism only when different interception points genuinely need shared access.

## 3. How `ThreadLocal` works in Java

A `ThreadLocal<T>` acts as a **key** so each thread has its own attached value. Basic operations:

- `get()`: reads the value associated with the **current thread**. With `new ThreadLocal<>()`, if unassigned it typically returns `null`.
- `set(value)`: sets the value for the current thread.
- `remove()`: clears the current thread's mapping; a subsequent `get()` may invoke `initialValue()`/supplier if present.
- `ThreadLocal.withInitial(supplier)`: creates an initial value when a thread calls `get()` without a mapping, per the Java contract.

Do not treat `get()` as a lookup by request ID. If two requests run on the same thread at different times, they can access the **same `ThreadLocal` entry** if code does not replace/remove it properly.

### 3.1. `withInitial` does not make values per-request

Example:

```java
ThreadLocal<StringBuilder> scratch =
        ThreadLocal.withInitial(StringBuilder::new);
```

Each thread creates a `StringBuilder` the first time and then **reuses the same builder across many tasks** unless `remove()` or reset is called. If the buffer holds large data from a prior request, its contents/memory can persist longer than wanted.

Do not infer that `withInitial`'s supplier runs anew at the start of every logical request. It operates according to the **thread's** mapping state.

### 3.2. Weak keys do not guarantee values are freed

Internal JVM entry storage may hold a weak reference to the `ThreadLocal` key, yet the entry's value can remain **strongly referenced** until cleared by map/thread activity. Creating unbounded short-lived `ThreadLocal` instances on long-lived workers therefore risks unintended object retention.

Do not rely on keys disappearing or call `System.gc()` in place of `remove()`. Cleanup behavior depends on implementation and future thread activity; **intentional cleanup at work boundaries** is far more reliable.

### 3.3. Do not equate `set(null)` with `remove()`

`set(null)` can leave behind an entry whose value is `null`; `remove()` deletes the thread's binding. With `withInitial`, `get()` behavior after these two calls can also differ: after `remove()`, the supplier can run again; after `set(null)`, `get()` may return `null` without calling the supplier.

When you want to clean up context, call `remove()` per contract. When you must distinguish "no binding" from "a valid `null` value", design an explicit state representation or scope abstraction.

## 4. Why do thread pools make these bugs harder to detect?

A thread pool typically has a bounded set of reused workers:

```text
Time 1: Worker-1 handles Request-A
            CONTEXT.set(A)
            returns without remove()

Time 2: Worker-1 handles Request-B
            CONTEXT.get()  -> A (stale!)

Time 3: Worker-2 handles Request-C
            CONTEXT.get()  -> null or own value
```

Request B can observe A's data, while Request C sees no error. Depending on which thread the scheduler assigns a task to, the bug may be **intermittent**, appearing randomly under load.

A worker thread can live for the lifetime of the application, so stale data in `ThreadLocal` can stay reachable until cleared or the worker exits. If the value holds a request context, user data, credentials, payload, target, or resource, it can cause **context leaks and memory retention**.

### 4.1. One pool, two categories of risk

**Correctness risk:** a later task reads stale state and applies the wrong correlation ID, identity, or authorization data.

**Lifetime risk:** a live thread retains objects from an already-completed request, preventing GC reclamation as expected; it may keep a large object graph alive.

The exact same missing-teardown bug can cause both. A heap that does not grow forever does not mean there is no hazard: even a single reused wrong identity can create a security breach.

### 4.2. Do not fix it by "just using more threads"

Increasing pool size does not clear contexts. It only changes error distribution and may increase the number of retained entries. Swapping executors, restarting frequently, or calling `System.gc()` does not replace a scope contract either.

The root fix is **not keeping request state past the end-of-work boundary** and never equating a worker with a request.

## 5. Safe scopes: save previous, set, restore

If multiple advice blocks or methods on the **same synchronous call stack** need context, model a scope:

```text
previous = CONTEXT.get()
CONTEXT.set(current)
try:
    execute body
finally:
    if no previous:
        CONTEXT.remove()
    else:
        CONTEXT.set(previous)
```

This is pseudocode. It has two strengths:

1. Cleans up state on both **return and throw** paths.
2. Allows **nested scopes** to restore the outer state instead of always wiping everything.

### 5.1. Why unconditional `remove()` is insufficient for nested scopes

Example:

```text
Outer starts: context = A
  Inner starts: context = B
  Inner finishes: remove()
Outer continues: context = missing (A lost)
```

If inner **restores A** when it finishes, outer still has the right data. Cleanup should mean **restoring the prior state** according to ownership, not just "delete all context when I finish."

If code allows only one top-level scope and never nests, `remove()` in `finally` is usually sufficient; never carry that assumption over to complex control flows.

### 5.2. Token scopes and `AutoCloseable`

In Java, you can build a scope class that takes the new context, records the previous context, and implements `AutoCloseable.close()` to restore it. Using `try-with-resources` makes exit paths clear.

However, **never call `close()` from a different thread** than the one that opened it if the scope uses `ThreadLocal`: doing so modifies the `ThreadLocal` of the **closing thread**, not the thread that set it earlier. A robust design can verify owner thread and LIFO order when nested scopes are permitted.

### 5.3. What if scope initialization fails?

If authorization checks, context allocation, or resource acquisition throws **before the scope is active**, know what was already allocated and whether rollback is needed. Do not `pop()` a stack if `push()` did not succeed; do not `remove()` a parent's context because a child scope failed to open.

Do not use a vague `finally` block unaware of exact ownership to clean up resources created by another component.

## 6. Per-thread vs. per-control-flow and per-invocation

Some AOP models provide instance policies based on **dynamic control flow**, such as terms like `cflow`/`percflow` in AOP languages supporting them. These are **not** Java keywords or universal APIs across all mechanisms.

Distinguish:

- **`cflow(P)`** can *filter join points* occurring within the call flow of point P.
- **`percflow(P)`** in supporting models can define **one aspect instance per activation** of flow P.
- **`ThreadLocal`** merely provides **per-thread storage for the running thread**; it does not automatically create a per-flow instance when P is entered or delete it when P exits.
- **Per-invocation** can use local variables inside advice; `ThreadLocal` is unnecessary if only one advice execution uses the state.

One thread can execute multiple flows **sequentially** or have **nested** flows. Hence a `ThreadLocal<Aspect>` holding a single value without restoration can break per-flow semantics when an inner flow ends.

### 6.1. Call stacks do not cross async boundaries automatically

```text
Thread-A: request.handle()
             |
             +--> executor.submit(task)
             |
             +--> return

Thread-B:                 task.run()
```

The task running on B has a **different call stack**. There is no universal rule that synchronous `cflow` on A automatically extends to B, and a `ThreadLocal` on A is not automatically present on B.

If an AOP technology supports context propagation or async-aware flows, check its actual semantics. Do not generalize a `ThreadLocal` example into the behavior of every weaver.

### 6.2. Is the target a logical request or a thread?

A logical request can span multiple tasks; a single thread can execute multiple logical requests. If state must belong to the request rather than the thread, consider an **explicit context object** or an async-designed context carrier with a well-defined cleanup boundary.

`ThreadLocal` is merely **a way to store data across synchronous execution on a thread**, not an automatic answer for cross-task lifecycles.

## 7. `InheritableThreadLocal` and its limits with thread pools

Java provides `InheritableThreadLocal<T>`, allowing a newly created thread to inherit values from its parent at thread creation time under its contract. This **does not mean** automatic context transfer to every task submitted to a thread pool.

Why?

1. Pool workers may already have been created **before** the request had context.
2. A worker might be created during request A and later reused for B; the value inherited at thread creation does not automatically update on each `submit`.
3. If the inherited value is a mutable object, threads may share a reference to the same object by default or per the implementation's `childValue` rules.
4. Sensitive data from a parent may linger on child threads longer than intended.

Therefore `InheritableThreadLocal` is not a general solution for passing request context to executors. With long-lived thread pools, you must **wrap work with context capture/restore at submit/run time**, or pass data explicitly via parameters.

### 7.1. When to capture context?

There are at least two moments:

- **Submit time:** the caller creates the task while holding the correlation ID; the ID can be snapshotted here.
- **Execution time:** the worker picks up the task later, possibly after running other work; reading the worker's `ThreadLocal` says nothing about which caller submitted it.

A proper propagation wrapper captures **needed metadata from the caller at submit time**, then opens a scope **on the worker when the task runs**, and restores prior state when the task finishes.

If a task is submitted after the request scope has already closed, capturing then may yield different data; do not silently guess the "most recent" request.

### 7.2. Avoid capturing the entire request object

Not everything in context should be propagated:

- Passing an **immutable correlation ID** may suffice for tracing.
- Passing identity/authorization objects must rely on trust contracts and validity periods.
- Passing connections, locks, mutable transactions, or request-scoped resources to a delayed task can cause use-after-close bugs.
- Passing a `ThreadLocal` value referencing the same mutable object to multiple workers can create race conditions; sitting inside each worker's `ThreadLocal` **does not deep-copy the object**.

Propagation design must specify **which fields are copied**, who owns them, and when they are cleared.

## 8. Proxy-based AOP: where is state placed?

A JDK dynamic proxy can intercept method calls **through the proxy interface**. Suppose the handler creates a scope:

```text
caller -> proxy handler
           |
           +--> open ThreadLocal scope
           +--> invoke target
           +--> close scope in finally
           |
        result / error
```

Methods running synchronously on the same thread inside the target can read `ThreadLocal`. However:

- A caller holding the **raw target** and calling it directly bypasses both proxy and scope.
- **Self-invocation** `this.otherMethod()` inside the target may not route back through the proxy; if the scope was opened at an outer entry, the inner method can still read context, yet **advice specific to the inner method** may not run.
- JDK proxies do not intercept field access, constructors, private methods, or arbitrary join points.
- The handler must distinguish methods belonging to the pointcut and avoid accidentally scoping `Object` methods or unintended overloads.
- If an outer interceptor short-circuits before the required handler/guard runs, the scope may not open.
- If an around advice proceeds multiple times for retries, define whether the scope opens **per attempt** or once for the whole logical request.

### 8.1. Ordering of context and retry

```text
ContextScope(Retry(Target))
```

This can open one context for the logical request and keep it across multiple attempts.

```text
Retry(ContextScope(Target))
```

This can open a new context for each attempt if the tail of the chain re-runs. Each layout has different implications for tracing spans, timing, identity snapshots, and cleanup.

Do not assume ordering in an AOP framework; check the precedence rules of the mechanism in use and the **actual calls to `proceed`**.

### 8.2. Is cleanup guaranteed when the target throws?

If the handler uses:

```text
scope = open()
try:
    return invokeTarget()
finally:
    scope.close()
```

then the scope closes on normal return and throw paths. However, if `open()` partially acquires resources and fails before entering `try`, you need a cleanup strategy for partial allocation. If `close()` itself throws, it can **mask the original business error**; the contract must specify how to handle it.

## 9. Standalone Java 17 example: proxy, nested scopes, thread pool, and propagation

The following program illustrates four scenarios using **plain JDK**:

1. Proxy opens a scope using an invocation's ID and restores the previous context even when the target throws an exception.
2. Nested scope `outer` wraps a proxy call `inner`: when the inner call ends, outer's state is restored.
3. A `newSingleThreadExecutor()` runs two tasks sequentially on the **same worker**: the first task intentionally leaves `ThreadLocal` behind, and the second sees the stale value.
4. Caller holds context `parent` and submits a task: the worker **does not automatically receive** that context; an explicit wrapper passes the correlation ID to the worker and cleans up when the task completes.

The example models correlation data as strings only, without propagating security identities or transactions. It is not an automatic bytecode-weaving AOP framework.

Save the complete code as `ThreadStateAopDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ThreadStateAopDemo {
    private static final ThreadLocal<String> CONTEXT =
            new ThreadLocal<>();

    static String current() {
        String id = CONTEXT.get();
        return id == null ? "none" : id;
    }

    static final class Scope implements AutoCloseable {
        private final String previous;
        private final Thread owner;
        private boolean closed;

        Scope(String id) {
            previous = CONTEXT.get();
            owner = Thread.currentThread();
            CONTEXT.set(id);
        }

        @Override
        public void close() {
            if (Thread.currentThread() != owner) {
                throw new IllegalStateException("wrong owner thread");
            }
            if (closed) {
                return;
            }
            closed = true;
            if (previous == null) {
                CONTEXT.remove();
            } else {
                CONTEXT.set(previous);
            }
        }
    }

    interface WorkPort {
        String handle(String id);
    }

    static final class WorkService implements WorkPort {
        @Override
        public String handle(String id) {
            System.out.println("TARGET " + id + " context=" + current());
            if ("bad".equals(id)) {
                throw new IllegalArgumentException("bad input");
            }
            return "OK:" + id;
        }
    }

    static Object callTarget(Method method, Object target, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapped) {
            throw wrapped.getCause();
        }
    }

    static WorkPort wrap(WorkPort target) {
        return (WorkPort) Proxy.newProxyInstance(
                WorkPort.class.getClassLoader(),
                new Class<?>[] { WorkPort.class },
                (proxy, method, args) -> {
                    if (!method.getName().equals("handle")
                            || method.getParameterCount() != 1
                            || method.getParameterTypes()[0] != String.class) {
                        return callTarget(method, target, args);
                    }

                    String id = (String) args[0];
                    try (Scope scope = new Scope(id)) {
                        System.out.println("ENTER " + id
                                + " context=" + current());
                        try {
                            Object result = callTarget(method, target, args);
                            System.out.println("RETURN " + id
                                    + " context=" + current());
                            return result;
                        } catch (Throwable error) {
                            System.out.println("THROW " + id + " "
                                    + error.getClass().getSimpleName());
                            throw error;
                        }
                    }
                });
    }

    public static void main(String[] args) throws Exception {
        WorkPort proxy = wrap(new WorkService());

        try (Scope outer = new Scope("outer")) {
            System.out.println("OUTER before " + current());
            System.out.println("OUTER result " + proxy.handle("inner"));
            System.out.println("OUTER after " + current());
        }
        System.out.println("MAIN after outer=" + current());

        try {
            proxy.handle("bad");
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER " + error.getMessage());
        }
        System.out.println("MAIN after error=" + current());

        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            pool.submit(() -> {
                CONTEXT.set("stale");
                System.out.println("UNSAFE set " + current());
                // Intentionally omit remove() to reproduce the bug.
            }).get();

            pool.submit(() -> {
                System.out.println("REUSED saw " + current());
                CONTEXT.remove();
            }).get();

            try (Scope parent = new Scope("parent")) {
                System.out.println("PARENT " + current());

                pool.submit(() ->
                        System.out.println("ASYNC default " + current())
                ).get();

                String captured = current();
                pool.submit(() -> {
                    try (Scope transfer = new Scope(captured)) {
                        System.out.println("ASYNC explicit " + current());
                    }
                    System.out.println("ASYNC cleaned " + current());
                }).get();

                System.out.println("PARENT after tasks " + current());
            }
        } finally {
            pool.shutdown();
        }

        System.out.println("MAIN final " + current());
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac -encoding UTF-8 ThreadStateAopDemo.java
java ThreadStateAopDemo
```

**Exact expected stdout** when running this program:

```text
OUTER before outer
ENTER inner context=inner
TARGET inner context=inner
RETURN inner context=inner
OUTER result OK:inner
OUTER after outer
MAIN after outer=none
ENTER bad context=bad
TARGET bad context=bad
THROW bad IllegalArgumentException
CALLER bad input
MAIN after error=none
UNSAFE set stale
REUSED saw stale
PARENT parent
ASYNC default none
ASYNC explicit parent
ASYNC cleaned none
PARENT after tasks parent
MAIN final none
```

### 9.1. Why is `OUTER after outer` right?

`main` opens `Scope("outer")`, then calls `proxy.handle("inner")`. The proxy reads `previous="outer"`, sets `"inner"`, calls the target, and closes the scope. `Scope.close()` **restores `"outer"`** instead of clearing the main thread's entire state.

If the handler had simply called `CONTEXT.remove()` when `inner` ended, the `OUTER after` line would be wrong: the parent scope is still running, yet its data was wiped.

### 9.2. Why does the `bad` error not leave context behind?

`WorkService.handle("bad")` throws `IllegalArgumentException`. `callTarget` unwraps `InvocationTargetException` to preserve the original error; the handler logs `THROW` and rethrows. Even though an error occurs, `try-with-resources` still calls `Scope.close()` for the opened scope.

Because the main thread had no context before `bad`, `close` invokes `remove()`, giving `MAIN after error=none`.

### 9.3. Why does `REUSED saw stale` appear?

`Executors.newSingleThreadExecutor()` executes tasks sequentially on one worker (unless a worker must be replaced after an unhandled failure). In the example, tasks complete normally, and `Future.get()` ensures `main` waits for each task before submitting/checking the next.

The first task sets `"stale"` and intentionally **does not clean up**. The next task runs on that same worker and sees the old value. It calls `remove()` so subsequent tasks start clean.

The "UNSAFE" block is **intentionally buggy for learning**, not a pattern to use in production systems.

### 9.4. Why `ASYNC default none`?

The main thread holds `"parent"`, yet the worker thread does not automatically inherit a plain `ThreadLocal`. The async task reads the **worker's own** `ThreadLocal`. Since the worker was cleaned in the preceding task, it sees `none`.

### 9.5. Why does explicit propagation avoid mixing context?

The main thread captures the **correlation ID string** `"parent"`, then submits a task using `new Scope(captured)` **on the worker**. The worker sees `parent` inside the scope; when the task finishes, the scope restores the worker's previous value (`null` here), giving `ASYNC cleaned none`.

The main thread stays in the `parent` scope, so `PARENT after tasks parent`; after `parent` closes, `MAIN final none`.

**Important:** the wrapper does not transfer the entire `ThreadLocalMap` directly and does not share a mutable request object. It transfers **a single, deliberately chosen value**.

### 9.6. Why does `Scope` track `owner`?

A `ThreadLocal`-based `Scope` must only be closed on the thread that opened it. Closing it on another thread restores data in the **closing thread's** `ThreadLocal`, not the owner's. Checking `Thread.currentThread() != owner` catches misuse in the example.

The example still lacks a token stack checking LIFO ordering across multiple scopes; `try-with-resources` must be structured properly. A production abstraction may need protection against out-of-order closing, duplicate open/close, task cancellation, and systematic cleanup error logging.

### 9.7. Limitations of the program

- JDK dynamic proxy only intercepts calls going through the **`WorkPort` interface**; it does not weave `WorkService` bytecode.
- The handler filters for `handle(String)`; direct calls to the underlying target bypass the handler.
- `Scope` is a manual model without an AOP engine selecting pointcuts by annotations, field access, or constructors.
- Tasks run sequentially one after another; the example does not demonstrate a shared mutable context accessed concurrently by two threads.
- Correlation ID is a simulated string, not an authorization capability or identity proof.
- `ThreadLocal` uses `null` to represent "no scope" in this learning version; if `null` has valid business meaning, an explicit type/marker is needed.
- `pool.shutdown()` after all `get()` calls completes executor teardown; real apps manage executor lifecycles separately.
- Do not conclude that every `ThreadLocal` leaks: leaks happen when **ownership/lifetime/teardown are wrong**, not merely because the API exists.

## 10. With multiple executors, callbacks, and parallel processing

Not every task runs on the thread that originally received the request:

- `ExecutorService.submit`: tasks can run on another worker, even if called from inside a method holding context.
- `CompletableFuture.supplyAsync`: work may be scheduled on a specified executor or the common pool, depending on overload.
- Callbacks have no universal thread affinity across APIs; never assume the producer thread always runs the consumer.
- `parallelStream` splits work across multiple workers; the calling thread's `ThreadLocal` is not explicit state for the whole collection.
- Event loops/reactive-style processing interleave many logical requests on few threads; storing requests in `ThreadLocal` without binding callbacks easily corrupts context.
- Timers, schedulers, or message listeners may run on their own managed threads.

Whenever control flow **can switch threads**, define capture/restore explicitly; if you do not know which thread runs a task, never use `ThreadLocal.get()` as the source of truth for the logical request.

### 10.1. `CompletableFuture` and completion timing

A method returning `CompletableFuture<Result>` can return **before** the work finishes. If an around advice opens `ThreadLocal` on that method and closes the scope upon return, the worker completing the future later no longer runs inside the method's synchronous call stack.

If advice aims to record **task completion duration**, it must observe the completion stage or equivalent contract, not just time until the method returns the future handle.

### 10.2. Should ThreadLocal be propagated to every task?

Not necessarily. Propagating too much context can:

- Keep requests/sessions/credentials alive beyond their lifetime;
- Expose sensitive data to workers that do not need it;
- Extend the life of closed resources;
- Cause races if values are shared mutable objects;
- Make behavior hard to reproduce when a task runs much later;
- Complicate cleanup if a worker is canceled mid-flight.

Capture only **needed fields**, prefer immutable values, and specify expiry and ownership. When full transaction context or authorization is required, use an explicit protocol/contract rather than copying blindly.

## 11. ThreadLocal and memory safety

A long-lived worker can hold a `ThreadLocal` value across many runs. If that value references:

```text
Thread pool worker (long-lived)
     |
     v
ThreadLocal value
     |
     v
RequestContext
     |
     +--> Large payload
     +--> Session data
     +--> Target object
     +--> Resource handle
```

then related objects stay reachable longer than needed. This can cause **unintended retention**, even if the heap does not grow monotonically: a single field holding the latest request might retain one large graph, while an unbounded map might retain thousands.

To investigate:

1. Run a sequential workload of many tasks on the same pool.
2. Verify that after each task, **task-local context no longer exists**.
3. Inspect live object counts and paths to GC roots using heap analysis tools when needed.
4. Locate `ThreadLocalMap`, callbacks, registries, or caches holding references.
5. Fix at **scope setup** or object capture sites, rather than just calling `System.gc()`.

A reference cycle is not by itself a memory leak under tracing GC if unreachable from roots. The problem is a strong reference path from a long-lived worker to expired data.

### 11.1. Does `ThreadLocal.remove()` solve every resource?

No. It removes the value binding in the current thread's `ThreadLocal`. If the value holds an open socket/file/transaction, removing the mapping **does not automatically close the resource**.

The contract must state who performs `close()`, `rollback()`, `unlock()`, or unregistration when needed. Cleanup order also matters: resources must be closed by the proper owner and no longer used by async tasks.

### 11.2. Overly broad scopes

If code opens a scope around the entire worker loop:

```text
openScope(requestA)
while (workerAlive):
    processNextTask()
closeScope()
```

the scope boundary is placed wrong. Subsequent tasks B and C will keep seeing A's data. For per-task data, open a separate scope **for each execution**, not for the worker's lifetime.

## 12. ThreadLocal does not automatically guarantee concurrency safety

Even though each thread has its own slot, **that slot can hold the exact same object** if the program passes the same reference to multiple threads.

Example:

```text
SharedMutableContext shared = ...
Thread A: TL.set(shared)
Thread B: TL.set(shared)
```

This is pseudocode. A and B call `TL.get()` on their own threads, yet both receive **the same `shared` object**. Writes to mutable fields on that object still require synchronization or a single-owner design.

`ThreadLocal` isolates the **per-thread mapping**, not **mutable contents** shared by reference across threads.

### 12.1. Singleton aspects and `ThreadLocal`

A shared aspect instance may hold a field:

```java
private final ThreadLocal<String> requestId =
        new ThreadLocal<>();
```

Threads have separate entries, yet you must clarify:

- The `ThreadLocal` field lives as long as the aspect instance, potentially very long;
- Every thread set must restore/remove per scope;
- A thread's context must not be handed mistakenly to an async worker;
- If the aspect allocates a new `ThreadLocal` **per invocation** without cleanup, garbage keys/values can accumulate on workers;
- If multiple aspects share a context, provide a shared ownership abstraction instead of letting each aspect remove state set by another.

One architectural option is an **outermost scope/interceptor** owning setup/teardown while inner advice only **reads** via a contractually defined API. Writing or mutating context should be restricted to authorized components.

### 12.2. Security data must never come from stale ThreadLocal

If `currentUser` or `authorized` is left over from a prior request, the next request may execute under the wrong identity/permissions. Never treat a flag in `ThreadLocal` as a trusted security decision if it can be set by untrusted paths or bypassed.

For mandatory policies, authentication/authorization must be enforced at trusted boundaries, use data with clear provenance and validity, and fail safely when context is missing or invalid.

## 13. Context propagation and ownership

A propagation wrapper can perform four steps:

```text
Caller at submit:
    captured = immutableSnapshot(allowedContextFields)

Worker at run:
    previous = context.current()
    context.install(captured)
    try:
        task.run()
    finally:
        context.restore(previous)
```

This is pseudocode, not a standard AOP API. Questions that must be answered:

- **When to capture?** at task creation or at submit time?
- **What is copied?** correlation ID, tenant, identity, or mutable objects?
- **What must not be copied?** large sessions, streams, locks, open transactions?
- **What is the expiry?** is a task running after the request ended still valid?
- **Who cleans up?** wrapper, scheduler, or task body?
- **Nested scopes?** restore previous or remove?
- **Multiple child tasks?** how do they share parent metadata while keeping per-task state independent?
- **Task canceled before running?** must snapshot callbacks/retention be canceled?
- **Task throws?** does the wrapper clean up in `finally`?
- **Worker already has context from an earlier task?** must restore prior context according to ownership.

### 13.1. Do not pass an entire mutable request object intact

If a `RequestContext` holds identity, transaction info, payload, and connections and is captured in a `Runnable`, it can sit in a queue until run or canceled. If the queue backs up, payloads stay retained. If tasks branch, mutable data can be accessed concurrently.

Pass only minimal context; enforce queue bounds/deadlines and release registrations/closures when tasks are no longer needed.

### 13.2. Task scope differs from thread scope

In a thread pool, one worker can run many tasks sequentially. A proper wrapper opens context for **each task run**, rather than setting it once when the worker is created.

A task can also have nested subtasks; if run directly on the same thread, nested scopes must restore properly; if run on another thread, separate context must be propagated per contract. Never treat these concepts as interchangeable.

## 14. Per-control-flow AOP and `cflow` must be interpreted separately

Some AOP models have pointcuts for **dynamic control flow** and per-flow aspect instantiation. That differs from simply storing a value in plain `ThreadLocal`.

```text
Root.handle(A)                 -> Flow F1
   |
   +-- child.method()          -> advice uses flow F1
   |
   +-- Root.handle(B)          -> may create nested F2
         |
         +-- child.method()    -> advice uses F2
   |
   +-- child.method()          -> back to F1
```

If a technology supports **per-control-flow instantiation**, its policy defines when F1/F2 instances exist and which instance owns the advice. A tool might use `ThreadLocal` internally, yet **that is not proof that every technology implements per-flow via `ThreadLocal`**.

### 14.1. Context propagation does not automatically extend dynamic control flow

A wrapper copying a trace ID from thread A to B only transfers selected data; it **does not** automatically make B's call stack part of the root method execution on A in the semantics of a traditional `cflow` pointcut.

To track a logical operation across async boundaries, use a supported propagation model rather than merely placing matching strings on two threads and calling it native `cflow`.

### 14.2. Per-thread vs. per-invocation scope with nested calls

If advice reads `ThreadLocal` in an outer scope and nested advice writes a different ID, it must restore the outer value. However, a per-invocation aspect can keep each ID in a **local variable** of the call and avoid `ThreadLocal` entirely. Pick per-thread storage only when multiple components **on the same thread** need shared access without conveniently passing parameters.

## 15. Common mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Treating `ThreadLocal` as request scope | Stale context on reused workers | Scope per task/request with explicit teardown |
| Forgetting `remove()` after `set()` | Data mixing and object retention | `finally`/try-with-resources |
| Inner scope always calls `remove()` | Outer context lost | Save and restore `previous` |
| Treating `set(null)` as `remove()` | Leaves entry / differs for `withInitial` | Use `remove` when clearing mapping |
| Using `InheritableThreadLocal` for pool propagation | Inherits at worker creation, not per submit | Snapshot + task-level scope |
| Assuming `ThreadLocal` protects mutable values | Two threads can share the same object | Immutable snapshots or clear synchronization |
| Storing identity in singleton aspect field | Races, permission leaks, retention | Reliable per-invocation context |
| Opening scope at worker creation instead of task run | Later tasks inherit stale context | Scope around each `Runnable/Callable` |
| Creating new `ThreadLocal` repeatedly and leaking | Stale entries/values retain memory | Reuse owned key with full cleanup |
| Replacing `ThreadLocal` with static global | Cross-thread contamination | Design by ownership, avoid arbitrary globals |
| Propagating full mutable request to async | Races, retaining payloads/resources | Minimal data, explicit TTL/ownership |
| Closing scope on another thread | Restores wrong thread's `ThreadLocal` | Track owner thread and close on that thread |
| Assuming proxies cover self-invocation | Expected advice never runs | Verify actual call paths/proxy/weaver |
| Testing only happy path | Context leaks on throw | Test return, throw, cancel/timeout |
| Watching only total heap size | Misses retention or identity leaks | Verify actual context and path to GC roots |
| Assuming same correlation ID means valid request | Stale/tampered data | Verify provenance, scope, and expiry |
| Using future return as task completion | Cleans up too early or mismeasures | Track the actual completion stage |

## 16. Suggested test matrix

| Scenario | What to prove |
| --- | --- |
| Call via proxy on main thread | Scope opens, target sees context, scope closes |
| Target returns normally | Result preserved, `ThreadLocal` restored |
| Target throws exception | Original error propagated, context does not leak |
| Nested scope | Inner temporarily overrides state; outer restored |
| Two sequential requests on one worker | Second request does not see old state |
| Multiple concurrent workers | Each thread has separate mapping; no illicit shared mutable values |
| Intentionally omitted cleanup | Regression test detects stale value |
| Worker task without propagation | Does not see caller context by default |
| Propagation explicitly enabled | Worker sees supplied snapshot, clean after task |
| Caller after submit | Original scope not altered by worker |
| `InheritableThreadLocal` with pool | Does not rely on per-submit inheritance |
| `withInitial` + `remove()` | Value reinitialized per contract |
| Async completion after return | Does not use expired context or closed resources |
| Canceled/timed-out task | Snapshot/callback and cleanup match real lifecycle |
| Direct target call | Does not receive proxy advice automatically |
| Self-invocation | Know which points bypass interception |
| Multiple same-named overloads | Signature filter picks accurately |
| Mandatory authorization data | Rejects missing/stale context |
| Swapping retry/context-scope order | Correct per-attempt vs. per-request scope |
| Heap after workload | Long-lived workers do not retain request graphs unexpectedly |

### 16.1. Tests should check values, not depend on GC timing

A clear test using `newSingleThreadExecutor()` can set a value in the first task and read it in the second. Use `Future.get()` to enforce order rather than `Thread.sleep()`.

For memory leaks, behavioral tests can verify `ThreadLocal` is cleared and registries/callbacks are unregistered; heap dumps/paths to GC roots help analyze retention, yet **never** rely solely on calling `System.gc()` and waiting a fixed time for objects to vanish.

### 16.2. Testing values before and after nested scopes

A minimal test suite:

```text
Set A
  scope B:
    assert current == B
  close B
  assert current == A
close A
assert current == none
```

This is pseudocode. Add a throw path: if scope B throws an error, state A is still restored, the original error reaches the caller, and no context B remains on the worker.

## 17. Resources, security, and operations

### 17.1. Do not store sensitive objects when only a correlation ID is needed

A tracing aspect may need only a normalized correlation ID. Storing login tokens, `HttpRequest`, credentials, payloads, or connections in `ThreadLocal` expands the retention graph and increases heap-dump/log exposure risks.

Observability metadata should be allowlisted, length-bounded, given TTL/ownership per logical task, and handled under privacy rules. Correlation IDs are not authorization proofs.

### 17.2. Readiness and cleanup failures

If a mandatory scope mechanism cannot operate, decide whether execution may proceed to the target. Especially for security guards, never silently skip when the AOP system or proxy is misconfigured.

If cleanup fails, classify: observer errors may be isolated so they do not mask target exceptions, whereas failures releasing transactions/locks can leave uncertain state. No single `catch(Throwable)` fits every situation.

### 17.3. Measure state in the right units

Do not use "current thread count" as active request count. One worker can run many tasks sequentially; one task can fan out across many threads. Useful metrics include **scopes opened/closed**, tasks missing mandatory context, stale contexts detected, rejected propagations, and still-open resources.

Do not dump all `ThreadLocal` values for debugging: they may contain sensitive data and oversized records.

## 18. Applied exercises with answers

### Exercise 1 — Two tasks, one worker

Task A sets `CURRENT.set("A")` and exits. Task B is assigned by the pool to that exact worker and calls `CURRENT.get()`. Is it guaranteed to see `null`?

**Answer:** No. If A does not remove/restore, B can see `"A"`. Thread pools reuse threads, whereas `ThreadLocal` binds to the thread rather than each task.

### Exercise 2 — Nested scope

Outer sets context `A`. Inner sets `B` and closes. If inner only calls `remove()`, what is wrong?

**Answer:** Outer's state `A` is lost. You must save `previous` before setting `B` and restore `A` when inner finishes; call `remove()` only when there truly was no prior scope.

### Exercise 3 — Async worker

Main thread holds correlation ID `Q-7` and submits a task to `ExecutorService`. Does a regular `ThreadLocal` appear in the worker automatically?

**Answer:** No. You must pass a snapshot of needed data, open a scope on the worker, and clean up/restore when the task ends.

### Exercise 4 — InheritableThreadLocal

A thread pool worker was created before a request arrived. Request A later calls `set("A")` on an `InheritableThreadLocal` on the calling thread and submits a task. Is the worker guaranteed to see A?

**Answer:** No. Value inheritance happens at **thread creation**, not dynamically on each task submit. Pool reuse invalidates that assumption.

### Exercise 5 — Shared object

Threads A and B both call `TL.set(sharedMutableContext)`. Each thread has its own mapping. Must you still protect against races when modifying fields on `sharedMutableContext`?

**Answer:** Yes. Separate mappings do not copy the object. Both still hold the same reference and can overwrite or misread each other.

### Exercise 6 — Business error

Around advice opens a scope and the target throws an error. If cleanup happens only on the after-returning branch, what happens?

**Answer:** The throw path skips after-returning, leaving context on the worker. Use `finally`/equivalent teardown and rethrow the original error.

### Exercise 7 — Permission data

A `ThreadLocal` still holds `authorized=true` from a previous task. Can it be treated as the current task's permission?

**Answer:** No. This is stale data without valid authentication provenance for the current task. Protect effects with trusted guards, distinguish missing/invalid state, and clean up per scope.

### Exercise 8 — Per-flow or per-thread?

One thread handles two separate root calls. If you want a separate aspect instance per root, is setting a `ThreadLocal<Aspect>` once when the worker starts sufficient?

**Answer:** No. Instances must be created/activated/restored per **root activation**, not for the worker's entire lifetime. If the technology supports per-control-flow, use that contract; otherwise manage explicit context scopes.

### Exercise 9 — Using `set(null)`

A `ThreadLocal` is created with `withInitial`. After `set(null)`, does calling `get()` behave identically to calling `remove()` and then `get()`?

**Answer:** Not necessarily. `set(null)` stores a null value; `remove()` clears the mapping so the next `get()` can invoke the supplier to create a fresh value.

### Exercise 10 — Proxy bypass

A JDK proxy aspect opens a `ThreadLocal` when `WorkPort.handle` is called, yet a caller invokes `new WorkService().handle()` directly. Does the proxy scope run?

**Answer:** No. Direct calls to the target bypass the proxy handler. Verify how references are handed out and which join points the mechanism supports; do not treat `ThreadLocal` as proof that every call was intercepted.

### Exercise 11 — Async block returning a future

An advice opens a scope, calls a method returning `CompletableFuture`, and closes the scope in after-returning. Does future work running later on a worker stay inside that scope?

**Answer:** Not by default. The method returned the future, yet the work may not have finished; proper context propagation and completion/worker lifecycle management are needed.

## 19. Takeaways

- **Per-thread state does not mean per-request, per-flow, or per-invocation state.** A thread can serve many tasks, while one request can span many threads.
- **`ThreadLocal` isolates mappings by thread**, does not deep-copy mutable values, and does not propagate values across executors automatically.
- **Thread pools reuse workers**: forgetting restore/remove causes stale contexts, security leaks, and unintended object retention.
- **Nested scopes must restore parent state**; cleanup on both return and throw is part of the advice contract.
- **`InheritableThreadLocal` does not solve per-task thread pool propagation** and risks copying mutable references into the wrong scope.
- When async work exists, **capture minimal caller data, install scope on the worker when the task runs**, and restore/clean up afterward.
- Use per-thread state only when multiple points on the **same synchronous call stack** genuinely need shared context; prefer **local variables and explicit context** whenever sufficient.
- Proxy-based AOP has **bypass paths**, and bytecode weaving has its own interception model; never take a `ThreadLocal` value as proof that policy ran on all paths.
- For critical policies, test **proper scoping, errors, nested calls, thread reuse, propagation, memory retention, and join-point coverage**.
