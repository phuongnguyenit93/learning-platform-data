# Relationship Between ScopedValue, Virtual Threads, and Structured Task Scopes

> **Chapter:** ScopedValue  
> **Version:** Java 25.  
> **Focus:** Passing context along dynamic scopes with `ScopedValue`, handling tasks with virtual threads, and safely sharing bindings across subtasks inside `StructuredTaskScope`.

## 1. Three Mechanisms Solving Three Related Problems

A web request may need to load a profile, permissions, and order lists from different services. Throughout processing, deep layers in the call stack need shared information such as tenant, user, or trace ID.

There are three distinct problems:

1. **Passing context:** How can a method deep in the call stack know the current tenant/user without adding extra parameters across dozens of intermediate methods?
2. **Concurrent execution:** How can many I/O-bound tasks run concurrently at a reasonable thread cost?
3. **Task lifecycle management:** How do you ensure subtasks finish before the parent task leaves its scope while handling errors/cancellation as a single unit of work?

Java offers three related mechanisms:

| Mechanism | Primary Role | Status in Java 25 |
|---|---|---|
| `ScopedValue` | Pass read-only data along a dynamic scope within a call chain | **Official**, JEP 506 |
| Virtual threads | Represent each task with a lightweight thread suited for I/O-waiting work | **Official** since JDK 21, JEP 444 |
| `StructuredTaskScope` | Group subtasks, manage join/cancel/lifetime | **Preview** in JDK 25, JEP 505 |

These three mechanisms complement one another without being identical. `ScopedValue` does not create threads; virtual threads do not automatically create structured parent-child relationships; `StructuredTaskScope` provides a task scope and inheritance of `ScopedValue` bindings for threads forked inside that scope.

### Overview Diagram

~~~mermaid
flowchart TD
    A["Request / parent task"] --> B["ScopedValue.where(REQUEST, context)"]
    B --> C["Call chain on current thread"]
    C --> D["Open StructuredTaskScope"]
    D --> E["fork task A"]
    D --> F["fork task B"]
    E --> G["Virtual thread A\ninherits ScopedValue binding"]
    F --> H["Virtual thread B\ninherits ScopedValue binding"]
    G --> I["join / aggregate results"]
    H --> I
    I --> J["Close scope"]
    J --> K["Exit ScopedValue binding"]
~~~

The diagram shows the relationship when using `StructuredTaskScope`: bindings are set on the parent thread before opening the scope, the scope captures those bindings, forked subtasks inherit them, and the scope waits for tasks to finish before restoring the parent's binding.

## 2. What Is ScopedValue?

`ScopedValue<T>` is a key that lets you share a value with methods called directly or indirectly within a **dynamic scope**. Rather than passing data through each method parameter, code with access to the key can read the bound value.

Example:

~~~java
private static final ScopedValue<String> USER =
        ScopedValue.newInstance();

static void handleRequest() {
    System.out.println("user = " + USER.get());
}

public static void main(String[] args) {
    ScopedValue.where(USER, "alice").run(() -> handleRequest());
}
~~~

When executed, `handleRequest()` reads `alice` despite not receiving a `user` parameter. The binding exists only while the `run` lambda executes. Once `run` finishes, the key reverts to unbound (or the outer binding if inside a nested scope).

**`ScopedValue` is an official API in JDK 25** (JEP 506). You do not need `--enable-preview` to use stable `ScopedValue` APIs such as `newInstance()`, `where(...)`, `run(...)`, `call(...)`, `get()`, `isBound()`, and `orElse(...)`.

### Comparison with ThreadLocal

| Feature | `ThreadLocal` | `ScopedValue` |
|---|---|---|
| Propagation | Per current thread | Per current thread within a dynamic scope |
| Who can change the value? | Code with access can call `set()` | Caller establishes binding; callees read it, with no equivalent `set()` API |
| End of scope | Usually must call `remove()` / manage lifecycle manually | Restores binding automatically when `run`/`call` exits |
| Nested rebinding | Must save/restore manually | Supports nested scopes |
| Sharing across subtasks | Depends on thread type and inheritance rules | Controlled inheritance via `StructuredTaskScope` |
| Best suited for | Per-thread state, legacy library integration needing mutable thread state | Unidirectional context such as tenant, user, trace metadata |

`ScopedValue` is not a replacement for every `ThreadLocal` use case. If data needs arbitrary mutation within a thread or a library requires `ThreadLocal` APIs, pick the tool matching that contract. When the goal is simply passing context from caller to deeper methods, `ScopedValue` usually offers clearer lifetimes and less risk of forgotten cleanup.

## 3. Creating Keys and Establishing Bindings

A key is typically declared `private static final` to restrict where context can be read:

~~~java
private static final ScopedValue<RequestContext> REQUEST =
        ScopedValue.newInstance();
~~~

A key starts unbound on every thread. Calling `get()` while unbound throws `NoSuchElementException`. You can check with `isBound()`, supply a fallback with `orElse(...)`, or throw with `orElseThrow(...)`.

### 3.1. `run()` and `call()`

- `run(Runnable)`: use when the operation returns no value.
- `call(CallableOp)`: use when the operation returns a result or may throw an exception.

~~~java
private static final ScopedValue<String> TRACE_ID =
        ScopedValue.newInstance();

static void logStart() {
    System.out.println("trace=" + TRACE_ID.get());
}

static String calculate() {
    return "processed:" + TRACE_ID.get();
}

static void runExample() {
    ScopedValue.where(TRACE_ID, "trace-001")
            .run(() -> logStart());
}

static String callExample() throws Exception {
    return ScopedValue.where(TRACE_ID, "trace-002")
            .call(() -> calculate());
}
~~~

After the operation finishes normally or by throwing an exception, the binding is automatically restored. No `remove()` call is needed as commonly done with `ThreadLocal`.

### 3.2. Reading When Unbound

~~~java
if (TRACE_ID.isBound()) {
    System.out.println(TRACE_ID.get());
} else {
    System.out.println("no trace context");
}

String trace = TRACE_ID.orElse("no-trace");
~~~

If context is mandatory, use `orElseThrow` for a clear error:

~~~java
RequestContext context = REQUEST.orElseThrow(
        () -> new IllegalStateException("request context is missing"));
~~~

Do not replace every `get()` call with an `isBound()` check if the context is mandatory. In request-processing code, missing context is usually a configuration or call-flow bug that should be caught early.

### 3.3. Nested Binding (Rebinding)

An inner scope can bind the same key to a new value. When the inner scope ends, the outer scope's value is restored:

~~~java
private static final ScopedValue<String> TENANT =
        ScopedValue.newInstance();

static void printTenant() {
    System.out.println(TENANT.get());
}

public static void main(String[] args) {
    ScopedValue.where(TENANT, "tenant-A").run(() -> {
        printTenant();

        ScopedValue.where(TENANT, "tenant-B").run(() -> {
            printTenant();
        });

        printTenant();
    });
}
~~~

Output:

~~~text
tenant-A
tenant-B
tenant-A
~~~

Rebinding is useful when a subtask needs a different context, such as running a step impersonating a tenant or executing part of a task under restricted permissions. Keep scopes short and deliberate so readers clearly see which value is active.

## 4. Choosing Immutable Context Values

A `ScopedValue` binds a reference to an object. The API does not make that object immutable. If multiple subtasks read the same context concurrently, the object should be immutable; if it holds mutable state, all accesses must be properly synchronized.

Example using a record:

~~~java
record RequestContext(
        String requestId,
        String traceId,
        String tenantId,
        String userId) {
}
~~~

Declaring the key:

~~~java
private static final ScopedValue<RequestContext> REQUEST =
        ScopedValue.newInstance();
~~~

Binding:

~~~java
RequestContext context = new RequestContext(
        "req-1001",
        "trace-abc",
        "tenant-north",
        "user-42");

ScopedValue.where(REQUEST, context).run(() -> {
    service.handle();
});
~~~

A record whose components are immutable types like `String` fits this example well. If a record contains an `ArrayList`, `HashMap`, or other mutable object, the record itself is only shallowly immutable; protect those components or convert them into immutable structures before sharing concurrently.

**Do not bind a large mutable request object to context merely for convenience.** Put only necessary, non-sensitive data into the key; keep core business data in method parameters or dedicated objects.

## 5. Virtual Threads: A Thread per Task

A virtual thread is a `java.lang.Thread` scheduled by the JVM without occupying a dedicated OS thread for its entire lifetime. When code performs compatible blocking I/O, the JVM can suspend the virtual thread and free its carrier thread for other tasks.

Virtual threads have been an official feature since JDK 21 (JEP 444), so no preview flag is needed on JDK 25.

~~~java
Thread worker = Thread.ofVirtual().start(() -> {
    System.out.println(Thread.currentThread().isVirtual());
});

worker.join();
~~~

A virtual-thread-per-task executor pattern:

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> future = executor.submit(() -> fetchRemoteData());
    String result = future.get();
    System.out.println(result);
}
~~~

Virtual threads are particularly beneficial for applications with heavy I/O waiting such as HTTP calls, data reads, or database queries. They improve concurrency capacity and throughput; they **do not make CPU-bound code run faster** and do not replace resource limits like connection pools, rate limits, or semaphores.

### Virtual Threads Do Not Automatically Receive ScopedValue Bindings

`ScopedValue` bindings are **per-thread**. Creating an independent virtual thread via `Thread.ofVirtual().start(...)` or submitting a task via `Executors.newVirtualThreadPerTaskExecutor()` does not mean the parent thread's binding is automatically inherited.

Java 25 documentation explicitly defines inheritance for the structured case: when using `StructuredTaskScope`, the bindings of the thread opening the scope are captured and inherited by threads created via `fork`. For standalone virtual threads, if context is needed, pass an immutable context into the task and rebind it inside the child thread.

This is a critical point when migrating from single-threaded code to a virtual-thread model. Do not rely on `ScopedValue.get()` inside a child task unless you know explicitly how the binding reaches that thread.

## 6. Stable Example: ScopedValue with Virtual Threads via Explicit Binding

The following example uses only stabilized Java 25 APIs: `ScopedValue`, `Thread.ofVirtual`/virtual-thread executor, and `ExecutorService`. No `--enable-preview` is required.

Create `ScopedValueVirtualThreadDemo.java`:

~~~java
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class ScopedValueVirtualThreadDemo {

    private static final ScopedValue<RequestContext> REQUEST =
            ScopedValue.newInstance();

    record RequestContext(
            String traceId,
            String tenantId,
            String userId) {
    }

    static String downstreamService() {
        RequestContext context = REQUEST.get();

        return "trace=" + context.traceId()
                + ", tenant=" + context.tenantId()
                + ", user=" + context.userId()
                + ", virtual=" + Thread.currentThread().isVirtual();
    }

    static String process(RequestContext context) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {

            // Pass the context snapshot explicitly into the task.
            Future<String> future = executor.submit(() ->

                // Bind the context on the virtual thread running the task.
                ScopedValue.where(REQUEST, context)
                        .call(() -> downstreamService())
            );

            return future.get();
        }
    }

    public static void main(String[] args) throws Exception {
        var context = new RequestContext(
                "trace-001", "tenant-A", "user-42");

        System.out.println(process(context));
    }
}
~~~

Compile and run:

~~~bash
javac ScopedValueVirtualThreadDemo.java
java ScopedValueVirtualThreadDemo
~~~

Expected output:

~~~text
trace=trace-001, tenant=tenant-A, user=user-42, virtual=true
~~~

Execution flow:

1. The caller has an immutable context object.
2. The caller passes that context into the executor's lambda.
3. The executor spawns a virtual thread for the task.
4. On the virtual thread, the task calls `ScopedValue.where(REQUEST, context)` to establish its own binding.
5. Deeper methods such as `downstreamService()` read the context via `REQUEST.get()`.
6. When `call()` completes, the binding on the virtual thread is restored; once the task finishes, the executor reclaims its lifecycle.

**Why must we rebind?** Because the executor creates an independent virtual thread, not a child thread forked inside a `StructuredTaskScope`. This approach is stable, explicit, and independent of preview features.

### Using `Thread.ofVirtual()` Directly

For a single small task, pass the context into the closure and bind inside the child thread:

~~~java
static void startWorker(RequestContext context) throws InterruptedException {
    Thread worker = Thread.ofVirtual().start(() ->
        ScopedValue.where(REQUEST, context).run(() -> {
            System.out.println(downstreamService());
        })
    );

    worker.join();
}
~~~

The core idea remains the same: the task receives context explicitly and opens a binding on the thread executing the task.

## 7. `StructuredTaskScope`: Structured Task Scopes

Structured concurrency treats a parent task and its related subtasks as **one unit of work**. The parent task opens a scope, forks subtasks, joins to wait for results or errors, and then closes the scope. Subtask lifetimes are bounded by the scope block.

In JDK 25, `StructuredTaskScope` is a **preview API** under JEP 505 (fifth preview). Do not confuse its status with `ScopedValue` or virtual threads:

- `ScopedValue`: official API as of JDK 25.
- Virtual threads: official API since JDK 21.
- `StructuredTaskScope`: preview in JDK 25; trying it requires enabling preview at compile and runtime.

In JDK 25, `StructuredTaskScope.open()` by default creates a scope using a virtual thread for each forked subtask. A scope has an owner thread; only the owner may call `fork`, `join`, and `close`. `join()` waits until subtasks complete or the scope is cancelled; `close()` guarantees threads inside the scope have terminated before the owner continues.

### Why Does `ScopedValue` Fit `StructuredTaskScope`?

When code executes `ScopedValue.where(...).call(...)` on the parent thread and opens `StructuredTaskScope` inside:

1. The scope captures the `ScopedValue` bindings active on the parent thread when the scope opens.
2. Each `fork(...)` call spawns a child thread in the scope that inherits those captured bindings.
3. Code running inside subtasks can call `ScopedValue.get()` on the same keys to read the context.
4. The scope prevents the owner from exiting `close()` until subtasks finish, ensuring the parent binding is not restored prematurely while subtasks still run.
5. If bindings change improperly between opening the scope and forking, the API can detect a structure violation rather than silently passing mismatched context.

~~~mermaid
sequenceDiagram
    participant P as Parent thread
    participant S as StructuredTaskScope
    participant V1 as Virtual thread task 1
    participant V2 as Virtual thread task 2

    P->>P: bind REQUEST = context
    P->>S: open() captures current bindings
    P->>S: fork(task 1)
    S->>V1: start child, inherit binding
    P->>S: fork(task 2)
    S->>V2: start child, inherit binding
    V1->>V1: REQUEST.get()
    V2->>V2: REQUEST.get()
    P->>S: join()
    S-->>P: all subtasks complete / failure
    P->>S: close()
    P->>P: return from ScopedValue scope
~~~

This is the specific interplay among the three mechanisms: **`ScopedValue` carries context, `StructuredTaskScope` manages task relationships, and subtasks run on virtual threads by default**.

## 8. Java 25 Preview Example: Propagating Context to Subtasks

This example illustrates automatic binding inheritance via `StructuredTaskScope`. It is **for experimenting with JDK 25 preview only**, not an example using stable-only APIs.

Create `ScopedValueStructuredScopePreview.java`:

~~~java
import java.util.concurrent.StructuredTaskScope;

public class ScopedValueStructuredScopePreview {

    private static final ScopedValue<RequestContext> REQUEST =
            ScopedValue.newInstance();

    record RequestContext(String tenantId, String userId) {}
    record Profile(String name) {}
    record Dashboard(Profile profile, String orderSummary) {}

    static Profile loadProfile(String userId) {
        var context = REQUEST.get();
        return new Profile("profile-" + userId + "@" + context.tenantId());
    }

    static String loadOrders(String userId) {
        var context = REQUEST.get();
        return "orders-for-" + userId + "@" + context.tenantId();
    }

    static Dashboard dashboard(RequestContext context) throws Exception {
        return ScopedValue.where(REQUEST, context).call(() -> {

            // Scope opens while REQUEST is bound.
            try (var scope = StructuredTaskScope.open()) {

                var profile = scope.fork(
                        () -> loadProfile(REQUEST.get().userId()));

                var orders = scope.fork(
                        () -> loadOrders(REQUEST.get().userId()));

                // Wait for tasks to complete; task errors surface via join().
                scope.join();

                return new Dashboard(profile.get(), orders.get());
            }
        });
    }

    public static void main(String[] args) throws Exception {
        var context = new RequestContext("tenant-A", "user-42");
        System.out.println(dashboard(context));
    }
}
~~~

With JDK 25, compile and run using preview flags:

~~~bash
javac --release 25 --enable-preview -d out ScopedValueStructuredScopePreview.java
java --enable-preview -cp out ScopedValueStructuredScopePreview
~~~

Illustrative output:

~~~text
Dashboard[profile=Profile[name=profile-user-42@tenant-A], orderSummary=orders-for-user-42@tenant-A]
~~~

In this example:

- `REQUEST` is bound on the owner thread before calling `StructuredTaskScope.open()`.
- The scope captures the `tenant-A/user-42` binding.
- Both subtasks read the same context via `REQUEST.get()` without receiving separate context parameters.
- JDK 25's default scope uses a virtual thread per task.
- `join()` waits for tasks to finish; `profile.get()` and `orders.get()` are only read after `join()` succeeds.
- Once try-with-resources closes the scope and `call()` returns, the parent thread's binding is restored.

**Do not open the scope before binding context** if you want subtasks to inherit that context. The scope captures bindings at open time; opening the scope while unbound and binding afterward creates a mismatch between fork time and open time, which can trigger `StructureViolationException`.

### Error Handling and Cancellation

JDK 25's default `StructuredTaskScope.open()` waits until all tasks succeed or the first task fails. When a task fails, the scope cancels remaining tasks via interruption; `join()` throws `StructuredTaskScope.FailedException` with the original failure as its cause.

Subtasks must respond to interrupts and terminate promptly. If a task blocks inside a non-interruptible API or ignores interrupts, `close()` can still block for a long time. Structured concurrency does not automatically make every task instantaneously cancellable.

## 9. Preview Status and Safe Usage

Remember this summary when working on real projects:

| API / Feature | Status | How to Use |
|---|---|---|
| `ScopedValue` | Final in JDK 25 (JEP 506) | Ready to use as a stable Java SE API |
| Virtual threads | Final since JDK 21 (JEP 444) | Ready for production based on workload characteristics and resource limits |
| `StructuredTaskScope` | Preview in JDK 25 (JEP 505, fifth preview) | Experimental use; requires `--enable-preview`, API may still change |
| ScopedValue inheritance via `StructuredTaskScope.fork` | Present in JDK 25 preview API | Rely on it only if accepting preview dependency |
| ScopedValue inheritance via ordinary virtual threads | Not automatic | Pass context explicitly and rebind inside the task |

JEP 525 continues Structured Concurrency into the next preview round. Because the API remains preview in subsequent releases, do not treat `StructuredTaskScope` as a finalized production API merely because it exists in JDK 25.

**Safe path for applications requiring stable-only APIs:**

- Use `ScopedValue` for context within each call chain.
- Use virtual threads to run independent I/O tasks.
- Pass immutable context as a task parameter and bind it with `ScopedValue.where(...)` inside the child virtual thread.
- Manage task lifecycles with stable APIs your project already uses (such as `ExecutorService` and `Future`), or wait for structured concurrency to finalize before depending on preview APIs.

If your team opts into preview in an experimental environment, pin the exact JDK, enable preview consistently at compile and runtime, write integration tests for cancellation/interruption/context inheritance, and plan for upgrades if APIs change.

## 10. Pitfalls and Limits to Avoid

### 10.1. Do Not Bind a Mutable Object and Share It Concurrently

`ScopedValue` does not make a bound object thread-safe. If multiple subtasks concurrently modify a `HashMap` inside the context, race conditions still occur. Use immutable records/collections or proper synchronization.

### 10.2. Do Not Treat `ScopedValue` as a Freely Settable `ThreadLocal`

`ScopedValue` targets unidirectional data flow from caller to callee. If a callee needs to alter context for a nested segment, use rebinding within a small scope. If mutable per-thread state is required, evaluate `ThreadLocal` or pass a state object via parameters.

### 10.3. Do Not Expect Standalone Virtual Threads to Auto-Inherit Bindings

Never assume binding context on a parent thread propagates to any arbitrary virtual thread you start. For standalone virtual threads, pass context explicitly and rebind. Automatic inheritance is specifically guaranteed within the `StructuredTaskScope` model via `fork`.

### 10.4. Do Not Let Subtasks Outlive the Context Scope

With structured scopes, wait for subtasks to finish before exiting the binding. With ordinary executors, manage `Future`/lifecycles so tasks do not continue using context after a request ends. If a background task must outlive the request, create a dedicated context for that task rather than holding references to an expired request context.

### 10.5. Do Not Bind Sensitive Data Arbitrarily

A `ScopedValue` key is a capability: code with access to the key can read its value while bound. Keep keys private within an appropriate class or nest, avoid putting secrets/tokens or sensitive data into context unnecessarily, and do not log entire context objects.

## 11. Testing Scopes and Context Propagation

Good tests cover bound presence, unbound behavior, nested rebinding, and propagation to child tasks.

JUnit 5 example for the stable `ScopedValue` API:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class ScopedValueTest {

    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();

    @Test
    void bindingIsVisibleOnlyInsideDynamicScope() {
        assertFalse(TENANT.isBound());

        ScopedValue.where(TENANT, "tenant-A").run(() -> {
            assertTrue(TENANT.isBound());
            assertEquals("tenant-A", TENANT.get());
        });

        assertFalse(TENANT.isBound());
    }

    @Test
    void nestedBindingRestoresOuterValue() {
        ScopedValue.where(TENANT, "outer").run(() -> {
            assertEquals("outer", TENANT.get());

            ScopedValue.where(TENANT, "inner").run(() -> {
                assertEquals("inner", TENANT.get());
            });

            assertEquals("outer", TENANT.get());
        });
    }

    @Test
    void bindingIsRestoredWhenOperationThrows() {
        assertThrows(IllegalStateException.class, () ->
            ScopedValue.where(TENANT, "tenant-A").run(() -> {
                assertEquals("tenant-A", TENANT.get());
                throw new IllegalStateException("test failure");
            })
        );

        assertFalse(TENANT.isBound());
    }
}
~~~

This test needs no preview flags. For real applications, add tests verifying:

- Context passed into virtual threads via task parameters and rebound under the right key.
- Concurrent tasks never read each other's tenant or user.
- Shared context values are immutable or properly synchronized.
- If trying `StructuredTaskScope`, subtasks read captured bindings and the scope joins/closes before the parent binding ends.
- Cancelled tasks respond to interrupts; root errors propagate back to the caller.

## 12. Scenario-Based Selection Matrix

| Scenario | Recommended Approach | Reason |
|---|---|---|
| Multiple synchronous methods need tenant/trace ID | `ScopedValue` | Passes context by dynamic scope with automatic binding restoration |
| Server handles many mostly I/O-bound requests | Virtual thread per task + `ScopedValue` | Each task has its own thread, with context bound inside that thread |
| Parent task forks multiple subtasks needing joint join/cancel | `StructuredTaskScope` (preview in JDK 25) | Combines lifetime and error handling into one unit |
| Independent virtual thread created by an executor | Capture immutable context, pass via task, and rebind | No automatic inheritance like a structured scope |
| Mutable data maintained per thread | Evaluate `ThreadLocal` or pass object via parameter | `ScopedValue` suits one-way propagation rather than mutable thread state |
| Background task must outlive the request | Create an independent context for the background task | Do not retain expired request bindings/contexts |

## 13. Common Errors and Remedies

| Symptom | Cause | Resolution |
|---|---|---|
| `NoSuchElementException` from `ScopedValue.get()` | Key is unbound on the current thread | Check `where(...)` placement; use `isBound()` or `orElseThrow()` per contract |
| Parent thread reads it, child virtual thread cannot | Child task was created independently without automatic binding | Pass immutable context into the task and rebind in the child thread |
| Subtask inside scope reads stale/wrong context | Scope opened outside binding or binding changed after opening scope | Bind before `StructuredTaskScope.open()`; keep bindings unchanged until scope closes |
| `StructureViolationException` on fork | Binding at fork time differs from binding captured when opening scope | Do not alter captured bindings between open and fork; open scope inside proper boundary |
| Preview API fails to compile | Preview not enabled or compiler is not JDK 25 | Use `javac --release 25 --enable-preview` and runtime `java --enable-preview` |
| Different JDK reports changed `StructuredTaskScope` API | Preview API evolved across releases | Read Javadoc/JEP for your exact JDK; do not copy preview code between versions |
| Data race when multiple tasks read context | Bound object contains mutable state modified concurrently | Use immutable values or synchronize |
| Context vanishes before subtask completes | Scope/tasks were not joined/closed within proper lifecycle | Wait for tasks to finish before leaving the binding scope |
| `ThreadLocal` and `ScopedValue` produce different results | Different binding/lifetime/inheritance rules | Check which API is read on which thread; never assume they sync automatically |

## 14. Practice Checklist

- [ ] Verify `java --version` and `javac --version` are JDK 25 when running examples.
- [ ] Declare `ScopedValue` keys `private static final` with appropriate visibility.
- [ ] Use `where(...).run(...)` or `where(...).call(...)` to open bindings.
- [ ] Know that `get()` throws when unbound and know how to use `isBound()`/`orElse(...)`.
- [ ] Test nested rebinding and automatic restoration after exceptions.
- [ ] Use immutable context objects or proper synchronization when sharing.
- [ ] Understand per-thread bindings and do not expect standalone virtual threads to auto-receive context.
- [ ] With virtual-thread executors, pass context explicitly and bind inside the task.
- [ ] Understand that a structured scope captures bindings at open time and subtasks inherit via `fork`.
- [ ] Explicitly note `StructuredTaskScope` is preview in JDK 25; enable preview only for experimental exercises.
- [ ] Manage join/close, cancellation, and interruption so tasks do not outlive context scopes.
- [ ] Do not reuse an expired request context for independent background tasks.

### Capstone Exercise

A request has `traceId`, `tenantId`, and `userId`. Build a program to:

1. Define `RequestContext` as a record.
2. Declare a `ScopedValue<RequestContext>` key.
3. Write a `currentTenant()` method that reads context only via `get()`.
4. Bind the context around a service call and verify a nested scope restores the original value.
5. Spawn two independent virtual threads using `newVirtualThreadPerTaskExecutor()`; pass context to each task and rebind inside each task.
6. Prove the two tasks never read each other's tenant.
7. With preview enabled, convert the two tasks to `StructuredTaskScope.fork(...)`, open the scope inside the binding, and confirm both tasks read the same context without passing context into each callable.
8. Compare the stable-only code against the preview code and document the required build/run flags.

## 15. Official References

- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): status and design of `ScopedValue` finalized in JDK 25.
- [Java SE 25 — ScopedValue API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): per-thread bindings, dynamic scope, rebinding, inheritance, and `get/where/run/call` APIs.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): virtual threads finalized in JDK 21.
- [Oracle Java 25 — Virtual Threads](https://docs.oracle.com/en/java/javase/25/core/virtual-threads.html): creating virtual threads, executors, and workload characteristics.
- [JEP 505 — Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505): preview status of Structured Concurrency in JDK 25.
- [Java SE 25 — StructuredTaskScope API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): `open/fork/join/close` and `ScopedValue` inheritance rules.
- [JEP 525 — Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525): next preview round of Structured Concurrency; verify APIs against your exact target JDK.

> **Remember:** `ScopedValue` carries context within a thread's dynamic scope; virtual threads provide lightweight threads per task; `StructuredTaskScope` (preview in JDK 25) manages a tree of subtasks and lets them inherit captured bindings. For standalone virtual threads, pass context explicitly and rebind inside the task.
