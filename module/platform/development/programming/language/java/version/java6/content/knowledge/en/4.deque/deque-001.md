# Double-Ended Queues and the Queue, Deque Relationship

## 1. What Is a Double-Ended Queue?

A double-ended queue, or **deque**, is a sequence of elements that supports inserting, removing, and inspecting elements at both ends. In Java method names, the two ends are called `First` and `Last`.

Suppose we draw a deque currently holding three requests:

```text
front end (First / head)                 back end (Last / tail)
            |                                     |
            v                                     v
          [ A ] -------- [ B ] -------- [ C ]
```

We can add an element before A, add one after C, remove A, or remove C. We do not need to know the internal position of B in order to operate on the two ends.

The core point is **two-ended access**, not a single processing order. When adding at the back and removing from the front, a deque operates as a FIFO queue. When adding at the front and removing from the front, it operates as a LIFO stack.

- FIFO (First In, First Out): first in, first out.
- LIFO (Last In, First Out): last in, first out.

For example, processing records in the order they were received usually requires FIFO. Saving steps for backtracking usually requires LIFO. Both can use `Deque`, but the right pair of operations must be chosen.

This article uses APIs that still apply in modern Java; the complete example runs on JDK 17 or later. `Deque` has existed since Java 6, and using the material in this article does not require a Java 6 environment.

## 2. How Are Queue and Deque Related?

In Java, `Queue<E>` describes a collection of elements waiting to be processed, with operations to insert, remove, and inspect the next element. `Deque<E>` extends `Queue<E>` and adds explicit ways to operate at both ends.

The relationships relevant to this article can be pictured as follows; this diagram does not list the entire type hierarchy:

```text
Collection<E>
     |
     v
  Queue<E>
     |
     v
  Deque<E>
     ^
     |
ArrayDeque<E> is an implementation class
```

Therefore:

- An object that implements `Deque` can also be used through a variable of type `Queue`.
- An object that implements `Queue` does not necessarily have the capabilities of `Deque`.
- `Queue` and `Deque` are interfaces; `ArrayDeque` is a concrete implementation choice.

The following snippet illustrates reference types and can be placed inside a method after importing the corresponding types:

```java
Deque<String> deque = new ArrayDeque<>();
Queue<String> queue = deque;
```

Both variables point to **one object**. The assignment line does not copy data, does not create a second queue, and does not change the implementation class.

Through the `queue` variable, code can call `offer`, `poll`, `peek`. Through the `deque` variable, code can also choose `offerFirst`, `offerLast`, `pollFirst`, `pollLast`.

The reverse direction is not automatically valid:

```java
Queue<String> queue = new PriorityQueue<>();
// Deque<String> deque = queue; // Does not compile: Queue is not a subtype of Deque.
```

Do not cast to "add" double-ended capability to an object. If the actual object does not implement `Deque`, casting does not create that capability and can cause a `ClassCastException`.

When designing a method, use the `Queue` type if it only needs the contract for inserting and processing the next element; use `Deque` if it genuinely needs to choose between the two ends. If the use case requires FIFO, explicitly document the ordering requirement and pick a suitable implementation, because the `Queue` interface name alone is not enough to guarantee FIFO. [Queue Contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Queue.html)

## 3. Queue Does Not Always Mean FIFO

"Queue" in everyday speech often suggests first come, first served. The `Queue` interface is broader than that idea: which element is removed depends on the implementation's ordering policy.

For example:

| Usage | Next element removed |
| --- | --- |
| `ArrayDeque`, adding only at the back and removing from the front | Earliest remaining element added |
| `PriorityQueue` with natural ordering of strings | Smallest string according to comparison order |
| `Deque` using `push` and `pop` | Most recently pushed element |

With a `PriorityQueue<String>` containing B then A, two `poll()` calls return A then B. It is still a `Queue`, yet it does not process in insertion order. Priority order is determined by natural ordering or a `Comparator`; when elements have equal priority, you should not infer arrival order. Nor should you use iterator traversal order to conclude removal order. [PriorityQueue Documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/PriorityQueue.html)

Two questions need to be kept separate:

1. Which operations does the interface allow calling?
2. Which element does the implementation and usage pattern choose to remove?

For a deque, how methods are called matters a great deal. If one component continually adds at the back while another occasionally inserts at the front, the overall processing order will differ from FIFO based on initial arrival time.

## 4. Three Operations, Two Ends, Two Ways to Report Failure

To read the `Deque` API, categorize by three actions:

- **Insert:** put an element in.
- **Remove:** return the element and delete it from the deque.
- **Examine:** return the element while leaving the deque unchanged.

Each action has a version for the front end and the back end. In addition, the API has two ways to report certain situations where an operation cannot be performed.

| Action | Front: throws exception | Front: special value | Back: throws exception | Back: special value |
| --- | --- | --- | --- | --- |
| Insert | `addFirst(e)` | `offerFirst(e)` | `addLast(e)` | `offerLast(e)` |
| Remove | `removeFirst()` | `pollFirst()` | `removeLast()` | `pollLast()` |
| Examine | `getFirst()` | `peekFirst()` | `getLast()` | `peekLast()` |

For remove or examine operations when the deque is empty:

- `removeFirst`, `removeLast`, `getFirst`, `getLast` throw `NoSuchElementException`.
- `pollFirst`, `pollLast`, `peekFirst`, `peekLast` return `null`.

For capacity-bounded deques, the `offer...` forms can return `false` if there is no room left, whereas the `add...` forms report failure due to being full by throwing an exception. This does not mean `offer...` turns every error into `false`: invalid input, such as `null` in an implementation that forbids `null`, can still throw an exception. [Deque Method Groups](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Deque.html)

### Choosing Between poll and remove Based on What Empty Means

If "no work yet" is a normal state, `pollFirst()` lets the code handle it directly:

```java
// Illustration inside a method; pending is a Deque<String> that does not contain null.
String next = pending.pollFirst();
if (next != null) {
    System.out.println(next);
}
```

If an algorithm has a condition that already guarantees an element must exist, `removeFirst()` can express that requirement; the exception helps detect when the condition is violated.

Do not catch `NoSuchElementException` and ignore it mechanically. First determine whether being empty is a valid state or a bug in the program's assumptions.

### Examining Is Not Removing

After `peekFirst()`, the element remains at the front. If `peekFirst()` is used in a loop without removing anything or changing the condition, the program can process the exact same element forever.

Conversely, `pollFirst()` both returns the element and removes it. When a use case wants to keep the element around for another step, do not use a remove operation and assume the data is still intact.

## 5. How Are Queue Methods Mapped onto Deque?

When an object is used as a `Deque`, the operations inherited from `Queue` have specific meanings:

| Queue method | Equivalent in Deque |
| --- | --- |
| `add(e)` | `addLast(e)` |
| `offer(e)` | `offerLast(e)` |
| `remove()` | `removeFirst()` |
| `poll()` | `pollFirst()` |
| `element()` | `getFirst()` |
| `peek()` | `peekFirst()` |

Therefore, on the same deque object, `offer(e)` puts the element at the back, while `poll()` takes the element from the front. This is standard FIFO usage.

Read method signatures carefully. `remove()` with no arguments is the front-removal operation. `remove(Object)` with an argument searches for and deletes an element by value, returning `boolean`; it is neither a front-removal operation nor removal by index.

Illustrative example inside a method:

```java
Queue<Integer> numbers = new ArrayDeque<>();
numbers.offer(10);
numbers.offer(20);

boolean removed = numbers.remove(20); // Removes Integer value 20.
Integer head = numbers.remove();      // Removes head value 10.
```

This difference is easy to overlook when used to `List`. `Deque` does not provide `get(index)` for positional access; it fits algorithms centered on the two ends.

## 6. Creating FIFO and LIFO by Choosing the Right Ends

### FIFO: Insert at the Back, Remove from the Front

Suppose A, B, and C arrive in turn:

```text
offerLast(A): [ A ]
offerLast(B): [ A, B ]
offerLast(C): [ A, B, C ]

pollFirst():  A, remaining [ B, C ]
pollFirst():  B, remaining [ C ]
pollFirst():  C, remaining [ ]
```

The method names make the intent explicit. If code only needs a queue, the pair `offer` and `poll` on an `ArrayDeque` has the same effect.

A typical application is a pending-work list within a single process, where policy requires processing in arrival order and no other component modifies the front end.

### LIFO: Insert at the Front, Remove from the Front

For a stack, the newest element must be taken first:

```text
push(A): [ A ]
push(B): [ B, A ]
push(C): [ C, B, A ]

pop():   C, remaining [ B, A ]
pop():   B, remaining [ A ]
pop():   A, remaining [ ]
```

In `Deque`, `push(e)` corresponds to inserting at the front and `pop()` corresponds to removing from the front using the form that throws an exception if empty. `peek()` inspects the front element without removing it.

LIFO is useful for state that needs to backtrack in reverse order. For example, if step A was performed and then step B, backtracking usually must undo B before A. However, the business logic itself must define how to undo; the deque only holds the order of steps.

A deque can also implement LIFO by inserting at the back and removing from the back. Pick one clear convention and use it consistently within the same algorithm, rather than mixing method pairs and forcing readers to re-deduce which end is the "top".

### Inserting at the Front Does Not Create a General Priority Queue

Inserting an urgent request with `offerFirst` can satisfy a simple rule. But if you need multiple priority levels, tie-breaking rules, or starvation prevention for normal work, you must design a dedicated policy.

`Deque` does not compare priorities on its own. Moreover, if new urgent tasks are repeatedly inserted at the front, the most recently inserted urgent task will sit ahead of earlier urgent tasks. That may not be the desired business order.

## 7. Complete Program: FIFO, LIFO, and Two References

The following example uses `ArrayDeque` to demonstrate both ends. A small part uses `PriorityQueue` to verify that `Queue` is not synonymous with FIFO.

Save the file as `QueueDequeDemo.java`:

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.PriorityQueue;
import java.util.Queue;

public class QueueDequeDemo {
    public static void main(String[] args) {
        Deque<String> fifo = new ArrayDeque<>();
        fifo.offerLast("A");
        fifo.offerLast("B");
        System.out.println("fifoPeek=" + fifo.peekFirst());
        System.out.println("fifoSize=" + fifo.size());
        System.out.println("fifo=" + fifo.pollFirst() + "," + fifo.pollFirst());
        System.out.println("fifoEmpty=" + fifo.pollFirst());

        Deque<String> lifo = new ArrayDeque<>();
        lifo.push("A");
        lifo.push("B");
        System.out.println("lifo=" + lifo.pop() + "," + lifo.pop());

        Deque<String> bothEnds = new ArrayDeque<>();
        Queue<String> queueView = bothEnds;
        queueView.offer("A");
        queueView.offer("B");
        bothEnds.offerFirst("URGENT");
        System.out.println("sameObject=" + (bothEnds == queueView));
        System.out.println("mixed=" + queueView.poll()
                + "," + queueView.poll() + "," + queueView.poll());

        Queue<String> priority = new PriorityQueue<>();
        priority.offer("B");
        priority.offer("A");
        System.out.println("priority=" + priority.poll() + "," + priority.poll());

        try {
            fifo.removeFirst();
        } catch (java.util.NoSuchElementException e) {
            System.out.println("emptyRemove=" + e.getClass().getSimpleName());
        }
    }
}
```

Compile and run with JDK 17 or later:

```shell
javac --release 17 QueueDequeDemo.java
java QueueDequeDemo
```

Stdout:

```text
fifoPeek=A
fifoSize=2
fifo=A,B
fifoEmpty=null
lifo=B,A
sameObject=true
mixed=URGENT,A,B
priority=A,B
emptyRemove=NoSuchElementException
```

### Explaining Each Group of Output

**`fifoPeek=A` and `fifoSize=2`:** examining the front does not remove A, so the size remains 2.

**`fifo=A,B`:** inserting A then B at the back and removing from the front preserves first-in, first-out order. After two removals, the deque is empty.

**`fifoEmpty=null`:** `pollFirst()` on an empty deque does not throw an exception.

**`lifo=B,A`:** `push` puts both elements at the front; B arrived later so it is removed by `pop` first.

**`sameObject=true`:** `bothEnds` and `queueView` refer to the same object, even though they have different declared types.

**`mixed=URGENT,A,B`:** after A and B are inserted through `queueView`, inserting URGENT at the front through `bothEnds` immediately affects the next `queueView.poll()`. The `Queue` reference type does not create an independent copy and does not prevent another component from operating on the same deque.

**`priority=A,B`:** the priority queue selects A before B according to natural order, even though B was inserted first.

**`emptyRemove=NoSuchElementException`:** unlike `pollFirst`, `removeFirst` reports an empty deque with an exception. The example catches the exception solely to observe the contract.

The program runs on a single thread and uses non-`null` strings. These results are not evidence of concurrency safety or recovery across process restarts.

## 8. Choosing Declaration Types and Managing Mutation Access

Inheritance relationships help express the level of capability a piece of code needs, but they do not replace managing who is allowed to mutate an object.

If a processor is only allowed to insert at the back and remove from the front, providing a `Queue` reference can make the contract easier to read. However, if somewhere else still holds the `Deque` and arbitrarily inserts at the front or removes from the back, the FIFO policy of the entire system can be broken.

Consider:

- Keeping the deque inside a class that manages pending tasks.
- Exposing only permitted business operations, such as "submit" and "take next".
- Not handing out a mutable reference when external callers only need to inspect state.
- Explicitly documenting ordering policy, empty-state behavior, and failure handling.

This is how to protect an algorithm's invariants. Merely changing a variable type from `Deque` to `Queue` does not build an immutability barrier around the object.

Similarly, if an algorithm truly needs to handle both ends, declaring `Deque` avoids casts and communicates the need clearly. Choosing an interface should follow the required behavior, while choosing an implementation class also needs to consider runtime conditions.

## 9. Important Limitations of ArrayDeque

`ArrayDeque` is a straightforward choice for practice because it can serve both FIFO and LIFO in a single thread. When applying it, separate the interface contract from the characteristics of this class:

- It does not allow `null` elements.
- It grows as needed; initial capacity is not a fixed maximum capacity.
- It does not guarantee safety under concurrent access by multiple threads.
- Most operations at both ends have amortized constant cost; searching or removing by value may require scanning many elements.

"Amortized constant" does not mean every insertion takes the same amount of time; some calls may need to resize the backing storage. [ArrayDeque Documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html)

These points lead to practical decisions:

**Using `null` as a special task:** unsuitable for `ArrayDeque`. Use a distinct explicit representation if the domain requires a termination signal, and distinguish that signal from "no element available yet".

**Limiting the number of pending tasks:** you cannot simply pass a small number to the constructor and treat the queue as bounded. You must choose a capacity-bounded mechanism or design appropriate admission control.

**Multiple threads working together:** choose an appropriate concurrent implementation and concurrency protocol. `Queue` and `Deque` do not inherently imply "blocking" or "thread-safe". Even when individual operations on an implementation are safe, a check-then-act sequence still requires atomicity consideration.

**Data durability:** an in-memory deque does not automatically persist tasks for recovery after a program stops. Durability requirements belong to a separate storage or messaging design.

## 10. Common Mistakes When Learning Queue and Deque Relationships

### Thinking Every Queue Is a Deque

`Deque` is a more specific capability of `Queue`. A priority queue does not become a deque just because both have `offer` and `poll`.

### Thinking Methods Without First/Last Are Ambiguous in Deque

Inherited methods already have clear mappings: insert at the back and remove or examine at the front. Remember that mapping rather than guessing based on where an element was just inserted.

### Using peek to Consume Elements

`peek` only inspects. If a program wants to process each element once and remove it from the queue, it must use a proper removal operation.

### Assuming offer Never Throws Exceptions

The `boolean`-returning form expresses failure to accept under conditions specified by the contract. It does not exempt elements from validity checks.

### Mixing FIFO and LIFO on the Same Data Without a Policy

A deque itself allows combining many operations. But if an author intends FIFO and accidentally calls `push`, the new element goes to the front. The bug lies in choosing an operation that does not match the policy.

### Assuming Assigning to Queue Locks Down Two-Ended Behavior

A variable's type restricts which methods can be called through that variable. It does not erase other references and does not change the actual capabilities of the object.

## 11. Practice and Check Your Understanding

### Exercise 1: Predict Both Ends

Execute on an empty deque:

```text
offerLast("A")
offerFirst("B")
offerLast("C")
pollLast()
pollFirst()
pollFirst()
```

The three removed values are C, B, A. Before the first removal, the order from First to Last is B, A, C.

### Exercise 2: Swap One Method

In the FIFO section of the program, replace `fifo.offerLast("B")` with `fifo.offerFirst("B")`.

Before running, predict the first three output lines again. The output becomes:

```text
fifoPeek=B
fifoSize=2
fifo=B,A
```

This change shows that the `Deque` type does not enforce FIFO on its own; ordering depends on how elements are inserted and removed.

### Exercise 3: Test Type Relationships

Write a method that accepts `Queue<String>` and only calls `offer` and `poll`. Passing an `ArrayDeque<String>` is valid.

Then try calling `offerFirst` directly on the `Queue<String>` parameter. The code fails to compile because the declared type's contract does not include that method. Do not fix it by casting if the method does not actually need two-ended operations.

### Exercise 4: Choose a Structure by Policy

For each requirement, state the operations and limits clearly:

| Requirement | One way to express it |
| --- | --- |
| Process local tasks in arrival order | FIFO: insert at back, remove from front |
| Backtrack most recent steps | LIFO: `push`, `pop` |
| Always take the task with the smallest priority key | Requires a priority policy; do not infer from FIFO |
| Wait for work across threads with a backlog limit | Also check blocking, concurrency, and capacity contracts |
| Preserve work across restarts | Requires durability mechanisms outside an in-memory deque |

When explaining a choice, be able to state **which element will be removed next**, **which operations mutate the deque**, and **what happens when empty**. Those three answers matter more than merely memorizing the name of a collection class.
