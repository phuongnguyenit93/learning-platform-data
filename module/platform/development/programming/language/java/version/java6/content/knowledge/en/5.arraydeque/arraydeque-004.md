# Complexity of Adding, Removing, Searching, and Value-Based Removal

## 1. Operations on the same ArrayDeque have different costs

`ArrayDeque` is suited for work focused on the two ends of a sequence of elements: adding at the head or tail, and removing from the head or tail. When switching to searching for an arbitrary value or removing an element from the middle, the program has to do extra work.

For example, given the deque:

```text
First -> [ A ] [ B ] [ C ] [ D ] [ E ] <- Last
```

- Removing A at the head: the position to read is already known.
- Removing E at the tail: the boundary position to read is already known.
- Asking whether D is present: must search by value.
- Removing C: must find C and then maintain the order of the remaining elements.

Therefore, do not conclude "using ArrayDeque means every operation is O(1)." You must read **the exact method, exact signature, and exact kind of analysis**.

This lesson uses APIs that still apply in modern Java. The demo program runs on JDK 17 or later; a Java 6 environment is not required.

## 2. State assumptions before reading Big O

In this lesson:

- `n` is the number of elements present before an operation.
- O(1) means cost does not grow with `n` under the analytical model considered.
- O(n) means the case under consideration can cause the amount of work to grow linearly with `n`.
- Equality comparison cost is assumed to be O(1), unless stated otherwise.
- Console printing costs, business logic, and other work outside the collection are not folded into a single deque operation.

Big O does not tell you how many milliseconds a single call takes. Two O(n) operations can still have different constant factors, allocation patterns, and memory access characteristics.

Three concepts must also be distinguished:

| Perspective | Question |
| --- | --- |
| Best case | How little work does the most favorable call have to do? |
| Worst case | What is the maximum amount of work a single call may have to do relative to data size? |
| Amortized | Across an entire sequence of operations, how are the expensive steps spread out? |

**Amortization is not an average over random luck.** It analyzes the total cost of a sequence of operations without needing to assume that resizing occurs with some probability.

## 3. Cost table to remember

For `ArrayDeque`, with valid inputs and single-threaded usage adhering to contract:

| Group | Example methods | Cost by element count | Main reason |
| --- | --- | --- | --- |
| Add at head or tail | `addFirst`, `addLast`, `offerFirst`, `offerLast`, `push` | O(1) amortized; a call that resizes can be O(n) | Usually only updates a boundary; occasionally transfers many references |
| Remove at head or tail | `pollFirst`, `pollLast`, `removeFirst`, `removeLast`, `pop` | O(1) | Directly uses a boundary position |
| Peek at head or tail | `peekFirst`, `peekLast`, `getFirst`, `getLast` | O(1) | No value-based search required |
| Search by value | `contains(value)` | O(n) in the worst case | May inspect every element |
| Remove by value | `remove(Object)`, `removeFirstOccurrence`, `removeLastOccurrence` | O(n) in the worst case | Finds the element, then repairs the container to preserve the sequence |
| Full traversal | Iterator loop | O(n), excluding per-element work | Every element must be visited |
| Clear all | `clear()` | O(n) | Must clear the retained element references |

The API documentation states that most `ArrayDeque` operations run in amortized constant time, while noting linear-time exceptions such as search, value-based removal, and bulk operations. [ArrayDeque Performance Documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html)

Do not use this table as a promise of absolute JVM latency. Allocations, garbage collection, elements, and the runtime environment still affect actual elapsed time.

## 4. Why is adding at either end O(1) amortized?

`ArrayDeque` is backed by a resizable array, with head and tail positions managed circularly. When space remains, adding an element does not require shifting the entire sequence to open a slot at the front.

A normal insertion only requires bounded work:

```text
Select boundary position
    -> store element reference
    -> update boundary position
```

However, when resizing is needed:

```text
Allocate larger array
    -> transfer or rearrange many references
    -> update tracking positions
    -> complete the insertion
```

A resize step can involve an amount of data proportional to the number of existing elements. Thus, claiming "every add is O(1) in the worst case" is too strong.

A geometrically growing array model helps explain amortization: after a growth step, space opens up for many ordinary insertions. The total cost of data transfers over a long insertion sequence is spread across the whole sequence, yielding amortized O(1) per insertion.

This model does not require users to depend on a fixed growth factor or a specific array size. Those numbers are implementation details.

### Initial capacity affects practice, not operational nature

`new ArrayDeque<>(1000)` can help reduce growth steps when initial demand is known. Yet 1000 is not the deque's maximum limit, nor does it turn amortized O(1) into a guarantee that every call takes the same time.

Conversely, initializing too large can hold an unnecessary container. Balance actual demand instead of always picking a huge number to avoid an unmeasured cost.

## 5. Why does removing at either end require no search?

At the front and the back, the structure already knows the position to operate on. Removing an element consists of reading the reference, clearing the reference in the used slot, and updating the boundary position.

This differs from an array used in a way that must always keep the first element at index 0. A circular array does not have to shift the entire sequence left just because a head element was removed.

Method pairs may differ in how they signal emptiness while still removing from the same boundary position:

| Pair | When data exists | When empty |
| --- | --- | --- |
| `pollFirst()` / `removeFirst()` | Removes head | `null` / `NoSuchElementException` |
| `pollLast()` / `removeLast()` | Removes tail | `null` / `NoSuchElementException` |
| `peekFirst()` / `getFirst()` | Peeks head only | `null` / `NoSuchElementException` |

Choose the emptiness-reporting style according to the algorithm's contract. Do not try to use exceptions as an "optimization" instead of understanding whether emptiness is normal or a contract violation.

`pop()` removes from the head; `push(e)` adds at the head. If a method name does not spell out which end is chosen, remember its mapping rather than guessing it is a separate search algorithm.

## 6. How must contains search?

`ArrayDeque` does not maintain a hash table to answer whether an element equal to an arbitrary value is present. To search by value, it must inspect elements according to the implementation's traversal.

Scenarios can vary:

- A matching element is found right away: search work can be very small.
- The element lies far from where the search starts: many elements must be checked.
- No matching element exists: the entire deque may have to be checked.

Therefore, the best case can be O(1), yet the worst case for `contains` is O(n).

A call returning `false` is not a "cheaper" path just because there is no result to return. Not finding a match is typically the case that forces checking all candidates.

### What if equals is not constant-time

When elements have an equality check costing `c`, a search may need to account for both the number of comparisons and the cost of each comparison. The rough model is then O(n × c).

For instance, comparing objects containing a long sequence of data can take far more work than comparing two small integers. That is why assumptions must be stated when reading a Big O table.

Do not replace `equals` with reference comparison solely hoping for faster operations if doing so alters the problem's equality semantics.

## 7. Removal by value involves searching and maintaining the sequence

`remove(Object)` is not given the element's position upfront. It must find an element equal to the requested value, then remove that element.

Search direction contracts also matter:

- `remove(Object)` corresponds to removing the first occurrence in deque order.
- `removeFirstOccurrence` removes the first occurrence.
- `removeLastOccurrence` removes the last occurrence.

With A, B, A, C, removing the first occurrence of A and removing the last occurrence of A produce two different results. Both value-based forms can still require O(n). The word "Last" in `removeLastOccurrence` does not make it equivalent to `removeLast()`. [Deque Value-Based Removal Semantics](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Deque.html)

### After finding the element, references may still need shifting

A gap in the middle of the sequence must be closed to preserve order and container invariants.

In the referenced OpenJDK 25 source code, internal removal picks the side that requires moving fewer elements. This optimization reduces shifting in many cases, but does not make the worst-case bound O(1): removing near the middle can still involve a number of elements proportional to n. [OpenJDK 25 Removal Handling Source](https://raw.githubusercontent.com/openjdk/jdk/jdk-25%2B36/src/java.base/share/classes/java/util/ArrayDeque.java)

You can picture it as:

```text
Before: A, B, C, D, E, F, G
Remove:          D

Must preserve logical sequence:
        A, B, C, E, F, G
```

The work is not merely marking "D is gone." The implementation must also preserve the invariants managing the sequence.

### When not found, data does not change, yet cost is still incurred

`remove(target)` returns `false` if no element was removed. Unchanged data does not mean the call did no work: the search may have checked the entire deque.

## 8. Reading overloads accurately: remove() differs from remove(Object)

With a variable of type `Deque<Integer>`:

```java
Integer head = deque.remove(); // Removes head and returns Integer.
boolean removed = deque.remove(3); // Removes Integer value 3, not index 3.
```

Deque has no index-based removal operation like `List.remove(int)`. In the call `deque.remove(3)`, the integer is used as a value object to search for.

You can write `Integer.valueOf(3)` to make the intent to remove by value clearer to readers.

This is a difference in both meaning and cost:

- No arguments: operates at the known head.
- With a value object: must locate a matching element in the sequence.

Looking only at the name "remove" and writing down O(1) for both is wrong.

## 9. Complete program: verify the right operations before analyzing

Save the file `ArrayDequeCostDemo.java`:

```java
import java.util.ArrayDeque;
import java.util.Deque;

public class ArrayDequeCostDemo {
    public static void main(String[] args) {
        Deque<Integer> values = new ArrayDeque<>(1);
        for (int i = 1; i <= 5; i++) {
            values.addLast(i);
        }
        System.out.println("initial=" + values);
        System.out.println("contains3=" + values.contains(3));
        System.out.println("contains99=" + values.contains(99));

        System.out.println("removeValue3=" + values.remove(Integer.valueOf(3)));
        System.out.println("afterValueRemoval=" + values);

        values.addLast(2);
        System.out.println("withDuplicate=" + values);
        System.out.println("removeLast2=" + values.removeLastOccurrence(2));
        System.out.println("afterLastOccurrence=" + values);
        System.out.println("removeFirst2=" + values.removeFirstOccurrence(2));
        System.out.println("afterFirstOccurrence=" + values);

        System.out.println("takeEnds=" + values.removeFirst()
                + "," + values.removeLast());
        System.out.println("remaining=" + values);
        System.out.println("removeMissing=" + values.remove(Integer.valueOf(99)));
        System.out.println("afterMissing=" + values);
    }
}
```

Run with JDK 17 or later:

```shell
javac --release 17 ArrayDequeCostDemo.java
java ArrayDequeCostDemo
```

Stdout:

```text
initial=[1, 2, 3, 4, 5]
contains3=true
contains99=false
removeValue3=true
afterValueRemoval=[1, 2, 4, 5]
withDuplicate=[1, 2, 4, 5, 2]
removeLast2=true
afterLastOccurrence=[1, 2, 4, 5]
removeFirst2=true
afterFirstOccurrence=[1, 4, 5]
takeEnds=1,5
remaining=[4]
removeMissing=false
afterMissing=[4]
```

### Reading the example by type of work

The first loop adds five elements even though initial capacity was 1. It shows that initial capacity sets no limit on how many elements are accepted.

The two `contains` calls test a present and an absent value. They do not mutate the data.

`remove(Integer.valueOf(3))` removes the value 3, leaving 1, 2, 4, 5.

When a 2 is appended at the tail, the deque holds two occurrences of 2. Removing the last occurrence removes the newly added 2; next, removing the first occurrence removes the remaining 2. Search direction is part of behavior, not merely a naming choice.

`removeFirst()` and `removeLast()` take the current ends 1 and 5 directly. They do not search for an arbitrary 1 or 5 inside the sequence.

Finally, removing 99 returns `false` and the deque still holds 4.

The program verifies values and states so you do not analyze the wrong method. It does not measure time and does not prove Big O from a handful of elements. Complexity must be explained from the contract and the work performed by the implementation mechanism.

## 10. Combining multiple operations can raise cost sharply

### Add n elements then remove all from the head

Starting from an empty deque:

```text
Add n times at tail:   O(n) total amortized
Remove n times at head: O(n) total
Entire sequence:       O(n), excluding per-element processing
```

This reading does not deny that a single addition can take O(n) during resizing. It examines the total cost of the sequence.

### Searching for many values

If there are `k` candidates and for each candidate you call `contains` on a deque with up to `n` elements, the total bound can be O(k × n).

For example, suppose there are n values none of which exist, and you search for each in turn inside a deque that continues to hold n elements: each call may scan n elements, producing O(n²) total.

Having no nested loops in code you wrote yourself does not mean quadratic cost cannot happen. The search loop is already inside `contains`.

### contains followed by remove can repeat the search

The following pattern is usually unnecessary if you only want to know whether removal succeeded:

```java
// Illustration: pending is an ArrayDeque or a Deque backed by ArrayDeque.
if (pending.contains(target)) {
    pending.remove(target);
}
```

You can use the return value directly:

```java
boolean removed = pending.remove(target);
if (removed) {
    System.out.println("Da xoa");
}
```

This can avoid one search pass, though it does not change the O(n) bound of value-based removal. It reduces duplicate work, not turning the algorithm into O(1).

### Should you add a Set or Map for fast lookup?

A separate lookup structure can be considered if searches are very frequent. However, it introduces the obligation of keeping the data consistent.

In particular, a deque allows duplicate values. A simple `Set` does not represent occurrence counts; if you remove one duplicate and drop the value from the set altogether, the index becomes wrong while other duplicates remain in the deque.

Only add an auxiliary structure after defining identity semantics, duplicates, order, and update rules. Faster lookup does not compensate for unintended shifts in the data model.

## 11. Memory and real-world time costs

A deque holds element references in an array. Calling `c` the allocated array length, container memory depends on `c`, not only on the remaining element count `n`.

After a burst with lots of data followed by removals, do not assume the array shrinks immediately with `n`. During resizing, allocating and transferring data can also create temporary memory demand.

On the other hand, the referenced objects have their own memory. Having `n` references does not tell you how much memory the entire underlying object graph occupies.

When evaluating in practice, separate:

- Collection operation time.
- Element creation or comparison cost.
- Resizing and allocation frequency.
- Business work performed after retrieving an element.
- Printing results, logging, and I/O activities.

A short benchmark is insufficient to conclude "this removal approach is always faster." You need a representative sequence of operations, appropriate data scale, and a controlled measurement environment. Big O helps identify how cost scales; measurement supplies the practical factors of the specific use case.

## 12. Self-check on analysis

### Exercise 1: Correct an overly strong claim

"Adding to ArrayDeque is always O(1), so no insertion ever has to move lots of data."

A more accurate claim: adding at either end is O(1) amortized; a call that must resize can do O(n) work.

### Exercise 2: Distinguish two methods containing "Last"

Compare `removeLast()` with `removeLastOccurrence(target)`.

The first uses the known tail position. The second must search for the last occurrence of a value, so its worst case remains O(n).

### Exercise 3: Not finding a match can be an expensive path

A deque has n elements, none equal to X. Are `contains(X)` and `remove(X)` necessarily O(1) just because they return `false`?

No. They may have to inspect all n elements to determine non-existence.

### Exercise 4: Spot hidden work inside API calls

There are n candidates, none present in an n-element deque. What total bound does a loop calling `contains` for each candidate have?

O(n²) assuming O(1) equality checks. An explicit single loop can still invoke a linear search on every iteration.

### Exercise 5: State all assumptions

When saying "removal by value is O(n)," add:

1. We are analyzing `ArrayDeque`, not every collection.
2. We are looking at the worst-case bound in terms of element count.
3. Equality comparison is assumed to be O(1).
4. Do not confuse `remove(Object)` with `remove()`.
5. Real-world time also depends on the data and runtime environment.

Reliable analysis starts from the exact work required: **whether a boundary position is already known or a value must be searched, whether data must be moved, and whether a single call or an entire sequence of operations is being analyzed**.
