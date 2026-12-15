# Designing Queues and Stacks with ArrayDeque in Java

## 1. Problem Statement and Practice Goals

When processing work in **first-come, first-served order**, we need a **queue (FIFO)**. When we want to retrieve the **most recently added** element, we need a **stack (LIFO)**. Java provides the `java.util.ArrayDeque<E>` class implementing the `Deque<E>` (double-ended queue) interface: it supports operations at both the front and the back, so a single implementation can serve both roles.

This lesson is a **Java hands-on exercise**. Specific goals:

1. Declare the proper interface `Queue<E>` when the application only needs FIFO and `Deque<E>` when a stack or both ends are needed.
2. Use `offer/poll/peek` for FIFO design and `push/pop/peek` for LIFO design.
3. Handle empty queues/stacks, exceptions, and the rule prohibiting `null` insertion.
4. Understand that `ArrayDeque` is a resizable array, not a capacity-bounded queue.
5. Evaluate time complexity, iterators, and operations at both ends.
6. Apply it to BFS, DFS, balanced parentheses checking, and sliding-window maximum.
7. Build undo/redo history using two stacks, avoiding redo bugs after creating a new branch.
8. Build a **single-threaded** bounded queue, then compare it with `LinkedBlockingDeque` when multiple threads are involved.
9. Compile and run **three complete Java 17+ programs** with verified assertions and stdout.

The `ArrayDeque`, `Deque`, and `Queue` APIs have existed for a long time, yet they **remain supported in Java 17–26**. This is current knowledge and does not rely on legacy mechanisms. The `Deque` Javadoc recommends using this interface instead of the old-style `Stack` class in new LIFO code. That does **not** mean the `Stack` class has been removed from the JDK.

## 2. How Do FIFO and LIFO Differ?

A deque has two ends:

~~~text
                FRONT / HEAD                  BACK / TAIL
                     |                             |
                     v                             v
                  +----+----+----+----+----+----+
                  | A  | B  | C  | D  | E  | F  |
                  +----+----+----+----+----+----+
                     ^                             ^
                pollFirst()                  offerLast(x)
                addFirst(x)                  pollLast()
~~~

The diagram illustrates **logical order**. You do not need to know internal array indices or wrap-around positions to use the API.

**FIFO — First In, First Out:**

~~~text
offer("A")  -> [A]
offer("B")  -> [A, B]
offer("C")  -> [A, B, C]
peek()      -> A       deque is still [A, B, C]
poll()      -> A       deque becomes [B, C]
poll()      -> B       deque becomes [C]
poll()      -> C       deque becomes []
poll()      -> null    no elements remaining
~~~

Elements are inserted at the **back** and removed from the **front**.

**LIFO — Last In, First Out:**

~~~text
push("save1") -> [save1]
push("save2") -> [save2, save1]
push("save3") -> [save3, save2, save1]
peek()        -> save3    does not remove
pop()         -> save3    [save2, save1] remains
pop()         -> save2    [save1] remains
pop()         -> save1    [] remains
~~~

Elements are **pushed at the front** and also **popped from the front**, so the last element in comes out first. The same `peek()` method reads the **head of the deque**, which when used as FIFO is the oldest waiting element, and when used as LIFO is the most recently pushed element.

### 2.1. Three Interfaces/Classes to Distinguish

~~~java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Queue;

Queue<String> pending = new ArrayDeque<>();
Deque<String> undo = new ArrayDeque<>();
~~~

This is a **declaration snippet**; standalone source files with `main` appear later.

- `Queue<E>` defines FIFO enqueue/dequeue/inspect operations.
- `Deque<E>` extends `Queue<E>` and provides additional head/tail methods and stack operations.
- `ArrayDeque<E>` is a resizable-array-based implementation that is not thread-safe and does not accept `null`.
- Typing variables with the interface is generally better than coupling callers tightly to the `ArrayDeque` class, making it easier to swap implementations if bounded or concurrent behavior is needed.

## 3. Complete FIFO Method Table

| Need | API to use when "empty/cannot add" is a normal state | API that throws an exception in the corresponding situation |
| --- | --- | --- |
| Add an element to the back | `offer(e)` → boolean | `add(e)` |
| Retrieve/remove the head element | `poll()` → null when empty | `remove()` → `NoSuchElementException` when empty |
| Inspect the head element without removing | `peek()` → null when empty | `element()` → `NoSuchElementException` when empty |
| Add directly to the tail of the deque | `offerLast(e)` | `addLast(e)` |
| Retrieve from the head of the deque | `pollFirst()` | `removeFirst()` |
| Inspect the head of the deque | `peekFirst()` | `getFirst()` |

For a `Deque`, the equivalent pairs are: `offer(e)==offerLast(e)` in position, `poll()==pollFirst()`, `peek()==peekFirst()`, `remove()==removeFirst()`, and `element()==getFirst()`.

~~~java
Queue<String> queue = new ArrayDeque<>();
queue.offer("ticket-1");
queue.offer("ticket-2");

System.out.println(queue.peek()); // ticket-1
System.out.println(queue.poll()); // ticket-1
System.out.println(queue.poll()); // ticket-2
System.out.println(queue.poll()); // null
~~~

This is a snippet that operates inside a Java method, not a standalone file. When the queue is empty, `poll()` returns `null`; there is no need to try/catch `NoSuchElementException` if empty is an expected situation.

### 3.1. `offer` Differs from `add` in Contract

The `Queue` interface has both because capacity-bounded queues exist. When immediate insertion fails because space is full:

- `offer(e)` can return `false`.
- `add(e)` can throw `IllegalStateException`.

However, `ArrayDeque` has **no hard maximum capacity** from its constructor; it grows its backing storage as needed. Therefore, for a valid element, `offer` on `ArrayDeque` is not a backpressure mechanism and will not return `false` merely because the initial capacity is reached. If memory allocation fails, the behavior may be a resource error rather than a designed queue limit.

### 3.2. `remove()` and `remove(Object)` Are Two Different Operations

~~~java
Queue<String> queue = new ArrayDeque<>();
queue.offer("A");
queue.offer("B");

queue.remove();       // Retrieves/removes A at the head.
queue.remove("B");    // Searches for B in the middle/end and removes it if present.
~~~

The no-argument `remove()` method operates on the **head**; `remove(Object)` searches by `equals` and can take O(n). Do not equate the two overloads when analyzing performance.

## 4. LIFO Method Table

Declaration:

~~~java
Deque<Integer> stack = new ArrayDeque<>();
stack.push(10);
stack.push(20);
stack.push(30);
~~~

Operations:

| Task | Method | Deque Equivalent | When Empty |
| --- | --- | --- | --- |
| Push onto top | `push(e)` | `addFirst(e)` | Valid element is inserted |
| Pop top | `pop()` | `removeFirst()` | Throws `NoSuchElementException` |
| Peek top | `peek()` | `peekFirst()` | Returns null |
| Pop top without throwing | `pollFirst()` | `poll()` | Returns null |
| Peek top, empty is error | `getFirst()` | `element()` | Throws `NoSuchElementException` |

In the example, successive calls to `stack.pop()` return 30, 20, 10. Calling `stack.peek()` before popping returns 30 without decreasing `size()`.

**Design rule:** If you are using a deque as a stack, do not arbitrarily insert with `offerLast` and still expect LIFO order. Maintain a consistent "stack top": `push/pop` at the head.

### 4.1. `isEmpty` and Popping Elements

In single-threaded code:

~~~java
if (!stack.isEmpty()) {
    Integer next = stack.pop();
    System.out.println(next);
}
~~~

If the stack can be modified by another thread, the `isEmpty` followed by `pop` sequence is not atomic. More importantly, `ArrayDeque` itself is **not thread-safe**, so it must not be shared unsynchronized across threads. Concurrent solutions are explained in a later section.

## 5. Two-Ended Deque: Why Is It Not Always Just a Queue or Stack?

`Deque` can do more than FIFO/LIFO:

| Operation | Front | Back |
| --- | --- | --- |
| Insert | `addFirst(e)` / `offerFirst(e)` | `addLast(e)` / `offerLast(e)` |
| Remove/get and return null if empty | `pollFirst()` | `pollLast()` |
| Remove/get, throw if empty | `removeFirst()` | `removeLast()` |
| Inspect, return null if empty | `peekFirst()` | `peekLast()` |
| Inspect, throw if empty | `getFirst()` | `getLast()` |

~~~java
Deque<Integer> deque = new ArrayDeque<>();
deque.addFirst(1);
deque.addLast(2);
deque.addFirst(0);
deque.addLast(3);

System.out.println(deque);           // [0, 1, 2, 3]
System.out.println(deque.peekFirst()); // 0
System.out.println(deque.peekLast());  // 3
System.out.println(deque.pollFirst()); // 0
System.out.println(deque.pollLast());  // 3
System.out.println(deque);           // [1, 2]
~~~

The default iteration order is **front → back**. When you need to iterate in reverse, use `descendingIterator()`:

~~~java
Deque<String> values = new ArrayDeque<>(
        java.util.List.of("A", "B", "C"));
java.util.Iterator<String> it = values.descendingIterator();
while (it.hasNext()) {
    System.out.println(it.next()); // C, B, A (one per line).
}
~~~

`ArrayDeque` is not a `List`: it has no indexed `get(i)` or `set(i,value)` for random access. If the problem primarily needs position `i`, choose an appropriate structure such as `ArrayList`.

## 6. Empty, Null, and Exceptions — Important Contracts

`ArrayDeque` **forbids null insertion**:

~~~java
Deque<String> d = new ArrayDeque<>();
d.offer(null); // NullPointerException.
~~~

The practical reason: many `Deque` APIs return `null` to indicate **no element present**. If `null` were also a valid element, code could not distinguish "retrieved a null" from "deque is empty" via `poll` or `peek`.

| Scenario | Result |
| --- | --- |
| `new ArrayDeque<String>().peek()` | null |
| `new ArrayDeque<String>().poll()` | null |
| `new ArrayDeque<String>().peekFirst()` | null |
| `new ArrayDeque<String>().pollLast()` | null |
| `new ArrayDeque<String>().remove()` | `NoSuchElementException` |
| `new ArrayDeque<String>().pop()` | `NoSuchElementException` |
| `new ArrayDeque<String>().offer(null)` | `NullPointerException` |
| `new ArrayDeque<String>().push(null)` | `NullPointerException` |

If you need a "poison pill" to signal a consumer to stop, use an explicit typed event/command object, not `null`. If empty is a normal condition, use `poll`/`peek`. If empty represents an algorithmic bug, `pop`/`remove` helps fail fast.

### 6.1. Do Not Turn an Empty Error into a Fake Value

Anti-pattern example:

~~~java
int next = 0;
try {
    next = stack.pop();
} catch (java.util.NoSuchElementException ignored) {
    // Wrong if 0 is a real business value.
}
~~~

This snippet demonstrates code **not to use**. An empty queue does not mean a numeric result of 0; define an explicit state or let the exception expose the logic bug.

## 7. Initial Capacity Is Not Maximum Capacity

~~~java
ArrayDeque<Integer> deque = new ArrayDeque<>(2);
for (int i = 0; i < 128; i++) {
    deque.offerLast(i);
}
System.out.println(deque.size()); // 128
~~~

With `new ArrayDeque<>(2)`, the parameter `2` is only an **initial capacity hint**, not a limit of 2 elements. `ArrayDeque` expands its backing array as needed up to memory limits. Therefore:

- Do not use the constructor capacity to enforce "accept at most N jobs".
- Do not rely on a specific growth factor or exact internal array length of a particular JDK release.
- Do not assume `offerLast` returns `false` when the queue is full, because `ArrayDeque` has no fixed logical bound.
- There is no public `ensureCapacity` method like on `ArrayList`.
- If a producer is too fast and there is no consumer/backpressure, memory can grow unboundedly.

To build a bounded single-threaded queue, check the size before inserting and wrap it behind an interface. For a bounded multi-threaded queue, use `ArrayBlockingQueue` or `LinkedBlockingDeque` depending on whether you need FIFO or both ends.

## 8. Costs and Memory Characteristics

`ArrayDeque` is a resizable-array deque; **most add/remove/inspect operations at the head/tail** have amortized O(1) cost. A resize of O(n) may occur occasionally, but amortized over a sequence of operations it averages O(1).

| Operation | Typical Cost | Explanation |
| --- | --- | --- |
| `offerLast / addLast` | O(1) amortized | May resize |
| `offerFirst / addFirst / push` | O(1) amortized | Head insertion |
| `pollFirst / removeFirst / pop` | O(1) | Head removal |
| `pollLast / removeLast` | O(1) | Tail removal |
| `peekFirst / peekLast` | O(1) | Inspection only |
| `size / isEmpty` | O(1) | No scan required |
| `contains(value)` | O(n) | Linear search |
| `removeFirstOccurrence / removeLastOccurrence` | O(n) | Search and shift as needed |
| `remove(Object)` | O(n) | Not the same as `remove()` |
| Iterate all elements | O(n) | N elements |
| `Iterator.remove` | Can be O(n) | Removing at a non-endpoint position |
| Bulk operations | Can be O(n) or more depending on input | Evaluate each operation individually |
| Index-based `get(i)` | No API | Choose a `List` if needed |

`ArrayDeque` generally has better locality than linked nodes, and the Javadoc notes that it **tends to be faster than `Stack` when used as a stack, and faster than `LinkedList` when used as a queue**, though that is not an absolute performance guarantee. Benchmark for your JDK, sizes, memory pressure, access patterns, and GC before optimizing for production.

`ArrayDeque` uses an internal array and circular indexing by implementation; application code **must not depend on** private head/tail indices or capacity growth details. `clear()` removes logical elements, but should not be treated as a promise to shrink the backing array back to the initial capacity.

## 9. Iterators, Equality, and Avoiding Fail-Fast as Concurrency Control

~~~java
Deque<String> colors = new ArrayDeque<>(
        java.util.List.of("red", "green", "blue"));
java.util.Iterator<String> it = colors.iterator();
while (it.hasNext()) {
    if ("green".equals(it.next())) {
        it.remove();
    }
}
// colors is [red, blue].
~~~

`Iterator.remove()` removes the element most recently returned by the iterator during a valid traversal. Avoid modifying `colors.remove(...)` directly inside a running `for-each` loop; the iterator may detect concurrent structural modification and throw `ConcurrentModificationException`.

**Warning:** Fail-fast is **best effort**. It is not guaranteed under unsynchronized concurrent modification and is not an "automatic lock." Never use the **absence** of `ConcurrentModificationException` as proof that code is thread-safe.

### 9.1. Comparing Two Deques with the Same Contents

Do not write:

~~~java
boolean same = new ArrayDeque<>(java.util.List.of(1, 2))
        .equals(new ArrayDeque<>(java.util.List.of(1, 2)));
~~~

and expect `same==true` under `List.equals` semantics. `ArrayDeque` does not provide element-wise sequence equality by default; the `Deque` Javadoc notes that implementations typically inherit identity-based `equals`/`hashCode` from `Object`. When you need to compare contents in order, take a snapshot:

~~~java
boolean sameContents =
        java.util.List.copyOf(left).equals(
                java.util.List.copyOf(right));
~~~

This is a snippet; `left` and `right` are deques without `null`. For concurrent queues, use an appropriate snapshot policy/consistency model rather than assuming snapshot reads have transaction isolation.

## 10. Runnable Example #1: Basic Operations and Bounds

### 10.1. Testing Goals

`ArrayDequeWorkshop.java` self-verifies FIFO, LIFO, both ends, empty/exception behavior, `null` handling, capacity growth, `iterator.remove`, and equality semantics. All assertions execute for real; it does not just print PASS text without checking.

### 10.2. Complete Source: ArrayDequeWorkshop.java

~~~java
import java.util.*;

public class ArrayDequeWorkshop {
    static void check(boolean b) {
        if (!b) throw new AssertionError();
    }

    public static void main(String[] args) {
        Queue<String> q = new ArrayDeque<>();
        q.offer("A"); q.offer("B"); q.offer("C");
        check(List.copyOf(q).equals(List.of("A", "B", "C")));
        System.out.println("FIFO before: " + List.copyOf(q));

        check("A".equals(q.peek()) && q.size() == 3);
        System.out.println("FIFO peek: " + q.peek());

        check("A".equals(q.poll()));
        System.out.println("FIFO after poll: " + List.copyOf(q));

        List<String> out = new ArrayList<>();
        while (!q.isEmpty()) out.add(q.poll());
        check(out.equals(List.of("B", "C")));
        System.out.println("FIFO drained: " + out);

        check(q.peek() == null && q.poll() == null);
        System.out.println("FIFO empty peek/poll null: true");

        try {
            q.remove();
            throw new AssertionError();
        } catch (NoSuchElementException expected) {
            System.out.println("FIFO empty remove throws: true");
        }

        Deque<String> stack = new ArrayDeque<>();
        stack.push("save1"); stack.push("save2"); stack.push("save3");
        check(List.copyOf(stack).equals(
                List.of("save3", "save2", "save1")));
        System.out.println("LIFO top to bottom: " + List.copyOf(stack));

        check("save3".equals(stack.peek()) && stack.size() == 3);
        System.out.println("LIFO peek: " + stack.peek());

        List<String> popped = new ArrayList<>();
        while (!stack.isEmpty()) popped.add(stack.pop());
        check(popped.equals(List.of("save3", "save2", "save1")));
        System.out.println("LIFO pops: " + popped);

        try {
            stack.pop();
            throw new AssertionError();
        } catch (NoSuchElementException expected) {
            System.out.println("LIFO empty pop throws: true");
        }

        Deque<Integer> d = new ArrayDeque<>();
        d.addFirst(1); d.addLast(2); d.addFirst(0); d.addLast(3);
        check(List.copyOf(d).equals(List.of(0, 1, 2, 3)));
        System.out.println("DEQUE front to back: " + List.copyOf(d));

        check(d.peekFirst() == 0 && d.peekLast() == 3);
        System.out.println("DEQUE ends: 0,3");

        List<Integer> reversed = new ArrayList<>();
        Iterator<Integer> desc = d.descendingIterator();
        while (desc.hasNext()) reversed.add(desc.next());
        check(reversed.equals(List.of(3, 2, 1, 0)));
        System.out.println("DEQUE descending: " + reversed);

        check(d.pollFirst() == 0 && d.pollLast() == 3);
        check(List.copyOf(d).equals(List.of(1, 2)));
        System.out.println("DEQUE after ends removed: " + List.copyOf(d));

        try {
            new ArrayDeque<String>().offer(null);
            throw new AssertionError();
        } catch (NullPointerException expected) {
            System.out.println("NULL insertion rejected: true");
        }

        ArrayDeque<Integer> growth = new ArrayDeque<>(2);
        for (int i = 0; i < 128; i++) growth.offerLast(i);
        check(growth.size() == 128
                && growth.peekFirst() == 0 && growth.peekLast() == 127);
        System.out.println("INITIAL CAPACITY 2 grows to size: "
                + growth.size());

        Deque<String> colors =
                new ArrayDeque<>(List.of("red", "green", "blue"));
        Iterator<String> it = colors.iterator();
        while (it.hasNext()) {
            if ("green".equals(it.next())) it.remove();
        }
        check(List.copyOf(colors).equals(List.of("red", "blue")));
        System.out.println("ITERATOR remove green: "
                + List.copyOf(colors));

        check(!new ArrayDeque<>(List.of(1, 2))
                .equals(new ArrayDeque<>(List.of(1, 2))));
        System.out.println("DEQUE equals is not List value equality: true");
        System.out.println("ALL ArrayDeque assertions passed: true");
    }
}
~~~

### 10.3. Compile and Verified Stdout

~~~sh
javac --release 17 ArrayDequeWorkshop.java
java ArrayDequeWorkshop
~~~

Run on JDK 24, compiled with Java 17 source compatibility. Stdout **exactly 19 lines**:

~~~text
FIFO before: [A, B, C]
FIFO peek: A
FIFO after poll: [B, C]
FIFO drained: [B, C]
FIFO empty peek/poll null: true
FIFO empty remove throws: true
LIFO top to bottom: [save3, save2, save1]
LIFO peek: save3
LIFO pops: [save3, save2, save1]
LIFO empty pop throws: true
DEQUE front to back: [0, 1, 2, 3]
DEQUE ends: 0,3
DEQUE descending: [3, 2, 1, 0]
DEQUE after ends removed: [1, 2]
NULL insertion rejected: true
INITIAL CAPACITY 2 grows to size: 128
ITERATOR remove green: [red, blue]
DEQUE equals is not List value equality: true
ALL ArrayDeque assertions passed: true
~~~

### 10.4. Analysis

- `List.copyOf(q)` creates a snapshot in iterator order for easy comparison. Do not mistake `ArrayDeque` for a `List`.
- `peek()` does not remove, whereas `poll()` and `pop()` do remove.
- `poll()` on empty returns `null`; `remove()` and `pop()` on empty throw an exception.
- `descendingIterator()` iterates tail→head, while `for-each` iterates head→tail.
- `new ArrayDeque<>(2)` still holds 128 values: **capacity hint differs from hard capacity**.
- Removing via `iterator.remove` within the same iterator is valid under single-threaded conditions.
- Two `ArrayDeque` instances with the same data are not value-equal by default like `List`.

## 11. BFS: Using a Queue for Level-Order Graph Traversal

For an unweighted graph, BFS finds the minimum number of edges from the source to each reachable vertex. In Java:

~~~java
Queue<Integer> queue = new ArrayDeque<>();
queue.offer(start);
seen[start] = true;
while (!queue.isEmpty()) {
    int u = queue.remove();
    for (int v : adjacency.get(u)) {
        if (!seen[v]) {
            seen[v] = true;
            parent[v] = u;
            queue.offer(v);
        }
    }
}
~~~

This is a graph traversal snippet, assuming `start`, `seen`, `parent`, and `adjacency` are declared. Mark `seen[v]` **when enqueuing** to avoid inserting the same vertex multiple times. With an adjacency list, BFS runs in O(V+E).

Exercise graph:

~~~text
0: [1, 2]
1: [3, 4]
2: [5]
3: [6]
4: [6]
5: [7]
6: [7]
7: []
~~~

Starting from 0, the BFS order is `[0,1,2,3,4,5,6,7]` following the declared adjacency order. The shortest path by edge count from 0 to 7 is `[0,2,5,7]`, 3 edges.

**Limitation:** Edge-count BFS does not solve weighted shortest paths on its own. If edges have weights, choose the appropriate algorithm (Dijkstra for nonnegative weights, etc.).

## 12. DFS: Using a Stack to Explore Deeply Along a Branch

Iterative DFS uses LIFO:

~~~java
Deque<Integer> stack = new ArrayDeque<>();
stack.push(start);
while (!stack.isEmpty()) {
    int u = stack.pop();
    if (seen[u]) continue;
    seen[u] = true;

    for (int i = adjacency.get(u).size() - 1; i >= 0; i--) {
        int v = adjacency.get(u).get(i);
        if (!seen[v]) stack.push(v);
    }
}
~~~

Because the stack retrieves the **last** pushed element first, pushing neighbors in **reverse order** ensures the first neighbor in the adjacency list is processed first.

The full example marks vertices visited **when popping**. Therefore, the same vertex may appear in the stack multiple times before being marked; the line `if(seen[u]) continue` is an essential guard against duplicate processing. There is a variant that marks on push, though the DFS order may differ; choose your semantics explicitly.

In the graph from the previous section, the DFS order from 0 is `[0,1,3,6,7,4,2,5]` with the example implementation. DFS does not guarantee a shortest path like BFS.

## 13. Balanced Parentheses Checking with a Stack

A very intuitive stack application:

- Opening `(`, `[`, `{`: `stack.push(c)`.
- Closing `)`, `]`, `}`: if empty, the expression is invalid; otherwise, pop and check that the type matches.
- At the end: the stack must be empty.

| String | Valid? | Reason |
| --- | --- | --- |
| `a{b[c](d)}` | true | Properly nested bracket pairs |
| `([)]` | false | Closed in wrong order |
| `(()` | false | Unclosed opening bracket remains |
| `)()` | false | Closing bracket when stack is empty |

This parser **only inspects bracket characters**. It ignores all other characters and does not handle strings/comments/escapes according to Java syntax. To parse real Java source, use a proper grammar-based lexer/parser.

## 14. Sliding-Window Maximum: Using a Deque to Achieve O(n)

For the sequence `[1,3,-1,-3,5,3,6,7]` and window `width=3`, the consecutive maxima are `[3,3,5,5,6,7]`.

Store **indices** in the deque, not just raw values:

1. Remove from the **front** indices that have left the window: `index <= i - width`.
2. Remove from the **back** indices whose value is `<= current`: because the newer element is always better than or equal to them in every future window.
3. Append `i` to the back.
4. Once `width` elements are covered, read the maximum from `numbers[deque.peekFirst()]`.

~~~java
Deque<Integer> indices = new ArrayDeque<>();
for (int i = 0; i < numbers.length; i++) {
    while (!indices.isEmpty()
            && indices.peekFirst() <= i - width) {
        indices.removeFirst();
    }
    while (!indices.isEmpty()
            && numbers[indices.peekLast()] <= numbers[i]) {
        indices.removeLast();
    }
    indices.addLast(i);
    if (i >= width - 1) {
        maxima.add(numbers[indices.peekFirst()]);
    }
}
~~~

This snippet requires valid `numbers`, `width`, and `maxima`. The full code in Section 15 validates `width`. Because each index enters the deque **once** and leaves at most **once**, the algorithm runs in O(n); rescanning all `k` elements per window easily degrades to O(nk).

## 15. Complete Program #2: BFS, DFS, Brackets, and Sliding Window

### 15.1. Source: DequeAlgorithmsDemo.java

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Deque;
import java.util.List;
import java.util.Queue;

public final class DequeAlgorithmsDemo {
    private static final List<List<Integer>> GRAPH = List.of(
        List.of(1, 2),
        List.of(3, 4),
        List.of(5),
        List.of(6),
        List.of(6),
        List.of(7),
        List.of(7),
        List.of()
    );

    private static void check(boolean okay, String message) {
        if (!okay) throw new AssertionError(message);
    }

    private static List<Integer> bfsOrder(int start, int[] parent) {
        Arrays.fill(parent, -1);
        boolean[] seen = new boolean[GRAPH.size()];
        Queue<Integer> queue = new ArrayDeque<>();
        queue.offer(start);
        seen[start] = true;
        List<Integer> order = new ArrayList<>();
        while (!queue.isEmpty()) {
            int u = queue.remove();
            order.add(u);
            for (int v : GRAPH.get(u)) {
                if (!seen[v]) {
                    seen[v] = true;
                    parent[v] = u;
                    queue.offer(v);
                }
            }
        }
        return order;
    }

    private static List<Integer> pathTo(int[] parent, int target) {
        List<Integer> reversed = new ArrayList<>();
        for (int at = target; at != -1; at = parent[at]) {
            reversed.add(at);
        }
        Collections.reverse(reversed);
        return reversed;
    }

    private static List<Integer> dfsOrder(int start) {
        boolean[] seen = new boolean[GRAPH.size()];
        Deque<Integer> stack = new ArrayDeque<>();
        List<Integer> order = new ArrayList<>();
        stack.push(start);
        while (!stack.isEmpty()) {
            int u = stack.pop();
            if (seen[u]) continue;
            seen[u] = true;
            order.add(u);
            List<Integer> next = GRAPH.get(u);
            for (int i = next.size() - 1; i >= 0; i--) {
                int v = next.get(i);
                if (!seen[v]) stack.push(v);
            }
        }
        return order;
    }

    private static boolean balanced(String input) {
        Deque<Character> stack = new ArrayDeque<>();
        for (char c : input.toCharArray()) {
            if (c == '(' || c == '[' || c == '{') {
                stack.push(c);
            } else if (c == ')' || c == ']' || c == '}') {
                if (stack.isEmpty()) return false;
                char open = stack.pop();
                boolean pair = (open == '(' && c == ')')
                        || (open == '[' && c == ']')
                        || (open == '{' && c == '}');
                if (!pair) return false;
            }
        }
        return stack.isEmpty();
    }

    private static List<Integer> windowMax(int[] numbers, int width) {
        if (width <= 0 || width > numbers.length) {
            throw new IllegalArgumentException("Invalid window");
        }
        Deque<Integer> candidates = new ArrayDeque<>();
        List<Integer> maxima = new ArrayList<>();
        for (int i = 0; i < numbers.length; i++) {
            while (!candidates.isEmpty()
                    && candidates.peekFirst() <= i - width) {
                candidates.removeFirst();
            }
            while (!candidates.isEmpty()
                    && numbers[candidates.peekLast()] <= numbers[i]) {
                candidates.removeLast();
            }
            candidates.addLast(i);
            if (i >= width - 1) {
                maxima.add(numbers[candidates.peekFirst()]);
            }
        }
        return maxima;
    }

    public static void main(String[] args) {
        int[] parent = new int[GRAPH.size()];
        List<Integer> bfs = bfsOrder(0, parent);
        check(bfs.equals(List.of(0, 1, 2, 3, 4, 5, 6, 7)), "BFS order");
        System.out.println("BFS FIFO order: " + bfs);
        List<Integer> shortest = pathTo(parent, 7);
        check(shortest.equals(List.of(0, 2, 5, 7)), "BFS shortest path");
        System.out.println("BFS shortest path 0->7: " + shortest);
        System.out.println("BFS path edge count: " + (shortest.size() - 1));

        List<Integer> dfs = dfsOrder(0);
        check(dfs.equals(List.of(0, 1, 3, 6, 7, 4, 2, 5)), "DFS order");
        System.out.println("DFS LIFO order: " + dfs);

        check(balanced("a{b[c](d)}"), "valid brackets");
        check(!balanced("([)]"), "crossed brackets");
        check(!balanced("(()"), "unmatched opener");
        check(!balanced(")()"), "unmatched closer");
        System.out.println("BRACKETS a{b[c](d)}: true");
        System.out.println("BRACKETS ([)]: false");
        System.out.println("BRACKETS ((): false");
        System.out.println("BRACKETS )(): false");

        int[] data = {1, 3, -1, -3, 5, 3, 6, 7};
        List<Integer> max = windowMax(data, 3);
        check(max.equals(List.of(3, 3, 5, 5, 6, 7)),
                "window maxima");
        System.out.println("SLIDING MAX k=3: " + max);
        boolean rejected = false;
        try {
            windowMax(data, 0);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected, "invalid window accepted");
        System.out.println("SLIDING MAX invalid width rejected: true");
        System.out.println("ALL algorithm assertions passed: true");
    }
}
~~~

### 15.2. Compile and Output

~~~sh
javac --release 17 DequeAlgorithmsDemo.java
java DequeAlgorithmsDemo
~~~

**Exact stdout verified on JDK 24 — 11 lines:**

~~~text
BFS FIFO order: [0, 1, 2, 3, 4, 5, 6, 7]
BFS shortest path 0->7: [0, 2, 5, 7]
BFS path edge count: 3
DFS LIFO order: [0, 1, 3, 6, 7, 4, 2, 5]
BRACKETS a{b[c](d)}: true
BRACKETS ([)]: false
BRACKETS ((): false
BRACKETS )(): false
SLIDING MAX k=3: [3, 3, 5, 5, 6, 7]
SLIDING MAX invalid width rejected: true
ALL algorithm assertions passed: true
~~~

### 15.3. Notes for Extension

- The BFS path in the demo is valid because the target is reachable; for an unreachable target, check `seen[target]` before backtracking `parent`.
- DFS iteration order depends on adjacency order and the visited-marking strategy; there is no single "unique DFS order" across all implementations.
- For graphs with cycles, do not omit the visited guard, or it may loop infinitely.
- Balanced brackets in the demo do not understand escape sequences or strings/comments.
- Window maximum rejects `width=0` or `width` greater than the number of elements with `IllegalArgumentException`. When designing a library, document behavior for empty input and `k=0`.

## 16. Undo/Redo Using Two ArrayDeque Stacks

A simple editor stores `current` state and two history stacks:

- `undo`: previous states, with the top being the state to revert to.
- `redo`: newer states that were undone, with the top being the state that can be reapplied.
- When **applying a new edit** after an undo, you **must clear `redo`** so you cannot jump back into an obsolete history branch.

Example:

~~~text
current = "";   undo=[]          redo=[]
apply("A")      undo=[""]        current="A"   redo=[]
apply("AB")     undo=["A",""]    current="AB"  redo=[]
undo()          undo=[""]        current="A"   redo=["AB"]
redo()          undo=["A",""]    current="AB"  redo=[]
undo()          undo=[""]        current="A"   redo=["AB"]
apply("AX")     undo=["A",""]    current="AX"  redo=[]  (new branch)
~~~

Operations:

~~~java
void apply(String next) {
    Objects.requireNonNull(next);
    if (!text.equals(next)) {
        undo.push(text);
        text = next;
        redo.clear();
    }
}

boolean undo() {
    if (undo.isEmpty()) return false;
    redo.push(text);
    text = undo.pop();
    return true;
}

boolean redo() {
    if (redo.isEmpty()) return false;
    undo.push(text);
    text = redo.pop();
    return true;
}
~~~

These are **snippets** inside a class with fields `text`, `undo`, and `redo`. The complete program includes this class in Section 19.

**Design point:** When undo/redo cannot proceed, returning `false` fits normal UI behavior. Throwing an exception is unnecessary. When `apply` receives the same state as the current one, avoid creating a meaningless history entry.

### 16.1. Limitations of Storing Snapshots

For small strings, storing full state is easy to teach. For huge documents, history snapshots can consume significant memory. Production systems may store diffs/commands, checkpoints, step limits, and separate transaction/authorization semantics. `ArrayDeque` only provides LIFO; it **does not automatically roll back database, file, or network side effects**.

## 17. Manual Bounded Queue for Single-Threaded Applications

`new ArrayDeque<>(2)` does not enforce a max of 2. To enforce a self-managed hard bound in a single-threaded app:

~~~java
final class SingleThreadBoundedQueue<E> {
    private final int max;
    private final Queue<E> pending = new ArrayDeque<>();

    SingleThreadBoundedQueue(int max) {
        if (max <= 0) {
            throw new IllegalArgumentException("max must be positive");
        }
        this.max = max;
    }

    boolean offer(E value) {
        Objects.requireNonNull(value);
        return pending.size() < max && pending.offer(value);
    }

    E poll() {
        return pending.poll();
    }
}
~~~

This snippet requires imports for `ArrayDeque`, `Queue`, and `Objects`. Example with `max=2`:

~~~text
offer(J1) -> true     [J1]
offer(J2) -> true     [J1, J2]
offer(J3) -> false    [J1, J2]
poll()    -> J1       [J2]
offer(J3) -> true     [J2, J3]
~~~

**Important:** Checking `pending.size()<max` and calling `pending.offer(value)` are **two separate operations**. If two producer threads access concurrently, both may see room available and enqueue, exceeding the limit. Beyond the limit race, `ArrayDeque` itself is not thread-safe. Do not use this wrapper across multiple threads without atomic synchronization and full memory visibility.

## 18. When a Multi-Threaded Queue Is Needed, Choose the Right Collection

| Need | Choice |
| --- | --- |
| Single-threaded FIFO queue | `ArrayDeque` as `Queue` |
| Single-threaded LIFO stack | `ArrayDeque` as `Deque` |
| Non-blocking concurrent deque | `ConcurrentLinkedDeque` |
| Fixed-capacity concurrent FIFO queue | `ArrayBlockingQueue` |
| Bounded-capacity concurrent deque | `LinkedBlockingDeque<>(capacity)` |
| Logically unbounded concurrent FIFO | `ConcurrentLinkedQueue` or `LinkedBlockingQueue` depending on semantics |
| Priority queue instead of FIFO | `PriorityQueue` or `PriorityBlockingQueue` depending on concurrency |

`LinkedBlockingDeque<String> queue = new LinkedBlockingDeque<>(2)` differs from `new ArrayDeque<>(2)`: with `LinkedBlockingDeque`, **2 is a real maximum capacity**. Example:

~~~java
java.util.concurrent.BlockingDeque<String> queue =
        new java.util.concurrent.LinkedBlockingDeque<>(2);

System.out.println(queue.offerLast("A")); // true
System.out.println(queue.offerLast("B")); // true
System.out.println(queue.offerLast("C")); // false, full.
System.out.println(queue.pollFirst());     // A
~~~

Besides `offerLast/pollFirst`, a blocking deque supports `putLast` (can wait when full), `takeFirst` (waits when empty), and timed overloads. Design cancellation/interruption/shutdown and backpressure explicitly; avoid consumers hanging indefinitely in `takeFirst` after producers have stopped.

**Do not treat `ConcurrentLinkedDeque` as a blocking deque.** It is thread-safe, but it does not provide the same blocking/backpressure semantics as `LinkedBlockingDeque`.

## 19. Complete Program #3: Undo/Redo and Bounded Queues

### 19.1. Source: DequeWorkflowsDemo.java

~~~java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;
import java.util.Objects;
import java.util.Queue;
import java.util.concurrent.BlockingDeque;
import java.util.concurrent.LinkedBlockingDeque;

public final class DequeWorkflowsDemo {
    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private static final class EditorHistory {
        private String text = "";
        private final Deque<String> undo = new ArrayDeque<>();
        private final Deque<String> redo = new ArrayDeque<>();

        void apply(String next) {
            Objects.requireNonNull(next, "text");
            if (!text.equals(next)) {
                undo.push(text);
                text = next;
                redo.clear();
            }
        }
        boolean undo() {
            if (undo.isEmpty()) return false;
            redo.push(text);
            text = undo.pop();
            return true;
        }
        boolean redo() {
            if (redo.isEmpty()) return false;
            undo.push(text);
            text = redo.pop();
            return true;
        }
        String text() { return text; }
        int undoDepth() { return undo.size(); }
        boolean canRedo() { return !redo.isEmpty(); }
    }

    private static final class SingleThreadBoundedQueue<E> {
        private final int max;
        private final Queue<E> pending = new ArrayDeque<>();

        SingleThreadBoundedQueue(int max) {
            if (max <= 0) {
                throw new IllegalArgumentException(
                        "max must be positive");
            }
            this.max = max;
        }
        boolean offer(E element) {
            Objects.requireNonNull(element, "element");
            return pending.size() < max
                    && pending.offer(element);
        }
        E poll() { return pending.poll(); }
        List<E> snapshot() { return List.copyOf(pending); }
    }

    public static void main(String[] args) {
        EditorHistory editor = new EditorHistory();
        editor.apply("A");
        editor.apply("AB");
        check("AB".equals(editor.text()), "initial history");
        System.out.println("EDIT after two changes: 'AB'");
        check(editor.undo()
                && "A".equals(editor.text()), "undo");
        System.out.println("UNDO => 'A'");
        check(editor.redo()
                && "AB".equals(editor.text()), "redo");
        System.out.println("REDO => 'AB'");
        check(editor.undo()
                && "A".equals(editor.text()), "second undo");
        System.out.println("UNDO again => 'A'");
        editor.apply("AX");
        check("AX".equals(editor.text()), "branch edit");
        System.out.println("BRANCH edit => 'AX'");
        check(!editor.canRedo() && !editor.redo(),
                "redo was not cleared");
        System.out.println("REDO cleared after branch: true");
        check(editor.undo()
                && "A".equals(editor.text()), "undo branch");
        System.out.println("UNDO branch => 'A'");
        check(editor.redo()
                && "AX".equals(editor.text()), "redo branch");
        System.out.println("REDO branch => 'AX'");
        int depth = editor.undoDepth();
        editor.apply("AX");
        check(editor.undoDepth() == depth,
                "no-op changed history");
        System.out.println("NOOP edit keeps undo depth: true");

        SingleThreadBoundedQueue<String> manual =
                new SingleThreadBoundedQueue<>(2);
        check(manual.offer("J1") && manual.offer("J2"),
                "initial offers");
        check(!manual.offer("J3"), "manual bound ignored");
        System.out.println("MANUAL bound rejects third offer: true");
        check("J1".equals(manual.poll())
                && manual.offer("J3"), "manual slot reuse");
        check(manual.snapshot().equals(List.of("J2", "J3")),
                "manual FIFO");
        System.out.println(
                "MANUAL bound after drain and add: [J2, J3]");

        BlockingDeque<String> concurrent =
                new LinkedBlockingDeque<>(2);
        check(concurrent.offerLast("J1")
                && concurrent.offerLast("J2"),
                "blocking deque initial");
        check(!concurrent.offerLast("J3"),
                "blocking bound ignored");
        System.out.println("BLOCKING deque rejects third offer: true");
        check("J1".equals(concurrent.pollFirst())
                && concurrent.offerLast("J3"),
                "blocking slot reuse");
        check(List.copyOf(concurrent).equals(
                List.of("J2", "J3")), "blocking FIFO");
        System.out.println(
                "BLOCKING deque FIFO after slot reuse: [J2, J3]");
        System.out.println("ALL workflow assertions passed: true");
    }
}
~~~

### 19.2. Compile and Stdout

~~~sh
javac --release 17 DequeWorkflowsDemo.java
java DequeWorkflowsDemo
~~~

Run on JDK 24 with Java 17 source compatibility. **Exact stdout 14 lines:**

~~~text
EDIT after two changes: 'AB'
UNDO => 'A'
REDO => 'AB'
UNDO again => 'A'
BRANCH edit => 'AX'
REDO cleared after branch: true
UNDO branch => 'A'
REDO branch => 'AX'
NOOP edit keeps undo depth: true
MANUAL bound rejects third offer: true
MANUAL bound after drain and add: [J2, J3]
BLOCKING deque rejects third offer: true
BLOCKING deque FIFO after slot reuse: [J2, J3]
ALL workflow assertions passed: true
~~~

### 19.3. Verified Scope

- Undo/redo updates state properly and clears `redo` when creating a new edit branch.
- Calling `apply` with the same state does not add an undo entry.
- The manual size-bound wrapper rejects the third insertion when `max=2` in **single-threaded** code.
- Bounded `LinkedBlockingDeque` returns `false` when full and accepts another element once a slot opens.
- The `LinkedBlockingDeque` check is a basic semantic test, **not a multi-threaded stress test**.
- No external files/third-party JARs or companion servers are required.

## 20. Choosing a Structure in Real Implementations

~~~text
Which element should be retrieved first?
             |
      +------+------+
      |             |
     FIFO          LIFO
      |             |
      v             v
  Queue<E>       Deque<E>
      |             |
Single thread?    Single thread?
   /    \            /     \
  yes   no          yes     no
   |     |            |       |
ArrayDeque  need bounded?  ArrayDeque  concurrency-aware design
            /      \
           yes      no
            |        |
 ArrayBlockingQueue  ConcurrentLinkedQueue /
 or LinkedBlockingDeque  LinkedBlockingQueue
~~~

This is an illustrative decision tree. If you need a **two-ended** concurrent deque, use `ConcurrentLinkedDeque` or `LinkedBlockingDeque` depending on whether you need blocking/capacity bounds. If you only need DFS inside a single-threaded method, `new ArrayDeque<>()` is the simple, modern choice.

**Proper decision order:** FIFO/LIFO semantics → empty/null contract → concurrent or single-threaded → capacity limit/backpressure → benchmark if optimization is actually needed.

## 21. Practical Test Matrix

| Test | Setup | Expected |
| --- | --- | --- |
| FIFO order | Offer A, B, C then poll | A, B, C |
| FIFO peek | Peek before poll | Does not reduce size |
| FIFO empty | Poll empty | null |
| FIFO empty exception | Remove empty | `NoSuchElementException` |
| LIFO order | Push 1, 2, 3 then pop | 3, 2, 1 |
| LIFO empty | Pop empty | `NoSuchElementException` |
| Deque endpoints | addFirst/addLast | Correct front/back order |
| Deque inspection | peekFirst/peekLast | Both ends accurate |
| Reverse iterator | descendingIterator | Reverse order |
| Null insertion | offer(null), push(null) | `NullPointerException` |
| Capacity | ArrayDeque<>(2), 128 inserts | Size 128 |
| Iterator remove | Remove via iterator | No spurious fail-fast |
| Equality | Two ArrayDeques with same data | Not automatically value-equal like List |
| BFS order | Specific adjacency | [0,1,2,3,4,5,6,7] |
| BFS shortest | 0→7 unweighted graph | [0,2,5,7] |
| BFS seen | Mark on enqueue | No duplicate vertex enqueues |
| DFS order | Push neighbors reversed | [0,1,3,6,7,4,2,5] |
| DFS cycle | Cyclic graph | Visited guard present |
| Brackets good | a{b[c](d)} | true |
| Brackets crossed | ([)] | false |
| Brackets incomplete | (() | false |
| Sliding max | k=3, given input | [3,3,5,5,6,7] |
| Sliding max bounds | k=0 | `IllegalArgumentException` |
| Undo | Undo latest edit | Previous state |
| Redo | Redo after undo | Newer state |
| Undo branching | New edit after undo | Redo cleared |
| No-op edit | Apply same text | History depth unchanged |
| Manual bound | Max 2, offer 3 | false |
| Manual slot reuse | Poll then offer | Correct FIFO |
| Blocking bound | Full LinkedBlockingDeque(2) | offerLast returns false |
| Blocking slot reuse | Poll then offer | Correct FIFO |
| Concurrency | Multiple producers | Do not use unsynchronized ArrayDeque |
| Shutdown | Blocking consumers | Explicit cancellation/interruption policy |
| Java 17 compile | `javac --release 17` | All three examples run |
| API note | Java SE 26/17 docs | Do not use legacy APIs as new solutions |

### 21.1. What Was Not Tested?

This lesson verified the behaviors above using real Java programs. It did **not** run real throughput benchmarks, multi-threaded stress tests for `LinkedBlockingDeque`, or latency tests under load. For a production work queue, add concurrency, shutdown/cancel, timeout, duplicate-job, and metrics tests.

## 22. Exercises with Guided Answers

**Exercise 1: FIFO.** Create a `Queue<String>`, insert `email`, `billing`, `report`, then poll until empty. Expected order: `email → billing → report`. Why does using `push` break the order?

**Exercise 2: LIFO.** Push `v1`, `v2`, `v3`, then pop. Expected: `v3 → v2 → v1`. Use `peek` before `pop` to confirm the top is not removed.

**Exercise 3: Reverse an ASCII string.** Push each `char` of `JAVA`, then pop to produce `AVAJ`. For Unicode with surrogate pairs or grapheme clusters, you must design around code points/graphemes; naively reversing individual `char`s can corrupt text.

**Exercise 4: Bracket validation.** `()[]{}` and `([{}])` are valid; `([)]` and `((()` are invalid. Show why merely counting opening and closing brackets is insufficient.

**Exercise 5: BFS/DFS.** Using the graph in Sections 11–15, compute both traversal order and shortest path. Change the adjacency order and predict the DFS order; note that BFS shortest distance remains valid, though `parent` may change if multiple shortest paths exist.

**Exercise 6: Sliding max.** Use `[4,2,12,3,8,7]` with `k=2`. The result must be `[4,12,12,8,8]`. Why is it necessary to store **indices** in the deque?

**Exercise 7: Bounded queue.** Demonstrate that `new ArrayDeque<Integer>(1)` can hold 50 elements. Then create a `max=10` wrapper and explain the race when two threads concurrently read `size=9` and insert.

**Exercise 8: Undo/redo.** Perform `"" → "a" → "ab"`, undo to `"a"`, apply `"ax"`. Verify `redo` is empty. How do you cap history at 100 steps while preserving order?

**Exercise 9: Choosing a collection.** An HTTP server has multiple producer threads and one consumer waiting for jobs. You need 1,000 slots and must reject overload instead of growing memory unboundedly. Why does `ArrayDeque(1000)` fail to meet this? Options include `ArrayBlockingQueue<>(1000)` or `LinkedBlockingDeque<>(1000)` with `offer` and metrics.

**Exercise 10: Handling empty.** State when to choose `poll` and when to choose `remove/pop`. If an empty queue is a normal state, do not use exceptions for routine control flow.

## 23. Self-Check Questions

**1. Is ArrayDeque FIFO or LIFO?** Both, depending on the methods you use.

**2. Does a Queue insert at the front or back?** Insert at back, remove from front.

**3. Where does a Stack push and pop?** Both at the front.

**4. Which method is `push(e)` equivalent to?** `addFirst(e)`.

**5. Which method is `pop()` equivalent to?** `removeFirst()`.

**6. Which method is `offer(e)` equivalent to?** `offerLast(e)`.

**7. Which method is `poll()` equivalent to?** `pollFirst()`.

**8. Does `peek()` read the front or back?** The front, in both queue and stack views.

**9. What does `poll` return on an empty queue?** `null`.

**10. What does `pop` do on an empty stack?** Throws `NoSuchElementException`.

**11. Can you call `offer(null)`?** No, it throws `NullPointerException`.

**12. Does `ArrayDeque(2)` fix size=2?** No, it is a capacity hint.

**13. Is ArrayDeque thread-safe?** No.

**14. Does ArrayDeque have `get(index)`?** No.

**15. Are most endpoint operations O(1)?** O(1) amortized for most head/tail operations.

**16. Is `contains(value)` O(1)?** No, O(n) on `ArrayDeque`.

**17. Are `remove()` and `remove(Object)` the same?** No; `remove()` removes the head, `remove(Object)` searches for the element.

**18. Is a fail-fast iterator guaranteed to catch every concurrency bug?** No; best effort only.

**19. How is ArrayDeque used for BFS?** `Queue<Integer>` with `offer`/`poll`.

**20. How is ArrayDeque used for DFS?** `Deque<Integer>` with `push`/`pop`.

**21. What does BFS find in an unweighted graph?** Shortest path by edge count from the source to reachable vertices.

**22. What does sliding-window maximum store in the deque?** Candidate indices.

**23. How many stacks are needed for undo/redo in the example?** Two stacks.

**24. What must be done on a new edit after undo?** Clear the redo history.

**25. Can a manual size-check bounded ArrayDeque be used multi-threaded?** Not without atomic synchronization; `ArrayDeque` is also not thread-safe.

**26. Does `LinkedBlockingDeque<>(2)` enforce a real capacity limit?** Yes.

**27. Does `ConcurrentLinkedDeque` have blocking semantics?** No.

**28. Has the `Stack` class been removed from Java?** No; `Deque` is recommended for new LIFO code.

**29. Why not use `ArrayDeque` as an unmonitored unlimited job queue?** Easy to grow memory unboundedly; backpressure and shutdown are needed.

**30. Core takeaway?** **FIFO `offerLast/pollFirst`; LIFO `push/pop`; handle empty and `null` explicitly; `ArrayDeque` is neither bounded nor thread-safe.**

## 24. Conclusion and Current Documentation

`ArrayDeque<E>` is a **modern, simple, and efficient** solution for queues/stacks **within a single thread**. The `Queue` interface expresses FIFO, while `Deque` expresses stack/double-ended usage. Algorithms such as BFS, DFS, bracket checking, and sliding window show how choosing head/tail operations directly affects correctness.

The three programs `ArrayDequeWorkshop.java`, `DequeAlgorithmsDemo.java`, and `DequeWorkflowsDemo.java` were compiled with `javac --release 17` and executed on JDK 24 with a total of **44 verified output lines** (19 + 11 + 14). This lesson does not mistake a capacity hint for a bound, does not claim thread safety, and does not use legacy `Stack` as a new choice.

**Brief summary:** Queue = in at the back, out from the front; Stack = in at the front, out from the front; deque allows both ends. Never insert `null`. Do not rely on fail-fast for synchronization. If there are multiple producers/consumers, choose an appropriate concurrent collection and backpressure policy rather than sharing an unsynchronized `ArrayDeque`.

### Official Documentation

- [Oracle Java SE 26 — ArrayDeque](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ArrayDeque.html): resizable array, `null`, concurrency, complexity, and iterators.
- [Oracle Java SE 26 — Deque](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Deque.html): FIFO/LIFO method mappings, two-ended operations, legacy `Stack` recommendation.
- [Oracle Java SE 26 — Queue](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Queue.html): `offer/add`, `poll/remove`, `peek/element`.
- [Oracle Java SE 26 — LinkedBlockingDeque](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/LinkedBlockingDeque.html): bounded concurrent double-ended queue.
- [Oracle Java SE 26 — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): bounded blocking FIFO queue.
- [Oracle Java SE 26 — ConcurrentLinkedDeque](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentLinkedDeque.html): lock-free concurrent deque.
- [Oracle Java SE 26 — Iterator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Iterator.html): iteration and `remove` contract.
- [Oracle Java SE 17 — ArrayDeque](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/ArrayDeque.html): confirmation of Java 17 API compatibility.
