# Binding Multiple Keys and Overriding Values in Nested Scopes

## 1. Problem and Objectives

In modern Java applications, a processing flow often needs to carry multiple pieces of context: request identifier, current tenant, audit mode, locale, or logging metadata. Passing all of this through every method parameter bloats intermediate layer signatures; putting it into a global variable or a freely mutable `ThreadLocal` risks leaking data across requests.

**ScopedValue** is an API in **java.lang** finalized in **Java 25 (JEP 506)**. It lets you associate a key with a value for a structured execution duration, read the value in deeper calls, and temporarily **rebind** the key inside nested scopes. When the block finishes normally or throws an exception, the new binding is removed and the previous binding reappears.

The lesson **Binding Multiple Keys and Overriding Values in Nested Scopes**, part of the **ScopedValue** chapter in the **JAVA_VERSION_JAVA25** track, focuses on two capabilities ready for immediate use:

1. **Combining multiple keys** via chained **ScopedValue.where(key1, value1).where(key2, value2)...run(...)**.
2. **Time-bounded overriding** of one or more keys using **nested run/call** invocations while preserving other keys from the outer scope.

After this lesson, you will distinguish the two override forms of **Carrier** and **dynamic scope**, understand unbound cases and null values, test restoration on failure, recognize limits when crossing threads, and avoid anti-patterns around security or mutable state.

**Compatibility scope:** the code snippets use the **official Java 25** `ScopedValue` API, without requiring **--enable-preview**. In Java 25, **Structured Concurrency/StructuredTaskScope** is still in preview, so this lesson **does not require** enabling it and does not base runnable examples on it.

## 2. Three Concepts to Separate: Key, Carrier, and Dynamic Scope

A **ScopedValue<T>** is a typed **key**, not a global value box. Keys are typically created once:

~~~java
private static final ScopedValue<String> TENANT = ScopedValue.newInstance();
private static final ScopedValue<String> REQUEST_ID = ScopedValue.newInstance();
~~~

No import is needed because **ScopedValue** resides in **java.lang**. These **static final** keys serve as identities for accessing bindings; they have no default value immediately after creation.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Key** | Object identifying a value of type T in the current scope. | **ScopedValue<String> TENANT** |
| **Binding** | Temporary association between a key and a value within an execution scope. | TENANT bound to tenant-a |
| **Carrier** | Immutable set of key → value mappings prepared before running code. | TENANT=tenant-a, REQUEST_ID=req-42 |
| **Dynamic scope** | Direct or indirect execution inside **run/call**; not limited to a single lambda's braces. | handleRequest() calls service() then repository() |
| **Rebinding** | Creating a new binding for a key already bound in an outer scope. | TENANT temporarily changed to tenant-b |
| **Restoration** | When the nested scope ends, the outer binding is automatically restored. | TENANT returns to tenant-a |

~~~mermaid
flowchart TD
    A["Unbound"] --> B["Carrier: TENANT=a, REQUEST=r1"]
    B --> C["run outer: TENANT=a, REQUEST=r1"]
    C --> D["run inner: TENANT=b; REQUEST remains r1"]
    D --> E["inner ends: TENANT=a, REQUEST=r1"]
    E --> F["outer ends: both revert to previous state"]
~~~

**Dynamic scope** means code invoked **deep inside** the lambda, even across multiple service methods, can still read the same key while executing within the same execution scope/thread. Conversely, **a Carrier only holds prepared mappings** and does not activate any binding for the current thread until **run/call** runs.

## 3. Applicable Java 25 API Reference

| API | Purpose | Key Points |
| --- | --- | --- |
| **ScopedValue.newInstance()** | Creates a new key. | Initially unbound on every thread. |
| **ScopedValue.where(KEY, value)** | Creates a Carrier with one mapping. | Does not execute tasks or change active bindings yet. |
| **carrier.where(OTHER, value)** | Returns a **new Carrier** adding or replacing a mapping. | Previous Carrier is unmodified. |
| **carrier.run(Runnable)** | Runs a void task with all mappings bound. | Auto-restores on completion or throw. |
| **carrier.call(CallableOp)** | Runs a value-returning task; may throw checked exceptions. | Result and exception propagate outward. |
| **KEY.get()** | Reads the key's binding on the current thread. | Throws **NoSuchElementException** if unbound. |
| **KEY.isBound()** | Checks if the key is bound on the current thread. | Does not imply the value is non-null. |
| **KEY.orElse(fallback)** | Returns fallback only when **unbound**. | If bound to null, returns null. |
| **KEY.orElseThrow(supplier)** | Throws a custom exception if the key is unbound. | Ideal for mandatory context. |
| **carrier.get(KEY)** | Reads a mapping stored inside the Carrier. | Not **KEY.get()** of the current scope. |

API references: [ScopedValue Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html) and [ScopedValue.Carrier Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html).

### Two Important Points About Timing

~~~java
ScopedValue<String> key = ScopedValue.newInstance();
ScopedValue.Carrier carrier = ScopedValue.where(key, "ready");

System.out.println(carrier.get(key)); // ready: reads mapping in Carrier
System.out.println(key.isBound());    // false: not inside dynamic scope yet

carrier.run(() -> {
    System.out.println(key.get());    // ready: binding is active
});

System.out.println(key.isBound());    // false: run has ended
~~~

If **key.get()** is called on the lines outside **run**, the code throws **NoSuchElementException**. Having a mapping in a **Carrier** does **not** make the key bound on the current thread.

## 4. Binding Multiple Keys in the Same Carrier

When you need to pass multiple independent values, chain **where** calls and invoke **run** once. For example, a request with tenant, request ID, and processing mode:

~~~java
public final class MultipleKeysDemo {
    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();
    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();
    private static final ScopedValue<Boolean> AUDIT =
            ScopedValue.newInstance();

    static void process() {
        System.out.println("tenant=" + TENANT.get());
        System.out.println("request=" + REQUEST.get());
        System.out.println("audit=" + AUDIT.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(TENANT, "tenant-a")
                .where(REQUEST, "req-001")
                .where(AUDIT, true)
                .run(MultipleKeysDemo::process);
    }
}
~~~

Output:

~~~text
tenant=tenant-a
request=req-001
audit=true
~~~

**Analysis:** the initial **where(TENANT, ...)** returns a **ScopedValue.Carrier**. Subsequent **.where(REQUEST, ...)** and **.where(AUDIT, ...)** calls are invoked on that Carrier; finally **run** binds **all three keys simultaneously** on the current thread while **process** executes.

There is no need for three separate **run** calls for three keys. When organizing code, group keys that share the same request/task boundary into one Carrier for easier testing and lifecycle tracking.

### Binding Multiple Keys and Returning a Result

If processing must return a value, use **call**:

~~~java
public final class MultiKeyCallDemo {
    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();
    private static final ScopedValue<Integer> LIMIT =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        String summary = ScopedValue.where(TENANT, "tenant-a")
                .where(LIMIT, 20)
                .call(() -> TENANT.get() + ":limit=" + LIMIT.get());

        System.out.println(summary); // tenant-a:limit=20
        System.out.println(TENANT.isBound()); // false
        System.out.println(LIMIT.isBound());  // false
    }
}
~~~

**run** accepts a **Runnable** (no return value); **call** accepts a **ScopedValue.CallableOp** (returns a value and supports exceptions). You do not need to create a **ThreadLocal** variable just to pass a result out of the lambda.

## 5. Two Kinds of Overrides: Mapping in a Carrier vs. Binding in a Scope

This is the part most easily confused.

### 5.1. Overriding a Mapping Before Execution: Carrier.where

~~~java
public final class CarrierOverrideDemo {
    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();
    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.Carrier base = ScopedValue.where(TENANT, "tenant-a")
                .where(REQUEST, "req-01");

        // Creates a new Carrier; does not modify base.
        ScopedValue.Carrier revised = base.where(TENANT, "tenant-b");

        System.out.println(base.get(TENANT));    // tenant-a
        System.out.println(revised.get(TENANT)); // tenant-b
        System.out.println(revised.get(REQUEST)); // req-01
        System.out.println(TENANT.isBound());     // false

        base.run(() -> System.out.println(TENANT.get()));    // tenant-a
        revised.run(() -> System.out.println(TENANT.get())); // tenant-b
    }
}
~~~

**If a Carrier already maps TENANT, calling .where(TENANT, value2) returns a new Carrier mapping TENANT=value2.** The old Carrier still holds TENANT=value1. The two **run** calls on the two Carriers above are **two sequential scopes**, not nested scopes.

Because **Carrier is immutable and thread-safe**, you can reuse a Carrier as input configuration across multiple calls, provided its contained values are managed safely (especially if any value is a mutable object). Do not equate Carrier immutability with immutability of every referenced object.

### 5.2. Overriding an Active Binding: Nested run/call

~~~java
public final class NestedOverrideDemo {
    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();
    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(TENANT, "tenant-a")
                .where(REQUEST, "req-01")
                .run(() -> {
                    System.out.println("outer=" + TENANT.get());  // tenant-a

                    ScopedValue.where(TENANT, "tenant-b").run(() -> {
                        System.out.println("inner=" + TENANT.get()); // tenant-b
                        System.out.println("req=" + REQUEST.get());  // req-01
                    });

                    System.out.println("restored=" + TENANT.get()); // tenant-a
                });

        System.out.println(TENANT.isBound()); // false
        System.out.println(REQUEST.isBound()); // false
    }
}
~~~

In the inner scope, **TENANT** is rebound to tenant-b. **REQUEST** is not rebound, so it still reads **req-01** from the outer scope. When the inner scope ends, **TENANT** returns to tenant-a. When the outer scope ends, both keys become unbound (since neither was bound before outer).

**Automatic restoration** is a major difference from manual **ThreadLocal.set()/remove()** code. No **finally** block is needed merely to restore `ScopedValue` bindings; the API manages that lifecycle.

## 6. Three-Level Scopes and Partial Key Overrides

An application may have several processing layers: request → service → audit. The audit layer only wants to change the logging mode and sub-request ID while keeping the original request's tenant.

~~~java
public final class ThreeScopesDemo {
    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();
    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();
    private static final ScopedValue<String> MODE =
            ScopedValue.newInstance();

    static void show(String label) {
        System.out.printf("%s: tenant=%s, request=%s, mode=%s%n",
                label, TENANT.get(), REQUEST.get(), MODE.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(TENANT, "tenant-a")
                .where(REQUEST, "req-01")
                .where(MODE, "normal")
                .run(() -> {
                    show("request");

                    ScopedValue.where(MODE, "audit").run(() -> {
                        show("audit");

                        ScopedValue.where(REQUEST, "req-01/audit")
                                .run(() -> show("nested"));

                        show("after nested");
                    });

                    show("after audit");
                });
    }
}
~~~

Output:

~~~text
request: tenant=tenant-a, request=req-01, mode=normal
audit: tenant=tenant-a, request=req-01, mode=audit
nested: tenant=tenant-a, request=req-01/audit, mode=audit
after nested: tenant=tenant-a, request=req-01, mode=audit
after audit: tenant=tenant-a, request=req-01, mode=normal
~~~

Within each scope, the **nearest binding** of a key determines the value read. Overriding one key **does not erase** bindings of other keys. When an inner scope exits, subsequent lookups fall back to the enclosing scope's binding.

### Per-Key Binding Stack Diagram

~~~text
Before run:
    TENANT = unbound; REQUEST = unbound; MODE = unbound

Outer run:
    TENANT = tenant-a; REQUEST = req-01; MODE = normal

    Audit run:
        TENANT = tenant-a; REQUEST = req-01; MODE = audit

        Nested run:
            TENANT = tenant-a; REQUEST = req-01/audit; MODE = audit

        After nested:
            TENANT = tenant-a; REQUEST = req-01; MODE = audit

After audit:
    TENANT = tenant-a; REQUEST = req-01; MODE = normal

After outer:
    TENANT = unbound; REQUEST = unbound; MODE = unbound
~~~

This is a **mental model** for binding lookup, not a literal description of internal JVM memory layout. You do not need to implement a Stack yourself to use this feature.

## 7. Exception Handling and Binding Restoration

Because scopes are managed automatically, Java restores bindings even when the inner task throws an exception.

~~~java
public final class ExceptionRestoreDemo {
    private static final ScopedValue<String> USER =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(USER, "outer").run(() -> {
            try {
                ScopedValue.where(USER, "inner").run(() -> {
                    System.out.println(USER.get()); // inner
                    throw new IllegalStateException("Cannot process");
                });
            } catch (IllegalStateException ex) {
                System.out.println("Caught: " + ex.getMessage());
            }

            // Exception exited the inner scope; outer binding remains intact.
            System.out.println(USER.get()); // outer
        });

        System.out.println(USER.isBound()); // false
    }
}
~~~

**What remains unchanged:** exceptions still propagate according to standard Java rules unless caught. **ScopedValue** does not swallow exceptions, roll back databases, cancel completed I/O, or turn code into a transaction. It solely guarantees restoring **dynamic bindings** when a scope exits.

If a piece of code opens a nested scope and **returns** early or throws, you do not need to call **KEY.remove()**. Conversely, holding a **Carrier** object elsewhere does not extend a binding's effect after **run/call** finishes.

## 8. Unbound Keys, Null, and Fallbacks

A key created with **newInstance()** is initially unbound on the current thread. Different read methods have different meanings:

~~~java
import java.util.NoSuchElementException;

public final class UnboundAndNullDemo {
    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        System.out.println(TENANT.isBound());       // false
        System.out.println(TENANT.orElse("public")); // public

        try {
            TENANT.get();
        } catch (NoSuchElementException ex) {
            System.out.println("No tenant in scope");
        }

        // null is an allowed bound value in Java 25.
        ScopedValue.where(TENANT, null).run(() -> {
            System.out.println(TENANT.isBound()); // true
            System.out.println(TENANT.get() == null); // true
            System.out.println(TENANT.orElse("public") == null); // true
        });

        System.out.println(TENANT.isBound()); // false
    }
}
~~~

| Key State | **isBound()** | **get()** | **orElse("fallback")** |
| --- | --- | --- | --- |
| Unbound on the current thread. | false | Throws **NoSuchElementException**. | Returns **fallback**. |
| Bound to string **tenant-a**. | true | Returns tenant-a. | Returns tenant-a. |
| Bound to **null**. | true | Returns null. | Returns null, **not** fallback. |

**Design recommendation:** although the API permits binding **null**, avoid using null in request contexts if it makes distinguishing “intentionally bound null” from “unbound” hard. For mandatory data, validate **Objects.requireNonNull(...)** at the boundary and use **orElseThrow(...)** to report clear errors:

~~~java
String tenant = TENANT.orElseThrow(
        () -> new IllegalStateException("Missing tenant in request scope"));
~~~

**orElseThrow** here handles **absence of binding**. If null was bound, it returns null; therefore, still reject null **before binding** whenever mandatory context cannot be null.

## 9. Practical Example: Request Context and Controlled Nested Overrides

In a web or service application, create a layer at the **request boundary** responsible for validating initial data and binding the context for the entire synchronous execution. Deeper layers can access the context via accessors without passing request ID or tenant through every method.

~~~java
import java.util.Objects;

public final class RequestContextDemo {
    record RequestContext(String tenantId, String requestId, boolean audit) {
        RequestContext {
            if (Objects.requireNonNull(tenantId, "tenantId").isBlank()) {
                throw new IllegalArgumentException("tenantId is blank");
            }
            if (Objects.requireNonNull(requestId, "requestId").isBlank()) {
                throw new IllegalArgumentException("requestId is blank");
            }
        }
    }

    private static final ScopedValue<RequestContext> CURRENT =
            ScopedValue.newInstance();

    private static void handle() {
        RequestContext ctx = CURRENT.orElseThrow(
                () -> new IllegalStateException("Outside request scope"));

        System.out.println(ctx.tenantId() + "/" + ctx.requestId()
                + " audit=" + ctx.audit());
    }

    public static void main(String[] args) {
        RequestContext ctx = new RequestContext("tenant-a", "req-01", false);

        ScopedValue.where(CURRENT, ctx).run(() -> {
            handle(); // tenant-a/req-01 audit=false

            // Change only the audit mode for a sub-block.
            RequestContext auditContext =
                    new RequestContext(ctx.tenantId(), ctx.requestId(), true);

            ScopedValue.where(CURRENT, auditContext)
                    .run(RequestContextDemo::handle);

            handle(); // tenant-a/req-01 audit=false
        });
    }
}
~~~

This example shows how **one ScopedValue holding an immutable record** can replace multiple keys when attributes always travel together. In multi-tenant applications, **do not allow arbitrary code to override tenant to elevate privileges**: the initial tenant must come from trusted authentication/authorization; only authorized code may open a sub-scope changing tenant. Dynamic binding is not an authorization mechanism.

**Records do not automatically guarantee deep immutability** if components contain mutable Lists, Maps, or objects. This example holds only String and boolean, giving appropriate immutable semantics. For a list of roles, consider defensive copies and exposing only read views.

### Multiple Keys vs. One Record?

| Design | When Appropriate | Trade-offs |
| --- | --- | --- |
| **Multiple separate ScopedValues** | Components are overridden independently in nested scopes, e.g. REQUEST_ID and AUDIT_MODE. | More keys and bindings; must preserve cross-key invariants when needed. |
| **One ScopedValue<RequestContext>** | Fields form a semantic unit and change together. | Changing one field requires creating a new context; code logic can be cleaner. |
| **Explicit method parameters** | Short data flow where dependencies should be visible in the API. | Signatures can grow long across many intermediate layers. |

The JDK documentation notes **ScopedValue** is designed for a **relatively small number of keys**. If dozens of fields always travel together, a **context record** is often better than dozens of separate ScopedValues. Do not replace explicit parameters with ScopedValue everywhere; use it only where meaningful dynamic context applies.

## 10. Security and Key Access Control

A **ScopedValue** can be viewed as a **capability**: any code holding a reference to the key can read its binding while bound. Hence, key **visibility** matters:

~~~java
public final class TenantScope {
    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();

    private TenantScope() {}

    public static void runForTenant(String tenant, Runnable action) {
        String checked = java.util.Objects
                .requireNonNull(tenant, "tenant").strip();
        if (checked.isEmpty()) {
            throw new IllegalArgumentException("tenant is blank");
        }
        ScopedValue.where(TENANT, checked).run(action);
    }

    public static String currentTenant() {
        return TENANT.orElseThrow(
                () -> new IllegalStateException("Missing tenant scope"));
    }
}
~~~

External code uses **TenantScope.runForTenant(...)** and **TenantScope.currentTenant()** without direct access to the private key to create arbitrary bindings. Still, who may call **runForTenant** with which tenant must be decided by authentication/authorization. **Never treat a private key as a substitute for permission checks.**

Things to avoid:

- Making a **public static final ScopedValue** hold sensitive data if global key exposure is unnecessary.
- Binding **tokens/passwords** or PII and printing them raw into logs/metrics.
- Trusting client-sent tenant/role values without verification, then granting access just because they appear in a ScopedValue.
- Allowing nested scopes to switch tenant or privileges without authorized business logic.
- Creating overly long-lived scopes retaining references to large objects or unnecessary mutable state.

## 11. Thread Boundaries: ScopedValue Is Not Automatic Context Propagation for Every Task

**ScopedValue bindings are per-thread.** Within a synchronous call chain, methods called deep inside **run/call** read the binding. This does **not** mean submitting a task to **ExecutorService**, **CompletableFuture**, or **Thread.startVirtualThread(...)** automatically carries the caller's binding.

To keep this lesson runnable on Java 25 **without preview flags**, the next example passes data **explicitly** and rebinds it inside the virtual thread:

~~~java
public final class VirtualThreadBridge {
    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(REQUEST, "req-01").run(() -> {
            // Capture data at the boundary; do not assume automatic thread inheritance.
            String captured = REQUEST.get();

            Thread worker = Thread.startVirtualThread(() -> {
                ScopedValue.where(REQUEST, captured).run(() ->
                        System.out.println("worker=" + REQUEST.get()));
            });

            try {
                worker.join();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Interrupted while waiting for task", ex);
            }
        });
    }
}
~~~

This example intentionally **captures an immutable String** and **rebinds** on the worker. For tasks sent via queues or networks, transfer must follow message/header contracts and security policies; in-process ScopedValue **does not propagate automatically over HTTP, gRPC, or brokers**.

### Is There Cross-Thread ScopedValue Inheritance?

Yes, but only in **structured** scenarios supported by the API. In Java 25, **StructuredTaskScope** belongs to **Structured Concurrency, which is still in preview**; when using a properly structured scope, subtasks can inherit eligible bindings from the parent scope. **This lesson does not use StructuredTaskScope as a default example**, because editorial guidelines require stable, current knowledge.

Do not use **ThreadLocal.InheritableThreadLocal** or assume thread pools inherit ScopedValue automatically; those are different mechanisms. For libraries/frameworks with their own context propagation (logging MDC, Micrometer tracing, OpenTelemetry), check the proper bridge/propagator for the framework; **ScopedValue does not automatically replace tracing context**.

## 12. Comparison with ThreadLocal and Choosing the Right API

| Criterion | ScopedValue in Java 25 | ThreadLocal |
| --- | --- | --- |
| Primary goal | Pass read-only data through a structured dynamic scope. | Thread-local state, readable and writable. |
| Creating a binding | **where(...).run/call(...)** | **set(...)** |
| Overriding | Nested scopes create new bindings and auto-restore. | Must save/restore old values manually for equivalent nesting. |
| Lifetime | Tied to the execution duration of run/call. | Can persist until remove or thread termination. |
| Can deeper code alter binding? | No **KEY.set(...)**; must open a nested binding. | Any code with the ThreadLocal can call set. |
| Safety with thread pools | Does not auto-propagate to arbitrary tasks; requires explicit boundary design. | Easy to leave stale values if remove is forgotten on reused worker threads. |
| Bound value | Can be mutable, though **should be immutable**. | Can be mutable/updated as needed. |

**ThreadLocal is not a removed or invalid API.** It still has its place when per-thread mutable state or existing framework integration is needed. **ScopedValue** is better suited for **unidirectional, bounded-lifetime context across multiple call layers**. Do not convert every ThreadLocal to ScopedValue merely because an application upgraded to JDK 25.

### Do Not Use ScopedValue as a Continuously Mutated State Variable

Misguided approach:

~~~java
// Poor design: binding a mutable object and mutating it across multiple layers.
private static final ScopedValue<java.util.Map<String, Object>> STATE =
        ScopedValue.newInstance();
~~~

A bound value is not prevented from mutating the **object** it references. If methods mutate this Map, using ScopedValue **does not** make the Map immutable or thread-safe. Switch to an immutable record, explicit parameters, validated request data, or an appropriate mutable state management tool.

## 13. Testing with JUnit 5: Multi-Key, Nesting, Exceptions

Tests should assert **values inside each scope** and **state after each scope exits**, rather than only checking console output.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ScopedValueBindingsTest {
    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();
    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();

    @Test
    void bindsMultipleKeysAndRestoresAfterRun() {
        assertFalse(TENANT.isBound());
        assertFalse(REQUEST.isBound());

        ScopedValue.where(TENANT, "a")
                .where(REQUEST, "r1")
                .run(() -> {
                    assertEquals("a", TENANT.get());
                    assertEquals("r1", REQUEST.get());

                    ScopedValue.where(TENANT, "b").run(() -> {
                        assertEquals("b", TENANT.get());
                        assertEquals("r1", REQUEST.get());
                    });

                    assertEquals("a", TENANT.get());
                    assertEquals("r1", REQUEST.get());
                });

        assertFalse(TENANT.isBound());
        assertFalse(REQUEST.isBound());
    }

    @Test
    void carrierWhereIsImmutableAndCanReplaceMapping() {
        ScopedValue.Carrier original =
                ScopedValue.where(TENANT, "a").where(REQUEST, "r1");
        ScopedValue.Carrier changed = original.where(TENANT, "b");

        assertEquals("a", original.get(TENANT));
        assertEquals("b", changed.get(TENANT));
        assertEquals("r1", changed.get(REQUEST));
        assertFalse(TENANT.isBound());
    }

    @Test
    void restoresParentEvenIfChildThrows() {
        ScopedValue.where(TENANT, "outer").run(() -> {
            assertThrows(IllegalArgumentException.class, () ->
                    ScopedValue.where(TENANT, "inner").run(() -> {
                        assertEquals("inner", TENANT.get());
                        throw new IllegalArgumentException("test");
                    }));
            assertEquals("outer", TENANT.get());
        });

        assertFalse(TENANT.isBound());
    }

    @Test
    void callReturnsResultAndScopeEnds() {
        String result = ScopedValue.where(TENANT, "tenant-a")
                .where(REQUEST, "req-1")
                .call(() -> TENANT.get() + ":" + REQUEST.get());

        assertEquals("tenant-a:req-1", result);
        assertFalse(TENANT.isBound());
        assertFalse(REQUEST.isBound());
    }
}
~~~

**Focused testing:** when testing a Carrier, use **carrier.get(KEY)** to inspect its mapping, while inside run/call use **KEY.get()** to read the active binding. Mixing up the two can cause a test to “pass” even though no key was actually bound.

These tests use static final keys and run on the current test thread. When moving to integration tests with **ExecutorService** or **CompletableFuture**, explicitly test thread boundaries; do not infer successful propagation from sequential tests alone.

## 14. Common Errors and Diagnostics

| Symptom | Cause | Fix |
| --- | --- | --- |
| **NoSuchElementException** from KEY.get(). | Read outside scope or key was never bound. | Move call into run/call; use isBound/orElseThrow for mandatory context. |
| Mistaking **carrier.get(KEY)** for current thread value. | Carrier holds mappings, not the active scope. | Distinguish Carrier.get from ScopedValue.get. |
| **orElse("default")** returns null. | Key was bound to null. | Avoid null for mandatory context; validate at bind time. |
| Calling **carrier.where(KEY, newValue)** leaves old Carrier unchanged. | Carrier is immutable; where returns a new Carrier. | Store the returned Carrier or chain directly into run/call. |
| Nested scope ends and KEY reverts to old value. | By design: outer binding is restored. | Inspect parent scope; do not call remove manually. |
| After outer run, KEY is unbound. | By design: binding lifetime ended. | Keep context-dependent work inside run/call. |
| Task in thread pool does not see binding. | Per-thread binding does not auto-propagate to arbitrary tasks. | Capture context and rebind at the boundary or use supported structured mechanisms. |
| Nested role/tenant switch leaks data. | Rebinding invoked without permission checks. | Restrict key/accessor visibility, verify tenant/role at trust boundary. |
| Metrics/logs mix requests. | Context bound at wrong scope or shared mutable data. | Bind at proper request boundary; use immutable context; test concurrently. |
| IDE says **ScopedValue is preview**. | JDK/IDE/compiler is older than Java 25. | Use JDK 25 and language level/release 25; update IDE/build plugins. |
| Compiler reports missing **where(...).run** overload. | Using old preview API examples or non-Java 25 compiler. | Follow official Java 25 **ScopedValue.Carrier** API. |

### How to Diagnose a Broken Nested Scope

1. Verify **java --version** and **javac --version** are JDK 25; if using Maven/Gradle, check toolchain release 25.
2. Print **KEY.isBound()** immediately before outer run, at the start of outer run, at the start of inner run, after inner, and after outer.
3. If the code builds a **Carrier**, compare **carrier.get(KEY)** and **KEY.get()** to avoid confusing a prepared mapping with an active binding.
4. If the issue appears in an async task, log the thread name and verify whether the code captured/rebound at the boundary.
5. If an exception occurred, confirm the binding restored properly after catch; separate exception handling from scope restoration.
6. If using a multi-property context, check immutability and consider grouping into a record.

## 15. Capstone Practice Exercises

### Exercise A — Binding Three Keys

Create **TENANT (String)**, **REQUEST_ID (String)**, and **READ_ONLY (Boolean)** keys. Bind all three in one Carrier and call a deeper method to print their values. Confirm all three keys are unbound outside **run**.

**Passing:** exactly three mappings, values read via **KEY.get()** inside scope; no bindings remain after run.

### Exercise B — Overriding One Key, Keeping Two Others

Inside an outer scope TENANT=a, REQUEST_ID=req-1, READ_ONLY=true, create an inner scope TENANT=b. Predict REQUEST_ID and READ_ONLY inside inner; verify TENANT reverts to a after inner.

**Passing:** only TENANT is shadowed; other keys inherit from the outer scope.

### Exercise C — Immutable Carrier

Create **base = where(TENANT, a).where(REQUEST_ID, r1)**; create **modified = base.where(TENANT, b)**. Verify **base.get(TENANT)=a**, **modified.get(TENANT)=b**, and **TENANT.isBound()=false** before running.

**Passing:** clearly distinguishes replacing a mapping in a Carrier from rebinding in a nested dynamic scope.

### Exercise D — Failure Inside an Inner Scope

Bind TENANT=outer; inside inner, bind TENANT=inner and throw an exception. Catch it in outer, verify TENANT=outer, and verify TENANT is unbound outside outer.

**Passing:** no manual restoration needed; exceptions are handled separately.

### Exercise E — Null Values and Unbound Keys

Test three states: unbound, bound to a valid string, and bound to null. Compare **isBound**, **get**, **orElse**, and **orElseThrow**. Adopt a policy disallowing null bindings in your team's RequestContext.

**Passing:** never confuses unbound with bound-null; proper validation is in place.

### Exercise F — Intentional Transfer to a Virtual Thread

Within an outer scope REQUEST_ID=req-1, spawn a standalone virtual thread. First observe that you cannot rely on the caller's binding automatically; next, **capture the String** in the caller and call **ScopedValue.where(REQUEST_ID, captured).run(...)** in the worker. Wait for the worker to finish.

**Passing:** reads the request ID in the worker via explicit binding without enabling preview features.

### Exercise G — Real-World Context Design

Design a **RequestContext** record containing tenantId, requestId, and auditMode. Compare three separate keys against a single **ScopedValue<RequestContext>** key, identifying where permission checks belong when rebinding tenant.

**Passing:** explains data consistency, request lifetime, multi-key overhead, and security boundaries.

### Self-Check Questions

1. Why doesn't **ScopedValue.newInstance()** immediately establish a value for all threads?
2. How does **ScopedValue.where(KEY, value)** differ from **KEY.get()**?
3. What does chaining three **where** calls before one **run** do?
4. Does **Carrier.where** for an already-mapped key mutate the previous Carrier?
5. When a **nested run** overrides TENANT, is the outer scope's REQUEST_ID lost?
6. When a nested run throws an exception, what happens to the outer binding and the exception?
7. Does **isBound()==true** imply **get()!=null**?
8. When should you use **call** instead of **run**?
9. Why doesn't ScopedValue automatically replace MDC, HTTP propagation, or arbitrary ExecutorService tasks?
10. Why does a **private static final key** help security yet fail to replace authentication/authorization?
11. Why might a team prefer one ScopedValue holding an immutable record over dozens of separate keys?
12. In Java 25, is **--enable-preview** needed for ScopedValue? What about StructuredTaskScope?

## 16. Tooling, Compilation, and Official References

**Requirements to run examples:** JDK **25** (compiler and runtime). **public** classes must be saved in files matching their class names, such as **MultipleKeysDemo.java** or **ScopedValueBindingsTest.java**. Java examples in this lesson are independent per file; do not paste multiple **public class** definitions into a single file.

~~~bash
java --version
javac --version
javac --release 25 MultipleKeysDemo.java
java MultipleKeysDemo
~~~

Do not pass **--enable-preview** for the official ScopedValue examples in this lesson. If the compiler warns about preview features, verify your actual JDK, compiler release target, and ensure you did not copy APIs from Java 21–24 guides before adding flags.

**Official sources:**

- [JEP 506 — Scoped Values (final in Java 25)](https://openjdk.org/jeps/506).
- [ScopedValue — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html).
- [ScopedValue.Carrier — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html).
- [Java SE 25 API — StructuredTaskScope](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): only to understand inheritance exceptions in structured subtasks; this API **remains preview in Java 25** and is not used in the core examples.

**Currency note:** Java 25 made ScopedValue an official API. Some older online examples still use preview forms or describe Structured Concurrency as a finalized API; when learning and applying this, cross-check the exact **Java SE 25** documentation rather than copying earlier preview guides verbatim. There is no need to migrate every well-functioning ThreadLocal; choose ScopedValue when you genuinely have read-mostly context, structured lifetimes, and a need for nested rebinding.

**Deliverables:** a program binding multiple keys, a nested rebinding program demonstrating restoration, an immutable Carrier test, exception/null/unbound tests, a request context example, and a thread-boundary checklist. Together these demonstrate control over dynamic-scope bindings in Java 25 rather than turning ScopedValue into another global state store.
