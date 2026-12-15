# Choosing `ScopedValue` or `ThreadLocal` by Propagation Direction and Data Lifecycle

## 1. A Design Question More Important Than Picking a Newer API

In Java, a method deep in the call stack sometimes needs to read **request context** (request ID, tenant ID, routing metadata, or tracing), even though many intermediate methods have no need to know about that context. Passing context via explicit parameters is the clearest option in many cases. Yet for a deep call chain or callbacks spanning multiple framework layers, two Java mechanisms commonly considered are `ThreadLocal<T>` and `ScopedValue<T>`.

The topic of the **Scoped Values** chapter in the Java 24 module is: **choosing `ScopedValue` or `ThreadLocal` by propagation direction and data lifecycle**. The deciding factors are **who is allowed to set/change the value**, **who only reads it**, **how long the value needs to live**, and **whether it must cross into child tasks** — not which API has a newer name.

> **Version status, updated November 29, 2026:** `ScopedValue` in **Java 24** is **fourth preview (JEP 487)** and requires `--enable-preview` when compiling/running. Starting in **Java 25**, **JEP 506 standardized `ScopedValue`**; Java 26 and 27 continue to include this standard API. Therefore, **this remains a currently applicable design**, though `ScopedValue` must not be described as still preview on JDK 25+. Conversely, `StructuredTaskScope` used to inherit scoped values in subtasks is **a separate feature** that remains preview on JDK 27: verify the exact release before combining the two APIs.

### API Roadmap

| JDK | `ScopedValue` Status | Implication |
| --- | --- | --- |
| Java 20 | JEP 429 — Incubator | Historical milestone only; do not base new code on incubator examples |
| Java 21 | JEP 446 — First Preview | API had no stability guarantee yet |
| Java 22 | JEP 464 — Second Preview | Continued experimentation |
| Java 23 | JEP 481 — Third Preview | Continued experimentation |
| **Java 24** | **JEP 487 — Fourth Preview** | Use `ScopedValue.where(...).run/call(...)` with `--enable-preview` |
| **Java 25 onward** | **JEP 506 — Standardized** | `ScopedValue` is an official API, **no preview needed merely for using it** |

After reading this lesson, you will be able to analyze a data flow, choose the right API, practice both approaches, recognize how context propagates across virtual threads/structured concurrency, and design a safe migration workflow.

Foundational sources: [JEP 487 — Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487), [JEP 506 — Scoped Values](https://openjdk.org/jeps/506), [Java 24 `ScopedValue` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.html), [Java 24 `ThreadLocal` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ThreadLocal.html).

## 2. The Selection Rule in One Sentence

- **`ScopedValue`**: *the caller establishes a binding, callees read it, and the value only needs to exist for a **bounded execution scope***. Suited for **one-way propagation down the call stack**, especially immutable metadata for a request.
- **`ThreadLocal`**: *each thread owns a state slot that can be `get`/`set` multiple times and must persist until the application changes or clears it*. Suited when **the thread itself needs to update state**, or must interoperate with frameworks/APIs that manage state via thread-locals.
- **Explicit parameters**: should be preferred if context is an essential part of the function contract, spans few call layers, or follows async paths lacking a clear scope structure.

```text
                           Data propagation direction

Caller (receives request)
   │  binds an immutable RequestContext
   ▼
Service               <─── read-only RequestContext
   ▼
Repository            <─── read-only RequestContext
   ▼
External API client   <─── read-only RequestContext

→ ScopedValue: binding lives strictly within the request-handling call.

Worker thread
   │  set state=START
   ├─ update state=WORKING
   ├─ update state=DONE
   └─ finally: remove / restore

→ ThreadLocal: state mutates on the thread itself, managed by calling code.
```

**Note:** `ScopedValue` permits **rebinding in a nested scope**, yet **has no `set()` to mutate the active binding**. Hence "one-way propagation" means callees cannot arbitrarily update **the outer binding's value**; it is not an absolute ban on assigning a new value in a child scope.

## 3. Comparison by Propagation Direction, Lifecycle, and State Updates

| Criterion | `ScopedValue<T>` | `ThreadLocal<T>` |
| --- | --- | --- |
| Who sets the value? | Caller establishes binding via `ScopedValue.where(KEY, value).run/call(...)` | Any code holding a reference to the key can call `set(value)` on the current thread |
| Who reads it? | Code called directly/indirectly while the binding is active; inheritable by *structured* subtasks | Code executing on the **same thread** (aside from `InheritableThreadLocal`'s separate inheritance mechanism) |
| Value mutation model | No `set`; creates **nested bindings** and automatically restores the previous binding | `set`, `get`, `remove` mutate the current thread's data slot |
| Lifecycle | Has **dynamic boundaries** of `run/call`; automatically expires on exit, even on exceptions | Can persist for the entire lifetime of the thread unless `remove`d/restored |
| Data it should hold | Immutable metadata, read-only context such as request ID, tenant, tracing | Mutable thread state, legacy integration, per-thread caches *where genuinely appropriate* |
| Nested context | Inner binding **shadows** outer binding, then restores automatically | Must save previous value and restore manually; unconditional `remove` can break outer context |
| Child threads | Inherited when creating subtasks via `StructuredTaskScope` inside the binding (per version API) | `ThreadLocal` is normally **not inherited**; `InheritableThreadLocal` inherits at thread creation with different semantics |
| Large numbers of virtual threads | Often well-suited for one-way context with efficient sharing | Still works; many large thread-local states increase memory pressure/initialization cost |
| Typical risks | Mistakenly assuming propagation across all executors, storing mutable objects and sharing unsynchronized | Forgetting cleanup on reused threads, mutating context in deep layers, unintended state inheritance |
| Version support | Preview JDK 21–24; **standard from JDK 25** | Long-standing stable Java API, present in current JDKs |

**Not every `ThreadLocal` is bad or needs replacing.** It remains a valid, useful API when **per-thread mutable state** is required. Likewise, do not turn every parameter into a scoped value by default: important business inputs belong in method signatures for testability and readability.

## 4. How `ScopedValue` Works: Dynamically Bounded Bindings

### 4.1. Key and Value Are Two Separate Entities

A key is typically held in a `private static final` field:

```java
private static final ScopedValue<RequestContext> CURRENT =
        ScopedValue.newInstance();
```

`ScopedValue.newInstance()` creates **an initially unbound key**. It does not construct a request context and does not allocate a `RequestContext` object per thread. Only when executing:

```java
ScopedValue.where(CURRENT, requestContext).run(() -> processRequest());
```

can the call to `processRequest()` and nested calls within the **same dynamic extent** read `CURRENT.get()`. `where(...)` first creates a `ScopedValue.Carrier` (describing the mapping); **the actual binding is only active inside `run/call`**.

### 4.2. A Binding Is Not a Writable Variable Slot

`ScopedValue` has no `set` or `remove` methods. When execution reaches a callee that can see the key, it can call `get()` but cannot overwrite the active binding via `set`.

To change the value **temporarily** for one branch of execution, use a nested scope:

```java
ScopedValue.where(CURRENT, outer).run(() -> {
    // CURRENT.get() is outer
    ScopedValue.where(CURRENT, inner).run(() -> {
        // CURRENT.get() is inner
    });
    // CURRENT.get() automatically returns to outer
});
// CURRENT no longer has this call's binding
```

Nesting follows *dynamic scope*: `inner`'s binding merely shadows `outer` while the child branch runs. There is no need to call `remove` or mutate a field. If the child branch throws an exception, Java also restores the previous binding upon exit.

**Important limitation:** an unchangeable binding **does not mean the bound object is immutable**. If `CURRENT` points to an `ArrayList` or an object with setters, code with access can still modify the object's contents. To stay faithful to the "one-way data propagation" model, prefer `record`s/immutable objects; when mutable objects must be shared among subtasks, add synchronization and explicit thread-safety design.

### 4.3. Read Methods

| JDK 24 API | When to use | If the key is unbound |
| --- | --- | --- |
| `CURRENT.get()` | Context is mandatory | Throws `NoSuchElementException` |
| `CURRENT.isBound()` | Check before reading | `false` |
| `CURRENT.orElse(fallback)` | Meaningful default value exists | Returns `fallback` |
| `CURRENT.orElseThrow(supplier)` | Convert to a business exception | Throws exception created by supplier |
| `ScopedValue.where(KEY, value).run(Runnable)` | Execute block with no return value | Automatically restores binding after running |
| `ScopedValue.where(KEY, value).call(CallableOp)` | Execute block returning a value or checked exception | Automatically restores binding after running |

Multiple keys can be bound together:

```java
ScopedValue.where(REQUEST_ID, "req-42")
           .where(TENANT_ID, "tenant-A")
           .run(() -> serve());
```

`Carrier` is immutable: calling `where` on a carrier returns a new carrier with the extended/replaced mapping without modifying the old carrier. Per the Javadoc, bindings allow `null` values, so `isBound()` and `get() != null` **are not the same question**. For critical metadata, avoid `null` from the data design stage.

## 5. Java 24 Practice: One-Way Request Context Propagation

Create the file `ScopedRequest24.java`:

```java
public class ScopedRequest24 {
    // Record holds only Strings, keeping the context immutable.
    record RequestContext(String requestId, String tenantId) { }

    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    private static String repository() {
        RequestContext context = CONTEXT.get();
        return context.tenantId() + "/" + context.requestId();
    }

    private static String service() {
        // No need to pass RequestContext as a parameter through intermediate functions.
        return "read=" + repository();
    }

    public static void main(String[] args) {
        System.out.println("before=" + CONTEXT.isBound());

        ScopedValue.where(CONTEXT,
                new RequestContext("req-100", "tenant-A")).run(() -> {
            System.out.println(service());

            ScopedValue.where(CONTEXT,
                    new RequestContext("req-200", "tenant-B")).run(() -> {
                System.out.println("nested=" + repository());
            });

            // Original binding automatically restores after the nested branch.
            System.out.println("restored=" + repository());
        });

        System.out.println("after=" + CONTEXT.isBound());
    }
}
```

On **JDK 24**, compile/run with preview:

```bash
java --version
javac --version
javac --enable-preview --release 24 ScopedRequest24.java
java --enable-preview ScopedRequest24
```

Output:

```text
before=false
read=tenant-A/req-100
nested=tenant-B/req-200
restored=tenant-A/req-100
after=false
```

**On JDK 25 and later**, `ScopedValue` is a standard API. For a file using only `ScopedValue` and `record` like this example, `--enable-preview` is not needed:

```bash
javac ScopedRequest24.java
java ScopedRequest24
```

The filename keeps the `24` suffix to match the lesson; it does not mean the `ScopedValue` syntax is outdated or obsolete. If running on JDK 27, you can use `javac --release 25` to target the standard Java 25 API when the build system must support that runtime.

### 5.1. Returning Results and Handling Exceptions

`Carrier.call` is useful when the handler must return a value:

```java
static String handle(String requestId) {
    return ScopedValue.where(CONTEXT,
            new RequestContext(requestId, "tenant-A"))
            .call(() -> service());
}
```

If business logic needs to throw a checked exception, `CallableOp` supports propagating the exception type via `call`; the calling method must declare `throws` or `catch` appropriately. Whether `run` or `call` exits normally or with an exception, **the binding is still restored**. Do not call `CONTEXT.get()` outside scope without checking, or you will receive `NoSuchElementException`.

## 6. `ThreadLocal`: When You Need an Updatable Per-Thread State Slot

`ThreadLocal<T>` holds a **separate value per thread**, not a shared global field. Any code with a `ThreadLocal` reference can `get`, `set`, or `remove` **the executing thread's data slot**. This mechanism does not confine values to a single method call like `ScopedValue.where(...).run(...)`.

### 6.1. Example with Proper Cleanup

Create the file `ThreadLocalRequest.java`:

```java
public class ThreadLocalRequest {
    private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

    private static void repository() {
        System.out.println("repo=" + REQUEST_ID.get());
    }

    private static void handleRequest(String id) {
        REQUEST_ID.set(id);
        try {
            repository();
        } finally {
            REQUEST_ID.remove(); // Mandatory when threads can be reused
        }
    }

    public static void main(String[] args) {
        handleRequest("req-100");
        System.out.println("after=" + REQUEST_ID.get());
    }
}
```

Run using standard Java syntax, no preview required:

```bash
javac ThreadLocalRequest.java
java ThreadLocalRequest
```

Output:

```text
repo=req-100
after=null
```

`remove()` is especially important for **platform threads in a thread pool**, because the same thread may process many different requests. If cleanup is forgotten, a later request can see data from an earlier one, causing tenant isolation bugs or metadata leaks. With the **virtual thread-per-task** model, a thread typically terminates after one request, so the risk of leftovers on reused threads is lower, yet many large thread-local values still increase memory consumption, and state management does not become unnecessary.

### 6.2. Subtle Bug: `remove` Wipes Out the Outer Scope's Context

Suppose a framework already set `REQUEST_ID` and then calls a child method. If the child runs `REQUEST_ID.set("nested")` and finishes with `remove()`, the **outer method's binding does not automatically return**. To preserve nested state when `ThreadLocal` must be used, save and restore the previous value:

```java
static void nestedLegacyAction(String id) {
    String previous = REQUEST_ID.get();
    REQUEST_ID.set(id);
    try {
        repository();
    } finally {
        if (previous == null) {
            REQUEST_ID.remove();
        } else {
            REQUEST_ID.set(previous);
        }
    }
}
```

This pattern assumes `null` means **no request ID**. If the application distinguishes "no mapping" from "mapping with null value," `ThreadLocal.get()` alone does not carry enough state; design an explicit sentinel/holder or avoid null for context. `ScopedValue` eliminates most of this routine restoration burden via dynamic lexical binding.

### 6.3. When Should You Still Choose `ThreadLocal`?

`ThreadLocal` remains valid when there is **state genuinely tied to a thread that needs to change over time**, such as a legacy library with a tightly encapsulated per-thread mechanism, temporary per-thread diagnostic state, or integrations that require `ThreadLocal`/MDC. Still, verify:

- Do **multiple callees need to write state back to the caller**? `ScopedValue` does not support calling `set` back onto a binding; if that is the required contract, use an explicitly managed state object, return values, or `ThreadLocal` when it is truly per-thread state.
- **Who is responsible for cleanup?** Keep `set` and `remove` in a single helper or boundary with `try/finally`, rather than scattering them across the call stack.
- **Are threads reused?** If so, guarantee that no request context remains after the request.
- **Are there very many virtual threads?** Do not attach heavy objects to every thread just because the mechanism allows it; benchmark memory and initialization startup overhead.

Do not replace `ThreadLocal` mechanically if the library relies on mutability or if switching context propagation could break logging/tracing.

## 7. Propagating Context Across Virtual Threads: Limits of Inheritance

### 7.1. `ScopedValue` Does Not Follow Arbitrary Threads or Executors Automatically

A `ScopedValue` binding is tied to **the current thread** inside `run/call`. If code runs on a **completely independent thread**, such as an existing worker of an `ExecutorService` or a `CompletableFuture.supplyAsync(...)`, it **does not automatically have that binding**. Even `Thread.ofVirtual().start(...)` invoked inside the scope is not specified to automatically inherit all scoped values.

Do not rely on an accidental test outcome from an executor to conclude context propagated properly. For tasks running outside a structured task scope, **pass context explicitly** and rebind at the start of the task:

```java
// Snippet illustrating the principle while already inside a valid binding.
RequestContext snapshot = CONTEXT.get();
try (var executor = java.util.concurrent.Executors
        .newVirtualThreadPerTaskExecutor()) {
    var future = executor.submit(() ->
            ScopedValue.where(CONTEXT, snapshot)
                       .call(() -> service()));
    System.out.println(future.get());
}
```

This snippet uses `Future.get()`, so the enclosing method must declare or handle `InterruptedException`/`ExecutionException`. Capturing `snapshot` intentionally **does not** mean the executor copies scoped values automatically. If `RequestContext` holds sensitive data, passing it to async tasks requires permission and reference-lifetime controls.

### 7.2. **Structured** Inheritance via Java 24's `StructuredTaskScope`

This is the strongest pairing with virtual threads: when a `StructuredTaskScope` is **created while a binding is active**, subtasks forked via `fork` from that scope **inherit** the owner's scoped-value bindings captured at scope open. Waiting for subtasks in `close` keeps child thread lifetimes **within** the parent binding's dynamic extent.

Example **for JDK 24 only**, since `StructuredTaskScope.ShutdownOnFailure` is a preview API under JEP 499:

```java
import java.util.concurrent.StructuredTaskScope;

public class ScopedStructured24 {
    record RequestContext(String requestId, String tenant) { }
    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    private static String loadAccount() {
        return CONTEXT.get().tenant() + ":account";
    }

    private static String loadPermissions() {
        return CONTEXT.get().requestId() + ":permissions";
    }

    static String handle(RequestContext request) throws Exception {
        return ScopedValue.where(CONTEXT, request).call(() -> {
            try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
                var account = scope.fork(ScopedStructured24::loadAccount);
                var permissions = scope.fork(ScopedStructured24::loadPermissions);

                scope.join().throwIfFailed();
                return account.get() + " | " + permissions.get();
            }
        });
    }

    public static void main(String[] args) throws Exception {
        System.out.println(handle(new RequestContext("req-100", "tenant-A")));
    }
}
```

On **JDK 24**:

```bash
javac --enable-preview --release 24 ScopedStructured24.java
java --enable-preview ScopedStructured24
```

Expected output:

```text
tenant-A:account | req-100:permissions
```

Two subtasks can run on **two different virtual threads** while reading the same immutable context. If a subtask rebinds `CONTEXT` inside its own dynamic extent, the outer binding it inherited is unaffected. **Do not** rely on plain `ThreadLocal` to grant such inheritance automatically.

> **Version boundary:** Starting in **Java 25**, `ScopedValue` is standardized; **however**, `StructuredTaskScope` moved to the `StructuredTaskScope.open(...)` and `Joiner` API (JEP 505), remaining preview in subsequent JDKs. JDK 24's `ShutdownOnFailure` example is **not** source-compatible by default with JDK 25–27. Read the Javadoc of the exact target JDK when migrating.

### 7.3. `InheritableThreadLocal` Is a Different Mechanism

`InheritableThreadLocal` can provide an initial value to a child thread **at the moment the thread is created** (and `Thread.Builder` can configure whether to inherit). It **does not** automatically scope values to the lifetime of a `run/call`, nor does it enforce the same parent-child lifetime model as `StructuredTaskScope`. Inheritance can add overhead when creating large numbers of threads and may accidentally carry unwanted context.

Therefore, do not swap `ScopedValue` for `InheritableThreadLocal` merely because both use the word "inherit." With virtual-thread-per-request, clearly define **where the request boundary is**, **who creates subtasks**, **when completion and cleanup occur**, and what data is permitted to pass to child tasks.

## 8. Decision Matrix by Use Case

| Scenario | Usually reasonable choice | Why |
| --- | --- | --- |
| Passing `requestId`/`tenantId` from controller down multiple read-only layers | **`ScopedValue`** on JDK 25+ | Caller owns binding, callees only read, auto-expires at end of request |
| A method spanning 1–2 layers needing an ID for business decisions | **Explicit parameter** | Easy to test; important dependencies appear in the signature |
| Legacy code using `ThreadLocal` to mutate state across steps on one thread | **`ThreadLocal`** or refactor to a state object | `ScopedValue` has no `set` on the active binding |
| Logging correlation IDs in deep callbacks across framework layers | **`ScopedValue`** if boundaries/integrations are controlled | Avoids forgetting `remove`; needs adapter if logging framework still reads thread-local MDC |
| Legacy logging framework relying on MDC/`ThreadLocal` | **Keep adapter/`ThreadLocal` where needed** | Prevents losing context from modifying only one side of the pipeline |
| Propagating context to subtasks managed by `StructuredTaskScope` | **`ScopedValue` + version-appropriate task scope** | Structured binding inheritance; children finish before parent leaves binding |
| Arbitrary `CompletableFuture`/executor with no parent-child scope | **Pass explicitly then rebind** | Cannot assume inheritance from the calling thread |
| Each thread needs clearly bounded mutable scratch state | **`ThreadLocal`** if per-thread is truly needed | Permits updates, requires cleanup; consider memory with virtual threads |
| Context is a mutable object shared across multiple subtasks | **Design separate synchronization/ownership** | Neither API makes a mutable object thread-safe automatically |
| Data is a request-wide counter needing aggregation from subtasks | **Return values or proper concurrency primitives** | `ScopedValue` passes read-only one-way references; `ThreadLocal` does not aggregate across threads |

### Choose by Questions Rather Than Syntax

1. **Is the data a required parameter of the behavior?** If yes, consider explicit parameters.
2. **Is the value decided by the caller and only read by callees?** If yes, lean toward `ScopedValue`.
3. **Must callees `set` state that the caller reads back?** If yes, use return values/state objects, or `ThreadLocal` where genuinely per-thread.
4. **Should the value vanish at the end of the call or persist afterward?** If at the end of the call, dynamic scope excels; if for the thread's lifetime, `ThreadLocal` fits, provided there is a lifecycle contract.
5. **Are there new threads, executors, or nested tasks?** Define **explicit context propagation**; assume scoped-value inheritance only in structured cases supported by the API.
6. **Which JDK is actually running?** JDK 24 requires preview; JDK 25+ needs no preview solely for `ScopedValue`. Do not confuse its status with `StructuredTaskScope`.

## 9. Common Errors and Diagnostics

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `ScopedValue.get()` throws `NoSuchElementException` | Unbound, exited `run/call`, or running on a non-inheriting thread | Place `where(...).run/call(...)` at the request boundary; evaluate `isBound`/`orElse` and async propagation |
| Code calls `ScopedValue.where(...)` then `get()` on the next statement and fails | `where(...)` creates a **carrier**, does not bind the thread by itself | Must invoke `run` or `call` on the carrier |
| Outer `ScopedValue` changed after a nested branch | Mistaking rebind for permanent `set` | Nested bindings revert automatically; check whether the **object** itself was mutated |
| A subtask does not see owner's `ScopedValue` | Scope opened outside binding, or task created by an unstructured executor | Open `StructuredTaskScope` **inside** the binding; for independent executors, pass/rebind explicitly |
| Next request reads previous request's `ThreadLocal` | Forgot `remove` in thread pool or cleanup skipped on exception | Use `try/finally` at request boundary; clean up or restore properly |
| Nested `ThreadLocal` wipes out outer value | Callee called `remove()` instead of restoring previous value | Save previous state and restore, or switch to scoped binding if read-only |
| `ScopedValue` data mutates across subtasks | Bound a mutable object with shared writes | Use records/immutable values or proper synchronization |
| `ScopedValue` code fails to build on JDK 24 | Preview not enabled or compiler/runtime version mismatch | `javac --enable-preview --release 24`, `java --enable-preview`; verify `java --version` |
| Java 24 code using `ShutdownOnFailure` fails to build on JDK 27 | `StructuredTaskScope` API changed independently of `ScopedValue` | Update to `StructuredTaskScope.open(...)` and `Joiner` per target Javadoc |
| Too many scoped-value keys make code hard to follow | Scattered bindings and widely visible keys | Bundle related metadata into a `record RequestContext`; restrict key visibility |

## 10. Data Safety, Performance, and Deployment Rules

### 10.1. Security Context Needs Clear Boundaries

The Javadoc treats a `ScopedValue` key as a **capability**: code must have access to the key to read the binding. Therefore, keys are typically declared `private static final` with restricted read methods exposed to authorized layers. Still, this is **not** an authorization mechanism replacing authentication/authorization. Exposing the key or binding a mutable permissions object still creates risks of unauthorized reading or modification.

With `ThreadLocal`, a notable risk is **context leaking to subsequent requests** on pooled platform threads if cleanup is missed. With `ScopedValue`, prevent **binding at the wrong boundary** or passing context into async tasks beyond the intended lifecycle. Both must obey logging policies, avoid logging tokens/secrets, and test all exception paths.

### 10.2. Performance Is Secondary; Semantics Come First

`ScopedValue` is designed for a **relatively small number of keys**, using lookup caching and efficient structured inheritance, especially in applications with many virtual threads. **Do not** assume every `get` on every workload is always faster than `ThreadLocal`. Benchmark under your real workload, key count, and thread creation model.

Remember: using a hundred separate scoped values for a single request can degrade cache efficiency and design clarity. One `record RequestContext` bundling related metadata is usually simpler and easier to manage.

`ThreadLocal` is not banned on virtual threads; it is just that huge thread counts make heavy per-thread state costly in memory. Other Java 24 changes like Stream Gatherers, Class-File API, virtual thread carrier/synchronization improvements, AOT, and post-quantum cryptography do not alter the semantic contracts of `ScopedValue` or `ThreadLocal`. Evaluate each feature individually when upgrading.

### 10.3. Three Steps to Migrate from `ThreadLocal` to `ScopedValue`

1. **Classify all `ThreadLocal` usages:** read-only `get`, or frequent `set`/`remove`? If writes exist, identify whether they are **business updates** or merely context setup/cleanup.
2. **Move setup to the boundary:** replace `set(context)` at request start and `remove()` at the end with `ScopedValue.where(KEY, immutableContext).run/call(...)`. Turn data that needs updates into return values, messages, or objects with clear ownership.
3. **Audit async branches and integrations:** Structured Concurrency can inherit bindings; for thread pools, `CompletableFuture`, callbacks, or MDC-based loggers, add adapters or explicit context passing. Verify both output and data safety, not just compilation.

All changes should be tested on the target JDK, because `ScopedValue` is standard starting in 25 whereas the companion `StructuredTaskScope` API has a separate preview lifecycle.

## 11. Quick Testing Checklist

1. **Versions:** run `java --version` and `javac --version`; JDK 24 requires preview, JDK 25+ needs no preview solely for `ScopedValue`.
2. **Right direction:** caller binds, callees only read; document when a callee is allowed to rebind in a nested scope.
3. **Right lifecycle:** after `run/call` finishes (normally or via error), the binding must be restored or invalidated.
4. **Nesting:** test `outer → inner → outer` and verify no context remains after the request.
5. **Unbound:** test `get()`, `isBound()`, `orElse(...)` per business requirements.
6. **Multi-thread:** test two concurrent requests with distinct contexts; no cross-contamination of tenant/request ID.
7. **Child tasks:** test subtasks under the **target JDK's `StructuredTaskScope`**, distinct from executors that do not auto-inherit bindings.
8. **ThreadLocal compatibility:** test `finally` cleanup on success/error, nested restoration, reused thread pool state, and MDC.
9. **Data safety:** prefer immutable request contexts; avoid values holding mutable maps written concurrently without synchronization.
10. **Upgrades:** verify `ScopedValue` and `StructuredTaskScope` Javadoc separately for the target JDK; do not reuse Java 24 preview constructor patterns for Java 25–27.

## 12. Official Documentation by Version

1. [JEP 487 — Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487): goals and **JDK 24 preview** status.
2. [JDK 24 Javadoc — `ScopedValue`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.html) and [`ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.Carrier.html): `where`, `run`, `call`, `get`, `isBound`, rebinding, and inheritance accurate to JDK 24.
3. [Oracle JDK 24 — Scoped Values](https://docs.oracle.com/en/java/javase/24/core/scoped-values.html): confirms preview requirements and specification links.
4. [JDK 24 Javadoc — `ThreadLocal`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ThreadLocal.html) and [`InheritableThreadLocal`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/InheritableThreadLocal.html): per-thread values, `set/remove`, inheritance.
5. [JDK 24 Javadoc — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): binding inheritance into subtasks created within the scope (JEP 499 preview).
6. [JEP 506 — Scoped Values](https://openjdk.org/jeps/506) and [JDK 25 Javadoc — `ScopedValue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): **standardization milestone from Java 25**.
7. [JDK 27 Javadoc — `ScopedValue`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) and [`StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): verifies knowledge applicable on newer JDKs, distinguishing the standard status of scoped values from the preview status of structured concurrency.
