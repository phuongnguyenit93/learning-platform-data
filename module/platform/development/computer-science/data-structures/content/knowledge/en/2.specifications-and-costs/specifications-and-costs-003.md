# Separating Usage Interface from Storage Details

> **Module:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Building a data structures foundation across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learning invariants, operations, and time/memory complexity to select the right structure for each problem.  
> **Chapter:** Specifications and Costs

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **usage interface (API)**, **behavioral specification**, **abstract data type (ADT)**, and **storage representation/implementation**.
2. Describe an operation by its **inputs, outputs, preconditions, postconditions, and error cases** without depending on arrays or linked lists.
3. Identify **representation invariants** and explain why invariants must be preserved after each operation.
4. Illustrate two different implementations with the same observable behavior; recognize when swapping implementations can affect performance.
5. Evaluate implementation choices based on **time and memory complexity** and realistic access patterns.

## 1. One requirement, multiple ways to store data

Suppose an editor needs an **Undo** feature. Every time the user performs an action, the system records it; when Undo is pressed, the system retrieves the **most recent remaining action**.

The developer implementing Undo only needs two actions:

- **push(action):** Record a new action.
- **pop():** Retrieve and remove the most recent remaining action.

That is the **desired behavior**. Whether the data lives in a dynamic array, a chain of linked nodes, or a specialized memory buffer is an **implementation** decision. As long as two implementations return the same results and handle errors under the same rules, client code can remain unchanged.

~~~text
               CODE USING STACK
            push(A)  push(B)  pop()
                       |
                       v
            INTERFACE + SPECIFICATION
           pop() must return B (LIFO)
                  /          \
                 v            v
        Array-backed Stack   Linked-node Stack
            [A, B]           top -> B -> A -> null
~~~

**Core idea:** The interface answers **"which operations can be called, and with what meaning?"**; storage details answer **"how is the data arranged and how is each operation carried out internally?"**.

## 2. Four conceptual layers to keep distinct

| Layer | Question | Example with stack |
| --- | --- | --- |
| **Usage interface (API)** | Which methods does the caller invoke, and what are their parameters and return types? | push(x), pop(), peek(), is_empty() |
| **Specification / ADT** | What **must each operation mean** and guarantee? | pop() retrieves the most recently added element not yet removed |
| **Representation** | Which internal components store the abstract state? | A list whose last element is the top, or a pointer to the front node |
| **Implementation** | Which statements update internal components to satisfy the specification? | list's append()/pop(); creating nodes and updating next links |

### 2.1. The interface is the caller's point of contact

An interface lists the public members external code may call: operation names, arguments, results, exceptions, and sometimes types and performance constraints. An interface that **only lists method names** is not yet a complete specification. For example, the name **pop()** does not tell us whether it removes from the front, back, minimum value, or an arbitrary element.

### 2.2. The specification describes observable behavior

A specification states precisely what must hold when using the interface. For a stack, the abstract state can be understood as a **sequence of elements in the order they were added**:

~~~text
Initial:            []
push("A")       ->  ["A"]
push("B")       ->  ["A", "B"]
peek()          ->  returns "B", state stays ["A", "B"]
pop()           ->  returns "B", state becomes ["A"]
pop()           ->  returns "A", state becomes []
~~~

We can describe these rules precisely **without knowing any memory addresses or node types**.

### 2.3. Abstract Data Types (ADTs) focus on operation rules

An **ADT (abstract data type)** is a model describing abstract values and valid operations over them. Stacks, queues, maps, sets, and priority queues are familiar examples.

An ADT is not identical to a specific Python or Java class: one **stack ADT** can have many implementing classes; conversely, a single array can implement several different ADTs. Thus, when choosing an ADT, prioritize **the domain rules to guarantee**; when choosing an ADT implementation, prioritize **operation and storage costs**.

### 2.4. Representation is an internal decision

Two representations of the same stack:

~~~text
Dynamic array (top at the end):
index     0     1     2
       [ "A", "B", "C" ]
                       ^ top

Singly linked list (top at the head):
_top -> ["C" | next] -> ["B" | next] -> ["A" | null]
~~~

External code should never need to know about **_top** or **_items**. If callers must access those fields directly to perform a routine task, the abstraction boundary is either under-designed or misused.

## 3. Write operation contracts before implementing

A good interface comes with a **contract**: what an operation accepts, does, returns, and when it errors. Suppose we choose these rules for our stack:

| Operation | Precondition | Result and postcondition | Details to hide |
| --- | --- | --- | --- |
| **push(x)** | x is an allowed value to store | Adds x as the top element; count increases by 1 | Appending to an array vs. allocating a new node |
| **pop()** | Stack is non-empty | Returns and removes the top element; count decreases by 1 | Shifting elements vs. relinking pointers |
| **peek()** | Stack is non-empty | Returns the top element; **leaves state unchanged** | Reading last slot vs. reading head node |
| **is_empty()** | None | Returns True when there are no elements; leaves state unchanged | Comparing length vs. checking pointer |
| **len(stack)** | None | Returns current element count; leaves state unchanged | Maintaining a counter vs. measuring length |

In this example, we specify that **pop()** and **peek()** raise **IndexError** on an empty stack. This is **a choice of this specific specification**, not a universal requirement that every stack API on Earth use that exact exception; another design might return an optional value or an error status.

**Preconditions** describe what is assumed before an operation runs; **postconditions** describe the state or result that must hold after a successful operation. Error specifications define behavior when conditions are not met. Writing all three prevents callers from relying on accidental details of a particular implementation.

### Specification via abstract state

Let S be the current sequence of elements from bottom to top, and x a new value:

- **push(x):** S becomes S with x appended at the end.
- **pop():** For non-empty S, returns the last element and replaces S with the sequence without its last element.
- **peek():** For non-empty S, returns the last element, leaving S intact.
- **is_empty():** Returns whether S has length 0.
- **len():** Returns the length of S.

This is a **logical model**. It does not require S to be physically stored as an array.

## 4. First implementation: dynamic-array-backed stack

In Python, **list** supports adding and removing elements at the end, so a dynamic-array stack can be implemented as:

~~~python
class ArrayStack:
    def __init__(self):
        self._items = []

    def push(self, value):
        self._items.append(value)

    def pop(self):
        if self.is_empty():
            raise IndexError("pop from empty stack")
        return self._items.pop()

    def peek(self):
        if self.is_empty():
            raise IndexError("peek from empty stack")
        return self._items[-1]

    def is_empty(self):
        return len(self._items) == 0

    def __len__(self):
        return len(self._items)
~~~

**Representation convention:** The last element of **_items** is the stack top. After push("A") and push("B"), internal state is ["A", "B"]. On pop(), **list.pop()** at the end returns "B".

The key representation invariant here is that **_items** is always a valid list and **the list's order** always matches element order from bottom to top. There is no separate counter to keep synchronized. Every public operation preserves this convention.

## 5. Second implementation: linked-list-backed stack

With the exact same interface and specification, we can use linked nodes:

~~~python
class _Node:
    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node


class LinkedStack:
    def __init__(self):
        self._top = None
        self._size = 0

    def push(self, value):
        self._top = _Node(value, self._top)
        self._size += 1

    def pop(self):
        if self.is_empty():
            raise IndexError("pop from empty stack")
        value = self._top.value
        self._top = self._top.next
        self._size -= 1
        return value

    def peek(self):
        if self.is_empty():
            raise IndexError("peek from empty stack")
        return self._top.value

    def is_empty(self):
        return self._top is None

    def __len__(self):
        return self._size
~~~

In this approach, **_top** holds a reference to the top node. On push, the new node points to the previous top node; on pop, **_top** advances to the next node. **_size** tracks the number of nodes in the stack.

This representation has its own invariants:

1. If **_top** is None then **_size** equals 0; if the stack is non-empty, **_top** is a valid node.
2. Following **next** links from **_top** traverses exactly **_size** nodes and terminates at None.
3. The node chain of a valid stack **contains no cycles**.
4. Order from **_top** downward runs from the most recently added remaining element to the earliest added remaining element.

The internal rules differ from those of a dynamic array, yet **users receive the exact same results** when calling push, pop, peek, is_empty, or len.

### Sharing one piece of client code across both implementations

Both classes provide the same method names and behavior:

~~~python
def run_undo_example(stack):
    stack.push("type A")
    stack.push("type B")
    print("About to undo:", stack.peek())
    print("Undid:", stack.pop())
    print("Remaining:", len(stack))
    print("Undid:", stack.pop())
    print("Empty:", stack.is_empty())


run_undo_example(ArrayStack())
run_undo_example(LinkedStack())
~~~

Each call prints the exact same sequence of results:

~~~text
About to undo: type B
Undid: type B
Remaining: 1
Undid: type A
Empty: True
~~~

The function **run_undo_example** never checks the type of **_items** or **_top**, needs no knowledge of where elements sit in memory, and does not change when swapping implementations. This is **substitutability** at the level of the defined contract.

> **Python note:** A leading underscore such as **_items** or **_top** signals an "internal member" by convention; it does not strictly block other code from accessing it. Callers should respect interface boundaries; other languages offer stricter **private** enforcement.

## 6. Abstraction function and representation invariants

To explain more deeply why both implementations above are correct, we separate **abstract state** (what users observe) from **concrete state** (internal data).

The **abstraction function** interprets a stored state as an ADT's logical value:

- For **ArrayStack**, reading **_items** from start to end gives the abstract sequence from bottom to top.
- For **LinkedStack**, traversing nodes from **_top** to the end and reversing the order yields the abstract sequence from bottom to top.

Example:

~~~text
Logical state:         [A, B, C] (C is top)

ArrayStack._items:     [A, B, C]
LinkedStack._top:       C -> B -> A -> null

Two representations -->  same abstract value
~~~

An operation is implemented correctly when:

1. It accepts a concrete state that **satisfies the invariant**.
2. It performs changes and returns outputs matching the abstract specification.
3. The concrete state afterward **still satisfies the invariant**.

For instance, if **LinkedStack.pop()** moves **_top** to the next node but forgets to decrement **_size**, the representation state becomes inconsistent: **len(stack)** reports the wrong value even though pop() just returned the right element. Preserving invariants is just as critical as returning the right value on a single call.

**Encapsulation** prevents external code from altering links or counters directly, thereby upholding the specification's promises. Avoid returning direct mutable references to internal storage if callers could break structural rules.

## 7. Same behavior does not mean same cost

Both stack implementations return identical results, yet have different storage models. Let **n** be the current number of elements:

| Operation / property | Dynamic array (list) | Singly linked list |
| --- | --- | --- |
| **push(x)** | **O(1) amortized**; occasionally **O(n)** on capacity growth | **O(1)** under node-operation model |
| **pop()** at top | **O(1) amortized**; capacity shrinking could trigger copying | **O(1)** given top pointer |
| **peek()** | **O(1)** | **O(1)** |
| **is_empty()**, **len()** | **O(1)** | **O(1)** because _size is stored |
| **Total memory** | **O(n)**, may hold unused reserved slots | **O(n)**, each node carries an extra next reference |
| **Practical characteristics** | Usually favorable for locality/cache; occasional reallocation | No full-sequence shift when pushing at top; allocates and manages many nodes |

In the table, **O(1) amortized** means that over a long sequence of operations, total cost divided by operation count remains constant, even if individual operations cost **O(n)**. With a list, resizing capacity may require copying existing references.

Conversely, saying linked-node operations at the top cost **O(1)** uses an **algorithmic complexity model** where creating a node and updating a few references are constant-cost steps. Actual wall-clock time still depends on the memory allocator, interpreter, and CPU cache.

**Do not conclude a linked list is always faster than a dynamic array** just from an O(1) label. Two implementations of the same complexity order can have vastly different constant factors and memory footprints. For many Python tasks, **list** is a concise, efficient choice for a stack; a linked list helps illustrate pointer mechanics and representation invariants.

### Is complexity part of the interface?

Distinguish two aspects:

- **Functional contract:** what push/pop return, which order is preserved, how empty states behave. Keeping this contract allows application code to swap implementations without changing meaning.
- **Non-functional requirements:** memory budgets, latency limits, scalability, or complexity guarantees. Changing implementations can keep results right **while failing performance requirements**.

For example, if a design document requires **push to be O(1) worst-case under the assumed allocation model**, a dynamic array with O(n) resizes does not meet that requirement. Thus, **"substitutable in results" does not automatically mean "substitutable in performance"**.

## 8. Same ADT, different implementations in other structures

### 8.1. Queue: same FIFO, different dequeue costs

The queue ADT guarantees **first-in, first-out (FIFO)** order. A simple interface might include **enqueue(x)**, **dequeue()**, and **front()**.

| Representation | enqueue at back | dequeue at front | Notes |
| --- | --- | --- | --- |
| Python **list** using append and pop(0) | O(1) amortized | **O(n)** | pop(0) shifts all remaining elements |
| **collections.deque** | **O(1)** at both ends | **O(1)** at both ends | Ideal for double-ended updates, not optimized for middle indexing |
| Linked list with both head and tail | **O(1)** | **O(1)** | Must update head/tail properly when transitioning between empty and non-empty |
| Circular buffer with sufficient capacity | **O(1)** if space remains | **O(1)** | Needs full/empty rules; auto-resizing can make resize O(n) |

Domain code calling FIFO enqueue/dequeue stays intact when switching representations. However, implementing a queue with **list.pop(0)** on many elements can degrade performance severely even though results stay right.

### 8.2. Map: key lookup via hash table or tree

The map ADT maps **unique keys → values**. An interface may include **put(key, value)**, **get(key)**, and **remove(key)**.

- **Hash table:** Key lookup/insert/remove is typically **O(1) average**, can slow under unfavorable collisions; uses table memory and does not automatically maintain **sorted key order**.
- **Balanced search tree:** Key lookup/insert/remove is typically **O(log n)**, supports efficient ascending key traversal; must maintain links and balance.

If the contract only asks to **retrieve values by key**, both are candidates. If it needs **range queries, minimum key lookup, or ascending traversal**, those capabilities belong in the specification and point to an implementation supporting order.

**Do not confuse insertion order with sorted order:** Python dictionaries currently preserve insertion order during iteration, which does not mean keys are sorted in ascending order.

### 8.3. Graph: same relationships, different edge storage

A graph may expose **add_edge(u, v)**, **has_edge(u, v)**, and **neighbors(u)**. The specification must state whether the graph is directed or undirected, whether parallel edges/self-loops are permitted, and how missing vertices are handled.

| Graph representation | Memory | Edge check u–v | Listing neighbors of u |
| --- | --- | --- | --- |
| **Adjacency list** using plain lists | **O(V + E)** | **O(deg(u))** via linear scan | **O(deg(u))** to iterate stored neighbors |
| **Adjacency matrix** | **O(V²)** | **O(1)** given vertex indices | **O(V)** to scan a row |

V is vertex count, E is edge count, and **deg(u)** is the number of neighbors of u in the respective representation. If adjacency lists store **hash sets** per vertex, edge checks can reach **O(1) average**, trading extra memory for hash structures. These costs assume vertex indices or row mappings are already available.

The graph-level invariant is that **edges and relationships match the specification**; matrices and adjacency lists are simply two different representations.

### 8.4. Priority queue: priority extraction does not mandate a heap

A **priority queue** guarantees removal returns the highest-priority item (under the comparison convention). Implementations include:

- Unsorted list: insertion typically **O(1)**; finding and removing the top-priority item can be **O(n)**.
- Binary heap: peeking the top-priority item **O(1)**, insertion and removal typically **O(log n)**.

If priorities tie, the specification must clarify whether **FIFO among equal-priority items** is required. A standard heap **does not guarantee** such stability by default; an implementation can attach monotonically increasing sequence numbers to satisfy it.

## 9. Designing APIs clear enough to swap implementations

### 9.1. Questions a specification must answer

1. **What is the logical state?** Ordered sequence, duplicate-free set, key–value mapping, or vertex–edge set?
2. **What are the public operations?** Parameters, results, and how "front," "back," and "priority" are defined?
3. **How are errors and boundary inputs handled?** Empty state, missing key, duplicate key, out-of-range index, uncreated vertex?
4. **Does order matter?** FIFO, LIFO, ascending, insertion order, or completely unspecified?
5. **Are there time/memory constraints?** E.g., frequent indexed reads, millions of updates, strict memory cap?
6. **Does the structure expose direct access or mutation of internal memory?** If so, how are invariants still protected?

### 9.2. A common design mistake: leaking storage details

Suppose a stack class publicly exposes **_items** directly to callers. External code could sort, delete, or insert into the middle of that list. Then:

- The rule restricting additions/removals to the top is bypassed.
- A linked-node implementation would have to fake an internal list that does not exist.
- Switching storage breaks callers that depended on a particular data layout.

A maintainable design **exposes only operations truly belonging to the contract**, keeping management of the representation inside the class or module. If exporting all data is needed, design an explicit operation and specify whether it returns **a copy, an iterator, or a read-only view**, along with ordering rules.

### 9.3. Another mistake: testing results while forgetting invariants

For example, implementing LinkedStack.pop() so it returns the right item while forgetting to decrement **_size**. A test checking only pop values misses the bug; checking **len()** afterward or verifying invariants catches it.

When building a data structure, check these scenarios against the specification: empty state, single element, repeated push/pop, peek leaving data unchanged, and exception-raising calls keeping state valid. These are **design verification prompts**, not a substitute for thorough QA.

## 10. Practical workflow from specification to storage selection

**Step 1 — Describe the domain requirement.** E.g., "Every Undo must retrieve the most recent remaining action."

**Step 2 — Define abstract state and contract.** Select the stack ADT; clearly specify push, pop, peek, empty handling, and length interpretation.

**Step 3 — Pick candidate representations.** Dynamic array or linked list; note which methods will be called most often.

**Step 4 — Define invariants for each representation.** For array: top-at-end convention; for linked list: top pointer, acyclic node chain, and consistent size counter.

**Step 5 — Implement to preserve specification and invariants.** After every successful operation, the concrete state must still represent the right logical state.

**Step 6 — Evaluate costs.** Compare dominant operation costs, auxiliary memory, allocation costs, and worst-case data scenarios to meet.

**Step 7 — Verify through the public interface.** Run the same scenarios across candidate implementations; separate **correctness** testing from **performance** measurement.

## 11. Self-check

**Question 1.** A dynamic-array stack and a linked-list stack both support LIFO push/pop. Which aspects belong to the specification, and which belong to storage details?

**Question 2.** A queue using Python list.pop(0) and a queue using collections.deque both return items in FIFO order. Can we conclude they have the same performance? Why?

**Question 3.** In LinkedStack, after pushing three items, _size is 3 while the next chain has only two nodes. What went wrong?

**Question 4.** An application looks up users by ID and must also list IDs in ascending order. Why is saying "we need a get(id) interface" not enough?

**Question 5.** If callers directly access _items and sort the list, what breaks when replacing ArrayStack with LinkedStack?

<details>
<summary>Answer hints</summary>

1. **push/pop and the LIFO rule** belong to the behavioral specification; **dynamic arrays, linked nodes, pointers, and memory layout** are representation/implementation details.
2. No. With list.pop(0), dequeuing from the front is usually **O(n)** due to shifting elements; with deque, front removal is typically **O(1)**.
3. **The representation invariant is violated**: the counter does not reflect the actual number of nodes; either the _size update or node linking must be fixed.
4. Because the **ascending-order traversal** requirement must also be part of the specification. Hash tables favor exact-key lookup; balanced search trees favor ordered queries.
5. Caller code depended on a specific representation. LinkedStack has no _items list; moreover, direct internal mutation bypasses the contract and breaks stack rules.

</details>

## Key Takeaways

**Interfaces and specifications** define what a data structure must provide to callers; **representations and implementations** decide how the structure fulfills those promises. Two implementations can be **behaviorally equivalent** while differing in **time complexity, memory footprint, and practical performance characteristics**. To design structures that are replaceable and verifiable, write clear **operation contracts**, enforce **representation invariants**, and choose storage according to the workload.
