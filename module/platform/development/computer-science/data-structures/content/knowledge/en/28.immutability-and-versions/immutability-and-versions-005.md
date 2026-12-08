# Immutable Lists and Tail Sharing

An immutable linked list is a list whose already-created nodes never have their values modified or their `next` links altered. When an update is needed, the program creates new nodes for the changed portion and can reuse unchanged old nodes. Thus, multiple versions of a list can point to the same tail while maintaining independent states.

This technique is especially effective for singly linked lists when common operations are adding or removing an element at the head. Prepending requires creating just one new node pointing to the old head, costing O(1) time and O(1) new memory. Previous versions remain intact because old nodes are never modified.

This lesson belongs to the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds a foundation in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while training you to read invariants and evaluate time and memory complexity to select suitable structures. Immutable lists are a clear example of combining linked lists with immutability and structural sharing to manage multiple states.

## 1. Structure of an Immutable Linked List

A node in a singly linked list has two fields:

- **value:** the element's value.
- **next:** reference to the next node or `null` if this is the last node.

In an immutable list, these two fields are set when the node is created and never change afterward. A list is represented by a reference to the first node, commonly called `head`.

~~~text
Node(value, next)

head
  |
  v
[10 | *] -> [20 | *] -> [30 | null]
~~~

An empty list has `head = null`. A single-element list has one node with `next = null`. Because nodes do not change, a reference to `head` suffices to determine the entire content and order of the list.

### 1.1. Node Invariants

After a node is created:

1. The node's value is not reassigned.
2. The `next` reference is not altered.
3. Every node reachable from `head` follows the same rules.
4. The list is a finite chain ending in `null`, with no cycles if the structure is defined as a standard singly linked list.

An update operation must return a new `head`. It must not mutate nodes already used by an existing list.

### 1.2. Structural Immutability vs. Stored Value Immutability

If `value` is an integer or an immutable string, keeping the `value` field unchanged is usually enough for old versions to retain their original contents. However, if `value` is a reference to a mutable object, an immutable node can still point to an object modified externally.

For example, two versions both hold a reference to a `User` object. If another place modifies `User.name`, both versions see the new name when reading it. If a snapshot must preserve nested data as well, you must use immutable values, copy objects, or apply an appropriate nested state management policy. Shallow immutability of nodes does not automatically make the entire object graph immutable.

## 2. Tail Sharing Across Multiple Versions

Suppose version V0 is:

~~~text
V0 -> [10] -> [20] -> [30] -> null
~~~

Prepend 5 by creating one new node:

~~~text
V1 -> [5] ----+
              |
              v
             [10] -> [20] -> [30] -> null
              ^
              |
V0 -----------+
~~~

V0 and V1 both point to the node containing 10, and then both traverse nodes 20 and 30. The tail `[10] -> [20] -> [30]` is stored only once in memory. V1 adds just one new node at the front.

We can create another branch from V0:

~~~text
V2 -> [7] ----+
              |
              v
             [10] -> [20] -> [30] -> null
              ^
              |
V0 -----------+
~~~

All three versions V0, V1, and V2 share the same tail. Creating V2 does not depend on V1 and does not modify V0.

### 2.1. Why Is Sharing Safe?

Sharing is safe only when all parties treat shared nodes as read-only. If V1 modified the `next` of node 10 to link to another node, V0 would also see the new link because both reference the same object. That would break version independence.

Therefore, the critical rule is: **never modify shared nodes; create new nodes and link them into the new version**. Versions can share references, but they do not share write permissions.

## 3. Basic Operations

### 3.1. Prepending an Element to the Head

Prepending (`cons` or `push-front`) creates a new node whose `next` points to the current head:

~~~text
push_front(head, value):
    return Node(value, head)
~~~

Example:

~~~text
old = [20] -> [30] -> null
new = push_front(old, 10)

old: [20] -> [30] -> null
new: [10] -> [20] -> [30] -> null
~~~

The operation creates one node and does not traverse the list:

- Time: O(1).
- New memory: O(1) nodes.
- Old version: preserved.

This is why immutable lists are commonly used to implement immutable stacks: `push` prepends to the head, `pop` returns the tail.

### 3.2. Removing the Head Element

If the list is non-empty, removing the head simply returns `head.next`:

~~~text
pop_front(head):
    if head == null:
        return EMPTY
    return (head.value, head.next)
~~~

The old node does not need to be deleted immediately. The new version skips the first node, while the old version still references that node. Only when no version uses the node anymore can the memory manager reclaim it.

Removing the head takes O(1) time and requires creating no new nodes. If both the head value and remaining list are needed, the result is the pair `(head.value, head.next)`.

### 3.3. Reading the Element at Index i

Linked lists do not have direct indexed access. To read the element at index i, you must follow i links:

~~~text
get(head, i):
    node = head
    repeat i times:
        if node == null:
            return OUT_OF_RANGE
        node = node.next

    if node == null:
        return OUT_OF_RANGE
    return node.value
~~~

Time cost is O(i), at most O(n) if reading the last element of an n-node list. Tail sharing does not turn a linked list into an array; indexed access still requires traversal.

## 4. Updating an Element in the Middle of the List

Suppose we need to replace the value at index i with `newValue`. The nodes before i must be recreated so the new version's links lead to the updated node. The tail after index i can be shared.

Example:

~~~text
V0: [10] -> [20] -> [30] -> [40] -> null
                         ^
                    update index 2

V1: [10'] -> [20'] -> [99] -> [40] -> null
                         ^
                    tail [40] is shared
~~~

An algorithm to create a new version:

~~~text
set(head, i, newValue):
    if i < 0:
        return INVALID_INDEX

    if head == null:
        return OUT_OF_RANGE

    if i == 0:
        return Node(newValue, head.next)

    newNext = set(head.next, i - 1, newValue)
    if newNext is OUT_OF_RANGE:
        return OUT_OF_RANGE

    return Node(head.value, newNext)
~~~

Each recursive frame recreates one node on the prefix; upon reaching index i, it creates a node carrying the new value and pointing to the old tail. For a valid index i:

- Time: O(i + 1).
- New memory: O(i + 1) nodes.
- Tail after index i: shared.
- Old version: unchanged.

An iterative implementation can use a temporary buffer to store prefix values, then rebuild the prefix in reverse order. This avoids recursion depth limits but still needs O(i) temporary memory or O(i) new nodes.

## 5. Concatenating Two Lists and Limits of Sharing

Suppose we need to concatenate list A before list B:

~~~text
A: [1] -> [2] -> null
B: [8] -> [9] -> null

result: [1] -> [2] -> [8] -> [9] -> null
~~~

Because the last node of A is immutable, we cannot modify its `next` to point to B. The persistent approach is to copy the nodes of A and have the new last node point to the head of B:

~~~text
concat(A, B):
    if A == null:
        return B

    prefix = copy all values from A
    return rebuild prefix with its last node pointing to B
~~~

If A has p elements, concatenating this way takes O(p) time and O(p) new nodes. All of B is shared. Original A and B both remain unchanged.

This shows that the direction of sharing matters: we can share a tail, but we cannot append to the end of an immutable chain without recreating the path from the head to the attachment point. If an application frequently appends to both ends or to the back, another structure such as a finger tree, rope, branching vector, or a list with a separately managed mutable tail may be more suitable.

### 5.1. Reversing a List

Reversing an immutable list works by prepending elements one by one to a new list:

~~~text
reverse(head):
    result = null
    node = head
    while node != null:
        result = Node(node.value, result)
        node = node.next
    return result
~~~

This operation creates n new nodes and takes O(n) time and O(n) new memory. It cannot reverse by flipping the `next` links of old nodes because those nodes may be shared by multiple versions.

## 6. Tail Sharing Across Transformative Operations

Not every list operation achieves the same level of sharing:

| Operation | How the new version is created | Shared portion | Typical cost |
|---|---|---|---|
| Prepend | Create one new node pointing to old head | Entire old list | O(1) time, O(1) nodes |
| Pop head | Return `head.next` | Entire tail | O(1), no new nodes |
| Update index i | Recreate prefix and replacement node | Portion after i | O(i) time and new nodes |
| Concatenate A before B | Copy A, point new tail to B | All of B | O(length(A)) |
| Reverse | Build new list in reverse order | Usually shares no nodes | O(n) |
| Traverse | Read sequentially from head | Creates no version | O(n) |

With a filter operation, the program only needs to create nodes for retained elements. An implementation may optimize to reuse a suffix if it detects that from some point onward the entire remainder is kept in the same order. However, if the filter condition can drop elements at any position, it cannot be assumed that any suffix will be shared.

## 7. Immutable List as a Persistent Stack

A stack has two primary operations:

- `push(x)`: add x to the top.
- `pop()`: take the top element and transition to the remaining stack.

An immutable linked list implements these operations directly:

~~~text
push(stack, x):
    return Node(x, stack)

pop(stack):
    if stack == null:
        return EMPTY
    return (stack.value, stack.next)
~~~

Example:

~~~text
S0 = empty
S1 = push(S0, "A")   // A
S2 = push(S1, "B")   // B -> A
S3 = push(S1, "C")   // C -> A
~~~

S2 and S3 are both created from S1 yet are two independent branches:

~~~text
          S2: [B] --+
                   |
S1: [A] <----------+
       ^
       |
          S3: [C] --+
~~~

Physically, S2 and S3 both point to node A. Adding an element to one branch does not affect the other branch. `push` is O(1), `pop` is O(1), and each `push` creates only one node.

## 8. Memory Cost and Node Lifecycle

Suppose an original list has n nodes. We create u new versions, each prepending one element. If all versions remain retained, the total number of nodes is:

~~~text
total_nodes = n + u
~~~

There is no need for u full copies of n elements. The original tail exists only once and is referenced by many versions.

If each version updates an index i, each update creates roughly `i + 1` new nodes. The total number of nodes depends on the total length of copied prefixes:

~~~text
O(n + sum(i_j + 1))
~~~

where `i_j` is the updated index on step j. For updates near the end of the list, the number of new nodes can be large. Therefore, structural sharing saves the most when operations modify the head or a small portion of the structure.

### 8.1. When Can a Node Be Reclaimed?

A shared node is only reclaimed when no version or other node still references it. Management depends on the language and environment:

- **Garbage collector:** traces live roots and reclaims unreachable nodes.
- **Reference counting:** frees a node when its reference count drops to 0.
- **Arena:** frees a whole group of nodes when all versions in the group reach the end of their lifetime.

Standard immutable singly linked lists have no cycles, so reference counting can manage them more simply than cyclic object graphs. Even so, reference counts still need thread-safe updates in multi-threaded environments.

### 8.2. Keeping an Old Version Can Keep a Large Tail Alive

Suppose an old version has just one head node, but that node points to a tail of one million elements. As long as the old version remains referenced, the entire tail may stay alive. Therefore, retaining version history carries an indirect memory cost; you must decide which versions must be kept and when references can be dropped.

## 9. Sharing Lists in Multi-Threaded Environments

Because nodes are immutable, multiple threads can traverse the same list without locks protecting individual `value` or `next` fields. One thread can create a new version by allocating its own nodes, while other threads continue reading the old version.

However, publishing the reference to the new version still requires synchronization. A common pattern:

1. The writer thread builds the new list without mutating old nodes.
2. Once built, the writer publishes the new `head` using an atomic operation or under a lock.
3. Reader threads grab a stable `head` and traverse the immutable nodes.
4. The memory manager reclaims old nodes only when it is certain no thread is still using them.

Immutability reduces read contention, but does not automatically solve all concurrency issues. Root references, node lifetimes, and publication ordering must still be managed safely.

## 10. Comparing Immutable Lists with Mutable Lists

| Criterion | Immutable list | Mutable list |
|---|---|---|
| Prepend | O(1), creates one node | O(1), mutates head and links |
| Pop head | O(1), returns tail | O(1), updates head |
| Middle update | Copies prefix up to change position | Mutates node in place if reference held |
| Retaining old versions | Natural via unchanged nodes | Needs snapshots, logs, or copies |
| Sharing across versions | Safe if shared nodes are untouched | Risks unintended changes via aliases |
| Memory | Can share, yet grows with new nodes and live versions | Usually stores only one current node chain |
| Concurrent reads | Immutable nodes convenient for multiple readers | Needs synchronization under concurrent updates |
| Append | Usually must copy prefix | O(1) if a tail pointer exists |

Mutable lists fit when a single current state is updated frequently and history is unnecessary. Immutable lists fit when multiple versions, state branching, or data sharing across read tasks are needed.

## 11. Common Mistakes

### Mutating Links of a Shared Node

If two versions both reference node 20 and one version mutates the `next` of that node, the other version changes too. Create replacement nodes for the affected path and leave old nodes untouched.

### Confusing Shallow Immutability with Deep Immutability

Unchanging nodes do not mean the objects they point to cannot change. If a deep snapshot is needed, nested values must also be managed.

### Assuming All Updates Are O(1)

Prepending and popping the head are O(1), but updating index i requires traversing and copying the prefix, and concatenating two lists requires recreating the left part. Analyze according to the change position and shared portion.

### Retaining Unnecessary Versions

An old root can keep a very long tail alive. Drop references to versions when historical queries are no longer needed and monitor memory retained by live versions.

### Using Lists for Dense Indexed Access

If the application constantly reads or updates elements by index, a linked list has O(n) traversal cost. An array or persistent vector may be better suited depending on versioning needs.

## 12. When Should You Choose Immutable Lists?

An immutable list is a good choice when:

- Adding or removing at the head occurs frequently.
- Previous states need to be kept for undo, redo, or branching.
- Many versions share a common tail and can save memory through sharing.
- A simple stack structure safe for multiple readers is needed.
- Values inside nodes are immutable or have a dedicated management policy.

Consider another structure when primary operations are appending to the end, indexed access, scattered multi-position updates, or random traversal. Persistent vectors, branching trees, or ropes can provide better-suited sharing for those access patterns.

## 13. Key Takeaways

Immutable lists never mutate already-created nodes. When prepending, they create one new node pointing to the old head; when updating in the middle, they recreate the affected prefix and can share the unchanged tail. Thus, multiple versions can share a tail while retaining independent states.

Prepending and popping the head cost O(1); updating index i and concatenating a list before another typically require O(i) or O(length(prefix)) new nodes; reversing requires building a new O(n) list. Protect node immutability, understand sharing limits, manage version root lifetimes, and choose immutable lists when the update pattern truly fits.
