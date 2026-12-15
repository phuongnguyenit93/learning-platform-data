# Adding at the Front, Adding at the Back, and Processing Order in Deque

## 1. The Two Ends of a Deque Are Two Distinct Operation Positions

`Deque` stands for double-ended queue. We can insert, examine, or remove elements at both the front and the back:

```text
front (first/head)                        back (last/tail)
       ↓                                      ↓
      [A,                 B,                  C]
```

In this article's diagrams, the front is on the left and the back is on the right. This is logical order, not a description of memory addresses or internal array layout.

Two primary insertion operations:

- `addFirst(e)`: puts e in as the new first element.
- `addLast(e)`: puts e in as the new last element.

Processing order does not depend solely on where elements are added. It also depends on **which end we remove elements from**. The same deque can be used as a FIFO queue or a LIFO stack by choosing the right pair of operations. See [Deque](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Deque.html).

## 2. Trace Step by Step Instead of Guessing the Final Order

Start with an empty deque:

| Step | Operation | State from front to back |
| --- | --- | --- |
| 0 | Initialize | `[]` |
| 1 | `addLast("A")` | `[A]` |
| 2 | `addLast("B")` | `[A, B]` |
| 3 | `addFirst("X")` | `[X, A, B]` |
| 4 | `addLast("C")` | `[X, A, B, C]` |

After step 4:

```text
peekFirst() → X
peekLast()  → C

If calling pollFirst() repeatedly: X, A, B, C
If calling pollLast() repeatedly : C, B, A, X
```

The two removal sequences above are two separate options starting from the same state, not running both consecutively on an already-emptied deque.

Notes:

- Adding at the front does not reverse the order of existing elements; X is simply placed before A.
- Adding at the back does not change the relative positions of A and B.
- Each removal takes that element out of the deque.
- `peekFirst()`/`peekLast()` only inspect; they do not shorten the deque.

If an algorithm both inserts and removes, record the state after each operation. Relying only on initial submission order easily leads to mistakes when `addFirst()` is involved.

## 3. Choosing Operation Pairs for FIFO or LIFO

Suppose A, B, C are inserted in sequence:

| How inserted | How removed | Removal order | Usage |
| --- | --- | --- | --- |
| `addLast` | `pollFirst` | A, B, C | Standard FIFO |
| `addFirst` | `pollLast` | A, B, C | FIFO with reversed representation direction |
| `addFirst` | `pollFirst` | C, B, A | LIFO at the front |
| `addLast` | `pollLast` | C, B, A | LIFO at the back |

Rule of thumb:

- **Insert at one end, remove from the opposite end**: preserves first-in, first-out order.
- **Insert and remove at the same end**: the newest element sits closest to the removal point, producing last-in, first-out.

In job-queue code, the `addLast/pollFirst` pair is usually easy to read because "new tasks go to the back, old tasks are taken from the front". In stack code, the names `push/pop` express intent directly.

Do not call a structure a "queue" and then mix operations at both ends arbitrarily. Define the insertion/removal policy right on the class that manages it.

## 4. Which Ends Do Short Names Correspond To?

`Deque` also inherits `Queue` names and supports stack names:

| Name | Equivalent on Deque |
| --- | --- |
| `add(e)` | `addLast(e)` |
| `offer(e)` | `offerLast(e)` |
| `remove()` | `removeFirst()` |
| `poll()` | `pollFirst()` |
| `element()` | `getFirst()` |
| `peek()` | `peekFirst()` |
| `push(e)` | `addFirst(e)` |
| `pop()` | `removeFirst()` |

A common mistake is thinking `push()` adds at the back because it "pushes another element in". In `Deque`, `push()` puts the element at the front.

The name `peek()` reads the front in both FIFO and LIFO usage. With standard FIFO, that is the oldest element still waiting; with a stack using `push`, that is the most recently pushed element.

Do not assume `remove(e)` removes the front: the overload accepting an object searches for and deletes a single occurrence of that element. When reading code, look at the full parameter list, not just the method name.

## 5. add and offer: Same Position, Different Ways to Report No Room Left

Besides `addFirst/addLast`, there are `offerFirst/offerLast`:

| Action | Exception-throwing form | Special-value form |
| --- | --- | --- |
| Insert at front | `addFirst(e)` | `offerFirst(e)` |
| Insert at back | `addLast(e)` | `offerLast(e)` |
| Remove from front | `removeFirst()` | `pollFirst()` |
| Remove from back | `removeLast()` | `pollLast()` |
| Examine front | `getFirst()` | `peekFirst()` |
| Examine back | `getLast()` | `peekLast()` |

For a capacity-bounded deque:

- `addFirst/addLast` throw `IllegalStateException` when unable to insert because it is full.
- `offerFirst/offerLast` return `false` when unable to insert immediately because it is full.
- `addFirst/addLast` have return type `void`; do not write `if (deque.addFirst(x))`.

When empty:

- `removeFirst/removeLast/getFirst/getLast` throw `NoSuchElementException`.
- `pollFirst/pollLast/peekFirst/peekLast` return `null`.

"Special-value form" does not mean every error is turned into `false`/`null`. For example, passing `null` into an implementation that forbids `null` can still throw `NullPointerException`.

`ArrayDeque` can grow capacity on demand and has no user-configured fixed capacity limit. `new ArrayDeque<>(2)` does not create a deque with at most two elements. The constructor argument requests an appropriate initial capacity, not a bounding policy. See [ArrayDeque](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ArrayDeque.html).

To demonstrate an explicit bound clearly, you can use `new LinkedBlockingDeque<>(2)`. The `offer` operations without a timeout parameter still return immediately based on current insertion availability; they do not automatically wait until space opens up. See [LinkedBlockingDeque](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/LinkedBlockingDeque.html).

## 6. Complete Java Program

The program uses Java 17+ and runs on a single thread, demonstrating:

1. Mixing front/back insertions.
2. Inspecting both ends without removing elements.
3. Removing in FIFO and LIFO order.
4. Pushing multiple urgent tasks to the front.
5. Offering into a capacity-bounded deque.

Save as `DequeEndOrderDemo.java`:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.concurrent.LinkedBlockingDeque;

public class DequeEndOrderDemo {
    static List<String> drainFirst(Deque<String> deque) {
        List<String> result = new ArrayList<>();
        String value;
        while ((value = deque.pollFirst()) != null) {
            result.add(value);
        }
        return result;
    }

    public static void main(String[] args) {
        Deque<String> mixed = new ArrayDeque<>();
        mixed.addLast("A");
        mixed.addLast("B");
        mixed.addFirst("X");
        mixed.addLast("C");
        System.out.println("mixed=" + mixed);
        System.out.println("ends=" + mixed.peekFirst() + "/" + mixed.peekLast());
        System.out.println("mixedDrain=" + drainFirst(mixed));
        System.out.println("emptyPoll=" + mixed.pollFirst());
        try {
            mixed.removeFirst();
        } catch (NoSuchElementException ex) {
            System.out.println("emptyRemove=NoSuchElementException");
        }

        Deque<String> fifo = new ArrayDeque<>();
        Deque<String> stack = new ArrayDeque<>();
        for (String value : List.of("A", "B", "C")) {
            fifo.addLast(value);
            stack.push(value);
        }
        System.out.println("fifo=" + drainFirst(fifo));
        System.out.println("lifo=" + drainFirst(stack));

        Deque<String> urgent =
                new ArrayDeque<>(List.of("normal-1", "normal-2"));
        urgent.addFirst("urgent-1");
        urgent.addFirst("urgent-2");
        System.out.println("urgentOrder=" + drainFirst(urgent));

        Deque<String> bounded = new LinkedBlockingDeque<>(2);
        System.out.println("offerLastA=" + bounded.offerLast("A"));
        System.out.println("offerFirstB=" + bounded.offerFirst("B"));
        System.out.println("offerLastC=" + bounded.offerLast("C"));
        System.out.println("bounded=" + bounded);
    }
}
```

Compile and run:

```shell
javac --release 17 -encoding UTF-8 DequeEndOrderDemo.java
java DequeEndOrderDemo
```

Expected output derived from the operations and API contracts:

```text
mixed=[X, A, B, C]
ends=X/C
mixedDrain=[X, A, B, C]
emptyPoll=null
emptyRemove=NoSuchElementException
fifo=[A, B, C]
lifo=[C, B, A]
urgentOrder=[urgent-2, urgent-1, normal-1, normal-2]
offerLastA=true
offerFirstB=true
offerLastC=false
bounded=[B, A]
```

The `drainFirst()` method empties the passed-in deque. It returns the removal order rather than creating a snapshot while keeping the source intact.

The loop stops on a `null` return from `pollFirst()`, which fits because the implementations used in the program do not allow `null`. Do not use this stopping pattern with a structure that permits `null` without defining what `null` means.

## 7. Why Do Newer Urgent Tasks Run Before Older Urgent Tasks?

Initial state:

```text
[normal-1, normal-2]
```

After `addFirst("urgent-1")`:

```text
[urgent-1, normal-1, normal-2]
```

After `addFirst("urgent-2")`:

```text
[urgent-2, urgent-1, normal-1, normal-2]
```

If removed from the front, `urgent-2` comes out before `urgent-1`. "Putting urgent tasks at the front" creates a last-in, first-out policy among tasks added at the front; it does not automatically preserve FIFO within the urgent group.

If the requirement is:

```text
all urgent tasks before normal tasks
yet within each group still in arrival order
```

then a different model/policy is needed, such as two FIFO queues and a group-selection rule. Simply renaming a variable or labeling a deque "priority" does not meet the requirement.

`Deque` also does not automatically sort by value, priority, or timestamp. It keeps the order produced by operations at the two ends.

If tasks are continually added at the front, tasks at the back may wait a long time under the processing policy. You need to consider the application's fairness requirements, not just whether insertions succeed.

## 8. Iteration Order Is Not Necessarily the Removal Order Selected by an Algorithm

When iterating with the regular iterator, a deque is viewed in order from front to back. `descendingIterator()` iterates in the opposite direction.

For example, with the same state `[X, A, B, C]`:

```text
iterator()           : X, A, B, C
descendingIterator() : C, B, A, X
```

Iteration does not remove elements by itself. The program's execution order also depends on the removal operation it uses:

- If a worker repeatedly calls `pollFirst()`, removal proceeds from the front.
- If a worker repeatedly calls `pollLast()`, removal proceeds from the back.
- If modifying the structure while iterating, you must follow the iterator and implementation contracts rather than assuming the iterator is an immutable task list.

In the sample program, printing `ArrayDeque` helps observe element order, while `drainFirst()` demonstrates removal order. When writing tests, compare lists of elements in the expected order rather than inferring from an index in an internal array.

Do not assume every `Deque` has an element-by-element `equals()` like `List`. When you need to verify contents/order, you can copy elements into a `List` in the chosen traversal direction.

## 9. When Multiple Threads Share a Deque, an Additional Concurrency Contract Is Required

`Deque` is only an interface type; it does not promise that every implementation is safe when modified concurrently by multiple threads.

The `ArrayDeque` in the example must not be used concurrently by multiple threads without protection. Switching to a concurrent implementation still does not make an arbitrary sequence of operations atomic.

Illustrative idea:

```java
if (!deque.isEmpty()) {
    String job = deque.removeFirst();
}
```

If another thread removes the last element between those two operations, the earlier condition is no longer true. Under an appropriate contract, a single `pollFirst()` followed by handling `null` usually expresses "try to take" directly.

If you need to wait for an element or wait for space, see the blocking/timed operations on `BlockingDeque` and timeout/interruption policies. Do not call an indefinite wait operation on a thread that is not allowed to block.

Completion order across multiple workers also differs from removal order: a task taken earlier may finish later because it takes longer. `Deque` determines element access order by operation, not business completion timestamps.

## 10. Common Pitfalls

| Pitfall | Correct understanding |
| --- | --- |
| `addFirst` always makes the whole deque FIFO | FIFO also depends on the removal end |
| `push` adds at the back | `push` is equivalent to `addFirst` |
| `add` and `addFirst` are the same | `add` is equivalent to `addLast` |
| `peek` removes the element | `peek` only examines |
| `pollLast` still takes the oldest element | Depends on insertion; adding at back and removing at back is LIFO |
| `ArrayDeque(2)` holds at most 2 elements | It is not a capacity limit |
| `offer` always returns `false` for any error | `false` reports inability to insert immediately due to bounds; element errors can still throw |
| Two `addFirst` calls for urgent tasks preserve arrival order | The later front-added task precedes the earlier front-added task |
| Removal order is always completion order | Tasks after removal have different processing times |
| Having the `Deque` interface makes it thread-safe automatically | Must pick an appropriate implementation and synchronization mechanism |

Exercises:

1. Starting from an empty deque, run `addFirst(A)`, `addLast(B)`, `addFirst(C)`, `pollLast()`. Write down the state after each step.
2. Change FIFO in the program to `addFirst/pollLast`. Why is the removal order still A, B, C?
3. Change the stack to `addLast/pollLast`. Which insertion and removal operations both need to change?
4. With a deque of capacity 2 currently holding `[B, A]`, remove from the back and then call `offerLast(C)`. What is the new state?
5. Design a rule that preserves separate FIFO order for urgent and normal tasks. Why is a sequence of `addFirst` calls insufficient?

When reading or writing an algorithm that uses `Deque`, state two choices explicitly: **where elements are inserted, and where they are removed**. From those two choices, you can deduce processing order instead of relying on variable names or intuition about "front" and "back".
