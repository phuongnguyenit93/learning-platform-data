# Inheriting Bindings via StructuredTaskScope and Cross-Thread Propagation Limits

> **Module:** `JAVA_VERSION_JAVA24` · **Chapter:** Scoped Values.
>
> **Objective:** understand why a `ScopedValue` binding is tied to a thread's *dynamic scope*, when `StructuredTaskScope.fork(...)` lets a child thread inherit bindings, why independent threads do not inherit by default, and how to use the API correctly on JDK 24 as well as newer versions.

**Key takeaway:** `ScopedValue` lets you pass **read-only bound context** across function calls without adding a parameter to every method signature. Normal bindings are **per-thread**, bounded in duration to the `ScopedValue.where(KEY, value).run(...)` or `.call(...)` call. A new thread created via `StructuredTaskScope.fork(...)` inherits the bindings that the scope **captured when the scope was opened**, provided the scope structure is valid. **There is no automatic propagation rule for the same binding** across `new Thread(...)`, `Thread.ofVirtual().start(...)`, `ExecutorService.submit(...)`, or arbitrary asynchronous tasks.

## 1. Choosing Documentation for the Exact JDK Version

| Version | `ScopedValue` | `StructuredTaskScope` | Consequence When Writing Code |
| --- | --- | --- | --- |
| **JDK 24** | **JEP 487 — fourth preview** | **JEP 499 — fourth preview** | Use `--enable-preview` when compiling/running; create scope via `new StructuredTaskScope<T>()` |
| **JDK 25** | **JEP 506 — standard** | **JEP 505 — fifth preview** | `ScopedValue` needs no preview; `StructuredTaskScope.open()` still requires preview |
| **JDK 26** | **Standard** | **JEP 525 — sixth preview** | `ScopedValue` is stable; must use the exact Structured Concurrency 26 preview API |
| **JDK 27** | **Standard** | **JEP 533 — seventh preview** | `StructuredTaskScope.open()` follows the 27 API; preview still required if using scopes |

This table reflects JDKs **released as of November 29, 2026**. Proposed standardization of Structured Concurrency in a future JDK does not make the JDK 24 preview API an immutable contract. When upgrading JDKs, verify **both APIs** and recompile code using preview features instead of trying to load preview bytecode from older releases.

In particular, examples using `ScopedValue.runWhere(...)` or `ScopedValue.callWhere(...)` in older articles are no longer valid: those two helpers were removed from the API by the JDK 24 stage. The syntax to use on JDK 24 and today is `ScopedValue.where(KEY, value).run(...)` or `.call(...)`.

## 2. A Binding Is a Per-Thread and Dynamic-Scope Relationship

Suppose a request carries `requestId` and `tenantId`. Instead of passing both values through every layer `controller → service → repository`, we use one context key:

```java
record RequestContext(String requestId, String tenantId) {}

private static final ScopedValue<RequestContext> CONTEXT =
        ScopedValue.newInstance();
```

Inside a method:

```java
RequestContext context = new RequestContext("req-123", "tenant-A");

ScopedValue.where(CONTEXT, context).run(() -> {
    service();
    // Along the call flow service() -> repository(), CONTEXT.get()
    // returns context unless rebound in an inner scope.
});
```

The binding's scope is **dynamic**: it starts when the operation runs inside `run/call`, remains active across synchronous method calls, and ends when the operation returns or throws an exception. Afterward, the binding is restored to the previous binding or to unbound.

```text
Request-handling thread
    |
    | CONTEXT is not bound yet
    v
ScopedValue.where(CONTEXT, ctx).call/run(...)
    |
    +-- service() ----------------> CONTEXT.get() == ctx
    |       |
    |       +-- repository() -----> CONTEXT.get() == ctx
    |
    +-- operation completes or throws exception
    v
CONTEXT returns to unbound or outer binding
```

**This is not a global field storing a shared value.** The `ScopedValue` object (key) is usually `private static final`, but the value is looked up according to **the running thread's binding**. Two requests on two threads can use the same `CONTEXT` yet read two separate values.

### 2.1. Example Checking Binding, Unbound, and Rebinding

This code uses only `ScopedValue` (not `StructuredTaskScope`), so it runs with preview on JDK 24 and directly starting in JDK 25:

```java
public class BindingLifecycle {
    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        System.out.println(REQUEST.isBound()); // false

        ScopedValue.where(REQUEST, "outer").run(() -> {
            System.out.println(REQUEST.get()); // outer

            ScopedValue.where(REQUEST, "inner").run(() -> {
                System.out.println(REQUEST.get()); // inner
            });

            System.out.println(REQUEST.get()); // outer
        });

        System.out.println(REQUEST.isBound()); // false
    }
}
```

When unbound, `REQUEST.get()` throws `NoSuchElementException`. Check `isBound()`, use `orElse(...)`, or design the API to require a request context rather than reading unconditionally on a thread that may have no binding.

**Do not confuse rebinding with mutation:** `where` creates a new binding in the inner scope; it **does not reassign the key** and does not mutate the value bound in the outer scope. If the value is a mutable object, that object itself **can still be mutated**; `ScopedValue` does not make objects immutable.

## 3. Inheritance via StructuredTaskScope: Conditions and Mechanism

A `StructuredTaskScope` wraps subtasks in a **structured lifecycle**:

1. The parent thread creates a binding region using `ScopedValue.where(...).call(...)`.
2. **Inside the binding region**, the parent opens `StructuredTaskScope`; at this moment the scope **captures** current bindings.
3. The parent calls `scope.fork(task)`; the thread executing the subtask **inherits** the captured bindings, provided the bindings at fork time match those when the scope was created.
4. The parent calls `scope.join()` to wait; handle results/failures according to the JDK version's API.
5. The parent closes the scope **before exiting** `where(...).call/run(...)`, guaranteeing subtasks finish before the parent binding is torn down.

```text
Parent thread
│
├── where(CONTEXT, ctx).call(...)
│   │  parent's binding = ctx
│   │
│   ├── open StructuredTaskScope
│   │      capture binding: CONTEXT -> ctx
│   │
│   ├── fork(child A) ───────> Thread A: CONTEXT.get() == ctx
│   ├── fork(child B) ───────> Thread B: CONTEXT.get() == ctx
│   │
│   ├── join() / retrieve results
│   └── close scope (ensure no subtasks are still running)
│
└── call() ends: parent's binding is removed/restored
```

This is a **controlled exception** to the per-thread nature of bindings: child threads within the structure receive the corresponding bindings, rather than every thread spawned while the parent holds a binding receiving it.

## 4. Complete Example for JDK 24: Forking with Inherited Request Context

**File:** `ScopedValueInheritance24.java`. The example uses an immutable `record` context, two subtasks running on the scope's default virtual threads, and the parent collecting results after `join()`.

```java
import java.util.concurrent.StructuredTaskScope;

public class ScopedValueInheritance24 {
    record RequestContext(String requestId, String tenantId) {}

    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    static String loadProfile() {
        RequestContext ctx = CONTEXT.get();
        return "profile@" + ctx.tenantId()
                + " [" + ctx.requestId() + "]";
    }

    static String loadOrders() {
        RequestContext ctx = CONTEXT.get();
        return "orders@" + ctx.tenantId()
                + " [" + ctx.requestId() + "]";
    }

    static String handle(RequestContext request) throws Exception {
        return ScopedValue.where(CONTEXT, request).call(() -> {
            // Scope is created inside the binding region.
            try (var scope = new StructuredTaskScope<String>()) {
                var profile = scope.fork(
                        ScopedValueInheritance24::loadProfile);
                var orders = scope.fork(
                        ScopedValueInheritance24::loadOrders);

                scope.join(); // Wait for subtasks.
                return profile.get() + " | " + orders.get();
            } // close before CONTEXT is unbound.
        });
    }

    public static void main(String[] args) throws Exception {
        var request = new RequestContext("req-42", "tenant-A");
        System.out.println(handle(request));
        System.out.println("Parent still bound? " + CONTEXT.isBound());
    }
}
```

Expected output:

```text
profile@tenant-A [req-42] | orders@tenant-A [req-42]
Parent still bound? false
```

Compile and run **using JDK 24 itself**:

```bash
java --version
javac --enable-preview --release 24 ScopedValueInheritance24.java
java --enable-preview ScopedValueInheritance24
```

**Why this works:**

- Both subtasks see `CONTEXT.get()` because they were created **by `scope.fork`**, not because they use virtual threads in general.
- `RequestContext` has immutable `String` components; both subtasks only read data, requiring no lock to synchronize the context itself.
- `scope.join()` and `close()` keep subtasks within the binding's lifetime.
- `CONTEXT.isBound()` on the parent after `call` is `false` in this example because there was no outer binding beforehand.
- In real applications, `Subtask.get()` results should only be retrieved after the scope has joined and the subtask succeeded; the illustrative code uses two simple methods that do not throw.

**Important when upgrading:** the `new StructuredTaskScope<String>()` syntax is a **JDK 24 preview** API and should not be copied verbatim into source targeting JDK 25–27. Binding inheritance remains, while the scope creation API, join policies, and error handling changed.

## 5. Capture Timing and Matching Rules at Fork Time

The `StructuredTaskScope` specification states that **bindings are captured when the scope is opened**, not each time a task calls `get()`. When the parent calls `fork()`, the current bindings must **match** the captured bindings.

| Operation | Valid for inheriting context? | Why |
| --- | --- | --- |
| `where(CTX, a)` → open scope → `fork` | Yes | Scope captures `CTX = a` |
| `where(CTX, a)` → open scope → `fork` multiple times | Yes | Child threads all inherit the captured context |
| Open scope when `CTX` is unbound → then `where(CTX, a)` → `fork` | **No** | Binding at fork time differs from binding when scope opened |
| Open scope under `CTX = a` → temporarily rebind `CTX = b` → parent calls `fork` | **No** | Binding at fork does not match the snapshot at scope open |
| Subtask inherits `a`, privately rebinds `b` in a child call | Yes | Rebinding is confined to the subtask's own dynamic scope |
| Parent ends binding before closing scope containing subtasks | **Structure violation** | Fails to preserve lifetime; runtime detects structure violation |

Across preview versions of Structured Concurrency, a mismatch at `fork` can lead to `StructureViolationException`; do not write code depending on a specific exception type if porting to another preview JDK without checking that release's API. This is a safeguard: it prevents a subtask from referencing a binding that the owner has already removed while the subtask is still running.

### 5.1. Rebinding in a Subtask Does Not Alter the Parent

Isolated example inside a `ScopedValue.where(KEY, "parent").call(...)` with a `StructuredTaskScope` opened there:

```java
var child = scope.fork(() -> {
    String inherited = KEY.get(); // "parent"

    String temporary = ScopedValue.where(KEY, "child").call(
            () -> KEY.get());    // "child"

    String restored = KEY.get(); // "parent"
    return inherited + "/" + temporary + "/" + restored;
});
```

The example is only **a snippet** inside an already-open scope (not a standalone compilable file). The `"child"` binding is active only during the child thread's `call`; the parent and sibling subtasks still see `"parent"`. If that subtask opens a new nested child scope **while rebound**, subtasks of that child scope can inherit the inner binding by the same rules.

## 6. Propagation Limits Across Independent Threads

**A `ScopedValue` bound on thread A does not automatically become bound on thread B.** Creating thread B with a virtual thread builder, platform thread builder, `new Thread`, an executor, `CompletableFuture`, or an arbitrary async callback does not establish a `ScopedValue` inheritance relationship like `StructuredTaskScope.fork`.

Example **using the standard JDK 25+ API** (on JDK 24 use the same source with preview enabled for `ScopedValue`):

```java
public class NoImplicitInheritance {
    private static final ScopedValue<String> TRACE =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(TRACE, "trace-123").run(() -> {
            System.out.println("Parent: " + TRACE.get());

            Thread child = Thread.ofVirtual().start(() -> {
                System.out.println("Child bound? " + TRACE.isBound());
            });

            try {
                child.join();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new RuntimeException(e);
            }
        });
    }
}
```

Output:

```text
Parent: trace-123
Child bound? false
```

This example requires **`Thread.ofVirtual()` from JDK 21** and `ScopedValue` from JDK 24 preview / JDK 25 standard. Calling `join()` on the child thread **does not enable inheritance**: it merely waits for completion. The prerequisite for structured inheritance is opening the scope and calling `fork` as defined by the API.

### 6.1. `InheritableThreadLocal` Is Not Like `ScopedValue`

`InheritableThreadLocal` is a different Java mechanism that can copy certain values when creating a new thread according to its own rules. It **does not** make `ScopedValue` auto-inherit; you cannot swap `InheritableThreadLocal` for `ScopedValue` and expect identical propagation.

In particular, executors can reuse worker threads, making reliance on thread creation for context propagation incorrect or inconsistent. For request context, design an explicit data path rather than depending on which thread a task is scheduled onto.

## 7. If You Must Use ExecutorService: Pass Context Explicitly

Sometimes an API does not yet support structured concurrency, or callbacks are managed by an external library. In this case, **capture the context value** on the current thread, then **rebind inside the task** on the executing thread.

```java
import java.util.concurrent.Executors;

public class ExplicitContextBridge {
    record Context(String traceId) {}

    private static final ScopedValue<Context> CURRENT =
            ScopedValue.newInstance();

    static String work() {
        return "handled " + CURRENT.get().traceId();
    }

    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            String result = ScopedValue.where(
                    CURRENT, new Context("trace-A")).call(() -> {

                // Capture the VALUE while the parent holds a binding.
                Context captured = CURRENT.get();

                // Rebind on the worker thread itself, not relying on thread inheritance.
                var future = executor.submit(() ->
                        ScopedValue.where(CURRENT, captured)
                                .call(ExplicitContextBridge::work));

                return future.get();
            });

            System.out.println(result); // handled trace-A
        }
    }
}
```

This code uses **standard Scoped Values on JDK 25+**; with JDK 24 it requires `--enable-preview`. This bridge pattern is useful for integration, yet **does not replace** structured concurrency: the parent must manage the `Future`, cancellation, timeouts, and task completion; you cannot expect automatic lifecycle closure alongside the dynamic scope.

To avoid confusion, distinguish two behaviors:

- **Automatic inheritance**: `StructuredTaskScope` captures bindings and applies them to subtasks forked by itself via `fork`.
- **Explicit passing**: code reads `CURRENT.get()` in the parent, holds a separate value, and creates a **new binding** inside the worker.

Do not use a bridge to send credentials, permissions, or tenant data to an untrusted worker merely because it is "convenient." Context must be validated per business rules, with shared keys/values restricted.

## 8. Current API Pattern on JDK 25–27: StructuredTaskScope.open()

Starting in JDK 25, `ScopedValue` is standardized under **JEP 506**. `StructuredTaskScope` itself remains preview through JDK 27, so examples interacting with it **still require `--enable-preview`**. In these releases, scope creation shifted to **`StructuredTaskScope.open()`**, rather than the JDK 24-style constructors.

Example targeting **JDK 27** (also illustrating the post-JDK 24 API shape; check exact details when using JDK 25/26):

```java
import java.util.concurrent.StructuredTaskScope;

public class ScopedInheritance27 {
    record Context(String requestId) {}

    private static final ScopedValue<Context> CURRENT =
            ScopedValue.newInstance();

    public static void main(String[] args) throws Exception {
        String result = ScopedValue.where(
                CURRENT, new Context("req-27")).call(() -> {

            try (var scope = StructuredTaskScope.open()) {
                var a = scope.fork(
                        () -> "A:" + CURRENT.get().requestId());
                var b = scope.fork(
                        () -> "B:" + CURRENT.get().requestId());

                scope.join();
                return a.get() + " " + b.get();
            }
        });

        System.out.println(result); // A:req-27 B:req-27
    }
}
```

Compile and run with **JDK 27** (do not use the JDK 24 compiler to compile this sample):

```bash
java --version
javac --enable-preview --release 27 ScopedInheritance27.java
java --enable-preview ScopedInheritance27
```

For code using only `ScopedValue.where(...).run/call(...)` **without `StructuredTaskScope` or other preview features**, JDK 25+ does not require `--enable-preview`.

**Example limitation:** the illustrative subtasks always succeed. A real application must select the `StructuredTaskScope` error policy and `Joiner` matching the **exact JDK** API and define behavior when a subtask fails, is cancelled, or times out. Avoid copying `Joiner`, exception, or `join()` examples verbatim between JDK 25, 26, and 27; the Structured Concurrency API is still preview, so several signatures have changed.

## 9. Why Structured Lifetime Matters More Than Copying a Value?

Suppose a request binds `CONTEXT`, spawns a subtask to read the database, and then the request returns. If the task outlives the request while still relying on the old context, the application can introduce problems:

- Tenant/request boundary bugs when a task uses context whose business validity has expired.
- Tasks continuing to use closed connections, transactions, tokens, or request objects.
- Difficulty handling failures and cancellation in lockstep with the parent request's lifecycle.
- Inability to reason clearly about when cleanup or clearing sensitive data occurs.

`StructuredTaskScope` confines child tasks to the scope's timespan: `join`, cancellation policies, and `close` keep the parent from exiting the binding region while subtasks belonging to the scope are still running. That is why Scoped Values pair especially well with **structured concurrency**, rather than merely because bindings can be copied quickly.

**However, scoped values do not enforce business deadlines:** if a subtask is unresponsive to interruption or I/O lacks timeouts, closing the scope may block for a long time. Configure I/O timeouts, manage cancellation, and pick the join policy for your target JDK. A lightweight binding does not replace safe task orchestration.

## 10. Sharing a Value Does Not Mean Sharing a Mutable Object Safely

When a subtask inherits `ScopedValue<Context>`, it receives access to **the same bound value reference**, not a per-thread deep copy of the object.

Use an immutable context:

```java
record RequestContext(String requestId, String tenantId) {}

private static final ScopedValue<RequestContext> CONTEXT =
        ScopedValue.newInstance();
```

Think carefully if the value is:

```java
// Warning: a shared mutable List can still suffer data races.
ScopedValue<java.util.List<String>> SHARED =
        ScopedValue.newInstance();
```

If subtasks concurrently call `SHARED.get().add(...)` on an `ArrayList`, `ScopedValue` **does not** make that operation thread-safe. Use immutable data, synchronize access, or let each subtask hold its own data and merge results through the scope.

**Note:** `record` does not provide *deep immutability* on its own. If a record contains a `List`, `Map`, `byte[]`, or mutable type, apply defensive copies or immutable structures as required by the system.

### 10.1. A Key Is a Capability, Not an Authentication Mechanism

Keep keys `private static final` to restrict which code can call `get()`; only methods with access to the key can read the binding. Yet `ScopedValue` **does not validate tokens, tenant permissions, or information-sharing safety**. A poorly packaged value or one explicitly passed to untrusted code can still leak.

If context is used for auditing, tracing, or tenant routing, authenticate the request and authorize at appropriate boundaries; do not treat `CURRENT.get()` alone as proof of authorization.

## 11. Practical Comparison with ThreadLocal

| Criterion | `ScopedValue` | `ThreadLocal` |
| --- | --- | --- |
| Passing context across synchronous methods | Yes, from the binding in the dynamic scope | Yes |
| Replacing an existing binding | Rebinding in a nested scope, auto-reverts | `set` mutates value and requires explicit cleanup |
| Lifespan | Bounded to `run/call` (or structured child scopes) | Can live on the thread indefinitely unless `remove()` is called |
| Ordinary new threads | **Not automatically inherited** | `ThreadLocal` is also normally not inherited |
| Child threads via `StructuredTaskScope.fork` | Inherits bindings from the scope | Do not assume ThreadLocal has the same inheritance mechanism |
| Use with thread pools | Requires explicit bridge or matching structure | Prone to context leaks between tasks if cleanup is forgotten |
| Shared value is mutable | Must still synchronize if shared | Must still manage mutation and ownership |

`ScopedValue` is a solid choice for **one-way, read-only context flows within a request/task scope**. Do not replace every `ThreadLocal` mechanically; if state genuinely needs to be mutated multiple times on the same thread with a clear lifecycle, consider another model or retain `ThreadLocal` with proper cleanup.

## 12. Common Errors, Detection, and Fixes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `NoSuchElementException` on `KEY.get()` | Current thread has no binding | Identify who establishes the binding; use `isBound()`/`orElse` if context is optional |
| Subtask via `fork` does not see context | Scope opened **outside** binding region, or code runs on a different thread not belonging to scope | Open scope **inside** `where(...).call/run(...)` |
| `StructureViolationException` on fork/close | Binding at fork differs from scope open, or scopes exited out of order | Keep owner's bindings unchanged when forking; close nested scopes in order |
| `Thread.ofVirtual().start` does not see context | Independent threads do not inherit `ScopedValue` automatically | Use `StructuredTaskScope.fork` or bridge with explicit binding |
| Results vary randomly across subtasks | Context value contains an unsynchronized mutable object | Use immutable/defensive copies or proper state coordination |
| JDK 24 reports preview API | `ScopedValue` and `StructuredTaskScope` are preview in 24 | Use `--enable-preview --release 24` and `java --enable-preview` |
| JDK 25+ rejects `new StructuredTaskScope<T>()` constructor | Scope API changed as preview evolved | Use `StructuredTaskScope.open()`, adjust join/cancellation for the exact release |
| JDK 27 fails to load preview class `68.65535` from Java 24 | Preview classes load only on matching JVM versions | Recompile source on the newer JDK instead of merely adding `--enable-preview` |
| Request A's trace mixes into B | Faulty context bridge or context shared beyond lifecycle | Capture per request, rebind in the right task, test isolation and cleanup |

## 13. Knowledge and Behavior Test Suite

### 13.1. Binding and Lifespan Tests

- Before binding: `KEY.isBound() == false`.
- Inside `where(KEY, a).run(...)`: `KEY.get() == a`.
- Inside nested `where(KEY, b)`: `KEY.get() == b`.
- Exit inner scope: restores `a`; exit outer scope: unbound.
- When scoped code throws an exception: binding is still restored per contract.

### 13.2. Inheritance and Multi-Thread Isolation Tests

- Open `StructuredTaskScope` under binding `A`; two forked subtasks must read `A`.
- Subtask 1 rebinds `B`; subtask 2 and parent still read `A`.
- Subtask 1 opens a child scope under binding `B`; grandchild inherits `B`.
- A virtual thread started via `Thread.ofVirtual().start` inside parent binding **does not automatically receive A**.
- Opening a scope outside the binding and forking inside the binding must be rejected by structural rules.
- Two concurrent requests with different `RequestContext`s must never mix `requestId`/`tenantId`.

### 13.3. Failure, Cancellation, and Thread Lifecycle Tests

- One subtask fails: observe the `join`/`Subtask.get` contract of the **JDK in use**; do not assume all previews share the same exception types.
- Parent is interrupted: ensure the scope closes and no tasks escape the intended lifecycle.
- Slow I/O workload: apply appropriate timeouts/cancellation and ensure context is not used past valid request duration.
- When integrating with an independent thread pool, verify the bridge never leaks an earlier request's context into a later request.

## 14. Upgrade Checklist from JDK 24 to Newer JDKs

1. **Identify the actual Java version** via `java --version`, `javac --version`, build toolchain, and test/container runtime.
2. **Classify each preview feature:** `ScopedValue` is standardized from JDK 25; `StructuredTaskScope` remains preview through JDK 27, so do not remove `--enable-preview` if code still uses scopes.
3. **Update the scope creation API:** drop JDK 24's `new StructuredTaskScope<T>()` pattern when moving to releases using `StructuredTaskScope.open()`.
4. **Check join/result/error handling changes** against the target JDK's docs; avoid copying JDK 24's `ShutdownOnFailure` policy or exceptions verbatim.
5. **Recompile preview bytecode:** JDK 24 classes marked as preview will not run on JDK 25+ even with preview flags enabled on the newer JDK.
6. **Test thread propagation** across all three paths: synchronous calls, `scope.fork`, independent threads/executors (with or without bridges).
7. **Test failure and lifecycle completion:** cover `join`, `close`, cancellation, and corresponding timeout handling.
8. **Context data must be immutable and respect access boundaries**; never use ScopedValue in place of authentication, authorization, or synchronization.
9. **Check newer release status upon adoption:** especially since Structured Concurrency can still change between preview rounds.

## 15. Self-Assessment Questions

1. Why can a `ScopedValue` be `static final` yet let two requests read two different values?
2. Are bindings captured when **opening** `StructuredTaskScope` or when a subtask calls `KEY.get()`?
3. If a scope is opened before `where(KEY, value)`, and then `fork` is called inside the inner scope, what is invalid?
4. Why does `Thread.ofVirtual().start` not automatically inherit bindings, even though the parent thread is running inside a `ScopedValue.where`?
5. How does automatic inheritance via `scope.fork` differ from an explicit context bridge when using `ExecutorService`?
6. Why can a context bound to `ScopedValue<List<String>>` still cause a race condition?
7. Why must JDK 24's scope-creation example update its API when moving to JDK 27?
8. When can `--enable-preview` be removed from a Java 25+ application that uses ScopedValues?

## 16. Official Documentation

- [OpenJDK JEP 487 — Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487): status and usage in JDK 24.
- [OpenJDK JEP 506 — Scoped Values](https://openjdk.org/jeps/506): standardization of Scoped Values in JDK 25.
- [Oracle JDK 24 — `ScopedValue` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.html): per-thread binding, rebinding, inheritance, and constraints on sharing mutable objects.
- [Oracle JDK 24 — `ScopedValue.Carrier` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.Carrier.html): `where(...).run/call` syntax, binding lifetime, and structural checks.
- [Oracle JDK 24 — `StructuredTaskScope` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): snapshot at scope open, fork constraints, `join`, `close`, and inheritance in child threads.
- [OpenJDK JEP 499 — Structured Concurrency (Fourth Preview)](https://openjdk.org/jeps/499): structured concurrency scope in JDK 24.
- [Oracle JDK 25 — Standard `ScopedValue` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): code not using StructuredTaskScope no longer needs preview.
- [Oracle JDK 27 — `StructuredTaskScope` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) and [OpenJDK JEP 533](https://openjdk.org/jeps/533): seventh preview API, inheritance, and changes to review when upgrading JDKs.
- [Oracle JDK 27 — `ScopedValue` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html): current status of the standardized `ScopedValue` API.

**Conclusion:** `ScopedValue` bindings are scoped to **a thread and its dynamic scope**, yet can be **inherited in a structured way** when `StructuredTaskScope` is opened within a binding and uses `fork` to spawn subtasks. This differs from automatically propagating context across arbitrary threads or executors. For new code, prefer immutable values, lifetimes bounded by `join/close`, controlled failure/cancellation, and **the API of the exact target JDK**, rather than copying old Structured Concurrency preview examples.
