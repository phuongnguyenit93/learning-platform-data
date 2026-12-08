# Arrays, Lists, and Trade-offs in Access, Insertion, and Deletion

Arrays and lists are frequently used supporting structures in algorithms: storing ordered datasets, managing state, iterating over elements, and performing updates. Although they all hold a sequence of elements, **fixed-size arrays, dynamic arrays, and linked lists** use different storage layouts, leading to different access, insertion, and deletion costs.

**Learning objectives:** distinguish these structures by storage layout and operation contracts; calculate the number of elements shifted during insertion/deletion; understand amortized cost in dynamic arrays; avoid mistaking `LinkedList` operations for `O(1)` when a positional lookup precedes them; and choose the right structure for operation frequency, memory, and data characteristics in Java 17+.

## 1. Arrays and lists: separating abstract semantics from implementation

A **list** is an ordered collection that may contain duplicate elements. Lists typically support reading the element at index `i`, modifying elements, inserting, and deleting. A list is an **abstract interface**; the underlying implementation determines the actual cost of each operation.

An **array** provides contiguous indexed slots from `0` to `length - 1`. A Java array has a fixed length once created. For example, `new int[4]` allocates four `int` slots, all initially `0`. Element values can be modified, but the `length` of that array object itself cannot change.

An algorithm can also use an array as a **capacity-backed buffer**: the physical array has `capacity` slots, while `size` tracks the currently valid elements, satisfying `0 ≤ size ≤ capacity`. Adding beyond capacity requires allocating a new array and copying; that operation does not grow the old array's length.

There are three common implementations:

- **Fixed array (`int[]`, `String[]`):** constant number of physical slots; direct index access. Order-preserving insertion or deletion requires shifting elements and updating `size` when used as a buffer.
- **Dynamic array (`ArrayList<E>`):** maintains an internal array storage of references and manages capacity and element count automatically. Fast index access; appending at the end is usually cheap; inserting/deleting at the middle or front requires shifting.
- **Doubly linked list (`LinkedList<E>`):** each element resides in a node with links to its predecessor and successor. Fast insertion/deletion at both ends; accessing an arbitrary index requires traversing nodes.

In Java, `List<E>` is only an **interface**. Seeing `List<Integer> data` does not allow concluding that `data.get(i)` is `O(1)`: you must know whether the runtime instance is `ArrayList`, `LinkedList`, or another implementation.

## 2. Cost comparison table

Let `n` be the current number of elements. The table assumes the standard RAM model where comparing and copying a single element are `O(1)`. Insertion and deletion costs assume **preserving the relative order** of remaining elements unless noted otherwise.

| Operation | Fixed array or array buffer | `ArrayList<E>` | `LinkedList<E>` |
|---|---|---|---|
| Read or write at valid index `i` | `O(1)` | `O(1)` for `get`/`set` | `O(n)` worst-case for `get`/`set(index)` |
| Traverse all `n` elements | `Θ(n)` | `Θ(n)` | `Θ(n)` |
| Append at the end | `O(1)` if space remains; `O(n)` if a larger array must be allocated | `O(1)` **amortized**; a resizing step can be `O(n)` | `O(1)` with `addLast` |
| Prepend at the beginning | `O(n)` due to shifting | `O(n)` due to shifting | `O(1)` with `addFirst` |
| Insert at arbitrary index `i` | `O(n)` worst-case | `O(n)` worst-case | `O(n)` to locate position; relinking once found is `O(1)` |
| Delete the last element | `O(1)` if managing logical `size` | `O(1)` with `remove(size-1)` | `O(1)` with `removeLast` |
| Delete the first element | `O(n)` when preserving order | `O(n)` | `O(1)` with `removeFirst` |
| Delete at arbitrary index `i` | `O(n)` worst-case | `O(n)` worst-case | `O(n)` to find node; unlinking an already located node is `O(1)` |
| Search for a value in an unsorted sequence | `O(n)` | `O(n)` with `contains`/`indexOf` | `O(n)` |
| Memory to store `n` elements | `O(n)` | `O(n)`, possibly with unused capacity | `O(n)`, plus nodes and links |

**Key points for reading the table accurately:**

1. `O(n)` worst-case does not mean every operation takes exactly `n` steps. For instance, removing the last element of an `ArrayList` is `O(1)`, while removing the first shifts nearly `n` elements.
2. `LinkedList` mid-list insertion via an **iterator already at the target position** can update links in `O(1)`, but if you only have an index or a value, locating the node already takes `O(n)`.
3. "Amortized `O(1)`" does not mean **every** append to `ArrayList` is `O(1)`; when capacity is exhausted, one call must copy the entire backing array.
4. Both implementations take `O(n)` space, yet constant factors differ greatly. `LinkedList` typically creates more objects and consumes more memory per element, while `ArrayList` may hold unused reference slots.

## 3. Arrays: fast access, order-preserving insert/delete requires shifting

Given a logical sequence of `n` elements at indices `0..n-1`, inserting `x` at index `i` with `0 ≤ i ≤ n` while preserving existing element order means shifting every element from `i` onward one slot to the right:

`a[n] = a[n-1], a[n-1] = a[n-2], ..., a[i+1] = a[i]`.

If the buffer has room, this requires exactly **`n - i` element shifts**. Inserting at the front (`i = 0`) shifts `n` elements; appending at the end (`i = n`) shifts `0` elements. If no space remains, a new array must be allocated and the data copied.

Deleting the element at `i` (`0 ≤ i < n`) while preserving order shifts all subsequent elements one slot to the left. The number of shifts is **`n - i - 1`**; deleting the last element shifts `0` times, while deleting the first shifts `n - 1` times.

Example:

~~~text
Initial:       [10, 20, 30, 40]     n = 4
Insert 15 at i=1:
Shift right    [20, 30, 40]         3 elements
Result:        [10, 15, 20, 30, 40] n = 5

Delete at i=2 (value 20):
Shift left     [30, 40]             2 elements
Result:        [10, 15, 30, 40]     n = 4
~~~

Java provides `System.arraycopy(src, srcPos, dest, destPos, length)` for copying array slices. It handles **overlapping** source and destination regions correctly. If `length` is `k`, the data work is still `O(k)` even though the code is a single method call. A common misconception is assuming one `arraycopy` call is `O(1)`.

### When order does not matter: delete by swapping with the last element

Suppose we store a collection where order **is irrelevant**, the index `i` is known, and the buffer has `size > 0`. We can do:

~~~java
values[i] = values[size - 1];
size--;
~~~

This is an illustrative snippet, not a complete Java program; `values` is the array and `size` is the logical count. Deletion at a known index takes `O(1)`, **but order is altered**. For example, deleting `20` from `[10, 20, 30, 40]` yields `[10, 40, 30]`. If you must **search** for the element by value before deleting, the search can still take `O(n)`.

Do not apply this technique when the algorithm relies on arrival order, sorted data, meaningful indices, or when other structures reference old positions.

## 4. `ArrayList`: dynamic arrays and amortized analysis

`ArrayList<E>` holds an ordered sequence at indices `0..size()-1` and manages its backing storage automatically. Note that **`size` differs from `capacity`**:

- `size` is the number of elements visible to the caller.
- `capacity` is the number of slots available before resizing is needed, managed internally; do not rely on the exact growth factor of a specific JDK version.
- When `size < capacity`, appending writes into the next free slot and increments `size`, typically `O(1)`.
- When capacity is full, a larger backing array must be allocated and existing references copied over, so **that specific append** takes `O(n)`.

Why is `add(E)` still called **`O(1)` amortized**? Under a geometric growth policy (increasing capacity by a factor greater than 1), the number of elements copied across successive expansions forms a geometric series. Across `m` appends starting from an empty list, total copies sum to `O(m)`; combined with `m` writes of the new elements, total time is `O(m)`. Thus, averaged over a **sequence of operations**, each append costs `O(1)`. This is amortized analysis, **not a guarantee that every individual append has a constant-time bound**.

In Java, `ArrayList` is documented as providing amortized constant-time appending; the exact capacity growth policy is an implementation detail, so algorithms should not depend on a specific growth ratio.

### Inserting/deleting at a specific index

For an `ArrayList<Integer> list` with `n` elements:

- `list.get(i)` and `list.set(i, x)`: `O(1)` for valid `i`.
- `list.add(x)`: `O(1)` amortized.
- `list.add(i, x)`: shifts `n - i` references, so `O(n)` worst-case.
- `list.remove(i)`: shifts `n - i - 1` references, so `O(n)` worst-case; removing the last element is `O(1)`.
- `list.remove(Integer.valueOf(x))`: finding the first occurrence can take `O(n)`, followed by shifting elements; `O(n)` total.

**Overload warning:** For `ArrayList<Integer>`, `remove(1)` invokes the `int index` overload to remove **index 1**, whereas `remove(Integer.valueOf(1))` invokes the `Object` overload to remove **value 1**. Confusing these two calls causes incorrect runtime behavior even though the syntax compiles.

### Memory overhead and element types

`ArrayList<Integer>` stores **references to `Integer` objects**, not raw primitive `int` values like `int[]`. For large numeric datasets, boxing, object headers, and references increase memory usage, allocations, and GC pressure. Asymptotic space complexity remains `O(n)` for both, yet storing millions of integers differs substantially in practice.

If the element count can be estimated ahead of time, `new ArrayList<>(expectedSize)` or `ensureCapacity(expectedSize)` reduces reallocations while appending. This **does not** eliminate the `O(n)` cost of front or middle insertions/deletions.

## 5. `LinkedList`: fast relinking given a node, slow index access

Java's `LinkedList<E>` is a **doubly linked list**. Conceptually, each node stores a value plus links to the previous and next nodes; the list holds head and tail references. Therefore:

- `addFirst(x)`, `addLast(x)`, `removeFirst()`, and `removeLast()` adjust a bounded number of links: `O(1)` (under valid preconditions).
- `get(i)` must traverse nodes to reach index `i`: `O(n)` worst-case. The implementation may traverse from the head or tail depending on `i`; this reduces steps for some indices, but does not make arbitrary access `O(1)`.
- `add(i, x)` and `remove(i)` generally must **locate the position** first, totaling `O(n)` worst-case.
- Once a `ListIterator<E>` is positioned at a node, `add`/`remove` through the iterator links/unlinks the node in `O(1)` for the relinking step; advancing the iterator to that position may still take `O(n)`.

For example, suppose you need to delete elements matching a condition while **traversing the entire list**. Iterating once across `n` nodes and calling `iterator.remove()` runs in `O(n)` total time if the predicate is `O(1)`. In contrast, looping `i` from `0` to `n - 1` and calling `linkedList.get(i)` on each iteration can take `O(n²)` due to repeated list traversals.

### Why `LinkedList` is not always faster

Each linked node requires extra link fields and is usually a separate heap object; nodes may live at non-contiguous memory addresses. Traversing a `LinkedList` often incurs higher memory-access, allocation, and GC overhead than traversing a dynamic array. Arrays and `ArrayList` achieve better cache locality in many workloads, even though both have `Θ(n)` traversal complexity under the RAM model.

If you need **frequent insertions/deletions at both ends**, `LinkedList` is an option. However, when the problem only requires a **stack or queue**, `ArrayDeque<E>` is usually the preferred Java choice thanks to its circular-array backing buffer that avoids per-element node allocation. `ArrayDeque` supports both-end additions and removals in `O(1)` amortized time, though it **does not support indexed `get(i)`** like `List`.

## 6. Total cost across an operation sequence matters more than a single operation

Algorithmic problems often involve **thousands or millions of operations**, so you must evaluate total cost over the whole sequence.

### Example A: repeatedly removing the first of `n` elements

Using `ArrayList` and calling `remove(0)` until empty shifts roughly:

`(n - 1) + (n - 2) + ... + 1 + 0 = n(n - 1)/2`

references. Total time is **`Θ(n²)`** even though each statement looks short. With `LinkedList.removeFirst()` or `ArrayDeque.removeFirst()`, each step takes `O(1)` (amortized for `ArrayDeque`), keeping the full sequence `O(n)`.

### Example B: repeatedly reading `n` elements by index

Looping `for (int i = 0; i < n; i++)` with `arrayList.get(i)` takes `Θ(n)` total time. With `linkedList.get(i)`, total cost can reach `Θ(n²)` because each call may traverse many nodes. If `LinkedList` is required for other reasons, iterate sequentially with `for (E x : linkedList)` or an iterator to keep traversal `Θ(n)`.

### Example C: finding and deleting an arbitrary value

Even though unlinking a `LinkedList` node is fast, knowing only the value `x` means you must **find** the node first. `LinkedList.remove(Object)` can still be `O(n)`; `ArrayList.remove(Object)` is also `O(n)`. Choosing a structure for **lookup-by-key** workloads requires considering an indexing mechanism (such as `HashMap` when appropriate) along with the cost of keeping it updated across insertions and deletions.

### Example D: keeping data sorted at all times

A sorted array or `ArrayList` can locate an insertion index via binary search in `O(log n)`, yet inserting there still shifts `O(n)` elements. `LinkedList` lacks `O(1)` random access, so you cannot blindly apply index-based binary search and claim `O(log n)`.

**Takeaway:** given a sequence of operations, build a frequency profile: how many indexed accesses, how many full scans, how many head/tail adds/removes, how many middle insertions/deletions, and how many searches by value. Choose the structure that minimizes **total cost**, not one isolated headline operation.

## 7. Complete Java 17+ example and exact output

The program below demonstrates ordered updates on an array buffer and `ArrayList`, relinking via `LinkedList`, and using `ArrayDeque` as a queue. It uses standard Java 17 APIs.

Save as `ListTradeoffsDemo.java`:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedList;
import java.util.List;
import java.util.ListIterator;

public class ListTradeoffsDemo {
    private static String activeValues(int[] data, int size) {
        return Arrays.toString(Arrays.copyOf(data, size));
    }

    public static void main(String[] args) {
        // Array has 6 physical slots, initially 3 logical slots hold values.
        int[] buffer = new int[6];
        buffer[0] = 10;
        buffer[1] = 20;
        buffer[2] = 30;
        int size = 3;

        // Insert 15 at index 1: shift two elements right.
        int insertAt = 1;
        System.arraycopy(buffer, insertAt,
                buffer, insertAt + 1, size - insertAt);
        buffer[insertAt] = 15;
        size++;
        System.out.println("Array insert: " + activeValues(buffer, size));

        // Delete index 2 (value 20): shift one element left.
        int deleteAt = 2;
        System.arraycopy(buffer, deleteAt + 1,
                buffer, deleteAt, size - deleteAt - 1);
        size--;
        buffer[size] = 0; // Clear old value in slot no longer in logical sequence.
        System.out.println("Array delete: " + activeValues(buffer, size));

        ArrayList<Integer> dynamic = new ArrayList<>(List.of(10, 20, 30));
        dynamic.add(1, 15);
        dynamic.remove(2); // Remove by index, not by value.
        System.out.println(
                "ArrayList: " + dynamic + ", get(1)=" + dynamic.get(1));

        LinkedList<Integer> linked = new LinkedList<>(List.of(10, 20, 30));
        linked.addFirst(5);
        linked.addLast(40);

        // Search with iterator and remove the exact node reached.
        ListIterator<Integer> cursor = linked.listIterator();
        while (cursor.hasNext()) {
            if (cursor.next() == 20) {
                cursor.remove();
                break;
            }
        }
        System.out.println("LinkedList: " + linked);

        ArrayDeque<Integer> queue = new ArrayDeque<>();
        queue.addLast(10);
        queue.addLast(20);
        System.out.println(
                "Queue pop: " + queue.removeFirst()
                        + ", next=" + queue.peekFirst());
    }
}
~~~

Compile and run:

~~~bash
javac ListTradeoffsDemo.java
java ListTradeoffsDemo
~~~

Expected output:

~~~text
Array insert: [10, 15, 20, 30]
Array delete: [10, 15, 30]
ArrayList: [10, 15, 30], get(1)=15
LinkedList: [5, 10, 30, 40]
Queue pop: 10, next=20
~~~

**Explanation and costs:**

- `buffer` (`int[6]`) has capacity 6 but initially 3 logical elements. Inserting at `i = 1` shifts `20` and `30`; subsequently deleting at `i = 2` shifts only `30`. Calling `Arrays.copyOf` inside `activeValues` allocates a temporary array in `O(size)` for printing, which is **not part of the insertion/deletion cost** being demonstrated.
- `dynamic.add(1, 15)` inserts in the middle and `dynamic.remove(2)` deletes the element at index `2`. `dynamic.get(1)` accesses by index in `O(1)`.
- `linked.addFirst(5)` and `linked.addLast(40)` are both `O(1)`. The iterator `while` loop searches for `20`; the **search step** traverses elements, while `cursor.remove()` once positioned at the target node is `O(1)`.
- `queue.addLast` and `queue.removeFirst` model a FIFO queue. Both `LinkedList` and `ArrayDeque` support two-ended operations, but `ArrayDeque` is the pragmatic default when `LinkedList`-specific features are not required.

Time spent printing to stdout and building string representations scales with the number of printed elements. When benchmarking algorithms on very large datasets, separate **data processing** from printing the entire result.

## 8. Choosing structures by operation pattern

| Primary need | Usually suitable structure | Why |
|---|---|---|
| Fixed size, heavy arithmetic by index | `int[]`, `long[]`, or matching primitive array | `O(1)` access, low object overhead compared to boxed collections |
| Variable size, frequent indexed reads and tail appends | `ArrayList<E>` | `O(1)` `get`, `O(1)` amortized append, cache-friendly traversal |
| Ordered sequence with frequent adds/removes at both ends | `ArrayDeque<E>` if `List` API not needed; `LinkedList<E>` if linked-list semantics needed | Fast at both ends, avoids shifting all elements |
| Deleting elements matching a condition during iteration | `Iterator.remove()` per contract or `removeIf` | Avoids mutating structure directly inside `for-each` |
| Holding a linked cursor via iterator with frequent local inserts/deletes | `LinkedList<E>` can help | Fast relinking **once position is already held** |
| Heavy random access | Array or `ArrayList` | Avoids node traversal like `LinkedList` |
| Frequent middle inserts/deletes while also looking up by index | Do not default to `LinkedList` | `O(n)` index lookup usually negates relinking speed |
| Queue for BFS, stack for iterative DFS | `ArrayDeque<E>` | `addLast`/`removeFirst` or `addLast`/`removeLast` fit well |
| Keeping data sorted across many updates | Consider trees, heaps, or appropriate indices | Sorted sequences search fast, yet insert/delete can still be `O(n)` |

**BFS algorithm example:** a queue frequently appends at the tail and removes from the head. If you use `ArrayList.remove(0)` to dequeue, element shifts can accumulate to `Θ(n²)`. Using `ArrayDeque` with `addLast`/`removeFirst` keeps total queue operation cost at `O(n)` amortized for `O(n)` enqueues/dequeues, aside from the separate cost of inspecting graph neighbors.

## 9. Distinguishing Java APIs that look like lists

**`List.of(...)`** creates an **unmodifiable** list; calling `add`, `remove`, or `set` throws `UnsupportedOperationException`. Do not use it directly when the algorithm requires mutating the list; wrap it with `new ArrayList<>(List.of(...))` or `new LinkedList<>(List.of(...))`.

**`Arrays.asList(...)`** returns a fixed-size list **backed by the original array**: `set` modifies the corresponding array element, whereas `add`/`remove` are unsupported because they alter size. Beware of `Arrays.asList(intArray)`: if `intArray` is an `int[]`, the result is a list **containing one single `int[]` element**, not a `List<Integer>` of its numbers.

**`subList(from, to)`** is a **view** over a slice of the parent list per the `List` contract; valid operations on the view mutate the backing list. Structurally modifying the parent list outside the view while the view is still in use yields undefined behavior for the view. To get an independent list, use `new ArrayList<>(list.subList(from, to))`, accepting the slice-copy cost.

**Mutating during traversal:** never call `list.remove(...)` directly inside a `for-each` loop expecting traversal to continue reliably. For standard fail-fast lists, modifying structure outside the iterator can throw `ConcurrentModificationException`; this is a best-effort bug-detection mechanism, not a thread-synchronization guarantee. Use `Iterator.remove()`, `removeIf`, or an index loop written carefully to account for shifted indices.

**Index bounds and emptiness:** valid read/remove indices are `0 ≤ i < size`, while valid insertion indices for `add(i, x)` are `0 ≤ i ≤ size`. `LinkedList.removeFirst()` and `ArrayDeque.removeFirst()` throw `NoSuchElementException` when empty; `pollFirst()` returns `null` when empty per the `Deque` contract, though `ArrayDeque` prohibits storing `null` elements. Choose the API matching how emptiness should be signaled.

## 10. Memory trade-offs, data locality, and practical factors

Big-O notation `O(n)` only describes growth rate, not **byte count**, object count, or cache behavior:

- An `int[n]` array holds roughly `4n` bytes of integer data, plus JVM-dependent object header and alignment. A `long[n]` array holds roughly `8n` bytes of elements. A `String[]` holds **references**; the string contents themselves reside in separate objects.
- `ArrayList<Integer>` holds an array of `Integer` references rather than `int[]`. Many distinct values require `Integer` objects and associated memory; `ArrayList` may also reserve capacity beyond `size`.
- `LinkedList<Integer>` typically allocates a dedicated node object with prev, next, and value references per element. Traversing many nodes can hurt cache efficiency and add GC pressure even though theoretically still `Θ(n)`.
- Middle insertions/deletions in arrays copy many elements, yet contiguous memory copying is heavily optimized in hardware/runtime. Thus, never conclude `LinkedList` is guaranteed faster than `ArrayList` solely from a Big-O table.
- `ArrayDeque` uses a resizable circular buffer. It avoids shifting all elements on head removal and avoids per-node link overhead, but does not offer `List` indexed access.

When `n` is very large or memory limits are tight, estimate the backing array, element objects, linked nodes, GC overhead, temporary buffers, and call stack. When the final choice depends on real-world performance, benchmark on representative near-limit datasets. Do not treat a single ad-hoc JVM timing run as definitive algorithmic proof.

## 11. Common pitfalls, boundary tests, and review checklist

| Pitfall | Consequence | How to avoid |
|---|---|---|
| Confusing logical `size` with `array.length` | Iterating unused slots or writing past capacity | Maintain invariant `0 ≤ size ≤ capacity` and use `size` |
| Shifting left-to-right during insertion | Overwrites source elements before copying them | When writing manual insert loops, shift **right-to-left** or use `System.arraycopy` |
| Order-preserving delete without shifting | Misaligned data or unwanted duplicate entries | Shift `n - i - 1` elements left and decrement `size` |
| Calling `remove(1)` intending to remove value `1` from `List<Integer>` | Removes element at index `1` | Use `remove(Integer.valueOf(1))` to delete by value |
| Assuming `LinkedList.add(i, x)` is always `O(1)` | Ignores cost of locating node at index `i` | Separate **locating the position** from **updating links** |
| Calling `LinkedList.get(i)` inside an index loop | Repeated node traversal, potentially `O(n²)` | Use an iterator or `for-each` for sequential traversal |
| Using `ArrayList.remove(0)` as a queue | Can shift `Θ(n²)` elements total | Use `ArrayDeque` or an appropriate queue structure |
| Picking `List.of`/`Arrays.asList` then calling add/remove | `UnsupportedOperationException` | Know mutable vs. fixed-size vs. unmodifiable contracts upfront |
| Choosing solely by Big-O | Unexpected RAM, allocation, GC, or cache-miss costs | Consider operation mix, element types, and resource budgets |

**Boundary cases to test yourself:**

1. Empty array/list (`size = 0`): inserting at index `0` works on mutable lists; reading/deleting at `0` is invalid.
2. Single-element list: removing head and removing tail both yield empty; avoid accessing elements after removal.
3. Inserting at `i = 0` and `i = n`; deleting at `i = 0` and `i = n - 1`; verify exact shift counts.
4. Inserting when an array is at full capacity: must resize or report full per contract; never write past `length`.
5. Deleting duplicate values: removing by value removes a single occurrence; removing by index removes only that slot.
6. Iterating and deleting multiple adjacent elements: avoid skipping elements due to shifted indices.
7. High-operation-count tests: benchmark total cost near limits, e.g., many head inserts/deletes interleaved with reads and updates.

**Structure selection checklist:** Does order need to be preserved? Is size known upfront? Is indexed access or sequential scan dominant? Do inserts/deletes occur at the head, tail, or middle? Does "known position" mean an index, an iterator, or only a value? Do you need many primitive values with tight memory bounds? Can the **entire sequence's** cost withstand the maximum `n` bound?

A structure is appropriate when it upholds the required ordering and access semantics while minimizing the cost of **the operations that actually occur in the algorithm**.
