# Immutable Bindings vs. Deeply Immutable Objects

`ScopedValue` provides a way to propagate data down the call chain within a bounded execution scope. When a method opens a binding, methods invoked directly or indirectly within that scope can read the same value via the `ScopedValue` key. Bindings have no `set` or `remove` operation for in-place mutation; to use a different value, you must open a nested dynamic scope, and the previous binding is restored when the new scope ends.

**What must be distinguished is that a scoped binding does not mean the bound object itself is immutable.** `ScopedValue` does not freeze objects, make copies, or turn a record with `final` fields into a deeply immutable structure. If an object is shared across multiple threads, the Java API requires that object to be immutable or all accesses to it to be properly synchronized. Therefore, safe designs typically bind an immutable snapshot whose entire object graph is immutable.

`ScopedValue` has been a stable API since Java 25 via JEP 506 and remains in JDK 27. The examples in this article use the current stable API and do not require `--enable-preview`.

## 1. What is a ScopedValue binding?

A `ScopedValue<T>` is a key to access a value of type `T` within the dynamic scope of the current thread. It is normally declared as `private static final` in the class that owns the context:

```java
private static final ScopedValue<RequestContext> CURRENT_REQUEST =
        ScopedValue.newInstance();
```

A binding is opened with `ScopedValue.where(key, value)` and executed via `run` or `call`:

```java
ScopedValue.where(CURRENT_REQUEST, context).run(() -> processRequest());
```

Inside `processRequest()` and subsequently called methods, code with access to the key can retrieve the context using:

```java
RequestContext context = CURRENT_REQUEST.get();
```

Key characteristics:

- The binding is active on the thread executing `run` or `call`.
- The binding persists while the callback and nested calls complete.
- When the callback completes normally or throws an exception, the binding automatically reverts to its prior state.
- There is no `set` or `remove` on `ScopedValue`; a new value is bound with `where` in another scope.
- You can chain `where(key1, value1).where(key2, value2)` to open multiple bindings together. The resulting `Carrier` is immutable and thread-safe; calling `where` on a carrier returns a new carrier.
- `where(key, null)` is allowed by the API. When distinguishing an unbound key from a key bound to `null`, use `isBound()`; `get()` throws `NoSuchElementException` if unbound.

`ScopedValue` passes context downward from caller to callee. It is not a storage slot for a callee to arbitrarily modify the value bound by the caller.

## 2. A binding does not make an object immutable

Suppose a program binds a record containing a list:

```java
import java.lang.ScopedValue;
import java.util.ArrayList;
import java.util.List;

final class ShallowRecordExample {
    private static final ScopedValue<UserContext> CURRENT =
            ScopedValue.newInstance();

    record UserContext(List<String> roles) {
    }

    public static void main(String[] args) {
        List<String> roles = new ArrayList<>(List.of("reader"));
        UserContext context = new UserContext(roles);

        ScopedValue.where(CURRENT, context).run(() -> {
            roles.add("admin");
            System.out.println(CURRENT.get().roles());
        });
    }
}
```

The output is `[reader, admin]`. The `CURRENT` binding still holds the exact same `UserContext` reference, yet the list inside the object was mutated through another reference. A `record` generates `final` component fields, meaning the `roles` reference cannot be reassigned after the record is created; that does not make the `ArrayList` object pointed to by that reference immutable.

Similarly, `final` on a field only prevents reassigning the reference. It does not prevent calling methods that mutate the referenced object:

```java
final class RequestContext {
    private final List<String> roles;

    RequestContext(List<String> roles) {
        this.roles = roles;
    }

    List<String> roles() {
        return roles;
    }
}
```

In this example, `roles` cannot point to a different list after construction, yet the caller can still add or remove elements if it retains a reference to the list, and callers of `roles()` can also mutate the list.

Here is the difference between an **immutable binding** and an **immutable object**:

| Concept | What is guaranteed | What is not guaranteed |
|---|---|---|
| `ScopedValue` binding | The key is bound in dynamic scope; the binding ends automatically when the scope closes | That the bound object cannot be mutated |
| `final` field | The field's reference or primitive value cannot be reassigned after initialization | That the object referenced is immutable |
| Record | Component fields are generated as `final`; concise and clear data syntax | Deep immutability of the component object graph |
| Unmodifiable collection | The collection structure cannot be modified through that reference | Immutability of elements inside the collection |
| Deeply immutable object | The observable state of the entire object graph cannot change after creation | Not automatically guaranteed by `final`, records, or `List.copyOf` alone |

## 3. Shallow immutability vs. deep immutability

A shallowly immutable object prevents direct modification at the outermost layer, yet may still contain mutable child objects. A deeply immutable object exposes no path to mutate any part of its object graph after creation.

For example, the following record is only shallowly immutable:

```java
record RequestContext(String traceId, List<String> roles) {
}
```

`traceId` is an immutable `String`, but `roles` can be a mutable `ArrayList`. The record's component field is final; the list can still change.

You can create an unmodifiable snapshot of the list in a compact constructor:

```java
import java.util.List;
import java.util.Objects;

record RequestContext(String traceId, List<String> roles) {
    RequestContext {
        Objects.requireNonNull(traceId, "traceId");
        roles = List.copyOf(roles);
    }
}
```

In this example, `List.copyOf` creates an unmodifiable list from the input elements. Because `String` is immutable, neither the list structure nor its elements can be changed through the context object. For this exact data type, the record now has a deeply immutable object graph.

However, `List.copyOf` only copies the collection structure; it does not deep-copy individual elements. If elements are mutable objects, their state can still be modified:

```java
final class MutableRole {
    private String name;

    MutableRole(String name) {
        this.name = name;
    }

    void rename(String name) {
        this.name = name;
    }

    String name() {
        return name;
    }
}

record RoleContext(List<MutableRole> roles) {
    RoleContext {
        roles = List.copyOf(roles); // Protects only the list structure
    }
}
```

Anyone holding a reference to a `MutableRole` can still call `rename`, even though the list inside `RoleContext` is unmodifiable. To achieve deep immutability, convert each element into an immutable value, make immutable copies of elements, or design so no mutable reference ever escapes.

Points to keep in mind:

- `Collections.unmodifiableList(list)` creates an unmodifiable view; if other code still holds the original `list`, mutations to the original list remain visible in the view.
- `List.copyOf(list)` creates a structurally unmodifiable snapshot, yet it is a shallow copy.
- `Map.copyOf(map)` likewise protects map structure, without making mutable keys or values immutable.
- A record only makes component fields `final`; verify the immutability of every component and every object they reference.
- A class whose getters return only copies or immutable values is easier to control than one exposing mutable collections directly.

## 4. Building a deeply immutable context to bind

A sound implementation pattern is to design the context as a snapshot containing only immutable values. Example:

```java
import java.lang.ScopedValue;
import java.util.List;
import java.util.Objects;

public class ScopedValueContextExample {
    private static final ScopedValue<RequestContext> CURRENT_REQUEST =
            ScopedValue.newInstance();

    record RequestContext(String requestId, List<String> roles) {
        RequestContext {
            Objects.requireNonNull(requestId, "requestId");
            roles = List.copyOf(roles);
        }
    }

    public static void main(String[] args) {
        RequestContext context = new RequestContext(
                "req-42", List.of("reader", "report-viewer"));

        ScopedValue.where(CURRENT_REQUEST, context).run(
                ScopedValueContextExample::processRequest);
    }

    private static void processRequest() {
        RequestContext context = CURRENT_REQUEST.get();
        authorize(context);
        System.out.println("Processing " + context.requestId());
    }

    private static void authorize(RequestContext context) {
        if (!context.roles().contains("reader")) {
            throw new SecurityException("Missing reader role");
        }
    }
}
```

This context has a deeply immutable object graph because `String` is immutable, `List.copyOf` protects the list structure, and the list elements are also `String`. The caller can mutate the source list after constructing the context without altering the bound snapshot. Callees only read the context; there is no method to alter the roles list.

If the context holds several kinds of data, group them into a single record rather than creating a large number of `ScopedValue` keys. All components must be evaluated recursively: a `final` reference to a mutable service, a mutable map, or an object with setters still does not produce a deeply immutable context.

## 5. When is synchronization required?

The Java SE specification states that when a scoped value is shared across threads, the bound value must be an immutable object or all accesses to that value must be properly synchronized. This is a requirement on the object `T`, not on the binding itself.

If sharing a mutable object is unavoidable, all reading and writing threads must follow the same synchronization protocol and use the same lock. Synchronizing only writes while leaving reads unsynchronized can still cause data races. Using `volatile` for the reference also does not automatically make mutable fields inside the object safe under concurrent access.

The example below illustrates a mutable object protecting its own state with the same monitor:

```java
final class SynchronizedCounter {
    private long value;

    synchronized void increment() {
        value++;
    }

    synchronized long value() {
        return value;
    }
}
```

If `SynchronizedCounter` is bound and accessed concurrently by multiple threads, both read and write methods synchronize on the same instance. This satisfies the synchronization requirement, though it still introduces shared mutable state requiring contention and lifecycle management. For request context, principals, tenants, trace metadata, or read-only configuration, an immutable snapshot is usually simpler and easier to verify.

Do not assume `ConcurrentHashMap` or a thread-safe collection guarantees the entire object graph is safe. The collection can protect operations on its own structure, yet mutable objects stored as values still need immutability or their own synchronization.

## 6. Nested scopes and binding restoration

A scoped value can be rebound in a nested dynamic scope. When the inner scope ends, the outer binding is restored:

```java
import java.lang.ScopedValue;

final class NestedBindingExample {
    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();

    static void run() {
        ScopedValue.where(TENANT, "tenant-a").run(() -> {
            System.out.println(TENANT.get()); // tenant-a

            ScopedValue.where(TENANT, "tenant-b").run(() ->
                    System.out.println(TENANT.get())); // tenant-b

            System.out.println(TENANT.get()); // tenant-a
        });
    }
}
```

Restoration occurs even if the callback throws an exception. That is why bindings fit contexts with well-defined lifecycles such as a request or a business operation. Nested rebinding changes the value observed inside the nested scope; it does not mutate the object bound in the outer scope. If two scopes bind the same mutable object and mutate it, changes inside that object still remain after the inner scope ends.

Multiple keys can be bound with a single `Carrier`:

```java
ScopedValue.where(USER, user)
        .where(TRACE_ID, traceId)
        .run(() -> handleRequest());
```

`Carrier` groups key-value mappings to execute an operation. It does not make value objects immutable; each value must still satisfy immutability or synchronization requirements when shared across threads.

## 7. Cross-thread sharing and Structured Concurrency

`ScopedValue` bindings are per-thread. They do not automatically become global variables for every thread in the process. The API supports binding inheritance in bounded task structures: when using `StructuredTaskScope`, active bindings are captured at the time the scope is opened and inherited by threads executing subtasks via `fork`.

Two conditions must be distinguished:

1. **Inheritance scope:** bindings are propagated in structured task models where child tasks complete while the parent task's scope remains active. Do not assume manually created threads or tasks submitted to an executor automatically receive bindings.
2. **Value safety:** an object inherited across threads must still be immutable or have all accesses synchronized. Safe binding propagation by the API does not make a mutable object thread-safe.

In JDK 27, `StructuredTaskScope` remains a preview API. You can use `ScopedValue` independently of that preview API for intra-thread context propagation. If integrating with structured concurrency, enable and control preview flags according to the exact target JDK; do not present `StructuredTaskScope` as a stable API.

For threads or executors lacking a scoped binding inheritance mechanism, pass context explicitly via parameters or open a new binding inside the submitted task. Do not use `InheritableThreadLocal` as a default replacement for structured inheritance.

## 8. ScopedValue compared to ThreadLocal

`ScopedValue` should be preferred when the goal is one-way value propagation from caller to callee within a bounded scope. `ThreadLocal` still has its own use cases, but the two APIs do not share the same semantics:

| Criterion | `ScopedValue` | `ThreadLocal` |
|---|---|---|
| Setting value | Bound when opening scope via `where` | Set/updated via `set` |
| End of lifecycle | Automatic when scope ends | Must be managed, typically requiring `remove` |
| Propagation | Follows dynamic call scope | Follows the accessing thread |
| Mutation from callee | Does not modify current binding; can open a nested scope | Can call `set` to change the thread's value |
| Task inheritance | Supported within `StructuredTaskScope` structure | `InheritableThreadLocal` has its own mechanism and inheritance cost |
| Suitable for | Read-only request context, security principal, tenant, trace metadata | Mutable state genuinely tied to a thread with clearly managed lifecycle |

Do not convert every `ThreadLocal` to `ScopedValue` mechanically. Before replacing one, determine whether the data is truly read-only context passed down during an operation or mutable state bound to a thread. In the former case, `ScopedValue` typically offers a clearer contract and avoids forgetting to clear data after processing.

## 9. Stable API and preview history

Scoped Values evolved across several stages before stabilizing:

| JDK | JEP | Status |
|---|---:|---|
| Java 20 | [JEP 429](https://openjdk.org/jeps/429) | Incubator |
| Java 21 | [JEP 446](https://openjdk.org/jeps/446) | Preview 1 |
| Java 22 | [JEP 464](https://openjdk.org/jeps/464) | Preview 2 |
| Java 23 | [JEP 481](https://openjdk.org/jeps/481) | Preview 3 |
| Java 24 | [JEP 487](https://openjdk.org/jeps/487) | Preview 4 |
| Java 25 | [JEP 506](https://openjdk.org/jeps/506) | Finalized, stable API |
| Java 26 and Java 27 | — | Continues stable |

On JDK 25 and later, use the current syntax `ScopedValue.where(key, value).run(...)` or `.call(...)`; do not enable `--enable-preview` for ScopedValue. Some older preview APIs changed during development, so do not copy old examples using helpers like `runWhere` or `callWhere` into current code. The API allows binding `null`; to distinguish that case from being unbound, check `isBound()` before reading. `get()` throws `NoSuchElementException` when unbound. The default parameter to `orElse` must be non-null, so do not use `orElse(null)`.

## 10. Adoption guidelines

- Use `ScopedValue` to pass read-only context across a call chain without adding parameters to every intermediate method.
- Declare keys `private static final` within the class or nest requiring access; treat keys as capabilities for reading data.
- Bind an immutable snapshot rather than a service object, collection, or context with setters.
- For records, inspect every component. A `final` component does not make the referenced object immutable.
- Copy input collections with `List.copyOf` or `Map.copyOf` to protect structure, then ensure elements and values are also immutable.
- If a mutable object must be shared across threads, synchronize all reads and writes with the same mechanism; consider switching to an immutable snapshot first.
- Do not assume new threads or executor tasks automatically receive bindings. Use structured task inheritance where supported, or pass/bind context explicitly.
- Use `isBound()` or `orElseThrow()` when a binding is required; use `orElse(nonNullDefault)` when a valid default value exists.
- Keep the number of bound keys moderate. If multiple related pieces of metadata must be passed, group them into an immutable record instead of creating many independent scoped values.

## Conclusion

`ScopedValue` gives a **binding** a bounded lifetime and prevents in-place modification within the current scope. It does not make the **bound object** immutable. `final`, records, and unmodifiable collections only protect parts of the structure; safe sharing across threads requires a deeply immutable object graph or synchronizing all accesses. For request context and read-only metadata, create an immutable snapshot, bind it via `where(...).run/call`, and let the scope automatically restore the binding when the operation finishes.

## References

- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506)
- [Java SE 27 API — `ScopedValue<T>`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html)
- [Java SE 27 API — `ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html)
- [Java SE 27 API — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Oracle — Significant Changes in JDK 25, Scoped Values](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html)
- [JEP 429 — Scoped Values (Incubator), JDK 20](https://openjdk.org/jeps/429)
- [JEP 446 — Scoped Values (Preview), JDK 21](https://openjdk.org/jeps/446)
- [JEP 464 — Scoped Values (Second Preview), JDK 22](https://openjdk.org/jeps/464)
- [JEP 481 — Scoped Values (Third Preview), JDK 23](https://openjdk.org/jeps/481)
- [JEP 487 — Scoped Values (Fourth Preview), JDK 24](https://openjdk.org/jeps/487)
