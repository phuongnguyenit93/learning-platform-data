# ScopedValue Context Inheritance and Relationship with Virtual Threads

A request often carries context needed across multiple processing layers: a request ID for logging, a tenant ID for data selection, or tracing info to link spans. Passing every value through all parameters bloats method signatures, while storing state in a thread-based variable can allow data to linger past the business scope.

Java provides `ScopedValue` to pass context within a bounded execution scope. When combined with `StructuredTaskScope`, current bindings are captured when opening the scope and automatically inherited by threads running subtasks. By default, `StructuredTaskScope` runs each subtask on a virtual thread. The three concepts have distinct roles: `ScopedValue` carries context, virtual threads execute tasks, and structured concurrency manages the relationship and lifetime between tasks.

## 1. API Status by JDK

| Component | JDK Where Stabilized | Status on JDK 26 |
|---|---:|---|
| `ScopedValue<T>` | JDK 25, JEP 506 | Final API, no preview needed |
| Virtual thread | JDK 21, JEP 444 | Final API, no preview needed |
| `StructuredTaskScope` | JDK 28 per JEP 543 | Sixth preview per JEP 525; preview must be enabled |

Structured concurrency continues in its seventh preview in JDK 27 under JEP 533. JEP 543 integrated the API finalization into the JDK 28 branch without changing the API relative to the JDK 27 preview. As of 27-11-2026, JDK 28 is still Early Access with GA planned for 03-2027. Therefore, if a project runs on JDK 26, only the `StructuredTaskScope` portion needs the preview flag; `ScopedValue` and virtual threads are already stable APIs.

## 2. `ScopedValue` Passes Context Within a Scope

`ScopedValue<T>` is a key for accessing a value bound within an execution interval. Key declarations are typically `private static final` to restrict which code can read the context:

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();
```

Bind a value using `ScopedValue.where(...)`, then call `run()` if no return value is needed or `call()` if a value should be returned:

```java
static void handle(String requestId) {
    ScopedValue.where(REQUEST_ID, requestId).run(() -> processRequest());
}

static void processRequest() {
    System.out.println("Handling request " + REQUEST_ID.get());
}
```

While `run()` executes, code called directly or indirectly that has access to the `REQUEST_ID` key can read the value with `get()`. When `run()` finishes normally or via an exception, the binding is restored to its prior state. Bindings are per thread; two threads can bind the same key to different values without overwriting each other.

If a piece of code might be called when the key is unbound, use `isBound()`, `orElse(...)`, or `orElseThrow(...)` to define behavior. Calling `get()` without an active binding throws `NoSuchElementException`.

### 2.1. Rebinding in Nested Scopes

A method can create a new binding for the same key within a nested scope. When the nested scope ends, the old value is automatically restored:

```java
private static final ScopedValue<String> TENANT = ScopedValue.newInstance();

static void handleTenant(String tenantId) {
    ScopedValue.where(TENANT, tenantId).run(() -> {
        audit(TENANT.get()); // original tenant

        ScopedValue.where(TENANT, "system").run(() -> {
            audit(TENANT.get()); // system within nested scope
        });

        audit(TENANT.get()); // back to original tenant
    });
}
```

Rebinding is useful when a child task needs specialized context for a bounded processing segment. There is no need to manually save and restore old values using mutable variables or `finally`.

### 2.2. Context Values Should Be Immutable

`ScopedValue` manages the lifetime of the binding; it does not automatically make the bound object immutable. If you bind an object with mutable state, all threads receiving that object can still observe each other's mutations. Prefer records holding immutable data:

```java
record RequestContext(String requestId, String tenantId, String traceId) {}

private static final ScopedValue<RequestContext> CONTEXT =
        ScopedValue.newInstance();
```

A record like this is well suited for carrying multiple context fields in a single binding. If any component inside the record is mutable, all access must be synchronized or replaced with an immutable type.

## 3. Virtual Threads as the Default Execution Unit for Subtasks

Virtual threads are threads managed by the JVM and scheduled onto platform threads. Since JDK 21, you can create virtual threads directly via the `Thread` API or `Executors`, yet when using the default `StructuredTaskScope.open()`, the application does not need to create an executor manually: each `fork()` creates a virtual thread for the subtask.

```java
try (var scope = StructuredTaskScope.open()) {
    var profile = scope.fork(() -> loadProfile());
    var orders = scope.fork(() -> loadOrders());

    scope.join();
    return new Dashboard(profile.get(), orders.get());
}
```

Both subtasks run concurrently. The owner thread waits at `join()`, reads results after joining succeeds, and then closes the scope. Virtual threads make blocking I/O code readable and allow scaling to many I/O-waiting tasks; they do not make CPU-bound computations run faster and do not give databases, connection pools, or external services infinite capacity.

`StructuredTaskScope` also allows configuring a `ThreadFactory`. If no custom factory is set, the scope creates an unnamed virtual thread per subtask. When configuring a different factory, the executing thread type may change, while the scope's lifetime relationships remain intact.

## 4. `StructuredTaskScope` Captures and Inherits `ScopedValue` Bindings

The connection between the three mechanisms occurs when the scope opens:

1. The owner thread binds `ScopedValue` to the request context.
2. The owner calls `StructuredTaskScope.open()` inside that binding.
3. The scope captures the bindings currently active on the owner thread.
4. On `fork()`, the thread running the subtask inherits the captured bindings.
5. `close()` waits for subtask threads to finish before the owner exits the scope and the outer binding is restored.

Thus, code across multiple call layers inside subtasks can read the same request ID or tenant context without adding extra parameters:

```java
import java.lang.ScopedValue;
import java.util.concurrent.StructuredTaskScope;

record RequestContext(String requestId, String tenantId) {}
record UserProfile(String displayName) {}
record Permissions(boolean canExport) {}
record Page(UserProfile profile, Permissions permissions) {}

private static final ScopedValue<RequestContext> CONTEXT =
        ScopedValue.newInstance();

static Page loadPage(RequestContext context) throws Exception {
    return ScopedValue.where(CONTEXT, context).call(() -> {
        try (var scope = StructuredTaskScope.open()) {
            var profile = scope.fork(() -> profileService.load(
                    CONTEXT.get().tenantId()));
            var permissions = scope.fork(() -> permissionService.load(
                    CONTEXT.get().tenantId()));

            scope.join();
            return new Page(profile.get(), permissions.get());
        }
    });
}
```

This is the JDK 26 pattern: `ScopedValue` is a final API, while `StructuredTaskScope` is in preview. Both subtasks read the same `CONTEXT` binding; `profileService` and `permissionService` do not need an extra `requestId` parameter if they only need the tenant context. In real systems, you can bind both request ID and trace ID in the same record to reduce the number of keys to manage.

### 4.1. Why Must You Bind Before Opening the Scope?

The scope captures bindings at the moment it is created. On fork, the JDK verifies that current bindings match the captured bindings. This prevents a subtask from inheriting a binding different from the scope's intended management range.

Correct pattern:

```java
ScopedValue.where(CONTEXT, context).run(() -> {
    try (var scope = StructuredTaskScope.open()) {
        scope.fork(() -> readTenant(CONTEXT.get().tenantId()));
        scope.join();
    }
});
```

Structurally incorrect pattern:

```java
try (var scope = StructuredTaskScope.open()) {
    ScopedValue.where(CONTEXT, context).run(() ->
            scope.fork(() -> readTenant(CONTEXT.get().tenantId())));
    scope.join();
}
```

In the incorrect pattern, the scope was opened while `CONTEXT` was unbound, yet `fork()` happens inside a new binding. The JDK may throw `StructureViolationException` because the binding at fork time does not match the snapshot taken when opening the scope. Move the binding outside and open the scope inside the binding.

## 5. Inheritance Along the Scope Tree and Rebinding Context in Child Branches

A subtask can open a new scope. The new scope captures the bindings active on the subtask's thread; next-level subtasks inherit those bindings. In this way, context flows down the task tree, not only across a single level.

```java
static void handleRequest(RequestContext context) throws Exception {
    ScopedValue.where(CONTEXT, context).run(() -> {
        try (var requestScope = StructuredTaskScope.open()) {
            requestScope.fork(() -> {
                // This branch inherits the request context.
                return loadCustomerPage(CONTEXT.get().tenantId());
            });

            requestScope.fork(() -> {
                // Can create a nested binding for a system task.
                return ScopedValue.where(CONTEXT,
                        new RequestContext(CONTEXT.get().requestId(), "system"))
                        .call(() -> {
                            try (var auditScope = StructuredTaskScope.open()) {
                                auditScope.fork(() -> writeAudit(CONTEXT.get()));
                                auditScope.join();
                                return null;
                            }
                        });
            });

            requestScope.join();
        }
    });
}
```

This example shows a second-level scope inheriting the binding in effect on its parent branch. In the audit branch, `CONTEXT` is rebound to tenant `system` inside a nested dynamic scope; `auditScope` opens inside the new binding so the audit subtask receives the new binding. When the audit section finishes, the parent branch's binding is restored; the other branch keeps the original context.

In real applications, do not use a synthetic tenant string like `system` to bypass permission checks. Rebinding only swaps the propagated context; it does not authenticate identity or grant privileges on its own. Any tenant/security context change must be validated against the application's access policy.

## 6. `ScopedValue` vs `ThreadLocal`: Choosing the Right Data-Passing Mechanism

`ThreadLocal` remains a valid Java API with its own use cases, yet for one-way propagation of contextual data across call chains, `ScopedValue` has better-suited characteristics:

| Criterion | `ScopedValue` | `ThreadLocal` |
|---|---|---|
| Data flow direction | One-way from caller to callee | Can be read and mutated from multiple layers |
| Lifetime | Tied to dynamic scope; automatically restored when scope ends | Can persist after method finishes until removed or thread terminates |
| Changing binding | Rebinding in nested scopes, then automatically restored | Value can be reassigned on the thread |
| Propagation to structured subtasks | `StructuredTaskScope` captures and inherits bindings | No equivalent scope-tree inheritance contract |
| Best suited for | Request ID, tenant context, tracing, read-only security context | Thread-private state or cases requiring per-thread updates |

You do not need to replace every `ThreadLocal` in an application with `ScopedValue`. If a library needs mutable per-thread state, `ThreadLocal` may still be appropriate. If the goal is solely propagating immutable per-request context and down into subtasks, `ScopedValue` expresses the lifetime more cleanly.

## 7. Mistakes to Avoid

- **Binding after opening the scope.** The scope already captured the old bindings; a new binding at fork time can cause `StructureViolationException`.
- **Exiting the binding before subtasks finish.** Use `try-with-resources` and `join()` inside the binding so `close()` waits for all subtasks to terminate before the binding is restored.
- **Sharing mutable objects without synchronization.** Virtual threads inherit the same reference; use immutable context or synchronize all accesses.
- **Calling `get()` when the key is unbound.** Check `isBound()` or use `orElse()`/`orElseThrow()` if the context is optional.
- **Creating too many ScopedValue keys.** Group request ID, tenant ID, and trace ID into one context record when they share the same lifetime.
- **Treating context as proof of authorization.** Bindings only carry data; they do not prove a user/tenant is authorized to access a resource.
- **Assuming virtual threads imply unlimited resources.** Connection pools, semaphores, rate limits, and timeouts are still required for downstream services.
- **Using scopes for fire-and-forget work.** When the scope closes, subtasks must finish; background work needs a separate lifetime management mechanism.

## 8. Observability and Virtual Thread Configuration

A scope can be named via `Configuration.withName()` to identify the task group in observability tools. JDK JSON thread dumps can show relationships between virtual threads and parent scopes, helping investigate which branch is waiting or has not stopped. Do not put sensitive data such as access tokens, emails, or request payloads into scope names.

By default, each `fork()` creates a virtual thread. You can configure a `ThreadFactory` if you have different execution requirements, while preserving owner, join, close, and binding-inheritance rules. Do not use a custom thread factory to turn a structured scope into a shared executor or let child tasks escape the scope lifetime.

## 9. Usage Requirements Across JDK 26, 27, and 28

| JDK | `ScopedValue` | `StructuredTaskScope` | How to Run |
|---|---|---|---|
| JDK 26 | Final since JDK 25 | 6th Preview, JEP 525 | Enable preview for compile and runtime because scope uses preview API |
| JDK 27 | Final | 7th Preview, JEP 533; API has `R_X` and `timeout()` | Enable preview for compile and runtime; update code for JDK 27 API |
| JDK 28 build with JEP 543 | Final | Final API | Omit `--enable-preview`; JDK 28 is still EA before GA |

Example JDK 26 commands:

```bash
javac --release 26 --enable-preview ContextFanOut.java
java --enable-preview ContextFanOut
```

When upgrading to JDK 27, update scope exception handling per JEP 533 (`ExecutionException` or exception `R_X` depending on Joiner) and use the `timeout()` callback in custom Joiners. When using a JDK 28 build containing JEP 543, the API keeps the JDK 27 design and requires no preview flag. Do not run JDK 26 preview bytecode on another JDK; recompile with the target JDK.

## References

- [JEP 506: Scoped Values (JDK 25)](https://openjdk.org/jeps/506)
- [JEP 444: Virtual Threads (JDK 21)](https://openjdk.org/jeps/444)
- [JEP 525: Structured Concurrency, Sixth Preview (JDK 26)](https://openjdk.org/jeps/525)
- [JEP 533: Structured Concurrency, Seventh Preview (JDK 27)](https://openjdk.org/jeps/533)
- [JEP 543: Structured Concurrency (JDK 28)](https://openjdk.org/jeps/543)
- [Java SE 26 API: ScopedValue](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ScopedValue.html)
- [Java SE 26 API: StructuredTaskScope](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Java SE 26 Core Libraries Guide: Scoped Values](https://docs.oracle.com/en/java/javase/26/core/scoped-values.html)
