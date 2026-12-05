# Traversal cost over all elements and iterator maintenance cost

A data structure can support very fast single-element lookup yet still require substantial time to traverse all elements. Arrays allow direct access to an index in \(O(1)\), whereas linked lists must walk through nodes in order. Search trees require a traversal rule such as inorder; hash tables must step through buckets and skip empty positions. Therefore, traversal cost cannot be deduced from single-element lookup cost alone.

When a program traverses data, it must also maintain state to know where the next element is located. This state can simply be an index, a node pointer, a stack of ancestor nodes, or a queue. An iterator encapsulates that state and provides operations such as checking whether elements remain or fetching the next element. The cost of a complete traversal depends on both the data structure and how the iterator maintains progress.

This lesson belongs to the **Data Structure Costs** chapter of the course on analyzing correctness, time, and memory of algorithms. The course evaluates algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also considers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. This lesson focuses on traversal cost and iterator state. After this lesson, the learner can:

- Distinguish the cost of accessing one element from the cost of traversing the entire structure.
- Analyze total iterator time and the cost of each next call.
- Explain iterator state on arrays, lists, trees, hash tables, and graphs.
- Use amortized analysis to prove total tree traversal cost is linear.
- Estimate auxiliary memory of DFS, BFS, and stateful iterators.
- Analyze the effects of empty slots, spare capacity, memory locality, and allocation.
- Identify how modifying a structure during traversal can invalidate an iterator.

## 1. Full traversal is a distinct operation

Let \(n\) be the number of elements currently stored in the structure. Accessing a specific element can have a different cost from visiting all elements sequentially:

- Accessing A[i] in an array is usually \(O(1)\).
- Finding an element in an unsorted linked list can be \(O(n)\).
- Looking up a key in a balanced search tree can be \(O(\log n)\).
- Looking up a key in a hash table can be expected \(O(1)\).

However, if outputting, checking, or processing every element is required, an algorithm must visit at least \(n\) elements. Simply processing each element once already requires \(\Omega(n)\) time in a model where every element must be read.

The general cost of a traversal pass can be written as:

\[
T_{\text{traverse}}(n)
=T_{\text{setup}}+
\sum_{i=1}^{n}
\left(
C_{\text{advance},i}
+C_{\text{read},i}
+C_{\text{process},i}
\right)
\]

Where:

- \(T_{\text{setup}}\): cost of creating or initializing the iterator.
- \(C_{\text{advance},i}\): cost of finding the next element's position.
- \(C_{\text{read},i}\): cost of retrieving the element's data.
- \(C_{\text{process},i}\): application processing cost for the element.

If each advance and read step has constant cost, and processing each element is also \(O(1)\), total time is \(\Theta(n)\). If advance steps have varying costs, actual costs must be summed rather than assuming every next call is constant.

### 1.1. Full traversal and early stopping

Not every traversal loop visits all \(n\) elements. If an algorithm stops as soon as the target element is found at the \(k\)-th position, cost depends on the number of visited elements:

\[
T(k)=O(k)
\]

In the worst case, the element does not exist or lies at the end of traversal order, so \(T(n)=O(n)\). When analyzing, distinguish:

- Full traversal: visits every element.
- Prefix traversal: visits until a stopping condition is met.
- Filtered traversal: may scan \(n\) elements yet only return \(k\) matching elements.

A filtering iterator may return few elements while still having to inspect many rejected elements. The number of returned elements does not necessarily equal the number of inspected elements.

## 2. Iterators and state to maintain

An iterator is an object or interface that holds the current position in a sequence of elements. A common interface has two operations:

- hasNext(): tells whether elements remain to be fetched.
- next(): returns the next element and updates iterator state.

Pseudocode:

~~~text
iterator = collection.iterator()
while iterator.hasNext():
    item = iterator.next()
    process(item)
~~~

To work, an iterator must keep enough information to determine the next element. Depending on the structure, state may consist of:

- Current index in an array.
- Pointer to the current node in a list.
- Stack of unvisited ancestor nodes in a tree.
- Bucket index and position within the bucket of a hash table.
- Vertex stack or queue along with visited markers when traversing a graph.

We should separate three costs:

1. Creating the iterator.
2. Calling hasNext and next during traversal.
3. Storing iterator state and the auxiliary structures it uses.

An iterator can be created in \(O(1)\) while each next call has non-constant cost. Conversely, an iterator can preprocess the entire traversal order upon initialization, making iterator creation cost \(O(n)\) and \(O(n)\) memory, while each subsequent element fetch costs only \(O(1)\).

Therefore, when reading documentation for a data structure, identify the cost of creating the iterator and the cost of the full traversal pass, rather than looking only at API signatures.

## 3. Arrays: sequentially incrementing index

For an array with \(n\) elements, a simple iterator keeps an index \(i\), initially 0:

~~~text
ArrayIterator(A):
    i = 0

    hasNext():
        return i < length(A)

    next():
        if i >= length(A):
            error
        value = A[i]
        i = i + 1
        return value
~~~

Creating the iterator takes a constant number of assignments, so \(O(1)\). Each hasNext and next is \(O(1)\) in the RAM model. Traversing all \(n\) elements requires:

\[
T_{\text{array}}(n)=\Theta(n)
\]

Iterator state memory is \(O(1)\), excluding the existing data array.

### 3.1. Memory locality

Array elements usually lie contiguously in memory. When reading sequentially, the processor can utilize CPU cache and data prefetching. Therefore, two structures with the same \(\Theta(n)\) asymptotic time can still differ significantly in actual runtime.

With an array, the address of the next element is usually close to the address of the current element. With a linked structure, the next node can sit anywhere, making data reads depend on many non-contiguous memory accesses.

\(O(n)\) notation does not fully reflect differences in cache misses, memory bandwidth, or cache-line loading cost. When real-world performance matters, measure on data with appropriate sizes and layout.

### 3.2. Arrays with capacity larger than logical size

A dynamic array can have logical size \(n\) yet allocated capacity \(C\geq n\). If the iterator traverses from 0 to \(n-1\), time is \(\Theta(n)\), not \(\Theta(C)\).

However, if a structure represents unused slots with empty markers and the iterator must scan all \(C\) slots to find valid elements, cost can be \(\Theta(C)\). One must check whether the iterator follows logical size or walks the entire allocated region.

## 4. Linked lists: holding a pointer to the next node

In a singly linked list, each node holds data and a pointer to the next node. The iterator only needs to keep a current pointer:

~~~text
ListIterator(head):
    current = head

    hasNext():
        return current != null

    next():
        if current == null:
            error
        value = current.value
        current = current.next
        return value
~~~

Creating the iterator is \(O(1)\). Each step fetching an element is \(O(1)\), as it only reads the current node's data and follows the pointer to the next node. Traversing all \(n\) nodes:

\[
T_{\text{list}}(n)=\Theta(n)
\]

Iterator memory is \(O(1)\), excluding the list nodes.

### 4.1. Access by index differs from traversal

A linked list can be traversed sequentially in \(O(n)\), yet accessing the element at index \(i\) usually requires walking through \(i\) nodes, i.e., \(O(i)\). If a program loops by index and each get(i) call restarts from the head of the list:

~~~text
for i = 0 to n - 1:
    process(list.get(i))
~~~

Total steps can be:

\[
1+2+\cdots+n=\Theta(n^2)
\]

Whereas using an iterator or a sequentially advancing pointer visits each node only once:

\[
T(n)=\Theta(n)
\]

This example shows how API usage can change complexity even when data and output requirements are unchanged.

### 4.2. Doubly linked lists

A doubly linked list has next and prev pointers. A forward iterator can hold the current node pointer; a backward iterator can step via prev. Each step remains \(O(1)\), and traversing all \(n\) nodes is \(\Theta(n)\).

If the list has sentinels or dummy head/tail nodes, the iterator needs an appropriate termination convention. Cost remains constant if termination checks and pointer advances are constant.

## 5. Search trees: inorder traversal

In a binary search tree, inorder traversal visits the left subtree, the current node, and then the right subtree. If the tree is a search tree, this order returns keys in ascending order.

A recursive implementation:

~~~text
Inorder(node):
    if node == null:
        return
    Inorder(node.left)
    visit(node.key)
    Inorder(node.right)
~~~

Each node is visited exactly once, so total time is \(\Theta(n)\). However, the call stack has depth proportional to height \(h\):

\[
M_{\text{stack}}=O(h)
\]

For a balanced tree, \(h=O(\log n)\). For a tree degenerated into a path, \(h=O(n)\).

### 5.1. Inorder iterator using a stack

A non-recursive inorder iterator can keep a stack of unvisited ancestor nodes:

~~~text
pushLeftPath(node):
    while node != null:
        stack.push(node)
        node = node.left

TreeIterator(root):
    stack = empty stack
    pushLeftPath(root)

hasNext():
    return stack is not empty

next():
    if stack is empty:
        error
    node = stack.pop()
    value = node.key
    pushLeftPath(node.right)
    return value
~~~

The iterator initializes by pushing the leftmost path from the root, costing \(O(h)\) when the tree has height \(h\). The stack uses at most \(O(h)\) nodes.

A single next call may have to push many nodes when entering a right subtree, or simply pop one node from the stack. Therefore, the worst-case bound of a single call can be \(O(h)\). However, the total number of pushes and pops over the entire traversal is linear:

- Each node is pushed onto the stack exactly once.
- Each node is popped from the stack exactly once.
- Each left or right edge is examined a constant number of times.

Thus, total cost of \(n\) next calls is \(O(n)\), and since \(n\) elements must be returned it is \(\Theta(n)\). The amortized average cost of each element fetch is \(O(1)\), even though a single isolated step can cost \(O(h)\).

### 5.2. Iterator using parent pointers

If each node has a pointer to its parent, the iterator can find the next node in inorder without a separate stack:

1. If the current node has a right subtree, step to the right child and walk all the way down the left path.
2. If there is no right subtree, walk up to parents until having just stepped up from a left child.
3. If no such ancestor is found, traversal of the tree is finished.

Advancing to the next node can still cross \(O(h)\) edges. Yet over the entire traversal, the number of upward and downward edge crossings is bounded by a constant times the number of edges in the tree. Thus total time is \(O(n)\), and amortized cost per step is \(O(1)\).

Parent pointers increase memory stored per node, yet can reduce iterator auxiliary memory from \(O(h)\) down to \(O(1)\). This is a trade-off between structural storage cost and traversal state.

## 6. Hash tables: traversing both buckets and elements

In a bucket-array hash table with chaining, each bucket holds a list of entries. The iterator must:

1. Keep the current bucket index.
2. Keep the current position in that bucket's list.
3. Skip empty buckets.
4. Advance to the next bucket after finishing the current list.

If the table has \(m\) buckets and \(n\) keys, traversal cost is usually:

\[
T_{\text{hash-iterate}}(n,m)=\Theta(m+n)
\]

The \(m\) term is the cost of scanning buckets; the \(n\) term is the cost of visiting entries. If the load factor is kept constant and table capacity is \(m=\Theta(n)\), total time is \(\Theta(n)\).

If the table has very large capacity compared to key count, such as \(m\gg n\), the iterator may still have to scan many empty buckets. Then time is no longer \(O(n)\) in key count alone.

### 6.1. Sparse table example

Suppose a table has \(m=1\,000\,000\) buckets yet stores only \(n=100\) keys. If the iterator scans every bucket to find entries, it may inspect one million positions even though it only returns 100 keys:

\[
T=\Theta(1\,000\,000+100)
\]

If an auxiliary structure stores a list of non-empty buckets, the iterator can step directly across populated buckets, yet that auxiliary structure must be maintained during insertions, deletions, and rehashing. Additional update cost must be included in overall analysis.

### 6.2. Open addressing and tombstones

With open addressing, entries sit directly in the table array. An iterator usually scans slots from start to end, skipping empty slots and tombstones. If there are \(m\) slots:

\[
T_{\text{iterate}}=\Theta(m)
\]

Even when there are only \(n\) keys, cost can still depend on table capacity. Tombstones hold no valid key yet can affect lookup and internal state; the iterator must skip them according to the structure's convention.

After many deletions, the number of tombstone slots can be large. Some implementations rehash or clean the table to restore performance. Traversal cost therefore depends not only on current element count but also on the table's historical state.

## 7. Graphs: traversing vertices and edges

For a graph with \(V\) vertices and \(E\) edges, BFS or DFS usually visits each vertex at most once and examines each edge a constant number of times (an undirected graph may examine each edge from two adjacency lists).

When represented with adjacency lists, total time to traverse the whole graph is:

\[
T_{\text{adjacency-list}}=O(V+E)
\]

Auxiliary memory includes the visited array or set \(O(V)\), plus a DFS stack or BFS queue up to \(O(V)\).

If BFS or DFS starts from a single source vertex, the algorithm only visits the component reachable from the source; the exact bound over the visited portion is \(O(V_r+E_r)\), where \(V_r,E_r\) are the vertex and edge counts in that portion. To traverse an entire potentially disconnected graph, one must loop over all vertices and start a new traversal at each unvisited vertex.

BFS pseudocode:

~~~text
BFS(G, source):
    visited = set containing source
    queue = [source]

    while queue is not empty:
        u = queue.pop_front()
        for v in G.neighbors(u):
            if v not in visited:
                visited.add(v)
                queue.push_back(v)
~~~

With adjacency lists, looping over G.neighbors(u) scans each outgoing edge from u. Summing degrees across all vertices yields \(2E\) for undirected graphs, or \(E\) for directed graphs when counting edges by outgoing lists.

### 7.1. Adjacency matrix

If a graph uses a \(V\times V\) adjacency matrix, finding all neighbors of one vertex requires scanning an entire row of \(V\) entries. Traversing all vertices therefore costs \(O(V^2)\), even when the graph is sparse.

Comparison:

| Representation | Traverse neighbors of one vertex | Traverse whole graph |
|---|---|---|
| Adjacency list | \(O(\deg(u))\) | \(O(V+E)\) |
| Adjacency matrix | \(O(V)\) | \(O(V^2)\) |

Adjacency lists fit sparse graphs; adjacency matrices can be convenient for dense graphs or when fast edge-existence checks between two vertices are needed.

## 8. Amortized analysis for the next operation

A single next call does not necessarily have an \(O(1)\) worst-case bound. An inorder tree iterator may have to push a long path onto the stack; a hash table iterator may skip many empty buckets; a filtering iterator may inspect many non-matching elements before finding the next one.

However, if the entire traversal pass has \(O(n)\) total work, the amortized cost per returned element can be \(O(1)\).

### 8.1. Inorder tree example

In the stack-based iterator:

- Each node is pushed once.
- Each node is popped once.
- Each node is returned exactly once.

Total stack operations are \(O(n)\). Therefore:

\[
\sum_{i=1}^{n}C_{\text{next},i}=O(n)
\]

Hence amortized cost:

\[
\hat C_{\text{next}}=O(1)
\]

This does not say every next call takes constant time. One step can cost \(O(h)\), yet those high-cost steps do not occur at every element.

### 8.2. Filtering iterator example

~~~text
FilteredNext():
    while source.hasNext():
        x = source.next()
        if predicate(x):
            return x
    return END
~~~

If there are \(n\) source elements and \(k\) elements satisfy the condition, total predicate calls are \(n\), while returned elements are \(k\). If each check is constant:

\[
T_{\text{filter}}(n)=\Theta(n)
\]

Average cost per returned element can be \(O(n/k)\), not always \(O(1)\). If \(k=0\), the iterator still has to scan the entire source to conclude no results remain.

## 9. Iterator creation and preprocessing costs

Some iterators initialize in \(O(1)\): storing a list head pointer or array index 0. Some iterators need preprocessing:

- Inorder iterator pushes the leftmost path onto a stack, costing \(O(h)\).
- A sorted-order iterator may need to create a copy or index list, costing \(O(n)\).
- An iterator over external storage may open a buffer and prefetch a block.

If an iterator is used once, total cost must include both initialization and traversal:

\[
T_{\text{total}}=T_{\text{create}}+T_{\text{traverse}}
\]

If the same traversal order is reused many times and data does not change, preprocessing cost can be amortized across multiple passes. Yet if each pass rebuilds a new copy, that cost cannot be ignored.

## 10. Iterator memory

Iterators usually use less auxiliary memory than the data structure itself, yet usage depends on the traversal method.

| Structure or traversal method | Iterator state | Typical auxiliary memory |
|---|---|---|
| Array | Current index | \(O(1)\) |
| Linked list | Current node pointer | \(O(1)\) |
| Stack-based inorder tree | Unprocessed ancestor nodes | \(O(h)\) |
| Tree with parent pointers | Current node and small state | \(O(1)\) |
| Hash table | Current bucket and position in bucket | \(O(1)\) |
| BFS | Queue of pending vertices | \(O(w)\), at most \(O(V)\) |
| DFS | Path stack or pending vertices | \(O(h)\) for trees, at most \(O(V)\) for graphs |

Original data of the structure is excluded from the auxiliary memory bounds above. If an iterator creates an independent copy for safe traversal, memory can grow to \(O(n)\).

## 11. Safe traversal when the structure is modified

Iterators usually rely on the assumption that the structure does not change in ways that invalidate traversal state. If an element is deleted, a node is unlinked from a list, or an array is reallocated, the iterator may point to an invalid position or skip an element.

Common policies:

### 11.1. Fail-fast

Some iterators store the structure's version counter at creation time. On each next or hasNext call, the iterator compares the current version with the recorded version. If an unauthorized structural modification occurred, the iterator reports an error.

Version checking is usually \(O(1)\) per call. Across \(n\) elements, added checking cost is \(O(n)\). Fail-fast is typically a bug-detection mechanism during development, not a thread synchronization guarantee and not guaranteed to detect every modification in every situation.

### 11.2. Iterator supporting removal of current element

An API may allow calling iterator.remove() to delete the element just returned. The iterator updates its own internal state to avoid skipping the next element or using an invalidated pointer.

Deletion cost depends on the structure:

- A linked list can delete in \(O(1)\) if the iterator holds the node and required links.
- A dynamic array may have to shift trailing elements, costing \(O(n)\) for one deletion.
- A balanced tree can delete in \(O(\log n)\).

If an iterator deletes every element in an array by shifting after each deletion, total time can be \(O(n^2)\). If the structure supports deleting the current node in suitable time, total can be lower.

### 11.3. Snapshot iterator

A snapshot iterator traverses a copy of the state at creation time. Modifying the original structure does not alter the set of elements the snapshot sees.

In return, creating a snapshot usually takes \(O(n)\) time and \(O(n)\) memory. If elements are reference objects, the snapshot may only copy references rather than deep-copying all objects; one must distinguish structural snapshots from data snapshots.

### 11.4. Weakly consistent iterator

Some concurrent structures allow iterators to proceed while data changes. The iterator may observe some new updates and miss others according to the structure's rules. This reduces the need to lock the entire structure, yet traversal semantics are no longer an exact point-in-time snapshot.

When analyzing, state the supported modification policy. One cannot assume every iterator allows arbitrary insertion or deletion during traversal.

## 12. Multiple passes and reusing iterators

An iterator is usually a forward-advancing stateful object. Once it reaches the end, calling next again may raise an error or return an end marker; it does not automatically rewind to the start of the structure.

To traverse a second time, creating a new iterator is usually required:

~~~text
for item in collection:
    process_first(item)

for item in collection:
    process_second(item)
~~~

If each pass is \(\Theta(n)\) and creating an iterator is \(O(1)\), two passes remain \(\Theta(n)\) with a larger constant factor. If creating an iterator requires \(O(n)\) preprocessing, two passes can cost \(2O(n)\) for preprocessing plus two traversal passes. For \(r\) passes, total cost must be accounted for in terms of \(r\).

An iterator can be used to resume from the middle of a structure, yet one mutable stateful iterator should not be used concurrently across multiple loops without clear sharing rules. Two independent iterators usually need two separate state objects while referencing the same underlying data.

## 13. Sequential traversal and parallel traversal

A sequential traversal pass can use one iterator and process elements one by one. Parallel traversal splits data into segments or subsets so multiple tasks process concurrently.

If data is an array, the index domain can be partitioned into \(p\) roughly equal segments. Each task processes around \(n/p\) elements. In an ideal model, processing time can drop by nearly a factor of \(p\), yet one must account for:

- Cost of splitting segments and spawning tasks.
- Synchronization and result-merging cost.
- State memory of each iterator or task.
- Cache contention and memory bandwidth.
- Load balancing if processing cost per element varies.

If each task has its own iterator and each iterator keeps \(O(1)\) state, total iterator state is \(O(p)\). If each task creates its own copy or queue, memory can be larger.

For trees or graphs, partitioning work is harder because branches or data regions can be uneven and may share vertices. Duplicate processing must be avoided and visited updates synchronized.

## 14. I/O cost when traversing large data

When data resides on disk or external storage, traversal cost is not merely CPU operations. Sequential reads are usually more efficient than random accesses because systems can read in blocks.

Suppose each block holds \(B\) elements and there are \(n\) elements. A sequential scan pass needs roughly:

\[
\Theta\left(\left\lceil\frac nB\right\rceil\right)
\]

block reads, in addition to in-memory processing cost. If an iterator jumps randomly between locations, I/O counts can be substantially higher.

An iterator over a file may hold:

- Current block buffer.
- Element position within the buffer.
- Next read offset in the file.
- Record decoding state if elements have variable length.

When the buffer runs out of data, the iterator reads the next block. A next call that triggers a block read can be expensive, yet most next calls merely serve data from the buffer. Total block reads across a sequential pass are linear in block count, while average cost per element depends on block size.

This is another example of amortized cost: one step can trigger heavy I/O, yet many subsequent steps are served from the same loaded block.

## 15. Summary table of traversal costs

Assuming each element has \(O(1)\) processing cost, no early stopping, and data is not modified during traversal:

| Structure | Total traversal time | Iterator/auxiliary memory | Notes |
|---|---|---|---|
| \(n\)-element array | \(\Theta(n)\) | \(O(1)\) | Sequential access, good locality |
| Linked list | \(\Theta(n)\) | \(O(1)\) | Each step follows a pointer |
| Binary tree | \(\Theta(n)\) | \(O(h)\) with stack | Every node visited once |
| Chaining hash table | \(\Theta(m+n)\) | \(O(1)\) | May have to scan empty buckets |
| Open-addressing hash table | \(\Theta(m)\) | \(O(1)\) | Scans slots, skipping empty/tombstones |
| Adjacency-list graph | \(O(V+E)\) | \(O(V)\) | Needs visited and queue/stack |
| Adjacency-matrix graph | \(O(V^2)\) | \(O(V)\) auxiliary | Scans entire row per vertex |

Bounds are for the full traversal model. If the structure has a preprocessing iterator, snapshot, filter, or reads external storage, add the corresponding costs.

## 16. Comparison example: summing all elements

Suppose we need to sum \(n\) numbers:

~~~text
sum = 0
for item in collection:
    sum = sum + item
~~~

With an array or linked list, the iterator advances through each element once. If each next and addition is \(O(1)\), total time is \(\Theta(n)\), auxiliary memory \(O(1)\).

If collection is a search tree, an inorder iterator may have a next call costing \(O(h)\), yet total traversal cost remains \(O(n)\) because each node is pushed and popped from the stack once. Auxiliary memory is \(O(h)\).

If collection is a hash table with \(m\) buckets, a chaining iterator can cost \(\Theta(m+n)\). If \(m=\Theta(n)\), total is \(\Theta(n)\); if the table is sparse with \(m\gg n\), scanning buckets can dominate.

The mathematical result is the sum of the same set of numbers, yet time and auxiliary memory depend on storage layout and the iterator.

## 17. Example: in-order tree traversal and step-by-step cost

Consider a balanced tree with \(n=15\) nodes, height \(h=4\) if counting levels. The inorder iterator initially pushes the left path from the root down to the leftmost leaf, so initialization needs \(O(h)\) operations.

During traversal:

- Some next calls only pop one node from the stack.
- Some next calls pop a node and then push the entire left path of its right subtree.
- Total nodes pushed never exceed 15.
- Total nodes popped from the stack equal exactly 15.

Therefore, even though one next call can push many nodes, all 15 next calls perform only \(O(15)\) stack operations. Total time remains \(O(n)\), and amortized cost is \(O(1)\) per element.

If the tree degenerates into a path of 15 nodes, height is 15. Initialization may push 15 nodes, and the iterator needs \(O(15)\) auxiliary memory. Full traversal remains linear. The difference lies in peak stack usage and single-step bound, not total visited nodes.

## 18. Procedure for analyzing a traversal pass

When analyzing a data structure, answer in order:

1. How many valid elements must be visited?
2. Where does the iterator start and how much time does initialization take?
3. What does iterator state consist of and how much memory does it occupy?
4. How many steps must each advance take, and can it skip empty or non-matching slots?
5. Is each element visited exactly once or can it be visited repeatedly?
6. What is the total number of checks, pushes, pops, or pointer moves?
7. Can amortized analysis be used to bound total cost?
8. Does the structure have spare capacity, empty buckets, tombstones, or unreachable nodes?
9. Is data modified while the iterator is active?
10. Are element processing, allocation, I/O, or parallel synchronization costs included?

Then write the formula:

\[
T_{\text{total}}=
T_{\text{create}}+
T_{\text{advance}}+
T_{\text{read}}+
T_{\text{process}}
\]

and analyze memory separately:

\[
M_{\text{extra}}=
M_{\text{iterator}}+
M_{\text{stack/queue}}+
M_{\text{visited}}+
M_{\text{snapshot}}
\]

Only sum components that are actually used. If a component does not exist in the implementation, do not include it in the bound.

## 19. Common mistakes

- **Deducing traversal cost from single-element lookup cost.** \(O(1)\) lookup does not mean scanning all buckets or slots is also \(O(n)\) in key count alone.
- **Ignoring hash table capacity.** An iterator may scan \(m\) buckets even with only \(n\) entries.
- **Assuming every next is always \(O(1)\).** One step can skip many empty slots or walk a long tree path.
- **Confusing per-step bounds with total bounds.** Full traversal can be \(O(n)\) even if a single step has worst-case bound \(O(h)\).
- **Omitting iterator initialization cost.** Preprocessing a tree path or creating a snapshot can cost significantly.
- **Using index access on a linked list.** Looping get(i) can turn a linear traversal into quadratic time.
- **Ignoring state memory.** Tree iterators can need \(O(h)\), BFS needs a queue sized by breadth.
- **Assuming returned element count equals inspected element count.** A filtering iterator can scan many rejected items.
- **Modifying the structure arbitrarily during traversal.** Changes can invalidate the iterator or make results inconsistent.
- **Not distinguishing snapshot from live iterator.** Snapshots have copying costs and different data semantics.
- **Ignoring I/O and memory locality.** Same \(O(n)\) yet actual runtime can differ significantly.

## 20. Practice exercises

**Exercise 1.** A singly linked list has \(n\) nodes. The iterator holds the current node pointer and each next advances to current.next. Determine total traversal time and auxiliary memory.

**Suggested answer:** Each node is visited exactly once and each step is \(O(1)\), so total time is \(\Theta(n)\). The iterator keeps only one pointer, so auxiliary memory is \(O(1)\).

**Exercise 2.** A chaining hash table has \(m\) buckets and \(n\) keys. An iterator scans every bucket and every entry in bucket lists. Give the time bound in terms of both \(m\) and \(n\).

**Suggested answer:** Each bucket is checked once and each key is visited once, so time is \(\Theta(m+n)\). Only when \(m=O(n)\) can it simplify to \(O(n)\).

**Exercise 3.** A stack-based inorder iterator operates on a tree with \(n\) nodes and height \(h\). A single next call can cost \(O(h)\). Why are \(n\) next calls still \(O(n)\) total?

**Suggested answer:** Each node is pushed onto the stack once and popped once. Total stack operations are \(O(n)\), even though an isolated call can perform many operations. Amortized cost per returned element is \(O(1)\).

**Exercise 4.** A filtering iterator scans \(n\) source elements yet only \(k\) elements satisfy the condition. If each check is \(O(1)\), distinguish time in \(n\) from average cost per returned element.

**Suggested answer:** Total scanning time is \(\Theta(n)\). If \(k>0\), average cost per returned element is \(\Theta(n/k)\) by distributing total checks; if \(k=0\), no elements are returned yet \(n\) elements still must be scanned.

## Conclusion

The cost of traversing an entire data structure depends on the number of elements to visit, how the next element is located, and the state the iterator must maintain. Arrays and linked lists can be traversed in \(\Theta(n)\) with \(O(1)\) state; trees usually need an \(O(h)\) stack yet total traversal remains linear; hash tables may have to scan capacity \(m\); adjacency-list graphs need \(O(V+E)\). A single next call can cost more than a constant while total cost remains linear because each node or edge is processed a bounded, finite number of times. Complete analysis must account for initialization, iterator memory, structural modifications, locality, and I/O.
