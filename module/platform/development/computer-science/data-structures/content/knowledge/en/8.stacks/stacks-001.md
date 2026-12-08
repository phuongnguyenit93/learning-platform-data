# The LIFO Abstract Data Type and Push, Pop, and Peek Operations

> **Module:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Build a data structures foundation through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learn invariants, operations, and time and space complexity to choose the right structure for each problem.  
> **Chapter:** Stacks

## Learning Objectives

After this lesson, you will be able to:

1. Explain a **stack** as an **Abstract Data Type (ADT)** operating under the **LIFO — Last In, First Out** rule.
2. Specify the inputs, outputs, state transitions, and errors of **push**, **pop**, **peek**, **is_empty**, and **size**.
3. Accurately trace the state of a stack after a sequence of operations; distinguish **pop (retrieve and remove)** from **peek (inspect only)**.
4. Implement a stack using a **dynamic array** or a **linked list**, and state its representation invariants along with time and space complexity.
5. Identify problems suited to LIFO, such as **bracket matching**, **undo**, **depth-first search (DFS)**, and call context management.

## 1. What Is a Stack? Why Is It Called LIFO?

Imagine a stack of plates. You place a new plate on top; when taking a plate off, you also take the **top** one first. The plate placed last is the first one taken.

That is the **LIFO (Last In, First Out)** rule. In computer science, a **stack** describes a sequence of elements where ordinary insertion and removal operations both occur at the **same end**, called the **top**.

~~~text
               TOP
                 |
                 v
             +-------+
             |   C   |  <- added last
             +-------+
             |   B   |
             +-------+
             |   A   |  <- added first
             +-------+
               BOTTOM

pop() will return C, not A.
~~~

Suppose the stack is initially empty. We push A, then B, then C, and then pop twice:

| Step | Operation | State from bottom to top | Return value |
| ---: | --- | --- | --- |
| 0 | Initialize | [] | — |
| 1 | push(A) | [A] | No data return needed |
| 2 | push(B) | [A, B] | No data return needed |
| 3 | push(C) | [A, B, C] | No data return needed |
| 4 | pop() | [A, B] | C |
| 5 | pop() | [A] | B |
| 6 | peek() | [A] | A |

At step 6, **peek does not remove A**, because it only inspects the top element.

**Important observation:** LIFO is a rule about **operation order**, not a rule about sorting by value. A stack does not automatically place the largest number, smallest number, or highest-priority element on top.

## 2. Why Is a Stack an Abstract Data Type (ADT)?

An **Abstract Data Type (ADT)** defines the **logical state** and the **meaning of operations** that client code is allowed to rely on. An ADT does not mandate a single memory representation.

For a stack, the logical state can be written as a sequence:

~~~text
S = [s0, s1, ..., s(n-1)]

s0         is the bottom element.
s(n-1)     is the top element, when n > 0.
n          is the logical element count.
~~~

This is a **model for specifying behavior**, not a requirement that every stack store data in an array. Two implementations can satisfy the same ADT:

~~~text
                CLIENT CODE
             push / pop / peek
                     |
                     v
            STACK CONTRACT (LIFO)
                 /       \
                v         v
        Dynamic array   Linked nodes
        [A, B, C]       C -> B -> A -> None
~~~

Client code does not need to know whether data is stored in contiguous memory slots or whether each node holds a link. It only needs to be sure that **push**, **pop**, and **peek** obey the contract.

### A Stack Is Not Synonymous with a Specific Class or Memory Region

We need to distinguish:

- **Stack ADT:** The LIFO rules and public operations.
- **Stack implementation:** Using a dynamic array, linked list, or fixed-capacity buffer.
- **Program call stack:** The runtime mechanism used to manage function calls, return addresses, and context information. It has last-in, first-out behavior, but it is not identical to a stack object implemented by the programmer.

The benefit of abstraction is that you can **swap the storage representation without changing the meaning** of calls in client code, as long as the behavioral contract is preserved.

## 3. Specification of Basic Operations

In this lesson, we adopt the following contract. Real-world APIs may use different names or error-handling approaches, so you should read the specification of the particular library you use.

| Operation | Precondition | Result | State change |
| --- | --- | --- | --- |
| **push(x)** | Stack can accept an element under the allocation policy | Adds x at the top | Increases size by exactly 1 |
| **pop()** | Stack is not empty | Returns the former top element | Removes that element, decreases size by 1 |
| **peek()** | Stack is not empty | Returns the top element | Does **not** modify the stack |
| **is_empty()** | None | True when size = 0, otherwise False | Unchanged |
| **size / len(stack)** | None | Returns the current element count | Unchanged |

For a stack with **no fixed limit**, push may fail if the system cannot allocate enough memory. For a **bounded stack with capacity K**, push may also be rejected if K elements are already present. This is a matter of the capacity contract and does not change the LIFO rule.

### 3.1. push(x): Place a New Element on Top

Suppose **S = [A, B]**, ordered from bottom to top:

~~~text
Before: S = [A, B]
push(C)
After:  S = [A, B, C]
                 ^ new top
~~~

In sequence notation:

~~~text
push(x): S' = S appended with [x] at the end
          size' = size + 1
~~~

Existing elements do not change order. If two elements have the **same value**, push still adds a **new occurrence**, rather than deduplicating like a set.

### 3.2. pop(): Retrieve and Remove the Top Element

With **S = [A, B, C]**:

~~~text
Before: S = [A, B, C]
pop()  -> returns C
After:  S = [A, B]
~~~

**pop does not take an index** under a pure stack interface. If you need to remove an element at an arbitrary position, the problem may call for a different data structure interface.

### 3.3. peek(): Inspect the Top Without Removing It

~~~text
Before: S = [A, B, C]
peek() -> returns C
After:  S = [A, B, C]  (unchanged)
~~~

A sequence of **peek, peek, peek** on an unmodified stack will always return the same top element. This differs from **pop**, because pop changes what the new top is.

### 3.4. is_empty() and size()

These two operations let client code decide whether calling pop/peek is valid:

~~~text
is_empty() == (size() == 0)
~~~

If the stack is empty, there is **no top element** to return. This lesson specifies that **pop()** and **peek()** raise **IndexError** when empty in the Python implementation. This is a design choice for the example API; another API may return an optional result type or an error code.

**Do not return None by default when empty** if None can also be pushed as a valid value, because the caller would not be able to distinguish "the top contains None" from "the stack has no elements".

## 4. Reading and Predicting Operation Sequences

To understand LIFO, always write down the state **from bottom to top** after each command:

~~~text
push(4)    -> [4]
push(8)    -> [4, 8]
peek()     -> returns 8; remains [4, 8]
push(2)    -> [4, 8, 2]
pop()      -> returns 2; remains [4, 8]
pop()      -> returns 8; remains [4]
push(6)    -> [4, 6]
peek()     -> returns 6; remains [4, 6]
~~~

Starting from the same state, **two consecutive pops** do not necessarily return the same value because the first one removed the top. Conversely, **two consecutive peeks** will return the same value if no mutating operation occurs between them.

### When Multiple Values Are Equal

~~~text
push(5) -> [5]
push(5) -> [5, 5]
pop()   -> 5, remains [5]
pop()   -> 5, remains []
~~~

Looking at the return values alone is not enough to infer how many elements remain in the stack. To verify the specification, you must track both **size** and the **order of occurrences**.

## 5. Implementing a Stack with a Dynamic Array in Python

A Python **list** supports adding and removing elements at the end, making it well suited for a stack. We use the **last element of the list as the top**.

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

### Usage

~~~python
stack = ArrayStack()

assert stack.is_empty()
assert len(stack) == 0

stack.push("A")
stack.push("B")
stack.push("C")

assert len(stack) == 3
assert stack.peek() == "C"
assert len(stack) == 3       # peek does not decrease size

assert stack.pop() == "C"
assert stack.pop() == "B"
assert stack.peek() == "A"
assert len(stack) == 1

assert stack.pop() == "A"
assert stack.is_empty()
~~~

### Representation Invariants of ArrayStack

In this implementation:

1. **_items** is always a list storing the exact elements currently in the stack.
2. If the stack is not empty, **_items[-1]** is the top.
3. **len(_items)** equals the logical element count.
4. **push** only appends to the end; **pop** only removes from the end; **peek** does not mutate the list.

These invariants are maintained by each method. The leading underscore in **_items** is a Python **internal member convention**, not an absolute access-control mechanism. External code should call the public methods rather than sorting or mutating this list directly.

### Handling an Empty Stack

~~~python
empty = ArrayStack()

try:
    empty.pop()
except IndexError as exc:
    print("Handled error:", exc)
~~~

Similarly, **empty.peek()** must also report an error per the defined contract. An operation that fails due to an empty stack **must not modify the state**.

## 6. Another Representation: Stack with a Linked List

We can also let the **stack top** be the **head node** of a singly linked list.

~~~text
                  top
                   |
                   v
                 [ C ] -> [ B ] -> [ A ] -> None
                 newest                    oldest
~~~

On **push(C)**, create node C with **next** pointing to the old top, then set top = C. On **pop()**, read the value at top and advance top to **top.next**.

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

**Internal invariants** of LinkedStack:

- When **_size = 0**, **_top is None**, and vice versa.
- Starting from **_top**, following **next** visits exactly **_size** nodes before reaching None; there are no cycles.
- The node at _top is the most recently pushed element that has not yet been popped.
- After push, size increases by one; after pop, size decreases by one; peek alters neither links nor size.

In Python, each node is an object with its own management overhead; in practice, **LinkedStack** may consume more memory and have worse locality than a list, even though pointer assignment takes a constant number of steps.

### Verifying Both Implementations Obey the Same ADT

~~~python
def demo(stack):
    stack.push("first")
    stack.push("second")
    stack.push("third")
    return (
        stack.peek(),
        stack.pop(),
        stack.pop(),
        stack.pop(),
        stack.is_empty(),
    )


expected = ("third", "third", "second", "first", True)
assert demo(ArrayStack()) == expected
assert demo(LinkedStack()) == expected
~~~

The **demo** function does not need to know about **_items**, **_top**, or **_Node**. This is the payoff of defining the **ADT contract first and the representation second**.

## 7. Time and Space Complexity

Let n be the number of elements currently in the stack:

| Operation | Dynamic array stack | Linked-node stack |
| --- | --- | --- |
| **push(x)** | **O(1) amortized**; occasional O(n) due to storage expansion | **O(1)** link manipulation, under an O(1) node allocation model |
| **pop()** | **O(1) amortized** under typical resizing policies; a shrink step may take O(n) | **O(1)** operation on the top node |
| **peek()** | **O(1)** | **O(1)** |
| **is_empty()** | **O(1)** | **O(1)** |
| **size / len()** | **O(1)** | **O(1)** when _size is maintained |
| **Total space** | **O(n)** under typical geometric capacity growth | **O(n)**, each node also stores a link and metadata |
| **Practical characteristics** | Typically good locality, may have spare capacity slots | Requires per-node allocation/management, pointer overhead |

### Why Isn't Dynamic Array push Always O(1)?

When the backing buffer has spare room, appending an element to the end takes a constant number of operations. When **full**, the dynamic array may need to allocate a larger buffer and copy/move n elements: that particular push can take **O(n)**.

If capacity grows by an appropriate geometric factor, the total cost of expansions is amortized across many pushes; thus **push is O(1) amortized**, which does not mean **every push is O(1) worst-case**.

**pop at the end** is not Python list **pop(0)**. **list.pop(0)** must shift the remaining elements, typically O(n), and causes the stack to return the **first-in element** instead of the newest one — breaking LIFO when the top is defined at the end.

### Should You Always Use a Linked List to Guarantee O(1)?

Not necessarily. A linked list has per-node overhead, dynamic allocation, pointer chasing, and typically worse locality than contiguous storage. Moreover, memory allocation operations do not always have constant latency in practice.

In standard Python, **list.append** and **list.pop** at the end are a simple, suitable way to implement a stack. A linked list illustrates how representations can be swapped and can be useful when designing custom linked structures.

## 8. Using a Stack to Check Nested Brackets

When parsing an expression like **([{}])**, each closing bracket must match the **most recent unclosed opening bracket**. This rule is precisely LIFO.

Example:

~~~text
Char    Operation             Open-bracket stack
(       push('(')             [(]
[       push('[')             [(, []
{       push('{')             [(, [, {]
}       pop() gets '{'        [(, []
]       pop() gets '['        [(]
)       pop() gets '('        []

End: stack is empty -> balanced.
~~~

### Algorithm

1. Scan each character in the string.
2. If it is an opening bracket **(**, **[**, **{**, push it.
3. If it is a closing bracket **)**, **]**, **}**, there must be an opening bracket on top; pop it and check whether the two brackets match.
4. If they do not match or a closing bracket appears when the stack is empty, conclude it is invalid.
5. At the end of the string, it is valid only if **no unclosed opening brackets remain**.

~~~python
def brackets_balanced(text):
    opening = "([{"
    matching_open = {")": "(", "]": "[", "}": "{"}
    stack = ArrayStack()

    for ch in text:
        if ch in opening:
            stack.push(ch)
        elif ch in matching_open:
            if stack.is_empty():
                return False
            if stack.pop() != matching_open[ch]:
                return False

    return stack.is_empty()


assert brackets_balanced("([{}])")
assert brackets_balanced("a * (b + c)")
assert brackets_balanced("")
assert not brackets_balanced("([)]")
assert not brackets_balanced("(()")
assert not brackets_balanced(")(")
~~~

**Specification limitation:** This example ignores all characters other than the six brackets above. For real source code, a parser must also handle string literals, comments, and tokens that may contain brackets that **must not count as nesting structure**.

**Complexity:** For an m-character string, a single pass takes **O(m)** time. The stack holds at most d unmatched opening brackets at any moment, so it uses **O(d)** auxiliary space, where **d ≤ m**; worst-case space is O(m).

### Why Not Just Use a Counter Variable?

If you only count total opening and closing brackets, a string like **([)]** can have equal counts of each type while still having an invalid nesting order. A stack remembers the **exact most recent opening bracket type**, catching ordering errors.

## 9. Application: Undo and Redo

When a user edits a document, the most recent action is typically the one to **undo first**. Therefore, **Undo** has LIFO behavior.

To support both **Undo** and **Redo**, a straightforward design uses **two stacks**:

- **undo_stack** stores information to reverse applied changes.
- **redo_stack** stores changes that were just undone so they can be redone.

When the user makes a **new edit**, old redo entries typically must be cleared under a linear editing history contract.

### Counter Example with Undo/Redo

Each record **(before, after)** describes the value before and after an edit:

~~~python
class CounterHistory:
    def __init__(self, initial=0):
        self.value = initial
        self._undo = ArrayStack()
        self._redo = ArrayStack()

    def set_value(self, new_value):
        record = (self.value, new_value)
        self._undo.push(record)
        self.value = new_value
        self._redo = ArrayStack()  # A new edit invalidates the prior redo branch.

    def undo(self):
        if self._undo.is_empty():
            return False
        before, after = self._undo.pop()
        self.value = before
        self._redo.push((before, after))
        return True

    def redo(self):
        if self._redo.is_empty():
            return False
        before, after = self._redo.pop()
        self.value = after
        self._undo.push((before, after))
        return True


history = CounterHistory()
history.set_value(10)
history.set_value(20)
history.set_value(30)

assert history.undo() and history.value == 20
assert history.undo() and history.value == 10
assert history.redo() and history.value == 20

history.set_value(99)
assert not history.redo()  # The old redo branch is gone.
assert history.value == 99
~~~

This simple example stores value records of a counter. In a real editor, each record might hold an **inverse command**, a diff of changed data, or a snapshot. **Pushing/popping history** may be O(1) amortized, but **actually reversing an edit** can incur its own time and space cost depending on the operation.

## 10. Other Problems Using LIFO

### 10.1. Iterative Depth-First Search (DFS)

In **Depth-First Search**, you can use a stack to store vertices to explore. The most recently pushed vertex is popped first, causing the search to go deep along the current branch.

~~~python
def dfs_reachable(graph, start):
    visited = set()
    pending = ArrayStack()
    pending.push(start)

    while not pending.is_empty():
        vertex = pending.pop()
        if vertex in visited:
            continue
        visited.add(vertex)
        for neighbor in graph.get(vertex, []):
            if neighbor not in visited:
                pending.push(neighbor)
    return visited


graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": [],
    "D": [],
}
assert dfs_reachable(graph, "A") == {"A", "B", "C", "D"}
~~~

**Note:** The exact traversal order depends on the order in which neighbors are pushed onto the stack. In this example, a vertex may be pushed multiple times before being marked visited; that does not change the final set of reachable vertices. Traversing adjacency lists still takes **O(V + E)** time for V vertices and E edges, though temporary entries in pending can reach **O(E)** due to duplicate pushes. If you mark a vertex as soon as it is pushed onto pending so duplicates are not added, auxiliary space for visited and pending can be bounded to **O(V)**.

### 10.2. Backtracking and Nested Contexts

When trying a new choice, a program can **push** state information; if that trial fails, **pop** to revert to the most recent choice. This is the LIFO intuition behind maze solving, tree traversal, syntax checking, and many backtracking algorithms.

### 10.3. The Function Call Stack

When one function calls another, information about the current call must be retained so the program returns to the exact right place after the callee finishes. Nested calls have the property **last called, first returned**. Deep recursion can exhaust the runtime's call stack, even if the program never creates an ArrayStack object itself.

## 11. How Do Stacks, Queues, and Priority Queues Differ?

Given the same three elements added in the order A, B, C:

| Structure | Removal rule | Element removed first |
| --- | --- | --- |
| **Stack** | **LIFO:** last in, first out | C |
| **Queue** | **FIFO:** first in, first out | A |
| **Priority queue** | Removed by priority according to specification | Depends on priority, not necessarily A or C |

~~~text
Stack:    push(A), push(B), push(C) -> pop() returns C
Queue:    enqueue(A), enqueue(B), enqueue(C) -> dequeue() returns A
Priority: insert(A, p=1), insert(B, p=5), insert(C, p=2)
          -> may return B first if higher priority is processed first
~~~

Choose a structure based on the **ordering invariant** your problem requires, not on familiar method names or because one structure is "usually fast".

## 12. Common Mistakes When Implementing and Using Stacks

### Mistake 1 — Using the Wrong End of an Array

~~~python
# If push uses append at the end, pop must remove from the end:
items.append("C")
last = items.pop()       # Correct: LIFO, pop from the end.

# items.pop(0)           # Violates the contract if the top is at the end.
~~~

**list.pop(0)** not only retrieves elements in the wrong LIFO order, it also typically takes O(n) by shifting the remaining elements.

### Mistake 2 — Confusing peek with pop

~~~text
Initial state: [A, B, C]
peek() must return C, remaining [A, B, C]
pop()  must return C, remaining [A, B]
~~~

If peek decreases size, subsequent calls will behave incorrectly. When writing tests, verify **both the return value and size after peek**.

### Mistake 3 — Reading the Top When the Stack Is Empty

~~~python
stack = ArrayStack()

# stack.peek()     # IndexError per the example contract.
if not stack.is_empty():
    print(stack.peek())
~~~

If an API can store **None**, do not silently define "returning None means empty" without clearly documenting the contract and a way to distinguish them.

### Mistake 4 — Believing the Top Is the Largest Element

~~~text
push(100), push(1), push(50)
top = 50, not 100.
~~~

A stack does not sort itself. If you need the maximum, use an appropriate algorithm, or a **min/max stack** design with auxiliary metadata and its own contract.

### Mistake 5 — Exposing and Allowing Mutation of Internal Data

If external code can directly remove elements from the middle of the internal list, the "mutate only at the top" rule is bypassed. Encapsulate internal storage and expose only the operations the ADT supports.

### Mistake 6 — Forgetting to Update the Pointer or Counter in LinkedStack

A pop must replace **_top** with the next node **and** decrement **_size**. If you update only one of the two, the internal invariants may no longer hold.

### Mistake 7 — Mistaking O(1) Amortized for Strict Worst-Case O(1)

A dynamic array may have to copy many elements when resizing capacity. If the problem has tight latency budgets, evaluate the **most expensive single operation** and the allocation policy rather than looking only at amortized Big-O.

## 13. Testing and a Brief Correctness Proof

### 13.1. Boundary Test Suite

~~~python
def verify_stack(factory):
    s = factory()
    assert s.is_empty()
    assert len(s) == 0

    for action in (s.pop, s.peek):
        try:
            action()
        except IndexError:
            pass
        else:
            raise AssertionError("Expected IndexError on empty stack")
    assert s.is_empty()

    s.push(None)
    assert not s.is_empty()      # None is a valid value.
    assert s.peek() is None
    assert len(s) == 1
    assert s.pop() is None
    assert s.is_empty()

    s.push("X")
    s.push("X")
    assert s.pop() == "X"
    assert len(s) == 1
    assert s.pop() == "X"
    assert s.is_empty()


verify_stack(ArrayStack)
verify_stack(LinkedStack)
~~~

These cases test **empty**, **single element**, **None value**, **duplicate values**, **non-destructive peek**, and **LIFO pop**. In real projects, add long operation sequences, capacity growth/shrinkage cases, and application non-functional requirements.

### 13.2. Argument for LIFO Preservation

Suppose before an operation, the abstract state of the stack is the sequence **S** from bottom to top:

- **Initialization:** S = [] is a valid stack.
- **push(x):** Appends x to the end of the sequence; x becomes the most recently added unpopped element, so it must be the top.
- **pop():** When S is non-empty, retrieves and removes the last element. The element immediately before it, if any, becomes the new top.
- **peek():** When S is non-empty, returns the last element without modifying S.

Since each successful operation preserves this rule, any valid sequence of operations will always retrieve the **most recently pushed remaining element** first. An implementation only needs to maintain the correspondence between its internal state and this abstract sequence.

## 14. When Should You Choose a Stack?

Ask yourself:

1. **Is the next item to process the one most recently added?** If yes, a stack is a strong candidate.
2. **Do you only need operations at one end, or also search/removal in the middle?** A stack only exposes operations at the top; if you need random access by index, a dynamic array may fit better.
3. **Do you need to reverse event order?** Undo, backtracking, and nested bracket processing are classic LIFO examples.
4. **What is the depth/capacity limit?** For a fixed stack, specify overflow handling; for a dynamic stack, consider allocation overhead and out-of-memory risk.
5. **What are the push/pop frequency and memory characteristics?** Dynamic arrays are usually compact and cache-friendly; linked nodes incur pointer and per-node allocation overhead.

**Practical recommendation:** When a problem only needs ordinary push/pop/peek in Python, start with a **list** or a wrapper class around it. Choose a specialized representation only when required by specific contracts, memory limits, latency, concurrency, or object-management needs.

## 15. Self-Check

**Question 1.** What is LIFO? If you execute push(A), push(B), push(C) in order, in what order will three successful pops return values?

**Question 2.** Stack S = [4, 7] from bottom to top. After **peek()**, **push(9)**, **pop()**, **pop()**, what is the final state and what values do those calls return?

**Question 3.** Distinguish **pop** from **peek** in terms of return value and state change.

**Question 4.** Why do pop/peek on an empty stack need a clear error contract? What ambiguity can returning None on every empty case cause?

**Question 5.** For a Python list implementation using the end as the top, which operations correspond to push, pop, and peek?

**Question 6.** Why can a single push on a dynamic array take O(n), even though a sequence of pushes still has O(1) amortized cost?

**Question 7.** LinkedStack has _top and _size. On a successful pop, what must be updated to preserve the invariants?

**Question 8.** Why is counting opening and closing brackets insufficient to verify the expression **([)]**?

**Question 9.** How many stacks can Undo and Redo use? Why is the old Redo branch usually cleared after performing a new edit?

**Question 10.** How does a queue differ from a stack when both receive A, B, C in order?

**Question 11.** If a stack currently holds [2, 2], what will two pops return, and how do you know it is exhausted?

**Question 12.** A program needs to find the maximum element at any time without scanning the entire stack. Does LIFO automatically provide this answer?

<details>
<summary>Answer Hints</summary>

1. **Last In, First Out**; pops return **C, B, A**.
2. peek returns **7**, stack remains [4, 7]; push(9) gives [4, 7, 9]; pop returns **9** then pop returns **7**; finally **[4]** remains.
3. Both return the top element when non-empty, but **pop removes the top**, whereas **peek leaves the stack unchanged**.
4. When empty, there is no valid top; if None is also valid data that can be pushed, returning None cannot distinguish emptiness from a real value.
5. **append(x)** for push, **pop()** at the end for pop, **items[-1]** for peek after checking non-empty.
6. Occasionally it must reallocate and move n elements, but with geometric capacity growth, O(n) events are sparse enough to amortize total cost.
7. Read the old top value, set **_top = _top.next**, decrement **_size** by one; empty state must match _top is None.
8. Counts may balance while **nesting order is wrong**; a stack verifies that a closing bracket matches the most recent opening one.
9. Typically **two stacks**. A new edit creates a new history branch, making redo of operations from the old branch invalid under a linear model.
10. A stack returns **C** first (LIFO); a queue returns **A** first (FIFO).
11. Both return **2**, but **size decreases from 2 to 0** and is_empty() becomes True.
12. No. A stack only guarantees retrieving the **newest** element, not the maximum-valued element; fast max requires an augmented design.

</details>

## Takeaways

**A stack is an ADT following LIFO:** the most recently pushed element that has not been popped sits on top. **push(x)** adds to the top, **pop()** retrieves and removes the top, **peek()** only inspects; **is_empty** and **size** check state. Every operation must have clear rules when the stack is empty.

A stack can be implemented with a **dynamic array** or a **linked list** while preserving identical behavior. Dynamic arrays typically have **O(1) amortized** push/pop at the end, while linking at the top takes **O(1)** steps under the algorithmic model; memory overhead and locality differ. Choose a stack when the problem genuinely requires **last in, first out**, and always preserve the top invariant, element count, and boundary cases.
