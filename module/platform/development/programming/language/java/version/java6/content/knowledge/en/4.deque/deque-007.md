# descendingIterator and Iterating in Reverse

## 1. Why Iterate Over a Deque in Reverse?

A double-ended queue (deque) has an order from **First** to **Last**. Sometimes we want to observe its elements in the opposite direction while leaving the contents and order of the deque unchanged.

For example, a deque recording steps already executed:

```text
First                                      Last
  |                                          |
  v                                          v
[ START ] ----- [ A ] ----- [ B ] ----- [ END ]

Normal iteration:  START -> A -> B -> END
Reverse iteration: END -> B -> A -> START
```

`descendingIterator()` creates an `Iterator<E>` that walks from Last back to First. This is the reverse of the **current order in the deque**, not necessarily the reverse of insertion chronological order.

This method is useful when you want to:

- Display a sequence of steps from the end back to the start.
- Search from the back end without removing elements.
- Check the trailing state first.
- Build a result list in reverse direction.

An essential point from the start: **changing traversal direction is not changing storage order**. If you only call `hasNext()` and `next()`, the code does not remove elements from the deque. [Deque Iteration Order](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Deque.html)

Examples in this article use Java 17 or later, and these APIs still apply. You do not need to install a Java 6 environment to use this mechanism.

## 2. An Iterator Holds the State of a Single Traversal

The result of `descendingIterator()` is an `Iterator<E>` object. It holds state tracking the next position in the traversal.

Basic pattern:

```java
// Illustration inside a method; steps is a Deque<String>.
Iterator<String> it = steps.descendingIterator();
while (it.hasNext()) {
    String step = it.next();
    System.out.println(step);
}
```

The two methods serve different roles:

| Call | Meaning |
| --- | --- |
| `hasNext()` | Is there a next element in this traversal? |
| `next()` | Returns the next element and advances the iterator state |

`hasNext()` does not return the next element to the caller. If data exists but the loop never calls `next()`, the iterator does not advance past that data.

Nor does `next()` mean "take and remove from the deque". It only advances the traversal position. This is an important difference from `pollLast()`.

When the iterator runs out of elements:

- `hasNext()` returns `false`.
- Calling `next()` again throws `NoSuchElementException`.
- The iterator does not automatically reset to the back to start over.

To iterate again, create a new iterator. It begins a fresh traversal over the deque, following the implementation's policy and valid state at that time. [Iterator Contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Iterator.html)

### Why Is It Still Called next When Going Backward?

The name `next()` refers to the next element **in the traversal**, not always moving from First to Last.

With a deque's normal iterator, the next element moves toward Last. With a descending iterator, the next element moves toward First. There is no need for a `previous()` method to use this reverse direction.

`descendingIterator()` does not return a `ListIterator`; it does not provide arbitrary bidirectional forward-and-backward movement over a list.

## 3. Reverse Direction Follows Current Order, Not Operation History

Suppose we execute in turn:

```text
addLast("A")    -> [ A ]
addLast("B")    -> [ A, B ]
addFirst("X")   -> [ X, A, B ]
```

The chronological insertion order is A, B, X. Yet the descending iterator visits B, A, X, because Last is currently B and First is currently X.

If you want to display "newest first", using `descendingIterator` alone suffices only when the program's convention always appends new elements at Last and does not alter that ordering meaning with other operations.

Before choosing an iteration direction, ask: what does the deque's order represent?

- Arrival order?
- Processing order?
- An order constructed by an algorithm using both ends?
- A step sequence where the back end is the final step?

A deque maintains relative positions created by code operations. It does not automatically attach or compare event timestamps.

## 4. Distinguishing Reverse Iteration, Reverse Removal, and Data Reversal

The following three approaches can print the same order yet have different effects:

| Approach | Direction data is observed | Removes elements? | Changes order of original deque? |
| --- | --- | --- | --- |
| `descendingIterator()` then `next()` | Last to First | No, unless remove is called | No |
| Loop `pollLast()` | From the remaining back element | Yes | Does not reverse; data is drained |
| Build a separate list in reverse order | In the order added to the new list | Does not auto-remove from source | Does not alter original deque |

For example, reading a history for display generally should not delete the history. By contrast, an undo algorithm may intentionally consume steps from the end.

If you replace a descending iterator with a `pollLast()` loop merely because both print `END, B, A, START`, the program will empty the deque. Identical displayed output does not prove identical side effects.

The name "descending" also does not mean the data is sorted in descending order by value. For a deque holding 10, 3, 8 from First to Last, the descending iterator yields 8, 3, 10; it does not compare values to produce 10, 8, 3.

## 5. Complete Program

The following example verifies five points:

1. Normal direction differs from reverse direction.
2. Iterating does not delete data.
3. An exhausted iterator does not restart automatically.
4. Elements can be removed through `ArrayDeque`'s iterator itself when following the contract.
5. To get a separate result list, you must create it explicitly.

Save the file as `DescendingIteratorDemo.java`:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.Iterator;
import java.util.List;
import java.util.StringJoiner;

public class DescendingIteratorDemo {
    public static void main(String[] args) {
        Deque<String> steps = new ArrayDeque<>();
        steps.addLast("A");
        steps.addLast("B");
        steps.addFirst("START");
        steps.addLast("END");

        System.out.println("forward=" + String.join(" -> ", steps));

        Iterator<String> reverse = steps.descendingIterator();
        StringJoiner order = new StringJoiner(" -> ");
        while (reverse.hasNext()) {
            order.add(reverse.next());
        }
        System.out.println("reverse=" + order);
        System.out.println("unchanged=" + steps);
        System.out.println("exhausted=" + reverse.hasNext());

        Iterator<String> filter = steps.descendingIterator();
        while (filter.hasNext()) {
            if (filter.next().equals("B")) {
                filter.remove();
            }
        }
        System.out.println("afterRemove=" + steps);

        List<String> snapshot = new ArrayList<>();
        steps.descendingIterator().forEachRemaining(snapshot::add);
        steps.addLast("LATE");
        System.out.println("snapshot=" + snapshot);
        System.out.println("current=" + steps);

        Iterator<String> empty =
                new ArrayDeque<String>().descendingIterator();
        System.out.println("emptyHasNext=" + empty.hasNext());
        try {
            empty.next();
        } catch (java.util.NoSuchElementException e) {
            System.out.println("emptyNext=" + e.getClass().getSimpleName());
        }
    }
}
```

Run with JDK 17 or later:

```shell
javac --release 17 DescendingIteratorDemo.java
java DescendingIteratorDemo
```

Stdout:

```text
forward=START -> A -> B -> END
reverse=END -> B -> A -> START
unchanged=[START, A, B, END]
exhausted=false
afterRemove=[START, A, END]
snapshot=[END, A, START]
current=[START, A, END, LATE]
emptyHasNext=false
emptyNext=NoSuchElementException
```

### Why Is START Before A Even Though Added Later?

Two `addLast` calls produce A, B. `addFirst("START")` inserts at the front, and `addLast("END")` adds at the back. Thus the current order is START, A, B, END.

### Why Does unchanged Still Have All Four Elements?

The loop only calls `hasNext` and `next`, then joins strings into `StringJoiner`. There is no removal operation on the deque. Exhausting the iterator only exhausts the traversal, not the deque.

The name `exhausted` on stdout is an illustrative label; the printed value is the result of `hasNext()`, so `false` means the iterator has no elements left.

### Why Was Only B Removed After remove?

The `filter` iterator visits END, B, A, START. Right after `next()` returns B, the code calls `filter.remove()`, deleting B itself from the deque.

"Removing during reverse iteration" does not mean deleting Last or First automatically. The target removed is the element the iterator just returned.

### Why Doesn't snapshot Contain LATE?

The `snapshot` list was created and populated before LATE was added to the deque. A separate list does not automatically receive elements added later to the source.

This is the result of an explicit copy operation in the example, not a default property of a descending iterator.

## 6. Removing Properly During Reverse Iteration

`Iterator.remove()` is an optional operation in the `Iterator` contract; do not assume every iterator supports it. The `ArrayDeque` iterator in the example does support it.

For typical loop usage:

- There must be a successful `next()` call before calling `remove()`.
- Each `next()` allows at most one `remove()`.
- Calling `remove()` before the first `next()`, or calling it twice for the same element, violates the usage state and can throw `IllegalStateException` on iterators that support removal.
- An iterator that does not support removal can throw `UnsupportedOperationException`.

The example uses `filter.remove()` itself. Do not replace it with `steps.remove(...)` mid-traversal and expect the iterator to adjust identically.

Removing by value can also pick a different element if the deque contains multiple equal values. Removing through the iterator is tied to the exact position just returned during traversal, expressing the intent to drop the element under inspection.

If you only need to display or search, do not call `remove`. Keep a clear boundary between an observation pass and a mutating filter pass.

## 7. Do Not Mutate the Deque Directly While an ArrayDeque Iterator Is Active

`ArrayDeque` is not inherently safe for multi-threaded access. Its iterators have a mechanism to detect certain improper modifications during iteration, commonly called **fail-fast**.

The key point is that this mechanism only makes a best-effort attempt to catch usage bugs. Never rely on `ConcurrentModificationException` being guaranteed for program synchronization or to prove a consistent read pass. Nor does the absence of an exception prove that interleaved mutation is valid. [ArrayDeque Iterator Policy](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html)

Example of an idea to avoid:

```java
// Illustrates invalid usage with ArrayDeque; do not use to test
// that a specific exception must always occur on a specific line.
Iterator<String> it = steps.descendingIterator();
steps.addLast("NEW");
while (it.hasNext()) {
    System.out.println(it.next());
}
```

Proper design depends on your goal:

- Finish modifications before creating the iterator.
- If filtering during traversal and the iterator supports it, use `iterator.remove()` per its contract.
- If separating reading from mutation, collect needed results into a separate structure and perform mutations in a later phase.
- If multiple threads operate together, choose an appropriate concurrency mechanism and explicit consistency requirement.

A copy must also be created under valid access conditions on the source. Copying from an `ArrayDeque` being modified concurrently by another thread without coordination does not become safe merely because the final result is a `List`.

## 8. A Descending Iterator Is Not an Immutable Snapshot

Do not think of creating an iterator as freezing the entire deque at call time. What can be observed when the source changes depends on the implementation.

For example, `ConcurrentLinkedDeque`'s iterator is weakly consistent. It is designed for concurrent environments, yet it is not an atomic snapshot of the entire deque. Choosing a thread-safe class does not automatically make a traversal a read transaction. [ConcurrentLinkedDeque Policy](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentLinkedDeque.html)

If the requirement is "the report must reflect an exact single point in time", design an appropriate snapshot or coordinated access strategy rather than just switching a regular iterator to a descending iterator.

### What Does the Copy in the Example Actually Copy?

`snapshot` is a separate list, so adding LATE to the deque after copying does not add LATE to the list.

However, that operation only copies element references; it does not deep-copy individual objects. In the example, elements are `String`, an immutable type, making it easy to observe.

If elements are objects with mutable fields, both the deque and the list can reference the same object. Mutating the object's contents can still be seen from both places. "Separate list" and "all inner objects are independent" are two distinct conditions.

The `ArrayList` in the example is also not an immutable list: code holding a reference to it can still modify it. The variable name `snapshot` expresses intended use; it does not add a language-level guarantee.

## 9. Using forEachRemaining Within Its Proper Scope

You can process the remaining elements of a descending iterator with `forEachRemaining`. Example from the program:

```java
steps.descendingIterator().forEachRemaining(snapshot::add);
```

The direction remains Last to First because the iterator was created in that direction. `forEachRemaining` does not re-select the direction.

If the iterator has already advanced past some elements via `next()`, this call processes only **the remaining elements**, without rewinding to the start of the traversal. If the action throws an exception, do not assume all remaining elements were processed successfully.

To mutate the source via `iterator.remove()`, use an explicit `next`/`remove` loop as in the example filtering B. Do not arbitrarily mix mutating the original deque or calling iterator removal inside `forEachRemaining`'s consumer; follow the restrictions defined by the iterator contract.

## 10. Common Mistakes

### Creating a New Iterator on Every Loop Iteration

```java
// Incorrect illustration if the goal is to traverse the entire deque:
while (steps.descendingIterator().hasNext()) {
    System.out.println(steps.descendingIterator().next());
}
```

Each call creates a brand-new traversal starting at Last. For a non-empty, unmodified deque, the code keeps reading the last element.

Create the iterator once before the loop, then advance that exact iterator.

### Calling next to Check and Calling next Again to Process

Calling `next()` already advances the iterator. Two consecutive calls read two different positions; the first element can be skipped and the later call can go past the end.

Save the value from a single `next()` call in a variable and use that variable.

### Assuming Finishing Iteration Empties the Deque

Exhausting an iterator only means the traversal finished. Removing data requires a separate mutating operation.

### Relying on Insertion Order Instead of Two-Ended Order

When `addFirst`, `push`, or two-ended mutations are used, chronological order and order inside the deque can differ. Sketch First to Last before predicting output.

### Reusing an Exhausted Iterator for Another Pass

An iterator has no reset command. Create a new iterator for a new pass, under valid access conditions on the source.

### Treating Fail-Fast as a Synchronization Lock

Concurrent-modification detection exceptions are debugging aids, not replacements for coordination between threads.

## 11. Practice Predicting Traversal Direction and Side Effects

### Exercise 1: Not Sorted by Value

A deque contains numbers 4, 1, 9 from First to Last. What does `descendingIterator` yield?

The result is 9, 1, 4. It does not sort to produce descending numeric order 9, 4, 1.

### Exercise 2: Iterating After Inserting at Both Ends

Execute `addLast("A")`, `addFirst("B")`, `addLast("C")`.

Current order is B, A, C. Reverse direction yields C, A, B. Compare with insertion history A, B, C to see why they differ.

### Exercise 3: Distinguishing Reading from Removing

Create two deques with the same data A, B, C.

- On the first deque, print using a descending iterator.
- On the second deque, print by looping `pollLast()` until empty.

The printed order may be the same: C, B, A. Afterward inspect contents: the first deque still holds its data, while the second deque is empty.

### Exercise 4: Picking the Right Element to Remove

A deque holds A, B, C, D. Iterate in reverse and call `iterator.remove()` right after `next()` returns C.

The deque has A, B, D left. The removed element is C, not D just because D sits at Last.

### Exercise 5: Choosing Guarantees for a Report

A report needs to read history from newest to oldest while another component continues adding data.

Before writing the loop, determine:

1. Do you truly need a point-in-time snapshot?
2. Under what policy does the deque implementation allow concurrent modifications?
3. If copying, how is the source-reading phase protected?
4. Can inner elements be mutated after being copied?

The answer cannot simply be "use descendingIterator". The method solves **traversal direction**; requirements for consistency, mutation permissions, and observation timing must be designed separately.
