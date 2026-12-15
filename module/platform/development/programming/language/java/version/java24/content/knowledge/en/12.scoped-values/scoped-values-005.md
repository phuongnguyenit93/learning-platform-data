# Nested Scopes, Rebinding, and Restoring Context on Exceptions

> **Chapter: Scoped Values — Java 24.** `java.lang.ScopedValue<T>` passes context by **dynamic scope**: an upper-layer call binds a value to a key, and methods running inside that scope can read the binding without passing parameters through every intermediate layer. **JDK 24: JEP 487 — Scoped Values (Fourth Preview)**, requires `--enable-preview`. **Starting in JDK 25: JEP 506 — Scoped Values are final**, no preview flag is needed solely to use `ScopedValue`. This lesson focuses on **nested scopes**, **rebinding the same key**, and **automatic value restoration after a callback succeeds or throws an exception**, all of which remain valid principles. For new deployments, prefer a JDK distribution still receiving patches (e.g., JDK 25 LTS) rather than staying on non-LTS JDK 24 past its regular update cycle.

## 1. Why Do We Need a Clearly Scoped Context?

In web systems or task-processing tools, a request may travel through multiple layers:

```text
HTTP handler
  → application service
    → business service
      → audit/logger/repository
```

Deep layers may need `requestId`, `tenantId`, `locale`, or tracing information without wanting every method to take an extra parameter just to forward it along.

Two common prior approaches to passing context are:

- **Explicit parameters:** easy to understand and test, but can create long parameter lists when the data is used only deep in the call tree.
- **`ThreadLocal`:** attaches a value to a thread, but typically requires manual `set/remove` or restoring old values; deep code can also call `set`, and values risk outliving the request if mismanaged.

`ScopedValue` is designed for **one-way context propagation** from caller to downstream called methods: **binding** is effective only within an execution scope with clear boundaries. Data is accessed via a **key**; there is no `KEY.set(...)` to alter the binding midway.

Example:

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

static void logAction() {
    System.out.println("requestId=" + REQUEST_ID.get());
}

static void handleRequest(String requestId) {
    ScopedValue.where(REQUEST_ID, requestId)
            .run(() -> logAction());
}
```

`logAction()` takes no parameters yet sees the binding created by `handleRequest`. **When `run` returns, the binding created by this `run` call is no longer active**.

## 2. Model: Key, Binding, and Dynamic Scope

| Concept | Role |
| --- | --- |
| `ScopedValue<T>` | **Key** created with `ScopedValue.newInstance()`, typically held in `private static final` |
| Binding | **key → value** mapping active while executing an operation inside a scope |
| Dynamic scope | **Actual call chain** starting from `run`/`call` until the operation ends, including indirectly called methods |
| `ScopedValue.where(key, value)` | Creates a `ScopedValue.Carrier` holding the mapping to be bound when `run` or `call` begins |
| `Carrier.run(Runnable)` | Runs an operation **without a return value**, automatically unbinding after completion |
| `Carrier.call(CallableOp)` | Runs an operation **with a return value**, able to declare and propagate checked exceptions |
| `key.get()` | Reads the bound value in the current thread's dynamic scope |
| `key.isBound()` | Checks whether the key has a binding on the current thread |
| `key.orElse(fallback)` | Gets the binding or a fallback value when unbound |

**Unlike the lexical scope of local variables.** A method defined elsewhere can still access the binding if it is **called while** the dynamic scope is active, provided it has access to the key object.

```mermaid
flowchart TD
    A["No binding for REQUEST_ID"] --> B["where(REQUEST_ID, A).run(...)"]
    B --> C["Scope A: get() = A"]
    C --> D["where(REQUEST_ID, B).run(...)"]
    D --> E["Scope B: get() = B"]
    E --> F["Exit scope B: restore A"]
    F --> G["Exit scope A: key is unbound again"]
```

**A shared key does not mean a shared value:** `ScopedValue` bindings are **per-thread**. Two requests running on two threads can use the same `private static final ScopedValue<String>` yet see **two different values**.

## 3. Nested Scopes: Which Bindings Does the Inner Layer Inherit?

A method may be invoked inside a scope that already holds a binding, and then create **a nested scope**. If the new scope binds only a different key, bindings from the outer scope remain visible.

```java
import java.lang.ScopedValue;

public class NestedScopesDemo {
    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();
    private static final ScopedValue<String> LOCALE =
            ScopedValue.newInstance();

    static void printContext(String stage) {
        System.out.println(stage
                + ": tenant=" + TENANT.get()
                + ", locale=" + LOCALE.orElse("default"));
    }

    public static void main(String[] args) {
        ScopedValue.where(TENANT, "shop-a").run(() -> {
            printContext("outer");

            ScopedValue.where(LOCALE, "vi-VN").run(() -> {
                printContext("inner");
            });

            printContext("outer again");
        });

        System.out.println("tenant bound after run? " + TENANT.isBound());
    }
}
```

Output:

```text
outer: tenant=shop-a, locale=default
inner: tenant=shop-a, locale=vi-VN
outer again: tenant=shop-a, locale=default
tenant bound after run? false
```

**Why?** Inside the `LOCALE` scope, `TENANT` is not rebound, so it still sees `shop-a` from the outer scope. When the `LOCALE` scope finishes, the `LOCALE` binding is removed, while the outer scope's `TENANT` remains. Only when the `TENANT` scope finishes does `TENANT` return to its initial state.

The precedence rule is **last active dynamic binding wins for each key**, without replacing all keys simultaneously.

## 4. Rebinding the Same Key: Temporarily Overriding and Automatically Reverting

**Rebinding** means creating a new dynamic scope with the **same key** but a **different value**. Inside the new scope, `get()` sees the new value. When that scope finishes, the previous value is **automatically restored**.

```java
import java.lang.ScopedValue;

public class RebindingDemo {
    private static final ScopedValue<String> ROLE =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(ROLE, "viewer").run(() -> {
            System.out.println("1. outer: " + ROLE.get());

            ScopedValue.where(ROLE, "reviewer").run(() -> {
                System.out.println("2. inner: " + ROLE.get());

                ScopedValue.where(ROLE, "temporary-admin").run(() -> {
                    System.out.println("3. deepest: " + ROLE.get());
                });

                System.out.println("4. restored inner: " + ROLE.get());
            });

            System.out.println("5. restored outer: " + ROLE.get());
        });

        System.out.println("6. unbound: " + ROLE.isBound());
    }
}
```

Output:

```text
1. outer: viewer
2. inner: reviewer
3. deepest: temporary-admin
4. restored inner: reviewer
5. restored outer: viewer
6. unbound: false
```

Note: the name `ROLE` here is only to illustrate **context data**. Do not use rebinding a string `"temporary-admin"` as a **security privilege-escalation mechanism**. Authorization must rely on trustworthy authentication/authorization; a `ScopedValue` does not itself restrict what values application code may pass in.

### Difference Between Rebinding and Mutating a Value's Contents

```java
ScopedValue.where(ROLE, "viewer")
        .run(() -> ScopedValue.where(ROLE, "reviewer")
                .run(() -> System.out.println(ROLE.get())));
```

Here **the new binding shadows the old binding** for an execution block. The API does not reassign the `ROLE` field. If `ROLE` holds a reference to a **mutable** object, methods can still mutate **the object's internal state**; `ScopedValue` only constrains **how bindings change**, and does not automatically make every value immutable.

For this reason, use `record`, `String`, immutable configs, unmodifiable lists, etc., as values whenever possible.

## 5. Restoring Context When a Callback Throws an Exception

The biggest strength of Scoped Values is **structured binding restoration**: `Carrier.run` and `Carrier.call` tear down the binding created by the scope when the callback finishes, **whether it returns normally or throws an exception**.

### Complete Example: Exception Inside a Nested Scope

Create **`ScopedValueExceptionDemo.java`**:

```java
import java.lang.ScopedValue;

public class ScopedValueExceptionDemo {
    private static final ScopedValue<String> TRACE_ID =
            ScopedValue.newInstance();

    static void failInNestedScope() {
        ScopedValue.where(TRACE_ID, "inner-trace").run(() -> {
            System.out.println("inside inner = " + TRACE_ID.get());
            throw new IllegalStateException("downstream failed");
        });
    }

    public static void main(String[] args) {
        System.out.println("before: bound=" + TRACE_ID.isBound());

        ScopedValue.where(TRACE_ID, "outer-trace").run(() -> {
            System.out.println("outer before = " + TRACE_ID.get());

            try {
                failInNestedScope();
            } catch (IllegalStateException error) {
                System.out.println("caught = " + error.getMessage());
            }

            // Exception from nested scope was caught; outer binding remains active.
            System.out.println("outer restored = " + TRACE_ID.get());
        });

        // Once outer run returns, no binding remains for TRACE_ID.
        System.out.println("after: bound=" + TRACE_ID.isBound());
    }
}
```

Expected output:

```text
before: bound=false
outer before = outer-trace
inside inner = inner-trace
caught = downstream failed
outer restored = outer-trace
after: bound=false
```

**Step-by-step explanation:**

1. Before `run`, `TRACE_ID` is unbound.
2. The outer scope binds `outer-trace`.
3. The inner scope rebinds `TRACE_ID` to `inner-trace` and then throws `IllegalStateException`.
4. As stack unwinding passes through the inner scope's `Carrier.run`, the **inner** binding is removed **before** control reaches the `catch` outside the inner scope.
5. The `catch` runs **inside the outer scope**, so `TRACE_ID.get()` sees `outer-trace` again.
6. The outer scope finishes, and `TRACE_ID` returns to unbound.

This is semantically equivalent to a `try/finally` block restoring context, except API users **do not have to write `finally` manually to reset bindings**.

### What If the Outer Scope Itself Throws an Exception?

```java
try {
    ScopedValue.where(TRACE_ID, "request-123").run(() -> {
        throw new IllegalArgumentException("request rejected");
    });
} catch (IllegalArgumentException error) {
    // Once run() has been exited, the "request-123" binding no longer exists.
    System.out.println("bound in catch = " + TRACE_ID.isBound());
}
```

Output: `bound in catch = false` (if the key was unbound beforehand). If the call was inside **an enclosing outer scope that already bound this key**, the `catch` block will see **that enclosing scope's binding** rather than unbound.

**Do not confuse restoration with data rollback:** `run/call` only automatically restores **bindings**. It **does not roll back** database writes, collection updates, I/O side effects, or mutations to a mutable object pointed to by the value.

## 6. `Carrier.call` and Checked Exceptions: Returning Results While Preserving Proper Context

`Carrier.run` accepts a `Runnable`, suited for operations with no return value and no declared checked exceptions. When you must **return a value** or **throw checked exceptions**, use `Carrier.call` with `ScopedValue.CallableOp`.

```java
import java.io.IOException;
import java.lang.ScopedValue;

public class ScopedValueCallDemo {
    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();

    static String readRemoteValue(boolean fail) throws IOException {
        if (fail) {
            throw new IOException("remote endpoint unavailable");
        }
        return "value-for-" + REQUEST.get();
    }

    static String execute(boolean fail) throws IOException {
        return ScopedValue.where(REQUEST, "req-42")
                .call(() -> readRemoteValue(fail));
    }

    public static void main(String[] args) {
        try {
            System.out.println(execute(false));
            execute(true);
        } catch (IOException error) {
            System.out.println("caught: " + error.getMessage());
        }

        System.out.println("bound after call? " + REQUEST.isBound());
    }
}
```

Output:

```text
value-for-req-42
caught: remote endpoint unavailable
bound after call? false
```

**Exact behavior:**

- `call` forwards the callback's return value to the caller.
- Checked exception `IOException` is **propagated outward** after the scope has been torn down.
- `REQUEST` does not leak outside the operation.
- If the callback throws `RuntimeException` or `Error`, the binding is still restored along that exit path (leaving aside cases where the JVM halts abruptly outside normal stack unwinding).

Do not use `run` to hide checked exceptions by catching and swallowing them. Use `call` when errors are part of the method contract.

## 7. Multiple Bindings in One `Carrier`: Distinct from Nested Scopes

`ScopedValue.where(key, value)` returns **`ScopedValue.Carrier`**. A Carrier can contain **multiple mappings**, and calling `where` on a Carrier creates a **new Carrier** without mutating the old Carrier.

```java
import java.lang.ScopedValue;

public class CarrierDemo {
    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();
    private static final ScopedValue<String> LOCALE =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.Carrier tenantOnly =
                ScopedValue.where(TENANT, "north");
        ScopedValue.Carrier both =
                tenantOnly.where(LOCALE, "vi-VN");

        tenantOnly.run(() -> {
            System.out.println("tenantOnly = " + TENANT.get());
            System.out.println("locale bound? " + LOCALE.isBound());
        });

        both.run(() -> {
            System.out.println(TENANT.get() + " / " + LOCALE.get());
        });
    }
}
```

Output:

```text
tenantOnly = north
locale bound? false
north / vi-VN
```

**Distinguishing two techniques:**

| Usage | What happens |
| --- | --- |
| `ScopedValue.where(A, a).where(B, b).run(op)` | **One dynamic scope**, both `A` and `B` bound together for `op` |
| `ScopedValue.where(A, a).run(() -> ScopedValue.where(B, b).run(op))` | **Two nested scopes**; scope `B` finishes first, then scope `A` |
| `ScopedValue.where(A, a).where(A, b).run(op)` | **One Carrier**; the later mapping for the same key `A` is `b` |
| `ScopedValue.where(A, a).run(() -> ScopedValue.where(A, b).run(op))` | **Rebinding via nested scopes**; inside `op` reads `b`, then restores `a` |

Chaining a Carrier is not "running two scopes sequentially": bindings take effect **only inside `run` or `call`**. `Carrier.get(key)` reads a mapping **stored in the Carrier**, not the thread's active dynamic binding; whereas `key.get()` reads the binding **currently active** while the callback executes.

## 8. Out-of-Scope Access and `NoSuchElementException`

Use `get()` when **the caller is guaranteed to be inside a scope** with the appropriate binding. If the key is unbound on the current thread, `get()` throws `java.util.NoSuchElementException`.

```java
private static final ScopedValue<String> CORRELATION =
        ScopedValue.newInstance();

static void demonstrate() {
    System.out.println(CORRELATION.isBound());      // false
    System.out.println(CORRELATION.orElse("none"));  // none

    try {
        System.out.println(CORRELATION.get());
    } catch (java.util.NoSuchElementException expected) {
        System.out.println("No correlation-id in scope");
    }
}
```

This is a method and field snippet to place inside a class; it is not a standalone runnable file.

| API | When to use | When unbound |
| --- | --- | --- |
| `isBound()` | Want to branch on presence | Returns `false` |
| `orElse(value)` | Have a valid business default | Returns the default |
| `orElseThrow(exceptionSupplier)` | Want to report a clear domain error | Throws the exception created by supplier |
| `get()` | Binding must exist by contract | Throws `NoSuchElementException` |

For example, if `TENANT` must be assigned before reading customer data, choosing to **throw explicitly** is better than using an arbitrary default tenant. A silent default in a multi-tenant system can violate data access boundaries.

**Note:** Carrier allows `null` bindings under `where`'s contract, so do not infer `key.isBound()` from `key.get() != null`. In business code, prefer validated non-null values to avoid ambiguity.

## 9. Per-Thread Binding and Relationship with Virtual Threads

`ScopedValue` is a way to pass context with **a dynamic lifetime on the executing thread**, **not a mutable global variable**. The same key can be bound to two different values in two virtual threads.

```java
import java.lang.ScopedValue;

public class IsolatedThreadsDemo {
    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();

    public static void main(String[] args) throws InterruptedException {
        Thread t1 = Thread.ofVirtual().start(() ->
                ScopedValue.where(REQUEST, "request-1").run(() ->
                        System.out.println("t1=" + REQUEST.get())));

        Thread t2 = Thread.ofVirtual().start(() ->
                ScopedValue.where(REQUEST, "request-2").run(() ->
                        System.out.println("t2=" + REQUEST.get())));

        t1.join();
        t2.join();

        System.out.println("main bound? " + REQUEST.isBound());
    }
}
```

`t1` and `t2` may print in either order, but each thread still reads **its own value**. The main thread does not receive the bindings of the two virtual threads.

### No Default Inheritance into Manually Created Threads

```java
ScopedValue.where(REQUEST, "parent-request").run(() -> {
    Thread child = Thread.ofVirtual().start(() ->
            System.out.println("child bound? " + REQUEST.isBound()));
    child.join();
});
```

The snippet above is **illustrative only**: `Thread.join()` throws `InterruptedException`, so it must be placed in a method with an appropriate `throws` clause or caught. If using only `Runnable` inside `run()`, handle checked exceptions inside the lambda or use `call()` to propagate them.

The key point is that **independently started threads do not automatically inherit scoped-value bindings** just because the parent is inside `ScopedValue.where(...).run`. The structured supported case is **`StructuredTaskScope`**, where bindings are **captured when the scope is opened**, and subtasks created via `fork` inside the scope inherit those bindings.

## 10. Inheriting Bindings in Structured Concurrency: Only Structured Form Is Safe

The following example uses **JDK 24's `StructuredTaskScope`**, which is a **separate preview API** (JEP 499). The goal is to illustrate a binding-inheriting scope, **not to recommend keeping JDK 24's Structured Concurrency API syntax on JDK 25+**.

```java
import java.lang.ScopedValue;
import java.util.concurrent.StructuredTaskScope;

public class InheritedScopedValue24 {
    private static final ScopedValue<String> TRACE =
            ScopedValue.newInstance();

    static String query() throws InterruptedException {
        return ScopedValue.where(TRACE, "trace-parent").call(() -> {
            try (var scope = new StructuredTaskScope<String>()) {
                var child = scope.fork(() -> {
                    // Subtask forked from scope inherits the captured binding.
                    String inherited = TRACE.get();

                    return ScopedValue.where(TRACE, "trace-child")
                            .call(() -> TRACE.get() + " <- " + inherited);
                });

                scope.join();
                return child.get();
            }
        });
    }

    public static void main(String[] args) throws InterruptedException {
        System.out.println(query());
        System.out.println("outside bound? " + TRACE.isBound());
    }
}
```

Compile/run with JDK 24:

```sh
javac --enable-preview --release 24 InheritedScopedValue24.java
java --enable-preview InheritedScopedValue24
```

Output:

```text
trace-child <- trace-parent
outside bound? false
```

**Three points to remember:**

1. The scope is opened **while `TRACE=trace-parent` is bound**.
2. The forked subtask inherits the `trace-parent` binding and can then **rebind privately** to `trace-child` within a child scope.
3. Rebinding in a subtask **does not modify the owner's binding**. `try-with-resources` closes the task scope **before** the outer binding is removed.

**Mandatory constraint:** opening `StructuredTaskScope` captures current bindings. If the owner opens a task scope and then tries to `fork` inside a new scope whose bindings **differ** from when the task scope was opened, a **`StructureViolationException`** may occur. This check prevents a subtask from referencing a binding that the owner could tear down while the subtask is still running.

### Different Structured Concurrency Versions Use Different APIs

- **JDK 24:** `new StructuredTaskScope<>()`, `fork`, `join` — **preview JEP 499**.
- **JDK 25:** opened via `StructuredTaskScope.open(...)` and `Joiner` — **preview JEP 505**.
- **JDK 27:** continues `open`/`Joiner` — **preview JEP 533**, with differences in `join` failure types compared to earlier previews.

Starting in JDK 25, **`ScopedValue` is final**, while **Structured Concurrency remains preview** in JDK 27. When an example uses both, **whether `--enable-preview` is needed depends on the other APIs being used**, not `ScopedValue` itself.

## 11. Exceptions, Cleanup, and Structured Scopes: Principles to Keep

When implementing scoped context in request handling, distinguish three mechanisms:

| Mechanism | What is guaranteed | What is **not** guaranteed |
| --- | --- | --- |
| `ScopedValue.where(...).run/call` | Binding is restored whether callback exits normally or via exception | Does not roll back side effects in DB, files, HTTP |
| Nested rebinding | After nested scope exits, the previous binding of the same key reappears | Does not reset internal state of mutable objects |
| `try-with-resources` of `StructuredTaskScope` | Subtask lifecycle is closed structurally, preventing tasks from outliving the scope | Does not immediately cancel a task that ignores interruption |
| `ThreadLocal.remove()` | Can clear value if called along all paths | Not called automatically on exceptions if `finally` is forgotten |
| Exception propagation via `Carrier.call` | Checked/runtime exceptions propagate to caller after restoring binding | Does not automatically translate domain errors or retry |

For request-handling code:

```java
static String withRequest(String requestId)
        throws java.io.IOException {
    return ScopedValue.where(REQUEST_ID, requestId).call(() -> {
        try (var connection = openConnection()) {
            return loadData(connection);
        }
    });
}
```

This is an **illustrative pattern**, assuming `openConnection` and `loadData` are defined elsewhere. The binding is restored by `call`; the connection resource is closed by `try-with-resources`. Both mechanisms **complement** each other rather than replacing one another.

**Risk when intentionally breaking structure:** `Carrier.run/call` can detect **a structured task scope left unclosed before the dynamic scope exits**, close the associated scope, and report **`StructureViolationException`**. Do not write code that lets tasks run longer than the request while hoping bindings remain valid. Every child work scope must finish or be properly cancelled/closed before exiting the binding scope.

## 12. When to Use ScopedValue, When to Pass Parameters, and When to Use ThreadLocal?

| Need | Suitable choice |
| --- | --- |
| Parameter used directly in a few methods | Pass **explicit parameters** |
| Pass one-way context through a multi-layer call tree | **ScopedValue** |
| Temporarily override context in a child method | **ScopedValue nested rebinding** |
| Context must be restored after checked exceptions | **`ScopedValue.where(...).call(...)`** |
| Context needs structured inheritance into virtual thread subtasks | **ScopedValue + StructuredTaskScope** for the target JDK |
| Legacy library requires `ThreadLocal` API | Can keep **ThreadLocal** at the compatibility boundary with `try/finally` |
| Mutable state needing updates from multiple places | Use suitable object/state management; **ScopedValue does not replace synchronization models** |
| Independent background work continuing after the request ends | Pass snapshot/context **explicitly** to the message/task; do not stretch the dynamic scope |

`ScopedValue` is not "a new `ThreadLocal` replacing every `ThreadLocal`." Its strengths are **well-bounded lifetime, one-way propagation, and automatic restoration**. If the requirement is writing/modifying thread-local state from a deep method, revisit the design rather than trying to emulate `set` with nested scopes.

## 13. Design Rules for Tenant, Trace, and Sensitive Data

1. **Keys should be `private static final`:** only classes with access to the key can call `get()`. Do not expose keys holding sensitive context to untrusted code.
2. **Use immutable values:** e.g., `record RequestContext(String traceId, String tenantId)`. Rebinding does not clone objects.
3. **Validate at the boundary:** verify tenant and access permissions **before binding**; do not use `ScopedValue` as an authorization barrier.
4. **One scope per request:** bind before invoking services, and close the scope when the request ends.
5. **Catch errors at the right layer:** use `call` to preserve checked exceptions; translate exceptions to service error codes after ensuring cleanup.
6. **Do not store request-bound keys/values in global caches** or callbacks outliving the request without an explicit lifetime contract.
7. **Do not log the entire context object:** log only appropriate trace/correlation info; avoid tokens, keys, and personal data.
8. **Use only `StructuredTaskScope` for structured inheritance**, without implicitly assuming every `CompletableFuture`, executor, or virtual thread receives bindings.

### Example of Immutable Context Design

```java
record RequestContext(String requestId, String tenantId) {}

private static final ScopedValue<RequestContext> CONTEXT =
        ScopedValue.newInstance();

static void dispatch(RequestContext validatedContext) {
    ScopedValue.where(CONTEXT, validatedContext).run(() -> {
        serviceLayer();
    });
}

static void serviceLayer() {
    String tenant = CONTEXT.get().tenantId();
    // Use tenant already verified at the boundary.
}
```

This is a snippet to place in an appropriate class. `record` guarantees only `final` fields; if the record holds mutable objects, there is no deep immutability; with two `String`s as in the example, the value can be shared more safely.

## 14. Running Correctly by Java Version

| JDK | `ScopedValue` Status | How to build/run |
| --- | --- | --- |
| Java 21–24 | Preview (Java 24 is **JEP 487, fourth preview**) | Use preview flags **matching the compiler/runtime version** |
| **Java 25 LTS** | **Final, JEP 506** | No `--enable-preview` needed **solely to use ScopedValue** |
| Java 26, Java 27 | Official `ScopedValue` API | Do not reuse old preview syntax; check the target JDK's own API |
| Also using Structured Concurrency in Java 25–27 | Structured Concurrency remains preview | Still requires preview flags **for StructuredTaskScope** |

### Reproducing This Lesson with JDK 24

```sh
java --version
javac --version

javac --enable-preview --release 24 ScopedValueExceptionDemo.java
java --enable-preview ScopedValueExceptionDemo
```

**Both `java` and `javac` must actually belong to JDK 24.** `--release 24` does not enable preview on its own; `--enable-preview` on a JDK 25 compiler does not resurrect Java 24's preview either.

### Running Stable Syntax on JDK 25

```sh
java --version
javac --version

javac --release 25 ScopedValueExceptionDemo.java
java ScopedValueExceptionDemo
```

This example uses only **`ScopedValue`**, without `StructuredTaskScope`; therefore it **needs no preview** starting in Java 25. The `InheritedScopedValue24.java` example in section 10 **still needs preview on JDK 24** and must **have its `StructuredTaskScope` part rewritten** when upgrading to JDK 25+.

Class files compiled with JDK 24 preview may carry **major 68, minor 65535**. Do not take preview classes directly from JDK 24 and run them on a newer JVM by adding `--enable-preview`; **recompile from source** and test on the target JDK.

## 15. Test Matrix and Common Errors

| Test case | Action | Expected |
| --- | --- | --- |
| Unbound key | `KEY.isBound()` | `false` |
| Reading unbound key | `KEY.get()` | `NoSuchElementException` |
| Single scope | `where(KEY, A).run(...)` | Inside scope reads A; after scope returns to previous state |
| Two nested keys | Bind A first, B inside | Inside scope B sees both A and B; afterward only A |
| Rebinding same key | A → B → C via nested runs | C → B → A → prior initial state |
| Nested exception | Scope B throws `IllegalStateException` | Outside B yet inside A, key reads A again |
| Outer exception | Scope A throws exception and is caught outside | A's binding is removed |
| Checked exception | `Carrier.call` throws `IOException` | Error propagates to caller; binding already restored |
| Two virtual threads | Each thread binds the same key to a different value | Each thread reads its own value |
| Starting independent thread | Child created inside parent binding without StructuredTaskScope | Do not rely on implicit inheritance |
| StructuredTaskScope inheritance | Open scope inside binding, fork, then join/close | Subtask inherits binding; no context leaks after scope |
| Structure violation | Fork when bindings do not match task scope opening | Structure violation detected; not usable as context passing |
| JDK upgrade | Clean build from JDK 24 to 25+ | `ScopedValue` is final, drop unneeded flags; check other APIs separately |

### Symptoms and Troubleshooting

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| `NoSuchElementException` when calling `get()` | Reading outside dynamic scope or on a thread without passed context | Bind at appropriate boundary or use meaningful `orElseThrow` |
| Old value still seen after nested call | **By design**: nested rebind ended | If the new value is needed longer, change the caller's binding scope; do not expect persistent `set` |
| After catching exception, `get()` sees outer binding | **By design**: inner binding was restored | Review whether `catch` is placed inside or outside the scope |
| `Carrier.where(...)` does not modify the old carrier | Carrier is **immutable** | Keep the new Carrier returned by `where` |
| Context missing in `CompletableFuture` | No binding inheritance contract across arbitrary executors | Pass snapshot explicitly or use structured `StructuredTaskScope` |
| `StructureViolationException` | Task scope exited with invalid lifetime or bindings mismatched at fork | Close/join task scope before dynamic scope ends |
| Java 24 compiler rejects `ScopedValue` | Missing `--enable-preview` or wrong JDK | Use JDK 24 and full compile/run flags |
| Java 25+ compiler reports `StructuredTaskScope` as preview | ScopedValue is final, but Structured Concurrency remains preview | Review the exact JDK and JEP for `StructuredTaskScope` |

## 16. Project Adoption Checklist

- [ ] Clearly identify **which keys** will be bound, **what values**, and **what lifetime**.
- [ ] Use **`private static final ScopedValue<T>`** whenever feasible; never grant untrusted code access to keys holding sensitive data.
- [ ] Values should be **immutable**; if mutable, accept responsibility for synchronization.
- [ ] Understand that **nested scopes shadow outer bindings**, and leaving the inner scope **restores** the outer binding.
- [ ] Test both **success** and **exception** paths; do not write manual binding cleanup.
- [ ] Use **`call`** when the operation returns a value or declares checked exceptions.
- [ ] Define unbound behavior using `get`, `isBound`, `orElse`, `orElseThrow`.
- [ ] With virtual threads and subtasks, use **structured inheritance** or explicit context passing; never assume automatic inheritance into arbitrary threads.
- [ ] Do not keep `StructuredTaskScope` open past the binding scope; `fork` must match the bindings at scope creation.
- [ ] Separate the statuses of the two APIs: **Scoped Values are final since Java 25**, **Structured Concurrency remains preview in Java 27**.
- [ ] Recompile from source when upgrading and test nested rebinding, exceptions, cancellation, and zero request-context leakage.
- [ ] Choose a JDK/vendor/patch release still receiving security updates; do not stay on non-LTS Java 24 just for Scoped Values.

**Conclusion:** `ScopedValue` is designed to **bind context for a bounded execution span**; nested scopes allow **temporary rebinding**, and the JVM/API **automatically restores the previous binding** regardless of whether the callback succeeds or throws an exception. Starting in Java 25, this mechanism is a standard Java API. When combining with concurrent tasks, follow the target JDK's structured concurrency rules to prevent context from escaping its scope.

## Official References

- [JEP 487 — Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487) — status and API design in JDK 24.
- [Java SE 24 — `ScopedValue<T>`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.html) — dynamic scope, per-thread binding, rebinding, unbound access, and inheritance.
- [Java SE 24 — `ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — `where`, `run`, `call`, restoration even on exceptions, and Carrier immutability.
- [Oracle JDK 24 — Scoped Values](https://docs.oracle.com/en/java/javase/24/core/scoped-values.html) — version-accurate preview guide.
- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506) — standardization in Java 25.
- [Java SE 25 — `ScopedValue<T>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html) — final API and enduring rules.
- [Java SE 25 — `ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — `run/call` restoration, chained bindings.
- [Oracle JDK 25 — Scoped Values](https://docs.oracle.com/en/java/javase/25/core/scoped-values.html) — guide for the official API.
- [Java SE 26 — `ScopedValue<T>`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ScopedValue.html) — confirms nested rebinding and scope behavior.
- [Java SE 24 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — inheritance, fork rules, and task scope lifecycle in Java 24.
- [Java SE 27 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — binding inheritance and current preview API.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — reference for JDK lifecycles and update policies.
