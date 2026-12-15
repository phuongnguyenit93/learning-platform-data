# Designing APIs Accepting SequencedSet When Order Is Part of the Contract

When a method needs to process elements in their exact encounter order while disallowing duplicate elements, the parameter type **SequencedSet<E>** expresses the contract more clearly than **Set<E>**. Starting in Java 21, SequencedSet is a standard interface of the Java Collections Framework, providing a defined iteration order along with two-ended operations.

Choosing the right parameter type helps callers understand what properties the data must have, while API authors know which guarantees they can rely on. However, SequencedSet only guarantees that an encounter order exists; it does not by itself guarantee that the order is insertion order, ascending order, or that the collection is mutable. Those details must be specified separately in the API contract.

## 1. When Should You Accept SequencedSet?

Choose SequencedSet when both of the following are part of the requirements:

- Elements must be unique according to Set rules.
- Encounter order must be preserved and is meaningful to the method's result or behavior.

For example, an API generating breadcrumbs, a sequence of processing stages, a list of unique tags in display order, or ordered priorities may need SequencedSet.

~~~java
import java.util.SequencedSet;

class PipelineView {
    static void printStages(SequencedSet<String> stages) {
        for (String stage : stages) {
            System.out.println(stage);
        }
    }
}
~~~

The loop iterates according to the collection's encounter order. If a caller passes a SequencedSet ordered A, B, C, the API receives and processes it in order A, B, C.

Do not choose SequencedSet merely because you want a modern collection. If a method does not care about order, Set is the more appropriate contract. If order matters but duplicate elements are allowed, consider SequencedCollection or List.

## 2. Choosing the Parameter Type to Match the Contract

Interfaces in the Java Collections Framework express different requirements:

| Parameter Type | Main Guarantee | Use When |
|---|---|---|
| **Collection<E>** | Group of elements, no guarantee of encounter order or uniqueness | Only need to iterate over or process elements |
| **Set<E>** | Unique elements, no guarantee of encounter order | Need deduplication, and order has no meaning |
| **SequencedCollection<E>** | Has encounter order, allows duplicate elements | Order matters, and duplicates are valid |
| **SequencedSet<E>** | Has encounter order and unique elements | Need both order and uniqueness |
| **List<E>** | Ordered, allows duplicates, and supports positional access | Index, position, or index-based operations are part of the contract |
| **SortedSet<E>** | Set ordered by natural ordering or Comparator | Sorted order is part of the contract |

**SequencedSet** is the right choice when an API needs an ordered set without needing index-based access. It does not replace List when numeric positions, duplicate elements, or updates by index are important.

### Do Not Accept Set and Assume Order

A method accepting Set is not allowed to assume a stable iteration order. HashSet does not commit to an encounter order. If order is a mandatory requirement, accept SequencedSet directly at the API boundary:

~~~java
import java.util.SequencedSet;

class NavigationApi {
    static String firstAndLast(SequencedSet<String> items) {
        if (items.isEmpty()) {
            return "Empty list";
        }
        return items.getFirst() + " -> " + items.getLast();
    }
}
~~~

Converting a HashSet to a LinkedHashSet cannot recover the original order because HashSet did not preserve that order in the first place. If an API must accept unordered input, it must specify how to sort or establish an order before calling the method.

## 3. Encounter Order Does Not Mean Insertion Order

SequencedSet commits to an encounter order, but the interface does not prescribe the source of that order. Implementations may maintain insertion order or sorted order:

~~~java
import java.util.LinkedHashSet;
import java.util.SequencedSet;
import java.util.TreeSet;

class OrderSources {
    static void showOrders() {
        SequencedSet<Integer> insertionOrder = new LinkedHashSet<>();
        insertionOrder.add(30);
        insertionOrder.add(10);
        insertionOrder.add(20);

        SequencedSet<Integer> sortedOrder = new TreeSet<>();
        sortedOrder.add(30);
        sortedOrder.add(10);
        sortedOrder.add(20);

        System.out.println(insertionOrder); // [30, 10, 20]
        System.out.println(sortedOrder);    // [10, 20, 30]
    }
}
~~~

If the API only requires preserving whatever order the caller supplies, SequencedSet is sufficient. If the API requires insertion order, document that clearly on the method and require callers to supply the corresponding encounter order. If the API requires ascending order by a Comparator, consider accepting **SortedSet<E>** to express the sorting contract explicitly.

Do not describe a generic SequencedSet parameter as "in the order added" if the method still accepts a TreeSet. The interface type cannot verify that the order originated from insertion operations.

## 4. Using Wildcards When the API Only Reads Elements

If a method only iterates and reads data, the parameter **SequencedSet<? extends E>** allows callers to pass a set of E or a subtype of E. This is a flexible declaration for read-only consumer APIs:

~~~java
import java.util.SequencedSet;
import java.util.function.Consumer;

class SequenceReader {
    static <E> void visit(
            SequencedSet<? extends E> values,
            Consumer<? super E> action
    ) {
        for (E value : values) {
            action.accept(value);
        }
    }
}
~~~

With this parameter, the method can read each element as an E and pass it to Consumer<? super E>. For example, a SequencedSet<Integer> can be passed to a method processing Number.

~~~java
import java.util.LinkedHashSet;
import java.util.SequencedSet;
import java.util.List;

class SequenceReaderExample {
    static void run() {
        SequencedSet<Integer> codes =
                new LinkedHashSet<>(List.of(10, 20, 30));

        SequenceReader.visit(codes, (Number value) ->
                System.out.println(value.doubleValue()));
    }
}
~~~

Wildcards keep the API from forcing callers to match an exact type argument E. However, **? extends E does not make the collection immutable or read-only at runtime**. The method could still call remove(Object) or clear(); the commitment not to mutate the input must still be stated and upheld in the design.

## 5. Clearly Specify Whether the API May Mutate Its Input

SequencedSet is not a read-only interface. It has methods to add, remove, and retrieve elements at both ends. Yet not every implementation supports modification; for example, an unmodifiable wrapper may throw UnsupportedOperationException.

If a method intentionally removes the first element, express that behavior clearly in its name, documentation, and parameter type:

~~~java
import java.util.NoSuchElementException;
import java.util.SequencedSet;

class WorkQueueApi {
    // Requirement: caller passes a modifiable SequencedSet.
    static <E> E takeNext(SequencedSet<E> queue) {
        if (queue.isEmpty()) {
            throw new NoSuchElementException("No elements remaining");
        }
        return queue.removeFirst();
    }
}
~~~

This method mutates the collection owned by the caller. The API documentation must state clearly that the first element will be removed, which exception an empty set triggers, and that the input must support mutation. If the caller passes an unmodifiable set, the removal will fail with UnsupportedOperationException.

If the API has no business reason to mutate the caller's collection, maintain a read-only contract and avoid calling mutating methods. Do not remove elements merely for internal algorithm convenience and leave the caller surprised by a modified collection.

## 6. Returning SequencedSet and Deciding Data Ownership

When a method returns a SequencedSet, the API documentation needs to specify:

- How the result's order is produced.
- Whether the result is mutable.
- Whether the caller can alter the internal data of the object providing the result.
- Whether the result is a view attached to another collection or an independent copy.

If you want to return a snapshot that callers cannot modify, copy the data and wrap it with **Collections.unmodifiableSequencedSet**:

~~~java
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.SequencedSet;

class SequenceSnapshots {
    static <E> SequencedSet<E> snapshot(
            SequencedSet<? extends E> source
    ) {
        SequencedSet<E> copy = new LinkedHashSet<>(source);
        return Collections.unmodifiableSequencedSet(copy);
    }
}
~~~

The LinkedHashSet copy preserves the source's encounter order at the time of copying. The unmodifiable wrapper prevents callers from modifying the set through the returned reference. Because the copy no longer shares structure with source, subsequent changes to source do not alter the snapshot.

Conversely, calling only **Collections.unmodifiableSequencedSet(source)** creates an unmodifiable view over source itself. If other code still modifies source, the view will observe those changes. An unmodifiable view is not synonymous with an independent snapshot.

## 7. Do Not Confuse SequencedSet with SortedSet

SequencedSet only requires a defined encounter order. It does not require elements to be sorted according to Comparable or a Comparator.

If the API needs operations based on sorted order, such as getting the smallest/largest element by comparator or querying a range, consider **SortedSet<E>** or **NavigableSet<E>**:

- SortedSet expresses sorted order and provides the comparator along with first/last operations.
- NavigableSet adds nearest-element queries, ceiling/floor, and range views.
- SequencedSet fits when encounter order is needed without requiring a sorting relationship.

Starting in Java 21, SortedSet extends SequencedSet. Therefore, a SortedSet can be passed to an API accepting SequencedSet. The reverse is not true: you cannot assume every SequencedSet is a SortedSet.

## 8. Example of Designing an API by Display Order

Suppose an application needs to render unique stages in the exact order chosen by the caller. The API only reads the input and preserves its order:

~~~java
import java.util.SequencedSet;

class WorkflowRenderer {
    static String render(SequencedSet<? extends CharSequence> stages) {
        StringBuilder result = new StringBuilder();

        for (CharSequence stage : stages) {
            if (result.length() > 0) {
                result.append(" -> ");
            }
            result.append(stage);
        }

        return result.toString();
    }
}
~~~

Callers can pass a LinkedHashSet if insertion order is the desired display order:

~~~java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.SequencedSet;

class WorkflowExample {
    static void run() {
        SequencedSet<String> stages =
                new LinkedHashSet<>(List.of("Draft", "Review", "Publish"));

        String output = WorkflowRenderer.render(stages);
        System.out.println(output); // Draft -> Review -> Publish
    }
}
~~~

If the caller passes a TreeSet, the renderer will receive TreeSet's sorted order. This matches the contract "preserve the input's encounter order". If the product specifically requires the order Draft, Review, Publish, the API must clarify the source of ordering and the caller must choose the appropriate implementation.

## 9. Checklist for Designing APIs with SequencedSet

- [ ] Encounter order is genuinely part of the API's result or behavior.
- [ ] Set uniqueness is also a requirement of the data.
- [ ] Use SequencedCollection or List if duplicate elements are allowed.
- [ ] Use Set if order does not matter.
- [ ] Distinguish encounter order from insertion order and sorted order.
- [ ] Document clearly whether the method is read-only or mutates the input collection.
- [ ] Do not assume every SequencedSet is mutable.
- [ ] Use extends wildcards for APIs that only consume type E when appropriate.
- [ ] When returning data, specify clearly whether the result is a view, a snapshot, or a mutable collection.
- [ ] Use SortedSet or NavigableSet when comparator order and range queries are part of the contract.
- [ ] Do not convert an unordered Set into a SequencedSet and claim the original order was preserved.

## References

- [Java SE 21 API: SequencedSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedSet.html)
- [Java SE 21 API: SequencedCollection](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html)
- [Java SE 21 API: Collections](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html)
- [Java SE 21 API: SortedSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SortedSet.html)
- [Java SE 21 API: NavigableSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/NavigableSet.html)
- [JEP 431: Sequenced Collections](https://openjdk.org/jeps/431)
