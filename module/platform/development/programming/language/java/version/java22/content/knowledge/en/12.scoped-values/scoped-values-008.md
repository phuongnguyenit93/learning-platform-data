# Separating Binding Scope from Thread Safety of the Referenced Object

## 1. Background and Objectives

In the Scoped Value chapter of the Java 22 module, this lesson clarifies two independent questions:

- In the current call and thread, which reference does `ScopedValue.get()` return?
- If multiple threads hold a reference to an object, are operations on that object safe?

Scoped Values appeared in Java 22 as a **second preview**, so Java 22 should not be treated as the first time this feature existed. As of Java 25, the API became a permanent feature. This lesson focuses on principles still applicable to modern Java and uses `ScopedValue.where(...).run(...)`, present in both Java 22 and Java 25. See [significant changes in JDK 22](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-22.html), [significant changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html), and [Java 22 Carrier](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/ScopedValue.Carrier.html).

After this lesson, you should be able to explain why a properly scoped binding can still lead to data races if the bound value is a shared mutable object.

## 2. Key, Binding, and Object Are Three Distinct Concepts

Consider the declaration:

```java
private static final ScopedValue<StringBuilder> MESSAGE =
        ScopedValue.newInstance();
```

Three components must be distinguished:

| Component | Role | What Cannot Be Inferred |
| --- | --- | --- |
| Key `MESSAGE` | Identifier used to look up the active binding | `static` does not mean every thread receives the same value |
| Binding in a dynamic scope | Associates the key with a value while executing an operation | Being scoped does not mean the object is copied |
| `StringBuilder` object | Data accessed via the returned reference | A `final` key does not make the builder's contents immutable |

Dynamic scope follows execution: methods called directly or indirectly within the operation can read the binding if they can access the key. Two threads can use the same key while binding different values. A nested scope can create a new binding; when it ends, the prior binding is restored, even if the operation throws an exception. These are the rules of [ScopedValue in Java 22](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/ScopedValue.html).

You can visualize this as:

```text
ScopedValue key
        |
        v
active binding in thread/scope
        |
        v
reference --------------------> object on heap
                                      |
                                      v
                              state and child objects
```

From this model, you must also consider other references to the same object, called **aliases**. A method holding an alias can still mutate the object, even if it does not read the Scoped Value key.

`ScopedValue.Carrier` itself is documented as immutable and thread-safe. That property belongs to the object holding the mappings; it does not make the mapped values immutable. See the [Carrier specification](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html).

## 3. Example: Restoring a Binding Does Not Undo Data Mutations

The complete example below runs on a single thread only, to observe the scoping mechanism in isolation. Save the code as `ScopeObjectDemo.java` if you want to practice:

```java
public class ScopeObjectDemo {
    private static final ScopedValue<StringBuilder> MESSAGE =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        StringBuilder original = new StringBuilder("outer");

        ScopedValue.where(MESSAGE, original).run(() -> {
            System.out.println("outer before = " + MESSAGE.get());

            MESSAGE.get().append("/edited");

            ScopedValue.where(
                    MESSAGE,
                    new StringBuilder("inner")
            ).run(() -> {
                MESSAGE.get().append("/local");
                System.out.println("inner = " + MESSAGE.get());
            });

            System.out.println("outer after = " + MESSAGE.get());
        });

        System.out.println("bound outside = " + MESSAGE.isBound());

        original.append("/after-scope");
        System.out.println("original = " + original);
    }
}
```

Expected output:

```text
outer before = outer
inner = inner/local
outer after = outer/edited
bound outside = false
original = outer/edited/after-scope
```

Interpretation by object identity:

1. The outer binding points to the object held by the `original` variable.
2. `append("/edited")` mutates that exact object.
3. The inner binding points to a different builder; `append("/local")` operates on the new builder.
4. When the inner scope ends, `get()` finds the outer object again, with its modified contents.
5. After the outer scope, the key is no longer bound on this thread, but the `original` alias remains usable.

If the new builder in the inner scope were replaced with `original`, both scopes would point to the same object. Then data mutations inside the inner scope would remain visible in the outer scope.

**Rebinding changes the reference lookup result in a nested scope; it does not create a transaction or a copy of the data.**

To run on **JDK 22 specifically**, preview must be enabled when compiling and running:

```shell
javac --enable-preview --release 22 ScopeObjectDemo.java
java --enable-preview ScopeObjectDemo
```

With **JDK 25**, this example uses the final API:

```shell
javac --release 25 ScopeObjectDemo.java
java ScopeObjectDemo
```

The first commands are for the JDK 22 toolchain; do not use JDK 25 to compile Java 22 preview code. Version-specific preview rules are presented in the [Java 22 preview documentation](https://docs.oracle.com/en/java/javase/22/core/scoped-values.html).

## 4. Two Separate Bindings Can Still Point to One Shared Object

Suppose two threads both have a binding to the same `MutableStats`:

```java
final class MutableStats {
    int completed;
}
```

The reference relationship could be:

```mermaid
flowchart LR
    A["Thread A: STATS binding"] --> S["Same MutableStats"]
    B["Thread B: STATS binding"] --> S
    S --> C["completed"]
```

This is an object-sharing diagram, and does not imply that every way of creating threads automatically inherits bindings.

Suppose both threads execute the following operation on the shared object:

```java
stats.completed++;
```

One possible interleaving:

| Step | Thread A | Thread B |
| --- | --- | --- |
| 1 | Read `completed = 0` | |
| 2 | | Read `completed = 0` |
| 3 | Compute `0 + 1`, write `1` | |
| 4 | | Compute `0 + 1`, write `1` |

Both increments ran, yet the final result can be `1`. This bug is a **lost update**: one update overwrites the result of another.

Each thread resolving the right binding still does not make the increment atomic. Changing the field to `volatile int completed` also does not turn the read–compute–write sequence into an atomic operation.

When analyzing concurrent code, distinguish:

- **Visibility:** does the reading thread observe updates from the writing thread under the memory model's guarantees?
- **Atomicity:** can an operation that needs to execute indivisibly be interleaved with another operation?
- **Invariant:** are business relationships across multiple fields or multiple operations preserved?

`happens-before` relationships, such as unlock–lock on the same monitor or write–read of a `volatile` field, belong to the [Java Memory Model, section 17.4.5](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5). You cannot deduce the relationships needed for all updates to `stats` solely from placing it in a Scoped Value.

## 5. Designing Immutable Context for Sharing Read-Only Data

A controllable option for request metadata is using immutable values: request ID, tenant ID, username, or a captured list of permissions.

Complete example:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class ImmutableContextDemo {
    record RequestContext(
            String requestId,
            String tenantId,
            List<String> permissions
    ) {
        RequestContext {
            Objects.requireNonNull(requestId);
            Objects.requireNonNull(tenantId);
            permissions = List.copyOf(permissions);
        }
    }

    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        var source = new ArrayList<>(List.of("READ"));
        var context = new RequestContext(
                "req-008", "tenant-a", source
        );

        source.add("WRITE");

        ScopedValue.where(CONTEXT, context).run(() -> {
            showPermissions();

            var narrower = new RequestContext(
                    context.requestId(),
                    context.tenantId(),
                    List.of()
            );

            ScopedValue.where(CONTEXT, narrower)
                    .run(ImmutableContextDemo::showPermissions);

            showPermissions();
        });
    }

    private static void showPermissions() {
        System.out.println(CONTEXT.get().permissions());
    }
}
```

Expected output:

```text
[READ]
[]
[READ]
```

In this self-contained example:

- Modifying the structure of `source` after constructing the context does not add permissions to the context.
- The inner scope selects a new context with an empty permission list.
- The outer scope still reads the old context.
- `String` components have no content-mutating operations, and the permission list forbids structural modification.

The name `narrower` describes illustrative data; enforcing permission checks remains the responsibility of application logic.

You can run the example using the commands from the previous section after renaming the class and file accordingly.

### 5.1. Records Provide Only Shallow Immutability

The following declaration still holds a mutable list:

```java
record UnsafeContext(List<String> permissions) {}
```

The caller can keep the source list and add elements, or obtain the list via the accessor and modify it. The component field is `final`, but the object the field references can still change. The [java.lang.Record](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Record.html) specification calls this shallow immutability.

### 5.2. Copying a List Is Not Enough When Elements Are Mutable

Illustrative snippet, assuming `java.util.List` is imported:

```java
var item = new StringBuilder("READ");
var snapshot = List.copyOf(List.of(item));

item.append("_CHANGED");

System.out.println(snapshot.get(0)); // READ_CHANGED
```

`List.copyOf` creates a structurally unmodifiable list, isolated from subsequent structural changes to the source collection. However, it does not deep-copy each element. Thus, the `RequestContext` example using `List<String>` behaves differently from `List<StringBuilder>`. See the [`List.copyOf` contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)).

If elements are mutable domain objects, convert each element to an immutable value or design an appropriate defensive copy. When snapshotting data that another thread is modifying, snapshot creation must also follow the source's synchronization mechanism.

### 5.3. An Unmodifiable View Still Reflects the Source

The following snippet illustrates another issue:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

// Placed inside a method:
var source = new ArrayList<>(List.of("READ"));
var view = Collections.unmodifiableList(source);

source.add("WRITE");
System.out.println(view); // [READ, WRITE]
```

`Collections.unmodifiableList` creates a read-through view onto the backing list. It blocks modifications through the view, but does not stop the owner from modifying the backing list. Hence, wrapping a mutable list with a view does not create an independent snapshot. See the [`unmodifiableList` specification](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List)).

## 6. When Mutable Data Is Truly Needed

A mutable object can be bound to a Scoped Value. The design question is who has the right to read and write, and under what mechanism.

| Need | Possible Organization | Condition to Verify |
| --- | --- | --- |
| Passing metadata to many calls | Immutable context | Nested data must also conform |
| Accumulating data in a single thread only | Thread-private object | No alias is used concurrently on another thread |
| Counting shared completed tasks | Atomic counter | The chosen operation must cover the operation needing atomicity |
| Updating multiple related fields | A shared lock or suitable transactional design | Every access path must follow the same rule |
| Each task produces one result | Return results for the coordinator to aggregate | Avoid having multiple tasks write to the same state |

### 6.1. An Atomic Counter Has a Specific Scope of Guarantees

A data type supporting atomic increments can be written as:

```java
import java.util.concurrent.atomic.AtomicInteger;

final class RequestMetrics {
    private final AtomicInteger completed = new AtomicInteger();

    void taskCompleted() {
        completed.incrementAndGet();
    }

    int completed() {
        return completed.get();
    }
}
```

If this object is shared via a Scoped Value, the safety of the increment comes from `AtomicInteger.incrementAndGet()`. The API specifies that increment as atomic; see [`AtomicInteger`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html#incrementAndGet()).

However, the sequence `if (counter.get() < limit) counter.incrementAndGet();` still consists of multiple operations. When enforcing a limit, design an appropriate atomic update operation, such as a CAS loop, or a lock covering both the condition and the update.

Similarly, two separate atomic fields are not enough to guarantee readers always observe a consistent pair of values. Identify invariants before choosing concurrency primitives.

### 6.2. Concurrent Collections Do Not Protect Every Inner Object

Example data type:

```java
ConcurrentHashMap<String, ArrayList<String>>
```

The map supports concurrent access, yet the `ArrayList` values still require their own access policy. Placing this map in a Scoped Value adds no protection for each list.

Even on the map itself, checking then inserting across multiple calls must be evaluated as a compound operation. For per-key initialization, `computeIfAbsent` has its own atomic contract; that still does not specify how to safely use the returned object. See [`ConcurrentHashMap.computeIfAbsent`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html#computeIfAbsent(K,java.util.function.Function)).

## 7. Binding Inheritance Does Not Create Object Copies

Scoped Values support sharing with child threads in structured cases. With `StructuredTaskScope`, bindings are captured when creating the task scope and inherited by threads launched by the scope's `fork`. The documentation requires shared values to be immutable or all accesses to be appropriately synchronized. See the [`ScopedValue` inheritance rules](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html).

Therefore, with a mutable context:

```text
parent request
  |
  +-- subtask A ----+
  |                 +--> same context and mutable state
  +-- subtask B ----+
```

These tasks do not receive independent deep copies. Even if the object is created fresh per request, tasks within the same request can still share it.

Do not assume `new Thread(...)`, `Thread.startVirtualThread(...)`, executors, or `CompletableFuture` automatically inherit Scoped Values. Creating a lambda inside a scope also does not mean the lambda carries the dynamic binding when run later.

Distinguish two cases:

- Lambda calls `CONTEXT.get()` when running: requires a binding in the executing thread and scope at that time.
- Lambda captures a previously retrieved `context` variable: holds a direct reference to the object, so aliases, lifecycle, and synchronization must still be considered.

When handing data across another asynchronous mechanism, pass the needed data explicitly per that mechanism's contract. This topic is independent of choosing immutable versus mutable objects.

## 8. Ending a Scope Does Not End the Object's Lifetime

From the `ScopeObjectDemo` example, the `original` variable still holds the builder after `run` returns. This is a consequence of reference management in the program.

On scope exit, what is removed or restored is the **binding** on the thread. Do not infer that:

- The object has been destroyed or has no remaining aliases.
- Earlier data mutations have been undone.
- Resources inside the object have been closed.
- All asynchronous tasks holding references have finished.

For example, if a callback puts the context into a queue for later processing, the queue may continue holding the object even after the request ends. For resources that need closing, use an appropriate lifecycle mechanism such as `try-with-resources`; Scoped Value does not call `close()` on behalf of the application.

Outside a bound scope, `get()` throws `NoSuchElementException` when the key is unbound on the current thread. That speaks only to lookup via the key, and does not revoke references already returned earlier. See the [`ScopedValue.get()` contract](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ScopedValue.html#get()).

## 9. Applying This to a Request-Processing Flow

Suppose a service builds an order summary page using multiple tasks: loading profile, loading orders, and computing promotions.

One way to divide responsibilities:

| Data Category | Example | How to Pass or Store |
| --- | --- | --- |
| Read-only metadata | Request ID, tenant ID, permission list | One bound immutable context |
| Per-task working data | Buffers, temporary lists | Task-local variables |
| Business results | Profile, order list, promotions | Return values to aggregate |
| Metrics truly needing sharing | Completed task count | Object with explicit concurrency contract |

If metadata needs to change in one processing branch, create a new context and rebind in a child scope. If results need aggregation, prefer having tasks return results rather than writing concurrently into an `ArrayList` in the context.

This separation lets you read code in two steps: find the scope to see which context is selected, then inspect the data type to see whether accessing it is safe.

## 10. Self-Check Questions When Reading Code

1. Where is the key bound, and which scope determines the value of `get()`?
2. Do two calls or two threads receive the same object or two different objects?
3. Does the object contain collections, arrays, or mutable components?
4. Does any alias mutate the data via another path, including after the scope ends?
5. If there is concurrent access, what mechanism ensures visibility, atomicity, and invariants?
6. Is rebinding swapping the selected reference, or is code actually mutating the old object?
7. Under what contract do subtasks receive bindings, and who manages completion timing?
8. Do shared resources and results have clear ownership?

If the only reason for concluding that code is safe is “the object is inside a Scoped Value,” the analysis is incomplete. You must point to immutability, single-thread access confinement, or a specific synchronization mechanism on the data itself.
