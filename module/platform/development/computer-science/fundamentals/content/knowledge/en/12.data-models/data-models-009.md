# Abstract Data Types and Separating Interface from Implementation

When writing a browser, we must manage the **Back** button history. When handling network requests, we must hold jobs waiting their turn. When building a lookup tool, we must look up values by key. All three problems involve storing and manipulating data, yet **how data is organized internally is not necessarily what the user of that structure needs to know**.

For example, the user of a **stack** only needs to know: push an element onto the top and pop the element off the top. They do not need to know whether the stack uses an array, a linked list, or a manually managed memory region. If the storage method changes while every operation keeps the same observable outcome per contract, the code using the stack does not need to change.

That is the core idea of an **Abstract Data Type (ADT)**: describing a data type through **meaningful values and operations**, separated from **representation details and implementation algorithms**. In the *Data Models* chapter of Computer Science Fundamentals, understanding ADTs connects abstraction, specifications, data structures, complexity, and designing software that can be tested, swapped, and extended.

## 1. What Is an Abstract Data Type?

An ADT is a conceptual model defining:

1. **An abstract value domain** that users can reason about, such as an ordered sequence or a key–value mapping.
2. **Permitted operations**, such as insert, retrieve, delete, or lookup.
3. **Operation semantics**, i.e., given a valid state and input, what result the operation returns and what new state it produces.
4. **Usage conditions and error behavior**, e.g., whether popping from an empty stack raises an error or returns a value indicating absence.

For example, a Stack follows **LIFO — Last In, First Out**: the most recently added element is removed first, provided no other operation altered that order.

If we execute:

```text
push("A")
push("B")
push("C")
pop()       -> "C"
pop()       -> "B"
pop()       -> "A"
```

every implementation satisfying the Stack contract must exhibit the same LIFO behavior. The contract **does not mandate** using contiguous array slots, nor does it mandate pointers linking individual nodes.

### "Abstract" Does Not Mean "Vague"

A description like "a structure storing multiple values with add and remove functions" **is not a complete specification**: remove from the front, back, randomly, or by priority? What happens when empty? Are duplicates kept?

Abstraction means **hiding details unnecessary for the user**, while observable behaviors must still be clearly defined. A good ADT can be very strict semantically without mentioning a single byte of internal storage layout.

## 2. Distinguishing ADT, Interface, and Data Structure

Three terms often appear side by side, yet answer different questions:

| Concept | Question It Answers | Stack Example |
| --- | --- | --- |
| **ADT — Abstract Data Type** | What does the data mean and what rules must operations obey? | `push` adds to top, `pop` removes from top under LIFO |
| **Interface / API** | By what names, parameters, return types, and errors do callers invoke operations? | `push(value)`, `pop()`, `peek()`, `is_empty()` |
| **Data structure / representation** | How is state organized in memory or storage? | Dynamic array, linked list, fixed array |
| **Implementation** | Which algorithms execute those operations over the representation? | `append`/`pop` at end of array, or insert/remove head node |

A **code-level interface** concretizes operations, yet function signatures alone do not express full semantics. Two classes both having a `remove()` method can behave very differently if one removes the front of a queue while the other removes an arbitrary element.

Conversely, an ADT is a **programming-language-independent** model: it can be implemented in Python, Java, C++, Rust, or a distributed system. Language and type systems affect how the contract is realized, without changing the LIFO concept of a Stack.

### ADT Is Not Synonymous with Abstract Class

In object-oriented programming, an `abstract class` or `interface` is a **language mechanism** for organizing and constraining operations. An ADT is a **specification concept**; it does not require inheritance, abstract classes, or an object-oriented language.

A module providing functions over an encapsulated data type, or an operation protocol checked by a type system, can also realize an ADT. What matters remains **behavioral contracts and representation hiding**.

### ADTs and Data Models Are Not Identical

A JSON schema describing a record with `user_id`, `email`, and `created_at` primarily specifies **data shape and constraints**. An ADT also specifies **operations and state-transition rules**; for example, a Set specifies that adding an existing element does not increase element count. The two perspectives complement each other in system design.

## 3. Formal Specification of a Stack

To clarify the separation between behavior and implementation, we describe a Stack of elements of type `T` using **an abstract sequence**:

\[
s=\langle x_1,x_2,\ldots,x_n\rangle,
\]

where `x_1` is at the **bottom**, `x_n` is at the **top**, and `n\ge0`. The empty sequence is denoted `\langle\rangle`.

Operations can be specified as:

| Operation | Precondition | Return Value | State After Operation |
| --- | --- | --- | --- |
| `empty()` | None | Empty Stack | `\langle\rangle` |
| `push(x)` | Valid Stack exists | No return value required | `\langle x_1,\ldots,x_n,x\rangle` |
| `peek()` | `n>0` | `x_n` | Unchanged |
| `pop()` | `n>0` | `x_n` | `\langle x_1,\ldots,x_{n-1}\rangle` |
| `is_empty()` | None | `n=0` | Unchanged |
| `len()` | None | `n` | Unchanged |

**Behavior when empty:** in this lesson, we choose `peek` and `pop` to **raise `IndexError`** if the Stack is empty. That is a contract decision; another design might choose an `Option[T]` result type or explicit error codes. No single rule fits every language and application.

### Observable Laws of a Stack

For every valid Stack `s` and value `x`:

\[
\operatorname{peek}(\operatorname{push}(s,x))=x.
\]

If `push` is expressed as a pure state transformation, then `pop` immediately after `push` returns `x` **and restores state `s`**:

\[
\operatorname{pop}(\operatorname{push}(s,x))=(x,s).
\]

Additionally:

\[
\begin{aligned}
&\operatorname{isEmpty}(\operatorname{empty}())=\text{true},\\
&\operatorname{len}(\operatorname{push}(s,x))=\operatorname{len}(s)+1.
\end{aligned}
\]

In code with in-place state mutation, `push(s,x)` does not necessarily return a new Stack; the formulas above are **model notation** describing what is observed after a sequence of calls, not literal Python syntax to run verbatim.

### What Cannot Be Inferred from the Specification

The Stack contract above **does not state**:

- Whether memory uses arrays or pointers.
- Whether dynamic allocation happens on insertion.
- How many nanoseconds popping takes.
- Physical ordering of storage cells.
- Whether concurrent multi-threaded calls are safe.
- Whether there is a capacity limit beyond constraints published by the interface.

These are **implementation properties or non-functional guarantees**, requiring separate documentation if callers depend on them.

## 4. Writing a Stack Interface with Python `Protocol`

Python supports `Protocol` in its type-hinting system. We can write a **structural interface** for Stack operations as follows:

```python
from typing import Protocol, TypeVar

T = TypeVar("T")


class Stack(Protocol[T]):
    def push(self, value: T) -> None: ...
    def pop(self) -> T: ...
    def peek(self) -> T: ...
    def is_empty(self) -> bool: ...
    def __len__(self) -> int: ...
```

This form states that compatible objects must have methods with matching signatures. A static type checker can catch missing methods or mismatched types.

However, `Protocol` **does not prove LIFO rules**. A class having those signatures whose `pop` always returns the oldest element still violates **the ADT contract**. In Python, type hints also do not automatically enforce runtime type checking on every call.

For a complete specification, combine:

1. **Signatures and types** of operations.
2. **Preconditions, postconditions, and error rules**.
3. **Behavioral laws**, such as `pop` after `push` returning the newly pushed element.
4. **Tests or proofs** confirming each implementation obeys the contract.

```text
Application / algorithm
        |
        v
   Stack Interface
      /      \
     v        v
Dynamic-array Linked-list
   Stack        Stack
```

The desired dependency direction is **application depends on interface**, while representation remains an interchangeable detail underneath.

## 5. First Implementation: Stack via Dynamic Array

In Python, `list` is an ordered sequence typically implemented as a dynamic array. We can use the end of the list as the top of the Stack:

```python
from typing import Generic


class ArrayStack(Generic[T]):
    def __init__(self) -> None:
        self._data: list[T] = []

    def push(self, value: T) -> None:
        self._data.append(value)

    def pop(self) -> T:
        if not self._data:
            raise IndexError("Stack is empty")
        return self._data.pop()

    def peek(self) -> T:
        if not self._data:
            raise IndexError("Stack is empty")
        return self._data[-1]

    def is_empty(self) -> bool:
        return len(self._data) == 0

    def __len__(self) -> int:
        return len(self._data)
```

Testing operations:

```python
s = ArrayStack[int]()
s.push(10)
s.push(20)
print(s.peek())      # 20
print(len(s))        # 2
print(s.pop())       # 20
print(s.pop())       # 10
print(s.is_empty())  # True
```

### Key Points on Cost

- `peek` and `len` take `O(1)` operations at Python's sequence-model level.
- `pop` at the **end** of a `list` typically costs `O(1)`.
- `append` at the end has **`O(1)` amortized** cost, without promising every single call takes identical time: occasionally the array must grow capacity and copy references.
- Memory holding `n` elements scales as `O(n)`, possibly with **spare capacity** from array-growth policy.

Writing `pop(0)` instead of `pop()` forces Python to shift elements after index 0, usually costing `O(n)`. On the exact same `list`, choosing **front vs. back** as the top alters operation complexity.

### Why Should `_data` Be Treated as Private?

The leading underscore in Python is a **communication convention**, not absolute access prevention. Users could still write `s._data.clear()`, yet doing so **bypasses the interface**. An algorithm depending on `_data` is no longer representation-independent and can break when switched to a linked-list Stack.

In ADT design, we intentionally keep representation details behind an **abstraction boundary**, publishing only supported operations.

## 6. Second Implementation: Stack via Linked List

Instead of storing all elements in a dynamic array, we can store them in **nodes**. Each node holds a value and a reference to the next node. Reference `head` points to the **top** of the Stack.

```text
After push("A"), push("B"), push("C"):

head
 |
 v
["C"] -> ["B"] -> ["A"] -> None

pop() returns "C", then head moves to node "B".
```

An implementation can use a node class and Stack class as below. The snippet continues using `T` and `Generic` declared in earlier examples:

```python
from dataclasses import dataclass
from typing import Optional


@dataclass
class _Node(Generic[T]):
    value: T
    next: Optional["_Node[T]"] = None


class LinkedStack(Generic[T]):
    def __init__(self) -> None:
        self._head: Optional[_Node[T]] = None
        self._size = 0

    def push(self, value: T) -> None:
        self._head = _Node(value, self._head)
        self._size += 1

    def pop(self) -> T:
        node = self._head
        if node is None:
            raise IndexError("Stack is empty")
        self._head = node.next
        self._size -= 1
        return node.value

    def peek(self) -> T:
        if self._head is None:
            raise IndexError("Stack is empty")
        return self._head.value

    def is_empty(self) -> bool:
        return self._head is None

    def __len__(self) -> int:
        return self._size
```

If callers observe only through the defined methods, `LinkedStack` exhibits the same LIFO behavior as `ArrayStack`:

```python
s = LinkedStack[str]()
s.push("A")
s.push("B")
s.push("C")

print(s.peek())       # C
print(s.pop())        # C
print(s.pop())        # B
print(len(s))         # 1
print(s.pop())        # A
print(s.is_empty())   # True
```

### Changing Storage Does Not Change the ADT

Comparing at the basic cost-model level:

| Characteristic | `list`-backed Stack | Linked-list Stack |
| --- | --- | --- |
| `push` | `O(1)` amortized, occasionally resizes array | `O(1)` link updates, typically allocates one node |
| `pop` | `O(1)` at array end | `O(1)` at head node |
| `peek` | `O(1)` | `O(1)` |
| `len` | `O(1)` | `O(1)` if `_size` is maintained |
| Memory profile | Contiguous references in dynamic array, possible spare capacity | Extra node object and link reference per element |
| Memory locality | Usually better when scanning contiguous references | Nodes can be scattered across memory |

One cannot conclude `LinkedStack` is always faster simply because `push` has worst-case `O(1)` in the pointer-operation model. **Node allocation, garbage collection, caches, and extra memory** can shift real runtime. Both structures share the same Big O on public operations yet differ in constant factors and allocation behavior.

For `LinkedStack`, omitting `_size` can make `len` require traversing all nodes in `O(n)`. Thus even within a linked representation, **implementation choices** determine certain cost guarantees.

## 7. Swapping Implementations Without Changing Consuming Algorithms

A practical benefit of depending on an interface is writing algorithms **independent of representation**. For instance, the function below pops all elements from a Stack and returns them in top-to-bottom order:

```python
def drain_stack(stack: Stack[T]) -> list[T]:
    result: list[T] = []
    while not stack.is_empty():
        result.append(stack.pop())
    return result
```

The function uses `pop`, `is_empty`, and LIFO rules; it **does not touch** `_data` or `_head`.

```python
a = ArrayStack[int]()
b = LinkedStack[int]()

for item in (10, 20, 30):
    a.push(item)
    b.push(item)

print(drain_stack(a))  # [30, 20, 10]
print(drain_stack(b))  # [30, 20, 10]
```

Here `drain_stack` **consumes** the input Stack; afterward, the Stack is empty. This is a contractual side effect that should be documented. If callers need the original state preserved, the interface must support non-destructive reading, copying, or another algorithm; never assume `pop` is read-only.

### Substitutability

We can replace `ArrayStack` with `LinkedStack` when:

1. Both provide **the same interface the program requires**.
2. Both preserve **the same operation semantics**, including return values, state changes, and empty-case handling.
3. No non-functional difference violates **published requirements that callers rely on**, such as latency bounds or concurrency safety.

Having identical method names **is not enough**. A "Stack" whose `pop` returns the earliest inserted element actually behaves like a Queue in the sequence above; it is not a valid substitute for a LIFO Stack.

### Testing Against a Shared Contract

Instead of writing tests tied to internal structures, we can run **a single behavioral test suite** against every implementation:

```python
def check_stack_contract(make_stack) -> None:
    s = make_stack()
    assert s.is_empty()
    assert len(s) == 0

    s.push(10)
    s.push(20)
    assert len(s) == 2
    assert s.peek() == 20
    assert len(s) == 2  # peek must not remove
    assert s.pop() == 20
    assert s.pop() == 10
    assert s.is_empty()

    try:
        s.pop()
    except IndexError:
        pass
    else:
        raise AssertionError("pop on empty Stack must raise IndexError")


check_stack_contract(ArrayStack)
check_stack_contract(LinkedStack)
```

This test verifies several key rules, yet does not prove correctness across all arbitrary operation sequences. Using property-based testing, one can generate many valid `push`, `pop`, `peek` sequences and compare observed outputs against a **reference model** of a Stack.

**Note:** A test that both implementations pass under a flawed test specification still does not guarantee the ADT is right. Separate **behavioral specification** from **implementation code** and verify the test suite actually captures required domain laws.

## 8. Representation Invariants and Abstraction Functions

To rigorously explain why two implementations represent the same ADT, distinguish two state layers:

- **Concrete state:** actual data inside the object, such as a `list` or linked nodes.
- **Abstract state:** bottom-to-top sequence of values visible to Stack users.

An **abstraction function** maps valid concrete states to abstract states:

\[
\alpha:\mathrm{ConcreteState}\longrightarrow\mathrm{AbstractState}.
\]

### For `ArrayStack`

If `_data=[A,B,C]` and the end of the list is the top, define:

\[
\alpha_{\mathrm{array}}([A,B,C])=\langle A,B,C\rangle.
\]

### For `LinkedStack`

If the node chain from `_head` runs `C\to B\to A\to None`, `C` is the top and `A` is the bottom. Define:

\[
\alpha_{\mathrm{linked}}(C\to B\to A)=\langle A,B,C\rangle.
\]

Across two distinct concrete states, `\alpha` yields **the exact same abstract state**.

### Representation Invariant

Not every memory configuration is a valid state. For example, `LinkedStack` must maintain:

1. The node chain starting from `_head` **has no cycles**.
2. Every node in the chain belongs to this Stack.
3. `_size` equals the exact number of nodes reachable from `_head`.
4. `_head is None` if and only if `_size == 0`.

These properties form the **representation invariant**. When `push` adds a node or `pop` removes one, the implementation must keep them true. If `_size` equals 3 while only 2 nodes exist, `len(s)` no longer matches the abstract model.

### Relationship Diagram

```mermaid
flowchart TB
    A["Stack ADT Contract: sequence from bottom to top"] 
    B["ArrayStack: _data = [A, B, C]"]
    C["LinkedStack: head -> C -> B -> A"]
    B -- "Abstraction function alpha_array" --> A
    C -- "Abstraction function alpha_linked" --> A
    D["Operations push / pop / peek"] --> B
    D --> C
```

A proof of implementation correctness can rest on **simulation**: if a concrete state represents abstract state `s`, executing an operation on the implementation must yield a new concrete state representing the exact abstract state defined by the abstract operation, while returning the expected value.

For instance, `pop` on `LinkedStack` must return the head node's `value`, advance `_head` to `next`, and decrement `_size`. If `\alpha` initially gave `\langle A,B,C\rangle`, after `pop` it must give `\langle A,B\rangle` and return `C`.

This is the direct link among **ADTs**, **pre/postcondition specifications**, **invariants**, and **program correctness**.

## 9. Queue: Same Insert/Remove Idea, Different Semantics

A **Queue** follows **FIFO — First In, First Out**: the element inserted first is removed first. A Queue interface may include:

- `enqueue(x)`: add `x` to the back of the queue.
- `dequeue()`: remove and return the front element.
- `front()`: inspect the front element without removing it.
- `is_empty()` and `len()`.

With abstract state `\langle A,B,C\rangle`, where `A` is the front:

\[
\operatorname{enqueue}(\langle A,B,C\rangle,D)
=\langle A,B,C,D\rangle,
\]

\[
\operatorname{dequeue}(\langle A,B,C\rangle)
=(A,\langle B,C\rangle).
\]

Observed sequence:

```text
enqueue("A")
enqueue("B")
enqueue("C")
dequeue()    -> "A"
dequeue()    -> "B"
dequeue()    -> "C"
```

### Choosing a Data Structure for Queue

| Implementation | `enqueue` | `dequeue` | Notes |
| --- | --- | --- | --- |
| Dynamic array, append back, pop front directly | `O(1)` amortized | `O(n)` if shifting elements | Easy to write, unsuitable for large queues with frequent dequeues |
| Circular buffer on array | `O(1)` | `O(1)` | Must manage `head`, `tail`, empty/full, and capacity policy |
| Linked list with head/tail | `O(1)` | `O(1)` | Must maintain links and empty state properly |
| `collections.deque` in Python | Typically `O(1)` at both ends | Typically `O(1)` at both ends | Suitable for many typical in-memory queues |

Python example:

```python
from collections import deque

queue = deque()
queue.append("A")
queue.append("B")
queue.append("C")

print(queue.popleft())  # A
print(queue.popleft())  # B
print(queue.popleft())  # C
```

**FIFO correctness** and **`O(1)` operation cost** are two distinct aspects. A Queue implementation removing from the front of an array by shifting `n-1` elements can still be **correct in output**, yet unsuitable if performance contracts require fast dequeues when `n` is large.

### When Is FIFO Order Not Enough?

A task-processing queue may add requirements for:

- maximum capacity and full-queue handling;
- multiple concurrent producers/consumers;
- guaranteeing each task runs once vs. redelivery;
- persisting data across process crashes;
- fairness, priorities, or processing deadlines.

These requirements **do not follow automatically from the basic FIFO Queue ADT**. They belong to **the extended system contract** and may require implementation techniques across multiple layers.

## 10. Set and Map: Two Common ADTs in Data Modeling

Not every ADT describes an ordered sequence. **Set** and **Map** clearly highlight the difference between **data semantics** and **storage mechanics**.

### Set: Collection of Distinct Elements

The Set ADT models a collection of values **without duplicates under a defined equality relation**. Operations may include:

| Operation | Abstract Meaning |
| --- | --- |
| `add(x)` | Ensure `x` belongs to the set |
| `remove(x)` | Remove `x` from the set per rule if absent |
| `contains(x)` | Report whether `x` is in the set |
| `size()` | Return count of distinct elements |
| `union(A,B)` | Set of elements in `A` or `B` |
| `intersection(A,B)` | Set of elements in both `A` and `B` |

Two characteristic laws:

\[
\operatorname{add}(\operatorname{add}(S,x),x)
=\operatorname{add}(S,x)
\]

viewed in terms of **set state**, and:

\[
x\in\operatorname{add}(S,x).
\]

The property that re-adding does not create a second element is a **semantic contract**. Implementations using sorted arrays or hash tables must both preserve that rule.

```python
permissions = set()
permissions.add("read")
permissions.add("read")
permissions.add("write")

print(len(permissions))    # 2
print("read" in permissions)  # True
```

Never assume **iteration order** is part of the mathematical Set contract. An implementation might store elements in ascending order, by hash slots, or by other rules. If the app needs stable iteration order, select or publish an **order-guaranteeing ADT/interface**.

### Map: Key-to-Value Mapping

The Map ADT, also called Dictionary or Associative Array depending on language and convention, models a finite mapping:

\[
M:K\rightharpoonup V,
\]

meaning each present key maps to **one** value in domain `V`.

Common operations:

- `put(k,v)`: insert or update value at key `k`.
- `get(k)`: look up value by key, or apply missing-key rule.
- `contains_key(k)`: check key presence.
- `remove(k)`: delete mapping at key, with specific error or return-value contract.
- `size()`: number of present keys.

Characteristic law:

\[
\operatorname{get}(\operatorname{put}(M,k,v),k)=v,
\]

in pure abstract-state notation. If `put` on an existing key means **overwrite**, key count does not increase.

```python
scores = {}
scores["U1"] = 70
scores["U2"] = 85
scores["U1"] = 90

print(len(scores))    # 2, not 3
print(scores["U1"])   # 90
```

### Hash Map and Tree Map Are Implementations with Different Characteristics

A Map can be implemented via:

| Representation | Lookup by Key | Ordered Key Traversal | Notes |
| --- | --- | --- | --- |
| Hash table | `O(1)` average/expected under suitable distribution assumptions | Does not inherently guarantee key order | Needs hash compatible with equality, collision handling, load factor |
| Balanced binary search tree | `O(\log n)` worst case under comparison model | Convenient for ascending-key traversal | Needs ordering relation and balancing operations |
| List of key–value pairs | `O(n)` linear scan | Depends on storage | Simple, reasonable when `n` is very small |

No single implementation is always superior. If a problem needs **range queries** or **sorted traversal**, balanced trees usually provide better-suited operations than basic hash tables. If the goal is primarily exact key lookup, hash tables are typically very effective under appropriate conditions.

**Key warning:** if using hashing, equal keys must have compatible hash codes; mutating a key's content in a way that changes its hash after insertion can break lookups. If using trees, the comparator must enforce a consistent ordering. These belong to **the key and comparison contract**.

## 11. Priority Queue: Also Called "Queue", Different Removal Rule

A **Priority Queue** does not necessarily return the earliest inserted element. In a **min-priority queue**, `extract_min` removes an element with **minimum priority** under a defined ordering relation.

Suppose tasks have `(priority, task)` pairs:

```text
insert(5, "Write report")
insert(1, "Handle alert")
insert(3, "Clear cache")

extract_min() -> (1, "Handle alert")
extract_min() -> (3, "Clear cache")
extract_min() -> (5, "Write report")
```

Operations may include:

| Operation | Contract |
| --- | --- |
| `insert(priority, item)` | Add new item with priority |
| `peek_min()` | Inspect minimum item without removing |
| `extract_min()` | Return and remove an item with minimum priority |
| `is_empty()` | Check if empty |

**When multiple items share the same priority**, a basic Priority Queue may **not guarantee removal order among them**. If FIFO within equal priorities is required, add **stability** to the contract.

### Two Different Implementations

1. **Unsorted array:** `O(1)` amortized insertion, yet extracting minimum may scan `O(n)`.
2. **Binary heap:** maintains a nearly complete binary tree with a parent–child order invariant, giving `O(\log n)` insert and extract-min, and `O(1)` peek-min.

A heap is an **implementation data structure**, whereas Priority Queue is an **ADT**. A heap can also build heapsort or other operations; a data structure name does not uniquely dictate an interface.

### Example Stable Min-Priority Queue Using Python's Heap

```python
import heapq


class StableMinPriorityQueue:
    def __init__(self):
        self._heap = []
        self._next_sequence = 0

    def insert(self, priority: int, item):
        sequence = self._next_sequence
        self._next_sequence += 1
        heapq.heappush(self._heap, (priority, sequence, item))

    def extract_min(self):
        if not self._heap:
            raise IndexError("Priority Queue is empty")
        priority, _, item = heapq.heappop(self._heap)
        return priority, item

    def is_empty(self):
        return not self._heap


q = StableMinPriorityQueue()
q.insert(2, "A")
q.insert(1, "B")
q.insert(2, "C")

print(q.extract_min())  # (1, 'B')
print(q.extract_min())  # (2, 'A')
print(q.extract_min())  # (2, 'C')
```

Because each item gets a **distinct, increasing** `sequence`, items with equal priority compare by insertion order. Within this program's scope, `priority` must be consistently comparable integers; the example does not yet support updating an existing item's priority, canceling by key, or multi-threaded concurrency.

In real scheduling systems, priority can also introduce **starvation**: low-priority tasks may wait indefinitely if high-priority tasks arrive continuously. That is a scheduling policy issue, not automatically solved just by using a heap.

## 12. Functional Contracts vs. Non-Functional Contracts

A **functional contract** answers "what result does an operation produce and how does it change state?". A **non-functional contract** states guarantees an application may need beyond pure data rules:

- Time complexity `O(1)`, `O(\log n)`, or `O(n)`; is it amortized or expected?
- Auxiliary memory; is there a capacity bound?
- Thread-safety, process-safety, or distributed safety?
- Durability after application shutdown or power loss?
- Preserving traversal, insertion, or key order?
- Supporting blocking waits, timeouts, or cancellation?

### Why Does This Distinction Matter?

Suppose a program requires:

> "I need a FIFO Queue where adding and removing each element takes less than a threshold in every case."

An implementation using `list.pop(0)` may be FIFO-correct yet fail **performance guarantees** when the queue grows long. A circular buffer implementation may satisfy operation cost yet have **fixed capacity** and raise errors when full; if business needs require unbounded growth up to available resources, it cannot simply drop in without changing the contract.

Conversely, if an application handles tiny queues of a few items with no strict performance constraints, a simple implementation may fit better than a complex one.

### Requirements vs. Model Comparison Table

| Observable Requirement | Part of Basic ADT? | Usually Needs Extra Specification? |
| --- | --- | --- |
| Stack returns most recently added element | Yes, LIFO definition | No |
| Queue returns earliest added element | Yes, FIFO definition | No |
| Set has no duplicate elements | Yes | Must specify equality relation |
| Priority Queue extracts minimum priority | Yes for min-priority queue | Must specify tie-breaking among equal priorities |
| `pop` runs under 1 ms in all cases | No | Yes, performance/environment contract |
| Data survives process crash | No | Yes, durability contract |
| 20 threads safely call `push` and `pop` simultaneously | No | Yes, concurrency contract |
| Map traverses in key order | Not for general Map | Yes, e.g., Ordered Map |

In software systems, **correct semantics** is necessary, yet insufficient by itself to meet every speed, durability, and coordination requirement.

## 13. Encapsulation, Mutable Data, and Ownership

**Encapsulation** keeps concrete state behind an interface and restricts how the rest of the program alters it. Yet hiding field names alone is not enough: values passed in or returned out can themselves be **mutable objects**.

### Aliasing: Two Names Referencing One Object

Consider Python:

```python
record = {"status": "new"}
stack = ArrayStack[dict]()
stack.push(record)

record["status"] = "done"
print(stack.peek()["status"])  # done
```

`push` stores a **reference** to `record`, so mutating the object through `record` also changes the value observed via the Stack. This **does not violate LIFO**: the top element is still the exact same object. However, if the contract expects **preserving an immutable snapshot at insertion time**, the implementation must copy, require immutable values, or apply appropriate ownership rules.

### Selectable Policies

| Policy | Meaning | Trade-Off |
| --- | --- | --- |
| Retain reference | Multiple places view one object | Fast with minimal copying, yet external mutations are visible |
| Shallow copy | Copy outer container layer | Nested objects inside may still be shared |
| Deep copy | Copy entire object graph as supported | Can cost time/memory; tricky for resources, cycles, special objects |
| Accept immutable values only | Restrict changes after insertion | Fits many problems, yet requires immutability rules |
| Ownership transfer | Sender must not mutate data after handoff | Needs type-system support or program discipline |

**The ADT does not automatically decide** among these options. Document the choice in the contract whenever differences could affect the application.

### Returning Internal Structures Can Break Invariants

Suppose `ArrayStack` adds a method:

```python
def data(self):
    return self._data
```

Callers could invoke `stack.data().clear()` or insert/delete directly, bypassing intended constraints. In ADTs like Priority Queue, directly mutating the heap array can **break the heap-order invariant** and cause `extract_min` to return wrong results.

If iteration without internal mutation is needed, return a copy, a read-only view, or an iterator with clear semantics. Each choice can add cost and must state **traversal order, consistency under concurrent edits, and complexity**.

### Equality Rules Are Also Part of the Model

In a Set or Map, "two keys are equal" must be defined by a stable relation. For hash tables, `a == b` requires compatible hashes so equal values do not land in buckets where they cannot find each other. For search trees, the ordering comparator must match key semantics.

An object whose identifying fields **mutate after insertion into a Set/Map** easily causes bugs. In Python, many mutable types like `list` are unhashable; this prevents one class of bugs, yet developers must still understand the key requirements of the structures they use.

## 14. Designing Interfaces That Can Evolve Over Time

A useful interface is **expressive enough for requirements** without forcing callers to know implementation details.

### Expose Only Meaningful Operations

For a Stack, prefer:

```text
push(value)
pop()
peek()
is_empty()
len()
```

rather than exposing:

```text
get_internal_array()
set_head_pointer(...)
resize_raw_storage(...)
```

The second group ties operations tightly to representation. If applications rely on them, switching from an array to a linked list becomes harder or impossible without changing calling code.

### Should `clear`, `copy`, `iterate` Be Added?

Possibly, if the application genuinely needs them and can define them clearly:

- `clear` removes all elements; does it release resources immediately?
- Is `copy` shallow or deep? How is abstract state copied?
- Does `iterate` walk top-to-bottom or bottom-to-top? May the Stack be mutated during iteration?
- If `push_all` fails partway through, are already-added elements kept or rolled back?

Adding methods **expands the contract surface**. Every new implementation must support the required methods with exact matching semantics, and tests and documentation must cover the additional paths.

### Compatibility When Changing APIs

Changing `pop() -> T` to `pop() -> Optional[T]` can break callers, especially if `None` itself can be a valid element. Likewise, changing empty-Stack `pop` behavior from raising an exception to returning `None` is a **semantic change**, not merely a return-type change.

One extension approach introduces a **new method** whose name signals the difference, such as `try_pop()`, or a result type clearly separating "absent value" from "valid value equal to `None`". Design according to the language and needs rather than relying on a sentinel that might collide with real data.

### Interface Segregation: Depend on Less

If an algorithm only needs `push` and `pop`, do not force it to depend on an interface burdened with `sort`, `serialize`, `transaction`, and unrelated methods. Focused interfaces make alternative implementations and test doubles easy to build.

**Keeping an interface small does not mean omitting specification.** Even a two-method interface must specify their effects precisely.

## 15. Concurrency, Failures, and Distributed Environments: Boundaries of ADTs

A simple ADT is typically described over **sequential** operation sequences. In real systems, however, two threads may invoke operations simultaneously, or a remote call may succeed on the server while its response is lost.

### Stack in Multi-Threaded Environments

Suppose two threads simultaneously call `push(A)` and `push(B)` on the same Stack. The sequential LIFO contract **does not define** an ordering between two overlapping operations.

A multi-threaded Stack interface may require **linearizability**: observed results must be equivalent to some valid sequential ordering respecting real-time order of non-overlapping operations. When two `push` calls overlap, the linearized order can be A then B or B then A, provided it stays consistent with all other operations and the contract.

To achieve that guarantee, implementations can use:

- locks protecting operations;
- atomic operations and proven lock-free algorithms;
- queue systems with synchronization protocols.

**Never assume** `ArrayStack` or `LinkedStack` above is thread-safe merely because each method looks short or because an interpreter has an internal lock. Safety depends on composite operations, runtime versions, and specific concurrency contracts.

### Network Queues vs. In-Memory Queues

An in-RAM Queue can promise:

> "After `enqueue(A)` succeeds on a Queue holding one item, a subsequent `dequeue()` returns A."

A networked queue service must also decide:

- How far must data be persisted to count as success?
- If the network drops a response, may the sender retry?
- Can messages be delivered **at least once** and duplicated?
- If a consumer crashes before acknowledging, is the message redelivered?
- Does FIFO apply globally, per key, per partition, or within one consumer process?
- Are there timeouts, capacity limits, and backpressure mechanisms?

These are **additional distributed-system contracts**. Calling both "Queue" does not mean they carry all the same guarantees.

### Immutable Structures and Transactions

A multi-threaded application may choose **persistent/immutable data structures**, where update operations create a new logical version instead of mutating old versions in place. This can make sharing easier to reason about, though structural sharing may be needed to avoid full copies, and coordinating updates to the shared reference is still required.

For databases, a single key–value Map update is not equivalent to a full transaction. When a business operation requires **multiple keys to update atomically or all fail together**, corresponding transaction interfaces and mechanisms must be added.

## 16. Applications of ADTs in Operating Systems, Networks, and Databases

Several real-world needs can begin from the question: **Which operations and rules do I need before choosing a storage technology?**

| Scenario | Suitable ADT or Abstract Model | Reason | What Must Be Added Beyond the ADT |
| --- | --- | --- | --- |
| Undo history in an editor | Stack | Undo typically retrieves the most recently saved action | History size limit, grouped actions, side effects on undo |
| Process jobs in arrival order | Queue | FIFO expresses first-in, first-out | Concurrency, retries, load limits, durability |
| Pick job with earliest deadline | Min-Priority Queue | Extracts item with smallest priority key | Tie-breaking, new deadlines, starvation |
| Look up user info by ID | Map | One key looks up corresponding value | Stale data, permissions, consistency, missing-key handling |
| Store granted permissions without duplicates | Set | Each permission appears at most once | Equality rules, display order if needed |
| Track visited vertices in graph traversal | Set | Check visited vertices without duplicate counting | Vertex representation, hashing, memory |
| Priority scheduling in an OS | Priority Queue | Picks task with appropriate priority level | Preemption, permissions, fairness, contention |
| Cache query results by key | Map or key–value cache | Lookup by identifier | TTL, cache invalidation, source synchronization |

### Example: Picking the Wrong ADT Breaks the Algorithm

In **Breadth-First Search (BFS)** on unweighted graphs, a Queue extracts discovered vertices **in order of distance layers**; that is a key reason BFS finds fewest-edge paths under standard assumptions.

Replacing the Queue with a Stack while keeping the processing steps turns the traversal closer to **Depth-First Search (DFS)**. Both still traverse the graph, yet visitation order and fewest-edge guarantees **differ**. This is not merely swapping implementations; it is **changing the ADT and algorithmic behavior**.

Conversely, replacing a linked-list Queue with a circular buffer while preserving FIFO and compatible error rules is **changing the implementation without changing the BFS algorithm**. That distinction is one of the greatest values of ADT thinking.

### Example: Local Map vs. Key–Value Database

An in-RAM `dict` and a key–value service can both provide `get(k)` and `put(k,v)`. Yet a remote service may require:

- timeout and connection-error handling;
- read-after-write consistency definitions;
- key–value serialization formats;
- access permissions, record versions, or transactions;
- payload size and bandwidth limits.

Therefore, **identical operation shapes do not mean identical end-to-end semantics**. When replacing an in-RAM Map with a database, evaluate failure, timing, and consistency contracts, not merely library names.

## 17. Process for Designing an ADT from Problem Requirements

Suppose we are building software to manage document print jobs. Users can submit a job, view the next job, take a job for printing, and check whether any jobs remain.

Instead of jumping straight to `list` or a hash table, follow these steps:

### Step 1 — Identify Relationships Among Elements

If the requirement is **print in exact submission order**, FIFO fits. If urgent jobs jump ahead, the model shifts to Priority Queue, raising the follow-up question of how to handle two jobs with equal priority.

**The decision here concerns data meaning, not RAM layout.**

### Step 2 — List Actually Needed Operations

For a Queue:

```text
enqueue(job) -> None
dequeue() -> Job
front() -> Job
is_empty() -> bool
size() -> int
```

If the system needs **canceling an arbitrary job by ID**, a basic FIFO Queue may not support fast cancellation. An extra operation and suitable implementation—or combining Queue with an ID Map—may be needed.

### Step 3 — Write Preconditions and Observable Outcomes

Examples:

- `enqueue(job)` accepts only job objects with valid IDs.
- `dequeue()` retrieves the earliest added job among those not yet removed/canceled, or raises `EmptyQueueError` when empty.
- `front()` must not remove the job.
- `size()` must equal the number of waiting jobs.

If there is a 1,000-job cap, state explicitly whether reaching capacity blocks, raises an error, or drops a job. Never let an implementation invent policies silently.

### Step 4 — Choose Invariants

For an abstract Queue, we can maintain:

\[
\operatorname{size}(Q)\ge0,
\]

and if `Q` is non-empty then `front(Q)` is the element returned by `dequeue(Q)`. For a circular buffer of capacity `C`, representation invariants also include:

\[
C>0,\quad 0\le head<C,\quad0\le size\le C.
\]

### Step 5 — Choose an Implementation Based on Workload

Suppose the program runs in a single process holding at most a few thousand jobs. A `deque` can be simple and efficient enough.

If the system requires:

- persistent history across machine restarts;
- multiple server consumers;
- acknowledgments, redelivery, deduplication;
- backlog limits and backpressure;

then an in-RAM Queue cannot satisfy all requirements. Persistent storage or a message-queue service with explicit distributed contracts may be needed.

### Step 6 — Write Interface-Based Tests

Test:

1. A new Queue is empty.
2. Enqueueing A then B gives `front` equal to A.
3. `front` does not decrease element count.
4. `dequeue` returns A then B.
5. After draining, the Queue is empty.
6. Dequeueing when empty follows the error policy.
7. If bounded capacity exists, test boundaries `C-1`, `C`, and `C+1`.

Only afterward measure performance with representative sizes and access rates. **Contract tests can be reused** when switching from `deque` to a circular buffer or another implementation.

### Step 7 — Document What Is Not Guaranteed

For example: "This Queue structure is not thread-safe and does not persist jobs after the process exits." Statements like this stop callers from extrapolating guarantees the system was never designed to provide.

## 18. Common Misconceptions

### 18.1. "An ADT Is Just a Data Structure"

No. Stack is an **abstract type**; dynamic arrays and linked lists are **two representations** that can implement a Stack. A concrete structure like an array can also serve many different ADTs.

### 18.2. "Two Classes with the Same Method Names Are Interchangeable"

No. A class with `push` and `pop` that returns the oldest element lacks LIFO Stack semantics. Check **behavioral contracts** beyond function signatures.

### 18.3. "Leading Underscores in Python Provide Absolute Data Protection"

No. `_head` and `_data` signal internal convention; Python still allows access. Encapsulation requires **API design, usage discipline, and invariant tests**.

### 18.4. "ADTs Are Abstract, So Error Rules Are Unnecessary"

No. `pop` when empty, `get` with a missing key, `dequeue` with no data, or inserting when full are **user-observable situations**. They need clear contracts.

### 18.5. "Hash Table and Map Are the Same Thing"

No. Map is the key–value mapping ADT; a hash table is one implementation. A Map can also use balanced trees or other structures, with different traversal and query properties.

### 18.6. "Same Big O Means Identical Performance"

No. Dynamic arrays and linked lists can both have `O(1)` top `pop`, yet differ in allocation cost, locality, caching, and memory. Big O does not capture constants and I/O time.

### 18.7. "Set Always Returns Elements in Insertion Order"

That cannot be inferred from the Set definition. Iteration order must be specified separately or require choosing an appropriate ordered structure.

### 18.8. "Priority Queue Extracts the Earliest Arrival"

No. It prioritizes key values; FIFO appears only if the implementation adds a secondary tie-breaking rule for **equal priorities** or a specific contract demands it.

### 18.9. "An Interface Guarantees Concurrency Safety"

No. Signatures `push(x)` and `pop()` do not prove linearizability, absence of lost updates, or race-freedom. Concurrency specifications and implementations are needed.

### 18.10. "An In-RAM Queue Equals a Message Queue Service"

No. A service may need durability, redelivery, acknowledgments, disconnect handling, retries, and multi-process synchronization—guarantees far beyond a basic FIFO Queue.

### 18.11. "If Simple Tests Pass After Swapping Representations, It Must Be Correct"

No. Simple tests may miss empty cases, duplicate keys, missing data errors, or long operation sequences. Use **law-based and boundary tests**, paired with invariant reasoning when appropriate.

### 18.12. "Copying Data Upon Insertion Into an ADT Is Always Best"

No. Copying adds cost and can alter object-identity semantics. Some cases require retaining references or transferring ownership. What matters is **specifying how mutable objects are handled**.

## 19. Practice Exercises

Answer each exercise using three questions: **What does the ADT commit to? Which implementations exist? What result or error is observed?**

**Exercise 1 — Basic Stack.** An initially empty Stack executes `push(A), push(B), push(C), pop(), push(D), peek(), pop()`. State the return values of the three read/remove operations and the final Stack state in bottom-to-top order.

**Exercise 2 — Basic Queue.** An empty Queue executes `enqueue(A), enqueue(B), dequeue(), enqueue(C), front(), dequeue()`. Compute the return values and final queue.

**Exercise 3 — Choosing an ADT.** Needed: (a) undo the most recent edit, (b) handle requests in arrival order, (c) check whether a code has been seen before, (d) look up a name by `user_id`, (e) extract the task with earliest deadline. Pick Stack, Queue, Set, Map, or Priority Queue for each need.

**Exercise 4 — Swapping Implementations.** A function calls `s._data[-1]` to inspect the Stack top. Why will that function not work unchanged with `LinkedStack`? What operation should replace it?

**Exercise 5 — Cost.** A Queue is implemented using `list.append(x)` to enqueue at the back and `list.pop(0)` to dequeue from the front. With `n` elements, which operation can cost `O(n)` and why? Propose an implementation with `O(1)` for both operations under standard models.

**Exercise 6 — Stack Law.** An implementation has `push(x)` appending to the end of an array, yet `pop()` removes the first element. Give the shortest sequence of operations demonstrating it violates LIFO, involving at least two distinct values.

**Exercise 7 — Set.** An empty set receives `add(4), add(4), add(9), add(4)`. How many elements remain? Can you conclude iteration order is `[4,9]`?

**Exercise 8 — Map.** An empty Map receives `put("A",10)`, `put("B",20)`, `put("A",30)`. Find `size()` and `get("A")`. If `get("C")` is called, what must be specified?

**Exercise 9 — Priority Queue.** A min-priority queue receives `(2,A)`, `(1,B)`, `(2,C)`. What does the first `extract_min` return? If the contract **does not** specify tie-breaking order for equal priorities, can we guarantee the next extraction always returns A before C?

**Exercise 10 — Representation Invariant.** A `LinkedStack` has node chain `C→B→A→None` yet `_size=4`. What is wrong? When `pop()` is called, which fields must be updated?

**Exercise 11 — Aliasing.** Insert a dictionary `{"count": 1}` into a Stack, then mutate the original variable to `{"count": 2}` via `record["count"] = 2`. If the Stack stores references, what does `peek()` observe? If preserving the initial state is required, what policy should be published?

**Exercise 12 — BFS and DFS.** In unweighted graphs, why is changing the pending structure from Queue to Stack not merely swapping implementations of the same ADT?

**Exercise 13 — Contract Design.** For a Stack with maximum capacity 3, propose preconditions/behavior for `push` when full. Can you drop in an unbounded implementation unaltered and claim nothing changed?

**Exercise 14 — Substitutability Testing.** Propose at least five categories of shared tests applicable to both `ArrayStack` and `LinkedStack` without inspecting internal structures.

**Exercise 15 — Remote Interface.** A Map service offers `put(k,v)` and `get(k)` over the network. State three concerns beyond key lookup that the designer must specify.

### Answers and Explanations

**Exercise 1.** First `pop()` returns `C`; `peek()` returns `D` without removing; next `pop()` returns `D`. Final Stack holds `\langle A,B\rangle` bottom-to-top.

**Exercise 2.** First `dequeue()` returns `A`; `front()` returns `B`; next `dequeue()` returns `B`. Final Queue holds `\langle C\rangle`.

**Exercise 3.** (a) Stack, (b) Queue, (c) Set, (d) Map, (e) Min-Priority Queue. Additional conditions such as ordering, durability, or concurrency require extending the contract.

**Exercise 4.** `_data` is an internal detail of `ArrayStack`, whereas `LinkedStack` holds `_head`. Use `s.peek()` to read the top via the Stack interface.

**Exercise 5.** `list.pop(0)` typically costs `O(n)` because elements after index 0 must shift. Use a circular buffer on an array, a linked list tracking head/tail, or `collections.deque` for `O(1)` insertions/removals at both ends under standard models.

**Exercise 6.** `push(A), push(B), pop()` must return **B** under LIFO, yet the buggy implementation returns **A**. Two elements suffice for a counterexample.

**Exercise 7.** The final Set has two distinct elements, 4 and 9; `size=2`. The Set definition does not promise iteration order `[4,9]`.

**Exercise 8.** `size=2` because key A is updated rather than duplicated. `get("A")=30`. For missing key C, the contract must specify whether to raise an error, return an optional/sentinel, or return a missing-key indicator.

**Exercise 9.** The first `extract_min` returns `(1,B)`. Afterward A and C share priority 2; without a stability guarantee, you cannot conclude A always comes out before C.

**Exercise 10.** The invariant `_size == node count` is violated: there are actually 3 nodes. A proper `pop` must read the head node's value, advance `_head` to `node.next`, decrement `_size`, and keep the chain acyclic.

**Exercise 11.** If the Stack keeps a reference to the original object, `peek()["count"]` is **2**. To preserve data as of insertion time, the contract may require appropriate copying or accept only immutable data.

**Exercise 12.** Queue uses FIFO, Stack uses LIFO; these are **two different removal rules**. Switching from BFS to DFS-like traversal alters visitation order and can alter fewest-edge path guarantees.

**Exercise 13.** One can specify `push` when `len==3` raises an error without altering state, or another explicit policy. An unbounded implementation accepting a fourth element **violates the capacity-3 contract**, even while LIFO holds.

**Exercise 14.** Verify new Stack is empty; `push` increments length; `peek` does not remove; two `push`es then `pop`s return LIFO; `pop` decrements length; `pop`/`peek` when empty raise expected errors; long sequences with duplicate values still maintain LIFO.

**Exercise 15.** Must specify at least: timeouts and network errors; read-after-write and consistency levels; retries/idempotency; access permissions; durability; key/value serialization; size limits. Any three well-grounded factors among these are part of the system contract, not automatically implied by an in-memory Map.

## 20. Checklist: Choosing the Right ADT and Keeping Abstraction Boundaries

When designing or using a data structure, verify:

1. **What does the data mean?** Ordered sequence, deduplicated set, key–value map, or priority queue?
2. **Which access rule must hold?** LIFO, FIFO, priority minimum, or key lookup?
3. **Which operations does the interface need?** Do callers truly need to know `head`, `tail`, pointers, or internal arrays?
4. **What pre/postconditions does each operation have?** Are return values, state changes, and error behavior clear?
5. **How are empty, full, missing-key, and duplicate-key cases handled?** Can sentinel values collide with valid data?
6. **Are there behavioral laws to test?** E.g., `peek(push(s,x))=x` or `get(put(M,k,v),k)=v`.
7. **How does concrete representation map to abstract state?** Which internal invariants must hold?
8. **Which implementation fits cost needs?** Have worst-case, average/expected, and amortized bounds been distinguished?
9. **Can data be mutated externally?** Are reference-retention, copying, or ownership policies clear?
10. **Have traversal order and comparison semantics been defined?** Especially for Set, Map, and equal priority levels.
11. **Does the application depend on internal fields?** If an array switches to a linked list, will callers break?
12. **Are concurrency or durability needed?** Basic ADTs do not automatically supply those guarantees.
13. **Can the same contract test suite run across multiple implementations?** Do tests verify behavior without touching internals?
14. **Do new requirements alter semantics?** Swapping Stack for Queue or changing errors into `None` is not always a compatible change.
15. **Has the solution been evaluated on realistic data?** Memory, locality, I/O, network failures, and latency can matter more than raw CPU operation counts.

### End-of-Lesson Quick Reference Table

| What Should Stay Stable | What Can Vary Behind the Interface Boundary |
| --- | --- |
| LIFO ordering of Stack | Dynamic array, linked list, or other storage |
| FIFO ordering of Queue | Circular buffer, linked list, `deque` |
| Set of distinct elements | Hash table, balanced tree |
| Key–value mapping of Map | Hash table, search tree, specialized structures |
| Priority selection rule of Priority Queue | Binary heap, array, tree, or other structures |
| Published pre/postconditions and error behavior | Internal algorithms, memory layout, optimizations |

**An Abstract Data Type** answers *what the data means and what operations must do*. **An interface** lets other parts of the program use that contract. **Data structures and implementations** decide *how it is carried out* on concrete memory, devices, or systems. Separating these three layers makes algorithms easier to verify, enables swapping implementations for performance needs, and prevents software from depending on details outside its responsibility. When a new implementation preserves **observable behavior along with committed guarantees**, ADT users can keep solving their problems without understanding or rewriting internal structures.
