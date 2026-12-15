# Choosing ArrayList, ArrayDeque, or LinkedList based on operation characteristics

`ArrayList`, `ArrayDeque`, and `LinkedList` are all ordered collections in Java, but they are optimized for different kinds of operations. `ArrayList` fits when index-based access is needed; `ArrayDeque` fits when frequently adding or removing elements at both ends; `LinkedList` can be useful when both the `List` and `Deque` contracts are needed, or when frequently inserting/removing at an already positioned iterator.

Java 21 adds the **Sequenced Collections** interface family, giving ordered collections a unified set of operations such as `addFirst`, `addLast`, `getFirst`, `getLast`, `removeFirst`, `removeLast`, and `reversed`. A unified interface does not give the underlying structures the same performance: the same `addFirst` call can be very fast on `ArrayDeque` or `LinkedList`, yet require shifting elements on `ArrayList`.

## 1. Position of the three collections in Sequenced Collections

Java 21 defines `SequencedCollection<E>` for collections with a well-defined encounter order (traversal order). `List` and `Deque` extend this interface:

```mermaid
classDiagram
    Collection <|-- SequencedCollection
    SequencedCollection <|-- List
    SequencedCollection <|-- Deque
    List <|.. ArrayList
    List <|.. LinkedList
    Deque <|.. ArrayDeque
    Deque <|.. LinkedList
```

The diagram only shows the main relationships: `LinkedList` implements both `List` and `Deque`; `ArrayList` implements `List`; `ArrayDeque` implements `Deque`. Therefore:

| Class | Primary interface | Index-based access |
|---|---|---|
| `ArrayList<E>` | `List<E>` | Yes, efficient |
| `ArrayDeque<E>` | `Deque<E>` | Index access not supported |
| `LinkedList<E>` | `List<E>`, `Deque<E>` | Yes via `List`, but requires node traversal |

`SequencedCollection` standardizes how the first and last elements are manipulated. It does not require all classes to share the same storage layout or the same complexity.

## 2. Comparing data structures

### ArrayList: resizable array

`ArrayList` stores element references in an internal resizable array. When adding an element exceeds the current capacity, the implementation must allocate a larger array and copy the references into the new array.

Key characteristics:

- Accessing `get(index)` and updating `set(index, value)` have O(1) complexity.
- Adding at the end typically has amortized O(1) cost; a capacity resize may require O(n).
- Inserting or removing at the beginning or middle typically requires shifting references, resulting in O(n) cost in the general case.
- Sequential iteration is usually efficient because references sit contiguously in the array, taking advantage of memory locality.
- Can contain `null` and supports index-based access via the `List` contract.

This is usually a good default choice for list-shaped data when the application needs index reads, frequent iteration, or mostly appends at the end.

### ArrayDeque: circular-array-based deque

`ArrayDeque` implements `Deque` using a resizable circular array. The two ends of the deque are managed via head/tail positions in the array; when adding or removing elements at either end, the structure does not need to shift all elements like `ArrayList`.

Key characteristics:

- Adding at the front/back has amortized O(1) cost; when the array needs to grow, a single operation may cost O(n).
- Retrieving or removing at the front/back has O(1) cost.
- Does not support `get(index)` or `set(index)` like `List`.
- Searching via `contains` still requires traversal, typically O(n).
- Disallows `null` elements.
- Has better memory locality than a linked list in many workloads because references are stored in an array.

`ArrayDeque` fits FIFO queues, LIFO stacks, and algorithms that need to add/remove elements at both ends without needing index-based access.

### LinkedList: doubly linked list

`LinkedList` stores each element in a separate node. Each node holds references to the element, the previous node, and the next node. The linked structure allows adding or removing nodes at both ends without shifting the remaining elements.

Key characteristics:

- Adding or removing at the front/back has O(1) cost.
- Retrieving an element by index requires traversing nodes, so `get(index)` and `set(index)` have O(n) cost in the general case.
- Inserting/removing by index requires finding the node first, so total cost is typically O(n).
- If a `ListIterator` is already positioned at the target spot, `add` or `remove` at the iterator position has O(1) cost without re-finding the node.
- Each node incurs memory overhead and separate allocation; locality is typically worse than array-based structures.
- Can contain `null` and implements both `List` and `Deque`.

`LinkedList` can be suitable when both the `List` and `Deque` contracts are needed on the same object, or when the program frequently modifies the list at an already positioned iterator. It is not automatically faster than `ArrayList` merely because middle insertions/removals occur.

## 3. Operation complexity table

The following table describes the typical complexity of these implementations in the JDK. O(1) is constant time; amortized O(1) means the average cost over a sequence of operations is constant even though occasional array resizes cost O(n).

| Operation | `ArrayList` | `ArrayDeque` | `LinkedList` |
|---|---:|---:|---:|
| Get element by index | O(1) | Not supported | O(n) |
| Update by index | O(1) | Not supported | O(n) |
| Add at end | Amortized O(1) | Amortized O(1) | O(1) |
| Remove at end | O(1) | O(1) | O(1) |
| Add at beginning | O(n) | Amortized O(1) | O(1) |
| Remove at beginning | O(n) | O(1) | O(1) |
| Add/remove at middle index | O(n) | Not supported | O(n) to locate position; O(1) if an iterator is already there |
| Search `contains` | O(n) | O(n) | O(n) |
| Full traversal | O(n) | O(n) | O(n) |

Complexity does not tell the whole runtime story. At the same O(n), `ArrayList` often has an advantage due to locality and fewer node allocations; for two-ended operations, `ArrayDeque` is usually the more efficient choice for an array-backed deque. Measure on realistic workloads if performance is an important requirement.

## 4. Choose ArrayList when List and index access are needed

For example, a screen displaying a product list often reads multiple elements by position, iterates over the full list, and adds new products at the end:

```java
import java.util.ArrayList;
import java.util.List;

record Product(String code, String name) {
}

List<Product> products = new ArrayList<>();
products.add(new Product("P-01", "Keyboard"));
products.add(new Product("P-02", "Mouse"));
products.addLast(new Product("P-03", "Monitor"));

Product second = products.get(1);
Product last = products.getLast();
```

`ArrayList` fits because both `get(1)` and `getLast()` directly access positions in the array. In Java 21, `List` inherits the first/last operations of `SequencedCollection`, so `addFirst`, `addLast`, `getFirst`, `getLast`, `removeFirst`, `removeLast`, and `reversed` can be used with an `ArrayList`.

However, having the API available does not mean every operation is cheap. `products.addFirst(product)` must shift existing elements to make room at the start of the list, costing O(n). If the application frequently adds/removes at the front, consider a different structure.

When the approximate element count is known in advance, you can create `ArrayList` with an appropriate initial capacity or use `ensureCapacity` to reduce array resizes. This is an allocation optimization; it does not change the complexity of middle insertions/removals.

## 5. Choose ArrayDeque for queues and stacks

### FIFO queue

A FIFO queue processes elements in the order they were added: add at the end, take from the front.

```java
import java.util.ArrayDeque;
import java.util.Deque;

Deque<String> jobs = new ArrayDeque<>();
jobs.addLast("job-001");
jobs.addLast("job-002");
jobs.addLast("job-003");

String nextJob = jobs.removeFirst(); // job-001
```

Both end operations on `ArrayDeque` have amortized O(1) cost, making it suitable for queues that grow and shrink frequently.

### LIFO stack

A LIFO stack takes the most recently added element first. You can use `push` and `pop` on `Deque`:

```java
Deque<String> history = new ArrayDeque<>();
history.push("open-home");
history.push("open-settings");
history.push("edit-profile");

String lastAction = history.pop(); // edit-profile
```

`push` adds at the front of the deque and `pop` removes from the front of the deque. For stacks/queues that do not require index access, `ArrayDeque` is usually the right choice.

`ArrayDeque` disallows `null`. Consequently, methods like `peekFirst()` or `pollFirst()` return `null` when the deque is empty without confusion with a valid `null` element. Conversely, `getFirst()` and `removeFirst()` throw `NoSuchElementException` if the deque is empty. `LinkedList` allows `null`, so if `peekFirst()` or `pollFirst()` is used on it, a `null` result could mean either an empty deque or an actual `null` head element. Choose the method group according to how your program wants to handle the empty state.

## 6. When is LinkedList advantageous?

`LinkedList` has two distinguishing traits: it implements both `List` and `Deque`, and if an iterator is already at the right position, nodes can be inserted/removed without shifting elements.

Example:

```java
import java.util.LinkedList;
import java.util.ListIterator;

LinkedList<String> steps = new LinkedList<>();
steps.add("validate");
steps.add("save");
steps.add("notify");

ListIterator<String> iterator = steps.listIterator();
while (iterator.hasNext()) {
    if (iterator.next().equals("save")) {
        iterator.add("audit");
        break;
    }
}
```

Once the iterator stands at the found position, `iterator.add("audit")` inserts the node there without shifting the remaining elements. However, locating the position still requires traversing the list. If the program frequently calls `get(index)` or seeks by index before inserting/removing, total cost remains O(n), and `ArrayList` may run faster in practice.

Another reason to choose `LinkedList` is when a single object needs to be passed to both an API expecting `List` and an API expecting `Deque`. Only choose this when requiring both contracts on the same object is genuinely necessary; if only two-ended operations are needed, `ArrayDeque` is typically more compact and memory-efficient.

## 7. SequencedCollection API in Java 21

Before Java 21, first/last operations were expressed inconsistently between `List` and `Deque`. `Deque` already had methods like `addFirst` and `removeLast`, while `List` mostly relied on index-based operations. Java 21 introduces `SequencedCollection` to standardize those operations for collections with an encounter order.

Key methods:

| Method | Meaning |
|---|---|
| `addFirst(e)` | Adds an element to the beginning |
| `addLast(e)` | Adds an element to the end |
| `getFirst()` | Retrieves the first element, throws if empty |
| `getLast()` | Retrieves the last element, throws if empty |
| `removeFirst()` | Retrieves and removes the first element, throws if empty |
| `removeLast()` | Retrieves and removes the last element, throws if empty |
| `reversed()` | Returns a view with reversed encounter order |

Example with `List`:

```java
List<String> names = new ArrayList<>();
names.addLast("An");
names.addLast("Binh");
names.addFirst("Chi");

String first = names.getFirst();
List<String> reverseView = names.reversed();
```

`reversed()` returns a reverse-ordered view rather than creating an independent copy. Changes through the view are reflected in the original collection and vice versa. The complexity of operations on the view depends on the backing implementation: reversing an `ArrayList` does not turn it into a deque with O(1) front operations.

`ArrayDeque` also supports `reversed()` via `Deque`. The reversed view enables reverse traversal without copying the collection just to reverse its order. If an independent copy is required, create a new collection from the view instead of mistaking `reversed()` for a copy operation.

## 8. Practical differences to consider

| Criterion | ArrayList | ArrayDeque | LinkedList |
|---|---|---|---|
| Data model | Dynamic array | Circular array | Doubly linked nodes |
| Has traversal order | Yes | Yes | Yes |
| `List` contract | Yes | No | Yes |
| `Deque` contract | No | Yes | Yes |
| Index access | Fast | None | Slow |
| Two-ended operations | Front slow, back fast | Fast | Fast |
| Extra memory cost | Spare array capacity | Spare array capacity | Node references and per-node overhead |
| Allows `null` | Yes | No | Yes |
| Locality during traversal | Generally good | Generally good | Generally poorer |

None of these three classes is automatically synchronized. If multiple threads concurrently modify a collection, an appropriate synchronization mechanism or a concurrent collection matching the requirements is needed. Do not treat fail-fast iterators as a synchronization mechanism or a guarantee to detect all concurrent access.

## 9. Decision tree for choosing a collection

```text
Need frequent index-based access?
  ├── Yes -> ArrayList
  └── No
       |
       Need frequent add/remove operations at both ends?
         ├── Yes -> ArrayDeque
         └── No
              |
              Need both List and Deque on the same object,
              or frequently modify at an existing ListIterator position?
                ├── Yes -> Consider LinkedList
                └── No  -> Start with ArrayList if List is needed;
                             choose the structure matching the actual API otherwise.
```

This is an initial selection guide. For specialized workloads, measure time, allocations, and memory on representative data. Do not choose `LinkedList` solely because an insertion/removal is O(1) once a node is found; the cost of locating the position and allocating nodes can still outweigh `ArrayList`'s array-shifting cost.

## 10. Conclusion

Choose the collection according to the dominant operations:

- Choose **`ArrayList`** when `List`, index-based access, sequential iteration, and appending at the end are needed.
- Choose **`ArrayDeque`** when a queue, stack, or frequent operations at both ends are needed.
- Choose **`LinkedList`** when both `List` and `Deque` on the same object are needed, or when you have an iterator at positions with frequent insertions/removals and node overhead is acceptable.

Sequenced Collections in Java 21 provide a unified first/last API and a reverse-ordered view, helping code express intent more clearly. To choose the right implementation, you still need to understand data structures, complexity, memory, and real workload characteristics.

## References

- [JEP 431: Sequenced Collections](https://openjdk.org/jeps/431) — design goals and Sequenced Collections interfaces introduced in Java 21.
- [Java SE 21 API — SequencedCollection](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html) — contract for first/last operations and `reversed()`.
- [Java SE 21 API — ArrayList](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/ArrayList.html) — resizable-array implementation of `List`.
- [Java SE 21 API — ArrayDeque](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/ArrayDeque.html) — resizable-array implementation of `Deque` and its `null`-prohibiting rule.
- [Java SE 21 API — LinkedList](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/LinkedList.html) — doubly linked list implementation of `List` and `Deque`.
