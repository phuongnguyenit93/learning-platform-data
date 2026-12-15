# Mutation Relationship Between a Queue View and the Underlying Deque

## 1. Two Ways to Operate on the Same Deque

In Java, `Deque<E>` is a double-ended queue: you can insert, read, and remove elements at the head or tail. When an API accepts only `Queue<E>` but you need LIFO (*Last In, First Out*) ordering, you can use `Collections.asLifoQueue(Deque)`:

~~~java
Deque<String> deque = new ArrayDeque<>();
Queue<String> lifoView = Collections.asLifoQueue(deque);
~~~

`lifoView` is a **queue view backed by `deque` itself** (a backed view). This method **does not copy elements**, creates no separate storage, and requires no view refresh. Both references share the single state of the same deque:

- **Mutate via queue view → underlying Deque changes:** `lifoView.add(x)` inserts `x` at the **head of the deque**; `lifoView.poll()` retrieves and removes the head element; `lifoView.clear()` empties the underlying deque.
- **Mutate underlying Deque directly → view observes it:** `deque.addFirst(x)` makes `lifoView.peek()` return `x`; `deque.removeLast()` reduces the size seen by `lifoView.size()`.
- **Iteration order does not automatically reverse:** the queue view's iterator still walks from head to tail of the deque. LIFO behavior comes from **where elements are added/removed**, not from reversing the iterator.

For example, the notation `[A, B]` describes elements from **head → tail**:

~~~text
initial deque          [A, B]
view.add(C)            [C, A, B]       // inserted at head
deque.addFirst(D)      [D, C, A, B]    // direct Deque mutation
view.peek()            D
view.poll()            D               // retrieves and removes head
remaining deque        [C, A, B]
~~~

There is no `refresh()` or `sync()` step between the view and the deque: each operation reads the underlying deque's state at execution time (subject to normal thread-synchronization constraints).

## 2. Do Not Confuse a Direct Queue on Deque with a LIFO Queue View

`Deque` extends `Queue`. However, when calling `Queue` methods **directly on a deque**, `deque.add(e)` appends at the **tail**, and `deque.remove()` retrieves from the **head** (FIFO usage). The LIFO view changes the insertion behavior: `lifoView.add(e)` inserts at the **head**. Thus, the same method name `add` invoked on the two references yields different outcomes.

| Call on `lifoView` | Corresponding effect on `deque` |
| --- | --- |
| `add(e)` | `push(e)` = `addFirst(e)` |
| `offer(e)` | `offerFirst(e)` |
| `remove()` | `pop()` = `removeFirst()` |
| `poll()` | `pollFirst()` |
| `element()` | `getFirst()` |
| `peek()` | `peekFirst()` |
| `addAll(items)` | Calls `addFirst(e)` sequentially for each element in `items`'s iteration order |
| `size()`, `isEmpty()`, `contains(o)` | Observes the backing deque itself |
| `remove(o)`, `clear()` | Deletes from the backing deque itself |
| `iterator()` | Iterates from head to tail, **without reversing order** |

**Note on insertion capacity:** `ArrayDeque` is normally unbounded, so insertions usually succeed. If the backing deque is capacity-bounded, `offer(e)` can return `false`, and `add(e)` can throw an exception when insertion fails. The view does not remove constraints of the backing deque.

**Rule to preserve LIFO:** when adding new work into the same processing flow, consistently use `lifoView.add/offer` or `deque.push/addFirst`; when consuming, use `lifoView.poll/remove` or `deque.pop/removeFirst`. If `deque.addLast(e)` is also called concurrently/alongside, new work appended at the tail **will not necessarily be retrieved first** by `lifoView.poll()`.

## 3. Complete Java Program: Bidirectional Mutations

The code below uses APIs supported on current JDKs and compiles/runs with **Java 17+**. Save it as `LifoQueueViewDemo.java`:

~~~java
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.Collections;
import java.util.Deque;
import java.util.Queue;

public class LifoQueueViewDemo {
    public static void main(String[] args) {
        Deque<String> deque = new ArrayDeque<>();
        deque.addLast("A");
        deque.addLast("B");
        Queue<String> lifo = Collections.asLifoQueue(deque);

        System.out.println("Ban dau deque: " + deque);
        System.out.println("Ban dau view: " + lifo);

        lifo.add("C");
        System.out.println("Sau view.add(C): " + deque);

        deque.addFirst("D");
        System.out.println("Sau deque.addFirst(D), view.peek(): " + lifo.peek());
        System.out.println("view.poll(): " + lifo.poll());
        System.out.println("Deque sau view.poll(): " + deque);

        deque.removeLast();
        System.out.println("Sau deque.removeLast(), view: " + lifo);

        lifo.clear();
        System.out.println("Sau view.clear(), deque rong: " + deque.isEmpty());

        lifo.addAll(Arrays.asList("X", "Y", "Z"));
        System.out.println("Sau view.addAll(X,Y,Z), deque: " + deque);
        System.out.println("Lan luot poll: " + lifo.poll() + ", " + lifo.poll() + ", " + lifo.poll());
    }
}
~~~

Run inside the directory containing the file:

~~~text
javac LifoQueueViewDemo.java
java LifoQueueViewDemo
~~~

Output (verified by compiling and executing on the JDK):

~~~text
Ban dau deque: [A, B]
Ban dau view: [A, B]
Sau view.add(C): [C, A, B]
Sau deque.addFirst(D), view.peek(): D
view.poll(): D
Deque sau view.poll(): [C, A, B]
Sau deque.removeLast(), view: [C, A]
Sau view.clear(), deque rong: true
Sau view.addAll(X,Y,Z), deque: [Z, Y, X]
Lan luot poll: Z, Y, X
~~~

**Step-by-step interpretation:**

1. After creating the view, both objects print `[A, B]` because the elements reside in the same deque.
2. `lifo.add("C")` writes to the head of the deque: `deque` immediately observes `[C, A, B]`.
3. `deque.addFirst("D")` mutates from the underlying deque side: `lifo.peek()` sees `D`; `lifo.poll()` returns `D` and removes it from the deque.
4. `deque.removeLast()` removes `B`; the view now has `[C, A]`. `lifo.clear()` empties the underlying deque.
5. `lifo.addAll([X, Y, Z])` inserts `X`, then `Y`, then `Z` at the **head**. Thus the deque holds `[Z, Y, X]` and consecutive `poll()` calls return `Z`, `Y`, `X`.

`addAll` is a sequence of head insertions, **not** an operation appending the entire list to the tail like a FIFO queue. Do not assume `addAll` is an atomic transaction: if inserting an element fails after several successful insertions, the deque may already be partially modified.

## 4. Types of Mutations Observed Jointly by the View

### Additions/Removals and Size

After `deque.addFirst("Q")`, `lifoView.peek()` yields `Q`. After `lifoView.remove("Q")`, element `Q` is removed from the backing deque. `size()` and `isEmpty()` on the view reflect the current state of the deque; they do not maintain a separate counter.

`lifoView.clear()` affects the entire deque; `lifoView.remove(o)` removes the matching element from the deque (if present). If `Iterator.remove()` is used per the iterator contract, the removed element also disappears from the backing deque.

### Reading on an Empty Queue

When the view is empty, `poll()` and `peek()` return `null`; `remove()` and `element()` throw `NoSuchElementException`. `ArrayDeque` forbids storing `null`, so `null` from `peek/poll` in this example signals emptiness. The view does not alter the underlying deque's rules for valid elements.

### LIFO Does Not Mean Reversed Iteration Order

If the deque currently contains `[A, B, C]` (head → tail), looping over `lifoView` still reads `A`, then `B`, then `C`, just like `deque.iterator()`. Adding elements through the view creates LIFO because it inserts at the head. This is the distinction between **queue operation order** and **encounter/iteration order**. If you need a view with reversed iteration order, `Deque.reversed()` is a different API (since Java 21), not the meaning of `Collections.asLifoQueue`.

### Mutating During Iteration or Across Multiple Threads

With `ArrayDeque`, avoid mutating the deque from another call path while the view's iterator is traversing and expecting stable results. The iterator may detect modifications and throw `ConcurrentModificationException` on a best-effort basis; do not rely on this behavior as a synchronization mechanism.

`Collections.asLifoQueue` **adds no thread safety**. `ArrayDeque` is not inherently safe for concurrent writes/reads across multiple threads. When multi-threaded sharing is genuinely needed, choose a deque implementation with suitable concurrent guarantees and design synchronization for multi-step operations; the view does not turn multiple individual calls into an atomic operation.

## 5. Backed View vs. Independent Copy

Suppose the deque currently holds `[A, B]`:

- `Queue<String> view = Collections.asLifoQueue(deque);` creates a **view sharing the same data**. `view.add("C")` turns the deque into `[C, A, B]`; `deque.clear()` makes the view empty.
- `Deque<String> copy = new ArrayDeque<>(deque);` creates a **Deque with its own element storage structure** at copy time. Adding/removing elements in `copy` does not automatically add/remove them in the original deque and vice versa. This is still a shallow copy: the element objects themselves may be shared by reference if they are mutable types.

The view is bound to **the deque object passed to the method**, not to the variable name. Reassigning the `deque` variable to point to a new deque later does not switch the view to the new deque.

## 6. When to Use and Pitfalls to Avoid

**Use `asLifoQueue`** when an API or library accepts `Queue<E>` but you need to process the most recently inserted element first, while wanting queue operations to mutate the same deque held elsewhere in the program. If your own API already accepts `Deque<E>`, you can call `push()/pop()` directly without an adapter.

Common mistakes:

1. **Thinking the view is a copy:** in reality, every change through the view writes to the underlying deque and vice versa.
2. **Thinking `deque.add(e)` behaves like `view.add(e)`:** direct deque appends at the tail (FIFO), while the view inserts at the head (LIFO).
3. **Thinking the view's iterator reverses automatically:** the iterator still goes head → tail; LIFO is the convention of inserting/removing at the head.
4. **Mixing `deque.addLast(e)` into a LIFO workflow:** appending at the tail can break “newest first” ordering across all insertion events.
5. **Thinking the wrapper adds concurrency protection:** no new synchronization is added; consecutive operations are not automatically atomic either.
6. **Thinking `Queue<E>` has every method of `Deque<E>`:** the return type of `asLifoQueue` is `Queue<E>`. To call `addFirst`, `addLast`, or `descendingIterator`, use the original `Deque` reference.

## 7. Self-Check

Initialize a deque `[A, B]`, create `view = Collections.asLifoQueue(deque)`, and sequentially call:

~~~java
view.add("C");
deque.addLast("D");
String result = view.poll();
~~~

**Question:** What is `result` and what remains in `deque`?

**Answer:** `result` is `"C"` and `deque` contains `[A, B, D]`. `C` was added at the head so it is polled first; `D` was added at the tail so it is not at the front of the queue view. Calling `view.clear()` afterward will empty the underlying deque.

**Key takeaway to remember:** `Collections.asLifoQueue(deque)` gives a **live LIFO Queue view over that exact deque**. Mutating through the view affects the deque; mutating the deque affects the view. Knowing precisely whether an add/remove operates at the **head or tail** is the key to predicting outcomes and preserving the intended processing order.

### References (APIs Still Supported)

- [Java SE API: `Collections.asLifoQueue(Deque)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#asLifoQueue(java.util.Deque)).
- [Java SE API: `Deque` and its relationship to `Queue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Deque.html).
