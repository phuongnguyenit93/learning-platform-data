# Risks of Using Wrapper Objects as Synchronization Locks

## Context and objectives

Since Java 5, **autoboxing** allows Java to automatically convert primitive values into wrapper objects, such as `int` into `Integer`; **unboxing** performs the reverse direction. This mechanism is very useful when working with generics and collections, yet has an important consequence in multithreaded programming: wrapper objects are **not a safe choice to serve as synchronization locks**.

After this lesson, you should be able to:

- Explain why `synchronized` depends on **object identity**, not on numeric value or `equals()`.
- Identify bugs when using `Integer`, `Long`, `Boolean`, `Character`, and other wrappers as monitors.
- Analyze two distinct risks: **unintended lock sharing due to caching** and **loss of protection due to lock reference changing**.
- Replace such locking with `private final Object`, `Lock`, atomic APIs, or concurrent operations suited to the data.

## 1. A monitor locks a specific object

In Java, the `synchronized (expression)` statement evaluates `expression` to obtain an **object reference**, then acquires the monitor of that exact object. Two threads only block each other when they use **the exact same object** as a monitor. Two objects with equal values but different identities do not form the same lock.

```java
Integer a = Integer.valueOf(42);
Integer b = Integer.valueOf(42);

System.out.println(a.equals(b)); // true: cùng giá trị
System.out.println(a == b);      // true: cùng tham chiếu do cache Integer
```

`Integer.valueOf(int)` guarantees caching values from `-128` to `127` (and may cache additional values). Therefore, the two calls in the example above return the same object. For values outside the guaranteed range, `==` must not be assumed to be `true` or `false`. This is an optimization detail and boxing convention, **not a lock management mechanism**.

Wrapper classes represent *values*. In modern Java, primitive wrapper classes are designated as **value-based classes**: source code should not rely on their identity for synchronization. Compilers since JDK 16 may warn upon encountering `synchronized` on a variable of wrapper type, such as warnings under the `synchronization` category.

## 2. First risk: unintended monitor sharing

Look at code handling two independent tasks:

```java
void updateOrder(Integer orderId) {
    synchronized (orderId) { // Không an toàn
        // Cập nhật đơn hàng
    }
}

void updateProfile(Integer profileId) {
    synchronized (profileId) { // Không an toàn
        // Cập nhật hồ sơ
    }
}
```

If the two tasks receive ID `42` via autoboxing or `Integer.valueOf(42)`, they may be locking on **the exact same cached `Integer` object**, even though orders and profiles have nothing to do with each other.

Consequences can include:

- **Unnecessary lock contention:** independent work is forced to execute serially, increasing latency.
- **Hidden coupling between components:** a library or another piece of code also locking on the shared object can block your task.
- **Increased deadlock risk when nesting multiple locks:** unexpected monitor sharing can introduce additional wait relationships between threads if the application acquires multiple locks in different orders.

This risk is even clearer with `Boolean.TRUE`, `Boolean.FALSE`, and wrapper classes capable of reusing objects. Marking the variable `private final Integer lock = Integer.valueOf(42)` **does not solve** the problem: `final` keeps the field's reference constant, yet does not turn the wrapper object into a privately owned monitor.

At the same time, never build synchronization logic based on the assumption "large IDs will not collide in reference". Cache ranges can differ across JVM implementations and configurations.

## 3. Second risk: lock changes after increment/decrement

The following example often appears when a developer mistakes a wrapper object for an in-place mutable counter:

```java
public final class UnsafeCounter {
    private Integer count = 0;

    public void increment() {
        synchronized (count) { // Sai: khóa dựa trên giá trị hiện tại
            count++;           // Unbox -> cộng 1 -> box -> gán tham chiếu mới
        }
    }

    public int get() {
        return count;          // Đọc không được đồng bộ
    }
}
```

`Integer` is immutable: `count++` does not modify the value inside the current object. Semantically, Java executes steps equivalent to `count = Integer.valueOf(count.intValue() + 1)`. After incrementing, `count` points to an object representing **a different value**.

One possible execution schedule is as follows:

1. Thread A reads `count = 0`, acquires the monitor of the `Integer(0)` object, and begins processing.
2. Thread A increments `count` to `1`; the `count` field may now point to `Integer(1)` while A **still holds the monitor of `Integer(0)`**.
3. Thread B reads `count = 1`, acquires the monitor of `Integer(1)`, and enters the supposedly protected region, even though A has not exited the synchronized block.
4. Both threads can access the same state without a shared lock; updates may be lost or read results corrupted.

Reading/writing `count` also has an issue with **cross-thread data visibility**. Without a shared stable monitor or equivalent synchronization mechanism, there is no required *happens-before* guarantee for shared state.

Key point: `synchronized` acquires the monitor from **the object at the moment of entering the block**. When the field used as the lock expression is reassigned to another reference, the held monitor does not automatically transfer to the new object.

## 4. Other erroneous situations

| Pattern | Main problem |
| --- | --- |
| `synchronized (Integer.valueOf(id))` | Depends on wrapper object reuse; may share monitor with unrelated code. |
| `synchronized (boxedCount)` then `boxedCount++` | Lock reference changes; threads can lock on different objects. |
| `private static final Boolean LOCK = Boolean.TRUE` | `final` does not grant exclusive ownership; `Boolean.TRUE` can be used throughout the application. |
| `synchronized (nullableId)` | If `nullableId == null`, the synchronization statement throws `NullPointerException`; wrappers can hold `null`. |
| `synchronized (Long.valueOf(key))` | The `Long` wrapper is also a value-representing object; object identity is not a locking contract. |

These bugs can be difficult to reproduce in sequential tests. A program that runs "fine" with few threads or a few ID values does not prove the synchronization is correct.

## 5. Solution: a private, stable lock with clear ownership

If you need to protect **multiple operations** on shared state with `synchronized`, use a lock object created privately and kept unchanged throughout the owner's lifetime:

```java
public final class SafeCounter {
    private final Object lock = new Object();
    private int count;

    public void increment() {
        synchronized (lock) {
            count++;
        }
    }

    public int get() {
        synchronized (lock) {
            return count;
        }
    }
}
```

This design has three important characteristics:

1. `new Object()` creates an independent monitor owned by `SafeCounter`; the `private` field prevents other code from arbitrarily using the lock.
2. `final` ensures the `lock` field is not changed to another object after initialization.
3. Both writes **and reads** of `count` use the same monitor, establishing the proper *happens-before* relationship to ensure critical-section atomicity and update visibility.

Do not use `Integer`, `Long`, `Boolean`, or similar value objects in place of `new Object()` in this pattern.

### When only a counter is needed: use `AtomicInteger`

If the requirement is incrementing, decrementing, or reading an independent integer value, `AtomicInteger` (available since Java 5, still working well in modern Java) is usually more concise:

```java
import java.util.concurrent.atomic.AtomicInteger;

public final class AtomicCounter {
    private final AtomicInteger count = new AtomicInteger();

    public int incrementAndGet() {
        return count.incrementAndGet();
    }

    public int get() {
        return count.get();
    }
}
```

Operations such as `incrementAndGet()` update atomically and have appropriate memory guarantees. However, two separate atomic operations **do not automatically turn a multi-step sequence into an atomic transaction**; when invariants across multiple data fields must be maintained, synchronization must still be designed for the whole operation.

### When updating by business key

If the goal is simply updating values in a map by ID, consider atomic operations provided by `ConcurrentHashMap`, rather than `synchronized` on a boxed ID:

```java
import java.util.concurrent.ConcurrentHashMap;

public final class Inventory {
    private final ConcurrentHashMap<Long, Integer> quantities =
            new ConcurrentHashMap<>();

    public void add(long productId, int delta) {
        quantities.merge(productId, delta, Integer::sum);
    }

    public int get(long productId) {
        return quantities.getOrDefault(productId, 0);
    }
}
```

Here, `Long` and `Integer` only serve as **key and data value** of the map; they are not used as monitors. `merge` provides an atomic update on the corresponding entry, suitable when only changing a single value. For constraints spanning multiple entries or multiple data structures, broader coordination such as a private lock or `Lock` is needed.

If you truly must have a separate monitor per **ID**, a mapping table `ID -> Object` can be constructed in a thread-safe manner. However, lock lifecycle must be managed carefully: **removing a lock from the table while a thread still holds or is waiting on it can create two distinct monitors for the same ID**. Therefore, only take this approach when lock allocation, reference retention, and eviction are explicitly designed; never directly use the ID's wrapper object as the monitor.

## 6. How to review source code and fix bugs

When encountering `synchronized (someExpression)` or `wait()`/`notify()` calls on a wrapper class, determine:

1. **What is the actual type of the object?** If it is `Integer`, `Long`, `Short`, `Byte`, `Boolean`, `Character`, `Float`, or `Double`, treat this as a sign of flawed monitor design.
2. **Who creates and owns the lock object?** A wrapper can be cached or appear in multiple parts of the application; a private lock should belong to the exact component managing the state.
3. **Can the reference change?** Check for `++`, `--`, `+=`, assignments, autoboxing, or other mutations causing the lock expression to point to a new object.
4. **Do all read/write paths use the same mechanism?** Synchronizing in only one method does not protect remaining methods if they access the same data without coordination.
5. **Is there a simpler specialized concurrency API?** Prefer `AtomicInteger`/`AtomicLong` for an independent variable, `ConcurrentHashMap` for per-key map operations, or a private lock for multi-step critical sections.

In code reviews, changing from `synchronized (boxedCounter)` to `synchronized (new Object())` **directly inside the method** is also a bug: each call creates a new lock. The lock object must be stored in a shared field with the exact scope needing protection, typically `private final Object lock`.

## 7. Self-check scenarios

**Scenario A.** Two completely independent services both run `synchronized (Integer.valueOf(10))`. Can they block each other? **Yes.** `Integer.valueOf(10)` uses a shared cached object, so the two synchronized blocks share a monitor.

**Scenario B.** Is changing it to `private final Integer lock = Integer.valueOf(10)` safe? **No.** The field keeps the reference constant, yet the object can still be used by other code as a monitor. Replace it with `private final Object lock = new Object()`.

**Scenario C.** Is an `Integer` counter incremented inside `synchronized (count)` always safe when there is only one writer thread? **Cannot conclude.** Other reader or writer threads still need a consistent synchronization mechanism; the lock reference changes when the value changes. If truly only a single thread ever accesses the entire state, there is no need for a monitor on that counter.

**Scenario D.** Need to increment a counter called concurrently from multiple threads, with no invariants involving other fields. What is the suitable approach? **`AtomicInteger.incrementAndGet()`** is the direct, concise choice.

## Key takeaways

Autoboxing/unboxing is a practical feature introduced in Java 5, yet **wrappers serve value representation, not lock identity**. Do not synchronize on wrapper objects, even when the variable is `final` or code appears to work for a certain range of values. Use a private, stable monitor object applied consistently across all access paths, or choose a specialized concurrency API suited to the problem.

### References

- [Java Language Specification — Boxing Conversion, §5.1.7](https://docs.oracle.com/javase/specs/jls/se20/html/jls-5.html#jls-5.1.7): boxing rules and limits of identity guarantees.
- [Java SE 25 — `Integer.valueOf(int)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Integer.html): cache guarantee from `-128` to `127`, with potential caching of other values.
- [OpenJDK JEP 390 — Warnings for Value-Based Classes](https://openjdk.org/jeps/390): why to avoid synchronizing on wrappers and compiler warnings.
