# Choosing ArrayDeque for Single-Threaded Stacks and Queues

## 1. Start from processing order

Suppose a program holds three jobs A, B, and C in creation order:

- If A must be processed before B and then C, we need a **FIFO queue**: first in, first out.
- If action C must be undone before B and then A, we need a **LIFO stack**: last in, first out.

Both can use `ArrayDeque`. The deciding point is **the convention for which end adds and which end removes**, rather than switching to a different class for each algorithm.

`Deque` is a double-ended queue: it has a front (`First`) and a back (`Last`). `ArrayDeque` is a resizable-array implementation of `Deque`. When only one thread owns and uses the structure, it is a practical choice for pending job lists or action histories. This lesson uses APIs that still apply in modern Java; all demo programs compile on Java 17 or later. See the current contract of [ArrayDeque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html).

Learn in sequence: choose FIFO or LIFO → choose variable type → pair the right add/remove methods → decide how to handle emptiness → verify who can access the structure.

## 2. Choose variable types to express intent

These are illustrative declarations that belong inside a method with corresponding imports:

```java
Deque<String> undoHistory = new ArrayDeque<>();
Queue<String> pendingJobs = new ArrayDeque<>();
```

- Variable `undoHistory` has type `Deque` to use stack operations such as `push`, `pop`, `peek`.
- Variable `pendingJobs` has type `Queue` so call sites only see queue methods such as `offer`, `poll`, `peek`. This declaration helps prevent accidentally pushing a job onto the front with `push`.
- Both runtime objects are `ArrayDeque`. The interface type expresses usage; the implementation class provides storage.

Note: `Queue` in general is not always FIFO; for instance, a priority queue has a different ordering rule. In this lesson, FIFO comes from `ArrayDeque`'s contract when using queue methods. See [Queue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Queue.html).

Role-based naming such as `undoHistory`, `pendingJobs`, and `nodesToVisit` helps readers verify processing order right at the call site.

## 3. Two operation conventions to remember

The display convention below always writes **front on the left, back on the right**.

| Purpose | Add element | Retrieve and remove element | Peek without removing |
| --- | --- | --- | --- |
| LIFO Stack | `push(e)`, equivalent to `addFirst(e)` | `pop()`, equivalent to `removeFirst()` | `peek()`, equivalent to `peekFirst()` |
| FIFO Queue | `offer(e)`, equivalent to `offerLast(e)` | `poll()`, equivalent to `pollFirst()` | `peek()`, equivalent to `peekFirst()` |

Trace example:

```text
Stack:
push(A) -> [A]
push(B) -> [B, A]
push(C) -> [C, B, A]
pop()   -> C, leaving [B, A]

Queue:
offer(A) -> [A]
offer(B) -> [A, B]
offer(C) -> [A, B, C]
poll()   -> A, leaving [B, C]
```

Because `push` and `pop` both operate at the front, the most recently added element sits right where the next removal occurs. For FIFO, adding at the back and removing at the front keeps older jobs ahead of newer ones.

You could use `addLast` and `removeLast` to build a LIFO at the back, but keep one consistent convention within an algorithm. Do not add with `push` and remove with `pollLast` while still calling it a stack: that pair removes the oldest element. The method equivalences above are specified in [Deque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Deque.html).

## 4. Decide how to handle emptiness

Reading/removing elements has two method families:

| Intent | Returns `null` when empty | Throws `NoSuchElementException` when empty |
| --- | --- | --- |
| Peek at front | `peek()`, `peekFirst()` | `element()`, `getFirst()` |
| Retrieve and remove front | `poll()`, `pollFirst()` | `remove()`, `removeFirst()`, `pop()` |

This is the convention of [Deque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Deque.html).

Choose based on business semantics:

- Exhausting a queue is a normal case: use `poll()` and stop when receiving `null`.
- The algorithm asserts the stack must be non-empty: `pop()` exposes assumption violations immediately.
- Undoing when history is empty is normal: use `pollFirst()` and handle `null`, rather than catching exceptions for control flow.

In `ArrayDeque`, `null` cannot be added; doing so throws `NullPointerException`. Thus, `poll()` returning `null` reliably identifies emptiness. Watch out for unboxing:

```java
// Bug illustration when numbers is empty:
int next = numbers.poll(); // null unboxed to int -> NullPointerException

// How to check the result:
Integer value = numbers.poll();
if (value != null) {
    int next = value;
    // Use next here.
}
```

The snippet above is illustrative, not a standalone program; `numbers` must be an initialized `Queue<Integer>` or `Deque<Integer>`.

## 5. Runnable program: same data, two orders

Save under the exact filename `DequeChoiceDemo.java`:

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.NoSuchElementException;
import java.util.Queue;

public class DequeChoiceDemo {
    public static void main(String[] args) {
        Deque<String> undoHistory = new ArrayDeque<>();
        undoHistory.push("A");
        undoHistory.push("B");
        undoHistory.push("C");

        System.out.println("stack=" + undoHistory);
        System.out.println("stack.peek=" + undoHistory.peek());
        System.out.println("stack.size=" + undoHistory.size());

        while (!undoHistory.isEmpty()) {
            System.out.println("undo=" + undoHistory.pop());
        }

        Queue<String> pendingJobs = new ArrayDeque<>();
        pendingJobs.offer("A");
        pendingJobs.offer("B");
        pendingJobs.offer("C");

        System.out.println("queue=" + pendingJobs);
        System.out.println("queue.peek=" + pendingJobs.peek());
        System.out.println("queue.size=" + pendingJobs.size());

        String job;
        while ((job = pendingJobs.poll()) != null) {
            System.out.println("run=" + job);
        }

        System.out.println("empty.peek=" + pendingJobs.peek());
        System.out.println("empty.poll=" + pendingJobs.poll());

        try {
            undoHistory.pop();
        } catch (NoSuchElementException ex) {
            System.out.println("empty.pop=NoSuchElementException");
        }

        try {
            pendingJobs.offer(null);
        } catch (NullPointerException ex) {
            System.out.println("offer.null=NullPointerException");
        }

        Queue<Integer> growing = new ArrayDeque<>(2);
        for (int i = 1; i <= 4; i++) {
            growing.offer(i);
        }
        System.out.println("initial.two.size=" + growing.size());
    }
}
```

Compile and run in the file's directory with JDK 17 or later:

```shell
javac --release 17 DequeChoiceDemo.java
java DequeChoiceDemo
```

Exact stdout:

```text
stack=[C, B, A]
stack.peek=C
stack.size=3
undo=C
undo=B
undo=A
queue=[A, B, C]
queue.peek=A
queue.size=3
run=A
run=B
run=C
empty.peek=null
empty.poll=null
empty.pop=NoSuchElementException
offer.null=NullPointerException
initial.two.size=4
```

Points to cross-check yourself:

1. After `peek`, size remains 3: inspecting an element does not modify the structure.
2. C is undone before A, whereas A runs before C.
3. After the job-processing loop, both `peek` and `poll` return `null`.
4. The last two `catch` blocks for empty/null handling exist solely to observe the API contract, not as mandatory business-handling patterns.
5. The constructor argument `2` is a minimum initial capacity, not a two-element limit. Four elements are still added; this parameter cannot be used to cap job backlogs.

## 6. Why is ArrayDeque often suitable?

When an algorithm mostly adds/removes at either end, a resizable array fits that pattern without needing a separate linked node per element. Most `ArrayDeque` operations run in amortized constant time: a resize step may be costlier, yet the cost is spread over many insertions. Searching for an element by value such as `contains` or `remove(Object)` requires scanning and has linear cost. Therefore, do not turn the queue into a place for frequent arbitrary searches/removals and expect every operation to be as fast as `poll`. See [ArrayDeque characteristics](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html).

When picking a structure, ask what the algorithm must do frequently:

| Actual need | Selection direction |
| --- | --- |
| Keep steps to undo in reverse order, single-threaded | `Deque<E>` with `ArrayDeque<E>`, using `push/pop` |
| Keep pending jobs in arrival order, single-threaded | `Queue<E>` with `ArrayDeque<E>`, using `offer/poll` |
| Direct access to the i-th element by index | Consider `List`; the `Deque` interface has no `get(i)` |
| Retrieve jobs by priority | Consider a priority queue; change the ordering requirement before changing classes |
| Cap pending jobs and wait when full/empty | Consider a bounded `BlockingQueue` |

The table guides reasoning from access patterns, not a promise that one class is always fastest. For large datasets or specific latency requirements, measure your application's actual workload. Do not rely on array growth ratios, internal index positions, or a fixed capacity number from one JDK release when writing algorithms.

`offer` on `ArrayDeque` does not mean the structure refuses insertions once initial capacity is reached. The structure grows automatically; memory remains finite. If job creation outpaces processing over a long period, you need an application-level cap or throttling policy.

## 7. "In a single thread" is a data-ownership condition

A program can have many threads while each task still creates and uses its own `ArrayDeque`. What must be confirmed is that **there is no unsynchronized concurrent access to the same object**.

An easy-to-control arrangement is creating the deque inside a method and not passing it out to background tasks. Conversely, placing a deque in a `static` field or a field of an object shared by many requests can let multiple threads touch the same data. The `final` keyword on a variable only prevents reassigning the reference; it does not protect operations on the deque.

When sharing is truly required:

- `ConcurrentLinkedDeque` supports concurrent access at both ends; suitable when a shared deque is needed without waiting for elements to appear. Multi-operation sequences still do not automatically become an atomic transaction. See [ConcurrentLinkedDeque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentLinkedDeque.html).
- `BlockingQueue` supports waiting for data or space; choose a bounded implementation if the requirement is limiting pending jobs. This is the direction for producer/consumer models across threads. See [BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html).

Do not use "test runs haven't failed yet" as proof that a shared deque is safe. Access ownership and coordination mechanisms must be established explicitly.

## 8. Mistakes of picking the right class but using it wrongly

### Mixing FIFO and LIFO

In a job queue, replacing `offer` with `push` causes new jobs to cut to the front. The program may still run, yet business ordering has changed. Keeping the variable typed as `Queue` and using only `offer/poll` makes intent clearer.

### Looping to drain while dropping the next element

To process the entire queue, call `poll` once per iteration:

```java
// Illustration, pendingJobs is already initialized:
String job;
while ((job = pendingJobs.poll()) != null) {
    process(job);
}
```

Here `process` represents the application's handler function. Do not call `poll()` in the loop condition and call `poll()` again inside the loop body: each iteration would consume two elements while processing only one.

### Thinking peek completes the removal

If you keep reading with `peek()` in a loop without removing, the front element remains in place. The program can process the same job forever. Choose `poll()` when removing from the queue is intended.

### Misapplying empty-state reasoning in multi-threaded code

In a single-threaded example, `!isEmpty()` followed by `pop()` is straightforward because no other thread can remove the element in between. When switching to shared data, do not carry that assumption straight over to the new design: even when individual operations are safe, checking and then removing remain two distinct operations.

## 9. Self-practice

1. In the example, change the queue part to `Deque<String>` and replace the three `offer` calls with `push`, keeping `poll` unchanged. Predict the output before running.
2. Write a method to retrieve an undo step via `pollFirst()`, returning a custom message when history is empty without catching an exception.
3. With `new ArrayDeque<>(2)`, add 100 numbers and check `size()`. Explain why the result is not 2.
4. An application creates jobs on thread A and processes them on thread B, needing to wait when no jobs exist. Explain why a shared `ArrayDeque` does not satisfy that contract and which concurrency option fits the requirement.

Guided answers: Question 1 outputs C, B, A because both insertion and removal happen at the front; Question 2 must check for `null`; Question 3 gets 100 because the constructor sets no limit; Question 4 requires a concurrent access mechanism with blocking wait semantics, such as an appropriate `BlockingQueue` implementation.
