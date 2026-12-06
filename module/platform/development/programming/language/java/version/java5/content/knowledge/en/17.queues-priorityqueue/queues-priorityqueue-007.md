# Iteration Order vs. Polling Order

## 1. Why do these two orders differ?

`Queue` and `PriorityQueue` are practical collection APIs from Java 5 and continue to be used in modern Java. `PriorityQueue` is meant for scenarios where **elements must be retrieved by priority**, such as urgent jobs, requests needing earlier processing, or algorithms that always need the smallest element under a comparison rule.

An easy point of confusion is: **a `PriorityQueue` does not iterate over elements in priority order just because it removes elements in priority order**.

Two operations must be separated:

- **Iteration (`iterator`, `for-each`, `toArray()`, `stream()`):** observes elements remaining in the queue without removing them. `PriorityQueue` **does not guarantee** iteration order is priority order.
- **Retrieving the head (`peek`, `poll`, no-arg `remove()`):** accesses the element currently at the head of the queue according to the priority rule. `peek()` does not remove; `poll()` and no-arg `remove()` remove the head element. Calling `poll()` repeatedly on a queue unmodified by other operations retrieves elements in priority order.

Lesson goals: understand why they differ, predict API behavior, produce a sorted view without losing data, handle equal priorities, and avoid wrong assumptions in applications.

## 2. Heap structure and the head element

`PriorityQueue` is implemented using a **priority heap**. Under natural ordering, the head element (`head`) is the **smallest element** according to `Comparable`. If a `Comparator` is passed, the head element is the **smallest element according to that comparator**.

Example:

```java
import java.util.PriorityQueue;

public class MinPriorityDemo {
    public static void main(String[] args) {
        PriorityQueue<Integer> queue = new PriorityQueue<>();
        queue.offer(8);
        queue.offer(2);
        queue.offer(6);
        queue.offer(1);
        queue.offer(4);

        System.out.println(queue.peek()); // 1
        System.out.println(queue.size()); // 5: peek() không lấy ra

        while (!queue.isEmpty()) {
            System.out.print(queue.poll() + " ");
        }
        // 1 2 4 6 8
    }
}
```

A heap only needs to maintain the invariant required for **the highest-priority element to sit at the root**. It does not need to sort all nodes in ascending order like a sorted list.

Illustrative example of **one valid heap layout** for the numbers `1, 2, 4, 6, 8`:

```text
          1
        /   \
       2     4
      / \
     8   6

Gốc là 1, mỗi nút cha không lớn hơn các con.
Nhưng khi đi qua các vị trí lưu trữ, các số không nhất thiết tăng dần.
```

The diagram only illustrates the heap property; **it is not a promise about the internal structure or iterator output of a specific JDK version**. The exact heap layout can change as elements are added, removed, and by implementation details.

When `poll()` is called, the heap removes the root and reorganizes the remainder so the new root continues to be the highest-priority element. That is why **the sequence of `poll()` results is ordered** even though elements remaining in memory are not fully sorted.

## 3. Iterating with `for-each` has no sorted guarantee

`for-each` on `PriorityQueue` uses the iterator:

```java
import java.util.PriorityQueue;

public class IteratorOrderDemo {
    public static void main(String[] args) {
        PriorityQueue<Integer> queue = new PriorityQueue<>();
        queue.offer(5);
        queue.offer(1);
        queue.offer(4);
        queue.offer(2);
        queue.offer(3);

        System.out.println("Duyệt:");
        for (Integer number : queue) {
            System.out.print(number + " ");
        }
        // Mỗi số 1, 2, 3, 4, 5 xuất hiện một lần.
        // Thứ tự in ra KHÔNG được API bảo đảm.

        System.out.println("\nLấy ra:");
        while (!queue.isEmpty()) {
            System.out.print(queue.poll() + " ");
        }
        // 1 2 3 4 5
    }
}
```

The example does not hardcode an output sequence for the `for` loop, because doing so might mislead learners into trusting the iteration order of a specific JDK. What `PriorityQueue` guarantees is **head retrieval order**, not iterator order.

| Access method | Removes elements? | Priority order guaranteed? |
| --- | --- | --- |
| `queue.iterator()` | No, if only iterating. | **No**. |
| `for (E item : queue)` | No. | **No**. |
| `queue.toArray()` | No. | **No**; element order is not specified as sorted. |
| `queue.toString()` | No. | **No**; printed output cannot be used to infer `poll()` order. |
| `queue.stream()` | No if only reading. | **No**, unless sorting is explicitly applied. |
| `queue.peek()` | No. | Yes: returns head element by comparator/natural ordering. |
| `queue.poll()` | **Yes**, if non-empty. | Yes: returns and removes head element. |
| `queue.remove()` (no-arg) | **Yes**. | Yes: retrieves and removes head element; throws on empty. |

**Watch the naming:** `queue.remove()` (no-arg) retrieves the **head** element; `queue.remove(object)` searches for and removes **one element equal to the given object**, not a priority head retrieval.

### Empty queue cases

```java
PriorityQueue<Integer> queue = new PriorityQueue<>();

System.out.println(queue.peek()); // null
System.out.println(queue.poll()); // null
// queue.element(); // NoSuchElementException
// queue.remove();  // NoSuchElementException
```

`PriorityQueue` **does not accept `null` elements**, so `null` returned from `peek()`/`poll()` can be used to detect an empty queue. For a queue containing reference-type values that may duplicate or share equal priority, there is no guarantee of order among elements deemed equivalent by the comparator.

## 4. Natural ordering and `Comparator` determine the retrieved element

If elements implement `Comparable`, a constructor without a comparator uses **natural ordering**. When wanting to prioritize larger numbers, pass a reversed comparator:

```java
import java.util.Comparator;
import java.util.PriorityQueue;

PriorityQueue<Integer> highestFirst =
        new PriorityQueue<>(Comparator.reverseOrder());

highestFirst.offer(10);
highestFirst.offer(30);
highestFirst.offer(20);

System.out.println(highestFirst.peek()); // 30

while (!highestFirst.isEmpty()) {
    System.out.print(highestFirst.poll() + " ");
}
// 30 20 10
```

In the snippet above, `reverseOrder()` defines the order so larger numbers come first. The statement "`PriorityQueue` is a min-heap" must be understood as **the heap always retrieves the smallest element *according to the active comparator***; a comparator can invert numeric order, causing larger numeric values to be retrieved first.

For elements not implementing `Comparable`, pass an appropriate `Comparator` when creating the `PriorityQueue`. If elements are incomparable, insertion operations may cause `ClassCastException`. The comparator should produce **a consistent ordering that remains stable while elements stay in the queue**.

## 5. When is a sorted list needed for display?

When needing to export reports, display job order, or verify priorities without **draining all elements from the original queue**, there are two common approaches.

### Approach A: Copy the queue then call `poll()` on the copy

```java
import java.util.PriorityQueue;

PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.offer(7);
queue.offer(2);
queue.offer(5);
queue.offer(1);

PriorityQueue<Integer> copy = new PriorityQueue<>(queue);

while (!copy.isEmpty()) {
    System.out.print(copy.poll() + " ");
}
// 1 2 5 7

System.out.println("\nQueue gốc vẫn có: " + queue.size()); // 4
```

The copy constructor from `PriorityQueue` preserves the source queue's comparator rule, making this a convenient way to get priority order while keeping **the elements in the original queue**.

However, this is a **copy of the collection structure**, not an automatic deep clone of element objects. If an element is a mutable object and is modified elsewhere, both queues can observe that object's change.

### Approach B: Copy into a `List` then sort using the same comparator

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

PriorityQueue<Integer> queue = new PriorityQueue<>(
        Comparator.reverseOrder());
queue.offer(3);
queue.offer(8);
queue.offer(5);

List<Integer> sorted = new ArrayList<>(queue);
sorted.sort(queue.comparator()); // Cùng quy tắc như queue

System.out.println(sorted);      // [8, 5, 3]
System.out.println(queue.size()); // 3, không thay đổi
```

If the queue uses **natural ordering**, `queue.comparator()` returns `null`. In that case, you can call `sorted.sort(null)` (meaning sort by natural order) or `sorted.sort(Comparator.naturalOrder())` when the element type satisfies `Comparable`.

When the queue uses a custom comparator, you must **sort the view using the same rule**. If you take a max-heap-style queue and call `Collections.sort(list)` using natural order, the result may be **opposite** to `poll()` order.

### Approach C: Use a Stream to obtain a sorted result

```java
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;
import java.util.stream.Collectors;

PriorityQueue<Integer> queue =
        new PriorityQueue<>(Comparator.reverseOrder());
queue.offer(3);
queue.offer(8);
queue.offer(5);

List<Integer> sorted = queue.stream()
        .sorted(queue.comparator())
        .collect(Collectors.toList());

System.out.println(sorted); // [8, 5, 3]
```

`stream()` itself **does not guarantee priority order**. Only when calling `sorted(...)` with the appropriate comparator is the result sequence ordered by that rule. Like Approach B, this operates on a source being read; if another thread modifies the queue during processing, appropriate synchronization coordination is required.

| Way to obtain result | Advantage | What to remember |
| --- | --- | --- |
| Call `poll()` on original queue | Simple, always retrieves current highest-priority element. | Modifies the original queue. |
| `new PriorityQueue<>(queue)` then `poll()` | Preserves original queue, uses exact comparator. | Shallow copy; snapshot must be created without concurrent modification. |
| `new ArrayList<>(queue)` then `sort(...)` | Convenient for display or passing a sorted list. | Must use a comparator compatible with the queue. |
| `queue.stream().sorted(...)` | Combines filtering, mapping, and sorting. | `stream()` alone is insufficient; avoid mutating queue while reading. |

## 6. When multiple elements have the same priority

According to the `PriorityQueue` contract, if multiple elements tie under the comparator or `compareTo`, **there is no guarantee which element in that group will reach the head first**. `PriorityQueue` is **not a stable structure** with respect to insertion order.

Example:

```java
import java.util.Comparator;
import java.util.PriorityQueue;

final class Job {
    final String id;
    final int priority;

    Job(String id, int priority) {
        this.id = id;
        this.priority = priority;
    }
}

// Đặt các câu lệnh sau trong một phương thức:
PriorityQueue<Job> jobs =
        new PriorityQueue<>(Comparator.comparingInt(job -> job.priority));

jobs.offer(new Job("A", 1));
jobs.offer(new Job("B", 1));
jobs.offer(new Job("C", 2));

// A và B đều được ưu tiên hơn C.
// Nhưng không được dựa vào giả định A chắc chắn được poll trước B.
```

If business logic needs **lowest priority number first, and tied tasks in submission order**, add an immutable **secondary key**, such as an increasing sequence number.

```java
import java.util.Comparator;
import java.util.PriorityQueue;

public class StablePriorityDemo {
    static final class Job {
        final String id;
        final int priority;
        final long sequence;

        Job(String id, int priority, long sequence) {
            this.id = id;
            this.priority = priority;
            this.sequence = sequence;
        }
    }

    public static void main(String[] args) {
        Comparator<Job> byPriorityThenSequence =
                Comparator.comparingInt((Job job) -> job.priority)
                        .thenComparingLong(job -> job.sequence);

        PriorityQueue<Job> queue =
                new PriorityQueue<>(byPriorityThenSequence);

        queue.offer(new Job("A", 1, 0));
        queue.offer(new Job("B", 1, 1));
        queue.offer(new Job("C", 0, 2));

        while (!queue.isEmpty()) {
            System.out.println(queue.poll().id);
        }
        // C
        // A
        // B
    }
}
```

Because `sequence` distinguishes tied jobs, the comparator produces deterministic order: `C` has the highest priority number `0` under the "smaller number first" rule; then `A` followed by `B` according to sequence number.

**Condition:** `sequence` must be allocated in the order you wish to maintain. If multiple threads push jobs into the queue, sequence generation and job insertion must be designed consistently. `PriorityQueue` itself is not thread-safe. `Comparator.comparingInt` and `thenComparingLong` were added after Java 5, yet they are standard, practical syntax in modern Java.

## 7. Common mistakes when working with ordering

### 7.1. Using `for-each` to execute jobs by priority

```java
// Sai về giả định thứ tự:
for (Job job : jobs) {
    process(job); // Không bảo đảm chạy theo độ ưu tiên.
}

// Đúng khi cần lấy lần lượt và xóa khỏi queue:
while (!jobs.isEmpty()) {
    process(jobs.poll());
}
```

`process(job)` here is an illustrative business function. For a queue that can be modified elsewhere, checking `isEmpty()` then `poll()` does not form an atomic synchronized operation; see section 8 when multiple threads are involved.

If you do not want to drain the queue, use the copy approach in section 5. Do not mutate an element in the heap between calls if that modification changes the sorting rule.

### 7.2. Relying on `toString()` to claim `PriorityQueue` is sorted

```java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.offer(4);
queue.offer(1);
queue.offer(3);

System.out.println(queue); // Chỉ in tập phần tử, không cam kết đã sort.
System.out.println(queue.peek()); // 1
```

In tests, do not compare `queue.toString()` against the string `"[1, 3, 4]"`. To verify ordering correctness, create the queue from test data, call `poll()`, and compare the **retrieved sequence** with the expected priority sequence.

### 7.3. Mutating a property used for comparison after adding to the queue

```java
// Ví dụ không an toàn về mặt bất biến heap:
// Job có trường priority có thể sửa.
// queue.offer(job);
// job.priority = 0; // Heap không tự tổ chức lại vị trí của job.
```

`PriorityQueue` does not automatically know that an element's priority property changed elsewhere. If priority data can change, use immutable elements or **remove the element and re-insert it** after updating, with appropriate synchronization. Note that `remove(Object)` is not an `O(log n)` operation in the general case; finding the element can take `O(n)`.

### 7.4. Assuming every `Queue` is FIFO

`Queue` is an **interface**, and implementations have different retrieval orders:

| Structure | Retrieval rule | Notes |
| --- | --- | --- |
| `ArrayDeque` using default `offer`/`poll` at both ends | FIFO by tail insertion and head removal. | Suitable for ordinary queues needing no priority. |
| `PriorityQueue` | By `Comparable` or `Comparator`. | No FIFO guarantee; iterator is not sorted. |
| `PriorityBlockingQueue` | By priority, supports concurrent access. | Iterator also has no sorted guarantee; tied elements have no default FIFO order. |

If the requirement is "first come, first served", use an appropriate FIFO queue. If the requirement is "high-priority work first", `PriorityQueue` fits single-threaded or properly synchronized environments. If parallel processing is required, choose a corresponding concurrent structure and consumption mechanism.

### 7.5. Thinking `PriorityQueue` automatically executes jobs on schedule

`PriorityQueue` only organizes **element retrieval order**; it does not run `Runnable`s on its own and does not wait until a specific point in time. If tasks must run on a time schedule, evaluate `ScheduledExecutorService` or `DelayQueue` according to specific timing semantics, rather than simply putting timestamps into `PriorityQueue` expecting them to execute automatically.

## 8. Ordering, iterators, and concurrent access

`PriorityQueue` **is not designed for concurrent access and modification without synchronization**. Its iterator and spliterator are **fail-fast on a best-effort basis**: if the queue is structurally modified other than through the iterator itself while iterating, they may throw `ConcurrentModificationException`; this exception must not be relied on as a thread-safety guarantee mechanism.

```java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.offer(2);
queue.offer(1);

for (Integer value : queue) {
    // Không sửa trực tiếp queue bằng offer/poll từ nơi khác
    // khi đang dựa vào vòng duyệt này.
    System.out.println(value);
}
```

Several notes when producers/consumers exist:

- In single-threaded code, looping `poll()` is the right pattern when jobs must be processed by priority and removed from the queue.
- If multiple threads insert/remove concurrently, use a suitable concurrent structure like `PriorityBlockingQueue`, or protect all operations on `PriorityQueue` with the same synchronization mechanism.
- With `PriorityBlockingQueue`, `take()` can wait when the queue is empty and retrieve the highest-priority element available at retrieval time; **its iterator is still not guaranteed to be sorted**.
- Sorted views or copies must also be created while data is stable or under proper synchronization; merely calling `new PriorityQueue<>(queue)` does not automatically make the source `PriorityQueue` thread-safe.

When jobs with varying priorities are continuously added, low-priority elements may wait a long time. If requirements call for fairness, deadlines, or wait-time bounds, design an additional processing policy rather than treating heap priority as a complete solution.

## 9. Complexity and choosing appropriately

For `PriorityQueue` implemented on a heap:

| Operation | Typical complexity | Role |
| --- | --- | --- |
| `peek()`, `element()` | `O(1)` | Inspects the head element by priority. |
| `offer()`, `add()` | `O(log n)` | Inserts one element, maintaining heap invariant. |
| `poll()`, no-arg `remove()` | `O(log n)` | Retrieves head element, reorganizes heap. |
| `contains(Object)`, `remove(Object)` | `O(n)` | Searches for or removes a specific element. |
| Full traversal by iterator | `O(n)` for one pass | Visits elements, **not guaranteed sorted**. |
| Copy and drain via `poll()` | `O(n log n)` for retrieval step | Produces a priority-ordered sequence while preserving original queue. |
| Copy to list then `sort` | `O(n log n)` for sort step | Produces a display list following the comparator rule. |

Do not iterate a `PriorityQueue` and try to rely on the `i`-th element position as the `i`-th priority rank. If accessing elements at arbitrary ranks repeatedly is needed, consider another data structure or storage strategy; `PriorityQueue` is optimized for **head-element access**.

## 10. Self-check

**Question 1.** Given a `PriorityQueue<Integer>` with natural ordering containing `5, 1, 3`, will a `for-each` loop always print `1 3 5`?

**Answer:** No. The iterator makes no sorting guarantee. However, three consecutive `poll()` calls, with no other modifications, yield `1, 3, 5`.

**Question 2.** When `System.out.println(queue)` prints numbers not in ascending order, is the `PriorityQueue` broken?

**Answer:** No. The heap structure only guarantees the highest-priority element at the head; `toString()` is not an API that returns a sorted list.

**Question 3.** To display all jobs by priority without modifying the original queue, what should you do?

**Answer:** Copy with `new PriorityQueue<>(original)` and retrieve one by one with `poll()` on the copy, or copy to a `List` and sort using the same `Comparator`.

**Question 4.** Two jobs `A` and `B` both have `priority = 1`, with `A` added first. Is `poll()` guaranteed to return `A` first?

**Answer:** No. If the comparator considers them equal, `PriorityQueue` does not guarantee insertion order. Use a secondary key `sequence` if stability is needed.

**Question 5.** A queue using `Comparator.reverseOrder()` holds numbers `3, 8, 5`. What values does the `poll()` sequence produce?

**Answer:** `8, 5, 3`; that is the priority order chosen by the comparator.

**Question 6.** Why can changing the `priority` property of an object already inside the queue produce wrong results?

**Answer:** The heap does not self-reorganize when a field inside an element is modified. Use immutable priority data or update by removing and re-adding with proper synchronization.

**Question 7.** Does `PriorityBlockingQueue` guarantee a sorted iterator?

**Answer:** No. This structure handles concurrent access and priority retrieval; iterator traversal order remains unguaranteed.

## Key takeaways

`PriorityQueue` holds a **heap**, not a fully sorted list. `peek()` shows the current highest-priority element; each `poll()` retrieves and removes it, so the `poll()` sequence reflects priority order when the queue is not modified outside those retrievals. Conversely, **`iterator`, `for-each`, `toArray`, `toString`, and `stream` do not guarantee priority order**. To display in order, copy then `poll()` or sort a list with the same comparator. To handle tied elements in FIFO order, use a secondary key like `sequence`. And when multiple threads are present, choose the right synchronization mechanism instead of using an unprotected `PriorityQueue` directly.

### References

- [Java SE API — `PriorityQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/PriorityQueue.html): head definition, iterator order, complexity, `null` behavior, and synchronization.
- [Java SE API — `Queue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Queue.html): distinguishing `add/offer`, `remove/poll`, `element/peek`.
- [Java SE API — `PriorityBlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html): concurrent access and iterator order.
- [Java SE API — `Comparator`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html): comparison rules, `comparingInt`, and `thenComparingLong`.
