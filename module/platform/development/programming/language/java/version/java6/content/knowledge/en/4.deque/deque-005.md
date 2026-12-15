# Using Deque for FIFO and LIFO

## 1. One Structure, Two Element-Removal Rules

`Deque<E>` is the interface for a double-ended queue: elements can be inserted, removed, and inspected at both the front and the back. The word `Deque` stands for "double-ended queue".

Two common rules:

- **FIFO — first in, first out:** the task put in first is taken out first. Example: processing received requests one after another.
- **LIFO — last in, first out:** the most recently added element is taken out first. Example: undoing the latest change or storing pending work during depth-first traversal.

`Deque` has no FIFO/LIFO mode switch. **The pair of operations the program uses creates that rule.**

In this article, we adopt the convention:

```text
front / first / head                      back / last / tail
        ↓                                          ↓
       [A,                 B,                 C]
```

With data inserted in the order A, B, C:

| Usage | Insert where? | Remove where? | Removal order |
|---|---|---|---|
| FIFO by Queue convention | Back | Front | A → B → C |
| LIFO by Deque stack methods | Front | Front | C → B → A |

This lesson uses `ArrayDeque`, suited for single-threaded processing examples on Java 17+. JDK 6 is not required to apply this knowledge.

## 2. Declare According to the Role Needed

Short code snippets in the explanations are illustrative excerpts; the full program with imports and a `main` method is in Section 6.

```java
Deque<String> jobs = new ArrayDeque<>();
```

`Deque` describes the permitted operations; `ArrayDeque` is the concrete implementation class. `<String>` indicates elements are strings. In production code, elements may be job objects or state records.

`ArrayDeque` uses a resizable array, disallows `null` elements, and is not safe when multiple threads access it without proper synchronization. Operations at both ends have amortized $O(1)$ cost: a single array resize can cost more, yet the cost spread across a sequence of operations remains constant on average. Searching or removing by value can require an $O(n)$ scan. [ArrayDeque Documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html).

To keep code readable, name variables after their purpose, such as `pendingJobs`, `undoHistory`, or `frontier`; the name `deque` only describes the storage structure.

If a component should only act in a queue role, you can narrow the variable or parameter type to `Queue<E>`:

```java
Queue<String> pendingJobs = new ArrayDeque<>();
pendingJobs.offer("job-1");
String nextJob = pendingJobs.poll();
```

At this point, callers using the variable cannot invoke `push` or `addFirst` through the `Queue` type. This reduces the chance of accidentally breaking the insert-at-back / remove-from-front convention.

Note that the `Queue` interface in general does not guarantee every implementation class is FIFO: a priority queue has a different policy. With `ArrayDeque` used through `Queue` operations, we get the FIFO rule. [Queue Contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Queue.html).

## 3. FIFO: Insert at the Back, Remove from the Front

Suppose A, B, C are three tasks arriving in that order:

```text
offerLast(A)       [A]
offerLast(B)       [A, B]
offerLast(C)       [A, B, C]

pollFirst() → A    [B, C]
pollFirst() → B    [C]
pollFirst() → C    []
```

Elements that arrived earlier sit closer to the front. After each removal, the next task becomes the new front.

Common equivalent names on `Deque`:

| By Queue role | Explicit two-ended form |
|---|---|
| `add(e)` | `addLast(e)` |
| `offer(e)` | `offerLast(e)` |
| `remove()` | `removeFirst()` |
| `poll()` | `pollFirst()` |
| `element()` | `getFirst()` |
| `peek()` | `peekFirst()` |

These equivalences are specified in the [Deque interface](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Deque.html).

`peekFirst()` only examines the next task. It does not reduce size and does not advance to another task. To take and remove the element from the queue, use `pollFirst()` or `removeFirst()`.

For a single-threaded task queue, a simple processing pattern is:

```java
String job;
while ((job = jobs.pollFirst()) != null) {
    System.out.println("process " + job);
}
```

This is an **illustrative snippet**, assuming `jobs` is an initialized `Deque<String>` containing no `null` and not modified concurrently by another thread. It consumes all currently present elements. In a system with background producers, seeing empty at one moment does not mean the entire system has finished.

## 4. LIFO: Insert at the Front, Remove from the Front

For a stack, the front of the `Deque` acts as the top:

```text
push(A)           [A]
push(B)           [B, A]
push(C)           [C, B, A]

pop() → C         [B, A]
pop() → B         [A]
pop() → A         []
```

Three commonly used names:

| Name by stack role | Equivalent at Deque front |
|---|---|
| `push(e)` | `addFirst(e)` |
| `pop()` | `removeFirst()` |
| `peek()` | `peekFirst()` |

If empty is a normal situation, you can take the top with `pollFirst()`, receiving `null` when no element remains. `pop()` fits when logic guarantees a top must exist; calling it on an empty structure throws `NoSuchElementException`. [Deque Stack Operations](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Deque.html).

Undo example:

```text
current document: draft-1
save draft-1 then edit to draft-2
save draft-2 then edit to draft-3

history, top first: [draft-2, draft-1]
undo takes top: draft-2
remaining history: [draft-1]
```

What needs to be saved is the state **before the change**. If you push the post-edit state onto the stack and immediately pop it, "undo" can return the very state currently displayed.

When storing mutable objects, clarify whether history stores snapshots or references to a shared object. Pushing the same object and continuing to mutate it does not automatically create independent state copies. The example below uses immutable `String` values to avoid that issue.

## 5. Choosing How to Handle Empty and Failed Insertions

Operation pairs make intent explicit:

| Operation | Situation where it cannot succeed | How it reports |
|---|---|---|
| `removeFirst()`, `removeLast()`, `pop()` | Empty | `NoSuchElementException` |
| `getFirst()`, `getLast()` | Empty | `NoSuchElementException` |
| `pollFirst()`, `pollLast()` | Empty | `null` |
| `peekFirst()`, `peekLast()` | Empty | `null` |
| `addFirst(e)`, `addLast(e)`, `push(e)` | Capacity-bounded and no room left | `IllegalStateException` |
| `offerFirst(e)`, `offerLast(e)` | Capacity-bounded and no room left | `false` |

`offer` returns `false` when unable to insert due to a capacity limit; it does not promise to swallow all errors. For instance, passing `null` into `ArrayDeque` still throws `NullPointerException`. [Queue.offer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Queue.html#offer(E)), [ArrayDeque.offerLast](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html#offerLast(E)).

`new ArrayDeque<>(2)` only requests an initial capacity sufficient to hold at least two elements. It does not set a "maximum of two elements" bound; the array can grow when needed. Therefore, do not use this parameter to enforce a limit on pending tasks. [ArrayDeque(int)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html#%3Cinit%3E(int)).

With `ArrayDeque`, forbidding `null` also keeps `null` as a clear empty signal for `poll`/`peek`. If you pick an implementation that permits `null` and loop until `null`, the program can stop before processing all data. The rule "do not use `null` as an element" should be part of the usage contract.

## 6. Complete Runnable Java 17+ Program

Save as `DequeOrderLab.java`:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Queue;

public final class DequeOrderLab {
    private DequeOrderLab() {
    }

    private static List<String> drainFifo(Deque<String> deque) {
        List<String> result = new ArrayList<>();
        String item;
        while ((item = deque.pollFirst()) != null) {
            result.add(item);
        }
        return result;
    }

    private static List<String> drainLifo(Deque<String> deque) {
        List<String> result = new ArrayList<>();
        while (!deque.isEmpty()) {
            result.add(deque.pop());
        }
        return result;
    }

    public static void main(String[] args) {
        Deque<String> fifo = new ArrayDeque<>();
        fifo.offerLast("A");
        fifo.offerLast("B");
        fifo.offerLast("C");
        System.out.println("fifo before=" + fifo);
        System.out.println("fifo peek=" + fifo.peekFirst());
        System.out.println("fifo size=" + fifo.size());
        System.out.println("fifo order=" + drainFifo(fifo));
        System.out.println("fifo empty poll=" + fifo.pollFirst());

        Deque<String> lifo = new ArrayDeque<>();
        lifo.push("A");
        lifo.push("B");
        lifo.push("C");
        System.out.println("lifo before=" + lifo);
        System.out.println("lifo peek=" + lifo.peek());
        System.out.println("lifo order=" + drainLifo(lifo));
        try {
            lifo.pop();
        } catch (NoSuchElementException ex) {
            System.out.println("empty pop=" + ex.getClass().getSimpleName());
        }

        Queue<String> queueView = new ArrayDeque<>();
        queueView.offer("first");
        queueView.offer("second");
        System.out.println("queue view=" + queueView.poll());

        Deque<String> history = new ArrayDeque<>();
        String document = "draft-1";
        history.push(document);
        document = "draft-2";
        history.push(document);
        document = "draft-3";
        document = history.pop();
        System.out.println("undo=" + document);
        System.out.println("older history=" + history);

        Deque<Integer> growing = new ArrayDeque<>(2);
        for (int i = 1; i <= 4; i++) {
            growing.addLast(i);
        }
        System.out.println("growing size=" + growing.size());
        try {
            fifo.offerLast(null);
        } catch (NullPointerException ex) {
            System.out.println("null=" + ex.getClass().getSimpleName());
        }
    }
}
```

Compile and run:

```shell
javac -Xlint:all -Werror DequeOrderLab.java
java DequeOrderLab
```

Stdout:

```text
fifo before=[A, B, C]
fifo peek=A
fifo size=3
fifo order=[A, B, C]
fifo empty poll=null
lifo before=[C, B, A]
lifo peek=C
lifo order=[C, B, A]
empty pop=NoSuchElementException
queue view=first
undo=draft-2
older history=[draft-1]
growing size=4
null=NullPointerException
```

### Explaining Each Group of Output

**FIFO:** three `offerLast` calls produce front → back order A, B, C. After `peekFirst`, size is still 3. `drainFifo` removes from the front until empty, so the result list preserves insertion order.

**LIFO:** `push` inserts at the front; after three calls, front → back is C, B, A. `drainLifo` removes C first. Calling `pop` after draining throws an exception; the `catch` block is only there to demonstrate the empty-state contract.

**Queue interface:** `queueView` exposes only queue operations. The underlying object is still an `ArrayDeque`; `offer`/`poll` insert at the back and remove from the front, so the removed element is `first`.

**Undo:** the program saves two previous states, then takes the newest state in history to restore. This lesson demonstrates a single undo step; redo functionality requires a separate history design and rules for when new edits occur.

**Capacity and null:** `growing` holds 4 elements despite being initialized with 2; `fifo.offerLast(null)` still throws an exception. These are two independent properties.

Both `drainFifo` and `drainLifo` **empty the input structure**. Returning a `List` does not mean the original `Deque` retains its data; when designing APIs, that side effect must be stated clearly.

## 7. Iterating and Removing Are Two Different Things

A standard `for-each` loop over a `Deque` iterates from front to back; it does not remove elements automatically. [Deque.iterator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Deque.html#iterator()).

In the example:

- FIFO holds `[A, B, C]`; iterating front → back visits A, B, C.
- LIFO after three `push` calls holds `[C, B, A]`; iterating front → back visits C, B, A.
- Iterating is no substitute for `poll`/`pop` when the goal is to consume work.

Do not use `for-each` while calling `pop` on the same `ArrayDeque` to drain elements gradually. That modifies the structure while another iterator is active; the iterator may throw `ConcurrentModificationException`. That detection mechanism is not a cross-thread synchronization guarantee. To drain all data, use a `poll`/`pop` loop as in the complete program. [ArrayDeque Iterator Rules](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html).

A call like `remove("B")` also differs from `removeFirst()`: it searches for an element by value. Inserting/removing in the middle by value can break the FIFO/LIFO rule the rest of the program relies on.

## 8. Keeping Conventions Consistent in Real Code

You can choose back-insert / back-remove to implement LIFO, yet `Deque`'s `push`/`pop` already standardize using the front. When a structure has multiple access sites, pick one convention and document it clearly in the contract.

Example of operations easy to mix up:

```java
Deque<String> work = new ArrayDeque<>();
work.push("A");
work.push("B");
String next = work.pollLast();
```

This snippet illustrates ordering. After two `push` calls, the structure is `[B, A]`; `pollLast()` takes A. A reader seeing `push` may think "stack", yet taking from the back produces a different rule.

Similarly, back-insert / back-remove takes the newest element, so it does not meet FIFO's "process in arrival order" requirement. To double-check, trace a three-element sequence A, B, C and predict removal order before running.

Some application connections:

- Sequential task queue: favor the clarity of `offerLast`/`pollFirst` or the `Queue` interface.
- Undo: use `push`/`pop`, controlling saved state and the effects of mutable data.
- Graph traversal: FIFO usually pairs with breadth-first search, LIFO with depth-first search. You still must manage visited nodes and neighbor insertion order; swapping the structure alone does not complete an algorithm.

## 9. Boundaries When Multiple Threads Are Involved

The sample program runs on a single thread. Patterns like `if (!deque.isEmpty()) deque.pop()` or looping with an empty check before removing are safe only under that assumption. If the structure is shared and another thread removes the element between those two steps, the check result can be stale.

When the requirement is "wait until work arrives" or "wait until space is available", check the `BlockingDeque` contract with `takeFirst`, `putLast`, and timed variants. That interface has thread-safe implementations; do not simulate waiting with a tight loop calling `poll`. [BlockingDeque Documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingDeque.html).

This is a tool-selection boundary. Producer/consumer shutdown, task cancellation, and load limits require their own contracts; seeing the queue momentarily empty is not a complete stop signal.

## 10. Self-Verification

1. Replace `fifo.offerLast` with `fifo.offerFirst`, keeping the removal method unchanged. Predict the new order and run to verify.
2. Keep the FIFO insertion method, and replace `pollFirst` with `pollLast`. Point out which end is now the "top" of the new structure.
3. Call `peek` twice before removing. Inspect the returned element and size to distinguish examining from removing.
4. Add a check that both `Deque` instances are empty after calling the `drain` methods; explain the effect of mutating the input.
5. For a requirement of a queue holding at most 100 tasks, explain why `new ArrayDeque<>(100)` does not fulfill that requirement.
6. For undo history of a mutable object, determine whether references or snapshots must be stored to restore the prior state accurately.

When evaluating code that uses a `Deque`, identify three specific things: **which end inserts, which end removes, and how empty is handled**. Those three decisions clarify FIFO/LIFO behavior better than variable or class names alone.
