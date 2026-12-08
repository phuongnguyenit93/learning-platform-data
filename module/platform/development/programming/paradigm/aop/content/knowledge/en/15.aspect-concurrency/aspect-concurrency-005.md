# Context Cleanup to Prevent Cross-Request Leaks in AOP

> **Goal:** Understand how advice manages per-request context, why **`ThreadLocal` is not automatically a request scope**, how request A's data can surface in request B when threads are reused, and how to open/close scopes safely. Distinguish **clearing at a root boundary** from **restoring parent context at a nested boundary**; analyze exceptions, retries, cancellation, async callbacks, class loaders, memory, and sensitive data. Two standalone compilable/runnable Java 17 examples with deterministic stdout. The scope is general basic and advanced Aspect-Oriented Programming (AOP); tool-specific behaviors are noted conditionally.

## 1. Typical scenario: A's data leaks into B

A server uses a thread pool and writes `requestId` into context for logging:

~~~text
Worker thread T1
  Request A:
    set(requestId = "REQ-A")
    execute A
    exception occurs
    forgot to clear context

  Request B:
    code reads context from T1
    receives "REQ-A" instead of B's context
~~~

Consequences go beyond wrong logs. Tenant data, actor identity, correlation IDs, or a large object tied to A can be retained or mistakenly used in B. If context also drives security policy decisions, the bug becomes critical.

**Main rule:** a scope that installs context must have a proper **scope-closing path**, even when the operation fails. Request processing finishing **does not automatically mean** the `ThreadLocal` entry was cleared.

## 2. Cleanup contract: what data must vanish after a scope?

The lesson on thread-local state explained how `ThreadLocal` works and how thread pools reuse workers. Here we turn that knowledge into a **testable contract**: after a scope opened by advice ends, the worker must see **the exact state from before entering the scope**, even when business logic throws an exception.

A context-managing scope must specify all five elements:

| Element | Review question |
| --- | --- |
| **Owner** | Which advice enters and is responsible for closing? |
| **Boundary** | Does it start and end at method call, execution, task, or async completion? |
| **Value** | Which context fields are allowed; does it retain large objects or secrets? |
| **Exit paths** | How are return, target throw, advice throw, timeout, cancel, and nested calls handled? |
| **Postcondition** | After close, binding is `previous` or **no binding remains**, matching pre-enter state |

For example, if there was no trace ID before the current scope, the postcondition is that no trace ID from the finished request remains. If a parent trace ID existed beforehand, the postcondition is **restoring the parent ID**—neither deleting the parent nor leaving the child ID behind.

## 3. Choosing the right ending boundary

An around advice on a method does not automatically own the entire logical request lifecycle. Scope can be:

- **Method invocation:** enter before forwarding to the method, exit when the method returns/throws.
- **Task execution:** enter on the thread executing the task and exit when the callable/runnable finishes.
- **Async logical operation:** may span multiple threads/stages; context snapshot lives until a rule-defined completion.
- **Nested operation:** scope for a temporary operation, then restore outer scope.

If a method returns a pending `CompletionStage`, the method's `finally` runs when **the method returns the stage**, without waiting for background work to finish. If resources must stay available to the background task, advice must hand off ownership or bind lifecycle to the task itself, rather than keeping the calling thread's binding open until another thread finishes.

What must be documented in design is not the advice API name, but **entry point, closing point, closing owner, and what counts as actual task completion**.

## 4. Cleanup matrix by exit path

| Scenario | Specific risk | Postcondition to prove |
| --- | --- | --- |
| Method returns normally | Child scope remains present on worker | Previous binding restored |
| Target throws exception | Cleanup lines after `proceed` skipped | Close runs in `finally`; original exception preserved |
| Before/setup throws error | Partial context installed before `try` | Everything installed successfully is cleaned up |
| Child scope closes | Unconditional `remove` deletes parent | Parent context restored |
| Advice logs on close failure | Secondary error masks root cause | Explicit error policy and separate logging path |
| Task canceled before running | No scope opened on worker | No bogus cleanup on a thread not owning a scope |
| Task starts then gets interrupted | Exit may be delayed or deferred | Cleanup matches actual unwind path with deadline monitoring |
| Worker is reused | Request B reads A's context | Test task B on the exact same worker after A |

Unlike a data race between two threads writing one shared variable, **stale context** is a temporal bug on *the same worker*: the prior request ended yet the binding stayed behind. Tests must mirror that exact mechanism.

## 5. Distinguishing removing a binding from setting null

`ThreadLocal.get()`, `set(...)`, and `remove()` operate on the **current thread's** binding. These two operations must not be treated as identical:

```java
// Illustrative snippet; LOCAL is assumed to be declared.
LOCAL.set(null); // Still stores a null value in ThreadLocal.
LOCAL.remove();  // Removes the current binding.
```

With `ThreadLocal.withInitial(supplier)`, after `remove()`, a subsequent `get()` can re-invoke the supplier to create an initial value; thus checking `get()==null` suffices only when using `new ThreadLocal<>()` with a default null initial value. If **`null`** itself is a valid business value and you need to distinguish "no binding", design an explicit representation or a scope abstraction storing prior presence state.

Never attempt cleanup from the calling thread just because a task finished: `remove()` on the main thread does not clear an executor worker's binding. Scopes must be closed **on the exact thread where the binding was installed**.

## 6. Place cleanup closest to context installation

A design easier to prove right than splitting `before=set` and `afterReturning=remove` is creating a **scope with clear ownership**. Synchronous pattern:

```java
// Illustrative code, not a standalone program.
Context previous = CURRENT.get();
CURRENT.set(context);
try {
    return proceed();
} finally {
    if (previous == null) CURRENT.remove();
    else CURRENT.set(previous);
}
```

This pattern holds when `null` means "no previous context"; if `ThreadLocal` uses an initializer or `null` is a meaningful state, the scope manager must store full restoration state. The key point is that **each installation owns its restoration** and no return or exception path can bypass cleanup.

If preparation involves multiple failable steps, do not put all setup before the guarded block hoping to clean up at the end. Every opened resource/binding must be guarded from the moment it succeeds.

## 7. Root scope differs from nested scope in postcondition

A `Root scope` is created when no context exists yet. Exiting root must remove the binding created by root.

A `Nested scope` temporarily replaces context A with B. When B exits, **A must still be present**:

```text
before root: none
  root enter: A
    child enter: B
    child close: A
  root close: none
```

A scope manager can record `previous`, enforce LIFO closing order, and prevent double-close or closing from another thread. Always calling `remove()` is insufficient because child wipes out parent; yet leaving B bound when parent resumes is also broken.

For nested AOP calls, test the full sequence **A → B → A → none**, not just "B sees B" while active.

## 8. Ownership rules: who sets, who only reads?

If Trace, Audit, and Metrics all read one context, define a single **owner** that opens/closes the scope while consumers only read. If every consumer calls `remove()` when done, one consumer can wipe the context while others still need it.

```text
ContextOwner.enter(A)
    Trace.read(A)
    Audit.read(A)
    Metrics.read(A)
ContextOwner.close()  -> previous
```

A consumer wanting to add temporary information (such as a child span) can open its own child scope, yet must restore properly before returning control to the outer owner. Do not use a static flag or shared instance to track "current context", since data belongs per invocation and can run concurrently.

## 9. Lock in review criteria before the runnable examples

The following examples verify two distinct properties:

1. **Detecting the bug:** task A throws and leaves `ThreadLocal` behind; task B on the same worker reads A by mistake. Cleaning up afterward demonstrates why the bug can stay hidden if tested only on fresh threads.
2. **Preventing the bug:** scopes have enter/close, save `previous`, and close in `finally`; nested scopes and worker propagation use properly owned snapshots.

After running the examples, consider cleanup satisfactory only after verifying **post-scope state and the subsequent task**, in addition to business return values. This separates **cleanup contracts and leak prevention** from the prior lesson on `ThreadLocal`/thread pool concepts.

## 10. Java 17 Example #1 — demonstrating a ThreadLocal leak

The program intentionally lets task A omit cleanup and throw an exception. Task B runs on the **same worker thread** and reads A. B then cleans up; C opens a scope with `try/finally`; D confirms data is clean.

This is plain Java simulating a bug in advice/interceptors, **not code for an AOP weaver**.

Save file **`ThreadLocalLeakDemo.java`**:

~~~java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ThreadLocalLeakDemo {
    private static final ThreadLocal<String> REQUEST =
            new ThreadLocal<>();

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            var failed = executor.submit(() -> {
                REQUEST.set("REQ-A");
                System.out.println("[A] context=" + REQUEST.get());
                // Intentionally omit finally/remove to demonstrate the bug.
                throw new IllegalStateException("A failed");
            });

            try {
                failed.get();
            } catch (ExecutionException error) {
                System.out.println("[main] A failed: "
                        + error.getCause().getMessage());
            }

            executor.submit(() -> {
                System.out.println("[B] stale=" + REQUEST.get());
                REQUEST.remove();
                System.out.println("[B] cleaned=" + REQUEST.get());
            }).get();

            executor.submit(() -> {
                REQUEST.set("REQ-C");
                try {
                    System.out.println("[C] active=" + REQUEST.get());
                } finally {
                    REQUEST.remove();
                    System.out.println("[C] cleaned=" + REQUEST.get());
                }
            }).get();

            executor.submit(() -> {
                System.out.println("[D] context=" + REQUEST.get());
            }).get();
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Run with JDK 17:

~~~bash
javac ThreadLocalLeakDemo.java
java ThreadLocalLeakDemo
~~~

**Stdout:**

~~~text
[A] context=REQ-A
[main] A failed: A failed
[B] stale=REQ-A
[B] cleaned=null
[C] active=REQ-C
[C] cleaned=null
[D] context=null
~~~

### 10.1. Why did B receive A?

The single-thread executor uses one worker for sequential tasks. A left `REQUEST` on the worker, even though A's `Future` failed. B read from that exact worker and saw the stale value.

A larger thread pool can make the bug **non-deterministic** when task B lands on a different worker; that does not make a cleanup-less design safe.

### 10.2. Main cannot clean up for the worker

`failed.get` runs on the main thread, while `REQUEST.set` ran on the worker thread. If `main` calls `REQUEST.remove`, it removes `main`'s entry, **not the worker's entry**.

Every thread-local binding must be cleared on the thread owning it, or the system must use another model with an explicit lifecycle.

### 10.3. Why is D clean?

B called `remove` on the worker, C opened and closed on the same worker with `finally`, and D verified `get` is `null`. **Negative tests after scope exit** matter just as much as positive tests while a scope is active.

## 11. Why before/after-returning is not always enough

A design:

~~~text
before advice: set context
after-returning advice: remove context
~~~

cleans up on normal return yet misses exceptional exits when the second advice runs only when no error occurs.

Safer is an around advice owning both enter and exit, or an after/finally mechanism whose semantics are guaranteed by the tool. Never pair a before on one join point with an after on a different point unless their lifecycles align strictly.

When multiple aspects coordinate, precedence also affects enter/close order. The context owner must wrap the consumers it serves.

## 12. Scope object in Java

A scope API can enable:

~~~text
scope = enter(newContext)
try:
    execute action
finally:
    scope.close()
~~~

In Java, **`AutoCloseable`** and `try-with-resources` close scopes on both normal and exceptional exits.

A scope should track:

- **`previous`:** binding prior to entry.
- **`installed`:** newly installed binding.
- **`owner thread`:** thread that opened it.
- **`closed`:** prevents duplicate closing.
- **`LIFO`:** prevents closing outer before inner.

A scope must not be handed across to another thread to close. Calling `ThreadLocal.remove` on another thread does not clean the owner's entry and can corrupt the closing thread's own context.

## 13. Java 17 Example #2 — nested scopes and async propagation

This example uses an immutable record as `Context`, a `Scope` enforcing ownership and restoration, and an executor worker.

**This is plain Java illustrating request-context lifecycle; there is no automatic weaving.**

Save **`ContextScopeDemo.java`**:

~~~java
import java.util.Objects;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class ContextScopeDemo {
    record Context(String requestId, String actor) {}

    private static final ThreadLocal<Context> CURRENT =
            new ThreadLocal<>();

    static String label() {
        Context c = CURRENT.get();
        return c == null ? "none" : c.requestId() + "/" + c.actor();
    }

    static Scope enter(Context value) {
        return new Scope(value);
    }

    static final class Scope implements AutoCloseable {
        private final Thread owner;
        private final Context previous;
        private final Context installed;
        private boolean closed;

        Scope(Context value) {
            owner = Thread.currentThread();
            previous = CURRENT.get();
            installed = Objects.requireNonNull(value);
            CURRENT.set(installed);
        }

        @Override
        public void close() {
            if (Thread.currentThread() != owner) {
                throw new IllegalStateException("wrong thread");
            }
            if (closed) {
                throw new IllegalStateException("already closed");
            }
            if (CURRENT.get() != installed) {
                throw new IllegalStateException("close out of order");
            }
            closed = true;
            if (previous == null) {
                CURRENT.remove();
            } else {
                CURRENT.set(previous);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            System.out.println("[main] before=" + label());
            try (Scope outer = enter(new Context("R-1", "alice"))) {
                System.out.println("[outer] context=" + label());

                try (Scope inner = enter(
                        new Context("R-1-child", "service"))) {
                    System.out.println("[inner] context=" + label());
                }
                System.out.println("[outer] restored=" + label());

                Context snapshot = CURRENT.get();
                Future<?> task = executor.submit(() -> {
                    System.out.println("[worker] before=" + label());
                    try (Scope workerScope = enter(snapshot)) {
                        System.out.println("[worker] inside=" + label());
                    }
                    System.out.println("[worker] after=" + label());
                });
                task.get();
            }
            System.out.println("[main] after=" + label());
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Compile and run:

~~~bash
javac ContextScopeDemo.java
java ContextScopeDemo
~~~

**Stdout:**

~~~text
[main] before=none
[outer] context=R-1/alice
[inner] context=R-1-child/service
[outer] restored=R-1/alice
[worker] before=none
[worker] inside=R-1/alice
[worker] after=none
[main] after=none
~~~

### 13.1. Inner must restore outer

When `outer` enters, `previous` is `null`. When `inner` enters, `previous` is `Context("R-1", "alice")`. When `inner` closes, it restores `previous`. After `outer` closes, since outer's `previous` is `null`, it calls `remove`.

If `inner` always called `remove`, `outer` would lose its binding even though outer's scope had not ended.

### 13.2. Worker does not automatically receive ThreadLocal from main

Context from `main` is captured as an immutable record and **explicitly passed into the lambda**. The worker enters and closes on its own thread. That does not mean a `ThreadLocal` value is shared between two threads.

The snapshot in the example includes `actor` for illustration. In production, pass **only minimal permitted and required fields**, rather than propagating user identity to every background task by default.

### 13.3. Why check thread owner and close order?

If closed on another thread, `ThreadLocal.remove` affects that thread instead of the owner. Checking `owner` catches bugs early.

If `outer` closes before `inner`, state is restored incorrectly; checking `installed` identity catches out-of-order closes in these cases. Even though the scope mechanism detects errors, real code must still **open and close in proper order** to stay correct.

## 14. Async propagation does not happen automatically

A logical request can pass through:

~~~text
Thread T1: request starts
    install context A
    submit task
    close context A on T1

Thread T2: runs task
    install appropriate snapshot
    do work
    close snapshot on T2

Thread T3: runs completion callback
    install approved snapshot
    handle completion
    close on T3
~~~

Never keep T1's context open waiting for the async task to finish: T1 may already have returned to the pool and started request B.

Each **execution boundary on each thread** needs its own scope. A logical request's lifetime can exceed any single thread-local binding.

## 15. Returning a Future does not mean the task finished

An around advice wrapping a method returning `CompletableFuture` can run `finally` immediately after returning the handle. Actual work continues afterward and can fail on a different thread.

Therefore:

- **Method return** scope differs from **future completion** scope.
- If a callback needs context, it must receive an authorized snapshot and manage its own scope.
- Success, failure, timeout, and cancellation callbacks all need context policies.
- Never assume a callback runs on a specific thread.
- Post-completion context must be cleared on the thread where the callback actually executes.

`ThreadLocal` is just one way to hold ambient context on a call stack, not an automatic propagation mechanism across every async style.

## 16. Cancellation, interruption, and timeouts

A task may be canceled or interrupted. If it already entered a scope and subsequently hits `finally`, cleanup runs. However, **canceling does not guarantee the task stops immediately**.

Possibilities to analyze:

- Task has not started yet: no worker scope was opened.
- Task is running and responds to interruption: `finally` can clean up.
- Task is blocked in I/O and unresponsive: scope remains open until it unwinds.
- Caller times out and stops waiting: worker may keep running.
- Callback receiving cancellation: needs its own scope if it reads context.

The caller calling `remove` on its own thread **cannot clear** another worker's `ThreadLocal` entry. Canceling work and clearing bindings are two distinct responsibilities.

## 17. Be careful with InheritableThreadLocal

**`InheritableThreadLocal`** initializes a value for a child thread when the child thread is created. However, dispatching a request to a **thread pool with pre-existing workers** does not create a new child thread for that request.

Thus `InheritableThreadLocal` cannot serve as a default **per-task context propagation** solution.

Moreover, inherited values may not share the logical request's lifecycle, and developers may confuse data copied at thread creation with the latest current context.

Proper design must examine **when threads are created, when tasks are dispatched, and when scopes close**.

## 18. Memory leaks from ThreadLocal values

A context can retain substantial data:

~~~text
Worker thread
   |
   ThreadLocal entry
      |
      RequestContext
         |
         +-- payload
         +-- user profile
         +-- buffers
~~~

If workers are long-lived, unremoved entries can keep an entire object graph alive past the request.

In common Java implementations, `ThreadLocalMap` uses weak keys yet still holds values strongly while entries remain uncollected. Even if the `ThreadLocal` key is no longer referenced, the value is not necessarily reclaimed immediately.

Hence **timely `remove`** both prevents logical leaks and curbs memory retention. Even a small `requestId` still needs cleanup because it corrupts logs, despite small memory impact.

## 19. Shared context ownership across multiple aspects

For example, three aspects share a context:

~~~text
ContextOwner
    Trace reads
    Audit reads
    Metrics reads
ContextOwner closes
~~~

If Metrics calls `remove`, Trace/Audit downstream may no longer see the context.

Define the owner:

1. Who creates the context?
2. Who is permitted to read?
3. Who is allowed to open child scopes?
4. Where must child scopes restore to?
5. Who closes the root scope?
6. When has the final consumer finished?
7. Are there async boundaries needing snapshots?

Precedence among around advice can decide which policy wraps outermost; ordering must rely on **AOP tool guarantees**, not class names or file positions.

## 20. Retry and multiple proceeds

An around advice may invoke its continuation multiple times if the mechanism permits. If the context owner sits outside Retry:

~~~text
ContextOwner enter A
   Retry
      attempt 1
      attempt 2
ContextOwner close A
~~~

Both attempts share the request context. If a scope opens inside each attempt, each attempt can hold sub-context yet must close independently.

Never put cleanup somewhere called **only once** if multiple scopes were opened across attempts. Design must guarantee **every enter has exactly one close** and a clear data owner.

## 21. Exceptions in cleanup can mask the original error

Original code may throw exception `E`, while advice cleanup throws `F` in `finally`, leaving the caller seeing `F` instead of `E`.

`ThreadLocal.remove` itself is simple; risk rises when cleanup also calls loggers, serializers, remote sinks, or resource closers.

A context scope should have a **minimal, testable close path**. If closing complex resources is required, apply an appropriate primary/suppressed exception policy so the business root cause is not lost.

If a scope detects closing on the wrong thread or out of LIFO order, that is an API misuse bug to investigate; do not swallow it silently just to keep logs clean.

## 22. Do not dump sensitive data into ambient context casually

If context contains `actor` or `tenant`, branch B accidentally reading A creates an information-isolation incident.

You must:

- Install only actor/tenant authenticated at a trusted boundary.
- Never use a self-declared `requestId` as access authorization.
- Limit fields propagated across async boundaries.
- Use immutable snapshots rather than sharing mutable maps arbitrarily.
- Avoid holding raw tokens, cookies, or payloads when unnecessary.
- Never log full context with `toString` in every advice.
- Define policy when `currentContext` is missing.

**Missing context** must never be worked around by reading stale context from a prior request.

## 23. Diagnostic logging context also needs cleanup

Logging frameworks may offer a diagnostic context to attach `requestId` or `traceId` to logs. When backed by thread-local storage, thread reuse bugs cause B's logs to carry A's ID.

An aspect managing logging context should:

- Open the binding at the chosen boundary.
- Add only required metadata.
- Let authorized consumers read it.
- Restore previous or remove upon leaving scope.
- Clean up on exception paths too.
- Propagate selective snapshots to async tasks.
- Never assume the logger automatically manages request lifecycles.

Do not assume every logging library shares the same API or storage mechanism; this is a general principle of **scope and ownership**.

## 24. Unit tests must include negative cases

Testing only:

~~~text
Inside request A: context=A
~~~

does not prove cleanup.

You must test:

~~~text
After A: context=none or previous
B on the same worker: does not see A
~~~

Minimum test cases:

| Case | Expectation |
|---|---|
| A completes normally | Entry A is cleared |
| A throws `RuntimeException` | `finally` still cleans up on scope exit |
| Inner scope B ends | Previous A is restored |
| Root scope ends | A no longer remains |
| Request B runs on same worker after A | B does not see A |
| Two parallel threads | Entries do not mix |
| Worker task completes exceptionally | Worker scope is closed |
| Callback runs on executor | Context enters and cleans up in the right place |
| Cancellation/timeout | Does not assume caller can clean worker |
| Scope closed on wrong thread | Ownership error detected |
| Scope closed out of order | Does not silently corrupt context |
| Outer advice short-circuits | Leaves no orphaned context |
| Retry across multiple attempts | Scope is neither under- nor over-closed |
| Missing context | Follows contract without reading stale data |
| Context holding large object | Not retained unintentionally |

An executor with **one worker thread** reliably exposes leaks. With multiple workers, B landing on another thread can hide the bug.

## 25. Diagnostic workflow when B's logs show A's ID

1. Identify where `requestId` data is stored.
2. Distinguish `ThreadLocal` from global/static and per-target aspect state.
3. Identify which threads perform `set` and `get`.
4. Check whether an executor reuses threads.
5. Identify which advice owns opening the context.
6. Check all exit paths out of the scope.
7. Verify `finally`, `try-with-resources`, or after/finally semantics.
8. Check whether nested advice restores `previous` or merely calls `remove`.
9. Check whether any handler removes another owner's context.
10. Verify whether context is intentionally propagated across executors.
11. Check success/failure/timeout/cancel callbacks.
12. Check for `InheritableThreadLocal` usage.
13. Check for stale values or values retaining large object graphs.
14. Write a test running two requests on the same single-thread executor.
15. Fix at the **scope owner**, rather than sprinkling arbitrary `remove` calls in every consumer.

Never fix the symptom merely by renaming the correlation ID in logs. If the binding still leaks, other consumers will still read wrong data.

## 26. Common mistakes

**Mistake 1: calling `set` without `remove`.** Thread pools retain A's context for B.

**Mistake 2: cleaning up only on normal return.** Exceptional paths leave stale entries behind.

**Mistake 3: nested scope only calls `remove`.** Wipes out parent context.

**Mistake 4: closing `Scope` on another thread.** Cleans the wrong thread while the owner still leaks.

**Mistake 5: singleton aspect field storing current actor.** Multiple invocations share one field.

**Mistake 6: using per-target state as request scope.** The same `Service` target handles many requests.

**Mistake 7: assuming `ThreadLocal` propagates automatically across executors.** Workers do not necessarily have context.

**Mistake 8: using `InheritableThreadLocal` with thread pools as per-task scope.** Values can be stale.

**Mistake 9: callbacks failing to open/close scopes.** Context leaks after completion.

**Mistake 10: caller calling `remove` on behalf of worker.** Only clears the caller thread's entry.

**Mistake 11: propagating unfiltered raw context.** Leaks data and extends object lifetimes.

**Mistake 12: cleanup logger throwing and masking original error.** Must design an error contract.

**Mistake 13: testing context only inside the request.** Fails to catch leftover data after the request.

**Mistake 14: treating context as access authorization.** Unverified actors can be misused.

## 27. When should context be passed explicitly?

In complex async chains, explicit parameters can be chosen:

~~~text
process(Context ctx, Input input)
  -> validate(ctx, input)
  -> submitAsync(ctx, input)
~~~

The advantage is clarity on where data goes, easy testing, and minimal ambient state reliance. The downside is threading parameters through multiple layers.

`ThreadLocal` can be convenient in synchronous call stacks when scopes are strictly opened and closed; explicit context can fit when a logical request hops across multiple executors.

No mechanism wins everywhere. Base the choice on **execution model, concurrency, security, and lifecycle ownership**.

## 28. Checklist for designing context-managing advice

- [ ] Identify the actual logical request boundary.
- [ ] Install only authorized and necessary data.
- [ ] Have a single owner responsible for enter/close.
- [ ] Define root-remove and nested-restore rules.
- [ ] Use `finally` or a scope with guaranteed cleanup at the boundary.
- [ ] Never close a `ThreadLocal` scope from another thread.
- [ ] Never use shared mutable static `currentRequest`.
- [ ] Never treat per-target aspect state as per-request.
- [ ] Never assume `ThreadLocal` propagates automatically to executors.
- [ ] Pass vetted snapshots across async boundaries.
- [ ] Workers/callbacks enter and close scopes on the executing thread.
- [ ] Test exception, retry, and short-circuit paths.
- [ ] Distinguish cancellation/timeout from cleanup.
- [ ] Never let cleanup mask business errors outside contract.
- [ ] Include tests on thread pool reuse.
- [ ] Verify context after a request contains no data from prior requests.
- [ ] Never treat untrusted `requestId` or `actor` as authorization.

## 29. Self-check exercises

### Question 1: ThreadLocal and thread pools

A sets context, throws an error, and forgets cleanup. B runs afterward on the same worker thread. Can B read A?

**Answer:** Yes. `ThreadLocal` binds to the thread, not the `Future` or request.

### Question 2: Main cleaning up for worker

Main calls `ThreadLocal.remove` after A's `Future` fails. Is the worker's entry guaranteed to be cleared?

**Answer:** No. `remove` affects only the calling thread's entry.

### Question 3: Nested scope

A enters, B enters, and then B calls `remove`. Does A still have context A?

**Answer:** No, if B did not restore `previous`. Nested scopes must restore A.

### Question 4: Per-target and per-request

A shared `Service` target serves A and B. Does a per-target aspect instance automatically hold separate per-request context?

**Answer:** No. Target state can live across many requests.

### Question 5: Incomplete Future

A method returns `CompletableFuture`, and around advice closes context when the method returns. The future later completes on another thread. Does the callback automatically see the initial context?

**Answer:** Not guaranteed. The callback needs dedicated scope/context propagation.

### Question 6: InheritableThreadLocal

Does using `InheritableThreadLocal` automatically transfer each task's current context to thread pool workers?

**Answer:** No. Inheritance occurs at thread creation, not on every task submission.

### Question 7: Cancellation

Caller times out and closes caller's scope. Worker keeps running. Is the worker's context already clean?

**Answer:** Not necessarily. The worker must clean up its own scope when it actually exits.

### Question 8: Scope owner

Audit only reads context created by Tracing. Should Audit call `remove` after finishing its write?

**Answer:** No. The context owner must manage scope closing; read-only consumers must not delete it.

### Question 9: Finally and exceptions

Original code throws `IOException`, and cleanup logger in `finally` throws `RuntimeException`. Is there a risk of masking `IOException`?

**Answer:** Yes. Keep cleanup simple and establish an explicit error policy.

### Question 10: Minimum testing

Is checking that `requestId` equals A inside request A sufficient?

**Answer:** No. You must verify it is clean after A, and that request B on the same thread does not see A.

## 30. Summary

**Context cleanup to prevent cross-request leaks** is a distinct lifecycle responsibility, not automatically fulfilled just because advice can read and write request metadata.

Principles to remember:

- **`ThreadLocal` is thread-scoped, not request-scoped**.
- **Thread pool reuse** lets prior request data persist into later requests if cleanup is missed.
- **Every enter needs one close**; root scopes remove, nested scopes restore `previous`.
- **Only the owner closes the scope**; consumers must not clear another's context.
- **Another thread cannot clear the owner's binding with `ThreadLocal.remove`**.
- **Async tasks and callbacks** must have their own scopes and deliberate propagation.
- **Immutable, minimal, trusted context** reduces the risk of improper sharing.
- **Per-target state and singleton aspect fields** are unsuitable for current-request data.
- **`finally` does not replace full cancellation/deadline management**, and cleanup also needs an error contract.
- **Negative tests on the same worker after a request** are what prove state no longer leaks.

**Core question for every context-managing advice:** *Who opens this scope, which thread/execution boundary does it belong to, and who ensures the exact right data is restored or cleared before another request reuses that environment?*
