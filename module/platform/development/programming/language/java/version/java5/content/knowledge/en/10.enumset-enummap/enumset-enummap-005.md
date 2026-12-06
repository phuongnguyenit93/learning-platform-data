# Iteration Order and Null Rules of EnumSet

## 1. Objectives and Context

`EnumSet<E extends Enum<E>>` is a specialized set for **constants of the same `enum` type**. `enum` and `EnumSet` appeared in Java 5 and continue to be useful in modern Java when representing permissions, statuses, configuration flags, or finite value sets. Unlike `HashSet`, `EnumSet` has a **well-defined iteration order**; at the same time, it has specific rules for handling `null`.

After this lesson, you will be able to:

- Predict the iteration order of an `EnumSet`, regardless of the order in which elements are added.
- Explain the impact of changing **the constant declaration order** in an `enum`.
- Distinguish the results of `add(null)`, `contains(null)`, and `remove(null)`.
- Choose how to handle missing data, sort according to business requirements, and iterate safely with multiple threads.

## 2. `EnumSet` Always Iterates in Constant Declaration Order

**The natural order of `EnumSet` elements is the order in which constants appear in the `enum` definition, not the order of `add()` calls.** Within an `EnumSet`, each constant can appear at most once, like in any other `Set`.

Complete example:

```java
import java.util.EnumSet;

public class EnumSetOrderDemo {
    enum OrderStep {
        CREATED,
        PAID,
        PACKED,
        SHIPPED,
        DELIVERED
    }

    public static void main(String[] args) {
        EnumSet<OrderStep> steps = EnumSet.noneOf(OrderStep.class);

        steps.add(OrderStep.SHIPPED);
        steps.add(OrderStep.CREATED);
        steps.add(OrderStep.PACKED);
        steps.add(OrderStep.CREATED); // Thêm trùng không tạo phần tử thứ hai

        System.out.println(steps);
        // [CREATED, PACKED, SHIPPED]

        for (OrderStep step : steps) {
            System.out.println(step);
        }
        // CREATED
        // PACKED
        // SHIPPED
    }
}
```

Although `SHIPPED` was added first, the `for-each` loop starts with `CREATED`. The elements `PAID` and `DELIVERED` do not appear because they were not added. When an element is already in the set, calling `add()` again does not change the iteration order.

This also holds for common ways of creating sets:

```java
EnumSet<OrderStep> a = EnumSet.of(
        OrderStep.SHIPPED, OrderStep.CREATED, OrderStep.PAID);
// Duyệt: CREATED, PAID, SHIPPED

EnumSet<OrderStep> b = EnumSet.range(
        OrderStep.PAID, OrderStep.SHIPPED);
// Duyệt: PAID, PACKED, SHIPPED

EnumSet<OrderStep> c = EnumSet.allOf(OrderStep.class);
// Duyệt: CREATED, PAID, PACKED, SHIPPED, DELIVERED

EnumSet<OrderStep> d = EnumSet.complementOf(a);
// Duyệt: PACKED, DELIVERED
```

`EnumSet.range(from, to)` selects **all constants between the two endpoints, inclusive of both ends** in declaration order, even if an intermediate constant is not written directly in the creation call. If `from` comes after `to`, `range` throws `IllegalArgumentException`.

### Compared to Several Other `Set` Types

| Structure | Iteration order | When appropriate |
| --- | --- | --- |
| `EnumSet<OrderStep>` | **Declaration order of `OrderStep`** | Sets of flags or statuses belonging to one enum. |
| `HashSet<OrderStep>` | No guarantee on iteration order | General sets when order is not needed. |
| `LinkedHashSet<OrderStep>` | Element insertion order | When business logic needs to preserve addition order. |
| `TreeSet<OrderStep>` | Natural order or provided `Comparator` | When a set sorted by a specific rule is needed. |

For sets containing only enum constants, prefer `EnumSet` if declaration order is the desired order: this API is strongly typed and generally has very good storage and operation costs because it is implemented using bits.

## 3. Do Not Confuse Enum Order with Stable Business Order

Constant declaration order is a property of **the current source code**. If a new version inserts a constant in the middle, all subsequent elements shift their positions accordingly. `EnumSet` will iterate according to the new definition.

For example: initially `OrderStep` declares `CREATED, PAID, PACKED, SHIPPED`. If modified to `CREATED, PAID, QUALITY_CHECK, PACKED, SHIPPED`, then an `EnumSet` containing `PACKED` and `QUALITY_CHECK` will iterate `QUALITY_CHECK` before `PACKED`.

Therefore:

- Do not use iteration position or `ordinal()` as a status code stored in databases, events, or APIs. Inserting a new constant will change the ordinal numbers.
- Do not assume the first element iterated is the element added first.
- If a screen needs an order different from declaration order, create a `List` and sort it with a dedicated `Comparator`; this **does not change** the internal iteration rule of `EnumSet`.

Example of displaying by business priority:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumSet;
import java.util.List;

enum Severity {
    LOW(10), CRITICAL(100), HIGH(50);

    private final int priority;

    Severity(int priority) {
        this.priority = priority;
    }

    public int priority() {
        return priority;
    }
}

// Đặt trong một phương thức:
EnumSet<Severity> selected = EnumSet.allOf(Severity.class);
List<Severity> displayOrder = new ArrayList<>(selected);
displayOrder.sort(Comparator.comparingInt(Severity::priority).reversed());
System.out.println(displayOrder); // [CRITICAL, HIGH, LOW]
System.out.println(selected);     // [LOW, CRITICAL, HIGH]
```

`List.sort` and method references appeared in Java versions after Java 5, yet are standard idioms appropriate in modern Java code. The main point is that **presentation order can be decoupled from set order**.

## 4. `EnumSet` Does Not Accept `null` Elements

The key distinction is that **adding `null` is rejected, whereas querying or removing `null` is handled normally**.

| Operation | Result | Explanation |
| --- | --- | --- |
| `set.add(null)` | Throws `NullPointerException` | `null` is not a constant of any enum type. |
| `EnumSet.of((OrderStep) null)` | Throws `NullPointerException` | The factory cannot create a set containing `null`. |
| `set.contains(null)` | `false` | `null` never exists in the set. |
| `set.remove(null)` | `false` | There is no `null` to remove; the set is unchanged. |
| Iterating `for (OrderStep s : set)` | Never yields a `null` element | Every valid element is an enum constant. |

Self-contained runnable example with the `OrderStep` enum declared in section 2:

```java
EnumSet<OrderStep> steps = EnumSet.of(OrderStep.PAID);

System.out.println(steps.contains(null)); // false
System.out.println(steps.remove(null));   // false

try {
    steps.add(null);
} catch (NullPointerException ex) {
    System.out.println("Không thể thêm null vào EnumSet");
}

System.out.println(steps); // [PAID]
```

Note: `contains(null)` not throwing an error does not mean `null` is allowed to be stored in `EnumSet`. The API supports checking/removing `null` for safe handling in code using the `Set` interface, while preserving the invariant that the set contains only constants of the corresponding enum.

### When Input May Be Missing or `null`

Suppose a status list received from outside may contain `null`:

```java
import java.util.Arrays;
import java.util.EnumSet;
import java.util.List;

List<OrderStep> input = Arrays.asList(
        OrderStep.CREATED, null, OrderStep.SHIPPED);

EnumSet<OrderStep> steps = EnumSet.noneOf(OrderStep.class);
for (OrderStep step : input) {
    if (step != null) {
        steps.add(step);
    }
}
System.out.println(steps); // [CREATED, SHIPPED]
```

Filtering `null` is only right if the business requirement treats missing values as **ignored**. If a missing element is a data error, you must **reject** it with input validation instead of silently discarding it:

```java
import java.util.Objects;

for (OrderStep step : input) {
    steps.add(Objects.requireNonNull(step, "order step must not be null"));
}
```

Do not use `null` as a pseudo-state inside `EnumSet`. If business logic genuinely has an `UNKNOWN` or `NOT_APPLICABLE` state, you can model it with **an enum constant with a clear meaning**; meanwhile a “no data yet” state can be represented separately outside the set, depending on requirements.

### Distinction from `EnumMap`

Both `EnumSet` and `EnumMap` belong to the group of enum-optimized APIs, yet their `null` rules are not completely identical:

| Structure | `null` as element/key | `null` as value |
| --- | --- | --- |
| `EnumSet<E>` | **`null` elements not allowed.** | Not applicable: this is a set. |
| `EnumMap<K, V>` | **`null` keys not allowed.** | **`null` values allowed.** |

```java
import java.util.EnumMap;

EnumMap<OrderStep, String> descriptions =
        new EnumMap<>(OrderStep.class);
descriptions.put(OrderStep.PAID, null); // Hợp lệ: giá trị là null

System.out.println(descriptions.containsKey(OrderStep.PAID)); // true
System.out.println(descriptions.get(OrderStep.PAID));         // null

// descriptions.put(null, "Không rõ"); // NullPointerException
```

Because `EnumMap.get(key)` returns `null` both when the key does not exist and when the corresponding value is `null`, use `containsKey(key)` when you need to distinguish the two cases. `EnumMap` also iterates **keys in enum declaration order**, even when key/value pairs were put into the map in a different order.

## 5. Iteration Order When the Set Is Modified

According to the API contract, the iterator of `EnumSet` traverses elements in the natural order of enum constants and is **weakly consistent**. This means:

- The iterator does not throw `ConcurrentModificationException` merely because the set is modified during iteration.
- The iterator may or may not see modifications occurring after it was created.
- If the set continues to be modified, each traversal must not be treated as an immutable point-in-time snapshot.

Example that should not be used as logic determining the exact elements traversed:

```java
EnumSet<OrderStep> steps = EnumSet.of(OrderStep.CREATED, OrderStep.PAID);

for (OrderStep step : steps) {
    if (step == OrderStep.CREATED) {
        steps.add(OrderStep.SHIPPED); // Iterator có thể thấy hoặc không thấy
    }
}
```

Do not rely on whether `SHIPPED` appears in this loop or not. If you need to iterate over **a fixed set**, finalize the data before iterating or make a copy at a defined point in time:

```java
EnumSet<OrderStep> snapshot = EnumSet.copyOf(steps);
for (OrderStep step : snapshot) {
    // Duyệt snapshot theo thứ tự enum, không bị thay đổi do sửa steps sau đó
}
```

`EnumSet.copyOf(EnumSet)` creates an independent copy. However, **the copy is only reliable when the copy operation does not run concurrently with modifications to the source set without synchronization coordination**.

### When Multiple Threads Access Concurrently

`EnumSet` **is not a thread-safe collection**. If one or more threads modify the set while other threads read it, synchronization or an appropriate data-transfer design is required. Simple example using a synchronized wrapper:

```java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Set;

Set<OrderStep> sharedSteps =
        Collections.synchronizedSet(EnumSet.noneOf(OrderStep.class));

sharedSteps.add(OrderStep.PAID);

// Phải đồng bộ thủ công quanh vòng duyệt theo tài liệu Collections.synchronizedSet.
synchronized (sharedSteps) {
    for (OrderStep step : sharedSteps) {
        System.out.println(step);
    }
}
```

`weakly consistent` **does not mean thread-safe**. Relying solely on the iterator not throwing `ConcurrentModificationException` misses the risk of inconsistent updates or unsynchronized reads.

## 6. Comprehension Check

**Question 1.** Given `enum Flag { A, B, C }`, what is the iteration result of `EnumSet.of(Flag.C, Flag.A)`?

**Answer:** `A, C`; argument order does not determine iteration order.

**Question 2.** Do `set.contains(null)` and `set.remove(null)` on an `EnumSet` throw `NullPointerException`?

**Answer:** No; both return `false`. However, `set.add(null)` throws `NullPointerException`.

**Question 3.** If a screen needs to display `CRITICAL, HIGH, LOW`, while the enum declares `LOW, CRITICAL, HIGH`, can you call `add()` in the desired order?

**Answer:** No. `EnumSet` still iterates in declaration order. Copy to a `List` and sort using a business `Comparator`.

**Question 4.** While one thread iterates over an `EnumSet`, another thread adds elements; does the iterator not throwing `ConcurrentModificationException` prove the program is safe?

**Answer:** No. `EnumSet` does not provide synchronization for concurrent access on its own. You need to choose a thread-safe mechanism or create a properly protected snapshot.

**Question 5.** Why can `EnumMap` return `null` from `get()` while still containing the corresponding key?

**Answer:** `EnumMap` allows `null` **values**. Use `containsKey()` to distinguish an absent key from a key with a `null` value.

## Key Takeaways

`EnumSet` collects enum constants **without duplicates** and always iterates in **declaration order** of the enum. Use `EnumSet` when that order fits the problem; use a separately sorted `List` when a different business order is needed. The set **forbids adding `null`**, while `contains(null)` and `remove(null)` return `false`. If inputs may be missing, explicitly choose a policy to filter or reject with an error. For multithreaded access, synchronize properly even though the iterator is weakly consistent.

### References

- [Java SE API — `EnumSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumSet.html): iteration order, `null` rules, iterator characteristics, and synchronization.
- [Java SE API — `EnumMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html): key order and `null` rules for keys and values.
- [Java SE API — `Collections.synchronizedSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#synchronizedSet(java.util.Set)): synchronization rules when iterating over a synchronized-wrapper collection.
