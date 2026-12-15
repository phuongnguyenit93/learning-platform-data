# Immutable Handles and Multi-Thread Sharing Do Not Automatically Make Receivers or Data Safe

## 1. The Problem: Calling the Same MethodHandle from Multiple Threads

`java.lang.invoke.MethodHandle` is a typed reference to a method, constructor, field, or invocation transformation. In serialization, routing, DI, mapping, or event-processing libraries, a handle may be created once and reused across multiple threads to avoid repeating lookups.

Current Java SE Javadoc states clearly: **method handles are immutable and have no visible state**. Under the Java Memory Model (JMM), a handle's internal fields behave like `final` fields, so a handle published to an application is always a fully constructed object—even if the handle reference is exchanged through a shared variable with a data race.

However, that statement applies only to the **handle's own structure**. A handle can point to a method that mutates instance fields, can bind a receiver via `bindTo`, or can hold a reference to a mutable array, collection, or object. Nothing makes those referenced objects automatically thread-safe.

```text
Thread A                               Thread B
   |                                      |
   +----- same MethodHandle reference ----+
                       |
                       v
               Immutable Handle
                       |
                       v
               receiver / data
                       |
            +----------+----------+
            |                     |
      synchronized           unsynchronized
            |                     |
   contractual result      possible data race
```

This lesson focuses on that boundary so you use `MethodHandle` properly on modern JDKs and avoid assuming that a safe handle implies the invoked logic is also safe.

## 2. Three Distinct Entities: Handle, Receiver, and Business State

| Component | Example | What Is Guaranteed |
| --- | --- | --- |
| `MethodHandle` | Handle to `Counter.increment()` | The handle's own structure never changes after creation |
| Receiver | A `Counter` passed in or bound via `bindTo` | May be mutable; thread safety depends on `Counter`'s design |
| Dependent data | `int[]`, `List`, `Map`, objects inside receiver | Not automatically locked, copied, or made immutable by the handle |

One handle can be used concurrently to invoke a method on **multiple independent receivers**. That differs from **multiple threads invoking concurrently on a single shared receiver**.

Example:

```text
One MethodHandle: Counter.increment()

Thread A -> counterA.increment()  (receiver A)
Thread B -> counterB.increment()  (receiver B)

Versus:

Thread A ----+
             +--> counterShared.increment()
Thread B ----+
```

The second scenario requires verifying atomicity, update visibility, and invariants of `counterShared`. None of this changes simply because the call goes through `MethodHandle.invokeExact` instead of `counterShared.increment()`.

## 3. Basic Example: A Single Handle, Receiver Remains Mutable

The code below uses `findVirtual` to create a handle to instance method `increment`. Notice the receiver appears as the **first** parameter in the virtual method handle's `MethodType`.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class HandleBasics {
    public static final class Counter {
        private int count;

        public int increment() {
            return ++count;
        }

        public int value() {
            return count;
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandle increment = MethodHandles.lookup().findVirtual(
                Counter.class,
                "increment",
                MethodType.methodType(int.class));

        Counter first = new Counter();
        Counter second = new Counter();

        // Type of virtual handle: (Counter)int.
        System.out.println(increment.type());

        int a = (int) increment.invokeExact(first);
        int b = (int) increment.invokeExact(second);

        System.out.println(a); // 1
        System.out.println(b); // 1
    }
}
```

`increment` is an immutable handle, yet the target method executes `++count`. The snippet above is sequential, so both separate receivers end up with value 1.

**Do not infer** that a single `Counter` using `++count` can be invoked concurrently from multiple threads. `++count` consists of multiple read, compute, and write actions; it does not become atomic by passing through a method handle.

## 4. What Does MethodHandle Immutability Actually Mean?

A `MethodHandle` holds type information (`MethodType`), an underlying operation, and optionally adapters or bound values. Once created, there is no public method to change its target or signature **in place on the same handle instance**.

Operations such as these produce an adapter or return an appropriate handle without mutating the original handle:

- `asType(MethodType)` adapts invocation types within valid limits.
- `bindTo(Object)` binds a value to the first reference parameter.
- `MethodHandles.insertArguments(...)` binds parameters at specified positions.
- `filterArguments`, `filterReturnValue`, `guardWithTest`, and other combinators construct new invocation pipelines.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

MethodHandle identity = MethodHandles.identity(String.class);
MethodHandle adapted = identity.asType(
        MethodType.methodType(Object.class, Object.class));

System.out.println(identity.type()); // (String)String
System.out.println(adapted.type());  // (Object)Object
```

`identity` is not mutated into `(Object)Object`. If the requested adapter type already equals the existing type, the API may return the original handle itself. Immutability does not mean every combinator call allocates a distinct object.

### 4.1. Structural safety is not deep immutability

A handle bound to a `String` has no risk of `String` contents changing. Yet a handle bound to a `StringBuilder`, `ArrayList`, `int[]`, or mutable receiver only holds a **reference** to that object. It neither makes the object immutable nor deep-copies its state.

Therefore, evaluate the entire object graph reachable by the handle, not just the `MethodHandle` type.

## 5. invokeExact and invoke Do Not Create Synchronization

`MethodHandle.invokeExact` requires the call-site type to match `handle.type()` exactly. `invoke` can perform certain type conversions equivalent to `asType` adapters. Both execute the target operation without introducing locks or synchronization.

```java
MethodHandle increment = MethodHandles.lookup().findVirtual(
        HandleBasics.Counter.class,
        "increment",
        MethodType.methodType(int.class));

HandleBasics.Counter counter = new HandleBasics.Counter();

int result = (int) increment.invokeExact(counter);
```

If the call-site type mismatches, `WrongMethodTypeException` occurs. This type error is **independent** of whether the receiver is thread-safe.

Key notes:

- `invokeExact` does not acquire a monitor lock.
- `invoke` does not make fields used by the target `volatile`.
- An `asType` adapter does not protect a passed-in collection.
- The target method executes with whatever concurrency properties the method and target object already have.

A `synchronized` method still acquires its monitor normally when called through a handle. A method doing `++value` on an ordinary field still suffers lost updates under concurrent calls.

## 6. bindTo: Binding a Receiver Does Not Make the Receiver Immutable

`bindTo(receiver)` creates a handle whose first reference parameter is fixed to `receiver`.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

HandleBasics.Counter counter = new HandleBasics.Counter();

MethodHandle unbound = MethodHandles.lookup().findVirtual(
        HandleBasics.Counter.class,
        "increment",
        MethodType.methodType(int.class));

MethodHandle bound = unbound.bindTo(counter);

System.out.println(unbound.type()); // (Counter)int
System.out.println(bound.type());   // ()int

int value = (int) bound.invokeExact();
System.out.println(value); // 1
```

`bound` does not hold a copy of `counter`. It references the exact bound instance. If threads A and B both call `bound.invokeExact()`, both invocations mutate `counter.count`.

```text
             MethodHandle bound (()int)
                       |
                   bindTo(counter)
                       |
              one shared Counter
                   count: int
               /               \
           Thread A           Thread B
```

`bound` itself is immutable and safely shareable. **The state `counter.count` does not automatically become safe.**

### 6.1. bindTo does not freeze a snapshot

When binding a receiver, the handle retains object identity. Subsequent invocations see the object's state at execution time, governed by the object's own visibility and synchronization rules.

If you need an immutable snapshot, construct the snapshot data first—for instance, a record containing only copied immutable values. Binding to a mutable receiver is not a snapshot.

## 7. Data Race: Lost Update Example

Suppose `Counter.increment()` is:

```java
private int count;

public int increment() {
    return ++count;
}
```

Conceptually, two threads can interleave as follows:

```text
Initial value count = 0

Thread A              Thread B
read count -> 0
                      read count -> 0
compute 0 + 1
                      compute 0 + 1
write count = 1
                      write count = 1

Two increment calls yet final result is 1.
```

This is the *lost update* problem. If reads and writes to the shared variable are not ordered by an appropriate happens-before relationship, the program has a JMM data race. Sharing the same method handle does nothing to change this sequence.

Avoid writing tests like:

```java
// Wrong goal: a race is not guaranteed to manifest on every run.
assertTrue(counter.value() < numberOfCalls);
```

One run loses updates; another run happens to see all increments. Stress tests can help expose bugs, never prove a program is free of data races.

## 8. Java Memory Model: Separating Handle Publication from State Sharing

The `MethodHandle` Javadoc guarantees that a handle's internal fields carry `final`-field semantics. Thus a handle observed by an application always has a fully initialized structure, even if the handle reference itself is exchanged across threads with a data race.

This does **not** mean:

- Reassigning a plain variable holding a handle becomes immediately visible to other threads.
- Writes to a receiver's mutable fields have a `happens-before` edge to another thread's reads.
- Operations on bound arrays/collections execute atomically.
- A thread publishing a handle simultaneously publishes all future updates of objects referenced by that handle.

JLS §17.4.5 defines the **happens-before** relation governing ordering and visibility among memory actions. Common mechanisms:

| Mechanism | Main Semantics |
| --- | --- |
| `synchronized` | Unlock on a monitor happens-before subsequent lock on the same monitor |
| `volatile` | Write happens-before subsequent read of the same volatile variable |
| `Thread.start()` | Actions prior to start happen-before actions in the started thread |
| `Thread.join()` | Actions of the terminating thread happen-before successful join |
| `Future.get()` | Task execution happens-before observing the result after `get()` |
| `AtomicInteger`, `AtomicReference` | Provides atomic operations and atomic API memory consistency rules |

Invoking through `MethodHandle` does not add a new row to this table. Choose synchronization mechanisms based on the target method's data and invariants.

### 8.1. Type safety differs from visibility

`MethodHandle` preserves the call signature and access capability established at creation time. That does not guarantee mutable values are observed consistently across threads.

Do not confuse three concepts:

- **Type safety:** call and arguments match `MethodType`.
- **Visibility:** which writes a thread can observe.
- **Atomicity:** whether a logical operation can be interleaved by another thread.

A program can be type-safe, observe updated values, and still lose updates because `count++` is non-atomic.

## 9. Fix 1: Receiver Using AtomicInteger

When the invariant is simply an integer counter, `AtomicInteger` is a clean solution. Replace the example's receiver with:

```java
import java.util.concurrent.atomic.AtomicInteger;

public final class AtomicCounter {
    private final AtomicInteger count = new AtomicInteger();

    public int increment() {
        return count.incrementAndGet();
    }

    public int value() {
        return count.get();
    }
}
```

Handle and receiver:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

AtomicCounter counter = new AtomicCounter();

MethodHandle increment = MethodHandles.lookup().findVirtual(
        AtomicCounter.class,
        "increment",
        MethodType.methodType(int.class));

MethodHandle bound = increment.bindTo(counter);

// Bound handle has MethodType: ()int.
int n = (int) bound.invokeExact();
```

Atomicity comes from `AtomicInteger.incrementAndGet()`, not from `bindTo()` or `invokeExact()`.

When multiple threads invoke the bound handle on one `AtomicCounter`, each increment executes under the counter's atomic contract. The counter can be shared safely, provided any other invariants (if present) are handled properly too.

## 10. JUnit Test: Sharing a Handle with a Thread-Safe Receiver

This tests **what is guaranteed**: after many concurrent tasks, the atomic counter holds the exact total increment count.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class SharedMethodHandleTest {
    static int invokeIncrement(MethodHandle bound) {
        try {
            return (int) bound.invokeExact();
        } catch (Throwable cause) {
            throw new AssertionError("MethodHandle invocation failed", cause);
        }
    }

    @Test
    void sharesHandleButAtomicReceiverControlsState() throws Exception {
        AtomicCounter counter = new AtomicCounter();
        MethodHandle unbound = MethodHandles.lookup().findVirtual(
                AtomicCounter.class, "increment",
                MethodType.methodType(int.class));
        MethodHandle bound = unbound.bindTo(counter);

        int threads = 4;
        int iterations = 10_000;
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<?>> tasks = new ArrayList<>();

        try {
            for (int i = 0; i < threads; i++) {
                tasks.add(pool.submit(() -> {
                    start.await();
                    for (int j = 0; j < iterations; j++) {
                        invokeIncrement(bound);
                    }
                    return null;
                }));
            }

            start.countDown();
            for (Future<?> task : tasks) {
                task.get(10, TimeUnit.SECONDS);
            }

            assertEquals(threads * iterations, counter.value());
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }
}
```

One `MethodHandle` is shared across threads, yet the counter is accurate because the receiver performs atomic updates. `Future.get` with a timeout lets the caller wait for tasks to finish before asserting, without hanging forever if a task stalls. `shutdownNow()` in `finally` avoids leaking executor threads when assertions or tasks fail; in production systems, you can add `awaitTermination` to confirm full thread cleanup.

Do not treat a passing stress test as a general proof of JMM correctness. Here correctness stems from `AtomicInteger`'s contract; the test verifies integration and catches wiring bugs.

## 11. Fix 2: synchronized Protecting Multi-Field Invariants

When an object must update multiple constrained fields together, separate `AtomicInteger`s per field are insufficient to protect the **overall invariant**.

For example, an account with a balance:

```java
public final class Account {
    private long balance;

    public Account(long openingBalance) {
        this.balance = openingBalance;
    }

    public synchronized void deposit(long amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        balance = Math.addExact(balance, amount);
    }

    public synchronized boolean withdraw(long amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        if (balance < amount) {
            return false;
        }
        balance -= amount;
        return true;
    }

    public synchronized long balance() {
        return balance;
    }
}
```

If you cache a handle to `deposit`, multiple threads can still invoke it through the shared handle:

```java
MethodHandle deposit = MethodHandles.lookup().findVirtual(
        Account.class, "deposit",
        MethodType.methodType(void.class, long.class));

Account account = new Account(100);
deposit.invokeExact(account, 20L);
```

`Account`'s monitor on the `synchronized` method protects updates to `balance`. The method handle does not alter that mechanism.

For transfers between two accounts, design explicit lock ordering or transactions to preserve cross-object invariants and avoid deadlocks. `synchronized` on individual methods does not automatically make multi-object operations atomic.

## 12. volatile Provides Visibility, Yet Does Not Make count++ Atomic

An insufficient fix is changing the field to `volatile int count` while keeping `++count`:

```java
public final class VolatileCounter {
    private volatile int count;

    public int increment() {
        return ++count; // Still non-atomic.
    }
}
```

`volatile` gives reads and writes volatile visibility and ordering rules. Yet `++count` remains a read–compute–write sequence, so concurrent threads can still lose updates.

| Goal | Common Mechanism |
| --- | --- |
| Status flag updated and read across threads | `volatile boolean`, `AtomicBoolean` |
| Counter needing atomic increments | `AtomicInteger.incrementAndGet()` |
| Conditional read-modify-write on one value | `AtomicReference.compareAndSet()` or lock |
| Multi-field invariant | `synchronized`, lock, or immutable/transactional design |
| Read-only data after construction | Immutable object and safe publication |

Never slap on `volatile` just to make code "look thread-safe"; identify precisely which operations require atomicity and which data must be observed together.

## 13. Fix 3: VarHandle for Fields with Explicit Access Modes

`VarHandle` is another API in `java.lang.invoke`, offering access modes such as `getVolatile`, `setVolatile`, `compareAndSet`, and `getAndAdd` when supported by the field type.

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class VarCounter {
    private int count;

    private static final VarHandle COUNT;

    static {
        try {
            COUNT = MethodHandles.lookup().findVarHandle(
                    VarCounter.class, "count", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    public int increment() {
        int oldValue = (int) COUNT.getAndAdd(this, 1);
        return oldValue + 1;
    }

    public int value() {
        return (int) COUNT.getVolatile(this);
    }
}
```

`getAndAdd` performs an atomic update per `VarHandle`'s access mode. If you build a `MethodHandle` invoking `VarCounter.increment()`, thread safety comes from `VarHandle.getAndAdd`, not from wrapping it in an immutable method handle.

Do not mix plain field accesses with atomic/volatile accesses arbitrarily. Field read/write policies must align consistently with the JMM and application invariants.

## 14. insertArguments Can Also Hold Mutable Data

`bindTo` is not the only way to retain a reference to a mutable object. `MethodHandles.insertArguments` can bind parameters, including references to arrays or collections.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class BoundArrayDemo {
    public static int readAt(int[] values, int index) {
        return values[index];
    }

    public static void main(String[] args) throws Throwable {
        int[] values = {10, 20};

        MethodHandle read = MethodHandles.lookup().findStatic(
                BoundArrayDemo.class,
                "readAt",
                MethodType.methodType(int.class, int[].class, int.class));

        MethodHandle bound = MethodHandles.insertArguments(
                read, 0, (Object) values);

        System.out.println(bound.type()); // (int)int
        int before = (int) bound.invokeExact(0);
        values[0] = 99;
        int after = (int) bound.invokeExact(0);

        System.out.println(before); // 10
        System.out.println(after);  // 99
    }
}
```

The `(Object) values` cast here ensures the `int[]` array is passed as **one parameter value** to the `Object...` varargs, rather than assuming the API freezes array contents.

The `bound` handle does not change, yet its results change because `values` was mutated. If multiple threads read/write that array simultaneously without synchronization, data races or inconsistent snapshots occur.

If data must be fixed at handle-creation time, copy it first and prevent other code from mutating the copy:

```java
int[] snapshot = values.clone();
MethodHandle boundToSnapshot = MethodHandles.insertArguments(
        read, 0, (Object) snapshot);
```

Here `clone()` duplicates the primitive array. Do not expose `snapshot` to code that could mutate it. For complex object graphs, shallow `clone` or `List.copyOf` may not provide deep immutability.

## 15. A MethodHandle Calling a Collection Does Not Protect the Collection

For instance, a handle to `List.add(Object)` can be shared, yet `ArrayList` is not safe for concurrent structural modifications:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.ArrayList;
import java.util.List;

List<String> list = new ArrayList<>();

MethodHandle add = MethodHandles.publicLookup().findVirtual(
        List.class, "add",
        MethodType.methodType(boolean.class, Object.class));

MethodHandle boundAdd = add.bindTo(list);
boolean accepted = (boolean) boundAdd.invokeExact((Object) "A");
```

Nothing in `boundAdd` protects `ArrayList`'s backing array, `size`, or structural modification invariants.

When multiple threads must add elements, pick an appropriate data structure and contract—such as `ConcurrentLinkedQueue`, `CopyOnWriteArrayList` for read-heavy/rare-write workloads, or a locked collection. With `Collections.synchronizedList`, iteration still requires external synchronization as documented.

Changing the data structure or access synchronization solves concurrency; swapping `invokeExact` for `invoke` does not.

## 16. Immutable Data Makes Sharing Handles Easier

Another approach is avoiding state mutation after construction. For example, a record with immutable components:

```java
public record Price(String currency, long minorUnits) {
    public Price {
        if (currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("Missing currency");
        }
    }

    public long withTaxIncluded(long taxMinorUnits) {
        return Math.addExact(minorUnits, taxMinorUnits);
    }
}
```

`Price` holds `String` and `long` components with no mutable collections. Multiple threads can read the same properly constructed `Price` without synchronization for reading immutable state.

We can build a handle to the method:

```java
MethodHandle calculate = MethodHandles.lookup().findVirtual(
        Price.class, "withTaxIncluded",
        MethodType.methodType(long.class, long.class));

Price price = new Price("VND", 100_000);
MethodHandle bound = calculate.bindTo(price);

long result = (long) bound.invokeExact(10_000L);
```

Here the method does not mutate the receiver. Across threads, simplicity comes from the **immutable design of the data and computation**, not because the handle changed the method's properties.

A `record` containing a `List` or array can still be mutated through references to that component. Records do not deep-copy mutable components by default; if true immutability is needed, copy and seal off mutation at construction boundaries.

## 17. Sharing a Handle via static final, volatile, or AtomicReference

### 17.1. A fixed handle

For a handle that never changes during the program's lifetime, `static final` is straightforward:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;

public final class IntOperations {
    public static final MethodHandle IDENTITY = MethodHandles.identity(int.class);

    private IntOperations() {
    }
}
```

A `static final` field is initialized under JVM class-initialization guarantees. This publishes the handle cleanly, though receivers and arguments passed at invocation still need their own concurrency strategy.

### 17.2. Swapping the active handle at runtime

Each handle itself is immutable, yet a variable can be updated to point to a different handle. When thread A updates it and thread B reads it, publish the reference change using `volatile` or an atomic reference:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodType;
import java.util.Objects;

public final class SwappableIntFunction {
    private static final MethodType EXPECTED =
            MethodType.methodType(int.class, int.class);

    private volatile MethodHandle current;

    public SwappableIntFunction(MethodHandle initial) {
        update(initial);
    }

    public void update(MethodHandle next) {
        Objects.requireNonNull(next, "next");
        if (!next.type().equals(EXPECTED)) {
            throw new IllegalArgumentException("Expected (int)int handle");
        }
        current = next;
    }

    public int apply(int input) throws Throwable {
        MethodHandle snapshot = current;
        return (int) snapshot.invokeExact(input);
    }
}
```

We can create two valid targets:

```java
import java.lang.invoke.MethodHandles;

MethodHandle identity = MethodHandles.identity(int.class);
MethodHandle always42 = MethodHandles.dropArguments(
        MethodHandles.constant(int.class, 42), 0, int.class);

SwappableIntFunction function = new SwappableIntFunction(identity);
int first = function.apply(7); // 7
function.update(always42);
int second = function.apply(7); // 42
```

`volatile` ensures threads observe updates to the **handle reference** under the JMM. It does not automatically protect any mutable receiver referenced by the new handle.

Reading `snapshot = current` once per call ensures that invocation uses a consistent handle. It does not prevent another thread from swapping the handle between two separate calls.

### 17.3. When conditional updates are needed

`AtomicReference<MethodHandle>` supports compare-and-set for conditional swaps:

```java
import java.lang.invoke.MethodHandle;
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<MethodHandle> active = new AtomicReference<>(identity);
boolean updated = active.compareAndSet(identity, always42);
```

Once again: an atomic update to the **reference** does not mean operations executed by the handle are atomic.

## 18. Distinguishing MethodHandle from MutableCallSite and VolatileCallSite

`MethodHandle` is immutable, yet the JDK also provides `CallSite` objects holding a **target handle** that can be replaced under specific rules.

| Type | Target Replaceable? | Visibility of Changes |
| --- | --- | --- |
| `ConstantCallSite` | No, once fully constructed | Fixed target |
| `MutableCallSite` | Yes, via `setTarget` | Reads/writes like an ordinary field; requires `syncAll` or proper synchronization |
| `VolatileCallSite` | Yes, via `setTarget` | Target has `volatile` field semantics |

Example updating a target with volatile visibility semantics:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VolatileCallSite;

MethodHandle hello = MethodHandles.constant(String.class, "Hello");
MethodHandle bye = MethodHandles.constant(String.class, "Goodbye");

VolatileCallSite callSite = new VolatileCallSite(hello);
MethodHandle invoker = callSite.dynamicInvoker();

String before = (String) invoker.invokeExact();
callSite.setTarget(bye);
String after = (String) invoker.invokeExact();
```

`invoker` is a method handle with an unchanging structure, yet when invoked, the target referenced by `VolatileCallSite` may have been updated. This **does not contradict** `MethodHandle` immutability: the mutation lives inside the `CallSite` object.

With `MutableCallSite`, `setTarget` does not force other threads to observe the new target immediately. `MutableCallSite.syncAll(...)` is the mechanism for threads to observe updates per the API contract and can incur synchronization cost. `VolatileCallSite` provides more direct visibility at potential performance trade-offs.

Do not confuse visibility of a call site's target with thread safety of the data processed by that target. A `VolatileCallSite` pointing to `UnsafeCounter.increment()` still risks lost updates if threads share an unsynchronized receiver.

### 18.1. In-flight invocation

If a thread already started invoking the old target before the call site updated, changing the target does not roll back the in-progress call. Designs must tolerate in-flight requests finishing on the previous version during a swap.

If atomic switching is required across a multi-step business operation, implement versioning protocols, barriers, or appropriate locking at the application layer.

## 19. A MethodHandle Can Strongly Retain Receivers or Class Loaders

A bound handle holds a strong reference to its receiver. Placing it in a long-lived static cache can retain the receiver, its class, and its defining class loader longer than intended.

```text
Framework static registry
          |
          v
   bound MethodHandle
          |
          v
    plugin receiver
          |
          v
      plugin class
          |
          v
  defining ClassLoader
```

Therefore:

- Do not cache a bound handle tied to a plugin object in a global static map if plugins must unload.
- For shared per-class metadata, consider caching an **unbound handle** and passing the receiver at invocation time.
- Use `ClassValue` for per-class metadata when aligned with class loader lifecycles.
- When stopping a plugin, clean up listeners, tasks, thread context class loaders, and registries holding handles or receivers.
- Never assume an immutable handle holds no strong references or cannot cause class-loader leaks.

This is a lifecycle issue independent of data races. A system can be completely thread-safe and still leak class loaders by holding bound handles in a global registry.

## 20. Distinguishing Public Handles from Private-Member Access Capabilities

A method handle encapsulates access permissions verified when created via `MethodHandles.Lookup`. If a lookup had permission to create a handle to a non-public member, anyone receiving that handle can exercise that capability under method-handle rules.

Do not expose handles to private methods or private fields to untrusted code merely because `MethodHandle` is immutable. Immutability protects the handle's structure; it **does not restrict** who can invoke the capability once holding the reference.

Likewise, access permission has nothing to do with synchronization. A valid handle to a private method does not make that method thread-safe.

In named modules, follow `exports`, `opens`, `privateLookupIn`, and appropriate lookup rules rather than using reflection tricks to break encapsulation.

## 21. Java 18 Context: JEP 416 Does Not Change Receiver Concurrency Rules

JEP 416 from Java 18 reimplemented core reflection (`Method`, `Constructor`, `Field`) on top of method handles. Its primary goal was simplifying and unifying reflection internals, not changing the Java Memory Model or making target methods thread-safe.

Points to keep straight:

- `Method.invoke` and `MethodHandle.invokeExact` both ultimately execute the target logic.
- When target logic reads/writes mutable state without synchronization, concurrency bugs remain.
- Switching invocation APIs does not fix data races.
- Performance depends on call sites, JIT, how handles are stored, and workloads; never claim one invocation style is universally faster than another.
- When caching handles, consider receiver binding, class-loader lifecycles, and access privileges.

A sound library separates three distinct contracts: **accessibility**, **performance**, and **concurrency**.

## 22. Testing Concurrency by Contract, Not Random Timing

A useful test matrix:

| Scenario | What to Assert |
| --- | --- |
| One handle, immutable receiver | Threads receive correct results per input |
| One handle, one receiver per thread | Each receiver's state stays isolated |
| One handle, shared `AtomicCounter` | Total increments equal completed call count |
| One handle, receiver with `synchronized` methods | Invariants are preserved |
| One handle, shared `UnsafeCounter` | Do not write assertions assuming a race must manifest |
| `bindTo` mutable array | Mutating the array changes handle output |
| Swapping handle via `volatile` | Callers read a snapshot consistent with published version |
| `VolatileCallSite` target swap | Subsequent calls observe target per volatile semantics |
| `MutableCallSite` target swap | Verify `syncAll` contract; do not assume `setTarget` alone suffices |
| Bound handle held in registry | Verify cleanup and class-loader lifetime |

### 22.1. Using CountDownLatch for controlled contention

`CountDownLatch` helps multiple workers start near the same moment. It helps expose bugs and test contention, yet never constitutes proof that code is race-free.

`Future.get()` or `Thread.join()` lets the test wait for work completion. Checking counters without awaiting task completion can cause failures simply because tasks are still running, not because the handle or receiver failed.

### 22.2. Testing both state and visibility

If a test polls a field from another thread, establish happens-before edges or use explicit access modes for expected data. A busy-wait loop on a plain field may be optimized by the JIT in ways that stall progress.

Never diagnose a stalled busy-wait loop by switching `invokeExact` to `invoke`. Fix the shared state: volatile, atomics, locks, queues, or message passing.

### 22.3. Testing bound receiver lifecycles

If a framework supports plugins, add tests or soak tests that create receivers, bind handles, invoke them, and unregister. Do not assert that GC must unload a class at a deterministic instant. Track weak references and strong reference chains in heap dumps to diagnose leaks, and verify registry cleanup logic.

## 23. Code Review Checklist

- [ ] Distinguished immutable `MethodHandle` from mutable receivers/data.
- [ ] Verified whether each target method is thread-safe by contract.
- [ ] Identified which receivers share an unbound handle.
- [ ] Checked whether `bindTo`/`insertArguments` retain mutable references.
- [ ] Avoided `count++` on shared receivers without synchronization.
- [ ] Did not assume `volatile` makes read-modify-write atomic.
- [ ] Used `AtomicInteger`, VarHandle atomic modes, or locks matching invariants.
- [ ] Used truly immutable data; did not treat records or `List.copyOf` as automatic deep copies.
- [ ] Protected handle-variable updates with `volatile`/atomics/locks if threads must see new versions.
- [ ] Distinguished `MethodHandle`, `MutableCallSite`, and `VolatileCallSite`.
- [ ] Did not rely on `MutableCallSite.setTarget` alone to guarantee cross-thread visibility.
- [ ] Checked whether callbacks or bound handles in static registries retain plugin loaders.
- [ ] Avoided leaking private-access handles to untrusted code.
- [ ] Checked `MethodType` and handled `WrongMethodTypeException` per exact signature rules.
- [ ] Based concurrency tests on guaranteed invariants rather than accidental race occurrences.
- [ ] Did not infer performance or thread safety from JEP 416 alone.

## 24. Common Misconceptions

- **"MethodHandle is immutable, so every method called through it is thread-safe."** False. The handle is immutable; the target method can still manipulate mutable state.
- **"Sharing one handle means each thread gets its own copy of the receiver."** False. `bindTo` retains the exact bound receiver; if it is the same object, state is shared.
- **"bindTo takes a snapshot of the object."** False. It binds a reference, without deep-copying.
- **"insertArguments binds only immutable values."** False. It can bind mutable arrays or objects.
- **"invokeExact automatically synchronizes for speed and correctness."** False. It enforces exact call-site typing, without locking target state.
- **"An asType adapter changes the original method or mutates the original handle."** False. It creates or returns an adapted handle without mutating the original.
- **"A data race publishing a handle leaves the handle structurally incomplete."** Javadoc states internal handle fields have final-field semantics; however, this is no license for data races on receivers or mutated variables.
- **"volatile int suffices for ++."** False. Visibility does not make read–compute–write atomic.
- **"Using VolatileCallSite makes the target method thread-safe."** False. Volatile semantics apply to the call site's target reference.
- **"MutableCallSite.setTarget is always immediately visible."** False. The API specifies synchronization such as `syncAll` when threads must observe updates.
- **"Any immutable handle can live forever in a static cache."** False. A bound handle can retain its receiver and class loader.
- **"JEP 416 makes reflection handle concurrency automatically."** False. Changing implementation internals does not change the target method's JMM semantics.

## 25. Official References

- [MethodHandle — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandle.html): immutability, final-field semantics, typed invocation, `bindTo`, `asType`, and access capabilities.
- [MethodHandles — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.html): lookup, adapters, `insertArguments`, and combinators.
- [MutableCallSite — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MutableCallSite.html): `setTarget`, `syncAll`, and visibility rules.
- [VolatileCallSite — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/VolatileCallSite.html): volatile target semantics.
- [VarHandle — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/VarHandle.html): access modes, `getAndAdd`, compare-and-set, and memory ordering.
- [java.util.concurrent — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/package-summary.html): memory consistency properties of executors, Futures, locks, and atomic classes.
- [JLS §17 — Threads and Locks](https://docs.oracle.com/javase/specs/jls/se26/html/jls-17.html): happens-before, data races, `synchronized`, `volatile`, and JMM rules.
- [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): context since Java 18 and scope of core reflection changes.
