# Passing Context via Inheritance Supported by the JDK's StructuredTaskScope

## Scope and Version Used

This lesson belongs to the **Scoped Value** chapter of the **JAVA_VERSION_JAVA22** module, intended for learning features present in Java 22 that remain useful in modern Java. The focus is passing context from a parent task to child tasks using `ScopedValue`, with lifetimes managed by `StructuredTaskScope`.

In Java 22, both APIs were in preview; that was not the first release in which they appeared. The context inheritance mechanism remains valuable, though the API signatures have changed across versions. You can compare the initial state in the [Java 22 ScopedValue docs](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/ScopedValue.html) and [Java 22 StructuredTaskScope docs](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

**The reference date for this lesson is 2026-11-25, with examples using JDK 27:**

| Component | Status and Usage in This Lesson |
| --- | --- |
| `ScopedValue` | Final API since Java 25; this API alone no longer requires enabling preview. |
| `StructuredTaskScope` | Still a preview API in Java 27; examples combining the two APIs require enabling preview. |
| Task scope opening syntax | Uses `StructuredTaskScope.open()` per the Java 27 API. |
| Running on JDK 22 | Examples are not aimed at compiling verbatim on JDK 22. Learn the mechanism from Java 22 using the current API form. |

This information is confirmed in [Java 27 ScopedValue](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) and [JDK 27 release changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html). This lesson does not use old preview API variants as templates for new implementations.

## 1. The Problem: Multiple Subtasks Need the Same Request Context

Suppose an endpoint aggregating a user screen needs to perform two tasks concurrently:

- Read the user profile within the current tenant.
- Count unread notifications for that same user.

Both need `requestId`, `tenantId`, and `userId`. Intermediate methods that only coordinate work may not need to handle these values directly.

Passing a context object via parameters remains the clearest option when call relationships are simple. `ScopedValue` fits when context serves across a call chain and needs to reach deeper processing layers. The design here has three parts:

1. The request handling boundary creates a validated context instance.
2. That boundary binds the context to a `ScopedValue` key for the duration of processing.
3. Subtasks forked inside `StructuredTaskScope` inherit the binding to read the context.

In this article, a **binding** is the association between a `ScopedValue` key and an active value. **Inheritance** means a subtask can read the value through that exact key; it does not mean Java deep-copies the context object for each task.

Data flow intentionally goes from where the context is established down to where it is used. Business results flow back up to the parent through `Subtask` results, separating shared input data from each task's output.

## 2. Two Scopes That Must Be Nested in the Right Order

There are two kinds of scope in the same piece of code:

| Scope Type | What It Bounds |
| --- | --- |
| `ScopedValue` binding scope | The execution span during which the context association is active. |
| `StructuredTaskScope` task scope | The lifetime of the group of subtasks forked within the scope. |

The task scope must sit inside the execution span that holds the bindings the tasks need to inherit:

```text
Start binding CONTEXT = request context
│
├─ Open StructuredTaskScope: capture current bindings
│  ├─ Fork task A: inherits captured bindings
│  ├─ Fork task B: inherits captured bindings
│  ├─ Join: receive results or errors per the scope's policy
│  └─ Close: wait for subtask threads to finish
│
└─ End binding: revert to prior binding or unbound state
```

The crucial point is that **bindings are captured when the task scope is opened**. Upon `fork`, the JDK checks whether the current bindings match those at open time. This rule is described in [StructuredTaskScope scoped value bindings inheritance](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html#scoped-value-inheritance).

With the nesting above, no child thread of the task scope continues using the binding after the outer scope has ended. On an error path, `close()` still waits for child threads to finish; this is a lifecycle guarantee that calling `join()` alone cannot replace.

## 3. Complete Example: Two Subtasks Reading Shared Context

Save the following as `ScopedContextDemo.java` in a learning environment with JDK 27. Data-reading functions use simulated values to focus on context propagation.

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

public class ScopedContextDemo {
    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    record RequestContext(
            String requestId,
            String tenantId,
            String userId) {
    }

    record Dashboard(
            String requestId,
            String profile,
            int unreadCount) {
    }

    static Dashboard handle(RequestContext context) throws Exception {
        return ScopedValue.where(CONTEXT, context)
                .call(ScopedContextDemo::loadDashboard);
    }

    static Dashboard loadDashboard()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            var profile = scope.fork(ScopedContextDemo::loadProfile);
            var unread = scope.fork(ScopedContextDemo::loadUnreadCount);

            scope.join();

            return new Dashboard(
                    CONTEXT.get().requestId(),
                    profile.get(),
                    unread.get());
        }
    }

    static String loadProfile() {
        RequestContext context = CONTEXT.get();
        return context.tenantId() + "/" + context.userId();
    }

    static int loadUnreadCount() {
        RequestContext context = CONTEXT.get();
        return context.userId().equals("user-42") ? 3 : 0;
    }

    public static void main(String[] args) throws Exception {
        RequestContext context = new RequestContext(
                "req-007", "tenant-acme", "user-42");

        Dashboard dashboard = handle(context);
        System.out.println(dashboard);
        System.out.println("Context still bound: " + CONTEXT.isBound());
    }
}
```

Compile and run using tools from **the same JDK 27**:

```shell
javac --enable-preview --release 27 ScopedContextDemo.java
java --enable-preview ScopedContextDemo
```

Expected output:

```text
Dashboard[requestId=req-007, profile=tenant-acme/user-42, unreadCount=3]
Context still bound: false
```

The preview flags are required because the example uses `StructuredTaskScope`. When switching to another JDK release, check the API and recompile with that release; do not just change the number in `--release`. Background guidance is presented in [Java 27 Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html).

### How Context Flows Through the Example

`CONTEXT` is a shared key with access restricted within the class. The per-request value is bound when `handle` calls `call`; the `static final` field does not turn the request context into a global variable holding a single value.

`loadDashboard` runs inside that binding scope and opens a task scope. The two methods `loadProfile` and `loadUnreadCount` run on threads created by the task scope. They call `CONTEXT.get()` without receiving additional context parameters.

With the default configuration, each forked task runs on a virtual thread. It is the task scope itself that provides the inheritance mechanism; the fact that default threads are virtual threads is not a sufficient condition for an arbitrary thread to receive a binding.

After `join()` succeeds, the program retrieves both results and builds a `Dashboard`. `Subtask.get()` here reads the result of a task that has already completed successfully; it does not replace the waiting operation of `join()`. Result retrieval conditions are specified in [Java 27 `StructuredTaskScope.Subtask`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html).

When `handle` completes, the established binding is removed from the current execution scope. In the example there is no outer binding, so `isBound()` returns `false`. If there were an outer binding for the same key, the outer value would be restored. The restoration mechanism also applies when the callback terminates with an exception, per [`ScopedValue.Carrier.call`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html#call(java.lang.ScopedValue.CallableOp)).

## 4. Why Binding Before `fork` Can Still Be Wrong

A common misconception is: “As long as you bind before calling `fork`, the subtask will receive the new context.” This overlooks when the task scope is opened.

The snippet below illustrates **incorrect nesting**. The names `CONTEXT` and `RequestContext` are reused from the full example; assume the snippet is placed in a method declaring `throws Exception`:

```java
RequestContext context = new RequestContext(
        "req-wrong", "tenant-acme", "user-42");

try (var scope = StructuredTaskScope.open()) {
    // The task scope already captured bindings before this new binding existed.
    ScopedValue.where(CONTEXT, context).run(() -> {
        scope.fork(() -> CONTEXT.get().tenantId());
    });

    scope.join();
}
```

At `fork`, the bindings do not match those at scope-open time, resulting in `StructureViolationException`. This error can also occur when a scope is opened under an old binding and parent code then rebinds the same key before forking. This is a scope-structure violation, not a way to pass a different context to just the new task.

Fix this by placing **opening, forking, joining, and closing the task scope** all inside the binding to be used:

```java
String tenant = ScopedValue.where(CONTEXT, context).call(() -> {
    try (var scope = StructuredTaskScope.open()) {
        var subtask = scope.fork(() -> CONTEXT.get().tenantId());
        scope.join();
        return subtask.get();
    }
});
```

The rule to remember is **bind → open scope → fork → join → close scope → end binding**. If one branch needs a different context, establish a proper nested scope and open a separate task scope for that branch.

## 5. Multi-Level Inheritance and Rebinding in Subtasks

A subtask can open a new task scope to subdivide work. If it is using a context inherited from the parent, tasks at the next level also receive that context.

Rebinding allows a branch to have a different value within a nested execution span. This does not change the binding of the parent or sibling branches. Once the nested span ends, the subtask sees the previously inherited binding again.

The following example continues using the types from `ScopedContextDemo`. Assume the snippet is in a method declaring `throws Exception`, called **inside a request binding**:

```java
try (var outer = StructuredTaskScope.open()) {
    var branch = outer.fork(() -> {
        RequestContext inherited = CONTEXT.get();
        RequestContext branchContext = new RequestContext(
                inherited.requestId() + "/branch",
                inherited.tenantId(),
                inherited.userId());

        return ScopedValue.where(CONTEXT, branchContext).call(() -> {
            // A new scope is opened after the branch's rebinding.
            try (var inner = StructuredTaskScope.open()) {
                var leaf = inner.fork(() -> CONTEXT.get().requestId());
                inner.join();
                return leaf.get();
            }
        });
    });

    var sibling = outer.fork(() -> CONTEXT.get().requestId());

    outer.join();
    System.out.println(branch.get());
    System.out.println(sibling.get());
    System.out.println(CONTEXT.get().requestId());
}
```

With the outer context having `requestId = "req-007"`, the three printed lines are, in order:

```text
req-007/branch
req-007
req-007
```

`leaf` inherits the branch context because `inner` is opened inside that rebinding. `sibling` belongs to the outer task scope and continues using the original context. The `/branch` suffix only helps observe the example; real services may keep the same request ID and use a separate field to identify the branch.

What distinguishes this from the mistake in the previous section: the subtask does not reuse `outer` to fork under the new binding. It opens `inner` after rebinding. Nor does the subtask own `outer`, so it must not call `fork`, `join`, or `close` on that scope on behalf of the parent.

## 6. Inheritance Boundaries: Does Not Automatically Spread to All Asynchronous Work

A lambda created inside a binding scope does not package the binding to carry it anywhere it executes. Distinguish a lambda capturing a Java variable reference from an execution thread having a `ScopedValue` binding.

| Execution Style | How to Understand the Context |
| --- | --- |
| Calling a method directly inside a `call` or `run` callback | Runs on the current thread, within the currently active binding. |
| `scope.fork(...)` with valid bindings | The task receives the bindings captured by the task scope. |
| Subtask opens a new task scope | The new scope captures the subtask's current bindings. |
| `Thread.startVirtualThread(...)` or creating a thread directly | Does not automatically inherit scoped value bindings merely because it was created inside the callback. |
| Submitting work to an executor or `CompletableFuture` | No `StructuredTaskScope` binding propagation guarantee; the specific execution mechanism must be checked. |
| Sending a message to another service | Metadata must be passed over the protocol and context established on the receiving side. |

With an executor or a `CompletableFuture` stage, code sometimes runs immediately on the calling thread and therefore reads the active binding. Do not treat that case as a guarantee of context propagation to another thread.

The snippet below shows that creating a virtual thread directly does not provide inheritance. Place inside a method declaring `throws Exception` of the example class:

```java
RequestContext context = new RequestContext(
        "req-direct", "tenant-acme", "user-42");

ScopedValue.where(CONTEXT, context).call(() -> {
    Thread worker = Thread.startVirtualThread(() -> {
        System.out.println(CONTEXT.isBound()); // false
    });
    worker.join();
    return null;
});
```

Explicitly calling `join` on this thread helps manage lifecycle in the snippet, but does not turn it into a task forked by `StructuredTaskScope`. Cross-thread sharing limits are stated in [`ScopedValue` Inheritance](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html#inheritance).

If work needs to continue after the request has finished, design dedicated input data for that work. For example, an email-sending job can receive `tenantId`, message ID, and necessary routing info in its payload. Keeping the entire request context for later use blurs lifecycle boundaries and easily retains excess data.

## 7. A Stable Binding Does Not Make the Object Automatically Immutable

In the complete example, `RequestContext` contains only `String`s, so it can be shared without data fields being mutated concurrently. All inheriting tasks can look at the same context object.

If changed to `record RequestContext(List<String> roles)`, the `record` declaration only prevents the reference field from being reassigned after construction; a passed-in `ArrayList` can still be modified. A binding does not replace locks, thread-safe collections, or immutable object design.

One way to build a read-only permission snapshot is:

```java
import java.util.List;

record AuthorizationSnapshot(List<String> permissions) {
    AuthorizationSnapshot {
        permissions = List.copyOf(permissions);
    }
}
```

With `String` elements, this unmodifiable list copy is suitable for sharing. If elements are objects with mutable state, element-level immutability or synchronization must still be handled.

The requirement that shared values be immutable or appropriately synchronized is documented in [Java 26 `ScopedValue`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ScopedValue.html). When designing context, prefer small, stable metadata: request ID, tenant, user, locale, or a required permission snapshot.

Do not use context as a place to collect results that multiple branches can modify concurrently. In the dashboard example, profile and notification count should be returned from each task and aggregated in the parent. Nor should a database connection or session be shared simply because it can be placed in a `ScopedValue`; thread safety and resource lifecycle still need separate evaluation.

## 8. Errors, Task Cancellation, and Binding Termination

In the example using JDK 27's default `StructuredTaskScope.open()`:

- If all tasks succeed, `join()` completes normally; the parent can read the successful results.
- If one task fails, the scope cancels remaining work and `join()` throws `ExecutionException`, with the task's error as the cause.
- If the parent thread is interrupted while waiting in `join()`, the method can throw `InterruptedException`.
- When leaving `try-with-resources`, `close()` still ensures waiting for subtask threads to finish.

Result aggregation policies can change when choosing a different `Joiner`. Therefore, do not apply the assumption “all tasks succeeded when `join` returns” to every configuration; read the joiner's contract. Policies are described in [Java 27 `StructuredTaskScope.Joiner`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html).

Task cancellation relies on cooperation with interruption. A task that ignores interruption or gets stuck in an uninterruptible operation can cause `close()` to wait for a very long time. The outer binding still wraps the scope-closing phase; this mechanism does not guarantee that a request always ends immediately when one branch fails. Waiting behavior on scope close is described in [Java 26 `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html#close()).

At practical processing layers, propagate `InterruptedException` whenever possible. If caught at a boundary that cannot rethrow it, have a policy to preserve the interrupt flag, typically via `Thread.currentThread().interrupt()`, and terminate work appropriately.

Ending a binding restores context lookup on the current thread. It does not automatically close resources held in the value, clear all references to the object, or reclaim data copied by other code. Therefore, keep `ScopedValue` focused on its role of passing scoped context.

## 9. Applying This to a Request-Handling Service

For an endpoint aggregating data by tenant, an easy-to-follow design is:

1. The boundary layer authenticates the user, determines the allowed tenant, and creates an immutable context object.
2. The boundary layer binds the object and calls the request handler.
3. The coordinator opens a task scope and forks the work needed to complete that request.
4. Each task reads context through an internal API with a clear name, such as `currentRequestContext()`.
5. The parent joins, aggregates results, and closes the task scope before leaving the binding.

The fact that a repository can read `tenantId` does not automatically add a tenant filter condition to queries. The repository must still use that value in its data-access logic. Similarly, a logger does not automatically append `requestId` unless the logging library has integration to read the context.

If a task makes an HTTP call to another service, the client must explicitly put allowed metadata into headers or payload. The receiving service verifies incoming data and creates its own binding. `ScopedValue` does not transmit Java objects over the network and does not replace authorization checks.

Signs that warrant reviewing the design:

| Symptom | What to Check |
| --- | --- |
| `CONTEXT.get()` reports no value | The call went outside the binding or ran on a non-inheriting thread; for mandatory context, do not mask errors with a default tenant. |
| `StructureViolationException` at `fork` | Whether the task scope was opened before binding or rebinding. |
| Two branches modify context data concurrently | Whether the value contains mutable collections or objects. |
| One branch needs its own context | Rebind inside the branch and open a child task scope if further forking is needed. |
| Request waits long after cancellation | Whether tasks and I/O calls respond to interruption. |
| Background job needs to run after sending response | The job needs its own payload and lifecycle instead of relying on the request's binding. |

When maintaining code, clearly show where context is established and where the task scope is opened. This nesting order lets readers verify both what data subtasks receive and when those tasks are guaranteed to have finished.
