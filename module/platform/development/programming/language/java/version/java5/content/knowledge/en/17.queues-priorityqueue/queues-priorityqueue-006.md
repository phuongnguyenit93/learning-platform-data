# Natural Ordering vs. Custom Comparators

## 1. Which element does PriorityQueue retrieve first?

`Queue` is an interface describing a structure that receives and retrieves elements at the head of a queue. However, **not every `Queue` follows FIFO** (*first in, first out*). `PriorityQueue<E>` in Java selects **the smallest element according to the configured ordering relation** as the head element (*head*).

That ordering relation can be defined in two ways:

1. **Natural ordering** (*natural ordering*), defined by the element type itself via `Comparable<E>`.
2. **Custom ordering**, provided by a `Comparator<? super E>` object when constructing the queue.

`PriorityQueue` has existed since Java 5 and remains useful in modern Java, for example to process requests by priority, list jobs with the best scores, or select events with the earliest deadline. This lesson focuses on **how to design ordering**, without confusing it with a FIFO queue or a real-time scheduler.

Lesson goals:

- Clearly explain the relationship between `Comparable`, `Comparator`, and the head element of `PriorityQueue`.
- Create queues in ascending, descending, or multi-criteria order.
- Use `Comparator.comparingInt`, `reversed`, and `thenComparing` to build clear ordering, avoiding subtraction that causes integer overflow.
- Accurately predict the results of `peek()` and `poll()`, including when multiple elements share the same priority.
- Avoid errors related to comparator consistency, mutable priority keys, heap traversal, and multithreaded access.

## 2. Distinguishing a FIFO Queue and a PriorityQueue

Suppose we add the numbers `30`, `5`, and `20` in order:

| Structure | Retrieval rule | Resulting order |
| --- | --- | --- |
| `ArrayDeque<Integer>` used as queue | Insertion order (FIFO) | `30, 5, 20` |
| Default `PriorityQueue<Integer>` | Smallest number first | `5, 20, 30` |
| `PriorityQueue<Integer>` with `Comparator.reverseOrder()` | Largest number first | `30, 20, 5` |

Illustration:

```text
Đưa vào theo thứ tự:       30      5      20

ArrayDeque (FIFO):          30  ->  5  ->  20
PriorityQueue tự nhiên:     5   -> 20  ->  30
PriorityQueue đảo ngược:   30   -> 20  ->   5
```

`PriorityQueue` is implemented using a **priority heap** (*binary heap*). It maintains enough information to pick the head element by priority, **without sorting all elements into an ordered list for direct traversal**.

Key point to remember: `peek()` and `poll()` operate on the *head* according to the comparator. Conversely, iterators and `toArray()` **do not guarantee** returning elements in priority order.

## 3. Natural ordering with Comparable

A type has **natural ordering** when it can be compared through `Comparable`. For example, `Integer` compares by numeric value; `String` uses lexicographical order based on Unicode character values (not locale-specific natural language sorting rules).

### 3.1. Creating a default PriorityQueue

The following example is a standalone program, saved at `NaturalOrderDemo.java`:

```java
import java.util.PriorityQueue;

public class NaturalOrderDemo {
    public static void main(String[] args) {
        PriorityQueue<Integer> numbers = new PriorityQueue<>();

        numbers.offer(30);
        numbers.offer(5);
        numbers.offer(20);
        numbers.offer(5);

        System.out.println(numbers.peek()); // 5, chưa lấy khỏi queue

        while (!numbers.isEmpty()) {
            System.out.println(numbers.poll());
        }
    }
}
```

Output:

```text
5
5
5
20
30
```

The first `peek()` line prints `5`, then the `poll()` loop continues printing `5, 5, 20, 30` because `peek()` **does not remove** the element. The queue accepts duplicate elements; it does not automatically discard duplicates like a `Set`.

If you create `new PriorityQueue<>()` without passing a comparator, elements must **be mutually comparable** under natural ordering. Passing incompatible objects into the queue can trigger `ClassCastException` when the structure must perform a comparison.

### 3.2. A business type defining natural ordering

A custom class can implement `Comparable<Job>`:

```java
final class Job implements Comparable<Job> {
    private final String id;
    private final int priority;

    Job(String id, int priority) {
        this.id = id;
        this.priority = priority;
    }

    @Override
    public int compareTo(Job other) {
        // Số nhỏ hơn có ưu tiên xử lý cao hơn.
        int byPriority = Integer.compare(priority, other.priority);
        return byPriority != 0 ? byPriority : id.compareTo(other.id);
    }

    @Override
    public String toString() {
        return id + ":" + priority;
    }
}
```

Usage:

```java
PriorityQueue<Job> queue = new PriorityQueue<>();
queue.offer(new Job("B", 2));
queue.offer(new Job("A", 1));
queue.offer(new Job("C", 1));

while (!queue.isEmpty()) {
    System.out.println(queue.poll());
}
// A:1
// C:1
// B:2
```

Here natural ordering is designed as **ascending numeric priority, then ascending ID**. `compareTo` returns a negative number when this object comes before, 0 when equal under the comparison relation, and a positive number when it comes after.

Note: `compareTo` only specifies ordering. If this class is also used in collections with equality requirements, consider the relationship between `compareTo`, `equals`, and `hashCode`. Do not assume two objects comparing as 0 must also be equal according to `equals`.

## 4. Custom Comparator: no need to modify the data class

`Comparable` is suitable when a type has **a single clear, stable default order**. In practice, the same data type may be ranked by multiple criteria: job with highest severity, earliest deadline, or longest wait since receipt.

`Comparator<E>` decouples the comparison relation from the object type:

```java
Comparator<Integer> descending = Comparator.reverseOrder();
PriorityQueue<Integer> largestFirst = new PriorityQueue<>(descending);

largestFirst.offer(10);
largestFirst.offer(50);
largestFirst.offer(20);

System.out.println(largestFirst.poll()); // 50
System.out.println(largestFirst.poll()); // 20
System.out.println(largestFirst.poll()); // 10
```

`Comparator.reverseOrder()` reverses the natural ordering of `Integer`, so the head of the heap is the largest number in ordinary arithmetic order. A unified rule still holds: **the head is always the smallest element according to the configured comparator**.

### 4.1. Comparator for integers: avoid subtraction

A comparator written like the following is unsafe:

```java
// KHÔNG NÊN:
// (left, right) -> left - right
```

When `left` and `right` differ sufficiently in magnitude, `int` subtraction can **overflow**, flipping the sign of the result and violating the comparator contract.

Correct way to write it:

```java
Comparator<Integer> ascending = Integer::compare;
Comparator<Integer> descending = (a, b) -> Integer.compare(b, a);

PriorityQueue<Integer> minFirst = new PriorityQueue<>(ascending);
PriorityQueue<Integer> maxFirst = new PriorityQueue<>(descending);
```

Or use `Comparator.naturalOrder()` and `Comparator.reverseOrder()` when the element type has natural ordering.

## 5. Complete application example: incident prioritization

Suppose a system has incidents to process under the policy:

1. **Higher severity is processed earlier**.
2. If severity is equal, **smaller arrival sequence is processed first**.
3. If both severity and sequence are equal, use **ascending ID** as the next criterion to guarantee predictable results with test data.

This is an example of a multi-criteria `Comparator`. Create file `IncidentPriorityDemo.java`, using `record` (Java 16+) for immutable data and modern comparator APIs (these fluent methods have existed since Java 8). The `PriorityQueue` mechanism remains the foundation from Java 5.

```java
import java.util.Comparator;
import java.util.PriorityQueue;

public class IncidentPriorityDemo {
    record Incident(String id, int severity, long arrivalSequence) {
    }

    private static final Comparator<Incident> ORDER =
            Comparator.comparingInt(Incident::severity)
                      .reversed()
                      .thenComparingLong(Incident::arrivalSequence)
                      .thenComparing(Incident::id);

    public static void main(String[] args) {
        PriorityQueue<Incident> pending = new PriorityQueue<>(ORDER);

        pending.offer(new Incident("INC-A", 2, 1));
        pending.offer(new Incident("INC-B", 5, 3));
        pending.offer(new Incident("INC-C", 5, 2));
        pending.offer(new Incident("INC-D", 2, 4));

        System.out.println("Next: " + pending.peek().id()); // INC-C

        while (!pending.isEmpty()) {
            Incident current = pending.poll();
            System.out.println(
                    current.id() + " severity=" + current.severity());
        }
    }
}
```

Output:

```text
Next: INC-C
INC-C severity=5
INC-B severity=5
INC-A severity=2
INC-D severity=2
```

Layer-by-layer comparator explanation:

| Criterion | Syntax | Meaning |
| --- | --- | --- |
| Severity | `Comparator.comparingInt(Incident::severity).reversed()` | Reverses ascending order so **larger** severity comes first |
| Receipt order | `thenComparingLong(Incident::arrivalSequence)` | When severity is equal, **smaller** sequence comes first |
| ID | `thenComparing(Incident::id)` | When the first two criteria tie, ID follows natural order |

In the example, `INC-C` and `INC-B` both have severity 5, but `INC-C`'s sequence is 2 so it is retrieved before `INC-B` which has sequence 3.

If you need to run the example on Java 8–15, replace `record Incident(...)` with an immutable `final class Incident` having `final` fields, a constructor, and getter methods. `PriorityQueue` and comparator organization stay the same.

### 5.1. Where `reversed()` is called affects the result

This snippet **reverses only severity** before adding secondary criteria:

```java
Comparator<Incident> correct =
        Comparator.comparingInt(Incident::severity)
                  .reversed()
                  .thenComparingLong(Incident::arrivalSequence);
```

Whereas if reversed after combining two criteria:

```java
Comparator<Incident> different =
        Comparator.comparingInt(Incident::severity)
                  .thenComparingLong(Incident::arrivalSequence)
                  .reversed();
```

then **the entire ordering relation** is reversed: larger severity first **and** larger sequence first when severity ties. That is not a FIFO policy within the same priority level. When composing complex comparators, explicitly state the meaning of each criterion and test at least one tie case on the primary criterion.

## 6. Priority ties and ordering stability

If a comparator only compares severity:

```java
Comparator<Incident> onlySeverity =
        Comparator.comparingInt(Incident::severity).reversed();
```

then two incidents with the same severity compare as **0**. `PriorityQueue` **does not guarantee FIFO or stable ordering** among those tied elements. It may retrieve any element from the same-priority group first.

```text
So sánh theo severity:
INC-B (5) và INC-C (5) => compare(...) == 0
=> Không có cam kết B hay C được poll trước.

Thêm arrivalSequence:
INC-C (5, 2) < INC-B (5, 3) theo comparator đã cấu hình
=> INC-C được poll trước INC-B.
```

If business logic requires **FIFO within each priority level**, add a monotonic, immutable sequence at receipt time. Use `thenComparingLong` as a secondary criterion. Do not trust that `offer()` order automatically provides this.

If sequence can tie, the comparator needs another tie-breaking criterion for deterministic order, such as a unique ID. **A comparator providing deterministic ordering does not mean automatic generation of unique IDs or sequences**; ID generation, sequence assignment, and duplicate policy must be handled by the application.

A multithreaded system needs to issue sequences with a thread-safe mechanism, such as `AtomicLong.getAndIncrement()`, if policy requires consistent arrival order. Even so, `PriorityQueue` itself remains **not thread-safe** merely because sequences are issued safely.

## 7. Commonly used Queue methods

`PriorityQueue` implements `Queue<E>`, so it has the familiar operation groups:

| Task | Does not throw exception when empty/unsuccessful per interface | Exception-throwing variant |
| --- | --- | --- |
| Add element | `offer(value)` | `add(value)` |
| Inspect head, no removal | `peek()` returns `null` if empty | `element()` throws `NoSuchElementException` if empty |
| Retrieve and remove head | `poll()` returns `null` if empty | `remove()` no-arg throws `NoSuchElementException` if empty |

`PriorityQueue` **does not accept `null` elements**. Calling `offer(null)` or `add(null)` throws `NullPointerException`, even if the comparator can compare `null`.

Example processing until the queue is empty:

```java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.offer(10);
queue.offer(3);

Integer next;
while ((next = queue.poll()) != null) {
    System.out.println(next);
}
// 3
// 10
```

This loop is valid because `PriorityQueue` forbids `null` elements, so a `null` return value from `poll()` signals that the queue is empty.

### 7.1. Inspecting the comparator in use

```java
PriorityQueue<Integer> natural = new PriorityQueue<>();
System.out.println(natural.comparator() == null); // true

PriorityQueue<Integer> reversed =
        new PriorityQueue<>(Comparator.reverseOrder());
System.out.println(reversed.comparator() != null); // true
```

`comparator()` returns `null` if the queue uses natural ordering. `null` here **does not mean the queue lacks ordering**; it only means there is no explicit comparator object.

## 8. Iterating a PriorityQueue is not the same as retrieving in priority order

A common mistake is seeing that `PriorityQueue` has the smallest element at the head and assuming a `for-each` loop also prints all elements in sorted order:

```java
PriorityQueue<Integer> values = new PriorityQueue<>();
values.offer(40);
values.offer(10);
values.offer(30);
values.offer(20);

System.out.println(values.peek()); // 10

for (Integer value : values) {
    System.out.println(value); // KHÔNG có cam kết thứ tự 10, 20, 30, 40
}
```

The iterator, `toArray()`, and ordinary traversal reflect the internal heap structure rather than guaranteeing a sorted sequence. Do not rely on the order observed from a single run as an application contract.

**To process by priority:** call `poll()` repeatedly.

**To view a priority-sorted copy without draining the original queue:** create a copy queue and poll the copy:

```java
PriorityQueue<Integer> original = new PriorityQueue<>();
original.add(40);
original.add(10);
original.add(30);
original.add(20);

PriorityQueue<Integer> snapshot = new PriorityQueue<>(original);
while (!snapshot.isEmpty()) {
    System.out.println(snapshot.poll());
}
// 10
// 20
// 30
// 40

System.out.println(original.size()); // 4
```

This copy separates **the queue structure**, but element object references are still shared if not immutable. For objects with mutable ranking keys, creating a copy does not resolve the underlying risk.

In addition, `PriorityQueue` does not eliminate duplicates. Two distinct objects for which the comparator returns `0` can still coexist as two separate entries.

## 9. Comparator contract and subtle bugs

A valid comparator must establish a consistent comparison relation. In principle, when applying `compare(a,b)`:

- Negative result: `a` comes before `b`.
- Zero result: `a` and `b` have the same rank according to the comparator.
- Positive result: `a` comes after `b`.

The relation must obey rules such as sign antisymmetry, transitivity, and consistency when comparing against a third element. Otherwise, the heap structure may fail to satisfy the business ordering the author expects.

### 9.1. Avoid overflow, compare each criterion explicitly

Avoid:

```java
// Comparator<Integer> unsafe = (a, b) -> a - b;
```

Prefer:

```java
Comparator<Integer> safe = Integer::compare;
```

With multiple fields, prefer factory methods:

```java
Comparator<Incident> bySeverityThenArrival =
        Comparator.comparingInt(Incident::severity)
                  .reversed()
                  .thenComparingLong(Incident::arrivalSequence);
```

`comparingInt` and `thenComparingLong` also avoid unnecessary boxing when comparing primitive keys.

### 9.2. Do not mutate priority keys after offering

`PriorityQueue` does not automatically adjust the heap when a property read by the comparator **changes inside an already-added object**.

Unsafe design example:

```java
class MutableTask {
    int priority;
    MutableTask(int priority) {
        this.priority = priority;
    }
}

Comparator<MutableTask> byPriority =
        Comparator.comparingInt(task -> task.priority);
PriorityQueue<MutableTask> pending = new PriorityQueue<>(byPriority);

MutableTask task = new MutableTask(10);
pending.offer(task);
task.priority = -100; // Không có bước tự "reheapify" khi field thay đổi.
```

With multiple elements, the order of `peek()` or `poll()` after changing the property may no longer follow the expected policy. It is best to use **immutable priority keys**. If priority adjustment is mandatory, apply a controlled strategy, such as removing the old entry and re-inserting, or rebuilding the queue when many keys change.

Note that `remove(Object)` locates elements using `equals` and usually requires linear search, so very frequent priority updates may make `PriorityQueue` unsuitable.

### 9.3. Comparator and equals are two distinct contracts

`compare(a,b)==0` means two elements occupy **the same position in the ordering relation**, not necessarily `a.equals(b)`.

`PriorityQueue` **is not a `TreeSet`**: two tied elements can still be stored simultaneously. `contains(Object)` and `remove(Object)` use `equals` semantics to find elements, **not the comparator as an equality criterion**.

Therefore:

- Do not use `contains(x)` to ask "whether any element with the same priority already exists".
- Do not expect `offer` to deduplicate merely because the comparator returns 0.
- If tasks need identity, design an explicit ID and separate state management.

### 9.4. Handling nullable fields differs from null elements

A queue cannot contain **`null` elements**, yet an object inside the queue may have a **field** with value null. If the comparator compares that field, an explicit policy is required:

```java
record WorkItem(String owner, int priority) {}

Comparator<WorkItem> byOwner =
        Comparator.comparing(
                WorkItem::owner,
                Comparator.nullsLast(Comparator.naturalOrder()));

PriorityQueue<WorkItem> items = new PriorityQueue<>(byOwner);
items.offer(new WorkItem(null, 1));     // đối tượng không null
items.offer(new WorkItem("alice", 2));
```

`nullsLast` here applies to **the `owner` field value**, not allowing `items.offer(null)`. Distinguishing the two cases avoids confusion about `PriorityQueue`'s null policy.

## 10. Complexity and operational limitations

Under `PriorityQueue`'s implementation contract, common operations have complexities:

| Operation | Typical cost | Notes |
| --- | --- | --- |
| `offer(e)` / `add(e)` | `O(log n)` | Maintains heap invariant on insertion |
| `poll()` / `remove()` queue head | `O(log n)` | Retrieves highest-priority element |
| `peek()` / `element()` | `O(1)` | Inspects head only |
| `contains(x)` | `O(n)` | No search index by element key |
| `remove(x)` by object | `O(n)` | Finds element via equals before adjusting heap |

Several important limitations:

1. **Not thread-safe.** If multiple threads insert/remove concurrently, use external synchronization or choose an appropriate concurrent structure, such as `PriorityBlockingQueue` for certain producer/consumer models.
2. **No automatic fairness mechanism.** Low-priority jobs can wait indefinitely if higher-priority jobs keep arriving.
3. **Does not guarantee wall-clock execution time.** If exact deadline scheduling is needed, a waiting/wakeup mechanism and clock are also required; using `PriorityQueue` alone does not make a scheduler.
4. **Not a bounded-capacity queue by default.** `PriorityQueue` grows capacity as needed within system resource limits. If backpressure is desired, design an element count limit and admission policy.

`PriorityBlockingQueue` provides concurrency support yet has logically unbounded capacity by default; it does not automatically create fixed-capacity backpressure and does not guarantee FIFO for tied elements.

## 11. When to use Comparable, Comparator, or another structure?

| Requirement | Choice | Reason |
| --- | --- | --- |
| Data type has a standard order, e.g. `Integer` | `PriorityQueue<>` with natural ordering | Simple, no comparator needed |
| Business type has one consistent default order | Implement `Comparable<T>` | Comparison behavior attached to data type |
| Same type needs multiple priority policies | Pass `Comparator<T>` to constructor | Change policy without editing data class |
| High severity first and FIFO within same severity | `Comparator.comparingInt(...).reversed().thenComparingLong(...)` | Expresses primary and secondary order clearly |
| Only FIFO needed | `ArrayDeque` | Avoids unnecessary comparison/heap overhead |
| Priority ordering needed in multithreaded producer/consumer | Consider `PriorityBlockingQueue` and concurrency policies | `PriorityQueue` is not thread-safe |
| Need to update priority of many waiting entries | Consider an indexed/handle structure or appropriate rescheduling | `PriorityQueue` does not directly support efficient decrease-key |

Data structure choice should be based on **the semantics that must be guaranteed**, not just the word "queue". A priority queue may suit choosing the next job to run, yet be unsuitable when every request must be served in arrival order.

## 12. Self-check exercises

### Exercise 1: Predict poll order

```java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.offer(7);
queue.offer(1);
queue.offer(7);
queue.offer(3);

while (!queue.isEmpty()) {
    System.out.println(queue.poll());
}
```

**Answer:** `1, 3, 7, 7`. The queue uses natural ordering and keeps both elements with value 7.

### Exercise 2: Reversed comparator

```java
PriorityQueue<Integer> queue =
        new PriorityQueue<>(Comparator.reverseOrder());
queue.offer(2);
queue.offer(9);
queue.offer(4);
```

**Question:** What do `peek()` and three `poll()` calls return?

**Answer:** `peek()` returns `9` without removing; three `poll()` calls return `9`, `4`, `2` in turn.

### Exercise 3: Do ties preserve FIFO?

A comparator only uses `Comparator.comparingInt(Task::priority)`. Two tasks A and B have the same priority, offered in order A then B. Can we guarantee A will be `poll`ed first?

**Answer:** No. The comparator treats both tasks as tied and `PriorityQueue` does not guarantee FIFO order between them. Add an immutable arrival sequence to the comparator if that guarantee is required.

### Exercise 4: Why not use subtraction to compare?

```java
Comparator<Integer> unsafe = (a, b) -> a - b;
```

**Question:** Where is the flaw and what should replace it?

**Answer:** `int` subtraction can overflow, producing the wrong sign and violating the comparator contract. Replace with `Integer::compare` or `Integer.compare(a, b)`.

### Exercise 5: Multi-criteria ordering

For these incidents:

| ID | Severity | Arrival sequence |
| --- | ---: | ---: |
| A | 3 | 4 |
| B | 5 | 9 |
| C | 5 | 2 |
| D | 1 | 1 |

Write a comparator that processes higher severity first, and lower sequence first when severity ties.

**Reference answer:**

```java
Comparator<Incident> order =
        Comparator.comparingInt(Incident::severity)
                  .reversed()
                  .thenComparingLong(Incident::arrivalSequence);
```

The `poll()` order will be `C, B, A, D`. To make order deterministic when both severity and sequence match, add `thenComparing(Incident::id)` or another suitable unique ID.

### Exercise 6: Iterate or poll?

A developer writes:

```java
for (Incident incident : pending) {
    process(incident);
}
```

and believes the incidents were processed in comparator order. Is that belief accurate?

**Answer:** No. `PriorityQueue`'s iterator does not guarantee sorted order. To process by priority, call `poll()` repeatedly; if you do not want to modify the original queue, create a copy and `poll()` the copy. `process` here represents an application business-logic function.

## 13. Reference documentation

- [Java SE 25 API — PriorityQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/PriorityQueue.html): head, natural ordering, comparator, complexity, and iterator.
- [Java SE 25 API — Queue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Queue.html): `offer`, `peek`, `poll`, and exception-throwing variants.
- [Java SE 25 API — Comparable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Comparable.html): natural ordering contract.
- [Java SE 25 API — Comparator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html): `comparingInt`, `reversed`, `thenComparing`, and comparison contract.
- [Java SE 25 API — PriorityBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html): concurrent option and ordering limits for tied elements.
- [Java SE 25 API — ArrayDeque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html): suitable choice for unsynchronized FIFO queues.

**Key takeaway:** `PriorityQueue` is not FIFO by default. It retrieves **the smallest element under natural ordering or a comparator** on each `poll()`. Design comparison relations to uphold the contract, add a secondary criterion if stability across equal priorities is required, and do not confuse iterator order with heap retrieval order.
