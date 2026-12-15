# Collections.asLifoQueue and LIFO Queue Views in Java

## 1. The Problem to Solve

Normally, a program uses the `Queue<E>` interface to insert elements and retrieve them via `offer`/`poll`. With a FIFO (first in, first out) queue, elements inserted earlier are processed first. Yet there are cases where you still want to pass a `Queue<E>` object to an existing API, while requiring the **most recently inserted element to be processed first**: LIFO (last in, first out), similar to a stack.

`Collections.asLifoQueue(deque)` solves this exact interface-compatibility problem. It returns a **`Queue<E>` view** backed by a `Deque<E>`: operations inserting elements through the view operate at the **front (head) of the deque**, and operations removing elements also take from the **front of the deque**.

This API has existed since Java 6 and **remains supported in modern Java**. It is most useful when a method or design accepts `Queue<E>`, while business logic requires LIFO. If you control both storage and usage sites yourself, calling `Deque.push`/`pop` directly is usually more concise.

### Distinguishing Three Concepts

- **`Queue<E>`**: contract for inserting, inspecting the head, and removing; exact element prioritization depends on the implementation.
- **`Deque<E>`**: double-ended structure allowing additions/removals at head or tail; when used as a stack, `push` and `pop` operate at the head.
- **LIFO view**: a way of using the **same deque** through the `Queue<E>` interface; it does not copy or create an independent data queue.

## 2. How to Create the View and How It Works

API signature:

~~~java
public static <T> Queue<T> asLifoQueue(Deque<T> deque)
~~~

Initialization example:

~~~java
Deque<String> backing = new ArrayDeque<>();
Queue<String> lifo = Collections.asLifoQueue(backing);
~~~

Here, the `lifo` variable has type `Queue<String>`, while `backing` actually holds the elements. Each call to `lifo.offer("x")` adds the element at the **front** of `backing`, so `lifo.poll()` retrieves the element most recently added through the view first.

| Operation on the `Queue` view | Corresponding effect on `Deque` | When empty |
| --- | --- | --- |
| `add(e)` | Inserts `e` at front, equivalent to `push(e)`/`addFirst(e)` | N/A |
| `offer(e)` | Attempts to insert `e` at front, equivalent to `offerFirst(e)` | N/A |
| `remove()` | Retrieves and removes the first element, equivalent to `pop()`/`removeFirst()` | Throws `NoSuchElementException` |
| `poll()` | Retrieves and removes the first element, equivalent to `pollFirst()` | Returns `null` |
| `element()` | Inspects the first element, equivalent to `getFirst()` | Throws `NoSuchElementException` |
| `peek()` | Inspects the first element, equivalent to `peekFirst()` | Returns `null` |

With capacity-restricted deques, `offer(e)` can return `false` if insertion fails; `add(e)` can throw an exception when insertion fails. Standard `ArrayDeque` grows dynamically so this situation is rarely encountered.

**Key point:** `asLifoQueue` changes the semantics of certain **insertion/retrieval operations**, but **does not reverse iteration order**. `iterator()`, `toArray()`, and string display still walk from head to tail of the deque. If you only want to view elements in reverse direction, use `Deque`'s `descendingIterator()` or `Deque.reversed()` in Java 21+; that is a different need from adapting the `Queue` API to LIFO.

## 3. Complete Example: Changes on Both Sides Are Visible

Create the file **`LifoViewDemo.java`**:

~~~java
import java.util.ArrayDeque;
import java.util.Collections;
import java.util.Deque;
import java.util.Queue;

public class LifoViewDemo {
    public static void main(String[] args) {
        Deque<String> history = new ArrayDeque<>();
        Queue<String> lifo = Collections.asLifoQueue(history);

        lifo.offer("A");
        lifo.offer("B");
        lifo.add("C");

        System.out.println("backing = " + history);
        System.out.println("peek = " + lifo.peek());
        System.out.println("poll = " + lifo.poll());

        history.addFirst("D");
        System.out.println("view = " + lifo);
        System.out.println("remove = " + lifo.remove());
        System.out.println("remaining = " + history);
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac LifoViewDemo.java
java LifoViewDemo
~~~

Standard output:

~~~text
backing = [C, B, A]
peek = C
poll = C
view = [D, B, A]
remove = D
remaining = [B, A]
~~~

Step-by-step explanation:

1. `offer("A")`, `offer("B")`, `add("C")` all push onto the front of the deque, so head-to-tail order is `[C, B, A]`.
2. `peek()` only reads `C`; `poll()` retrieves and removes `C`. The head of the deque is now `B`.
3. Calling `history.addFirst("D")` directly still makes `D` visible to `lifo`, because both reference the same data.
4. `lifo.remove()` retrieves `D`; `[B, A]` remains.

This is a **live view** (backed view), not a snapshot. If either side adds, removes, or calls `clear()`, the other side sees the change. Each call to `Collections.asLifoQueue` creates a new view object, without duplicating the deque's data.

## 4. When Passed to an API Accepting Only Queue: FIFO vs. LIFO

Imagine a work-consuming method that knows only the `Queue<String>` type. The following program feeds the same sequence of tasks into two queues and processes them with the **exact same method**.

Create the file **`QueueProcessingDemo.java`**:

~~~java
import java.util.ArrayDeque;
import java.util.Collections;
import java.util.Deque;
import java.util.List;
import java.util.Queue;
import java.util.StringJoiner;

public class QueueProcessingDemo {
    private static String consumeAll(Queue<String> work) {
        StringJoiner result = new StringJoiner(" -> ");
        while (!work.isEmpty()) {
            result.add(work.remove());
        }
        return result.toString();
    }

    public static void main(String[] args) {
        Queue<String> fifo = new ArrayDeque<>();

        Deque<String> storage = new ArrayDeque<>();
        Queue<String> lifo = Collections.asLifoQueue(storage);

        for (String step : List.of("fetch", "validate", "save")) {
            fifo.offer(step);
            lifo.offer(step);
        }

        System.out.println("FIFO: " + consumeAll(fifo));
        System.out.println("LIFO: " + consumeAll(lifo));
    }
}
~~~

Run:

~~~bash
javac QueueProcessingDemo.java
java QueueProcessingDemo
~~~

Output:

~~~text
FIFO: fetch -> validate -> save
LIFO: save -> validate -> fetch
~~~

`consumeAll` requires no code changes or casting. The difference comes from **how `Queue` operations are implemented**: `ArrayDeque` used directly as a `Queue` has `offer` append at the tail; the LIFO view has `offer` insert at the head. Both call `remove` at the head.

**In real-world application:** choose LIFO only when the business logic genuinely allows prioritizing newer items (for instance, depth-first work traversal or undoing reversible tasks in reverse order). For steps with strict before–after dependencies, arbitrarily flipping to LIFO will break business logic.

## 5. Cases Easy to Misunderstand

### 5.1. `addAll` Pushes Each Element to the Front

Per the API contract, `addAll` on the LIFO view is implemented by calling `addFirst` sequentially for the source collection's elements. Consequently, the newly added elements appear in reverse of the input's iteration order.

Consider the following snippet **placed inside a Java method** (`java.util.*` imported):

~~~java
Deque<Integer> backing = new ArrayDeque<>(List.of(10, 20, 30));
Queue<Integer> lifo = Collections.asLifoQueue(backing);

lifo.addAll(List.of(40, 50));
System.out.println(backing); // [50, 40, 10, 20, 30]
System.out.println(lifo.peek()); // 50
~~~

Do not confuse `lifo.addAll(items)` with `backing.addAll(items)`: the latter on `ArrayDeque` appends at the **tail**, not the head.

### 5.2. LIFO Does Not Mean “Reversed Iterator”

After the deque holds `[50, 40, 10, 20, 30]`, iterating `lifo` with `for (var e : lifo)` starts with `50`, then `40`, `10`, `20`, `30`. The view returns elements in the order **currently in the deque**, without reversing direction again. The `reversed()` method (Java 21+) is designed for a **reverse-ordered view**, whereas `asLifoQueue` is for **LIFO via the Queue contract**.

### 5.3. `remove()` Differs from `remove(Object)`

- `lifo.remove()` with no arguments: retrieves and removes the **head element**, throwing an exception if empty.
- `lifo.remove("B")`: searches for and removes an element equal to `"B"` per collection rules; it does not mean “pop the newest matching element.” In a deque with duplicate values, value-based removal typically searches for the first occurrence starting from the head of the deque.

Similarly, `poll()` is used when empty can be signaled by returning `null`; `remove()`/`element()` suit cases where being empty violates program invariants and should be caught via an exception.

### 5.4. `Deque` and the View Can Receive Insertions at Opposite Ends

If you write `lifo.offer("X")`, the element goes to the **head**. If you write `backing.offer("Y")` directly on `ArrayDeque`, the element goes to the **tail**. The same backing deque can receive calls from both sides; this is valid, but code readers need to know which insertion path is in use. Avoid mixing both insertion patterns when the entire algorithm assumes every new item sits at the top of the stack.

### 5.5. The View Adds No Extra Guarantees

- **No copying:** the view reflects all mutations from the backing deque, including `clear` and removal operations.
- **No automatic synchronization:** with an `ArrayDeque` backing, operations from multiple threads must be coordinated properly. If concurrent access is needed, pick a backing deque with an appropriate concurrent contract and review the algorithm's consistency requirements.
- **Does not allow `null` just because it is a `Queue`:** `ArrayDeque` forbids `null` elements, and `peek`/`poll` use `null` to signal emptiness. Element acceptance rules depend on the wrapped deque.
- **Does not change the return type:** the view is `Queue<E>`; do not cast it to `Deque<E>` to call `push` or `addFirst`. When double-ended methods are needed, retain the original `Deque<E>` reference.
- **Does not enforce priority orders other than LIFO:** if ranking by priority or timestamp is needed, pick a structure/approach matching the required contract.

### 5.6. Performance Depends on the Backing Deque

With `ArrayDeque`, adding/removing/peeking at the head typically has amortized **O(1)** time complexity; creating the view does not copy all elements. Iterating, searching, or removing by value can take **O(n)**. Do not extrapolate these numbers to arbitrary `Deque` implementations: actual characteristics depend on the backing implementation.

## 6. Choosing the Right API in Modern Java

| Scenario | Appropriate approach |
| --- | --- |
| Method accepts `Queue<E>`, but newest element must be processed first | `Collections.asLifoQueue(deque)` |
| All of your code operates stack-style | Use `Deque<E>` and `push`/`pop` directly |
| Need a FIFO queue | Use `Queue<E>` with a FIFO implementation such as `ArrayDeque` |
| Need to iterate a deque in reverse order | `descendingIterator()`; or `reversed()` from Java 21 |
| Multiple threads inserting/removing elements | Choose a concurrent deque implementation meeting requirements, then evaluate using the view |

**Practical rule:** clearly indicate in variable names and documentation for methods accepting `Queue` that the workflow requires LIFO. This is a **business processing-order** choice, not an automatic optimization for every problem.

## 7. Comprehension Self-Check

Consider:

~~~java
Deque<Integer> deque = new ArrayDeque<>();
Queue<Integer> queue = Collections.asLifoQueue(deque);

queue.offer(1);
deque.addLast(2);
queue.offer(3);
System.out.println(queue.poll());
System.out.println(deque);
~~~

**Answer:** the first line prints `3`, the second prints `[1, 2]`. The two `queue.offer` calls insert at the head, while `deque.addLast(2)` inserts at the tail. Before `poll`, the deque is `[3, 1, 2]`; `poll` removes the head element.

End-of-lesson check:

1. Do you need to copy the deque before using `asLifoQueue`? **No**; it is a view over the same data.
2. Where does `lifo.offer` add elements? **The head of the deque.**
3. What does `lifo.poll` return when empty? **`null`**; whereas `remove()` throws `NoSuchElementException`.
4. Does `asLifoQueue` reverse the `iterator`? **No**; it changes operation behavior rather than reversing encounter order.
5. When is this adapter unnecessary? When your code works directly with `Deque` and can call `push`/`pop` directly.

## 8. Official API Documentation (Currently Applicable)

- [Java SE 25 — Collections.asLifoQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#asLifoQueue(java.util.Deque))
- [Java SE 25 — Deque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Deque.html)
- [Java SE 25 — ArrayDeque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html)

The standalone examples in Sections 3–4 use JDK 17+; remarks about `Deque.reversed()` apply only from JDK 21. The remaining explanations rely on the current `asLifoQueue` and `Deque` contracts.
