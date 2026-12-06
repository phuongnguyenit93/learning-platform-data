# Stacks, queues, and deques across implementations

## Learning objectives

After this lesson, you can:

- Distinguish a stack, a queue, and a double-ended queue (deque) by their element access rules.
- Describe the operations to insert, remove, and inspect elements at each end of the structure.
- Compare implementations using dynamic arrays, circular buffers, and linked lists.
- Analyze worst-case time, amortized time, and memory of the operations.
- Explain why deleting from the front of a plain array usually costs \(O(n)\), whereas advancing an index in a circular buffer only costs \(O(1)\).
- Understand the cost of expanding a dynamic array and prove that appending at the back takes \(O(1)\) amortized time.
- Choose a structure suited to access patterns, capacity limits, and performance requirements.
- Recognize the effects of node allocation, pointers, memory locality, and synchronization in multithreaded programs.

## 1. Abstract data types and implementations

Stack, queue, and deque are abstract data types (ADTs). An ADT describes the operations a user is allowed to perform and their semantics. How data is stored internally is an implementation decision.

The three structures differ primarily in where elements may be inserted and removed:

- **Stack:** inserts and removes at the same end, following LIFO (Last In, First Out). The most recently added element is removed first.
- **Queue:** inserts at the back and removes at the front, following FIFO (First In, First Out). Elements that arrive earlier are removed earlier.
- **Deque (double-ended queue):** allows inserting and removing at both the front end and the back end.

One ADT can have multiple implementations. A stack can use a dynamic array or a linked list. A queue can use a circular buffer or a linked list with front and back pointers. A deque usually uses a circular array or a doubly linked list.

When analyzing complexity, the implementation must be stated. The statement “inserting into a queue is \(O(1)\)” is only true when the structure is designed to append in constant time, such as a queue using a circular buffer or a linked list with a tail pointer. If a plain array is used and every front deletion must shift all remaining elements, removing from the front is \(O(n)\).

## 2. Stacks: LIFO and basic operations

A stack only allows accessing the element at the top. Common operations:

- **push(x):** add \(x\) onto the top.
- **pop():** retrieve and remove the top element.
- **top() or peek():** inspect the top element without removing it.
- **isEmpty():** check whether the stack is empty.
- **size():** return the number of elements.

For example, calling push A, push B, push C in order places the elements from bottom to top as A, B, C. Three pops return C, B, A.

Stacks commonly appear in:

- Call stacks and recursion handling.
- Bracket matching and expression parsing.
- Depth-first graph traversal (DFS).
- Backtracking and storing choices to undo.
- Temporary storage for algorithms that need to process elements in reverse order.

### Stack invariants

A correct stack implementation must ensure:

1. Only the top element is removed or inspected.
2. After push, the new element becomes the top.
3. After pop, the element immediately below becomes the new top.
4. No element is read or removed when the stack is empty.
5. The number of elements always stays within the structure's capacity limit.

These invariants help verify both correctness and operation costs.

## 3. Implementing a stack with a dynamic array

A dynamic array stores elements contiguously in memory and maintains two quantities:

- **size:** the current number of elements.
- **capacity:** the number of allocated slots.

Valid elements lie in the index range from 0 to size - 1. The stack top sits at position size - 1.

~~~text
push(x):
    if size == capacity:
        grow()
    data[size] = x
    size = size + 1

pop():
    if size == 0:
        report empty
    size = size - 1
    return data[size]

top():
    if size == 0:
        report empty
    return data[size - 1]
~~~

If room remains, push only writes to the next slot and increments size, costing \(O(1)\). If the array is full, grow must allocate a larger region and copy existing elements. That push can cost \(O(n)\).

Because expansion does not occur on every push, we analyze amortized cost in a later section. With a geometric capacity growth strategy, push takes \(O(1)\) amortized time, even though the worst-case time of a single isolated push remains \(O(n)\).

Pop and top only access or decrement size at the end of the array, so they cost \(O(1)\) if no array shrinking is performed. If an implementation automatically shrinks when the array becomes too sparse, a pop can have to copy \(O(n)\) elements; an appropriate threshold policy keeps the amortized cost at \(O(1)\).

### Capacity and memory

If a stack has \(n\) elements and capacity \(C\), array memory is \(O(C)\), with \(C\geq n\). When capacity is only a constant factor larger than size, memory remains \(O(n)\). However, unused capacity may exist due to over-allocation.

The advantage of a dynamic array is that elements lie contiguously, with little per-element overhead and usually good memory locality. The disadvantage is that expansion must copy data and may require a new large memory region while the old region has not yet been freed.

## 4. Implementing a stack with a singly linked list

A singly linked list consists of nodes. Each node contains a value and a pointer to the next node. A stack can use a head pointer pointing to the top.

~~~text
push(x):
    node = new Node(x)
    node.next = head
    head = node

pop():
    if head == null:
        report empty
    node = head
    result = node.value
    head = head.next
    node.next = null
    reclaim(node)
    return result

top():
    if head == null:
        report empty
    return head.value
~~~

Push creates a new node and links it at the front of the list. Pop removes the first node and updates head. Both operations only update a few pointers, so the structural work is \(O(1)\). Top is also \(O(1)\).

In the pseudocode, reclaim denotes returning the detached node to the allocator or letting the runtime collect it when no references remain. The value to return is saved before reclaiming the node.

Memory for \(n\) nodes is \(O(n)\), yet each node needs an extra pointer and allocation metadata. Compared to an array, a list usually has larger memory overhead and nodes may be scattered, reducing CPU cache locality.

A linked list does not need to reallocate everything when element count grows. However, creating and destroying each node incurs allocator cost, which can make real-world performance worse than an array even though operation bounds are both \(O(1)\).

## 5. Queues: FIFO and basic operations

A queue has two ends with different roles:

- **front:** the end where elements are removed.
- **back or rear:** the end where elements are added.

Common operations:

- **enqueue(x):** add \(x\) to the back of the queue.
- **dequeue():** retrieve and remove the element at the front of the queue.
- **front():** inspect the front element without removing it.
- **isEmpty():** check whether the queue is empty.
- **size():** return the number of elements.

For example, enqueue A, enqueue B, enqueue C yields the removal order A, B, C.

Queues are commonly used in:

- BFS and level-order traversal.
- Task scheduling in arrival order.
- Message and event queues.
- Producer-consumer buffers.
- Simulating customer service or request processing systems.

### Queue invariants

A correct queue must ensure:

1. enqueue adds the element after the element currently at the back.
2. dequeue removes the oldest element still in the queue.
3. front always points to the element to be removed next.
4. When the queue is empty, both front and back must be handled consistently.
5. Each element that was enqueued and not yet dequeued must appear exactly once in the structure.

## 6. Why is a plain array usually not a good queue implementation?

One can store a queue in an array and use the front position. However, if each dequeue removes the front element by shifting all remaining elements left:

~~~text
dequeue():
    if size == 0:
        report empty
    result = data[0]
    for i = 1 .. size - 1:
        data[i - 1] = data[i]
    size = size - 1
    return result
~~~

A single dequeue must shift up to \(n-1\) elements, costing \(O(n)\). If \(n\) consecutive dequeues are performed, total work can be:

\[
(n-1)+(n-2)+\cdots+1=\Theta(n^2).
\]

This is unnecessary cost caused by the representation. A queue only needs to know where the front element is; it does not need to move it back to index 0 after every removal.

A better way is to maintain front and back indices, allowing them to move through the array. Upon reaching the end of the memory region, the index wraps back to the beginning of the array. This forms a circular buffer.

## 7. Queue with a circular buffer

A circular buffer (or ring buffer) uses an array of capacity \(C\), along with two quantities:

- **head:** the index of the front element of the queue.
- **size:** the current number of elements.

The position of the \(j\)-th element, counted from the front of the queue, is:

\[
index(j)=(head+j)\bmod C.
\]

Because indices are taken modulo \(C\), the memory region is treated like a circle. When passing the last slot, the next step wraps back to the first slot.

To enqueue:

1. Check that the queue has space.
2. Compute the back position as \((head+size)\bmod C\).
3. Write the element at that position.
4. Increment size.

To dequeue:

1. Check that the queue is not empty.
2. Retrieve the element at head.
3. Advance head modulo capacity.
4. Decrement size.

~~~text
enqueue(x):
    if size == capacity:
        handle full buffer
    tail = (head + size) mod capacity
    data[tail] = x
    size = size + 1

dequeue():
    if size == 0:
        report empty
    result = data[head]
    head = (head + 1) mod capacity
    size = size - 1
    return result

front():
    if size == 0:
        report empty
    return data[head]
~~~

Each operation only computes a few indices and reads or writes one slot, so it costs \(O(1)\) when capacity is already available and no expansion is needed.

### Distinguishing empty and full

If only head and tail are used, some implementations can struggle to distinguish an empty queue from a full queue when both indices are equal. There are three common ways:

- Store size explicitly.
- Reserve one empty slot to distinguish the two states.
- Use a separate flag indicating full or empty.

Using head and size is easy to describe:

- Empty when size = 0.
- Full when size = capacity.
- Back position when adding is \((head+size)\bmod capacity\).

This convention must be clearly defined and used consistently across all operations.

## 8. Fixed circular queues and expandable circular queues

A fixed ring buffer has a preset capacity. Enqueueing when full must choose a policy:

- Reject the new element and report an error.
- Wait until space becomes available, in a concurrent system.
- Overwrite the oldest element, if application semantics allow it.

One must not arbitrarily overwrite in a standard FIFO queue, because doing so loses unread data.

An expandable circular queue allocates a larger array when full, then copies elements in proper logical order into the new region. If capacity grows geometrically, enqueue takes \(O(1)\) amortized time. A single isolated expansion can still cost \(O(n)\).

When copying, the front element must be placed at index 0 of the new array, preserving the order from front to back. One cannot copy the old array directly by physical indices if the queue has wrapped around the end of the array.

## 9. Queue with a linked list having head and tail

A queue can use a singly linked list with two pointers:

- head points to the first node, to be dequeued.
- tail points to the last node, where enqueue appends a new node.

~~~text
enqueue(x):
    node = new Node(x)
    node.next = null

    if tail == null:
        head = node
        tail = node
    else:
        tail.next = node
        tail = node

dequeue():
    if head == null:
        report empty

    node = head
    head = head.next
    node.next = null

    if head == null:
        tail = null

    result = node.value
    reclaim(node)
    return result
~~~

Enqueue links a node at tail; dequeue removes the node at head. Both only update a few pointers, so structural time is \(O(1)\).

After retrieving the value, the detached node should be returned to the allocator or left for the runtime to collect. In manual memory management environments, omitting this step can cause memory leaks.

An important edge case is a queue with only one node. After dequeue, head becomes null and tail must also be set to null. If one forgets to update tail, the next enqueue can link onto a node already removed from the queue.

Memory is \(O(n)\), plus per-node overhead. A list is suitable when queue size fluctuates heavily or when avoiding copying during capacity growth is desired. A circular array usually has advantages in locality and overhead if a reasonable capacity bound is known.

## 10. Deque: inserting and removing at both ends

A deque supports four main operations:

- **pushFront(x):** add \(x\) at the front end.
- **pushBack(x):** add \(x\) at the back end.
- **popFront():** remove the element at the front end.
- **popBack():** remove the element at the back end.

Usually there are also:

- **front():** inspect the front element.
- **back():** inspect the back element.
- **size() and isEmpty().**

A deque is more general than stacks and queues:

- A stack can be simulated with a deque by using only one end.
- A queue can be simulated with a deque by adding at the back and removing at the front.
- A deque allows both ends to insert or remove, making it useful in sliding window algorithms, 0-1 BFS, and double-ended scheduling.

### Deque invariants

A deque must preserve logical order from front to back. Any operation at one end must not change the relative order of the remaining elements. When there is only one element, front and back refer to that same element. When empty, both inspect and remove operations must report the empty state according to the defined interface.

## 11. Deque with a circular array

A circular array is a common deque implementation. Maintain:

- Array data with capacity slots.
- head as the physical index of the front element.
- size as the number of stored elements.

The element at logical position \(j\) lies at:

\[
(head+j)\bmod capacity,
\qquad 0\leq j<size.
\]

To insert at the front:

\[
head'=(head-1+capacity)\bmod capacity.
\]

Then write the value at data[head'] and increment size.

To insert at the back, write at:

\[
(head+size)\bmod capacity.
\]

When deleting at the front, advance head modulo capacity and decrement size. When deleting at the back, only decrement size; the old back element sits at:

\[
(head+size-1)\bmod capacity.
\]

~~~text
pushFront(x):
    ensureSpace()
    head = (head - 1 + capacity) mod capacity
    data[head] = x
    size = size + 1

pushBack(x):
    ensureSpace()
    tail = (head + size) mod capacity
    data[tail] = x
    size = size + 1

popFront():
    if size == 0:
        report empty
    result = data[head]
    head = (head + 1) mod capacity
    size = size - 1
    return result

popBack():
    if size == 0:
        report empty
    tail = (head + size - 1) mod capacity
    result = data[tail]
    size = size - 1
    return result
~~~

If space remains in the array, all four operations cost \(O(1)\). If expansion and copying are needed, an insertion can cost \(O(n)\), yet with geometric capacity growth, amortized time remains \(O(1)\).

When expanding, elements must be copied in logical order. If elements are currently wrapped around the end of the array, copying directly from data[0] to data[size-1] will be wrong. The safe way is for each logical index \(j\), copy from data[(head+j) mod capacity] to position \(j\) in the new array, then set head = 0.

## 12. Deque with a doubly linked list

A doubly linked list has each node store:

- Value.
- Pointer prev to the previous node.
- Pointer next to the next node.

The deque keeps head and tail. Adding or removing at either end only needs to update a few links.

~~~text
pushFront(x):
    node = new Node(x)
    node.prev = null
    node.next = head

    if head != null:
        head.prev = node
    else:
        tail = node

    head = node

pushBack(x):
    node = new Node(x)
    node.next = null
    node.prev = tail

    if tail != null:
        tail.next = node
    else:
        head = node

    tail = node

popFront():
    if head == null:
        report empty
    node = head
    result = node.value
    head = node.next
    if head != null:
        head.prev = null
    else:
        tail = null
    node.next = null
    reclaim(node)
    return result

popBack():
    if tail == null:
        report empty
    node = tail
    result = node.value
    tail = node.prev
    if tail != null:
        tail.next = null
    else:
        head = null
    node.prev = null
    reclaim(node)
    return result
~~~

Link updates at both ends take \(O(1)\) time. Memory is \(O(n)\), yet each node needs two pointers instead of one. A doubly linked list is suitable when insertion and deletion at both ends are needed without moving elements.

The pseudocode uses reclaim to denote reclaiming the detached node. In a garbage-collected runtime, the node becomes eligible for collection when no references remain; in manual management, it must be freed according to ownership rules.

If only a singly linked list is used, deleting at the back usually requires finding the node preceding tail, costing \(O(n)\), unless an extra structure is maintained to access the preceding node. This is why deques use doubly linked lists when symmetric operations at both ends are needed.

## 13. Comparing operation complexities

The table below uses the following assumptions:

- Dynamic arrays grow capacity geometrically.
- Ring buffers can expand when full.
- Linked lists have the necessary head/tail pointers.
- Element values have constant size.
- The cost of allocating a node is treated as \(O(1)\) for the structural operation model; actual allocator cost may differ.
- For removal operations, worst-case in the table assumes no automatic array shrinking; if shrinking occurs, a removal that triggers shrinking can cost \(O(n)\).

| Structure and implementation | Operation | Amortized time | Single-operation worst-case time |
|---|---|---:|---:|
| Stack via dynamic array | push | \(O(1)\) | \(O(n)\) when expanding |
| Stack via dynamic array | pop, top | \(O(1)\) | \(O(1)\), if not shrinking |
| Stack via singly linked list | push, pop, top | \(O(1)\) | \(O(1)\) for node updates |
| Queue via plain array with shifting | enqueue back | \(O(1)\) | \(O(n)\) when expanding |
| Queue via plain array with shifting | dequeue front | \(O(n)\) | \(O(n)\) |
| Queue via dynamic ring buffer | enqueue | \(O(1)\) | \(O(n)\) when expanding |
| Queue via dynamic ring buffer | dequeue, front | \(O(1)\) | \(O(1)\), if not shrinking |
| Queue via head/tail list | enqueue, dequeue, front | \(O(1)\) | \(O(1)\) for node updates |
| Deque via dynamic circular array | pushFront, pushBack | \(O(1)\) | \(O(n)\) when expanding |
| Deque via dynamic circular array | popFront, popBack | \(O(1)\) | \(O(1)\), if not shrinking |
| Deque via doubly linked list | insert/remove at both ends | \(O(1)\) | \(O(1)\) for node updates |

Operations to inspect front or back elements are usually \(O(1)\) if the implementation has the corresponding pointer or index. Checking emptiness and getting size are also usually \(O(1)\) if size is stored.

If a linked list does not store tail, enqueue at the back can require traversing the whole list and cost \(O(n)\). If a deque lacks prev pointers, popBack can cost \(O(n)\). Therefore, one should not state complexity by ADT name alone while ignoring the fields and pointers the implementation maintains.

## 14. Amortized cost of a dynamic array

A dynamic array may have to copy all elements when capacity runs out. If capacity increases by exactly one slot each time, a sequence of \(n\) insertions can require:

\[
1+2+\cdots+(n-1)=\Theta(n^2)
\]

copies. Therefore, a geometric growth strategy is crucial.

Suppose initial capacity is 1 and each time it is full it doubles:

\[
1,2,4,8,\ldots,2^k.
\]

After inserting \(n\) elements, the number of expansions is \(O(\log n)\). The total number of elements copied across all expansions is bounded by:

\[
1+2+4+\cdots+2^{k-1}
=2^k-1
=O(n),
\]

because \(2^k\) is the final capacity and is smaller than a constant multiple of \(n\).

Besides the copies, each push performs one write operation. Across \(n\) pushes, the total number of basic write operations is \(n\). Total work is \(O(n)\), so the amortized average cost for one push is \(O(1)\).

### Example with 9 insertions

Suppose capacity doubles starting from 1:

| Elements before insertion | Capacity before | Action |
|---:|---:|---|
| 0 | 1 | Direct write |
| 1 | 1 | Expand to 2, copy 1 element |
| 2 | 2 | Expand to 4, copy 2 elements |
| 4 | 4 | Expand to 8, copy 4 elements |
| 8 | 8 | Expand to 16, copy 8 elements |

Only a few pushes cause copying, yet each of those has a large cost. Amortized analysis divides the total cost of the entire sequence of operations by the number of operations, instead of letting the most expensive one represent every operation.

### Why is not every push \(O(1)\) worst-case?

A push right when the array is full must allocate a new region and copy \(n\) elements, so that operation alone is \(O(n)\). The amortized \(O(1)\) result only states that the total cost of a sequence of \(n\) pushes is \(O(n)\), not that every single operation takes constant time.

## 15. Amortized cost when shrinking an array

If an array shrinks as soon as it is half full or shrinks whenever size decreases by one slot, the program can repeatedly expand and shrink, causing many copies.

A common policy is:

- Grow when size = capacity.
- Shrink when size is less than or equal to one quarter of capacity.
- When shrinking, halve capacity, but not below a minimum capacity.

The one-quarter threshold creates a gap between grow and shrink conditions. After doubling, many deletions are required before reaching the shrink threshold; after halving, many insertions are required before reaching the grow threshold. This gap prevents two large copy operations from occurring back-to-back repeatedly.

With an appropriate threshold policy, push and pop on a dynamic array can have \(O(1)\) amortized cost. However, a single isolated operation can still cost \(O(n)\) when grow or shrink occurs.

If an application needs tightly bounded per-operation latency, such as real-time processing, average amortized cost may not be sufficient. One may need a fixed-capacity structure, preallocation, or a structure supporting growth without full copying.

## 16. Memory and data locality

Two implementations with the same asymptotic complexity can still differ significantly in memory and real-world runtime.

### Dynamic arrays and circular arrays

- Elements are stored contiguously.
- No per-element pointer is needed.
- Sequential access has good cache locality.
- Capacity can exceed size, leaving empty slots.
- When expanding, a new region and element copying are needed.

### Linked lists

- Each node has one or more extra pointers.
- Nodes may be scattered in the heap.
- Sequential traversal must follow pointers, making it hard to leverage prefetching and cache lines.
- Adding or removing at front/back does not move other elements.
- Allocating individual nodes can create overhead and fragmentation.

With small elements and large counts, pointer overhead can take a substantial fraction. With large elements or frequent insertions/deletions at many positions, the benefit of avoiding copying can outweigh that overhead.

One cannot conclude that arrays are always faster than lists or vice versa from Big-O alone. One must consider element size, expansion frequency, access patterns, and the runtime environment's allocator.

## 17. Edge cases and implementation bugs

Some common bugs when implementing a stack, queue, or deque:

- **Pop or dequeue when empty:** must report an error, return a failure status, or use a clearly agreed sentinel value.
- **Confusing full with empty in a ring buffer:** requires size, a flag, or a reserved slot.
- **Forgetting to update tail when a queue becomes empty:** the next enqueue may link wrongly.
- **Forgetting to update both head and tail when a deque removes the last element:** the structure may keep stale pointers.
- **Using modulo with capacity 0:** must allocate a positive initial capacity or handle it separately.
- **Forgetting wrap-around when expanding:** must copy in logical order.
- **Mishandling negative indices when stepping head backward in a circular deque:** modulo on negative values can be negative in some languages; add capacity before taking the remainder.
- **Letting capacity overflow integer bounds:** must bound size and check before doubling.
- **Keeping references to removed elements:** in GC environments, clear references if objects should not stay alive; in manual management, free according to ownership rules.
- **Assuming concurrent operations are safe:** ordinary structures are not automatically thread-safe.

Edge cases should be tested with empty state, one element, full capacity, wrap-around, expansion, and shrinking.

## 18. Data structures in algorithms and real systems

Structure selection directly impacts the total cost of an algorithm.

### BFS using a queue

BFS needs to take the earliest discovered vertex and append new vertices at the back. A queue with \(O(1)\) enqueue and dequeue helps BFS achieve \(O(V+E)\) time when using adjacency lists and constant-cost visited marking operations.

If a plain array is used and all elements are shifted after every dequeue, total queue cost can increase significantly, losing the desired bound.

### Iterative DFS using a stack

DFS can use a stack to store vertices or states to process. Push and pop at the same end match LIFO. A dynamic-array stack is usually simple and has good locality; a linked list is useful when front insert/delete without contiguous capacity is desired.

### Sliding window using a deque

In the problem of finding the maximum or minimum of every window of length \(k\), a deque can store candidate indices in monotonic order. As the window slides:

- Remove indices outside the window from the front.
- Remove inferior candidates from the back.
- Append the new index at the back.

Each index is added to and removed from the deque at most once, so total time is \(O(n)\), even though the number of operations in one iteration can be more than one.

### 0-1 BFS using a deque

For graphs with edge weights only 0 or 1, when traversing a weight-0 edge, the new state can be added to the front of the deque; for a weight-1 edge, added to the back. This two-ended usage supports processing in appropriate distance order and yields an \(O(V+E)\) algorithm with an appropriate graph representation.

These examples show that algorithm efficiency depends not only on the number of arithmetic operations in a formula, but also on the cost at which the data structure supports the required operations.

## 19. Queues and deques in concurrent environments

In multithreaded systems, queues are often used to pass work between producers and consumers. However, an ordinary queue structure is not automatically safe when multiple threads update it concurrently.

A synchronized implementation may use mutexes or locks to protect operations. Then operation time includes not only updating indices or pointers, but also acquiring locks, waiting on locks, and contention.

Some lock-free or wait-free queues can reduce waiting in certain models, yet their design is more complex. One must analyze the number of atomic operations, memory reclamation mechanisms, and progress guarantees instead of assuming every operation takes constant wall-clock time.

For a ring buffer with a single producer and a single consumer, a specialized design can reduce synchronization. Yet if there are multiple producers or multiple consumers, additional coordination mechanisms are needed to avoid overwriting, duplicate reads, or observing inconsistent states.

## 20. Choosing the right implementation

| Need | Usually suitable implementation | Reason |
|---|---|---|
| General stack, top access | Dynamic array | \(O(1)\) amortized push, good locality |
| Resizable stack needing front insert/delete | Singly linked list | \(O(1)\) push/pop at head |
| Queue with clear capacity limit | Fixed ring buffer | \(O(1)\) enqueue/dequeue, no copying |
| Queue with variable size | Dynamic ring buffer | \(O(1)\) amortized at both ends |
| Queue needing per-element allocation | Singly linked list with head/tail | \(O(1)\) enqueue/dequeue |
| General deque, prioritizing locality | Dynamic circular array | \(O(1)\) amortized both-end operations |
| Deque needing stable nodes and both-end insert/delete | Doubly linked list | \(O(1)\) updates at both ends |

To choose, consider:

1. Is the maximum element count known in advance?
2. Is insertion/deletion needed at one end or both ends?
3. Is worst-case latency required, or is good total time enough?
4. Are elements small or large?
5. Is memory tightly constrained?
6. Will the structure be accessed from multiple threads?
7. Do element references or addresses need to stay stable after new elements are added?

If only a standard stack or queue is needed, a dynamic array or ring buffer is usually a compact choice. If operations at both ends are needed and moving elements is undesirable, use a circular-array deque or doubly linked list depending on locality and allocation requirements.

## 21. Cost analysis procedure

When evaluating a stack, queue, or deque implementation, follow these steps:

1. **List operations:** push, pop, enqueue, dequeue, front/back insert/remove, peek, and size check.
2. **Identify data positions:** front of array, back of array, head, tail, or circular indices.
3. **Count moved elements:** if an operation must shift or copy \(n\) elements, the cost is \(O(n)\).
4. **Separate normal and expansion operations:** record regular cost separately from reallocation cost.
5. **Amortized analysis:** sum total elements copied over an operation sequence and divide by the number of operations.
6. **Count memory:** payload, spare capacity, pointers, metadata, and temporary region during expansion.
7. **Check edge cases:** empty, single element, full, wrap-around, grow, and shrink.
8. **Consider locality:** contiguous or scattered data; what overhead might the allocator introduce?
9. **Consider concurrency:** are there locks, atomic operations, or contention?
10. **State assumptions:** initial capacity, growth factor, shrink policy, element type, and allocation model.

Results should present both per-operation complexity and total cost of the operation sequence when expansion occurs.

## 22. Common mistakes

- **Calling all queue operations \(O(1)\).** A queue using a plain array and front shifting has \(O(n)\) dequeue.
- **Confusing amortized time with worst-case.** Dynamic array push can cost \(O(n)\) on expansion.
- **Omitting the capacity growth factor.** Incrementing by one slot can make total copying \(\Theta(n^2)\).
- **Using a ring buffer without specifying how full and empty are distinguished.**
- **Copying in the wrong order when a ring buffer has wrapped around.**
- **Using a singly linked list for a deque while still claiming \(O(1)\) popBack.** Without a predecessor pointer, one must traverse to find the node before tail.
- **Forgetting the single-node case.** When deleting the last node, both head and tail must be updated.
- **Ignoring linked list overhead.** Pointers and node allocations consume memory.
- **Comparing only Big-O.** Cache locality and the allocator can make real-world performance differ substantially.
- **Assuming a shared structure is thread-safe.** Synchronization or a specialized design is needed.
- **Not checking index or capacity overflow.** Doubling and modulo operations must handle numeric type limits.

## 23. Self-check

### Question 1

Which rule does a stack follow? If A, B, C are pushed in order, in what order do three pops return them?

**Answer:** A stack follows LIFO. The pop order is C, B, A.

### Question 2

Why can front dequeue in a plain array cost \(O(n)\)?

**Answer:** If the implementation keeps the front element at index 0, after taking the element it must shift up to \(n-1\) remaining elements left. Using a head index or a ring buffer avoids this shift.

### Question 3

A dynamic array doubles capacity when full. Why do \(n\) pushes have \(O(n)\) total cost?

**Answer:** Expansions copy approximately \(1,2,4,\ldots\) elements respectively. This geometric sum is \(O(n)\); adding \(n\) writes gives \(O(n)\) total, so each push has \(O(1)\) amortized cost.

### Question 4

To implement a deque using a linked list with \(O(1)\) insert and remove at both ends, which kind of list should be used?

**Answer:** A doubly linked list with head and tail. The prev pointer allows deleting at the back without traversing to find the preceding node.

### Question 5

For a ring buffer storing head and size, what is the physical position of the \(j\)-th logical element?

**Answer:** \((head+j)\bmod capacity\), with \(0\leq j<size\).

## Conclusion

Stack, queue, and deque differ in access rules: stack uses one end via LIFO, queue inserts at back and removes at front via FIFO, and deque supports both ends. Dynamic arrays suit stacks and can support both-end operations via ring buffers; linked lists support front/back updates with pointers yet consume extra memory and have worse locality. A queue using a plain array can cost \(O(n)\) per front removal, whereas a ring buffer keeps this operation at \(O(1)\). With a geometrically growing dynamic array, insertion has \(O(1)\) amortized cost, though a single isolated expansion still costs \(O(n)\). Proper analysis must state the implementation, supported operations, worst-case and amortized costs, auxiliary memory, and edge cases.
