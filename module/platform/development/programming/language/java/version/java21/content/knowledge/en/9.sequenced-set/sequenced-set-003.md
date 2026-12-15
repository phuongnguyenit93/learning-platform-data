# addFirst, addLast, and Repositioning Existing Elements

Java 21 adds `SequencedSet`, an interface representing a collection that both contains no duplicate elements and has a defined encounter order. The two operations `addFirst()` and `addLast()` allow adding elements to the beginning or end of the set. Crucially, if the element already exists, these operations move that element to the requested position instead of creating a duplicate.

Within the scope of `JAVA_VERSION_JAVA21` (Java 21), `LinkedHashSet` is a familiar implementation of `SequencedSet`. It preserves insertion order and supports position control at both ends. These APIs fit well when you need to both deduplicate and actively arrange processing order, such as a list of business steps or recently used items.

## SequencedSet and Element Order

`SequencedSet` was introduced alongside the Sequenced Collections group in JEP 431. This interface extends `Set` and `SequencedCollection`, so it preserves two properties:

- Each element appears only once according to `Set` equality rules.
- The collection has an encounter order, so the first and last elements can be identified.

`LinkedHashSet` implements `SequencedSet` starting in Java 21. When iterating over a `LinkedHashSet`, elements are returned in insertion order. With the new methods, programs can actively adjust order at both ends without manually composing a remove-then-re-add sequence.

```java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.SequencedSet;

public class SequencedSetBasics {
    public static void main(String[] args) {
        SequencedSet<String> steps = new LinkedHashSet<>(
                List.of("NEW", "PAID", "PACKED"));

        System.out.println(steps); // [NEW, PAID, PACKED]
    }
}
```

Declaring the variable with the `SequencedSet` interface type lets the code express the exact operations the program needs. The actual object is still a `LinkedHashSet`, so order is maintained according to that structure's rules.

## Adding an Element to the Front with addFirst

`addFirst(element)` places the element at the first position of the sequenced set. If the element is not present yet, it is added at the front. If the element already exists, it is moved from its current position to the front; the set size does not increase and no duplicate is created.

```java
SequencedSet<String> steps = new LinkedHashSet<>(
        List.of("NEW", "PAID", "PACKED"));

steps.addFirst("SHIPPED");
System.out.println(steps); // [SHIPPED, NEW, PAID, PACKED]

steps.addFirst("PAID");
System.out.println(steps); // [PAID, SHIPPED, NEW, PACKED]
```

The first call adds `SHIPPED` because the element does not exist yet. The next call moves `PAID` from the third position to the front. `PAID` appears only once.

## Adding an Element to the End with addLast

`addLast(element)` follows the same rule at the other end: a new element is added at the end, while an existing element is moved to the end.

```java
SequencedSet<String> steps = new LinkedHashSet<>(
        List.of("NEW", "PAID", "PACKED"));

steps.addLast("DELIVERED");
System.out.println(steps); // [NEW, PAID, PACKED, DELIVERED]

steps.addLast("NEW");
System.out.println(steps); // [PAID, PACKED, DELIVERED, NEW]
```

After the second call, `NEW` is moved from the front to the end. The set still has four elements, and iteration order reflects the new position.

## Distinguishing add, addFirst, and addLast

These operations all respect the no-duplicates rule of `Set`, but their positional semantics differ:

| Operation | Element Not Present | Element Already Present |
| --- | --- | --- |
| `add(element)` | Added according to the implementation's ordering rules | Does not add a duplicate; does not require repositioning |
| `addFirst(element)` | Added at the front | Moves the element to the front |
| `addLast(element)` | Added at the end | Moves the element to the end |

Example:

```java
SequencedSet<String> names = new LinkedHashSet<>(
        List.of("An", "Binh", "Chi"));

names.add("An");
System.out.println(names); // [An, Binh, Chi]

names.addLast("An");
System.out.println(names); // [Binh, Chi, An]
```

`add("An")` does not change the order because the element already exists. `addLast("An")` clearly expresses the intent to move that element to the end.

Another difference in API signature: `Set.add(E)` returns `boolean` to indicate whether the set changed as a result of adding the element; `SequencedCollection.addFirst(E)` and `addLast(E)` return `void`. If business logic needs to know whether the element was already present before the call, check with `contains()` beforehand. In a multithreaded environment, checking and then mutating must be protected by appropriate synchronization if atomicity is required.

## How Is an Element Considered Already Present?

`SequencedSet` still follows the `Set` contract. An element is considered already present when it equals an existing element according to the set's equality rules. With `LinkedHashSet`, duplicate detection is based on `equals()` and `hashCode()`.

Therefore, when storing custom objects in a `LinkedHashSet`, `equals()` and `hashCode()` must be implemented consistently. If two objects are considered equal, `addFirst()` or `addLast()` moves the existing element according to set rules instead of allowing both to coexist.

Do not mutate fields involved in `equals()` or `hashCode()` while the object is inside a hash-based set. Doing so can prevent the set from finding the element in its expected bucket and break normal membership operations.

## Practical Example: Moving Recently Updated Status to the Front

An admin screen might need to display unique order IDs in most-recently-updated order. Each time an ID is updated, move it to the front:

```java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Objects;
import java.util.SequencedSet;

public class RecentOrders {
    private static final int LIMIT = 5;

    private final SequencedSet<String> recentOrderIds = new LinkedHashSet<>();

    public void markUpdated(String orderId) {
        Objects.requireNonNull(orderId, "orderId");
        recentOrderIds.addFirst(orderId);

        while (recentOrderIds.size() > LIMIT) {
            recentOrderIds.removeLast();
        }
    }

    public List<String> snapshot() {
        return List.copyOf(recentOrderIds);
    }
}
```

In the example, `addFirst()` both adds new IDs and moves existing IDs to the front. The `while` loop removes the last element when the limit is exceeded, thereby keeping at most five unique IDs. The `snapshot()` method uses `List.copyOf()` to return an independent list that prevents callers from modifying the internal set; the list order remains newest-first.

The example class above is not inherently thread-safe. If multiple threads concurrently call `markUpdated()` or read data, synchronize the operations or use a data structure designed for the application's concurrency requirements.

## Combining with reversed()

`SequencedSet` provides `reversed()` to obtain a view with the reversed encounter order. In this view, the last element of the original set becomes the first element of the view and vice versa.

```java
SequencedSet<String> steps = new LinkedHashSet<>(
        List.of("NEW", "PAID", "PACKED"));

SequencedSet<String> reverseView = steps.reversed();
System.out.println(reverseView); // [PACKED, PAID, NEW]

reverseView.addFirst("DELIVERED");
System.out.println(reverseView); // [DELIVERED, PACKED, PAID, NEW]
System.out.println(steps);       // [NEW, PAID, PACKED, DELIVERED]
```

`reversed()` returns a view linked to the original set, not an independent copy. Therefore, changes through the view are reflected in the original set and changes on the original set are visible through the view. Because the viewing direction is reversed, `reverseView.addFirst(x)` corresponds to placing `x` at the end of `steps`.

If you only want to iterate in reverse without modifying data, you can loop over the view:

```java
for (String step : steps.reversed()) {
    System.out.println(step);
}
```

There is no need to create a new `ArrayList` just to iterate in reverse order. Only copy elements from the view into another collection if you need to store an independent result.

## Limitations and Points to Note

- `addFirst()` and `addLast()` are operations that may not be supported by every implementation or every view. An unmodifiable set may throw `UnsupportedOperationException`.
- For structures whose order is determined by a comparator, a program cannot arbitrarily place an element at the front or end while preserving sorting rules; positioning operations may be unsupported.
- `LinkedHashSet` preserves insertion order and does not automatically move an element to the front when simply calling `contains()` or `add()` on an existing element.
- `addFirst()` and `addLast()` return `void`; do not rely on a return value to infer whether an element was newly added or moved.
- `SequencedSet` does not automatically make an implementation thread-safe. Concurrent access must be managed according to application requirements.
- `reversed()` is a view linked to the original collection. Do not treat it as an independent snapshot.

With `LinkedHashSet`, front/back operations generally have expected constant-time performance thanks to the hash structure and ordering links. However, choose a structure based on ordering contracts and actual access requirements; do not generalize the performance characteristics of one implementation to every `SequencedSet`.

## When Should You Use addFirst and addLast?

| Need | Approach |
| --- | --- |
| Add a new element to the front or end of an ordered set | `addFirst()` or `addLast()` |
| Move an existing element to the front on most recent update | `addFirst()` |
| Move an existing element to the end to mark it as just processed | `addLast()` |
| Add an element while keeping its position unchanged if already present | `add()` |
| Iterate in reverse order | `reversed()` |
| Need duplicate elements or index-based access | Choose `List` instead of `SequencedSet` |
| Order is always determined by a comparator | Use a sorted set and follow sorted order |

## Adoption Workflow in Java 21 Projects

1. **Determine whether both uniqueness and encounter order are needed.** If both are needed, `SequencedSet` may fit; if duplicates or indexed positions are needed, consider `List`.
2. **Choose the appropriate implementation.** Use `LinkedHashSet` when insertion order adjustable at both ends is needed.
3. **Choose the right operation.** Use `add()` for normal insertion behavior, `addFirst()` to move to the front, and `addLast()` to move to the end.
4. **Verify element equality.** Ensure `equals()` and `hashCode()` satisfy their contracts when storing custom objects in `LinkedHashSet`.
5. **Manage the reversed view.** Use `reversed()` to iterate or operate in reverse; create a copy if an independent snapshot is needed.
6. **Check mutability and concurrency.** Implementations may not support positioning at both ends or may not be thread-safe.
7. **Compile targeting Java 21.** `SequencedSet`, `addFirst()`, `addLast()`, and `reversed()` are APIs added in Java 21; a compatible runtime is required.

`addFirst()` and `addLast()` make the order of a sequenced set directly controllable. With `LinkedHashSet`, they maintain `Set` uniqueness while allowing new insertions or moving existing elements to the front or end. Choose the operation matching the ordering semantics required by the business logic, and keep in mind that this capability depends on the specific implementation.
