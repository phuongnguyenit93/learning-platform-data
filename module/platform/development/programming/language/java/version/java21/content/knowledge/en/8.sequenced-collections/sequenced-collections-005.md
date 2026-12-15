# addFirst, addLast, removeFirst, and removeLast

Java 21 adds Sequenced Collections to represent collections with a clearly defined element encounter order. Instead of having to remember how to add or remove at the beginning and end of each collection type, developers can use the unified methods `addFirst`, `addLast`, `removeFirst`, and `removeLast`.

These four methods operate directly on both ends of a collection. They are useful when building priority-ordered lists, double-ended queues, operation histories, or processing elements in most-recent/oldest order. Specific performance depends on the implementation, so choose a collection type suited to the frequency of operations at the front or back.

## 1. SequencedCollection and operations at both ends

`SequencedCollection<E>` is an interface in `java.util`, introduced in Java 21. This interface extends `Collection<E>` and specifies that element order can be observed from beginning to end.

Key two-ended methods:

| Method | Effect | Return value |
|---|---|---|
| `addFirst(E element)` | Adds an element to the beginning of the collection | Returns no value |
| `addLast(E element)` | Adds an element to the end of the collection | Returns no value |
| `removeFirst()` | Removes and retrieves the first element | Returns the removed element |
| `removeLast()` | Removes and retrieves the last element | Returns the removed element |

To read without removing elements, the interface also provides `getFirst()` and `getLast()`. These methods help inspect both ends before deciding whether to remove.

Declaration example:

```java
import java.util.ArrayList;
import java.util.SequencedCollection;

class Main {
    public static void main(String[] args) {
        SequencedCollection<String> tasks = new ArrayList<>();

        tasks.addLast("Review pull request");
        tasks.addLast("Deploy application");
        tasks.addFirst("Fix build");

        System.out.println(tasks);             // [Fix build, Review pull request, Deploy application]
        System.out.println(tasks.getFirst());  // Fix build
        System.out.println(tasks.getLast());   // Deploy application
    }
}
```

Declaring a variable with the `SequencedCollection` interface allows the program to depend on the ordered-operations contract, rather than depending directly on a concrete implementation such as `ArrayList` or `LinkedList`.

## 2. Adding elements with addFirst and addLast

### 2.1. addFirst(E element)

`addFirst` inserts an element at the first position of the collection. Existing elements follow the new element in the collection's order.

```java
import java.util.ArrayList;
import java.util.SequencedCollection;

class Main {
    public static void main(String[] args) {
        SequencedCollection<String> names = new ArrayList<>();

        names.addLast("Binh");
        names.addLast("Chi");
        names.addFirst("An");

        System.out.println(names); // [An, Binh, Chi]
    }
}
```

This method is suitable when a new element needs to take priority ahead of current elements, for example:

- Adding a high-priority task to the front of a waiting list.
- Bringing the latest record to the top of a display history.
- Adding a processing step that must run before the remaining steps.

`addFirst` does not mean the collection always acts like a stack or queue. It only provides insertion at the front; how the collection is used in an algorithm remains up to the program.

### 2.2. addLast(E element)

`addLast` inserts an element at the end of the collection. This is the operation commonly used when you want to maintain insertion order.

```java
SequencedCollection<String> events = new ArrayList<>();

events.addLast("User signed in");
events.addLast("File uploaded");
events.addLast("Report generated");

System.out.println(events);
// [User signed in, File uploaded, Report generated]
```

Common scenarios:

- Adding a new task to the end of a queue.
- Recording events in the order they occur.
- Building a result list in collection order.

For ordered collection types like List, `addLast` corresponds to appending to the end of the list. For `SequencedSet`, element uniqueness is still preserved: if the element already exists, adding at the beginning or end moves that element to the requested position instead of creating a duplicate copy. Therefore, do not assume that every collection allows duplicate elements.

### 2.3. Order after multiple additions

Both methods can be combined to build a collection from both ends:

```java
SequencedCollection<Integer> numbers = new ArrayList<>();

numbers.addLast(20);
numbers.addFirst(10);
numbers.addLast(30);
numbers.addFirst(5);

System.out.println(numbers); // [5, 10, 20, 30]
```

Each method call changes the observable order of the collection. Subsequent read, traversal, and conversion operations will see this new order.

## 3. Removing elements with removeFirst and removeLast

Unlike the add methods, the two remove methods both mutate the collection and return the removed element. This is useful when you need to take an element out for immediate processing.

### 3.1. removeFirst()

`removeFirst` removes and returns the first element:

```java
SequencedCollection<String> queue = new ArrayList<>();

queue.addLast("Task A");
queue.addLast("Task B");
queue.addLast("Task C");

String nextTask = queue.removeFirst();

System.out.println(nextTask); // Task A
System.out.println(queue);    // [Task B, Task C]
```

This operation fits FIFO (First In, First Out) processing when elements are added at the end and taken from the front. FIFO is a usage rule created by the program from the two operations; `SequencedCollection` itself does not enforce that the collection must be a queue.

### 3.2. removeLast()

`removeLast` removes and returns the last element:

```java
SequencedCollection<String> history = new ArrayList<>();

history.addLast("Open document");
history.addLast("Edit document");
history.addLast("Save document");

String latestAction = history.removeLast();

System.out.println(latestAction); // Save document
System.out.println(history);      // [Open document, Edit document]
```

This operation is suitable when you need to discard the newest element or process in the opposite direction of insertion order.

### 3.3. Combining add and remove at both ends

When combining the four methods, a collection can operate as a double-ended queue (deque):

```java
import java.util.ArrayDeque;
import java.util.SequencedCollection;

class Main {
    public static void main(String[] args) {
        SequencedCollection<String> work = new ArrayDeque<>();

        work.addLast("Normal task");
        work.addFirst("Urgent task");
        work.addLast("Background task");

        String current = work.removeFirst();

        System.out.println(current); // Urgent task
        System.out.println(work);    // [Normal task, Background task]

        String deferred = work.removeLast();

        System.out.println(deferred); // Background task
        System.out.println(work);    // [Normal task]
    }
}
```

In this example, urgent work is placed at the front and taken first; background work is placed at the end and can be taken from the end when needed.

## 4. Reading elements before removing

If you only want to observe both ends, use `getFirst` and `getLast`:

```java
SequencedCollection<String> names = new ArrayList<>();
names.addLast("An");
names.addLast("Binh");

String first = names.getFirst();
String last = names.getLast();

System.out.println(first); // An
System.out.println(last);  // Binh
System.out.println(names); // [An, Binh]
```

These two methods do not modify the collection. Conversely, `removeFirst` and `removeLast` remove the element after retrieving it.

| Purpose | Beginning of collection | End of collection |
|---|---|---|
| Add | `addFirst` | `addLast` |
| Read, without removing | `getFirst` | `getLast` |
| Read and remove | `removeFirst` | `removeLast` |

This distinction helps avoid accidentally removing an element when you only need to inspect data.

## 5. Handling empty collections

`getFirst`, `getLast`, `removeFirst`, and `removeLast` all throw `NoSuchElementException` if the collection is empty. Therefore, if the collection might be empty, check beforehand with `isEmpty()` or handle the exception appropriately.

Some implementations such as `ArrayList` and `LinkedList` allow storing `null`. In that case, `getFirst()` or `removeFirst()` may return `null` because the actual element at the beginning is null; a null return value does not necessarily mean the collection is empty. Use `isEmpty()` to check the empty state. `ArrayDeque` does not allow null elements.

```java
static void processFirst(SequencedCollection<String> items) {
    if (items.isEmpty()) {
        System.out.println("No elements to process");
        return;
    }

    String item = items.removeFirst();
    System.out.println("Retrieved: " + item);
}
```

Do not call `removeFirst` or `getFirst` directly on a collection without knowing its state if the input data can be empty.

If atomic operations are needed in a multithreaded environment, checking `isEmpty()` and then calling `removeFirst()` on an unsynchronized collection can introduce a race condition: another thread may modify the collection between the two calls. Use a concurrent data structure suited to your requirements or synchronize the entire operation block. `SequencedCollection` by itself does not guarantee thread safety.

## 6. Collections that do not support modification

Not every object implementing `SequencedCollection` can add or remove elements. An unmodifiable collection may throw `UnsupportedOperationException` when `addFirst`, `addLast`, `removeFirst`, or `removeLast` is called.

Example:

```java
import java.util.List;

var fixed = List.of("An", "Binh");

// Throws UnsupportedOperationException because List.of creates an unmodifiable list.
// fixed.addFirst("Chi");
```

If you need to modify both ends, create a modifiable collection:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.SequencedCollection;

List<String> source = List.of("An", "Binh");
SequencedCollection<String> editable = new ArrayList<>(source);

editable.addFirst("Chi");
editable.removeLast();

System.out.println(editable); // [Chi, An]
```

Being able to call a method on an interface type does not mean every implementation supports that operation. Determine whether a collection is modifiable from how it was created, the API documentation, and the implementation's contract.

## 7. Performance depends on the implementation

`SequencedCollection` defines the meaning of operations at both ends, but it does not guarantee that every implementation has the same time complexity.

| Implementation | `addFirst` / `removeFirst` | `addLast` / `removeLast` | Notes |
|---|---|---|---|
| `ArrayList` | Typically O(n) due to element shifting | Add last typically amortized O(1); remove last O(1) | Suitable when index access and end-of-list operations dominate |
| `LinkedList` | O(1) | O(1) | Efficient at both ends, but incurs node memory overhead and lacks fast index access |
| `ArrayDeque` | Amortized O(1) | Amortized O(1) | Suitable for double-ended queues; disallows null elements |

These are characteristics of common implementations, not general complexity guarantees of the interface. When choosing:

- Use `ArrayList` if frequent index access is needed and additions are mainly at the end.
- Use `ArrayDeque` if continuous additions/removals at both ends are needed and index access is not required.
- Use `LinkedList` when linked-list characteristics and first/last operations are needed; weigh memory overhead and traversal performance.

Do not choose an implementation based solely on method names. Consider access patterns, element count, add/remove frequency, and actual data constraints.

## 8. Relationship with Deque and List

`SequencedCollection` provides a common contract for ordered collections. The two familiar interfaces `List` and `Deque` both belong to this hierarchy in Java 21.

- For `List`, two-ended operations allow working with order without using index `0` or `size() - 1`.
- For `Deque`, two-ended operations align directly with the double-ended queue model.
- For `SequencedCollection`, code can share two-ended operations without depending on the entire specific API of List or Deque.

Example of writing a function accepting any SequencedCollection:

```java
static <E> E takeNewest(SequencedCollection<E> items) {
    return items.removeLast();
}
```

This function can work with multiple ordered implementations, provided the collection is modifiable and non-empty at call time. If those conditions are not guaranteed, the function needs to check them or clearly specify the input contract.

## 9. Combining with reversed()

`SequencedCollection` also provides `reversed()` to create a view with the reversed order of the original collection. This view is linked to the backing collection; changes through the view are reflected in the backing collection and vice versa.

This matters when calling two-ended operations on the reversed view:

```java
import java.util.ArrayList;
import java.util.SequencedCollection;

class Main {
    public static void main(String[] args) {
        SequencedCollection<String> original = new ArrayList<>();
        original.addLast("A");
        original.addLast("B");
        original.addLast("C");

        SequencedCollection<String> reversed = original.reversed();

        System.out.println(reversed); // [C, B, A]

        reversed.addFirst("D");

        System.out.println(reversed); // [D, C, B, A]
        System.out.println(original); // [A, B, C, D]
    }
}
```

In the reversed view, the beginning and end are seen in the opposite direction of the original collection. Therefore, `reversed.addFirst(x)` corresponds to adding `x` to the end of the original collection. This is a view, not an independent copy; if you need a separate collection, create an explicit copy using an appropriate constructor.

## 10. Common mistakes

| Issue | Cause | How to handle |
|---|---|---|
| Calling `removeFirst` on an empty collection | No element to retrieve and remove | Check `isEmpty()` or handle `NoSuchElementException` |
| Using `getFirst` when the goal is to remove an element | Confusing read-only method with read-and-remove method | Use `removeFirst` when you want to take the element out of the collection |
| Calling `addFirst` on `List.of(...)` | Unmodifiable collection | Create a modifiable copy such as `new ArrayList<>(source)` |
| Using `ArrayList` for very high-frequency first/last operations | Operations at the beginning require shifting elements | Consider `ArrayDeque` or `LinkedList` depending on needs |
| Assuming every SequencedCollection allows null elements | Null rules depend on the implementation | Check the contract of the specific collection |
| Assuming the interface guarantees thread safety | SequencedCollection does not specify synchronization | Use concurrent structures or an appropriate synchronization mechanism |
| Treating `reversed()` as a copy | It is a view linked to the original collection | Create a separate copy if independent data is required |

## 11. Usage guidelines in Java 21

When operating on both ends of a collection, choose the method based on your purpose:

1. Use `addFirst` when a new element should stand at the beginning.
2. Use `addLast` when a new element should stand at the end.
3. Use `getFirst` or `getLast` when you only need to observe.
4. Use `removeFirst` or `removeLast` when you need to retrieve and remove the element.
5. Check for an empty collection before reading or removing if the empty state can occur.
6. Confirm that the collection supports modification and check the implementation's null rules.
7. Choose the implementation based on the frequency of two-ended operations and data access requirements.

The `addFirst`, `addLast`, `removeFirst`, and `removeLast` methods help Java 21 code directly express order-based manipulation intent. Combined with `SequencedCollection`, a program can work consistently with both ends of various collection types while still choosing implementations suited to performance and data contracts.

## References

- [Oracle Java SE 21 API — SequencedCollection](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html)
- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431)
