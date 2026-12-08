# Specifying an Abstract Data Type by Its Set of Operations

In a program, we often need to store data and then perform operations such as inserting, retrieving, searching, or deleting. The same requirement can be implemented with an array, a linked list, a hash table, a tree, or a heap. Before choosing how to store the data, we must answer a more fundamental question: **what must the data object allow us to do, and what does each operation mean?**

That is the role of an **Abstract Data Type** (**ADT**). This lesson belongs to the **Specifications and Costs** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module: building a data structures foundation from arrays, linked lists, stacks, queues, hash tables, trees, heaps, to graphs; understanding invariants, operations, and time and memory costs to choose the right structure for a problem.

After this lesson, you will be able to:

- Distinguish an **ADT specification** from a **data structure implementing the ADT**.
- Describe an ADT using its state set, operation set, inputs/outputs, preconditions, postconditions, and invariants.
- Specify a stack and apply the same approach to queues, sets, maps, priority queues, and graphs.
- Read an operation cost table to choose an implementation while preserving the ADT's behavioral contract.

## 1. An ADT is a behavioral contract, not a data storage layout

An ADT prescribes **what a user can observe and perform** on a kind of data. A good specification answers four groups of questions:

1. **Valid states:** What does the data represent? Which states are allowed to exist?
2. **Operations:** Which operations can create, query, update, or remove elements?
3. **Semantics:** What are each operation's inputs, results, and effects on the state? What happens with invalid inputs?
4. **Limits and guarantees:** Are duplicate elements, duplicate keys, an empty state, `null` values, a traversal order, or a maximum capacity allowed or required? Are there any complexity requirements?

For example, a **stack** follows the *last-in, first-out* (LIFO) rule. Users only need to know that `push(x)` places `x` on top and `pop()` removes and returns the element at the top. The specification does not require the stack to use a dynamic array or a linked list.

| Perspective | ADT | Data structure / implementation |
| --- | --- | --- |
| Primary concern | Operation set and observable behavior | Element layout and memory organization |
| Example with stack | `push`, `pop`, `peek`, `isEmpty`, and the LIFO rule | Dynamic array; singly linked list |
| Example with map | Associating values with keys, lookup, key removal | Hash table; balanced search tree |
| Correctness criterion | Operations obey the contract | Every code path preserves the contract and implementation invariants |
| Efficiency criterion | States performance requirements if needed | Measures and analyzes time and memory as a function of data size |

**Note:** Method names may vary across languages or libraries (`push`/`append`, `peek`/`top`). The name alone does not define the ADT; **the committed behavior** is what counts.

## 2. Components of an operation-based specification

An ADT can be modeled by an abstract state set \(S\), an initial state \(s_0\), and a set of operations \(O\). Each operation takes the current state \(s\) together with an argument \(x\), and determines the next state \(s'\) and return value \(y\):

\[
o(s,x)=(s',y).
\]

This is a **specification model**; an object-oriented API may mutate the object in place and return only `y`, rather than returning both `s'` and `y`. Both representations have the same semantics if sequences of operations produce equivalent observations.

Each operation should be described through at least the following parts:

| Component | Question to answer | Illustration with stack `pop` |
| --- | --- | --- |
| Signature | What does it take, and what does it return? | `pop() -> T`, where `T` is the element type |
| Precondition | When is the operation valid? | The stack currently has at least one element |
| Postcondition | After running successfully, what must be true? | Returns the old top and removes that exact element from the stack |
| State change | How is the data transformed? | Size decreases by one; remaining elements keep their order |
| Error/exception | How are invalid inputs handled? | `pop()` on an empty stack throws `EmptyStack` or returns an error `Result` per the chosen contract |
| Invariant | What must hold in every valid state? | Size is non-negative; the top element is the most recently pushed element that has not yet been popped |

### 2.1. Three common kinds of operations

- **Creation / initialization:** `create`, `empty`, `fromItems` construct a valid initial state.
- **Query:** `size`, `isEmpty`, `peek`, `contains` read information without modifying the state unless the contract explicitly states otherwise.
- **Update:** `insert`, `push`, `dequeue`, `remove`, `put` change the set of elements or relationships among them.

A method can both update state and return a result: `pop()` removes an element and returns it. Therefore, categorizing operations does not replace specifying inputs, outputs, and side effects.

### 2.2. Preconditions versus error-reporting conventions

Writing "`pop` requires a non-empty stack" only defines the **valid input domain**. For users to implement and test consistently, one clear contract must be chosen:

- **Partial operation:** `pop` may only be called when `isEmpty() == false`; calling it outside the precondition falls outside specified behavior.
- **Error-handling operation:** `pop` returns a success result or an `EmptyStack` error; the state remains unchanged when an error occurs.

Avoid simultaneously declaring that `pop` on an empty stack returns `null` while allowing `null` to be stored as an element, because callers then cannot easily distinguish "the top is actually `null`" from "there is no element." A result type that cleanly separates *success/failure* or a specific exception avoids ambiguity.

### 2.3. Invariants at the abstract level and at the implementation level

**Abstract invariants** describe the meaning of the data. For a map, each present key is bound to exactly one current value; for a set, a value does not appear multiple times under the set's equality rule.

**Implementation invariants** depend on the concrete structure. An array-backed stack may have to maintain `0 <= count <= capacity`; a linked-list-backed stack must ensure nodes link in the right direction without forming unintended cycles. ADT users do not need to know internal invariants, but the implementation code must maintain them after every operation.

## 3. Complete specification example: Stack\<T\>

Suppose a stack holds elements of type `T`. We describe the **abstract state** by a finite sequence \([a_1,a_2,\ldots,a_n]\), written from **bottom to top**. The empty sequence \([]\) is the initial state; the last element \(a_n\) is the top when \(n>0\). The state must obey the LIFO rule: removal always selects the most recently added element that has not yet been removed.

### 3.1. Set of operations

| Operation | Input → Output | Conditions and semantics |
| --- | --- | --- |
| `create()` | None → `Stack<T>` | Creates an empty stack |
| `push(x)` | `T` → None | Adds `x` as the new top; size increases by one |
| `peek()` | None → `T` | Returns the current top without modifying the stack; signals an error if empty |
| `pop()` | None → `T` | Returns and removes the top; signals an error if empty |
| `size()` | None → integer | Returns the current number of elements; does not change state |
| `isEmpty()` | None → boolean | True if and only if `size() == 0` |

In this table, `push` and `pop` are operations that mutate the object in place; when `peek`/`pop` signals an error, we choose the convention that **the stack remains unchanged**. For a bounded-capacity stack, we must also specify `push` when full. Here we use a stack that can grow in size until execution resources are exhausted.

### 3.2. State transition rules and specification equations

Let \(S\) be a valid state sequence, \(x\) an element, and \(S\mathbin{+\!+}[x]\) the operation of appending `x` to the end of the sequence:

\[
\begin{aligned}
\mathrm{create}() &= [],\\
\mathrm{push}(S,x) &= S\mathbin{+\!+}[x],\\
\mathrm{peek}(S\mathbin{+\!+}[x]) &= x,\\
\mathrm{pop}(S\mathbin{+\!+}[x]) &= (S,x),\\
\mathrm{size}(S) &= |S|,\\
\mathrm{isEmpty}(S) &= (|S|=0).
\end{aligned}
\]

Here `pop` is written mathematically as `(new state, returned element)`. The equation `pop(push(S, x)) = (S, x)` states that pushing `x` and immediately popping returns `x` and restores the original abstract state. It does not assert that memory regions or element addresses must be identical to before.

**Trace over a sequence of operations:**

```text
Initial:              []             size = 0
push(12):             [12]           size = 1
push(27):             [12, 27]       size = 2
peek() -> 27:        [12, 27]       unchanged
pop()  -> 27:        [12]           size = 1
push(35):             [12, 35]       size = 2
pop()  -> 35:        [12]           size = 1
pop()  -> 12:        []             size = 0
pop()  -> EmptyStack: []             state preserved
```

This trace checks **return values**, **LIFO order**, **element count**, **query immutability**, and **empty-case handling**. Checking only `size()` after each call is not enough: an implementation that mistakenly removes the bottom element could still report the right size.

### 3.3. An implementation satisfying the specification

Python's `list` supports appending and removing elements at the end, so a stack can be implemented as follows:

```python
from typing import Generic, TypeVar

T = TypeVar("T")


class Stack(Generic[T]):
    def __init__(self) -> None:
        self._items: list[T] = []

    def push(self, value: T) -> None:
        self._items.append(value)

    def peek(self) -> T:
        if self.is_empty():
            raise IndexError("peek on empty stack")
        return self._items[-1]

    def pop(self) -> T:
        if self.is_empty():
            raise IndexError("pop on empty stack")
        return self._items.pop()

    def size(self) -> int:
        return len(self._items)

    def is_empty(self) -> bool:
        return not self._items


stack = Stack[int]()
stack.push(12)
stack.push(27)
assert stack.peek() == 27
assert stack.pop() == 27
assert stack.pop() == 12
assert stack.is_empty()
```

The name `is_empty` follows Python naming conventions while having the same semantics as `isEmpty` in the specification table. `IndexError` is the error-reporting choice of this **illustrative implementation**; a production API might define a dedicated `EmptyStack` exception. The `_items` attribute is an internal detail, not part of the ADT's public contract.

With this implementation, `peek`, `pop` at the end of the array, `size`, and `is_empty` take \(O(1)\) time; `push` has **amortized time** \(O(1)\), though a call where the dynamic array must reallocate and copy can take \(O(n)\). Memory to store \(n\) elements is \(O(n)\), aside from reserved capacity in the dynamic array.

## 4. Specifying other ADTs by asking questions about operations

Each ADT has a different access rule. Start from **domain semantics**, then decide on the storage structure.

| ADT | Abstract state | Core operations | Rules that must be stated clearly |
| --- | --- | --- | --- |
| **Sequence/List** | Ordered sequence, duplicates allowed | `get(i)`, `set(i,x)`, `insert(i,x)`, `removeAt(i)`, `size()` | 0-based or 1-based indexing; behavior when `i` is out of range |
| **Stack** | Sequence accessed through the top | `push(x)`, `pop()`, `peek()` | LIFO; empty-stack handling |
| **Queue** | Sequence with front and back | `enqueue(x)`, `dequeue()`, `front()` | FIFO; empty-queue handling |
| **Deque** | Sequence allowing access at both ends | `addFirst`, `addLast`, `removeFirst`, `removeLast` | Two independent ends; empty handling |
| **Set** | Collection of distinct values | `add(x)`, `remove(x)`, `contains(x)` | Equality rule; effect of adding a duplicate |
| **Map/Dictionary** | Collection of key–value pairs, unique keys | `put(k,v)`, `get(k)`, `remove(k)`, `containsKey(k)` | `put` when key already exists; lookup of absent key |
| **Priority Queue** | Collection of prioritized items | `insert(x,p)`, `peekMin()`, `extractMin()` | Whether lowest or highest priority is removed first; tie-breaking policy |
| **Graph** | Vertex set and edge set | `addVertex(v)`, `addEdge(u,v)`, `neighbors(v)`, `hasEdge(u,v)` | Directed/undirected; whether parallel edges, self-loops, or weights are allowed |

### 4.1. Distinguishing FIFO from priority

In a FIFO queue, calling `enqueue(A)`, `enqueue(B)`, `enqueue(C)` means three valid `dequeue()` calls return `A`, `B`, `C` in order. Even if `C` is "more important," an ordinary queue does not reorder items on its own.

In a **min-priority** priority queue, inserting `(A, 5)`, `(B, 2)`, `(C, 4)` causes `extractMin()` to return `B` first. If two elements share the same priority, the specification must state whether they preserve arrival order or may be extracted in any order. A **binary heap** is one way to implement a priority queue; the word "heap" alone does not dictate the entire contract for equal-priority items.

### 4.2. A map must define what "same key" means

Consider the sequence of operations:

```text
put("user-7", "An")
put("user-7", "Bình")
get("user-7")      -> "Bình"
size()             -> 1
remove("user-7")
containsKey("user-7") -> false
```

This specifies a **map that overwrites when a key already exists**. If the problem requires one key to hold multiple values, choose a different ADT, such as a *multimap*, instead of silently changing the meaning of `put`.

Key comparison and hashing rules must also be consistent with the notion of "same key." When using a hash table, two keys considered equal must have compatible hash codes; mutating fields of a key involved in comparison/hashing while stored can break element retrieval. This is an implementation requirement of hash tables to enforce map semantics accurately.

### 4.3. A graph must define its edge model before coding

An API `addEdge(u, v)` is not specific enough on its own. Suppose `V = {A, B, C}` and we add edge `(A, B)`:

- In an **undirected graph**, both `hasEdge(A, B)` and `hasEdge(B, A)` are true.
- In a **directed graph**, only arc `A -> B` exists; arc `B -> A` does not appear automatically.
- If **parallel edges** are allowed, calling `addEdge(A, B)` twice may create two distinct edges; in a *simple graph*, the second addition may leave the graph unchanged.
- If `u` or `v` does not exist yet, the API must specify whether missing vertices are added automatically or an error is raised.

For `neighbors(v)`, state clearly whether the result is a set, sequence, iterator, or edge collection, and whether iteration order is meaningful. When switching from an adjacency list to an adjacency matrix, those decisions **must not change silently** if claiming to implement the same ADT.

## 5. Relating specifications to time and memory costs

One ADT can have multiple valid implementations with different costs. Only after identifying the needed operations and their frequencies should we compare implementation complexities.

Convention: \(n\) is the number of elements; \(V\) is the number of vertices; \(E\) is the number of edges; \(\deg(v)\) is the number of edges incident to vertex \(v\). Costs below describe **typical implementations**, not default guarantees of the ADT name.

| Requirement / ADT | Common implementation | Typical operation costs | Memory cost and notes |
| --- | --- | --- | --- |
| Indexed access on a sequence | Dynamic array | `get(i)` \(O(1)\); middle insert/remove \(O(n)\) | \(O(n)\), may reserve extra capacity |
| Insert/remove next to a known node | Singly linked list | Insert/remove after a known node \(O(1)\); finding a node or positional access \(O(n)\) | \(O(n)\), extra link overhead per node |
| LIFO stack | Dynamic array or linked list at head | `push`/`pop` \(O(1)\) amortized with dynamic array; \(O(1)\) at head of linked list | Both \(O(n)\); differ in allocation and memory locality |
| FIFO queue | Circular array or linked list with head/tail pointers | `enqueue`/`dequeue` \(O(1)\) amortized with dynamic circular array; \(O(1)\) with two-ended list | \(O(n)\); avoids shifting all elements on dequeue |
| Map/Set needing fast lookup | Hash table | Insert/search/remove typically \(O(1)\) **expected/average**, worst case can be \(O(n)\) | \(O(n)\) average storage, plus empty table slots |
| Map/Set needing key order | Balanced search tree | Search/insert/remove \(O(\log n)\) worst case | \(O(n)\); supports ordered key traversal |
| Priority queue | Binary heap | `peekMin` \(O(1)\), `insert` and `extractMin` \(O(\log n)\) | \(O(n)\); does not support searching an arbitrary key in \(O(1)\) |
| Sparse graph | Adjacency list | Iterating `neighbors(v)` \(O(\deg(v))\); probing one edge can be \(O(\deg(v))\) | \(O(V+E)\) |
| Dense graph or frequent edge checks | Adjacency matrix | `hasEdge(u,v)` \(O(1)\); scanning all neighbors of a vertex \(O(V)\) | \(O(V^2)\) |

The costs in the table must be interpreted accurately:

- **Worst case** is the upper bound when the input causes the maximum work under the model considered. Hash table lookup can degrade under severe collisions.
- **Amortized** averages over an entire sequence of operations. A single append to a dynamic array may copy \(n\) elements, yet the total cost across many consecutive appends still gives \(O(1)\) amortized per append under an appropriate growth policy.
- **Expected** relies on probabilistic assumptions, such as about the hash function or key distribution. It is not a guarantee that every input is fast.
- **Memory** is also part of the decision: hash tables reserve empty slots to reduce collisions; linked lists carry extra pointers; adjacency matrices allocate proportionally to the square of vertices even with few edges.

One cannot conclude "the map ADT is \(O(1)\)" without stating how the map is implemented, which operation is measured, what assumptions hold, and whether the bound is expected or worst case. Likewise, a queue implemented with Python's `list.pop(0)` shifts trailing elements and costs \(O(n)\) per dequeue; `collections.deque.popleft()` fits FIFO needs better because removing from the front is \(O(1)\).

## 6. Process for writing a specification from a real requirement

Suppose a system must **process requests in the order received**. Do not immediately jump to an array or linked list. Walk through these steps:

1. **State observable behavior:** earlier requests must be processed first (FIFO); waiting requests do not reorder themselves.
2. **Define the state:** a sequence of pending requests, from front to back.
3. **Choose minimal operations:** `enqueue(request)`, `dequeue()`, `front()`, `size()`, `isEmpty()`.
4. **Write the contract:** `enqueue(x)` appends `x` at the back; `dequeue()` returns and removes the front element; `front()` reads only the front element; reading or removing from an empty queue must yield a defined error result.
5. **Define boundaries:** is there a queue length cap; how is full handled; will multiple threads call concurrently; must it persist across restarts?
6. **Set cost targets:** if enqueue/dequeue volume is high, both need to be near \(O(1)\); if arbitrary positions are accessed often, a plain queue interface may be insufficient.
7. **Select and verify an implementation:** a circular array or deque is a candidate; test operation sequences and empty/full edge cases, then benchmark under realistic load if performance matters.

Example of implementation-independent behavioral verification:

```text
enqueue(R1)          state: [R1]
enqueue(R2)          state: [R1, R2]
front() -> R1        state: [R1, R2]
dequeue() -> R1      state: [R2]
enqueue(R3)          state: [R2, R3]
dequeue() -> R2      state: [R3]
```

If we later switch from a linked list to a circular array, this sequence of results must remain identical. That is the practical benefit of a **stable ADT contract**.

## 7. Common pitfalls when writing specifications

| Misconception | Accurate understanding |
| --- | --- |
| "An ADT is a class." | A class is an implementation/API packaging construct in some languages; an ADT is a language-independent concept and behavioral contract. |
| "Listing function names is enough to specify." | `remove(x)` must still specify whether it removes one or all copies, the result when not found, and the resulting state. |
| "A stack must use an array." | A stack can also use a linked list; the core requirement is LIFO and the operation contracts. |
| "A set is a list without duplicates." | A set does not by default provide positional order or indexed access; element equality rules must be specified clearly. |
| "A hash table is the map ADT." | A hash table is one implementation of a map or set, with its own assumptions and costs. |
| "A priority queue is always FIFO on ties." | Only true when the contract requires tie stability and the implementation enforces it. |
| "The fastest single operation is always best." | Must consider the *entire operation mix*, usage frequencies, worst-case guarantees, memory cost, and system simplicity. |

When writing a specification, check whether two independent implementers reading the same document would agree on: **which inputs are valid, what outputs must occur, how state changes, and how edge cases are handled**. If they cannot agree, the document is missing semantics.

## 8. Self-check exercises

**Exercise 1 — Stack behavior.** Starting from an empty stack, call `push(4)`, `push(9)`, `pop()`, `push(2)`, `peek()`. State the return values of `pop` and `peek`, and the final state (bottom → top).

**Exercise 2 — Map contract.** Write the postcondition of `put(k, v)` when key `k` already exists, under the overwrite convention. Does `size()` change? Why?

**Exercise 3 — Choosing an implementation.** One service stores millions of keys, needs fast exact lookups, and does not need sorted key traversal. Another service must frequently list keys in ascending order. Would you consider a hash table or a balanced search tree for each service? State your cost assumptions.

**Exercise 4 — Graph.** Complete the contract for `addEdge(u,v)` and `neighbors(v)` in a **directed graph without parallel edges**. What else must be specified when `u` or `v` is not yet in the vertex set?

<details>
<summary>Answer hints</summary>

1. `pop()` returns `9`; `peek()` returns `2`; final state is `[4, 2]`.
2. The value associated with `k` is replaced by `v`, all other keys remain unchanged; `size()` does not change because the number of distinct keys does not increase.
3. The first case typically favors a hash table with \(O(1)\) expected lookup; the second favors a balanced search tree with \(O(\log n)\) operations and ordered key traversal. Workload, key distribution, and memory must also be considered.
4. For example: `addEdge(u,v)` adds arc `u -> v` only if absent; `neighbors(v)` returns the collection of target vertices of outgoing arcs from `v`. Must clearly choose a policy to auto-create missing vertices or raise an error; also specify how self-loops `v -> v` are handled and whether traversal order is guaranteed.

</details>

## 9. Key takeaways

**ADT specification proceeds from operations to semantics.** Before choosing an array, linked list, hash table, tree, heap, or graph representation, define the valid states along with each operation's signature, preconditions, postconditions, errors, and invariants. Only then analyze costs for the operation sequences that actually arise in the problem. A good implementation must both **uphold the contract** and meet **time and memory targets**.
