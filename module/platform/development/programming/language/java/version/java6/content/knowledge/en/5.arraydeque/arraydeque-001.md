# Resizable Array Structure and Two-Ended Operation Efficiency

## 1. What problem does ArrayDeque solve?

A double-ended queue needs to add and remove elements at both the front and the back. If an array is used in a way that always places the first element at index 0, each removal from the front may require shifting a large number of elements to the left.

`ArrayDeque<E>` solves this need with a resizable array-based container, combined with circular management of both ends. Operations at the front do not require shifting all data back to index 0 after every removal.

The key idea consists of two parts:

- **Circular array:** reuses empty slots when the head or tail reaches the array boundary.
- **Resizable array:** allocates additional storage when there is no longer enough room to add elements.

As a result, `ArrayDeque` is well suited for FIFO queues or LIFO stacks in many local algorithms. However, "resizable" does not mean infinite memory, and "efficient at both ends" does not mean every operation has the same cost.

This lesson uses Java 17 or later. The diagrams below are conceptual models explaining the mechanism, not a guarantee that every JDK uses the exact same slot counts, indices, or growth factors shown.

## 2. Separating logical order from array positions

Suppose a deque has the logical order from First to Last as:

```text
First -> A, B, C, D <- Last
```

A circular array illustration might place the data as follows:

```text
Array index:       0     1     2     3     4     5
Contents:        [ C ] [ D ] [ . ] [ . ] [ A ] [ B ]
                                           ^
                                           |
                                  head element position

Logical order:    A -> B -> C -> D
```

The `.` character represents an unoccupied slot in the diagram. Reading from A's position, we move right to B, then wrap around to the beginning of the array to read C and D.

Therefore:

- Deque order does not necessarily match increasing array indices starting from 0.
- Existing data can reside in two separate segments of the array.
- Crossing the end boundary of the array does not mean a new array must be allocated.

From the state above, removing A from the front may only require clearing the reference to A and advancing the head position to B. Adding E at the back can use an empty slot after D by wrapping around.

```text
After removing A and adding E:

Array index:       0     1     2     3     4     5
Contents:        [ C ] [ D ] [ E ] [ . ] [ . ] [ B ]

Logical order:    B -> C -> D -> E
```

There is no need to shift B, C, and D just to move B to index 0.

This is the fundamental difference between "data is read in a given order" and "data must always lie contiguously from the start of the array." API users observe the logical order; the implementation manages internal storage positions.

## 3. How are both ends managed?

A common model has:

- An array holding references to elements.
- The position of the head element.
- The position used for the next insertion at the tail.
- A rule for advancing or stepping back when hitting a boundary.

In the referenced OpenJDK 25 source code, `ArrayDeque` uses an `elements` array along with `head` and `tail` positions; unused slots hold `null`. This is an implementation detail verified in a specific version, not fields that an application is permitted to access as public API. [OpenJDK 25 ArrayDeque Source](https://raw.githubusercontent.com/openjdk/jdk/jdk-25%2B36/src/java.base/share/classes/java/util/ArrayDeque.java)

Operations at both ends can be understood conceptually:

| Operation | Typical work when not resizing |
| --- | --- |
| Add at tail | Place reference at the tail and advance the tail position |
| Add at head | Step back the head position and place the new reference |
| Remove at head | Read the head element, clear the reference at that slot, and advance the head |
| Remove at tail | Step back the tail position, read the element, and clear the reference at that slot |
| Peek head or tail | Read the appropriate boundary position without removing |

The "wrap around" rule can be illustrated by wrapping the index back to the start when reaching the end of the array. One should not infer from the diagram that an application must use modulo arithmetic or a specific bitwise operation itself: internal formulas may change across JDKs.

### The array holds references, not full copies of objects

With `ArrayDeque<Person>`, an array slot holds a reference to a `Person`. Adding an element does not automatically copy the entire object.

Similarly, when growing the container, moving data mainly involves copying the references in the array, not creating a deep copy of every referenced object.

After removing an element from the deque, clearing the reference in the used slot prevents the container from retaining that object solely because stale data remains in the array. An object can only be reclaimed when no other reachable references remain; removing from the deque does not guarantee immediate collection by the garbage collector.

## 4. Resizing differs from wrapping around

Two situations are easily confused:

**Wrapping around:** there is still room in the current array, but the next position lies at the start of the array after passing the end of the array.

**Resizing:** the container needs more space to fulfill an insertion; the class must obtain a larger array and reorganize the retained data.

An example illustrating resizing:

```text
Before:
  Logical order A, B, C, D spans across the old array boundary.

When more space is needed:
  Allocate a larger array.
  Transfer the references and adjust both end positions.
  Preserve the logical order A, B, C, D.
  Proceed with adding the new element.
```

An explanatory diagram may draw the data relocated to the beginning segment of the new array for clarity. Do not treat that illustrative layout as a mandatory rule of the implementation code.

What applications should rely on is that deque order is preserved and the container can grow as needed, within resource limits. Do not rely on:

- The array always having a power-of-two size.
- Every growth step always doubling the exact size.
- The head index always resetting to 0 after resizing.
- A constructor allocating the exact number of slots passed by the caller.
- Removing elements always shrinking the internal array immediately.

These assumptions belong to implementation details, not reasons to write business algorithms around them.

## 5. Why do two-ended operations have amortized constant cost?

When no resizing is needed, adding or removing at an end only works with a small number of boundary positions. It does not search through the entire deque or shift the whole sequence after each operation.

However, occasionally an insertion must resize and transfer many references. Therefore, we must distinguish:

- **Cost of a specific single call:** can spike when resizing occurs.
- **Amortized cost over a sequence of operations:** the cost of expensive operations is spread across many ordinary operations.

That is the meaning of the amortized constant-time claim for the appropriate `ArrayDeque` operations. It is not a promise that every call finishes in the same number of nanoseconds or never allocates.

Consider a dynamic array model growing geometrically. After each growth step, additional room becomes available so that many subsequent insertions require no data movement. Summing the reference-transfer costs across the entire growth sequence, the total still grows at the same order as the number of insertions. This is an analytical model for understanding amortization, not an assertion of a specific growth factor across all JDKs.

### Operations that should not be assumed constant-time

| Operation | What it must do | Cost note |
| --- | --- | --- |
| Add at either end | Update boundary, occasionally resize | Amortized constant |
| Remove or peek at either end | Use boundary position | No value-based search needed |
| `contains(value)` | Search for a matching element | May scan the entire deque |
| `remove(Object)` | Search by value, then remove | Can take linear time |
| `removeFirstOccurrence`, `removeLastOccurrence` | Search for the occurrence in the chosen direction | Can take linear time |
| Full iteration or `clear()` | Work across many elements | Cost grows with the amount of data |

The API documentation distinguishes most amortized constant-time operations from linear-time exceptions such as searching, value-based removal, and bulk operations. [ArrayDeque Cost Characteristics](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html)

Method names must be read together with their signatures: `remove()` with no arguments removes the head, whereas `remove(Object)` searches and removes by value. The two operations have different processing requirements despite sharing the same name.

## 6. Initial capacity is not maximum capacity

The following snippet does not create a deque limited to holding only two elements:

```java
Deque<Integer> values = new ArrayDeque<>(2);
```

The number `2` provides an initial capacity hint. `ArrayDeque` can grow when more elements are added. Nor does the API provide a public method to read the exact internal array length.

Choosing a reasonable initial capacity can be helpful if you can estimate how many elements are typically present at once. This can reduce growth steps during initial loading, though it does not by itself guarantee specific latency or memory usage.

Avoid pre-allocating a huge number just to "never have to grow." Reserved memory also has a cost, while actual demand may be much smaller.

If the business requirement is "accept at most N pending jobs," use a mechanism with a bounded capacity and an appropriate admission policy. Do not use `ArrayDeque`'s constructor argument as a bounding fence.

## 7. Complete program: observing order at both ends

This example verifies API behavior only. It does not use reflection to read private fields and does not infer exact resize points from stdout.

Save the file as `ArrayDequeEndsDemo.java`:

```java
import java.util.ArrayDeque;
import java.util.Deque;

public class ArrayDequeEndsDemo {
    public static void main(String[] args) {
        Deque<Integer> deque = new ArrayDeque<>(2);
        for (int i = 1; i <= 6; i++) {
            deque.addLast(i);
        }
        System.out.println("afterAppend=" + deque);

        System.out.println("removedFirst=" + deque.removeFirst()
                + "," + deque.removeFirst());
        deque.addLast(7);
        deque.addLast(8);
        deque.addFirst(0);
        System.out.println("afterBothEnds=" + deque);
        System.out.println("ends=" + deque.peekFirst() + "," + deque.peekLast());

        System.out.println("removedLast=" + deque.removeLast());
        System.out.println("removedValue=" + deque.remove(Integer.valueOf(4)));
        System.out.println("afterValueRemoval=" + deque);

        ArrayDeque<Integer> copy = new ArrayDeque<>(deque);
        deque.clear();
        System.out.println("originalAfterClear=" + deque);
        System.out.println("copy=" + copy);
        System.out.println("emptyPoll=" + deque.pollFirst());

        try {
            deque.addLast(null);
        } catch (NullPointerException e) {
            System.out.println("nullRejected=" + e.getClass().getSimpleName());
        }
    }
}
```

Run with JDK 17 or later:

```shell
javac --release 17 ArrayDequeEndsDemo.java
java ArrayDequeEndsDemo
```

Stdout:

```text
afterAppend=[1, 2, 3, 4, 5, 6]
removedFirst=1,2
afterBothEnds=[0, 3, 4, 5, 6, 7, 8]
ends=0,8
removedLast=8
removedValue=true
afterValueRemoval=[0, 3, 5, 6, 7]
originalAfterClear=[]
copy=[0, 3, 5, 6, 7]
emptyPoll=null
nullRejected=NullPointerException
```

### What can be concluded from the program

**The container accepts more than its initial capacity:** 2 was initially requested, yet the program added 6 elements. Thus, the passed number is not a limit on the number of elements accepted.

**Removing from the front does not break the order of remaining elements:** after removing 1 and 2, the remaining elements follow the order 3, 4, 5, 6.

**Both ends operate independently according to contract:** adding 7 and 8 at the back and 0 at the front yields 0, 3, 4, 5, 6, 7, 8. Peeking at the front and back returns 0 and 8 without removing data.

**Value-based removal differs from head removal:** `remove(Integer.valueOf(4))` selects the value 4 in the sequence, not the fourth element and not the current head.

**The copy is a separate container:** after creating `copy`, calling `clear()` on the source does not empty the copy. For mutable elements, keep in mind that the collection constructor does not deep-copy individual objects.

**Empty state and invalid input are signaled differently:** `pollFirst()` on an empty deque returns `null`; attempting to add `null` is rejected with an exception.

### What cannot be concluded from stdout

The program does not reveal how long the internal array is, when a new array is allocated, or what index the head currently occupies.

Nor does it prove that one operation is faster than another data structure. Correct ordering and return values are evidence of functionality, not benchmark results.

## 8. Why is it often suitable for local FIFO and LIFO?

For FIFO, use tail insertion and head removal:

```java
// Method-body illustration; jobs is a Deque<String>.
jobs.offerLast("A");
jobs.offerLast("B");
String next = jobs.pollFirst(); // A
```

For LIFO, use head insertion and head removal via the stack-named methods:

```java
// Method-body illustration; history is a Deque<String>.
history.push("A");
history.push("B");
String latest = history.pop(); // B
```

Both patterns operate primarily at the boundaries, matching the strength of a circular array structure. They do not need arbitrary searches in the middle.

A doubly linked list such as `LinkedList` also supports both ends, but manages linked nodes rather than a resizable reference array. Because the storage structures differ, allocation costs and memory access patterns also differ. Do not assume they have equivalent performance solely because both offer two-ended operations. [LinkedList Structure](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/LinkedList.html)

The choice still depends on requirements:

- Mainly need both ends in a single thread: `ArrayDeque` is a direct candidate.
- Need indexed access: `Deque` does not provide `get(index)`; consider a more suitable structural contract.
- Need multiple threads operating concurrently: you must choose or design a concurrency mechanism.
- Need fixed capacity or waiting when full/empty: corresponding contract semantics are required.
- Need persistent data: a local in-memory deque does not meet that requirement.

There is no need to replace a structure that already fits just because you heard another structure is "always faster." Consider the operation mix, volume of data held, access patterns, and runtime conditions.

## 9. Limitations and misconceptions to avoid

### A circular array is not a self-overwriting ring buffer

Wrapping around only describes how array slots are used. `ArrayDeque` has no policy for automatically overwriting the oldest element when reaching the array boundary.

If an application needs a buffer holding only the N most recent events, you must explicitly define when to discard old elements. Do not infer that behavior from the word "circular."

### Resizing does not mean it can never fail

Environment memory and array limits still exist. A program accepting unbounded data can exhaust resources. Data scale must be controlled by design, rather than waiting for memory issues to surface.

### clear does not mean immediately returning all memory to the system

`clear()` leaves the deque with zero elements per the API contract. Do not rely on it as a guarantee of immediately shrinking the internal array or releasing memory back to the OS.

If you need to handle a very large burst of data and then return to a small footprint, consider the container's lifecycle and the references holding it. There is no guarantee of instant reclamation from a single clear call.

### Two-ended efficiency does not make middle searches free

If an algorithm repeatedly searches for and removes elements by value in a large deque, cost can rise significantly. Assess the frequency of traversal-based operations accurately rather than judging merely by the word "Array" in the class name.

### Internal structure does not create thread safety

A circular array still requires a proper protocol when accessed by multiple parties. `ArrayDeque` is not inherently thread-safe; having two threads use opposite ends does not automatically make them independent.

Iterators have best-effort support for detecting improper modifications, but the presence or absence of an exception must never be used as proof of correct synchronization.

## 10. How to verify efficiency without over-inferring

Before timing anything, define an operation sequence that accurately reflects real needs:

- What are the ratios of adds, removes, peeks, and value-based searches?
- How many elements are concurrently in the deque typically?
- Are there sudden spikes?
- Is there a need to measure resize events separately from steady state?
- Does element data trigger allocations or other work that overshadows container cost?

A brief wall-clock run is insufficient to claim one structure is always faster than another. The VM needs time to optimize code, allocations and garbage collection can skew results, and printing to the console rarely represents deque operation cost.

For learning in this lesson, evidence should be separated into two categories:

1. **Functional verification:** order, return values, empty state, and adding past initial capacity.
2. **Structural reasoning:** why updating boundary positions avoids shifting the whole sequence in normal operations, and why resizing produces more expensive steps.

Controlled measurement can supplement practical decisions, but does not replace understanding the contract and operation types.

## 11. Practice to reinforce the model

### Exercise 1: Distinguish wrapping around from resizing

In a 6-slot array diagram, data sits at positions 4, 5, 0, 1. Does going from 5 back to 0 always mean the array had to grow?

No. That is wrapping around within the same array. Growth is only needed when there is insufficient space according to the implementation's rules.

### Exercise 2: Predict the logical order

Starting with an empty deque, append A, B, C at the tail; remove once from the head; add X at the head; add D at the tail.

The order from First to Last is X, B, C, D. The result does not depend on which internal indices hold the references.

### Exercise 3: Read the remove signature accurately

Compare:

```java
deque.remove();                   // Removes the head.
deque.remove(Integer.valueOf(4)); // Searches for and removes value 4.
```

Explain why the second operation may need to traverse many elements even though the first only needs a boundary position.

### Exercise 4: Choose stable assumptions

For an algorithm using `ArrayDeque`, mark which things can be relied upon:

- Two-ended operation ordering per contract: yes.
- Always doubling the exact array size: no.
- Initial capacity is the maximum limit: no.
- `pollFirst()` returns `null` when empty: yes.
- All operations take the same amount of time: no.
- The container itself guarantees safe multi-threaded access: no.

The goal is to use the circular array model to explain efficiency while writing code against the public API. Once you grasp that separation, you can select the right operations without coupling your program to details that easily vary across JDK versions.
