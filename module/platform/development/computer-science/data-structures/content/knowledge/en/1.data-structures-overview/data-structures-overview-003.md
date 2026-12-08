# Distinguishing Data Types, Abstract Data Types, and Implementations

When studying data structures, we often hear the terms *data type*, *abstract data type* (**ADT**), and *implementation*. They are closely related, yet they answer **three different questions**:

- **Data type:** What values can data hold, and which operations are valid?
- **ADT:** Which operations is the user allowed to call, and how must those operations behave?
- **Implementation:** How are values stored in memory, and which algorithms carry out the operations?

Distinguishing these three levels helps us choose the right structure for a problem, change the underlying storage without breaking programs that use it, and accurately evaluate both time and memory costs.

## 1. Looking at the Same Object at Three Levels

Suppose we need to store an action history for *undo*. The most recently added action must be retrieved first.

| Level of view | Key question | Example in the undo feature |
|---|---|---|
| Data type | What value represents a single action? | `EditAction` can hold operation kind, position, and changed content. |
| ADT | What must the history allow? | **Stack**: `push(action)`, `pop()`, `peek()`, check empty; follows **LIFO** (*last in, first out*). |
| Implementation | With what do we store actions and perform `push/pop`? | Dynamic array, or linked list with the head as the stack top. |

Important point: **element type** and **collection access policy** are not the same thing. A stack can hold integers, strings, or `EditAction` objects; changing the element type does not change the LIFO rule.

```mermaid
flowchart TD
    A["Element type: EditAction"] --> B["ADT Stack: push / pop / peek, LIFO"]
    B --> C["Dynamic array implementation"]
    B --> D["Linked list implementation"]
    C --> E["Application: undo"]
    D --> E
```

## 2. Data Type: Set of Values and Valid Operations

A data type specifies the values a variable or expression can represent and the operations meaningful for those values. In programming languages, types also help check programs and define how operations are used.

Examples:

- `int`: integer values; typically supports addition, subtraction, comparison, etc.
- `bool`: `True` or `False`; supports logical operations.
- `str`: character strings; supports concatenation, indexing characters by position.
- A programmer-defined type like `EditAction`: groups attributes needed for an edit action.

```python
from dataclasses import dataclass

@dataclass
class EditAction:
    position: int
    old_text: str
    new_text: str

action = EditAction(position=4, old_text="a", new_text="b")
```

Here, `EditAction` describes the shape of *one element*. It does not say which element the action history should prioritize on undo. That rule belongs to the ADT of the history-storing structure.

**Terminology note:** In theory, an ADT can also be viewed as an abstractly specified data type. Thus, the two concepts are not completely disjoint sets. A useful distinction in design is: *data type* talks about provided values and operations, while *ADT* emphasizes a behavioral contract independent of internal representation.

## 3. ADT (Abstract Data Type): Behavioral Contract

An ADT describes a set of logical states, allowed operations, preconditions, and observable outcomes. An ADT **does not have to** say whether elements lie contiguously in RAM, whether pointers are used, or which algorithm is chosen.

For a **Stack**, we view the logical state as a sequence `S = [x₁, x₂, ..., xₖ]`, where `xₖ` is the top element:

| Operation | Meaning in the Stack contract |
|---|---|
| `push(x)` | Places `x` on top; new state is `[x₁, ..., xₖ, x]`. |
| `pop()` | Returns `xₖ` and removes it from the stack. |
| `peek()` | Returns `xₖ` without modifying the state. |
| `is_empty()` | Returns true when the stack contains no elements. |

On an empty stack, `pop()` and `peek()` have no element to return. **A specific library's contract** must specify how to handle this: for example, raising `IndexError`. Not every library chooses the same way to handle this case.

A key behavioral invariant of a Stack is **LIFO**: after `push(a)`, `push(b)`, the first `pop()` must return `b`. Users only need to rely on this rule and the promised operations.

Some common ADTs in the data structures module:

| ADT or data model | Characteristic to preserve | Typical operations |
|---|---|---|
| **Stack** | Last in, first out (LIFO) | `push`, `pop`, `peek` |
| **Queue** | First in, first out (FIFO) | `enqueue`, `dequeue`, `front` |
| **Set** | Each value appears at most once under a defined equality relation | `add`, `remove`, `contains` |
| **Map / Dictionary** | Maps keys to values; keys are unique | `put`, `get`, `remove` |
| **Priority Queue** | Element with appropriate priority is extracted first | `insert`, `find_min`, `extract_min` |

In a *min* Priority Queue, the element with the smallest priority key is chosen first. If keys are equal, ordering among them needs separate specification if the application requires stability.

### How Does an ADT Differ from an Interface?

An `interface` or `Protocol` in source code typically describes **method names and parameter / return types**. That expresses part of an ADT's contract, but the signature `pop() -> T` alone **does not guarantee** the implementation obeys LIFO. To confirm a true ADT, we also need semantic rules, error conditions, and behavioral tests.

## 4. Implementation: Representation and Algorithms

An implementation chooses a specific memory representation and writes algorithms to satisfy the ADT contract. Two implementations of the same ADT can produce **identical observable results** while using different amounts of memory and having different complexities.

Examples for Stack:

- **Dynamic array:** the element at the end of the array is the top; `push` appends to the end, `pop` removes from the end. The array may need to reallocate when full.
- **Singly linked list:** the first element of the list is the top; `push` creates a new node at the head, `pop` removes the head node. Each node needs an extra reference to the next node.

Implementations must maintain their own **representation invariants**. For a dynamic array, the top is always at the last position of the valid-elements region. For a linked list, `head` always points to the top (or `None` when empty); the chain of nodes starting from `head` represents the order from top to bottom.

### Python Example: One Contract, Two Implementations

This code runs on Python 3.10+. `Stack` is a type interface; the two classes below implement the same LIFO rule and both raise `IndexError` when taking an element from an empty stack.

```python
from __future__ import annotations

from typing import Generic, Protocol, TypeVar

T = TypeVar("T")


class Stack(Protocol[T]):
    def push(self, value: T) -> None: ...
    def pop(self) -> T: ...
    def peek(self) -> T: ...
    def is_empty(self) -> bool: ...


class ArrayStack(Generic[T]):
    def __init__(self) -> None:
        self._data: list[T] = []

    def push(self, value: T) -> None:
        self._data.append(value)

    def pop(self) -> T:
        if self.is_empty():
            raise IndexError("pop from empty stack")
        return self._data.pop()

    def peek(self) -> T:
        if self.is_empty():
            raise IndexError("peek from empty stack")
        return self._data[-1]

    def is_empty(self) -> bool:
        return len(self._data) == 0


class _Node(Generic[T]):
    def __init__(self, value: T, next_node: _Node[T] | None = None):
        self.value = value
        self.next = next_node


class LinkedStack(Generic[T]):
    def __init__(self) -> None:
        self._head: _Node[T] | None = None

    def push(self, value: T) -> None:
        self._head = _Node(value, self._head)

    def pop(self) -> T:
        head = self._head
        if head is None:
            raise IndexError("pop from empty stack")
        self._head = head.next
        return head.value

    def peek(self) -> T:
        if self._head is None:
            raise IndexError("peek from empty stack")
        return self._head.value

    def is_empty(self) -> bool:
        return self._head is None


def check_lifo(stack: Stack[int]) -> None:
    assert stack.is_empty()
    stack.push(10)
    stack.push(20)
    assert stack.peek() == 20
    assert stack.pop() == 20
    assert stack.pop() == 10
    assert stack.is_empty()

    try:
        stack.pop()
    except IndexError:
        pass  # Matches contract: cannot pop an empty stack.
    else:
        raise AssertionError("pop() must raise an error on an empty stack")


for implementation in (ArrayStack[int](), LinkedStack[int]()):
    check_lifo(implementation)

print("Both implementations satisfy the Stack contract")
```

The `check_lifo` function does not need to know whether the stack is implemented with an array or a linked list. This is a direct benefit of **programming to an abstract contract**: software calling the ADT can remain unchanged when the implementation changes, provided the promised behavior is preserved.

### Complexity Comparison

With `n` elements in the stack, considering the two implementations in the code above:

| Operation / resource | Dynamic array (end of array is top) | Singly linked list (head is top) |
|---|---|---|
| `push` | **O(1) amortized**; occasional **O(n)** if capacity must grow | **O(1)** per operation, excluding actual allocator cost |
| `pop` | **O(1) amortized** when removing at end; shrinking storage can incur cost | **O(1)** |
| `peek`, `is_empty` | **O(1)** | **O(1)** |
| Memory for `n` elements | **O(n)**, may have unused reserved slots | **O(n)**, plus reference and management overhead per node |
| Practical traits | Usually good memory locality; occasionally reallocates | No element shifting when operating at head; each node has its own overhead |

**Amortized** is the average cost over a *sequence of operations* under mathematical analysis; it does not mean a single call always runs in O(1). For hash tables, **average/expected** instead depends on assumptions about the hash function and key distribution; the two concepts should not be conflated.

In Python, `list` in common implementations such as CPython uses a dynamic array. Actual runtime also depends on the allocator, CPU cache, object sizes, and execution environment; Big-O complexity alone does not decide which structure is always faster.

## 5. The Same ADT Can Have Multiple Implementations

The same pattern applies to other topics in the module:

| Behavioral need | ADT / logical model | Two representations or implementations | Notable trade-offs |
|---|---|---|---|
| Process jobs in arrival order | **Queue** (FIFO) | Circular array (*circular buffer*); linked list with both `head/tail` | Both can achieve `enqueue/dequeue` in O(1) amortized or O(1); using an array and deleting the front by shifting left makes `dequeue` O(n). |
| Find value by key | **Map** | Hash table; self-balancing binary search tree | Hash table is typically O(1) expected for lookup; worst case can be O(n). Balanced tree looks up in O(log n) and supports key order. |
| Get task with smallest priority | **Priority Queue** | Binary min-heap; unsorted array | Heap gives O(1) `find_min`, O(log n) insert/extract min. Unsorted array can append in O(1) amortized but find/extract min is O(n). |
| Check whether element has appeared | **Set** | Hash table; balanced search tree | Hash table is usually chosen for fast membership checks; tree is chosen if ordered traversal is needed. |
| Represent vertices and edges | **Graph** (graph model) | Adjacency list; adjacency matrix | Adjacency list uses O(V + E) memory; adjacency matrix uses O(V²) but edge checks between two indexed vertices are O(1). |

In the Graph row, `V` is the number of vertices and `E` is the number of edges. With a regular adjacency list, checking whether there is an edge from `u` to `v` may require scanning neighbors of `u`, taking O(deg(u)); the cost can differ if each adjacency list also uses a hash table. This is the clearest example showing that **changing representation can change an operation's complexity**.

A concrete data structure can also serve multiple purposes: a dynamic array can act as the backing store for a Stack, a Queue with circular indexes, or an index-accessible list. Therefore, do not equate the name of a physical structure with the name of an ADT.

## 6. Distinguishing Them When Reading Code and Designing APIs

Look at three descriptions:

1. “Each record has `id: int` and `name: str`.” This is primarily about the **record's data type**.
2. “Add jobs to the back of the line; the earliest-arriving job is taken out first.” This is the **Queue contract**.
3. “Store the queue in an array using two indexes `front` and `rear`; wrap around to the beginning when reaching the end.” This is **a circular-array implementation of a Queue**.

Good design typically progresses from **behavioral requirements → ADT → frequent operations and resource limits → implementation**:

- If a feature needs *undo*, favor the Stack model because the behavior demands LIFO.
- If a server processes requests in arrival order, use a Queue because the behavior demands FIFO; when request counts fluctuate, consider a resizable circular array or a linked list.
- If records must be looked up by identifier, start from a Map; use a hash table when key lookup is central, and consider an ordered tree when ascending key traversal or range queries are required.
- If you always need the highest-priority job, consider a Priority Queue; a heap is a familiar choice for inserting and extracting priority elements in O(log n).
- For sparse graphs (few edges compared to `V²`), an adjacency list usually saves more memory than an adjacency matrix.

Only then examine **implementation invariants** and time/memory analysis: a circular array must update indexes properly on wrap-around; a hash table must handle collisions; a balanced tree must maintain balance conditions; a heap must preserve parent–child ordering. If an invariant is broken, the implementation can return wrong results even though the API did not change.

## 7. Common Misconceptions

**“A Stack is an array.”** No. A Stack is an ADT with the LIFO rule; an array is just one way to implement a Stack. A regular array also supports index access, which a minimal Stack contract does not provide.

**“Any class with `push` and `pop` must be a Stack.”** No. Method names and signatures are not enough; you must verify that `pop` returns the most recently added element and obeys the empty-stack contract.

**“Hash table and Map are synonyms.”** No. Map is the key–value mapping concept; a hash table is one implementation. A Map can also use a balanced tree.

**“O(1) means always exactly one unit of time.”** No. Big-O describes how cost grows with input size and must specify the guarantee type: worst-case, average/expected, or amortized. Allocation costs and constant factors still matter.

**“Data type, ADT, and data structure are three labels that never overlap.”** No. Languages and textbooks may refer to `array` as an *array type*, an *array structure*, or use “list” for both an ADT and a built-in type. Identify whether the author is talking about **values**, **observable behavior**, or **internal representation**.

## 8. Self-Check

**Question 1.** A system has a `Ticket` type containing `priority: int`. Each processing step must take the ticket with the highest priority. What are the element type, ADT, and a suitable implementation?

**Question 2.** Why does replacing `ArrayStack` with `LinkedStack` not force code in `check_lifo` to change?

**Question 3.** A Queue is stored in a Python list. Each time a job is taken, the program calls `pop(0)`. Although FIFO is preserved, what is the performance issue? What implementations can replace it?

**Question 4.** If an application needs to retrieve a list of keys from smallest to largest, what must be added when choosing the Map ADT and its implementation?

### Answer Hints

1. `Ticket` is the element type; **max Priority Queue** is the ADT; **max-heap** is one implementation. You also need a rule for handling two tickets with the same priority.
2. Both provide the same operations and obey the LIFO contract, including the error rule when empty; `check_lifo` relies only on those behaviors.
3. `pop(0)` must shift the remaining references, costing O(n) on every removal from the front of the list. You can use a circular array, `collections.deque` in Python, or a linked list with both ends tracked.
4. You must make the **key ordering requirement** explicit in the contract or API; a balanced search tree supports ordered traversal at suitable cost. A hash-table Map generally does not promise ascending key traversal.

## Takeaways

**Data types** state *valid values and operations*; **ADTs** define *the behavior that must be guaranteed*; **implementations** determine *the memory representation and algorithms realizing that behavior*. Choose the ADT from business needs, choose the implementation from dominant operations and resource constraints, and then verify the invariants and complexity of that choice.
