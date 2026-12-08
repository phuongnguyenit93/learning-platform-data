# Do Not Retain Object References Longer Than Processing Requires

## Lesson Objectives

In **Aspect-Oriented Programming (AOP)**, advice can receive or access rich data belonging to a **join point**: the called object, target, arguments, result, exception, metadata, execution details, and objects representing the continuation. This data is very useful for measurement, technical checks, tracing, or composing behavior. However, **reading data in advice does not mean permission to retain entire objects indefinitely**.

A reference kept longer than needed can prevent large object graphs from being garbage-collected, cause memory usage to climb over time, retain sensitive information beyond policy limits, leak context across requests, or cause callbacks to operate on stale data.

**Core rule: retain references only within the scope and duration genuinely required to fulfill the advice's contract; if retention must outlive a single invocation, explicitly specify who owns it, release conditions, capacity bounds, and what happens when work fails, is cancelled, or never finishes.**

After this lesson, you will:

1. Understand the relationship between **reachability**, object lifetimes, and **memory retention** in an AOP-enabled program.
2. Identify references easily retained unintentionally: `this`, `target`, `args`, `result`, `Throwable`, join-point context, annotations, `proceed`/closures, and thread-bound data.
3. Distinguish **local variables of one invocation** from **shared aspect state**, global collections, caches, `ThreadLocal`, and asynchronous callbacks.
4. Design **minimal data snapshots** instead of storing full object graphs, manage context across synchronous/asynchronous lifetimes, and clean up with `finally`.
5. Understand when `WeakReference`, weak-key maps, TTLs, bounded queues, or listener unregistration help—and why they do not automatically fix a broken retention design.
6. Run a Java 17 dynamic proxy example demonstrating temporary per-call retention, clearing `ThreadLocal`, observing async completion without retaining payloads, and checking proxy-bypass paths.
7. Build a test matrix to detect excessive reference retention, context leaks, unbounded memory consumption, and concurrency bugs.

The scope is **general AOP**, without assuming every tool supports the same join point kinds or join-point context representations. Java examples illustrate one concrete interception technique only.

## 1. What Does Advice Context Contain?

A join point can be a **method execution**, **method call**, constructor execution, field access, or another event depending on the tool's **join-point model**. Pointcuts select matching points; advice runs at those points; weaving or proxies determine how behavior is inserted into the program.

An advice may need some of the following data:

| Data | Example | Risk When Retained Too Long |
| --- | --- | --- |
| **Target** | The invoked service object. | Target may reference caches, dependencies, resources, and large domain structures. |
| **`this` object or caller context** | Receiver or object tied to the call site. | Can retain the entire graph held by the receiver/caller. |
| **Arguments** | Argument array containing request/payload. | An argument may hold large buffers, streams, user info, or document graphs. |
| **Result** | Entity, DTO, stream, future, or iterator. | May retain large records, buffers, unclosed resources, or a pending task. |
| **`Throwable`** | Exception from target/advice. | Exceptions carry stack traces, `cause`, `suppressed`, custom fields, and sensitive data. |
| **Method/signature/annotation** | Metadata used for pointcut matching. | Tied to classes/class loaders; unchecked caches retain stale class metadata after reloads. |
| **Join-point / proceeding context** | Object allowing `args` access or `proceed` calls. | Often indirectly holds target, `args`, or short-lived continuations. |
| **Trace/request context** | Correlation ID, principal, tenant. | Keeping full security/request objects extends the lifetime of private data. |

**Just because an API exposes an object does not mean you need to store it.** In many metrics-only advice, the data actually worth keeping is an `operationName`, a `requestId`, an error category, and a `durationNanos` value—not the entire `args`, `target`, and `Throwable`.

### 1.1. `this` and `target` Are Not Always Synonymous

Some AOP models distinguish the current object at the call site (`this`) from the object receiving the operation (`target`), especially with proxies or caller-side join points. Do not assume they are the same instance across all tools. Both can create **strong references** to large object graphs.

If you only need a type label or stable identifier, pick an appropriate representative value instead of saving the entire receiver. Also, do not automatically use `System.identityHashCode` as a globally unique or cross-process stable ID; it carries no such contract.

### 1.2. Arguments Are Not Always Lightweight Data

An `Object[] args` looks like just a small array. Yet its elements can be request bodies, file uploads, large byte arrays, session-linked entities, or deep object graphs. If you keep a **reference to the array**, its elements continue to be retained.

Creating a copy via `args.clone()` copies only the **container**, not deep-copying the objects inside; the copy still holds strong references to the elements. To reduce retention, extract **small, independent, genuinely necessary values**.

### 1.3. Metadata Has Its Own Lifecycle

In Java, `Class`, `Method`, or annotation instances used in matchers are tied to types and class loaders. In applications supporting module loading/reloading, a global cache holding `Class`/`Method` from old classes can prevent class loaders from being reclaimed. An AOP tool may have its own lifecycle-managed metadata cache, yet that does not license custom caches in advice to live forever.

Not every retained `Method` is a memory leak: for instance, a registry used throughout the application's lifetime may legitimately hold metadata. The question is **whether the cache's lifecycle matches the class/module lifecycle and has a release mechanism**.

## 2. Why Can Strong References Extend an Object's Lifetime?

In Java and many garbage-collected runtimes, an object is eligible for reclamation only when it is **no longer reachable** from GC roots through relevant reference chains. A `static` variable, live thread, field on a long-lived object, queue, callback, or collection can keep a **strong reference path** leading to the object.

Illustrative diagram:

```text
GC root
   |
   v
long-lived singleton aspect
   |
   v
List<Object[]> storedArguments
   |
   v
Object[] args
   |
   v
RequestPayload
   |
   +--> byte[large]
   +--> customer / document graph
   +--> nested collections
```

Even though the business method has finished, the `RequestPayload` object remains reachable through `storedArguments`. The GC **cannot decide on its own to delete data the program is intentionally retaining**, even if the programmer forgot that collection exists.

### 2.1. A Memory Leak Is Not Necessarily an Object "Never Freed"

In managed runtimes, memory leaks commonly manifest as **unintended retention**: objects are no longer functionally needed yet remain reachable. Even if a cache gets freed at application shutdown, memory climbing over a long run is still a serious problem.

Symptoms include:

- Heap usage after GC cycles keeps rising with request count.
- Numbers of request/context/exception objects survive unusually long.
- GC latency, allocation pressure, or pause times grow.
- Worker pools reuse threads yet old contexts appear in new invocations.
- Shutdown/redeploy fails to reclaim class loaders or associated resources.

**Do not conclude a memory leak from a single large heap snapshot.** Inspect retained paths, lifecycles, workloads, and trends across steady-state runs. An intentionally held cache can use significant memory while still remaining bounded and within contract.

### 2.2. Small Reference Size Says Nothing About Retained Memory

A field holding just one reference to a request can drag along a large graph: request → session → list of documents → byte arrays. If advice stores a `Throwable`, that throwable can hold a cause, suppressed exceptions, custom fields, and stack traces; keeping even one exception long-term can leak data and indirectly hold resources.

Thus **retained size** matters much more than the *shallow size* of the reference itself.

## 3. Proper Lifetimes for Data in Advice

Classify data into three groups.

### 3.1. Data Needed Only Within a Synchronous Invocation

Examples:

- Start timestamp.
- `target` and `args` references for proceeding.
- Temporarily reading annotations or method signatures.
- `Throwable` to log error kind and rethrow.
- Temporary context while the method has not returned.

Preferred solution: **local variables inside the advice or handler method**, avoiding shared fields. If stored in `ThreadLocal`, ensure cleanup per thread scope and rules supporting nested invocations.

You do not need to "explicitly null out every local variable" when the program cleanly exits scope. Limiting reachability via proper scoping is clearer than micro-optimizations.

### 3.2. Data Needed for Asynchronous Work

Examples:

- Trace ID, operation name, start time to calculate end-to-end latency.
- A correlation token or deadline.
- A filtered metadata snapshot used in a completion callback.

Do not capture the **entire join-point context**, `args`, request, `target`, or a `ProceedingJoinPoint`-like object in a lambda just to measure completion. The callback can live until the future completes; if the future never completes, it can hold data for a very long time.

Instead, extract **independent, small, necessary values**, such as:

```text
String requestId
String operation
long startedNanos
```

Not every `String` is always small or safe: a `requestId` needs bounded length, while exception messages or bodies can hold large/sensitive data. A "minimal snapshot" also includes **cardinality bounds and privacy policies**.

### 3.3. Data Intentionally Retained Across Many Invocations

Examples:

- Numeric metric counters.
- Pointcut configurations.
- Bounded metadata caches.
- Listeners registered for a module lifecycle.
- Debugging registries with TTL and maximum capacity.

Every long-lived structure needs concrete answers:

1. Who owns it?
2. Maximum number of entries or bytes?
3. When are items evicted?
4. When the module/application stops, who cleans up?
5. If recording or cancellation fails, what state remains?
6. Does it hold references to requests, users, or targets?
7. Can concurrency and reentrancy cause unexpected retention growth?

If you cannot answer these, do not store the objects in long-lived aspect state.

## 4. Common Patterns of Over-Retaining References

### 4.1. Storing Every `args` Array in a Field or Static List

**Anti-pattern example**, not a standalone program:

```java
static final java.util.List<Object[]> HISTORY =
        new java.util.ArrayList<>();

void recordInvocation(Object[] args) {
    HISTORY.add(args); // strongly retains every element in the array
}
```

Over N calls, the collection grows with N. Arrays holding request payloads or large object graphs stay retained. Using a synchronized list solves only part of concurrency, **not the lifecycle problem**.

Fix: store only **invocation counts**, safe summary fields, or a history sample with **capacity bounds + TTL**. If records are truly required for investigation, use a log/audit system with explicit retention and access control rather than stuffing runtime objects into a singleton aspect.

### 4.2. Holding `target` in a Per-Request Cache

```text
Map<requestId, targetObject>
```

If keys are never removed, targets are retained; targets may hold connections, buffers, or other dependencies. Keeping a reference to `target` for the proxy's lifetime may be **legitimate ownership**. The risk arises when a separate map keeps per-request references **after requests no longer need them**.

### 4.3. Keeping `Throwable` Objects for "Later Debugging"

```text
List<Throwable> recentErrors
```

This structure retains exception objects, stack traces, cause chains, and custom fields. Even if keeping only "the last 100 errors", each `Throwable` can reference a huge graph; inspect **actual retained size** and sensitivity. Snapshots like `errorType`, `errorCode`, and an ID/timestamp are usually safer.

Some investigations require temporary retention; enforce time limits, count limits, redaction, and cleanup when the diagnostic session ends.

### 4.4. Storing `result` After the Caller Receives It

An advice that only needs `result.size()` or an outcome label should not keep entire result DTOs, streams, or collections in a long-lived list. For lazy data (iterators/streams/publishers), keeping the wrapper can also retain unclosed resources or prolong subscriptions.

### 4.5. Lambdas/Callbacks Capturing Large Data

Example:

```java
Payload payload = ...; // illustrative snippet
stage.whenComplete((value, error) -> {
    log(payload);       // closure holds a strong reference to payload
});
```

While `stage` is pending, the callback must exist and retain `payload`. If `payload` contains a large byte array, retention lasts at least until completion unless the implementation has another release mechanism.

Better design when only the ID is needed:

```java
String requestId = payload.id();
stage.whenComplete((value, error) -> {
    recordResult(requestId, error);
});
```

This is **illustrative code**, non-standalone: types/functions must be defined elsewhere. The modified callback does not capture `payload`; ensure `requestId` is short, permitted, and does not indirectly retain `payload`. If the **business task** genuinely needs the entire payload, do not drop the reference early and break logic; align lifetimes with the task contract.

### 4.6. Registering Without Unregistering

An aspect may register listeners on an event bus, scheduler, or registry. If the event source is long-lived, it holds the callback, which can hold the aspect, target, or request state. Failing to unregister listeners after a module/service expires is a common retention source.

Define a **subscription handle** or unregistration mechanism and clean up when scope ends, including after exceptions or cancellations. "Using weak listeners" is not always enough if strong references exist elsewhere or listeners must stay active until explicit unsubscription.

## 5. `ThreadLocal`: Convenient for Synchronous Advice, but Requires Cleanup

`ThreadLocal` lets a thread store state bound to that thread. Some advice use it to carry trace context, start timestamps, recursion data, or temporary values.

Risk: threads in pools usually live **across many requests**. If `ThreadLocal` still holds `CallContext` after a call finishes, old context remains reachable via the thread, causing information leaks or memory retention.

### 5.1. Simple Pattern: Set, Use, Remove in `finally`

```java
CallContext ctx = new CallContext(requestId);
CURRENT.set(ctx);
try {
    return proceed();
} finally {
    CURRENT.remove();
}
```

This is a **conceptual snippet**, assuming `CURRENT`, `CallContext`, and `proceed` exist. For a non-nested scope, `remove()` inside `finally` guarantees cleanup on both return and throw. `remove()` must occur **on the exact thread that set the value**; calling `remove()` from another worker does not clear the original thread's thread-local slot.

### 5.2. Nested Advice / Recursion: Do Not Blindly Erase Outer Caller Context

If the same `ThreadLocal` is used in nested scopes:

```text
outer advice: set context A
    inner advice: set context B
    inner finally: remove()
outer resumes: context A has vanished
```

Thus, the **simple `set` then `remove` pattern suffices only when prior values do not need restoration**.

Pattern restoring nested contracts:

```java
CallContext previous = CURRENT.get();
CURRENT.set(current);
try {
    return proceed();
} finally {
    if (previous == null) {
        CURRENT.remove();
    } else {
        CURRENT.set(previous);
    }
}
```

Still, even restoration is valid only if scopes are disciplined and no threads share state beyond contract. For multiple context types, prefer explicit lifecycle scopes/stacks rather than ad-hoc restoration in every advice.

### 5.3. Thread-Local and Async Are Different Scopes

A method returning `CompletionStage` can finish immediately; the advice's `finally` on the caller thread should clean up the invocation's scope at return time. If completion callbacks run on a different thread, they **do not automatically inherit** the caller's current `ThreadLocal` values.

Common mistakes:

- Leaving context in the caller's `ThreadLocal` until the stage completes—can leak across requests as threads are reused.
- Calling `CURRENT.remove()` inside a completion callback on a worker thread thinking it cleared the caller's `CURRENT`—they may be two distinct threads.
- Capturing the entire `CallContext` holding `args`/target just to read a correlation ID at completion—unnecessarily extending reference lifetimes.

If context is needed across an async boundary, **pass a minimal snapshot with the task**, install a scoped binding on the callback-executing thread, and clear/restore it on **that same thread**.

### 5.4. `ThreadLocal` Keys May Be Weak, yet Values Remain Retained

In standard Java implementations, `ThreadLocalMap` entries use weak references for keys, while the value remains a strong reference in the entry until the entry is removed or expunged appropriately. Therefore, **weak keys are never an excuse to omit `remove()`**. On long-lived threads, a value can be retained far longer than needed.

Do not build memory policies around "the GC will deal with it eventually" when the program knows precisely when scope ends.

## 6. Singleton Aspects and Shared State

Some tools create aspect instances shared across many join points or threads; other mechanisms scope lifecycles per target, object, or specific context. **Do not assume every aspect is a singleton**, yet analyze its actual lifecycle.

If a long-lived aspect has fields:

```java
Object lastArgument;
Throwable lastError;
Object lastResult;
```

each field can hold the most recent call's object **until overwritten or the aspect is collected**. Even a single reference, if it points to a large payload, matters significantly. With multiple threads, mutable fields also introduce race conditions and cross-request data mixing.

### 6.1. Per-Invocation State Is a Safer Default

Instead of:

```text
aspect.startTime = now()
...
duration = now() - aspect.startTime
```

prefer:

```text
startTime = now()        // local to one invocation
...
duration = now() - startTime
```

This addresses both **thread safety** and **scope/retention**. A local variable does not guarantee immediate GC, yet it is not pinned to shared aspect state after scope exits.

### 6.2. Do Not Confuse Intentional Long-Term Ownership with Leaks

A proxy normally must keep a reference to its target while the proxy is in use. A registry needs to keep matcher configuration for the module's lifetime. That can be **proper ownership**, not a memory leak.

Evaluate: does the reference still serve an **active purpose**? Is release blocked when the parent's lifecycle ends? Does retention multiply unboundedly per request?

This lesson aims to **eliminate unintended retention**, not blindly delete every reference inside advice.

## 7. Async Callbacks: Retain Small IDs, Not Entire Join-Point Contexts

For synchronous methods:

```text
before -> proceed -> after/finally -> end of invocation
```

For asynchronous methods:

```text
before -> proceed -> returns CompletionStage -> invocation finally
                                      |
                                      +--> completion at a later time
```

To measure task completion, a callback may need to live until the stage completes. Thus **some temporary retention is necessary**, yet it must be designed carefully:

- Keep `startedNanos`, `operationName`, and `traceId` as small values instead of the whole `args`.
- Do not capture `Proceed`, `target`, or `joinPoint` if the callback only needs final metrics.
- Do not store `Throwable` in unbounded collections after completion; convert to a safe error classification.
- When tasks can be cancelled, time out, or never complete, establish deadlines, cleanup policies, and limits on pending callbacks.
- If registering a callback produces a dependent stage, distinguish the **original** stage from the **dependent** stage; callback errors can fail the dependent stage and require dedicated handling.
- Never assume completion callbacks run on the thread that entered the advice.
- If the result is a lazy stream/publisher, track **subscription/onNext/onError/onComplete/cancel** lifecycles, not merely the return of the pipeline-creating method.

### 7.1. Do Not Use Callbacks Merely to Delay Request Release

Anti-pattern example:

```text
onCompletion(() -> {
    logFullRequest(request);
    releaseRequestLater();
})
```

If the stage risks staying pending indefinitely, the callback keeps the request alive indefinitely. If post-completion logging is required, create a **size- and content-controlled snapshot at invocation time** so the callback retains only the snapshot instead of the request object.

### 7.2. A Lambda Can Capture `this` Unintentionally

When a lambda calls an instance method or reads an aspect field, it may retain `this`; `this` may link to targets, caches, registries, or other data. While the Java compiler captures only variables actually referenced by the lambda, verify by design: **avoid pulling `this` into long-lived callbacks when scalar values or properly owned services can be passed instead**.

Not every capture of `this` is wrong: if a callback must call a service that lives for the whole application, that can be a valid dependency. Distinguish "callback retains a shared service" from "callback retains a finished request-scoped object".

## 8. Complete Java 17 Example: Cleaning Up Call Data and Observing Completion

The program below uses an **interface-based JDK dynamic proxy**. Its purpose is to demonstrate an advice temporarily holding `Payload` in `ThreadLocal` **only for the duration of the invocation**, clearing it in `finally`, while registering a callback that retains only the small `id` to record async results.

**This is an example of an implementation mechanism following AOP thinking**, not a general pointcut language. It does not intercept all method executions or direct calls to the target.

Create file **`AdviceReferenceLifetimeDemo.java`**:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

public class AdviceReferenceLifetimeDemo {
    static final class Payload {
        final String id;
        final byte[] bytes;

        Payload(String id, byte[] bytes) {
            this.id = id;
            this.bytes = bytes;
        }
    }

    static final class CallContext {
        final String id;
        final Payload payload;

        CallContext(String id, Payload payload) {
            this.id = id;
            this.payload = payload;
        }
    }

    static final ThreadLocal<CallContext> ACTIVE = new ThreadLocal<>();

    interface Worker {
        CompletionStage<String> work(Payload payload);
    }

    static final class TaskWorker implements Worker {
        private CompletableFuture<String> pending;

        @Override
        public CompletionStage<String> work(Payload payload) {
            if ("BAD".equals(payload.id)) {
                throw new IllegalArgumentException("bad id");
            }
            System.out.println("TARGET scheduled " + payload.id);
            pending = new CompletableFuture<>();
            return pending;
        }

        void complete(String value) {
            CompletableFuture<String> ready = pending;
            pending = null;
            ready.complete(value);
        }
    }

    static Worker instrument(Worker target) {
        return (Worker) Proxy.newProxyInstance(
                Worker.class.getClassLoader(),
                new Class<?>[] { Worker.class },
                (proxy, method, arguments) -> {
                    Payload payload = (Payload) arguments[0];
                    String id = payload.id;
                    ACTIVE.set(new CallContext(id, payload));

                    try {
                        System.out.println("ADVICE before " + id);
                        Object outcome;
                        try {
                            outcome = method.invoke(target, arguments);
                        } catch (InvocationTargetException wrapped) {
                            throw wrapped.getCause();
                        }

                        if (outcome instanceof CompletionStage<?> stage) {
                            // Callback needs only id; do not capture payload/context.
                            stage.whenComplete((value, failure) -> {
                                if (failure == null) {
                                    System.out.println("ASYNC complete "
                                            + id + "=" + value);
                                } else {
                                    System.out.println("ASYNC failure "
                                            + id + " "
                                            + failure.getClass().getSimpleName());
                                }
                            });
                        }

                        System.out.println("ADVICE return-handle " + id);
                        return outcome;
                    } catch (Throwable original) {
                        System.out.println("ADVICE synchronous-error "
                                + id + " "
                                + original.getClass().getSimpleName());
                        throw original;
                    } finally {
                        ACTIVE.remove();
                        System.out.println("ADVICE cleared " + id);
                    }
                }
        );
    }

    public static void main(String[] args) {
        TaskWorker target = new TaskWorker();
        Worker proxy = instrument(target);

        CompletionStage<String> task =
                proxy.work(new Payload("A", new byte[1024]));
        System.out.println("CALLER context-clear " + (ACTIVE.get() == null));
        target.complete("OK");
        System.out.println("CALLER result "
                + task.toCompletableFuture().join());

        try {
            proxy.work(new Payload("BAD", new byte[2048]));
        } catch (IllegalArgumentException ex) {
            System.out.println("CALLER caught " + ex.getMessage());
        }
        System.out.println("CALLER context-clear " + (ACTIVE.get() == null));

        CompletionStage<String> direct =
                target.work(new Payload("DIRECT", new byte[512]));
        target.complete("DIRECT-OK");
        System.out.println("CALLER direct "
                + direct.toCompletableFuture().join());
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac AdviceReferenceLifetimeDemo.java
java AdviceReferenceLifetimeDemo
```

**Expected stdout:**

```text
ADVICE before A
TARGET scheduled A
ADVICE return-handle A
ADVICE cleared A
CALLER context-clear true
ASYNC complete A=OK
CALLER result OK
ADVICE before BAD
ADVICE synchronous-error BAD IllegalArgumentException
ADVICE cleared BAD
CALLER caught bad id
CALLER context-clear true
TARGET scheduled DIRECT
CALLER direct DIRECT-OK
```

### 8.1. Path A: Using Payload During Invocation, Keeping Only ID in Callback

1. Caller invokes `proxy.work` with `Payload("A", byte[1024])`.
2. Handler creates `CallContext` holding a reference to payload, stored in `ACTIVE` for the **current invocation**.
3. Target prints `TARGET scheduled A`, creates a pending future, and returns the handle.
4. Handler registers `whenComplete` using only the local `String id`, without touching `payload`, `arguments`, `CallContext`, or `ACTIVE` inside the callback.
5. Handler prints `ADVICE return-handle A`, then `finally` clears the thread-local and prints `ADVICE cleared A`.
6. Caller checks `ACTIVE.get() == null`, printing `true` because the invocation scope on this thread has been cleared.
7. `target.complete("OK")` completes the stage. Callback prints `ASYNC complete A=OK`; caller calls `join` to read the result.

**Inference limit:** Checking `ACTIVE.get() == null` proves the thread-local on the **thread running the demo** was cleared after invocation; it **does not prove `payload` was already GC'd**. `payload` could still be reachable elsewhere, and GC does not run on a schedule dictated by code. What matters is that the callback does not need to retain `payload` to emit the log line.

### 8.2. Path BAD: Cleanup Must Run When Throwing Errors

`proxy.work("BAD")` causes the target to throw `IllegalArgumentException` synchronously. `Method.invoke` wraps the target's error in `InvocationTargetException`; the handler unwraps the cause and rethrows. The `catch` branch prints `ADVICE synchronous-error BAD IllegalArgumentException`. `finally` still runs, clears `ACTIVE`, and prints `ADVICE cleared BAD`.

If `ACTIVE.remove()` were placed only after the target call without `finally`, the error branch could leave context inside the thread-local. With thread pools, this is especially dangerous when threads are reused by other requests.

### 8.3. Path DIRECT: Only Proxy Invocations Go Through the Handler

`target.work("DIRECT")` calls the target directly, producing no `ADVICE` lines. The target still schedules and completes the future. This is a limitation of **proxy-based call paths**, not a rule shared by all AOP tools. You cannot use the absence of proxy logs to conclude no task executed.

### 8.4. `TaskWorker.pending` Is Also a Reference — Why Is It Valid in the Demo?

The target holds the future in field `pending` **so it has a way to complete that task**. `complete` takes the reference and sets the field to `null` before calling `ready.complete(value)`. This is an example of retention with a **clear purpose and release point**.

However, that design supports only **one pending job at a time**; if `work` were called concurrently, the reference would be overwritten. In real applications, manage multiple jobs via bounded registries/queues, synchronization, timeouts/cancellations, and cleanup on all terminal paths. Do not copy the demo verbatim into concurrent production code.

### 8.5. Why Does the Callback Retain Only the ID?

If the callback logged `payload.bytes.length` or `context.payload`, it would retain a reference to `payload` until the callback is no longer needed. To record task completion status, only a small ID and outcome kind are required. The `byte[1024]` data does not serve completion observation, so the callback should not retain it.

Note that if the ID contains sensitive data or is excessively long, sanitize/bound it beforehand. And because `whenComplete` returns a **dependent stage**, the example ignores that dependent stage solely to focus on retention; in production, handle errors originating from instrumentation callbacks themselves.

### 8.6. Do Not Generalize the Example into "Just Remove Every Context in `finally`"

The demo has no nested invocations on the same thread, so `ACTIVE.remove()` is correct. If an inner advice uses the same `ThreadLocal` and overwrites an older context, you must **restore the previous value** or use a properly scoped stack as in Section 5.2. If an async worker needs context information, pass a snapshot to the worker and manage scope on the worker rather than keeping the caller's thread-local open until completion.

## 9. Minimal Data Snapshots: Capture What Is Needed, Not the Whole Object Graph

Suppose the advice's goal is to record metrics:

```text
operation="save"
durationMs=12
outcome="failure"
errorType="IOException"
traceId="a1b2"
```

There is no automatic reason to keep an entire `Customer`, `HttpRequest`, byte buffer, or `Throwable` longer than the invocation just to produce those fields.

### 9.1. Designing Small, Stable, Safe Records

Good properties:

- **Immutable:** avoids retaining references to mutable objects altered later.
- **Scalars or reduced data:** operation name, enum status, timestamp, count, bounded identifier.
- **Free of secrets:** never store tokens, passwords, unauthorized identifiers, or full requests/responses.
- **Bounded length/cardinality:** do not use raw exception messages or user paths as unbounded metric labels.
- **Lifecycle-managed:** flushed to a sink or dropped under an explicit queue-full policy.
- **Independent of target liveness:** the record can exist without keeping business objects alive.

In Java, a `record` with `String`, `long`, and enum fields can be convenient for snapshots, provided `String`/fields are kept truly small and hold no unnecessary objects.

### 9.2. Do Not Deep-Copy Entire Objects Out of Fear of Strong References

Deep-copying an entire request can consume **more memory**, burn CPU, and keep sensitive information alive even longer. A better approach is usually **data projection** down to only the needed fields rather than copying everything.

If data is genuinely required for an async task, ensure it remains valid until the task finishes using it. "Reducing reference retention" does not mean breaking correctness by dropping references while the target still needs them.

## 10. Intentionally Long-Lived Structures: Caches, Metrics, Queues, Listeners

### 10.1. Caches Must Have Policies

A key/value cache can retain large indirect references. Minimum policy requirements:

- **Maximum capacity** (entry count and, when needed, byte estimation).
- **Eviction** suited to access patterns (LRU/TinyLFU or another policy).
- **TTL or invalidation** matching data correctness.
- **Bounded concurrency** when many requests miss simultaneously.
- **Cleanup** when the module shuts down.
- **Defined ownership**: does the cache hold snapshotted data or long-lived business objects?

TTL alone does not bound entry growth prior to expiration; conversely, eviction alone does not eliminate stale data. Both may be needed.

### 10.2. Metrics Should Store Numbers, Not Invocation Objects

A `LongAdder` counting errors is far better than a collection storing every `Throwable`. A latency histogram is far better than a list of every `startTime/finishTime` if the problem needs only distributions.

Beware of **cardinality**: attaching user IDs or free-form messages as metric labels can spawn millions of time series—a form of retention/resource pressure in the monitoring backend even if the advice does not directly retain Java objects.

### 10.3. Observation Queues Must Be Bounded

If advice pushes snapshots into a queue for a logging worker and producers outpace consumers, an unbounded queue retains records without limit. You need backpressure, bounded buffers, drop/sampling policies, or error handling matching telemetry importance.

If policy requires mandatory auditing, "drop when full" may be invalid. In that case, build an explicit system contract covering transactions, durable storage, and failure signaling rather than hiding behind an in-memory collection.

### 10.4. Listeners and Subscriptions Must Be Scoped

A listener registered on a global event bus can retain callback objects, including targets or request graphs. Unregister when scope ends; for long-running tasks, use subscription handles/cancellation tokens and deadlines.

With lazy publishers/streams, monitor **subscription completion, errors, and cancellation**, not just the return of the stream-creating method.

## 11. Weak References: A Supplementary Tool, Not a Magic Cure for Leaks

Java provides `WeakReference`, `SoftReference`, `PhantomReference`, and reference queues with distinct contracts. For "not keeping an object alive solely because an observation cache references it," weak references can help, provided their limits are understood.

### 11.1. `WeakReference` Does Not Extend Lifetimes Like Strong References

If only weak references remain to an object, the GC may reclaim that object. However:

- There is no guarantee GC will run **immediately** when you want.
- `ref.get()` can return the object or `null`, so code must tolerate disappearance.
- If a strong reference exists elsewhere, a weak reference does not allow reclamation.
- Weak references do not replace **unregistering listeners**, closing streams, or releasing external resources on time.

Do not write tests requiring `System.gc()` to reclaim objects within a fixed number of milliseconds: the GC has no such contract.

### 11.2. Weak-Key Maps Can Still Retain Keys Indirectly

`WeakHashMap<K,V>` uses weak keys, yet **values are strongly held** while the entry exists. If the value strongly references the key, the key remains reachable via `map → value → key`, defeating the expected benefit.

Dangerous idea example:

```text
WeakHashMap<Key, Value>
Value.key --> Key  // strong reference back to key
```

Inspect the actual object graph rather than trusting the word "Weak" in a data structure name to eliminate memory leaks.

### 11.3. `SoftReference` Is Not a Complete Cache Eviction Policy

Soft references depend on GC decisions and memory pressure, offering no deterministic eviction latency, TTL, or byte budget. In production systems, a bounded cache with explicit policies is usually much more predictable than relying on GC heuristics.

### 11.4. Reference Queues and Cleanup

When using weak/phantom references to track reclaimed objects, a `ReferenceQueue` helps detect enqueued references. Still, critical external resource cleanup should have an **explicit owner and `close`/`unregister`**, rather than relying on non-deterministic GC timing to run business cleanup promptly.

## 12. Async, Timeouts, and Tasks That Never Finish

A callback registered on a future can retain a snapshot or closure until the future completes. If the stage **never completes**, the callback can remain attached to the stage abnormally long.

Design for:

1. **Deadlines/timeouts** for logical tasks if business rules permit.
2. **Cancellation propagation** down to the real work when the abstraction supports it; cancelling a handle alone does not always stop background I/O.
3. **Limits on pending tasks** and registered callbacks.
4. **Cleanup at terminal events**: success, failure, or cancellation.
5. **Monitoring orphaned tasks** and backlogs to catch growing retention.
6. **Not capturing request graphs** when only operation name/ID is needed to log outcomes.
7. **Distinguishing a timeout signal from the real task actually stopping**; underlying resources may need extra cleanup.

If a task genuinely must keep a payload until execution finishes, tie payload ownership to a **task with a clear lifecycle**, rather than borrowing an invocation `ThreadLocal` and letting it linger indefinitely.

### 12.1. Distinguishing Data Retained by Advice from Data Needed by the Task

An asynchronous task that truly needs `Payload` for processing can retain a reference to it until finished; that is retention **serving business logic**. An advice measuring completion that only needs a request ID should not hold an **extra** reference to `Payload` unnecessarily. After completion, both the task owner and the advice callback need appropriate release mechanisms.

### 12.2. Original `CompletionStage` vs. Dependent Stage

`whenComplete` returns a dependent stage. If the advice callback throws an exception:

- The **dependent stage** can fail per the `CompletionStage` contract.
- If the advice **returns the dependent stage** to the caller, instrumentation errors can alter the outcome observed by the caller.
- If the advice **returns the original stage** and discards the dependent stage, the caller's outcome does not change, yet callback errors are not surfaced there.

To preserve the target's contract, deliberately choose which stage to return and how callback errors are handled; both decisions affect object lifetimes and callback retention.

## 13. Detecting Memory Retention in Aspect-Instrumented Systems

### 13.1. Observing Trends Under Workload

A meaningful test can:

1. Start with a consistent configuration and warm up the application.
2. Execute N requests with known payload sizes.
3. Wait for tasks to finish and clean up per contract.
4. Repeat cycles multiple times at a similar rate.
5. Track active contexts, queue depth, cache entries, pending futures, and heap/GC over time.
6. Take heap dumps or use an approved profiler to inspect **retained paths** if metrics climb abnormally.
7. Compare with instrumentation toggled on/off under controlled conditions.

Do not draw conclusions from a single drop in `Runtime.freeMemory()`: the runtime may keep allocated heap for reuse, and GC runs non-deterministically.

### 13.2. Finding GC Roots and Retained Paths

If a profiler shows:

```text
Thread worker
  -> ThreadLocalMap entry
  -> CallContext
  -> Payload
  -> large byte[]
```

then missing thread-local cleanup is a well-founded hypothesis. If the path is:

```text
static aspect
  -> List<Throwable>
  -> CustomError
  -> originalRequest
```

the issue comes from a long-lived collection. If the path is:

```text
pending CompletableFuture
  -> completion callback
  -> captured Payload
```

ask whether `Payload` is truly needed in the callback and whether the task has a deadline.

**What needs fixing is ownership and lifecycle paths, not just calling `System.gc()`.**

### 13.3. Do Not Treat `WeakReference.get() == null` as the Only Check

Weak references can assist experiments in suitable conditions, yet GC timing is non-deterministic. A more stable test suite verifies **registry size returns to 0 after completion**, **`ThreadLocal` is cleared**, **listeners are unregistered**, **queues stay within cap**, and **references are not captured in callbacks** via review/profiling. Those checks evaluate design deterministically without forcing GC runs.

## 14. Correctness, Security, and Concurrency

### 14.1. Reducing Retention Must Not Break Correctness

If an around advice needs to retry or resume after I/O, it may need to hold arguments until the continuation runs; releasing too early can lose data required by business logic. The goal is not "hold nothing" but "hold **no longer than needed**".

For example, an active input stream must live until reading finishes, yet once closed and out of scope it must not remain stored in an unbounded debug map.

### 14.2. Sensitive Data in Logs and Metrics

Retaining references too long is also a privacy issue. A `Throwable` may contain failed input; arguments may hold tokens or medical files; targets may hold user info. When telemetry must record something, use an allowlist of safe fields, redaction, and retention limits.

Do not build correlation IDs by concatenating full emails, phone numbers, or request bodies. A short, opaque identifier is usually appropriate. For metrics, avoid high-cardinality labels that inflate backend storage.

### 14.3. Concurrency, Races, and Aspect State

If an aspect uses an unsynchronized `HashMap` to track active contexts, concurrent threads can cause races, lost entries, or structural corruption. Switching to `ConcurrentHashMap` reduces structural races yet does not automatically provide **eviction**, timeouts, or ownership. Lifecycle policies must still be explicit.

### 14.4. Reentrancy and Nested Invocations

An advice may trigger a method that also matches a pointcut (e.g., a logger calls an instrumented method). If the same `ThreadLocal` is overwritten by the inner call, stack/restore handling as in Section 5.2 is required. Do not simply `remove()` and assume the outer layer's value was preserved.

### 14.5. Proxies, Weaving, and Which Objects Are Retained

A JDK dynamic proxy's handler holds a reference to the target because that relationship is necessary for the proxy to function. Class proxies or bytecode weaving have different representations. An advice may receive short-lived join-point objects; an engine may manage metadata caching internally; all of these must be evaluated against the concrete contract and implementation.

**Do not assume AOP automatically causes memory leaks.** Memory retention arises when application code, advice, or tools hold references inconsistent with expected lifetimes. Separate responsibilities and verify rather than blaming memory issues on AOP as a concept.

## 15. Advice Review Checklist

| Question | How to Evaluate |
| --- | --- |
| What data does the advice need? | List each field actually used in before, after, error, and async callbacks. |
| What scope does the data belong to? | One invocation, one task, one request, one thread, one module, or whole application? |
| Are `args`, `result`, `target`, or `Throwable` stored? | If yes, prove retention duration and ownership. |
| Is `ThreadLocal` cleaned up on the right thread? | Check success, throw, nested invocations, and async handoffs. |
| Do callbacks capture whole contexts? | Switch to minimal immutable snapshots whenever possible. |
| Do caches/lists/registries grow per request? | Enforce bounds, TTL, eviction, and entry-count metrics. |
| Are listeners/subscriptions unregistered? | Ensure cleanup on complete, error, cancel, and shutdown. |
| Can futures stay pending forever? | Are there deadlines, pending monitors, and resource caps? |
| Can weak-reference values retain keys backward? | Inspect retained paths; do not trust API names alone. |
| Does context contain sensitive data? | Apply allowlists, redaction, and storage limits. |
| Are there multiple threads / nested calls? | Check thread safety, context restoration, and callback lifecycles. |
| Can reasonable retention be demonstrated? | Use integration tests, counters, and profilers/heap dumps when needed. |

## 16. Recommended Test Cases

### Case 1 — Cleanup After Success

Invoke a method through advice; the target returns normally. After the advice finishes, assert the thread's temporary context **has been cleared or restored** according to the designed scope.

### Case 2 — Cleanup After Exception

The target throws an error; the advice observes and rethrows. Assert the original error reaches the caller and no temporary context remains on that thread. This case is mandatory to verify `finally`.

### Case 3 — Nested Advice

Outer sets context A; inner sets context B and finishes. Assert outer continues to see context A. With scope stack/restore, inner must not erase outer's context.

### Case 4 — Async Pending

The target returns an incomplete future. Immediately after return, assert the caller's thread-local has been cleaned up; the callback retains only the needed snapshot. Do not assert that the payload has already been GC'd.

### Case 5 — Async Terminal

Complete the future with success, error, or cancellation. Assert pending counts, registries, and subscriptions are released per policy and do not grow across repeated test rounds.

### Case 6 — Never-Completing Task

Keep a stage pending past the designed deadline. Assert that timeouts/cancellation/quotas prevent retaining entire request graphs indefinitely. Avoid expecting cancellation to automatically halt all underlying I/O unless the abstraction promises it.

### Case 7 — High-Volume Workload

Execute many sequential and concurrent requests with large payloads. Assert queue/cache sizes stay within bounds, metrics do not create unbounded labels, and retained paths show no static collection holding all arguments.

### Case 8 — Proxy Bypass

Call the target directly and confirm the proxy handler records no state. Data retained by the target under business contracts may still exist; distinguish target retention from retention created by advice.

### Case 9 — Listener Registration

Create a scope, register a listener with a callback, end the scope, and unregister. Assert the registry no longer holds the listener; do not rely on GC as the sole check for unsubscription.

## 17. Common Misconceptions

**"The garbage collector will automatically fix all memory leaks."** False. GC does not reclaim objects still reachable via long-lived strong references.

**"An `Object[]` array is tiny, so saving `args` is harmless."** False. Its elements can lead to huge graphs.

**"Copying via `args.clone()` solves retention."** False. That is a shallow copy and still retains the elements.

**"Using just one `lastError` field cannot leak."** False. One `Throwable` can hold substantial data and live for the aspect's entire lifetime.

**"`ThreadLocal` is isolated per thread, so `remove()` is unnecessary."** False. Pooled threads live long; values can persist across requests.

**"`remove()` in an async callback cleans up the calling method's thread context."** Not if the callback runs on another thread. Thread-locals belong to specific threads.

**"`finally { remove(); }` is always sufficient, even in nested scopes."** Insufficient; restoring the previous context may be required.

**"A callback needs only a request ID, so capturing the whole request is fine."** Bad idea. Capturing the full request extends the object graph's life beyond observation needs.

**"Using `WeakHashMap` guarantees keys will be reclaimed."** Not if values or other places still hold strong references back to keys.

**"Memory rising during one run guarantees a leak."** False. Evaluate workload, GC, heap policy, and retained paths.

**"Unbounded caches are the way to boost performance."** False. Unbounded retention causes heap pressure, GC overhead, and data risks.

**"Never retain any references in advice."** Too extreme. References needed during an invocation, task, or proxy lifetime are valid; the issue is lacking bounds and termination points.

## 18. Self-Assessment

**1.** A singleton aspect stores every `args` in an `ArrayList<Object[]>`. Why can memory grow even after the target finishes?

**Answer:** The list retains argument arrays, arrays retain elements, and elements can retain object graphs; the target finishing does not sever the strong reference path from the singleton.

**2.** Does `args.clone()` solve the issue when one argument is `byte[10_000_000]`?

**Answer:** No. The new `Object[]` still references the exact same byte array.

**3.** An advice needs only an ID to log future completion. Should it capture the request or the ID?

**Answer:** Snapshot only the bounded/sanitized ID if sufficient. Avoid capturing the request object and unnecessary large contexts.

**4.** The caller thread uses `ThreadLocal`, and a callback running on a worker thread calls `remove()`. Is the caller's context guaranteed to be clean?

**Answer:** No. `remove` acts on the thread executing the callback, not automatically on the caller thread.

**5.** With nested advice, is having the inner advice clear the thread-local in `finally` enough?

**Answer:** If the outer advice also uses the same slot, you must restore the previous value or use a proper scope stack; a plain clear can wipe out the outer context.

**6.** `WeakHashMap` has weak keys, yet values hold references to keys. Are keys guaranteed to be reclaimed?

**Answer:** No; the `map → value → key` path can preserve strong reachability of the key.

**7.** Why is `System.gc()` not a reliable assertion for memory leak tests?

**Answer:** GC has no deterministic execution schedule or completion guarantee by time, even when requested.

**8.** A proxy keeps a reference to its target for as long as the proxy is used. Is that always a leak?

**Answer:** No. If the target is the component the proxy must dispatch to, that is valid ownership; it must be released once the proxy/module is no longer needed.

**9.** A future stays pending forever while a callback captures a large request. What are the risks?

**Answer:** As long as the stage/callback remains reachable, the request graph can be retained indefinitely, and pending stage counts can grow unboundedly without timeouts, quotas, and cleanup.

**10.** An aspect records metrics using every `Throwable`'s message as a label. What problems arise?

**Answer:** Messages can contain sensitive data, arbitrary lengths, and high cardinality; use stable error categories, redaction, and bounds.

## Conclusion

In AOP, advice often receives rich contextual data yet **does not own it indefinitely**. Join point data should be used within the **shortest appropriate scope**; for async work, retain only small snapshots needed until completion; for long-lived state, enforce **ownership, capacity bounds, release policies, and tests**. Pay particular attention to strong retention paths via `args`, targets, results, `Throwable`, singleton aspects, `ThreadLocal`, callbacks, caches, and listeners. GC cannot fix a design that insists on keeping objects reachable. Safe practice relies on local scopes or cleanup/restoration in `finally`, avoiding full-context captures for deferred tasks, retaining only what business logic needs, and verifying lifecycles through tests and profilers.
