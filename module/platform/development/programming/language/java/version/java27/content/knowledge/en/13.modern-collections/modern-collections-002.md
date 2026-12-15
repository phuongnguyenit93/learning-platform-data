# ArrayList, ArrayDeque, and Choosing by Access Pattern

In Java 27, when you need to store an **ordered** sequence of elements, two common choices are `ArrayList<E>` and `ArrayDeque<E>`. Both use resizable array-backed storage, yet they **do not serve the same access pattern**:

- **`ArrayList`** provides the `List` interface: accessing, updating, and inserting/removing by **index**; especially suited when you frequently read elements at arbitrary positions and append elements to the end.
- **`ArrayDeque`** provides the `Deque` interface: adding, reading, or removing elements at the **head and tail**; suited for FIFO queues, LIFO stacks, and double-ended algorithms.

The decision to choose a data structure should not rely mechanically on the name "list" or "queue". Look at **the operations that account for most of the runtime**: reading position `i`, appending at the end, taking from the head, inserting in the middle, or searching by value. This lesson belongs to the **Modern Collections** chapter of Java 27 and uses only APIs and conventions that remain appropriate in current Java.

## 1. Identify the access pattern before choosing a collection

Consider a learning management system with the following requirements:

| Requirement | Dominant Access Pattern | Initial Choice |
|---|---|---|
| Display a list of lessons, fetch the `i`-th lesson | Indexed read, sequential traversal | `ArrayList` |
| Accumulate processing results for ordered reporting | Append to end, read and traverse | `ArrayList` |
| Request queue processed in arrival order | Append to tail, take from head (FIFO) | `ArrayDeque` |
| Undo operation history | Push to head, pop from head (LIFO) | `ArrayDeque` |
| Maintain a window of the most recent events | Append to tail, evict from head | `ArrayDeque` |
| Frequent middle insertions/removals by index | Must re-evaluate data structure and algorithm | Do not assume either is optimal by default |
| Multiple threads updating a queue concurrently | Need an appropriate concurrent collection | Do not use either class directly without synchronization |

**Rule:** "ordered" does not mean "indexed". `ArrayDeque` has a traversal order from head to tail, but it **does not have** `get(int index)` like `List`.

### Quick look at the two contracts

`ArrayList` implements `List` and `RandomAccess`; `ArrayDeque` implements `Deque`, where `Deque` extends `Queue` and `SequencedCollection`.

Both `List` and `Deque` are collections with an **encounter order**, but they differ in API promises:

- `List` allows index-based operations `get(i)`, `set(i, value)`, `add(i, value)`, `remove(i)`.
- `Deque` focuses on `addFirst`, `addLast`, `removeFirst`, `removeLast`, and `peek`/`poll` variants.
- Both interfaces support two-ended access via `SequencedCollection` since Java 21, but **having the same API name does not mean having the same cost**.

## 2. ArrayList: a resizable array-backed list

`ArrayList<E>` stores element references in a defined order, allows duplicate elements, and allows `null`. It is a **mutable** implementation of `List`.

Example using `ArrayList` to manage lessons:

```java
import java.util.ArrayList;
import java.util.List;

List<String> lessons = new ArrayList<>(
        List.of("Variables and Types", "Conditionals", "Loops")
);

System.out.println(lessons.get(1)); // Conditionals

lessons.add("Collections");          // append to end
lessons.set(0, "Data Types");        // replace value at index 0
lessons.add(1, "Methods");           // insert at position 1

System.out.println(lessons);
// [Data Types, Methods, Conditionals, Loops, Collections]
```

Important details:

- **Zero-based indexing**. `get(0)` reads the first element, `get(size() - 1)` reads the last element if the list is non-empty.
- `get(index)` and `set(index, value)` have `O(1)` time complexity because they access elements by position in the internal array.
- `add(value)` or `addLast(value)` appends at the end with **amortized `O(1)`** cost, though occasionally it must allocate a larger backing array and copy elements.
- `add(index, value)` and `remove(index)` generally have to shift subsequent elements: `O(n)` in the general case.
- `contains(value)` and `indexOf(value)` must search by content: `O(n)`; do not infer from fast `get(index)` that "finding an element" is also fast.

`ArrayList` has two concepts: **size** and **capacity**. `size()` is the logical number of elements currently present; capacity is the size of the internal array. They are not necessarily equal. The exact capacity growth policy is an implementation detail; do not write logic that depends on a fixed growth factor.

### When is ArrayList appropriate?

- Random access `get(i)` is a key operation.
- A `List` API is needed for libraries, index-based pagination, or processing an ordered sequence.
- Additions occur mainly at the **end**, not repeatedly at the front.
- Sequential traversal over a modifiable dataset is desired.

`ArrayList` does not automatically sort elements. If sorting is needed, use APIs like `list.sort(comparator)` and consider rules about mutating input order.

## 3. ArrayDeque: an array-backed double-ended queue

`ArrayDeque<E>` is a `Deque` implementation backed by a resizable array. It imposes no fixed element-count capacity limit and supports operations at **both ends**.

```java
import java.util.ArrayDeque;
import java.util.Deque;

Deque<String> queue = new ArrayDeque<>();

queue.addLast("Request A");
queue.addLast("Request B");
queue.addFirst("Priority Request");

System.out.println(queue.removeFirst()); // Priority Request
System.out.println(queue.removeFirst()); // Request A
System.out.println(queue.peekFirst());   // Request B, not removed
```

Key differences compared to `ArrayList`:

- `addFirst`, `addLast`, `removeFirst`, and `removeLast` run in **amortized `O(1)`** time on `ArrayDeque`.
- `ArrayDeque` **does not allow `null` elements**. Adding `null` throws `NullPointerException`.
- There is no `get(index)` or `set(index, value)` on the `Deque`/`ArrayDeque` interface. To find an inner element, you must iterate or use a search-by-value method.
- `contains`, `removeFirstOccurrence`, and `removeLastOccurrence` have `O(n)` complexity; a deque is not a fast key-lookup structure.
- `ArrayDeque` supports duplicate elements, just like `ArrayList`.

For continuous additions/removals at both ends, `ArrayDeque` avoids `ArrayList`'s shifting cost at the front. Even so, **a storage expansion** can still take `O(n)`; the accurate description is *amortized*, not that every single operation guarantees strictly constant time.

### Head and tail of a deque

`Deque` uses the following terms:

- **Head / first**: the front element.
- **Tail / last**: the back element.
- **FIFO**: enter at tail, exit at head.
- **LIFO**: push at head, pop at head.

All examples should use consistent "head" and "tail" conventions, especially when replacing shorthand names `offer`, `poll`, `push`, or `pop` with direction-explicit methods.

## 4. Operation cost comparison table

The table below summarizes typical complexities on **`ArrayList`** and **`ArrayDeque`**, where `n` is the number of elements. These are typical contract/implementation costs, not guaranteed real-world timings for every workload.

| Operation | `ArrayList` | `ArrayDeque` |
|---|---|---|
| Get element at index `i` | `O(1)` via `get(i)` | No direct indexed access API; requires `O(n)` traversal |
| Read first element | `O(1)` via `getFirst()` | `O(1)` via `getFirst()` / `peekFirst()` |
| Read last element | `O(1)` via `getLast()` | `O(1)` via `getLast()` / `peekLast()` |
| Append at end | `O(1)` amortized | `O(1)` amortized |
| Prepend at front | `O(n)` due to shifting elements | `O(1)` amortized |
| Remove from front | `O(n)` due to shifting elements | `O(1)` amortized |
| Remove from end | `O(1)` | `O(1)` amortized |
| Middle insert by index | `O(n)` | Not directly supported |
| Find element by value | `O(n)` | `O(n)` |
| Full traversal | `O(n)` | `O(n)` |

Edge cases such as removing the last element in `ArrayList` do not require shifting the array, so they are faster than removing from the front. In `ArrayDeque`, removing **a middle element by value** may still require searching and shifting, so do not assume *every* removal on a deque is `O(1)`.

### Illustrating the difference between indexed reads and double-ended operations

```java
List<String> names = new ArrayList<>(List.of("An", "Binh", "Chi"));
String second = names.get(1);       // O(1)

Deque<String> tasks = new ArrayDeque<>(List.of("A", "B", "C"));
String next = tasks.removeFirst();  // O(1) amortized

// Wrong API type: Deque does not declare get(int).
// String secondTask = tasks.get(1);
```

If a program repeatedly converts a deque into a list just to call `get(i)`, you may have chosen the wrong abstraction upfront. Converting or copying data generally costs `O(n)`.

## 5. Using ArrayDeque as a FIFO queue

A **first-in, first-out** queue processes requests in arrival order. With `Deque`, we append at the tail and retrieve from the head:

```java
import java.util.ArrayDeque;
import java.util.Deque;

public class FifoDemo {
    public static void main(String[] args) {
        Deque<String> requests = new ArrayDeque<>();

        requests.offerLast("R-101");
        requests.offerLast("R-102");
        requests.offerLast("R-103");

        while (!requests.isEmpty()) {
            String request = requests.pollFirst();
            System.out.println("Processing " + request);
        }
    }
}
```

Output:

```text
Processing R-101
Processing R-102
Processing R-103
```

This is a **single-threaded processing simulation**. `ArrayDeque` is not a concurrent queue for unsynchronized multiple producers/consumers. For multithreaded data, see the concurrency section for specialized queue/deque types.

With a `Queue<String> queue = new ArrayDeque<>();` declaration, you can also write `offer(e)` to append to the tail and `poll()` to take from the head. Use the `Queue` type when the API only needs FIFO, and use `Deque` when both ends are genuinely needed.

## 6. Using ArrayDeque as a LIFO stack

A **last-in, first-out** stack is suitable for managing undo history, depth-first search, or nested state processing. In modern Java code, use `Deque` instead of the legacy `Stack` class.

```java
import java.util.ArrayDeque;
import java.util.Deque;

public class UndoDemo {
    public static void main(String[] args) {
        Deque<String> undo = new ArrayDeque<>();

        undo.push("Enter title");
        undo.push("Add image");
        undo.push("Change color");

        System.out.println(undo.pop());  // Change color
        System.out.println(undo.pop());  // Add image
        System.out.println(undo.peek()); // Enter title
    }
}
```

Equivalent calls in `Deque`:

| LIFO Call | Operation at Deque Head |
|---|---|
| `push(value)` | `addFirst(value)` |
| `pop()` | `removeFirst()` |
| `peek()` | `peekFirst()` |

Do not use `addLast()` to push onto a stack and `pop()` to pop unless you intentionally want a different convention: the operations would no longer form a LIFO pair as above.

## 7. Choosing exception-throwing APIs vs. special return values

`Deque` provides method pairs with **the same positional semantics** but different ways of reporting an absent element.

| Need | Throws Exception when Deque is Empty | Returns `null` when Deque is Empty |
|---|---|---|
| Read head without removing | `getFirst()` | `peekFirst()` |
| Retrieve/remove head | `removeFirst()` | `pollFirst()` |
| Read tail without removing | `getLast()` | `peekLast()` |
| Retrieve/remove tail | `removeLast()` | `pollLast()` |

```java
Deque<String> deque = new ArrayDeque<>();

System.out.println(deque.peekFirst()); // null
System.out.println(deque.pollFirst()); // null

// Both statements below throw NoSuchElementException.
// deque.getFirst();
// deque.removeFirst();
```

Because `ArrayDeque` forbids storing `null`, a `null` result from `peekFirst` or `pollFirst` can unambiguously be interpreted as "no element". Conversely, `ArrayList` **can contain `null`**, so a `null` value from `list.get(i)` may actually be data rather than an empty list.

### The add / offer pair

- `addFirst(e)` and `addLast(e)` throw an exception if unable to insert due to implementation capacity restrictions.
- `offerFirst(e)` and `offerLast(e)` return a `boolean` indicating whether insertion succeeded in capacity-bounded implementations.
- `ArrayDeque` **expands automatically and has no fixed capacity bound in its contract**, so normal valid insertions succeed (barring errors like `null` or out-of-memory). Do not use `offer` as a mechanism to automatically enforce an element count threshold.

The API choice depends on what "empty" or "full" means: if it is a normal condition, `poll`/`peek` or `offer` usually expresses intent better; if it is a logic error, the exception-throwing form can be helpful.

## 8. List also has head/tail operations in modern Java

Since Java 21, `SequencedCollection` provides methods such as `getFirst`, `getLast`, `addFirst`, `addLast`, `removeFirst`, `removeLast`, and `reversed`. Both `List` and `Deque` participate in this ordered collection model.

```java
import java.util.ArrayList;
import java.util.List;

List<String> sections = new ArrayList<>(List.of("Introduction", "Body"));
sections.addLast("Summary");
sections.addFirst("Table of Contents");

System.out.println(sections.getFirst()); // Table of Contents
System.out.println(sections.getLast());  // Summary
System.out.println(sections.reversed());
// [Summary, Body, Introduction, Table of Contents]
```

**Performance warning:** `sections.addFirst(...)` is valid, but it **does not** turn `ArrayList` into an efficient deque. With `ArrayList`, inserting at the head still shifts elements: typically `O(n)`. Conversely, `ArrayDeque.addFirst` is designed for amortized `O(1)` double-ended operations.

**`reversed()` returns a reverse-ordered view**, not a default copy into a new collection. Modifications through the view may propagate to the underlying collection if the implementation allows it. When an independent copy is needed, create a new collection explicitly, such as `new ArrayList<>(sections.reversed())`.

### Why can't List and Deque be swapped arbitrarily?

Even though both are ordered and share head/tail APIs, they differ in important ways:

- `List` has indexed access and element-order equality rules under `List.equals`.
- `Deque` promises no indexed access; implementations generally do not have element-wise equality contracts like `List`.
- `ArrayList` can hold `null`; `ArrayDeque` cannot.
- `List` usually makes sense when callers need direct position management; `Deque` fits when callers only care about elements at both ends.

Therefore, choose parameter and return types according to the **exact contract required**, not merely by methods they happen to share.

## 9. Recent-data window: append to tail, evict from head

A monitoring application might only need to keep the **three most recent events** for display. If you use an `ArrayList` and repeatedly call `remove(0)`, that operation shifts the remaining elements. `ArrayDeque` fits better because it only operates at the two ends.

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;

public class RecentEventsDemo {
    public static void main(String[] args) {
        int limit = 3;
        if (limit <= 0) {
            throw new IllegalArgumentException("limit must be positive");
        }

        Deque<String> recent = new ArrayDeque<>();

        for (String event : List.of("E1", "E2", "E3", "E4", "E5")) {
            if (recent.size() == limit) {
                recent.removeFirst(); // drop oldest event
            }
            recent.addLast(event);     // record newest event
        }

        System.out.println(recent); // [E3, E4, E5]
    }
}
```

In this single-threaded example, each insertion performs at most one head eviction. After processing, the deque maintains at most `limit` elements.

**Note:** This is an **application-logic** limit; `new ArrayDeque<>(limit)` only sets initial capacity and **does not** turn the deque into a bounded queue. If multiple threads append concurrently, checking `size()` then calling `removeFirst()`/`addLast()` does not become safe merely by using a deque. Synchronization or an appropriate concurrent structure is needed.

A common mistake is choosing `ArrayList` because you want to "store in order", even though the entire workflow only touches the head/tail. In such cases, the `Deque` API expresses intent better.

## 10. Iterating and modifying collections properly

Both structures can be iterated in element order:

```java
List<String> people = new ArrayList<>(List.of("An", "Binh", "Chi"));
for (String person : people) {
    System.out.println(person);
}

Deque<String> tasks = new ArrayDeque<>(List.of("A", "B", "C"));
for (String task : tasks) {
    System.out.println(task);
}
```

`ArrayList` and `ArrayDeque` have iterators designed to be **fail-fast** on a best-effort basis. If the structure is modified improperly during iteration, `ConcurrentModificationException` may occur. However, **never rely on this exception to guarantee correctness or thread safety**; it is merely a diagnostic aid for certain bugs.

### Do not remove elements directly via collection API inside enhanced-for

Problematic example:

```java
List<Integer> values = new ArrayList<>(List.of(1, 2, 3, 4));

// Do not do this:
// for (int value : values) {
//     if (value % 2 == 0) {
//         values.remove(Integer.valueOf(value));
//     }
// }
```

To remove conditionally, a clearer approach is:

```java
values.removeIf(value -> value % 2 == 0);
System.out.println(values); // [1, 3]
```

`removeIf` is available on `Collection`; with `ArrayDeque`, you can also remove elements conditionally as appropriate:

```java
Deque<String> queue = new ArrayDeque<>(List.of("A", "B", "C"));
queue.removeIf("B"::equals);
System.out.println(queue); // [A, C]
```

If you need fine-grained control over the current iteration position, use `Iterator` and `iterator.remove()` per the iterator contract. For lists, `ListIterator` can be used for additional valid `List` operations.

### Cost of removing by value

Even though `ArrayDeque` is fast at both ends, `removeIf`, `contains`, and removing an arbitrary middle element **do not** benefit from `pollFirst()`'s `O(1)` behavior. They must scan/search the sequence; complexity can be `O(n)`. If the problem is actually key-based lookup and removal, look at `Map` or `Set` structures instead of forcing a deque to act as an index.

## 11. Null, copies, and immutability

Data structure selection also depends on the **data contract**, not just operation costs.

### ArrayList allows null, which can complicate caller code

```java
List<String> labels = new ArrayList<>();
labels.add(null);
labels.add("Has content");

System.out.println(labels.size()); // 2
System.out.println(labels.getFirst()); // null
```

If `null` is not a valid domain value, reject or normalize it at the boundary. Do not use the fact that `ArrayList` "allows null" as an excuse to skip validation.

### ArrayDeque does not allow null

```java
Deque<String> events = new ArrayDeque<>();
// events.addLast(null); // Throws NullPointerException
```

Disallowing `null` lets `pollFirst()` and `peekFirst()` consistently use `null` to indicate an empty deque.

### Do not confuse modifiable lists with unmodifiable lists

The following list creation methods **do not** share the same mutability:

```java
List<String> fixed = List.of("A", "B");
List<String> copied = List.copyOf(fixed);
List<String> mutable = new ArrayList<>(fixed);

// fixed.add("C");  // UnsupportedOperationException
// copied.add("C"); // UnsupportedOperationException
mutable.add("C");   // Valid
```

`List.of` and `List.copyOf` create lists that are unmodifiable through the `List` interface and **reject null**. `new ArrayList<>(source)` creates a modifiable list containing the source's elements at construction time.

If you need to publish a list snapshot that prevents external structural edits:

```java
public List<String> snapshot(List<String> source) {
    return List.copyOf(source);
}
```

`List.copyOf` provides an unmodifiable list that does not reflect subsequent structural changes in the source. However, if the inner elements are **mutable objects**, normal copies only **shallowly** copy references. An unmodifiable list does not automatically make the entire inner object graph deeply immutable.

`new ArrayDeque<>(collection)` also creates a new deque in the source's iteration order, but **does not** deep-clone elements. If the source contains `null`, copying into `ArrayDeque` will fail because deques forbid `null`.

## 12. Choosing variable and API types by needed capability

APIs that consume collections can usually be declared with an **interface** instead of a concrete implementation.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.Queue;

List<String> results = new ArrayList<>();
Queue<String> pending = new ArrayDeque<>();
Deque<String> undo = new ArrayDeque<>();
```

- `List` expresses the promise "caller needs indexing, order, and list operations".
- `Queue` expresses "caller needs a FIFO flow", without necessarily knowing about both ends.
- `Deque` expresses "caller needs operations at the head or tail".
- Only use concrete `ArrayList` or `ArrayDeque` in signatures when implementation-specific APIs are actually required.

Example of a method consuming a queue:

```java
static void drain(Queue<String> queue) {
    String next;
    while ((next = queue.poll()) != null) {
        System.out.println("Processing: " + next);
    }
}
```

This snippet assumes the queue does not contain `null` (true for `ArrayDeque`). If you want a completely general API for any `Queue` implementation, pay attention to the implementation's null contract, because `null` from `poll()` only signals an empty queue when `null` is not used as an element.

A method that only reads and displays a list can take `List<? extends Lesson>` instead of a concrete `ArrayList<Lesson>`, if that general signature fits the need. Using interfaces as contracts lets you swap implementations later without changing all calling code.

## 13. Memory and choosing initial capacity

For large workloads, you can consider **initial capacity** when the element count is roughly predictable.

```java
int expectedCount = 50_000;

ArrayList<String> items = new ArrayList<>(expectedCount);
ArrayDeque<String> jobs = new ArrayDeque<>(expectedCount);

for (int i = 0; i < expectedCount; i++) {
    items.add("item-" + i);
    jobs.addLast("job-" + i);
}
```

Notes:

- The `ArrayList(int initialCapacity)` constructor sets initial capacity; it **does not** pre-populate elements. `items.size()` is still 0 initially.
- The `ArrayDeque(int numElements)` constructor creates an empty deque with enough capacity to hold the expected number of elements. It **does not** cap the maximum element count at that number.
- `ArrayList.ensureCapacity(minCapacity)` can be helpful when you already have a list and are about to add a large number of elements.
- Over-reserving capacity also wastes memory. Do not pick an overly large number without workload data.
- Do not rely on array growth ratios, default limits, or specific internal layouts: these details are not API contracts for algorithm design.

When frequently inserting/removing large numbers of elements, measure elapsed time, allocation rate, GC pauses, and actual data sizes. Big-O indicates asymptotic trend for large `n`; it does not capture memory allocation costs, CPU cache behavior, boxing, or real-scale data access patterns.

## 14. Do not use ArrayList / ArrayDeque directly as concurrent collections

Both `ArrayList` and `ArrayDeque` are **not thread-safe** when multiple threads access and modify them concurrently without proper coordination.

The following code is **unsafe** if executed concurrently by multiple threads:

```java
Deque<String> queue = new ArrayDeque<>();

// Thread A:
queue.addLast("A");

// Thread B:
String value = queue.pollFirst();
```

Even if both statements look simple, there are no thread-safety or visibility guarantees when sharing a deque this way. Likewise, `ArrayList` is unsafe when multiple threads update its structure without synchronization.

Current concurrency alternatives to consider by **specific characteristics**:

| Requirement | Potentially Suitable Choice | Notes |
|---|---|---|
| Multithreaded shared FIFO, no blocking wait needed | `ConcurrentLinkedQueue` | Lock-free concurrent queue, does not support null |
| Multithreaded shared both ends, non-blocking | `ConcurrentLinkedDeque` | Concurrent deque, does not support null |
| Bounded-capacity FIFO queue waiting when empty/full | `ArrayBlockingQueue` | Array-backed blocking queue with fixed capacity |
| Multithreaded deque, can block on take/add | `LinkedBlockingDeque` | Capacity limit can be configured |
| Read-heavy list, rare updates | `CopyOnWriteArrayList` | Suitable when copying on write is acceptable |

They are **not strictly equivalent** in ordering, capacity bounds, blocking behavior, memory, or performance. Choose based on the problem, rather than just swapping class names to "make it thread-safe".

If you want to use `ArrayDeque` as a work queue between threads, in many cases you should use a `BlockingQueue` with an explicit producer/consumer contract. Java 27 also has virtual threads, yet virtual threads **do not** turn an unsafe collection into a thread-safe one.

## 15. Scenarios that call for other structures

Not every problem is best solved by these two classes.

### Need priority by importance rather than arrival order

If the requirement is to retrieve the highest-priority task, `PriorityQueue` may fit better than `ArrayDeque`. A FIFO queue does not automatically order elements by priority. Calling `addFirst` for high-priority tasks on a deque only creates a manual priority rule that can starve regular tasks.

### Need fast existence checks

If the program constantly asks "is element X in the collection?", both `ArrayList.contains` and `ArrayDeque.contains` generally perform a linear scan. A `HashSet` or a key-based `Map` may fit better if access order and data requirements allow.

### Need key-based lookup

`Map<K,V>` is usually more sensible when looking up by ID rather than by position. `ArrayList.get(i)` retrieves by **index**, not "find an element with ID i" unless the data maps directly to array indices.

### Need concurrent operations and bounded capacity

If backpressure or producer waiting when full is required, use a suitable queue/deque type with blocking capability and controlled capacity instead of an `ArrayDeque` bounded only by application logic.

## 16. Common mistakes when choosing

1. **Using `ArrayList.remove(0)` for high-frequency FIFO:** forces shifting all remaining elements; with a deque, use `pollFirst()`.
2. **Using `ArrayList.add(0, value)` repeatedly as a stack:** linear head-insertion cost; with a deque, use `push`/`pop`.
3. **Assuming ArrayDeque supports indexed access:** `Deque` does not declare `get(int)`. If code needs indexing frequently, choose `List`.
4. **Assuming `ArrayDeque.contains` is `O(1)`:** searching by value is still `O(n)`.
5. **Using null as an element in `ArrayDeque`:** throws `NullPointerException`. If a special state is needed, create a meaningful domain value instead of putting `null` in the queue.
6. **Calling `removeFirst` when the deque may be empty:** throws `NoSuchElementException`. Use `pollFirst` if empty is a normal condition.
7. **Confusing `List.of` with a modifiable `ArrayList`:** lists created by `List.of` forbid adding/removing; create a copy `new ArrayList<>(...)` if modification is needed.
8. **Assuming `reversed()` copies data:** it is a reverse-ordered view, not automatically an independent copy.
9. **Ignoring thread safety:** neither collection synchronizes concurrent multithreaded updates.
10. **Using double-ended deque APIs inconsistently:** when implementing FIFO or LIFO, keep insertion/removal conventions clear so order is not accidentally inverted.

## 17. Quick decision chart

You can use this decision flow:

```mermaid
flowchart TD
    A["Need an ordered collection"] --> B{"Frequent indexed access?"}
    B -- "Yes" --> C["Prefer ArrayList"]
    B -- "No" --> D{"Operations mainly at head/tail?"}
    D -- "Yes" --> E{"Shared across multiple threads?"}
    D -- "No" --> F["Consider Set/Map/PriorityQueue or other structures"]
    E -- "No" --> G["Prefer ArrayDeque"]
    E -- "Yes" --> H["Choose an appropriate concurrent/Blocking Queue or Deque"]
```

This is a **starting point**, not an absolute performance rule. Depending on data size and operation ratios, the best solution may differ. For critical workloads, measure with representative benchmarks instead of guessing from small examples.

## 18. Testing key behaviors

Test these basic cases before using collections in business flows:

| Scenario | Expectation |
|---|---|
| `ArrayList.get(0)` when list is empty | `IndexOutOfBoundsException` |
| `ArrayList.getFirst()` when empty | `NoSuchElementException` |
| `ArrayList.add(null)` | Accepted |
| `ArrayDeque.addLast(null)` | `NullPointerException` |
| `ArrayDeque.pollFirst()` when empty | `null` |
| `ArrayDeque.removeFirst()` when empty | `NoSuchElementException` |
| FIFO: add A, B, C then take from head | A, B, C |
| LIFO: `push` A, B, C then `pop` | C, B, A |
| Maintain recent window with limit 3 | Only the last three elements remain |
| `List.reversed()` | Reversed order, a view rather than a snapshot |
| Insert at front of `ArrayList` | Logically correct result, but element-shifting cost must be considered |

When testing collections, separate two questions: **is the result correct?** and **does the structure fit the operation frequency?** Unit tests verify behavior; benchmarks and profiling measure performance. For JVM benchmarking, pay attention to warm-up, JIT optimizations, data setup overhead, GC, and realistic data distributions. Never draw general conclusions for an entire application from a single manual `System.nanoTime()` measurement.

## 19. Applied exercises

**Exercise 1 — Lesson list:** Create an `ArrayList<String>` storing five lesson names. Write a method returning the lesson at a user-entered index after bounds checking. Insert a lesson in the middle and explain the complexity.

**Exercise 2 — FIFO:** Use an `ArrayDeque<String>` holding five order IDs. Retrieve and print them in insertion order. Test when the deque is empty, using `pollFirst` instead of `removeFirst` if you do not want an exception thrown.

**Exercise 3 — Undo:** Write a simulation performing `push` three times, `pop` twice, and then `peek` once. Explain why the result follows LIFO and why `List.add(0, x)` should not be used at high frequency.

**Exercise 4 — Data window:** Given a list of events and an integer `limit > 0`, return a deque retaining at most the `limit` most recent events. Test with empty input and with `limit` equal to 1.

**Exercise 5 — API comparison:** Write one function that requires `get(i)` and one that only requires `offer`/`poll`. Choose appropriate `List`/`Queue` parameter interfaces and explain why concrete types are not used in signatures when unnecessary.

**Exercise 6 — Performance:** Create one workload with many head insertions/removals and another with many `get(i)` calls. State predictions from the complexity table, then design a representative benchmark; do not mix data creation and target operations in the same measurement.

## 20. Official references

- [Java SE 27 — `ArrayList<E>`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ArrayList.html): resizable-array list API, `RandomAccess`, capacity, and operation costs.
- [Java SE 27 — `ArrayDeque<E>`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ArrayDeque.html): array-backed deque, null prohibition, double-ended operation complexity, and internal search/removal cases.
- [Java SE 27 — `List<E>`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html): list contract, indexed operations, and head/tail methods since Java 21.
- [Java SE 27 — `Deque<E>`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Deque.html): table of head/tail method pairs, FIFO, LIFO, and empty handling.
- [Java SE 27 — `SequencedCollection<E>`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/SequencedCollection.html): encounter order and reverse-ordered view.
- [Java SE 27 — `Queue<E>`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Queue.html): queue contract, `offer`, `poll`, `peek`.
- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431): rationale for adding a unified API for ordered collections, finalized in Java 21.

**Conclusion:** If you need **fast indexed access** and **mostly append at the end**, `ArrayList` is usually the simple, effective choice. If you need to **insert/remove at the head or tail**, as FIFO or LIFO, `ArrayDeque` fits better. Also consider the `null` contract, empty cases, mutability, concurrency, and real data before deciding. Modern Java 27 APIs make collection operations more consistent, yet data structure selection must still be driven by the **access pattern**.
