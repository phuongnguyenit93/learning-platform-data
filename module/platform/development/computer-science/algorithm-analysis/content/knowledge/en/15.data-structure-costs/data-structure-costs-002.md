# Operation cost when position is known versus when searching is required

When analyzing an operation on a data structure, one must ask clearly whether the program already knows the element's position. Reading an element at an already-known array index usually takes constant time. But if only the target value is known and traversal is needed to determine the position, the cost can grow linearly with the number of elements. Similarly, inserting a node into a linked list after already having a reference to the preceding node can be very cheap, whereas finding that preceding node may require traversing almost the entire list.

Therefore, statements like “linked list insertion is \(O(1)\)” or “array access is \(O(1)\)” often lack sufficient information. One must describe the input to the operation: is an index, pointer, iterator, key, or only a target value already available? The cost of finding the position and the cost of modifying the structure are two separate components, and total time must include both.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we use cost models to evaluate algorithms with respect to input scale, including operation count, memory, allocation, and I/O. This lesson distinguishes location cost from the cost of operating at a known position, compares arrays, linked lists, hash tables, and search trees, and points out cases of iterator or reference invalidation, amortized cost, and cache effects.

## 1. Two different questions within a single operation

Suppose we need to delete an element from a dataset of \(n\) elements. The work can be split into:

1. **Locating:** finding the element or position to act upon.
2. **Operating:** deleting the element once sufficient position information is available.

We have the model:

\[
T_{\mathrm{total}}(n)
=T_{\mathrm{locate}}(n)+T_{\mathrm{operate}}(n).
\]

If the position is already provided, the locate component can be 0 or just the cost of handling a handle. If only a key or value is known, the algorithm must find the position by traversal, binary search, hash table lookup, or walking a tree.

For example:

- Array: reading the element at a known index \(i\) is \(O(1)\); finding an element with value \(x\) in an unsorted array is usually \(O(n)\).
- Singly linked list: deleting the node after a known node \(p\) can be \(O(1)\); finding a node with value \(x\) is usually \(O(n)\).
- Balanced search tree: finding key \(x\) is usually \(O(\log n)\); once a reference to a node is available, reading a data field of that node is \(O(1)\).

An API may combine both parts into one call. When analyzing, we should still separate them to understand the true cost.

## 2. What does “knowing the position” mean?

A position can be represented in several ways:

- **Index:** an integer position in an array or vector.
- **Pointer/reference:** a handle pointing directly to a node or object.
- **Iterator:** an object representing a position in a data structure.
- **Key:** a value used to locate an element in a hash table or search tree.
- **Relative position:** for instance, knowing the preceding node, following node, or the segment to operate on.

Not all forms of information are equivalent. Knowing a key does not mean knowing the element's address. Knowing an iterator does not guarantee the iterator remains valid after the structure is modified. Knowing an index does not mean inserting at that index is constant, because trailing elements may have to shift.

Before assigning complexity, state the operation's preconditions explicitly. For example:

- “Delete the element at index \(i\) of a dynamic array”.
- “Delete node \(p\) in a doubly linked list when a direct reference to \(p\) is already available”.
- “Delete the element with key \(k\) from a balanced search tree”.
- “Insert a new element after a known node \(p\) in a singly linked list”.

These descriptions lead to different analyses.

## 3. Arrays: index access and value search

An array stores elements in a contiguous memory region. For elements of fixed size \(w\), the address of the \(i\)-th element can be computed from the base address:

\[
\operatorname{addr}(A[i])=\operatorname{base}(A)+i\cdot w.
\]

Because the address calculation requires a constant number of operations, accessing an element at a known index is \(O(1)\).

~~~text
value = A[i]       // i đã biết
~~~

But if only the value \(x\) is known and we need to find the first index where \(A[i]=x\) in an unsorted array, we usually have to check sequentially:

~~~text
find(A, x):
    for i = 0 to n - 1:
        if A[i] == x:
            return i
    return NOT_FOUND
~~~

In the worst case, \(n\) elements must be checked, so the time is \(O(n)\). If the element may not exist, the algorithm still has to scan the entire array to conclude it is not found.

Both operations use an array, yet have different complexities because the input information differs.

## 4. Binary search: position unknown, but data is ordered

If an array is sorted by key and supports random access, we can perform binary search:

~~~text
binarySearch(A, x):
    low = 0
    high = n - 1
    while low <= high:
        mid = floor((low + high) / 2)
        if A[mid] == x:
            return mid
        if A[mid] < x:
            low = mid + 1
        else:
            high = mid - 1
    return NOT_FOUND
~~~

Each step eliminates about half of the elements that could still contain the key. The number of steps is \(O(\log n)\). Accessing \(A[mid]\) is \(O(1)\) because the array supports index access.

If we need to insert an element at the right position to keep the array sorted, finding the position can take \(O(\log n)\), yet shifting elements to make room can still take \(O(n)\). The total cost is:

\[
O(\log n)+O(n)=O(n).
\]

Fast position finding does not mean fast structure modification.

## 5. Dynamic arrays: knowing the index can still require shifting

In a dynamic array, access by index is usually \(O(1)\) like in a static array. However, inserting or deleting in the middle requires preserving element order:

- Insert at index \(i\): shift elements from \(i\) onward to the right.
- Delete at index \(i\): shift trailing elements to the left.

In the worst case, the number of elements to shift is \(n-1\), so inserting or deleting at a known position costs \(O(n)\).

~~~text
removeAt(A, i):
    for j = i to n - 2:
        A[j] = A[j + 1]
    n = n - 1
~~~

If we only need to delete without preserving order, we can replace the element at position \(i\) with the last element and then decrease the size. In that case, deleting at a known index can be \(O(1)\), provided the last element can be moved to that position and order is not part of the contract.

Thus, even when the position is known, the cost still depends on the requirements for maintaining the data structure's invariants.

## 6. Singly linked lists: operating at a known node

A singly linked list consists of nodes; each node contains data and a reference to the next node. To reach the node at position \(i\), one usually must start from the head of the list and traverse \(i\) links.

~~~text
nodeAt(head, i):
    current = head
    repeat i times:
        current = current.next
    return current
~~~

Therefore, accessing by integer position \(i\) is \(O(n)\) in the worst case. A singly linked list does not support random access like an array.

However, if a direct reference to node \(p\) is already available, reading data at that node is \(O(1)\). If we want to insert a new node right after \(p\):

~~~text
insertAfter(p, newNode):
    newNode.next = p.next
    p.next = newNode
~~~

Only a few links need updating, so the operation is \(O(1)\), assuming allocating a new node has constant cost in the model.

If only the target value is known, we must traverse the list to obtain reference \(p\), usually costing \(O(n)\). The total for find-then-insert is \(O(n)+O(1)=O(n)\).

## 7. Deletion in a singly linked list requires knowing the previous node

In a singly linked list, each node only points to the next node. To delete node \(q\), we need to change the link of the preceding node \(p\) to bypass \(q\):

~~~text
removeAfter(p):
    q = p.next
    if q is not null:
        p.next = q.next
        release(q)
~~~

If a reference to the preceding node \(p\) is already available, relinking is \(O(1)\).

If only a reference to the node \(q\) to be deleted is available without the preceding node, a singly linked list in general cannot delete \(q\) by updating the link before it because there is no backward pointer. A technique of copying data from the next node and removing the next node can apply under some conditions, yet does not work for the last node, can break object identity, and is unsuitable if data is immutable or has external references. It should not be treated as general deletion.

If only the key of \(q\) is known, we must find both the node and its predecessor in one traversal. Locating costs \(O(n)\), then updating the link costs \(O(1)\), for a total of \(O(n)\).

## 8. Doubly linked lists: direct references are more useful

A doubly linked list stores both previous and next links. Each node can be unlinked from both sides:

~~~text
removeNode(p):
    if p.prev is not null:
        p.prev.next = p.next
    else:
        head = p.next

    if p.next is not null:
        p.next.prev = p.prev
    else:
        tail = p.prev
~~~

If a direct reference to node \(p\) is already available, it can be deleted in \(O(1)\), because the node holds enough information about both adjacent nodes.

If only an index or key is known, the node still must be found before deletion. Traversing the list costs \(O(n)\). Knowing a reference to the node eliminates search cost, but does not turn key lookup into constant time.

A doubly linked list uses one extra link per node, meaning \(O(n)\) additional overall memory compared to a singly linked list. In exchange, it supports deletion and insertion at a known node more conveniently.

## 9. Front insertion, back insertion, and middle insertion

Linked list costs depend on the position already available and the structural information stored:

| Operation | Available position information | Typical update cost |
|---|---|---:|
| Insert at front of singly linked list | head known | \(O(1)\) |
| Insert after node \(p\) in singly linked list | Reference \(p\) available | \(O(1)\) |
| Insert at back of singly linked list | tail available | \(O(1)\) |
| Insert at back of singly linked list | Only head, no tail | \(O(n)\) to find the end |
| Insert before node \(q\) in singly linked list | Only reference \(q\) available | \(O(n)\) to find the preceding node |
| Insert or delete node in doubly linked list | Direct node reference available | \(O(1)\) |
| Insert by ordered key | Only new key available | Usually \(O(n)\) to find position in list |

The costs in the table assume allocating or freeing a node has constant cost. If the operation must search by key, the traversal or search cost must be added.

## 10. Search trees: knowing a key and knowing a node are two scenarios

In a binary search tree, keys in the left subtree are smaller than the node's key, and keys in the right subtree are larger according to the structure's convention.

If only key \(k\) is known, the algorithm must walk from the root, compare keys, and choose branches. With a balanced tree, the height is \(O(\log n)\), so searching, inserting, or deleting by key usually takes \(O(\log n)\) time.

If the tree is unbalanced, the height can be \(O(n)\), causing those operations to degrade to \(O(n)\).

If a direct reference to a node is already available, reading or updating the node's data field is \(O(1)\). However, deleting the node from the tree may still require handling children, finding a successor or predecessor, relinking branches, and rebalancing the tree. In a balanced tree, the structural update after knowing the node can still cost \(O(\log n)\) in the worst case.

Therefore, knowing the node can eliminate the key-search step, yet does not necessarily make every structural operation on a tree \(O(1)\).

## 11. Hash tables: having a key still requires computing the position in the table

With a hash table, the program takes key \(k\) and computes hash function \(h(k)\) to determine the position or group containing the element. Then it must handle collisions and verify the key.

Hash table lookup usually has expected \(O(1)\) time when the hash function distributes well and the load factor is controlled. However, in the worst case many keys can collide into the same region, making lookup cost \(O(n)\).

Knowing a key is not the same as directly knowing the slot holding the element. The key only helps compute the hash position; collisions can cause one position to hold multiple candidates.

If a valid iterator or reference to an element in a hash structure is already available, reading data through the handle is usually \(O(1)\). Yet inserting or deleting may still need to update buckets, collision lists, counters, and occasionally rehash the entire table.

## 12. Total cost of “find then operate”

Some combined examples:

| Structure | Locate position by key | Update when position is known | Total find-then-update |
|---|---:|---:|---:|
| Unsorted array, order-preserving delete | \(O(n)\) | \(O(n)\) element shift | \(O(n)\) |
| Sorted array, order-preserving insert | \(O(\log n)\) | \(O(n)\) element shift | \(O(n)\) |
| Singly linked list, insert after node | \(O(n)\) | \(O(1)\) if preceding node available | \(O(n)\) |
| Doubly linked list, delete node | \(O(n)\) if searching by key | \(O(1)\) if node available | \(O(n)\) |
| Balanced search tree, delete by key | \(O(\log n)\) | Update and rebalancing can be \(O(\log n)\) | \(O(\log n)\) |
| Hash table, update by key | Expected \(O(1)\), worst-case \(O(n)\) | Usually expected \(O(1)\), may rehash | Expected \(O(1)\), worst-case \(O(n)\) |

These numbers are typical models, not guarantees for every library. For example, an array can use a secondary index to search by key faster; a list can store an auxiliary hash table from keys to nodes. When a secondary index exists, one must also account for the build, update, and memory cost of that index.

## 13. Secondary indices change the locating problem

If an application frequently searches for elements by an attribute, we can maintain a secondary index:

- A hash table mapping keys to node references.
- A balanced tree mapping keys to positions or iterators.
- A sorted index array for binary search.
- A direct lookup table if the key domain is small and dense.

For example, a doubly linked list supports insertion and deletion at a known node in \(O(1)\). If we add a hash table from ID to node reference, finding the node by ID takes expected \(O(1)\) time, and deleting the node takes \(O(1)\). The expected total remains \(O(1)\), provided the hash table is maintained accurately.

Yet a secondary index has costs:

- Extra \(O(n)\) memory to store index entries.
- When inserting, deleting, or changing a key, both the primary structure and the index must be updated.
- If the update is non-atomic or fails halfway, the two structures can become inconsistent.
- If keys are non-unique, the index must store multiple positions for the same key.

Optimizing query operations usually trades off against update cost and memory. Analysis must account for the entire data lifecycle.

## 14. Iterators and references can be invalidated

A direct reference only keeps operations cheap if it remains valid and still points to the intended element.

For example:

- A dynamic array may reallocate its memory region when exceeding capacity; old pointers and iterators may no longer be valid.
- Inserting or deleting in a vector can shift elements; iterators at or after the modified position may be invalidated according to library rules.
- A linked list usually keeps addresses of other nodes stable when inserting a node, yet deleting a node invalidates references to that node itself.
- Trees and hash tables have their own rules for iterators during rebalancing or rehashing; one must check the specific API contract.

If an iterator is needed after a structure-modifying operation, its validity rules must be checked. Keeping an old pointer and assuming the next operation is \(O(1)\) can lead to invalid memory access or acting on the wrong object.

## 15. Amortized cost of update operations

A single operation can sometimes cost more than a constant, yet a sequence of many operations has a small amortized average cost.

For example, appending an element to the end of a dynamic array:

- If room remains, writing the new element costs \(O(1)\).
- If out of room, allocating a larger region and copying \(n\) elements can cost \(O(n)\).

If capacity grows geometrically, the total number of elements copied across \(m\) appends is:

\[
1+2+4+\cdots+2^k=O(2^k).
\]

With \(m=\Theta(2^k)\) elements appended, the total cost is \(O(m)\), so the amortized cost per append is \(O(1)\).

This does not mean every append is guaranteed to be \(O(1)\). An append that triggers expansion can still be \(O(n)\); the amortized result speaks about the total cost of a sequence of operations.

Similarly, if a locating operation needs to scan a list, the scan cost does not vanish just because updating at the node is \(O(1)\). One must distinguish locating cost, update cost, and amortized cost of repeated operations.

## 16. Memory and data locality

Two structures with the same time order in an operation model can have different actual runtimes due to memory layout:

- Arrays store contiguously, so sequential traversal usually utilizes cache and data prefetching well.
- Linked lists have scattered nodes, each traversal step depending on the next pointer; accesses can cause many cache misses.
- Search trees require following branches based on comparisons; nodes may be scattered in memory.
- Hash tables can have fast average access, yet performance depends on the hash function, load factor, and bucket layout.

When analyzing at a simple RAM level, we usually count one memory access as \(O(1)\). In a cache or I/O model, we must distinguish sequential access from random access and count the number of data blocks transferred.

Therefore, an \(O(n)\) array traversal algorithm can be faster than an \(O(n)\) list traversal algorithm for the same number of elements, even though both have the same asymptotic order. This is a difference in constants and memory model, not a contradiction of \(O(n)\) notation.

## 17. Cost by position: front, middle, and back

The specific position also affects how many elements must be moved or how many links must be updated.

For arrays:

- Back insertion when capacity remains: \(O(1)\) for one operation.
- Front insertion: \(O(n)\) because all elements must shift.
- Back deletion: \(O(1)\) if only decreasing size.
- Front deletion: \(O(n)\) if remaining elements must shift.

For singly linked lists:

- Front insertion: \(O(1)\).
- Front deletion: \(O(1)\).
- Back insertion: \(O(1)\) if a tail pointer exists, otherwise can be \(O(n)\).
- Back deletion: usually \(O(n)\), because the node before tail must be found.

For doubly linked lists with head and tail:

- Insertion or deletion at the front and back can be \(O(1)\).
- Insertion or deletion at an arbitrary node can be \(O(1)\) if a valid reference to the node is already available.
- Finding a node by index or key is still usually \(O(n)\).

Therefore, both the structure and the position along with available information must be stated.

## 18. Combined example: deleting a record by ID

Suppose a system stores \(n\) records with unique IDs and needs to delete the record with ID \(x\).

**Option A: unsorted array**

1. Traverse the array to find ID \(x\): \(O(n)\).
2. If order must be preserved, shift trailing elements: \(O(n)\).
3. Total time: \(O(n)\).

If order does not need to be preserved, the found record can be replaced with the last record: update step \(O(1)\), yet search is still \(O(n)\).

**Option B: doubly linked list**

1. Traverse the list to find ID \(x\): \(O(n)\).
2. Once a reference to the node is obtained, relink the two adjacent links: \(O(1)\).
3. Total time: \(O(n)\).

If the system maintains a hash table from ID to node reference, the find step can take expected \(O(1)\), then node deletion \(O(1)\). In exchange, every insertion, deletion, or ID change must update both the hash table and the list.

**Option C: balanced search tree**

1. Find ID \(x\): \(O(\log n)\).
2. Delete the node and rebalance: \(O(\log n)\).
3. Total time: \(O(\log n)\) in the worst case with an appropriate balanced tree.

Choosing the structure depends on the workload: query/insert/delete ratios, ordering requirements, memory, and reference stability.

## 19. Determining the complexity of an API

When reading API documentation, analyze using these questions:

1. Is the input an index, iterator, pointer, key, or value?
2. Does the API have to find the element before performing the operation?
3. Does the data structure support random access?
4. Does the update have to shift elements or relink multiple pointers?
5. Must any ordering, uniqueness, or invariant be preserved?
6. Is there allocation, expansion, or rehashing?
7. Does the input reference/iterator remain valid?
8. Is the published cost worst-case, expected, or amortized?
9. If the API returns a new iterator, what is the cost of creating it and how long is it valid?
10. Is a secondary index maintained to reduce search cost?

For example, an API named remove(key) usually includes finding by key and deleting. An API remove(iterator) may skip the search step. Yet the specific contract still determines the cost; one should not infer it from the function name alone.

## 20. Distinguishing worst-case, expected, and amortized

Three types of guarantees frequently appear in operation descriptions:

- **Worst-case:** the maximum cost over all valid inputs of size \(n\).
- **Expected:** the expected cost under a probabilistic model, such as key distribution or random choices.
- **Amortized:** the average cost over a sequence of operations, without requiring probabilistic assumptions.

For example:

- Searching in an unsorted array has worst-case \(O(n)\).
- Hash table lookup usually has expected \(O(1)\) under suitable hash function and load factor assumptions; worst-case can be \(O(n)\).
- Appending to the back of a dynamic array has amortized \(O(1)\), yet a single expansion can be \(O(n)\).

Amortized cost should not be called expected cost. A guarantee based on the total over a sequence of operations differs from a result based on probability.

## 21. Procedure for analyzing “position known” versus “position must be found”

For any operation, one can apply the procedure:

1. **Describe the requirement.** Do we need to read, update, insert, or delete an element?
2. **Identify input information.** Do we have an index, reference, iterator, key, or only a value?
3. **Compute locating cost.** Linear traversal, binary search, hash lookup, tree walk, or no search needed?
4. **Compute update cost.** Must elements shift, links change, tree rebalance, indices update, or memory allocate?
5. **Sum both components.** Use \(T_{\mathrm{locate}}+T_{\mathrm{operate}}\).
6. **Identify analysis case.** Worst-case, expected, or amortized?
7. **Check data invariants.** Must order, uniqueness, or consistency of multiple indices be maintained?
8. **Check handle validity.** Are iterators or references invalidated after the change?
9. **Account for auxiliary memory.** How much memory do indices, nodes, buckets, or expansion regions need?
10. **Cross-check with workload.** Do search, read, insert, delete, and traversal frequencies match the chosen structure?

## 22. Common mistakes

- **Analyzing only the update step.** Inserting after a known node can be \(O(1)\), yet finding the node by key beforehand can be \(O(n)\).
- **Confusing knowing a key with knowing a position.** A key in a hash table still requires computing the hash and handling collisions.
- **Assuming knowing an index makes array insertion \(O(1)\).** Inserting in the middle of an array may require shifting \(O(n)\) elements.
- **Assuming linked lists access by index in \(O(1)\).** One must walk through nodes from the head or nearest end.
- **Forgetting the condition of singly linked list deletion.** Deleting a known node usually requires the preceding node; doubly linked lists store backward links.
- **Treating binary search on a linked list as \(O(\log n)\).** Fetching the middle element is not \(O(1)\), so it lacks the advantage it has on an array.
- **Ignoring tree balancing.** An unbalanced search tree can have \(O(n)\) height.
- **Equating expected with amortized.** One is based on a probabilistic model, the other on the total cost of an operation sequence.
- **Ignoring reallocation and rehashing.** An individual operation can cost \(O(n)\) even when amortized cost is \(O(1)\).
- **Using an invalidated iterator.** An old reference no longer represents a valid position after certain structural changes.
- **Counting only operations while forgetting locality.** Random pointer accesses can be slower than contiguous array traversal at the same \(O(n)\) order.
- **Ignoring the cost of maintaining secondary indices.** Faster searching usually pays with additional memory and updates.

## 23. Self-check

**Question 1.** Why is reading an array at a known index \(O(1)\), whereas finding a value in an unsorted array is \(O(n)\)?

**Answer:** An index allows computing the element's address directly; searching by value must check up to \(n\) elements sequentially.

**Question 2.** What is the cost of inserting after a known node in a singly linked list? What if the node must be found by key?

**Answer:** Updating links after a known node is \(O(1)\). Finding the node by key is usually \(O(n)\), so the total for find-then-insert is \(O(n)\).

**Question 3.** Why can deleting at a known index in an array still be \(O(n)\)?

**Answer:** If order must be preserved, trailing elements need to shift left; in the worst case nearly \(n\) elements must shift.

**Question 4.** In a singly linked list, why does deleting a known node usually still require knowing the preceding node?

**Answer:** The preceding node holds the link pointing to the node to be deleted. Without backward links, having only a reference to the target node is not enough to update the list in general.

**Question 5.** Is hash table lookup by key worst-case \(O(1)\)?

**Answer:** No. Expected time is usually \(O(1)\) when hash distribution and load factor are suitable, yet worst-case can be \(O(n)\) due to collisions.

**Question 6.** Does amortized \(O(1)\) cost for appending to a dynamic array mean every append is \(O(1)\)?

**Answer:** No. An append that triggers expansion can be \(O(n)\); amortized \(O(1)\) describes the average cost over a sequence of operations.

---

The cost of an operation depends on both the data structure and the position information available. Separate locating time from update time, identify clearly whether an index, key, iterator, or reference is provided, and account for shifting, relinking, balancing, allocation, and index maintenance. This way of analyzing avoids unconditional conclusions like “list insertion is constant” and helps choose a data structure suited to actual query and update frequencies.
