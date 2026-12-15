# Distinguishing Binding Immutability from Value Object Mutability

## 1. The Problem: What Does “Immutable ScopedValue” Mean?

In a modern Java application, many methods handling the same request need access to common context information: correlation IDs, locale, authenticated caller details, or processing mode. Passing those parameters across every API layer can make method signatures long and hard to read. Java 25 provides **`ScopedValue`** to pass context data within a **dynamic scope**.

However, a very dangerous misconception is:

> “Because `ScopedValue` is immutable, every object retrieved via `get()` is also immutable and can be freely shared across threads.”

This is **false**. `ScopedValue` maintains an **immutable binding between a key and a reference to a value** within an active scope; the referenced object itself can be a **mutable object**.

The lesson **Distinguishing Binding Immutability from Value Object Mutability** belongs to the **ScopedValue** chapter of the **JAVA_VERSION_JAVA25** module. This knowledge remains applicable when building Java 25 applications, including applications using virtual threads, request-processing pipelines, context APIs, or tracing.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish a **`ScopedValue` key**, a **binding**, an **object reference**, and the **internal state of an object**.
2. Explain why you cannot change a binding via a setter, yet can still modify a `List`, `Map`, or mutable object retrieved via `get()`.
3. Use `ScopedValue.newInstance()`, `ScopedValue.where(...).run(...)`, `call(...)`, `get()`, and `isBound()` with proper lifecycles.
4. Distinguish **nested rebinding** from **mutating a shared object**.
5. Apply immutable records, defensive copies, and snapshots to protect context across layers and tasks.
6. Identify concurrency, visibility, race condition, and data corruption risks when sharing a mutable value.
7. Verify semantics with JUnit and establish `ScopedValue` usage rules for production code.

> **Java 25 Status:** `ScopedValue` was standardized in **JDK 25** via **JEP 506 – Scoped Values**. The examples in this lesson use the official `java.lang.ScopedValue` API and **do not require** `--enable-preview`. Do not confuse this with Java 20–24 documentation covering incubator/preview builds or APIs that changed across releases. Other Java 25 features such as compact source files, module imports, flexible constructor bodies, KDF, AOT cache, and JFR do not change the “immutable binding, potentially mutable object” rule.

## 2. Four Concepts That Must Be Kept Separate

Suppose you write:

~~~java
static final ScopedValue<RequestContext> CONTEXT =
    ScopedValue.newInstance();
~~~

and execute:

~~~java
var context = new RequestContext("req-001", "vi-VN");

ScopedValue.where(CONTEXT, context).run(() -> {
    handleRequest();
});
~~~

Distinguish four layers of meaning:

| Component | Example | Property to Remember |
| --- | --- | --- |
| **Key** | `CONTEXT` | `ScopedValue<RequestContext>` object identifying the lookup slot; typically declared `static final` |
| **Binding** | `CONTEXT → context` | Association between key and value established upon entering `where(...).run(...)`; no `set()` API exists to overwrite it in the same scope |
| **Reference** | The `context` pointer to the object | The reference itself is held constant by the binding within the running scope |
| **Object / value (referent)** | `RequestContext` | Internal object state may be immutable or mutable depending on class design |

The key point is **immutability of the association**, not automatically **immutability of the data**.

Think of it like this:

~~~mermaid
flowchart LR
    K[ScopedValue key CONTEXT] -->|binding in current scope| R[Reference to RequestContext]
    R --> O[RequestContext object]
    O --> F1[requestId]
    O --> F2[locale]
    O --> F3[attributes / state]
~~~

There is no `CONTEXT.set(other)` operation like `ThreadLocal.set(...)`. Yet if `Object RequestContext` has setters or holds a mutable `Map`, code can still invoke setters or mutate the map via `CONTEXT.get()`.

### Two Different Meanings of Immutable

**Immutable binding**: executing `where(CONTEXT, value).run(action)` establishes the corresponding binding for that scope; code inside the scope cannot directly change the binding to another reference. You can open a **nested scope** with a new binding, and the old binding is restored when exiting the inner scope.

**Immutable object**: an object's state after creation cannot be changed through any observable API, including via aliased references or nested collections. That is an **object design responsibility**, not something `ScopedValue` automatically provides.

## 3. Why Is Scoped Binding Useful?

When a request traverses multiple layers:

~~~text
HTTP handler
    → OrderService
        → PricingService
            → AuditHelper
~~~

You have two common options:

- Pass `RequestContext` to every method: makes dependencies obvious, though it can create parameter plumbing through layers purely for logging/correlation.
- Use `ScopedValue<RequestContext>` for **read-mostly** context, bound only at the boundary and read via `CONTEXT.get()` when needed.

Lifecycle diagram:

~~~mermaid
sequenceDiagram
    autonumber
    participant B as Request boundary
    participant S as ScopedValue runtime
    participant O as OrderService
    participant A as AuditHelper

    B->>S: where(CONTEXT, snapshot).run(action)
    S->>S: Establish binding for dynamic scope
    B->>O: handle()
    O->>A: audit()
    A->>S: CONTEXT.get()
    S-->>A: Same snapshot reference
    A-->>O: Record context
    O-->>B: Request completes
    S->>S: Leave scope, restore previous binding
~~~

`ScopedValue` fits best when:

1. Data is bound once at the boundary.
2. Downstream methods primarily **read**.
3. Methods call each other within a clear scope.
4. Data does not need a mutable global store or arbitrary mid-flow binding updates.
5. Explicit rules define how context is transferred if work moves to another thread/task.

**Do not turn `ScopedValue` into an implicitly writable global variable.** That design runs counter to the goal of scoped bindings.

## 4. Basic Example: Immutable Binding and Self-Restoration

Create `Basics.java`:

~~~java
public class Basics {

    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

    static void log(String step) {
        System.out.println(step + " / " + REQUEST_ID.get());
    }

    public static void main(String[] args) {
        System.out.println("Before scope: " + REQUEST_ID.isBound());

        ScopedValue.where(REQUEST_ID, "req-001").run(() -> {
            log("handler");
            log("service");
        });

        System.out.println("After scope: " + REQUEST_ID.isBound());
    }
}
~~~

Run with JDK 25:

~~~bash
javac --release 25 -encoding UTF-8 Basics.java
java Basics
~~~

Expected output:

~~~text
Before scope: false
handler / req-001
service / req-001
After scope: false
~~~

Explanation:

- `ScopedValue.newInstance()` creates a **key** with no value bound yet.
- `ScopedValue.where(REQUEST_ID, "req-001")` creates a binding configuration for a carrier.
- `run(...)` executes the action with the binding active.
- `REQUEST_ID.get()` inside the helper looks up the value in the running dynamic scope.
- After `run` completes, the binding is no longer active if the key was previously unbound.
- `isBound()` checks the current binding state; it does not check whether the referenced object is null or empty.

Because `String` is immutable, this example has both an **immutable binding** and an **immutable value object**. However, that case **does not prove** every data type is immutable.

## 5. The Most Important Example: The Binding Is Unchanged, the Object Still Mutates

Create `MutableValueDemo.java`:

~~~java
public class MutableValueDemo {

    private static final ScopedValue<CounterBox> BOX =
        ScopedValue.newInstance();

    static final class CounterBox {
        private int count;

        CounterBox(int initial) {
            this.count = initial;
        }

        void increment() {
            count++;
        }

        int count() {
            return count;
        }
    }

    public static void main(String[] args) {
        var box = new CounterBox(0);

        ScopedValue.where(BOX, box).run(() -> {
            CounterBox first = BOX.get();

            first.increment();
            BOX.get().increment();

            System.out.println("Same object: " + (BOX.get() == box));
            System.out.println("Count in scope: " + BOX.get().count());
        });

        System.out.println("Count after scope: " + box.count());
        System.out.println("Still bound? " + BOX.isBound());
    }
}
~~~

Output:

~~~text
Same object: true
Count in scope: 2
Count after scope: 2
Still bound? false
~~~

### Line-by-Line Analysis

1. `BOX` is a shared key used to look up context.
2. `box` is an object with a **mutable** `count` field.
3. `where(BOX, box)` binds a **reference to that exact object**; it does not clone or copy the object.
4. `BOX.get() == box` is `true` because `get()` returns the same reference.
5. Calling `increment()` mutates the `CounterBox` field; it **does not change** the `BOX → box` binding.
6. Exiting the scope removes the binding, **without resetting `count`** back to 0.
7. The variable `box` still holds a reference to the object, so `count = 2` remains visible outside the scope.

### Summary Table

| Operation | Does the Binding Change? | Does the Object Change? |
| --- | --- | --- |
| `BOX.get()` | No | No |
| `BOX.get().increment()` | **No** | **Yes** |
| Exiting `run(...)` | Current binding expires / previous binding restores | Object **does not auto-rollback** |
| Executing nested `where(BOX, other)` | Creates a **new binding in the inner scope** | Not necessarily |
| Mutating a mutable field in the object | No | Yes |
| Creating a new object via `new CounterBox(...)` | No, until bound in another scope | Creates a separate object |

Therefore: **binding immutability does not guarantee value immutability**, nor does it provide transactions or rollback for mutable objects.

## 6. How Does Nested Rebinding Differ from Mutation?

A scoped value can be **rebound in a child scope**. This is valid behavior and does not contradict immutable bindings: each scope has its own binding.

Create `NestedBindings.java`:

~~~java
public class NestedBindings {

    private static final ScopedValue<String> ROLE =
        ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(ROLE, "reader").run(() -> {
            System.out.println("Outside: " + ROLE.get());

            ScopedValue.where(ROLE, "admin").run(() -> {
                System.out.println("Inside: " + ROLE.get());
            });

            System.out.println("Restored: " + ROLE.get());
        });

        System.out.println("Scope ended: " + ROLE.isBound());
    }
}
~~~

Output:

~~~text
Outside: reader
Inside: admin
Restored: reader
Scope ended: false
~~~

Model:

~~~mermaid
flowchart TD
    A[Unbound ROLE] --> B[Outer scope ROLE = reader]
    B --> C[Inner scope ROLE = admin]
    C --> D[Inner scope ends]
    D --> E[Outer scope remains ROLE = reader]
    E --> F[Outer scope ends, unbound]
~~~

**Technical point:** inside the inner scope, `ROLE.get()` returns the **closest active binding**. When the inner scope ends, the outer scope's binding returns. You do not need and should not try to call `remove()`.

### Do Not Confuse “Rebind” with “Set”

With `ThreadLocal`, programmers can call `threadLocal.set(other)` in the middle of execution and then must remember cleanup. With `ScopedValue`, you **do not call a setter**; you demarcate the region needing another value with **nested `where(...).run(...)`**. This is a change in **lifecycle structure**, not just a renamed API.

## 7. Nested Binding to a Different Object vs. Nested Binding to the Same Object

With mutable objects, two scenarios are commonly confused.

### 7.1. Binding a New Object in the Inner Scope

~~~java
var outer = new CounterBox(1);
var inner = new CounterBox(100);

ScopedValue.where(BOX, outer).run(() -> {
    BOX.get().increment();                  // outer = 2

    ScopedValue.where(BOX, inner).run(() -> {
        BOX.get().increment();              // inner = 101
    });

    System.out.println(BOX.get().count());  // 2
});

System.out.println(inner.count());          // 101
~~~

Here:

- The outer scope points to `outer`.
- The inner scope points to `inner`.
- The two objects hold separate state.
- After the inner scope, `BOX.get()` points back to `outer`.
- The `inner` object still has `count=101` if a reference remains outside.

### 7.2. Rebinding the **Exact Same Old Object**

~~~java
var shared = new CounterBox(1);

ScopedValue.where(BOX, shared).run(() -> {
    ScopedValue.where(BOX, shared).run(() -> {
        BOX.get().increment();
    });

    System.out.println(BOX.get().count());  // 2
});
~~~

The inner scope is a separate scope, yet **still points to the same object**. Consequently, mutation in the inner scope **shows up in the outer scope**. There is no automatic snapshot or copy just because `where` was called a second time.

> Remember: **rebinding changes which reference is seen; mutating changes the referent's state.** If two bindings point to the same mutable referent, state changes are visible through both bindings.

## 8. The Relationship Between `final`, `record`, and True Immutability

In Java, several mechanisms are often mistaken for “guaranteeing an immutable object”:

| Mechanism | What It Guarantees | What It Does NOT Guarantee |
| --- | --- | --- |
| `final` field | Field cannot be reassigned to another reference after valid initialization | That the referenced object cannot change |
| `static final ScopedValue<T> KEY` | The `KEY` variable in the class cannot be reassigned | That every bound `T` object is immutable |
| `record` | Fields are final and record API follows fixed structure | That mutable elements inside fields cannot be mutated |
| `List.copyOf(source)` | Returned list rejects structural mutation via the List API | That mutable **elements** are locked |
| `Collections.unmodifiableMap(map)` | Blocks map edits through **this view** | Backing map may still be mutated through another alias |
| `Map.copyOf(map)` | Creates a map copy unmodifiable via Map API | Value objects inside the map may still be mutable |
| `ScopedValue.where(key, value)` | Binding per dynamic scope | Referential/deep immutability of `value` |

Never use the term **deep immutable** merely because a record has final fields or a map is wrapped in an unmodifiable view.

### 8.1. A Record with a Mutable Collection Can Still Mutate

~~~java
import java.util.ArrayList;
import java.util.List;

record TraceContext(String traceId, List<String> checkpoints) {
}

class RecordIsShallow {

    private static final ScopedValue<TraceContext> CONTEXT =
        ScopedValue.newInstance();

    public static void main(String[] args) {
        var steps = new ArrayList<String>();
        var context = new TraceContext("trace-1", steps);

        ScopedValue.where(CONTEXT, context).run(() -> {
            CONTEXT.get().checkpoints().add("order");
        });

        System.out.println(steps);  // [order]
    }
}
~~~

Here:

- The record field `checkpoints` is final.
- Yet the field holds a reference to a **mutable `ArrayList`**.
- Calling `add(...)` mutates the collection itself.
- Code holding the `steps` reference outside the scope sees the new element too.
- `ScopedValue` does not copy the record or the list.

### 8.2. Creating an Immutable Snapshot via Defensive Copy

If context is exchanged across layers or tasks, create a snapshot right at the boundary:

~~~java
import java.util.List;
import java.util.Objects;

record SafeTraceContext(String traceId, List<String> checkpoints) {

    SafeTraceContext {
        Objects.requireNonNull(traceId, "traceId");
        checkpoints = List.copyOf(
            Objects.requireNonNull(checkpoints, "checkpoints"));
    }
}
~~~

Usage:

~~~java
var input = new java.util.ArrayList<String>();
input.add("received");

var snapshot = new SafeTraceContext("trace-2", input);
input.add("mutated-outside");

ScopedValue.where(CONTEXT, snapshot).run(() -> {
    System.out.println(CONTEXT.get().checkpoints());
});
~~~

For those two snippets to compile together as **one Java program**, the `CONTEXT` key must be declared as `ScopedValue<SafeTraceContext>` in the class containing `main`; the example only illustrates shifting from a mutable context type to an immutable one.

With `List.copyOf`:

- The list held inside the snapshot **no longer reflects later additions/removals** to the input list.
- Attempting `snapshot.checkpoints().add("x")` throws `UnsupportedOperationException`.
- Do **not** assume deep immutability if the List elements themselves are mutable objects. In this example the elements are `String`—an immutable type—making the snapshot substantially safer.

**When using `Map.copyOf`:** the same principle applies. If a map value is a mutable `UserProfile`, the map forbids changing keys, yet `profile.setName(...)` can still alter observable state.

## 9. Designing a Production-Safe `RequestContext`

A typical context can be modeled with an immutable record:

~~~java
package vn.example.context;

import java.util.Locale;
import java.util.Map;
import java.util.Objects;

public record RequestContext(
        String requestId,
        String actorId,
        Locale locale,
        Map<String, String> attributes) {

    public RequestContext {
        Objects.requireNonNull(requestId, "requestId");
        Objects.requireNonNull(actorId, "actorId");
        Objects.requireNonNull(locale, "locale");
        attributes = Map.copyOf(
            Objects.requireNonNull(attributes, "attributes"));
    }
}
~~~

Class holding the key:

~~~java
package vn.example.context;

public final class RequestScope {

    public static final ScopedValue<RequestContext> CURRENT =
        ScopedValue.newInstance();

    private RequestScope() {
    }

    public static RequestContext current() {
        return CURRENT.get();
    }

    public static void run(RequestContext context, Runnable action) {
        ScopedValue.where(CURRENT, context).run(action);
    }
}
~~~

Consumer class:

~~~java
package vn.example.context;

public final class AuditService {

    public void record(String operation) {
        var context = RequestScope.current();

        System.out.printf(
            "request=%s actor=%s operation=%s%n",
            context.requestId(),
            context.actorId(),
            operation);
    }
}
~~~

At the boundary:

~~~java
var context = new RequestContext(
    "request-42",
    "actor-7",
    java.util.Locale.forLanguageTag("vi-VN"),
    java.util.Map.of("source", "rest"));

RequestScope.run(context, () -> {
    new AuditService().record("submit-order");
});
~~~

A real application obtains `requestId` and `actorId` from a **trusted source**, validates inputs, and caps the size of `attributes`. Never blindly trust client headers as authenticated user identity.

### Why Declare Keys `static final`?

Downstream methods must access the **exact same key instance**. Calling `ScopedValue.newInstance()` on each invocation creates a **different key**, which cannot read bindings created with the earlier key. Declaring a fixed key is usually the clearest approach.

**However:** `static final` only protects the `CURRENT` variable from reassignment—it does not protect `RequestContext` from mutation if you allow mutable contents. Design both layers of safety.

## 10. Using Multiple Scoped Keys Simultaneously

Within a single request, you may need several independent values: request ID, locale, and processing mode.

~~~java
import java.util.Locale;

public class MultipleKeys {

    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

    private static final ScopedValue<Locale> LOCALE =
        ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "req-25")
            .where(LOCALE, Locale.forLanguageTag("vi-VN"))
            .run(() -> {
                System.out.println(REQUEST_ID.get());
                System.out.println(LOCALE.get());
            });
    }
}
~~~

`ScopedValue.where(...).where(...).run(...)` creates a carrier with multiple bindings in one dynamic scope per the Java 25 API.

Independent keys avoid creating an overly large composite object, though they also have drawbacks:

- With dozens of keys, it becomes hard to tell which ones a request has bound.
- If an operation requires consistent state across several keys, set them **in a single carrier** or use an immutable context record.
- If two values must update atomically as a business transaction, `ScopedValue` does **not** provide transactional updates; use an appropriate data model/business transaction.

## 11. `get()`, `isBound()`, and Handling Missing Bindings

Reading out of scope:

~~~java
private static final ScopedValue<String> ID =
    ScopedValue.newInstance();

static void unsafe() {
    String requestId = ID.get();
}
~~~

If the key has no active binding, `get()` throws **`NoSuchElementException`**. This error signals that the helper was called outside its intended scope.

There are two approaches:

### 11.1. Context Is Mandatory

~~~java
static String requiredRequestId() {
    return ID.get();
}
~~~

When the entire business flow requires context, **failing fast** exposes missing boundary setup instead of silently falling back to a dummy ID that breaks log correlation.

### 11.2. Context Is Optional

~~~java
static String optionalRequestId() {
    return ID.isBound() ? ID.get() : "no-request";
}
~~~

Use fallbacks only when business logic genuinely allows it. For authorization/security principals, **never** treat missing context as a user with default permissions.

In addition to `get()` and `isBound()`, Java 25 provides APIs like `orElse(...)`; the choice depends on whether a missing binding is a normal case or a design bug.

## 12. Scope Ends on Success or Exception

One major benefit of scoped bindings is that lifetime is bounded by call structure. No manual cleanup is needed.

~~~java
public class ScopeExceptionDemo {

    private static final ScopedValue<String> ID =
        ScopedValue.newInstance();

    public static void main(String[] args) {
        try {
            ScopedValue.where(ID, "req-failed").run(() -> {
                System.out.println(ID.get());
                throw new IllegalStateException("demo failure");
            });
        } catch (IllegalStateException expected) {
            System.out.println("caught: " + expected.getMessage());
        }

        System.out.println(ID.isBound());  // false
    }
}
~~~

Exiting a scope due to an exception still restores the prior binding. **However**, a mutable object modified before the exception occurred is not automatically reverted.

For instance, if `BOX.get().increment()` ran before the action threw an exception, `CounterBox.count` remains incremented. If state rollback is needed, use transactions, copy-on-write, or reversible operations.

| Scenario | Binding After Action Exits | Mutable Object |
| --- | --- | --- |
| Action succeeds | Restores old binding / unbound | Keeps mutations that occurred |
| Action throws exception | Restores old binding / unbound | Keeps mutations unless explicit rollback runs |
| Nested action succeeds | Reverts to outer scope binding | Keeps mutations on whichever object was modified |
| Nested action throws exception | Reverts to outer scope binding on unwind | No automatic rollback |

## 13. Why Is ScopedValue Not Just a Newer ThreadLocal with a Setter?

A snippet using `ThreadLocal`:

~~~java
private static final ThreadLocal<String> REQUEST_ID =
    new ThreadLocal<>();

static void process(String id) {
    REQUEST_ID.set(id);
    try {
        service();
    } finally {
        REQUEST_ID.remove();
    }
}
~~~

`ThreadLocal` remains a supported Java API with valid use cases, designed for **per-thread reassignable values**. If cleanup is forgotten in a thread pool, values can outlive the request, leaking information or giving the next request the wrong context.

With `ScopedValue`:

~~~java
private static final ScopedValue<String> REQUEST_ID =
    ScopedValue.newInstance();

static void process(String id) {
    ScopedValue.where(REQUEST_ID, id).run(() -> service());
}
~~~

### Exact Comparison

| Criterion | ThreadLocal | ScopedValue |
| --- | --- | --- |
| How it is set | `set(value)` | `where(key, value).run/call(action)` |
| Has setter to change value in same scope? | Yes | No |
| How it ends | Usually `remove()` in `finally` | Auto-restores when action ends |
| Nested override | Programmer must save/restore old value manually | Nested `where` creates inner scope binding |
| Suited for mutable data over time | Yes, with cleanup and control | Not primary goal |
| Suited for read-mostly context | Yes, but requires lifecycle management | Very well suited |
| Makes mutable objects immutable? | No | **No** |
| Replaces the other in every scenario? | No | No |

Distinguish two questions:

1. **How does the binding change?** `ScopedValue` has scoped, unidirectional semantics.
2. **Can the referent be modified?** That still depends on the data type and how references are shared.

If the task requires a continuously updated accumulator across layers, pass state explicitly, return results, or use a properly synchronized design; do not abuse `ScopedValue` to hide a shared mutable object.

## 14. ScopedValue, Threads, and Virtual Threads: What Is Shared?

A defining property of scoped bindings is **scoped execution context**, not a global variable uniform across all threads.

A `static final` key can be shared by many threads, yet **the binding observed by `get()` depends on the execution context of the current thread**. Two requests processed on two different threads can bind the same key to different values without overwriting each other.

~~~text
Shared key: REQUEST_CONTEXT

Thread A / request A:
  where(REQUEST_CONTEXT, contextA).run(...)

Thread B / request B:
  where(REQUEST_CONTEXT, contextB).run(...)
~~~

Within their respective scopes, A sees `contextA` and B sees `contextB`. This is a key benefit for request-scoped context.

### 14.1. New Threads Do Not Automatically “See” Bindings

Never assume an arbitrary new thread—including a **virtual thread**—automatically inherits every active `ScopedValue` binding from its creator thread.

Example `ThreadBoundary.java`:

~~~java
public class ThreadBoundary {

    private static final ScopedValue<String> ID =
        ScopedValue.newInstance();

    public static void main(String[] args)
            throws InterruptedException {

        ScopedValue.where(ID, "request-parent").run(() -> {
            Thread worker = Thread.ofVirtual().start(() -> {
                System.out.println(
                    "Worker isBound: " + ID.isBound());
            });

            try {
                worker.join();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(e);
            }
        });
    }
}
~~~

For a thread created **outside a structured scope inheritance mechanism**, the worker does not possess the parent's active binding simply by being started inside `run`. The example above illustrates an **unstructured virtual thread**, not a task forked by a structured task scope.

Points to distinguish:

- **Virtual threads** are an official, standard feature in Java 25.
- **ScopedValue** is also an official feature in Java 25.
- **Structured concurrency** in JDK 25 remains in preview status (JEP 505). Task scope constructs in that preview API can support inheriting scoped bindings to subtasks under specific rules; this lesson **does not require enabling preview** and does not treat preview APIs as stable parts of Java 25.
- For executors or self-managed threads, design context propagation explicitly rather than assuming propagation just because the APIs relate to concurrency.

### 14.2. Passing a Snapshot When Offloading Work to an Executor

You can pass an **immutable snapshot** to another task and rebind it for that task's scope:

~~~java
record RequestInfo(String requestId, String actorId) {
}

static final ScopedValue<RequestInfo> CURRENT =
    ScopedValue.newInstance();

static void handleInWorker(
        java.util.concurrent.ExecutorService executor)
        throws Exception {

    var snapshot = new RequestInfo("req-42", "actor-7");

    var future = executor.submit(() ->
        ScopedValue.where(CURRENT, snapshot).call(() -> {
            return CURRENT.get().requestId();
        }));

    System.out.println(future.get());
}
~~~

This snippet is an **illustrative method** meant to live inside a class, accept an existing executor, and have the caller handle executor shutdown. It shares the same `snapshot` object across both execution scopes if you also bind it in the parent. Since `RequestInfo` contains only two immutable `String` fields, sharing is much safer than an object holding a `HashMap` mutated concurrently by workers.

Note: this is **explicit passing and rebinding**, not automatic inheritance. If the worker continues running after the original request finishes, define policies for access control, data expiration, auditing, and context validity—never treat a snapshot object as a session with perpetual authority.

## 15. Mutable Objects Shared Across Threads: Immutable Bindings Do Not Prevent Race Conditions

Consider:

~~~java
static final ScopedValue<MutableCounter> COUNTER =
    ScopedValue.newInstance();

static final class MutableCounter {
    int value;

    void increment() {
        value++; // Read, add, write: not atomic
    }
}
~~~

If multiple threads bind the **same `MutableCounter` instance**, two `increment()` calls can run concurrently. `value++` is non-atomic and provides no proper memory visibility guarantees. **Lost updates** can result.

**No synchronization guarantees are added just because a reference is obtained via `ScopedValue.get()`.**

### Three Safer Strategies

**Strategy A — immutable snapshot, no mutation:** the context holds `requestId`, `Locale`, permission lists, and immutable records. Tasks only read data.

**Strategy B — thread confinement:** each task owns its own mutable object; never pass the same reference to two concurrent tasks. Accumulated state is returned as a task result and merged by the owner.

**Strategy C — mutation with explicit synchronization:** if a shared counter is genuinely required, consider `AtomicInteger` or appropriate state protection, only after verifying business integrity requirements. Thread-safe mutation still **does not mean immutable**.

Example with `AtomicInteger`:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

class SharedCounter {

    static final ScopedValue<AtomicInteger> TOTAL =
        ScopedValue.newInstance();

    static void increment() {
        TOTAL.get().incrementAndGet();
    }
}
~~~

If multiple tasks bind the same `AtomicInteger`, `incrementAndGet()` provides atomic updates for **one counter variable**. Still, the value remains mutable and visible across all scopes pointing to that object. For multi-field state, an atomic counter does not replace transactions or synchronization across whole invariants.

### Questions to Ask During Code Review

1. Is the bound object genuinely immutable?
2. Are there alias references outside the scope?
3. Are there nested bindings to the same object?
4. Do executors or virtual threads receive the same object?
5. Does mutation occur after the parent scope exits?
6. If multiple threads read/write, what are the *happens-before* and concurrency controls?
7. On failure, must business state roll back?

If any of these remain unanswered, **you cannot conclude the code is safe** just because it uses `ScopedValue`.

## 16. Context Can “Escape Scope” via Reference Aliases

Another misconception: “`ScopedValue` only lives inside `run`, so the object is destroyed after `run`.”

**False.** When a scope ends, the **binding** is removed/restored. The object continues to exist as long as another reference points to it.

~~~java
public class EscapingReference {

    private static final ScopedValue<StringBuilder> BUFFER =
        ScopedValue.newInstance();

    public static void main(String[] args) {
        StringBuilder shared = new StringBuilder("start");

        ScopedValue.where(BUFFER, shared).run(() -> {
            BUFFER.get().append("-inside");
        });

        // Binding is gone, yet shared still exists.
        System.out.println(BUFFER.isBound()); // false
        System.out.println(shared);           // start-inside
    }
}
~~~

For lifecycle-managed objects—sockets, streams, database connections, sessions—`ScopedValue` **does not replace** `try-with-resources` or resource cleanup rules. If you bind a mutable connection and code saves a reference to use outside the scope, lifecycle hazards remain.

For audit/security context, never assume “exiting scope erases all copies of sensitive data”. Data may have been copied into logs, caches, static fields, or executor tasks.

## 17. Should You Bind a Mutable Map to Pass Data Between Middleware?

A common pattern:

~~~java
static final ScopedValue<java.util.Map<String, Object>> BAG =
    ScopedValue.newInstance();

static void stepA() {
    BAG.get().put("requestId", "req-25");
}

static void stepB() {
    Object id = BAG.get().get("requestId");
}
~~~

Technically, `BAG.get().put(...)` works if the map is mutable. Yet the design problems are:

- **Hidden data flow:** `stepB` implicitly depends on `stepA` having written the right key beforehand.
- **Read ordering:** running steps in another order yields null or stale data.
- **No type safety:** wrong casts cause `ClassCastException`.
- **Concurrency:** sharing the map across tasks risks races/corruption if a non-thread-safe implementation is used.
- **Test isolation:** unit testing individual methods makes it hard to know which keys must be populated.
- **Hard to audit:** any arbitrary helper can alter the context seen by everything else.

### Recommended Design: Convert Data into Snapshots

Instead of mutating a shared map:

1. Collect request metadata at the boundary.
2. Validate and normalize inputs.
3. Construct an immutable `RequestContext`.
4. Bind it once inside the scope.
5. Pass business results via return values, events, or repositories rather than “pushing state into a context map”.
6. When an authorized context change is needed, construct a **new record** and nested-bind it for that specific block.

Copy-on-write style immutable context update example:

~~~java
record Context(String requestId, String mode) {
    Context withMode(String newMode) {
        return new Context(requestId, newMode);
    }
}

static final ScopedValue<Context> CTX =
    ScopedValue.newInstance();

static void execute() {
    var initial = new Context("req-8", "normal");

    ScopedValue.where(CTX, initial).run(() -> {
        process();

        var privileged = CTX.get().withMode("review");
        ScopedValue.where(CTX, privileged).run(() -> {
            process();
        });

        process(); // Returns to "normal" mode.
    });
}
~~~

`process()` here is a hypothetical business helper. **Do not use this example to perform arbitrary security privilege escalation**; `mode` simply describes processing settings, whereas authorization must be decided by separate trusted policies.

## 18. ScopedValue Is Neither a Transactional Data Store Nor a Message Bus

Important boundaries in large systems:

| Requirement | Is ScopedValue Suitable? | Why |
| --- | --- | --- |
| Request ID, locale, controlled tracing baggage | Usually yes | Read-often, set per scope |
| Authenticated actor identity | Can fit, with a trusted boundary | Context does not replace security enforcement |
| Updating balances, inventory | Should not store primary state | Needs transactions/databases and invariants |
| Global counters | No | Needs counters/storage with concurrency semantics |
| Sharing a mutable cache across requests | No | Shared state outside ScopedValue's scope |
| Sending messages across processes/networks | No | A Java execution's scope does not serialize remotely |
| Rolling back mutable objects after exceptions | No | Binding restoration is not data rollback |
| Correlation metadata across nested calls | Yes | Dynamic scope eliminates parameter plumbing |
| Context propagation across arbitrary executors | Not automatic | Needs explicit propagation APIs/mechanisms |

A good practice is **not introducing `ScopedValue` into your domain model as a hidden dependency** when domain logic can receive inputs explicitly. Use it at infrastructure boundaries or for cross-cutting concerns (logging, correlation, locale) where the benefit is clear.

## 19. Integrating with Logging, Observability, and JFR

Example reading request context for logging:

~~~java
static final ScopedValue<RequestContext> CURRENT =
    ScopedValue.newInstance();

static void logStep(String message) {
    var ctx = CURRENT.get();
    System.out.printf(
        "requestId=%s actorId=%s message=%s%n",
        ctx.requestId(),
        ctx.actorId(),
        message);
}
~~~

**Note:** `ScopedValue` itself **is not a tracing system** and does not generate spans automatically. When an application uses Micrometer/OpenTelemetry/JFR:

- Trace context and span lifecycles must be managed by the tracing tool per its own rules.
- To include `requestId` in logs, decide how it interacts with your framework's logger/structured logging.
- With JFR, JVM/application events are recorded by the recording system; do not assume `ScopedValue` automatically writes whole context objects into JFR events.
- If placing metadata into custom JFR events or span attributes, control sensitive data and cardinality.
- `ScopedValue` does not automatically replace tracing context propagation when work crosses queues, HTTP, or threads lacking inherited bindings.

In Java 25, **JFR** remains a modern tool for runtime observability, yet it does not make binding mutable objects any safer. Choose immutable contexts first; instrumentation only helps observe and diagnose behavior.

## 20. Writing Tests for Binding Immutability

Use JUnit 5 in a Java 25 project with appropriate test dependencies. The snippet below is a **standalone test class** when JUnit Jupiter is present.

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ScopedBindingTest {

    private static final ScopedValue<String> KEY =
        ScopedValue.newInstance();

    @Test
    void nestedBindingRestoresOuterValue() {
        assertFalse(KEY.isBound());

        ScopedValue.where(KEY, "outer").run(() -> {
            assertEquals("outer", KEY.get());

            ScopedValue.where(KEY, "inner").run(() -> {
                assertEquals("inner", KEY.get());
            });

            assertEquals("outer", KEY.get());
        });

        assertFalse(KEY.isBound());
    }

    @Test
    void missingBindingDoesNotReturnAValue() {
        assertFalse(KEY.isBound());
        assertThrows(
            java.util.NoSuchElementException.class,
            KEY::get);
    }

    @Test
    void exceptionDoesNotLeaveBindingBehind() {
        assertThrows(IllegalStateException.class, () ->
            ScopedValue.where(KEY, "request").run(() -> {
                throw new IllegalStateException("failed");
            }));

        assertFalse(KEY.isBound());
    }
}
~~~

**What this test suite verifies:**

- Nested scopes restore the outer scope's value.
- Out-of-scope `get()` fails per contract.
- Exceptions do not leak bindings to subsequent tests on the same thread.

These tests **do not verify whether the bound object itself is immutable**; checking that property requires dedicated tests.

## 21. Writing Tests Proving Objects Remain Mutable

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MutableReferentTest {

    private static final ScopedValue<StringBuilder> TEXT =
        ScopedValue.newInstance();

    @Test
    void bindingIsStableButReferentIsMutable() {
        var buffer = new StringBuilder("A");

        ScopedValue.where(TEXT, buffer).run(() -> {
            assertSame(buffer, TEXT.get());

            TEXT.get().append("B");

            assertSame(buffer, TEXT.get());
            assertEquals("AB", TEXT.get().toString());
        });

        assertFalse(TEXT.isBound());
        assertEquals("AB", buffer.toString());
    }

    @Test
    void nestedBindingToAnotherObjectRestoresReference() {
        var outer = new StringBuilder("outer");
        var inner = new StringBuilder("inner");

        ScopedValue.where(TEXT, outer).run(() -> {
            ScopedValue.where(TEXT, inner).run(() -> {
                TEXT.get().append("-changed");
                assertSame(inner, TEXT.get());
            });

            assertSame(outer, TEXT.get());
            assertEquals("outer", TEXT.get().toString());
        });

        assertEquals("inner-changed", inner.toString());
    }

    @Test
    void nestedBindingToSameObjectDoesNotIsolateMutation() {
        var shared = new StringBuilder("start");

        ScopedValue.where(TEXT, shared).run(() -> {
            ScopedValue.where(TEXT, shared).run(() ->
                TEXT.get().append("-child"));

            assertEquals("start-child", TEXT.get().toString());
        });
    }
}
~~~

These assertions answer the topic directly:

1. The reference from `get()` stays stable within the binding.
2. Mutating methods still modify the object.
3. Nested binding to a **different object** causes the outer scope to see its prior reference again.
4. Nested binding to the **same object** makes no copy and does not block mutation.

In real code, never share a `StringBuilder` across multiple threads as a mutable context because it is not synchronized for such sharing.

## 22. Testing Immutable Snapshots and Defensive Copies

~~~java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class SnapshotTest {

    record Context(String id, List<String> tags) {
        Context {
            tags = List.copyOf(tags);
        }
    }

    private static final ScopedValue<Context> CURRENT =
        ScopedValue.newInstance();

    @Test
    void changingSourceListDoesNotChangeSnapshot() {
        var input = new ArrayList<String>();
        input.add("initial");

        var snapshot = new Context("req-1", input);
        input.add("later");

        ScopedValue.where(CURRENT, snapshot).run(() -> {
            assertEquals(
                List.of("initial"),
                CURRENT.get().tags());

            assertThrows(
                UnsupportedOperationException.class,
                () -> CURRENT.get().tags().add("wrong"));
        });
    }
}
~~~

This test confirms:

- The constructor captured a copy of the input list.
- Mutating the input list afterward does not affect the snapshot.
- The record's list API forbids adding elements.
- The binding to that snapshot still restores automatically when the scope ends.

It **does not prove deep immutability for arbitrary objects**. To ensure deep immutability, inspect element types and every mutable object referenced inside.

## 23. Common Misconceptions Caught in Code Reviews

### 23.1. “No `set()` means the data cannot change”

**False.** There is no setter for the **binding**, yet `KEY.get().mutate()` can modify the object.

### 23.2. “Nested `where` creates a copy of the object”

**False.** `where(KEY, object)` binds a reference; if inner and outer scopes bind the same object, both see mutations.

### 23.3. “Exiting the scope reverts all changes”

**False.** The binding is restored/unbound; database transactions, field mutations, or collection changes do not auto-rollback.

### 23.4. “`record` means every field inside is deeply immutable”

**False.** Record components are final fields, yet a `List<User>` can hold mutable `User` objects, and an accessor can return a reference to a mutable collection without defensive copying.

### 23.5. “`Map.copyOf` makes all values in the map immutable”

**False.** The map itself rejects structural modifications through the Map API, while value objects inside can still be mutable.

### 23.6. “A mutable context can be used concurrently without synchronization”

**False.** `ScopedValue` provides no atomicity, memory visibility, or happens-before guarantees for mutations on the referent. Any shared mutable state needs its own concurrency design.

### 23.7. “A new virtual thread always inherits its parent's `ScopedValue`”

**False as a general rule.** Context inheritance is conditional on structured task/concurrency constructs and does not happen automatically for every thread creation or executor.

### 23.8. “`ScopedValue` completely replaces `ThreadLocal`”

**Inaccurate.** Both APIs remain supported. `ScopedValue` optimizes read-mostly context and dynamic scopes; `ThreadLocal` has semantics for reassignable per-thread values where genuinely needed with proper cleanup.

### 23.9. “Using `ScopedValue` automatically propagates `traceId` over HTTP”

**False.** Network propagation requires an explicit protocol mechanism, such as tracing headers validated/handled by instrumentation. `ScopedValue` does not serialize or transmit context.

### 23.10. “`ScopedValue` is still preview in Java 25”

**Outdated.** `ScopedValue` was standardized in Java 25 (JEP 506). Do not add preview flags for examples using only `java.lang.ScopedValue`.

## 24. Design Choice Matrix

| Scenario | Recommended Solution | Risk of Doing Otherwise |
| --- | --- | --- |
| Request ID is a String | Bind `ScopedValue<String>` directly | Usually no mutation risk because String is immutable |
| Request locale | Bind `Locale` or immutable record | Context may be missing on out-of-scope threads |
| Read-only request metadata | Record + `Map.copyOf` with immutable values | Mutable map leaks state across layers |
| Need temporary processing-mode override | Create new snapshot + nested `where` | Mutating old object's field affects outer scope |
| Accumulator owned by one task | Pass object/result explicitly; thread-confined | Hiding state in `ScopedValue` obscures data flow |
| Shared counter across tasks | `AtomicInteger`/synchronization and explicit design | `count++` loses updates |
| Data requiring rollback | Database transaction or explicit snapshot/restore | Assuming binding cleanup rolls back objects |
| Async task from thread without scope inheritance | Pass immutable snapshot and rebind | Worker is unbound or gets wrong context |
| User identity/security | Immutable verified principal + boundary authorization | Abusing rebind for privilege escalation |
| Cross-service tracing | Framework's standard tracing propagation | Assuming `ScopedValue` carries traces over network |

## 25. Capstone Exercises

### Exercise A — Predict Before Running

Given:

~~~java
var state = new CounterBox(5);

ScopedValue.where(BOX, state).run(() -> {
    BOX.get().increment();

    ScopedValue.where(BOX, state).run(() -> {
        BOX.get().increment();
    });
});

System.out.println(state.count());
~~~

**Question:** what number is printed? How many bindings were created? Why did the object still change without `BOX.set(...)`?

**Guidance:** `state.count()` becomes **7**. Bindings exist in both the outer and inner scopes, yet both point to the **exact same object**. Incrementing mutates object state rather than changing the binding.

### Exercise B — Compare Two Nested Binding Branches

Create two distinct `CounterBox` instances. Bind object A in the outer scope and object B in the inner scope, increment B, and verify A is unchanged. After exiting the inner scope, verify `BOX.get() == A`.

**Pass when:** you clearly articulate the difference between **reference rebinding** and **mutation**.

### Exercise C — Fix a Record Containing a Mutable List

Given a record:

~~~java
record RequestData(String id, List<String> roles) {
}
~~~

Add a compact canonical constructor using `List.copyOf(roles)`, test that mutating the input list does not alter the record, and verify callers cannot modify the returned list. If `roles` held mutable objects, explain why a deeper copy strategy or immutable element type is necessary.

**Pass when:** you distinguish final fields, unmodifiable collections, and deeply immutable object graphs.

### Exercise D — Replace `ThreadLocal` at a Request Boundary

Given middleware using `ThreadLocal<RequestContext>` only to set once and read in many places, migrate to `ScopedValue` with `where(...).run(...)` and add an exception test proving no binding leaks.

**Pass when:** no setter/remove calls remain, missing bindings never bypass authorization, and mutable state is not carried into new flows.

### Exercise E — Analyze Concurrent Tasks

Given two workers handling an `AtomicInteger` or `HashMap` in context, determine:

1. Are both tasks using the **same object**?
2. Who owns the object's lifecycle and update rules?
3. Is the data type thread-safe for the required operations?
4. Could it be replaced with immutable snapshots + separate task results?
5. Do ordering, atomicity, or cross-field consistency guarantees apply?

**Pass when:** you recognize that an immutable binding **does not** replace synchronization for mutable referents.

### Exercise F — JUnit Regression Suite

Write tests for:

- Unbound state: `isBound() == false`, `get()` throws `NoSuchElementException`.
- Binding a `String`: correct value inside scope and unbound after scope.
- Nested rebind to another value: outer value is restored.
- Binding `StringBuilder`: reference unchanged, content appended.
- Nested bind to the same `StringBuilder`: mutation remains visible in outer scope.
- Exception: binding cleaned up while referent mutation is not rolled back.
- Record + `List.copyOf`: input mutation does not change snapshot.
- Worker running outside structured inheritance: context is not automatically present; explicit snapshot/binding is required at the boundary.

**Pass when:** tests distinguish **binding lifecycle**, **object lifecycle**, and **thread lifecycle**.

### Self-Assessment Checklist

- [ ] Know that Java 25 `ScopedValue` is a final API requiring no preview flag.
- [ ] Can explain how key, binding, reference, and referent differ.
- [ ] Do not equate immutable bindings with immutable objects.
- [ ] Know `get()` only reads the active binding without cloning the object.
- [ ] Know nested `where` creates a binding in the inner scope and restores the outer binding.
- [ ] Understand nested binding to the same object does not prevent mutation.
- [ ] Know exception unwinding restores bindings without rolling back state.
- [ ] Know exactly what `final`/`record`/`List.copyOf`/`Map.copyOf` protect.
- [ ] Prefer immutable snapshots when passing metadata across layers or tasks.
- [ ] Do not assume virtual threads or arbitrary executors automatically receive scoped bindings.
- [ ] Distinguish `ScopedValue` from `ThreadLocal`, transactions, and tracing propagation.
- [ ] Maintain a test suite proving binding and referent are distinct properties.

## 26. Official References

For Java 25, prefer documentation for the **exact release** and avoid older preview API examples:

1. [JEP 506 — Scoped Values (final in JDK 25)](https://openjdk.org/jeps/506): goals, immutable binding model, rebinding, and structured concurrency inheritance.
2. [Java SE 25 API — java.lang.ScopedValue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): contracts of `newInstance`, `where`, `get`, `isBound`, and scope APIs.
3. [Oracle Java 25 — Scoped Values](https://docs.oracle.com/en/java/javase/25/core/scoped-values.html): guide to dynamic-scope context usage.
4. [JEP 505 — Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505): separate reference for task-scope propagation; **still preview in Java 25**, not a mandatory dependency of this lesson.
5. [Java SE 25 API — java.util.List.copyOf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): defensive copying and shallow immutability limits on elements.

**Expected outcome:** learners understand that `ScopedValue` fixes the **key → value reference binding within an execution scope**, without freezing the **state of the referenced object**. Therefore, using immutable request contexts and snapshots is best practice for Java 25 applications; when shared mutable state is needed, ownership, concurrency, and transactions must still be designed explicitly.
