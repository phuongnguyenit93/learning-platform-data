# ArrayDeque Initial Capacity and Resizing Process

## 1. Can you add beyond the number passed to the constructor?

Yes. With:

```java
ArrayDeque<String> jobs = new ArrayDeque<>(2);
```

The number `2` is a request for **initial capacity**, not a maximum cap of two elements. The new deque is still empty, with `size() == 0`; when more data needs to be held, ArrayDeque can expand its storage.

Three quantities must be distinguished:

| Quantity | Meaning |
|---|---|
| Current size — size | The number of elements actually inside the Deque |
| Requested initial capacity | The initial storage capacity the constructor is asked to prepare |
| Internal storage capacity | The number of slots in the implementation array; there is no public capacity() method to read it |

Confusing these three quantities easily leads to two mistakes: treating the constructor argument as a queue limit, or using `size()` to infer how many array slots have been allocated.

This lesson uses Java 17+. Short snippets are illustrative excerpts; the complete program is in section 6. Implementation details are explicitly noted when referencing OpenJDK 25 source code so as not to turn a specific implementation into a contract for every JDK.

## 2. Constructor contracts

| Creation form | Initial data state | What to understand |
|---|---|---|
| new ArrayDeque<>() | Empty | Initial capacity sufficient to hold 16 elements per API documentation |
| new ArrayDeque<>(n) | Empty | For non-negative n in typical examples, requests initial capacity sufficient to hold at least n elements |
| new ArrayDeque<>(collection) | Contains elements from the collection | Initial order follows the collection's iterator order |

The `numElements` parameter is a lower bound for the initial capacity and does not publish the exact internal array length. ArrayDeque imposes no element-count limit set by the constructor; it grows its container as needed. [ArrayDeque and Constructor Contracts](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html).

This leads to direct consequences:

- `new ArrayDeque<>(100)` does not pre-insert 100 elements.
- Adding the 101st element does not violate a limit of 100 imposed by the constructor.
- Two objects both having `size() == 10` may have gone through different usage and allocation histories.
- Internal capacity cannot be computed via `deque.toArray().length`; that is the length of the resulting array containing the elements, not a view into the Deque's private array.

If a queue of at most 100 jobs is needed, you must choose a structure with a bounded contract or enforce a limit policy properly at the application layer. Initial capacity does not substitute for a load limit.

## 3. How does a circular array reuse free slots?

### Logical order and physical positions

From a usage standpoint, a Deque is a head → tail sequence. In the referenced OpenJDK implementation, ArrayDeque stores references in a circular array with a head index and a tail insertion position. When an index reaches the end of the array, it can wrap back to the front.

A **conceptual** example, with empty slots marked by dots:

```text
physical index:    0   1   2   3   4   5
sample array:     [E] [F] [.] [.] [C] [D]
                                  ↑
                                head = C

logical order:    C → D → E → F
```

Data can span two segments in the array while still forming a single contiguous logical sequence. The diagram uses an arbitrary slot count to explain a circular array; it does not claim that a specific constructor allocates exactly six slots.

Removing the head element typically only requires reading the reference, clearing the reference in that slot, and advancing the head index. There is no need to shift all remaining elements back to index 0 after every removal.

This explains why a sequence of "add at tail, remove at head" can reuse slots vacated by removed elements instead of constantly needing a new array.

### When resizing is required

When more storage is needed, the implementation can allocate a larger array, copy or rearrange the reference segments, and update the tracking positions. The head → tail order and element objects are preserved; resizing does not mean creating a deep copy of each object.

OpenJDK 25 source code shows the `elements`, `head`, and `tail` members and the `grow` method. Growth factors, reserved slots, and post-copy layout are implementation details. [OpenJDK 25 ArrayDeque Source](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/util/ArrayDeque.java).

Do not build application logic on assumptions such as "it always doubles each time," "length is always a power of two," or "the head element is always at slot 0." The API contract to rely on here is that it can grow its storage and preserve Deque behavior.

## 4. Why is the cost called amortized O(1)?

An insertion that does not require resizing typically updates only a few slots and indices. An insertion that must allocate a larger array and copy many references can take O(n) at that moment, with n corresponding to the amount of data that needs to be moved.

**Amortized O(1)** does not say that every insertion takes the same amount of time. It describes the average cost when spreading the total cost across an entire sequence of operations.

A simple illustrative model: suppose an array structure grows geometrically, with data transfer sizes of:

```text
1, 2, 4, 8, ... , 2^k
```

The total number of references transferred in the model is:

```text
1 + 2 + 4 + ... + 2^k = 2^(k+1) - 1
```

This sum grows at the same order as the amount of data added up to that scale, so copying costs can be amortized into an average constant per element. This is an explanatory model for amortized analysis, not the exact growth formula of ArrayDeque on the running JDK.

ArrayDeque documentation states that most operations run in amortized constant time; searching for elements or removing by value can take linear time. [ArrayDeque Performance Characteristics](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html).

Usage implications:

- Long sequences of operations can have good overall cost, while a single individual insertion still experiences increased latency due to resizing.
- Creating with an appropriate estimated capacity can reduce initial allocations/resizes.
- A larger capacity does not make value-based lookup O(1).
- Real-world performance should not be inferred from timing just a single call.

## 5. Resizing is still subject to memory limits

"No capacity limit" does not mean "infinite memory." The internal array, element objects, and the rest of the application all consume JVM resources.

During resizing, allocating the new array can increase memory demand while transferring data. If allocation fails, the JVM may throw `OutOfMemoryError`. This is not a "full according to business limit" queue state signaled by `offer(...) == false`. [OutOfMemoryError](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/OutOfMemoryError.html).

With ArrayDeque, do not write an infinite ingestion loop waiting for `offerLast` to return false to stop. Define stopping conditions, workload limits, or throttling mechanisms from application requirements.

Conversely, requesting a huge initial capacity solely to avoid every resize can cause many simultaneously live Deques to hold unnecessary storage. The optimization problem is balancing expected usage against resources, not picking the largest possible number.

## 6. Program verifying public behavior

Save as `ArrayDequeGrowthLab.java`:

```java
import java.util.ArrayDeque;
import java.util.Deque;

public final class ArrayDequeGrowthLab {
    private ArrayDequeGrowthLab() {
    }

    private static final class Item {
        private final String name;

        private Item(String name) {
            this.name = name;
        }
    }

    public static void main(String[] args) {
        int requestedInitialCapacity = 2;
        ArrayDeque<Integer> numbers = new ArrayDeque<>(requestedInitialCapacity);
        System.out.println("initial request=" + requestedInitialCapacity);
        System.out.println("initial size=" + numbers.size());

        for (int i = 0; i < 8; i++) {
            numbers.addLast(i);
        }
        System.out.println("after append=" + numbers);
        System.out.println("size=" + numbers.size());
        System.out.println("toArray length=" + numbers.toArray().length);

        for (int expected = 0; expected < 3; expected++) {
            int actual = numbers.removeFirst();
            if (actual != expected) {
                throw new AssertionError("unexpected removal order");
            }
        }
        for (int i = 8; i < 16; i++) {
            numbers.addLast(i);
        }
        System.out.println("after remove/add=" + numbers);
        System.out.println("first=" + numbers.getFirst() + ", last=" + numbers.getLast());

        int count = 0;
        int sum = 0;
        Integer value;
        while ((value = numbers.pollFirst()) != null) {
            if (value != count + 3) {
                throw new AssertionError("FIFO order changed");
            }
            sum += value;
            count++;
        }
        System.out.println("drained count=" + count + ", sum=" + sum);
        System.out.println("empty=" + numbers.isEmpty());

        Deque<Item> items = new ArrayDeque<>(1);
        Item anchor = new Item("anchor");
        items.addLast(anchor);
        for (int i = 0; i < 100; i++) {
            items.addLast(new Item("item-" + i));
        }
        System.out.println("same reference=" + (items.getFirst() == anchor));
        System.out.println("first item=" + items.getFirst().name);
        items.clear();
        System.out.println("after clear size=" + items.size());
        items.addLast(new Item("restart"));
        System.out.println("after reuse=" + items.getFirst().name);
    }
}
```

Compile and run on Java 17+:

```shell
javac -Xlint:all -Werror ArrayDequeGrowthLab.java
java ArrayDequeGrowthLab
```

Stdout:

```text
initial request=2
initial size=0
after append=[0, 1, 2, 3, 4, 5, 6, 7]
size=8
toArray length=8
after remove/add=[3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]
first=3, last=15
drained count=13, sum=117
empty=true
same reference=true
first item=anchor
after clear size=0
after reuse=restart
```

### Actual conclusions drawn from the example

**Requested capacity differs from size:** after constructing with 2, size equals 0. Successfully adding 8 elements proves that 2 is not a maximum limit.

**Order is preserved:** removing 0, 1, 2 and then adding 8 through 15 yields the sequence 3 through 15. The drain loop checks each expected value; if the order were wrong, the program throws `AssertionError`. The sum of these 13 values is 117.

**toArray reflects data:** the returned array length is 8 when 8 elements are present. No line reveals the internal array length. [ArrayDeque.toArray](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html#toArray()).

**Element references do not change on their own:** `items.getFirst() == anchor` checks identity of the same object after adding many elements. Changing the container does not automatically copy an `Item` object into a different object.

**Reusable after clear:** clear removes elements from the Deque, after which new data can be added. `size == 0` only proves there are no elements left, not that internal storage has shrunk.

The program does not measure allocation counts, resize counts, or physical capacity after each operation. Physical layout is internal; public output is not enough to infer those numbers.

## 7. Does draining or calling clear automatically shrink storage?

Separate **clearing references to elements** from **replacing the backing array with a smaller array**.

In the referenced OpenJDK 25, `clear()` clears element references and resets indices while retaining the existing backing array. Thus, a Deque that once held a huge amount of data can continue holding a large array after size returns to 0. This is an implementation observation; the clear API only requires removing the elements. [ArrayDeque clear Source](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/util/ArrayDeque.java), [clear Contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html#clear()).

This can be beneficial if the structure is soon refilled to its previous level: the existing storage avoids re-allocating from scratch. However, if a very large burst of data happens only once, keeping that object around long-term may retain an allocation size that is no longer appropriate.

One option at the boundary where a processing batch ends is to replace the object with a new ArrayDeque sized with an appropriate estimate, if the design allows:

```java
Deque<String> pending = new ArrayDeque<>(expectedForNextBatch);
```

This is a snippet creating storage for a new batch; `expectedForNextBatch` must be a validated application estimate. If replacing an old Deque, finish processing any remaining data and ensure no other part of the code still holds or uses the old structure under a different contract.

Clearing references does not force the JVM to run garbage collection immediately. Elements still referenced elsewhere remain alive; the old array can only be reclaimed when no relevant references keep it reachable.

There are no public `trimToSize()` or `ensureCapacity()` methods on ArrayDeque to directly manage storage like some other array-backed structures. Choosing capacity at creation and managing lifecycle are the two standard tools at the usage layer.

## 8. Choosing initial capacity by scenario

### Batch scale is fairly well known

If each batch typically has around 2,000 jobs and only a few Deques are live at once, an appropriate initial capacity can reduce resizing during the loading phase. Measure on a representative workload to see whether the benefit is worth the pre-allocated memory.

### Unknown scale or many small Deques

Using the default constructor or a modest estimate is usually easier to manage than pre-allocating a very large capacity for every object. Observe actual usage and adjust when evidence warrants it.

### Abnormal bursts in scale

Initial capacity does not solve an ingestion rate that continuously exceeds processing speed. You need a policy on pending work volume, input throttling, or a bounded structure choice. ArrayDeque only manages storage; it does not enforce load policies itself.

### Tight latency predictability is needed

Amortized O(1) is not sufficient to guarantee a maximum time per individual call. Allocations, resizing, and JVM activity must all be evaluated in the real context. Avoid treating pre-allocated initial capacity as proof that all sources of timing variance are eliminated.

## 9. Common mistakes and exercises

| Misconception | What to re-check |
|---|---|
| ArrayDeque(10) already contains 10 elements | The capacity constructor creates an empty Deque |
| The 11th element makes offer return false | The parameter 10 does not set a maximum limit |
| size is the array capacity | size counts existing elements |
| toArray shows the internal array | toArray creates a result array from current data |
| Resizing changes element objects | The container stores/copies references; it does not deep-copy |
| Amortized O(1) means every add is O(1) | A resize operation may have to move many references |
| clear definitely resets capacity to the initial level | There is no such shrinking guarantee from the API |
| Memorizing one growth factor holds across all JDKs | Rely on the public contract; inspect exact-version source when studying internals |

Practice:

1. Change `requestedInitialCapacity` to 0, 1, and 64; keep the data unchanged. Check whether size and output order change. Do not infer physical capacity from this result alone.
2. Add 10,000 elements, remove half of them, then add another 5,000 elements. Write a check verifying the order of all remaining elements.
3. Create an element with a mutable field, add it to the Deque, then change the field via another reference. Explain why growing the container does not produce an independent snapshot of the element.
4. For a system with 10,000 Deques that normally hold 0–3 elements each, evaluate the consequence of requesting capacity 100,000 for each Deque.
5. Classify what should be verified via a program versus read from the contract/source code: FIFO order, size, resize count, growth factor, effect of clear.

When using ArrayDeque, treat initial capacity as a **storage preparation estimate**. Program correctness should still rest on elements and order, while load limits and memory lifecycle should be decided explicitly at the application layer.
