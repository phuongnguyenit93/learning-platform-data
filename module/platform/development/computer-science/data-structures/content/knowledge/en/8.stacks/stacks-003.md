# Linked-List Stack

A **stack** operates on the **LIFO — Last In, First Out** principle: the last element pushed is the first element popped. You can implement a stack using an array, a dynamic array, or a **linked list**. With a singly linked list, the most natural approach is to place the **top of the stack (`top`)** at the **head of the list**, so that pushing or popping an element only requires changing a few links.

This lesson belongs to the **Stacks** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds a foundation in data structures through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while teaching invariants, operations, and time/space complexity to choose the right structure. Here, we focus on the **linked-list stack model**, how to prove its correctness, memory management, and comparison with dynamic-array stacks.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe accurately the semantics of `push`, `pop`, `peek`, and `is_empty` for a LIFO stack.
2. Implement a stack using nodes with `value` and `next`, together with a `top` reference.
3. Prove that `push` and `pop` update only a constant number of links and therefore take `O(1)` time under standard models.
4. Handle an empty stack, a single-element stack, allocation failures, and invalid access after node removal.
5. Distinguish **stack operation cost** from **the cost of searching or clearing the entire list**.
6. Compare a linked-list-backed stack with a dynamic-array-backed stack in terms of time, memory, and cache locality.
7. Apply a stack to bracket matching and iterative depth-first graph traversal.

## 2. A Stack Is an Abstract Data Type, Not a Single Storage Form

A **stack** is an **Abstract Data Type (ADT)**: it specifies **observable operations and result ordering**, without requiring a single specific storage layout.

Suppose `S` represents elements from **bottom to top**. With `S = [A, B]`, element `B` is at the top.

| Operation | Meaning | Example |
|---|---|---|
| `push(x)` | Place `x` on top | `[A, B] → [A, B, X]` |
| `pop()` | Retrieve **and remove** the top element | `[A, B, X] → [A, B]`, returns `X` |
| `peek()` / `top()` | Inspect the top element, **without removing** | Returns `X`, stack unchanged |
| `is_empty()` | Check whether any elements exist | `[]` → `true` |
| `size()` | Current number of elements | `[A, B]` → `2` |

**LIFO** does not mean the largest, smallest, or highest-priority element is removed. A stack cares only about **insertion order**, unlike a **queue** (FIFO) or a **priority queue/heap** (by priority).

For example, given the sequence of operations:

```text
push(A) → push(B) → push(C) → pop() → push(D) → pop()
                                    │                │
                                    C                D
```

The two `pop` calls return `C` and `D` in order. The final stack contains `[A, B]` from bottom to top.

## 3. Representing a Stack with a Singly Linked List

Each **node** has two fields:

- `value`: the data value.
- `next`: reference to the node **immediately below** it in the stack; the bottom node has `next = null`.

The stack object holds `top`, and may also hold `size` for fast element count queries.

```text
                   top
                    │
                    ▼
                 ┌────────────┐
                 │ value: C   │   TOP: entered last
                 │ next: ─────┼────┐
                 └────────────┘    │
                                   ▼
                              ┌────────────┐
                              │ value: B   │
                              │ next: ─────┼────┐
                              └────────────┘    │
                                                ▼
                                           ┌────────────┐
                                           │ value: A   │   BOTTOM: entered first
                                           │ next: null │
                                           └────────────┘

           Pop order: C → B → A
           size = 3
```

Unlike a doubly linked list, we **do not need a `prev` field** for basic stack operations. Because a stack only inserts and deletes at one end, a single `next` link per node suffices.

### Why Should the Top Be the Head of the List?

If `top` points to the **head of the list**, we can:

- Insert a new node **before the old head** in `O(1)`.
- Remove the head node and advance `top` to `top.next` in `O(1)`.

If the top were placed at the **tail of a singly linked list**, `push` could still be `O(1)` with a `tail` pointer, but to `pop` the last element, you would normally have to find the **node immediately before the tail** by traversing from the head, taking `O(n)`. A doubly linked list can handle the tail in `O(1)`, at the cost of an extra `prev` link per node. For a singly linked list stack, **placing the top at the head is the simplest and most natural solution**.

## 4. Invariants That Must Always Hold

For a structure using `top` and `size`, the **invariants** are:

1. **Empty state:** `top is null` if and only if `size = 0`.
2. **Valid chain:** if non-empty, following `next` from `top` traverses exactly `size` nodes and ends at `null`.
3. **Acyclic:** the `next` chain contains no cycles and never visits the same node twice.
4. **LIFO:** the `top` node holds the most recently pushed value among elements not yet popped.
5. **Clear ownership:** every node in the stack is managed under a consistent protocol; a node must never be both freed and used afterward.

In this model, `size` is optional. Without storing `size`, you can determine the element count by traversing the list in `O(n)`. Storing `size` costs one metadata field and one increment/decrement per `push`/`pop`, while giving `size() = O(1)`.

An update is considered **correct** when, starting from a state satisfying the invariants, the operation returns a result conforming to LIFO semantics and the new state **still satisfies the invariants**.

## 5. Push: Adding a New Node to the Top in O(1)

Suppose the stack currently has `top → B → A → null`. To perform `push(C)`:

1. Create a new node `x` holding value `C`.
2. Point `x.next` to the old top (`B`).
3. Update `top` to `x`.
4. If `size` is tracked, increment `size` by 1.

```text
Before push(C):
top ───▶ [B] ───▶ [A] ───▶ null

Prepare new node:
[C].next ───▶ [B]

After push(C):
top ───▶ [C] ───▶ [B] ───▶ [A] ───▶ null
```

Pseudocode:

```text
push(stack, value):
    node = allocate_node(value)   // May fail.
    if node allocation failed:
        report failure
        leave stack unchanged

    node.next = stack.top
    stack.top = node
    stack.size += 1
    return success
```

**Order matters:** you must assign `node.next = stack.top` **before** updating `stack.top`. If you write `stack.top = node` first and then read `stack.top` as the next node, the program can create `node.next = node`—a **single-node cycle**—while losing the path to the old nodes.

**When the stack is empty:** `stack.top = null`, so `node.next = null`; then `top = node`. No special-case branch is needed for insertion.

### Why Does push Cost O(1)?

Assuming fixed-size nodes and `O(1)` node allocation/value initialization, `push` creates **one** node and performs **a constant number of assignments** regardless of whether the stack has 0, 10, or 1 million elements. Therefore, its time complexity is analyzed as **`O(1)` per push**.

There is no step that **copies all old nodes** or **resizes a contiguous buffer** as in some dynamic-array `append` calls. However, actual allocator latency can vary; the `O(1)` analysis here applies under the **standard memory operation model**, not an absolute real-time guarantee from the operating system.

## 6. Pop: Removing the Top Node in O(1)

Suppose `top → C → B → A → null`. To perform `pop()`:

1. If `top = null`, handle **underflow**: there is no element to retrieve.
2. Save the reference `old = top` and the value to return from this node.
3. Update `top = old.next`.
4. Detach the old node from the chain and decrement `size`.
5. Release the old node **according to the language's ownership model**, then return the saved value.

```text
Before pop():
top ───▶ [C] ───▶ [B] ───▶ [A] ───▶ null
          │
          └─ node to remove

After pop():
top ────────────▶ [B] ───▶ [A] ───▶ null

Return value: C
```

Pseudocode:

```text
pop(stack):
    if stack.top == null:
        report underflow

    old = stack.top
    result = old.value
    stack.top = old.next
    old.next = null          // Clear link, if helpful.
    stack.size -= 1
    release_node(old)        // Per memory management protocol.
    return result
```

`pop` **does not need to traverse to find the node before `top`**, because the top is the head node; once the head is detached, `next` already points to the new top.

**Single-element stack case:** `old.next = null`, so after `top = old.next`, `top = null` and `size = 0`. The empty-state invariant is restored naturally.

**Cost:** the number of link reads/writes and `size` updates is constant, so `pop` takes **`O(1)`** time under the same model as `push`. Destroying complex objects or releasing external resources may carry its own cost; add that cost when values stored in nodes cannot be destroyed in constant time.

### Do Not Free the Node Too Early

In languages with manual memory management, the following is wrong:

```text
release_node(stack.top)
stack.top = stack.top.next     // WRONG: using a node after freeing it.
```

You must read the `next` link and return value **before freeing**. If code still holds a pointer to a node that was popped and freed, reusing it can cause **use-after-free** or **double free**.

## 7. Peek, is_empty, and size

Not every operation mutates the structure:

```text
peek(stack):
    if stack.top == null:
        report underflow
    return stack.top.value

is_empty(stack):
    return stack.top == null

size(stack):
    return stack.size
```

Each of these operations runs in **`O(1)`** when `size` is stored. `peek` differs from `pop` in that it **neither detaches the node nor decrements `size`**.

When storing `null`/`None` as **valid data**, do not use a `None` return from `peek` or `pop` as the sole indicator that the stack is empty: the result would be ambiguous. You can use an **exception** (`IndexError`), a `(success, value)` pair, or an `Option/Optional` type per the language's conventions.

Establishing a consistent empty-handling rule lets every API caller distinguish errors from data.

## 8. Tracing a Complete Sequence of Operations

Consider an initially empty stack with `top = null` and `size = 0`:

| Step | Operation | Sequence from top to bottom | Return value | `size` |
|---:|---|---|---|---:|
| 0 | Initialize | `[]` | — | 0 |
| 1 | `push(4)` | `[4]` | Success | 1 |
| 2 | `push(9)` | `[9,4]` | Success | 2 |
| 3 | `peek()` | `[9,4]` | `9` | 2 |
| 4 | `push(2)` | `[2,9,4]` | Success | 3 |
| 5 | `pop()` | `[9,4]` | `2` | 2 |
| 6 | `pop()` | `[4]` | `9` | 1 |
| 7 | `pop()` | `[]` | `4` | 0 |
| 8 | `pop()` | `[]` | Underflow | 0 |

Across all successful steps, notice that **the top value is always the value of the most recent push that has not yet been popped**. At step 8, the state must **remain unchanged**—never let `size` become negative or access `top.next` when `top` is `null`.

## 9. Complete Python Implementation

In Python, a `list` can serve as a stack via `append`/`pop` at the end, but this example **deliberately implements it with linked nodes** so you can observe the `top` and `next` invariants directly.

```python
class _Node:
    __slots__ = ("value", "next")

    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node


class LinkedStack:
    def __init__(self):
        self._top = None
        self._size = 0

    def push(self, value):
        # Prepare a new node pointing to the old top, then update top.
        self._top = _Node(value, self._top)
        self._size += 1

    def pop(self):
        if self._top is None:
            raise IndexError("pop from empty stack")

        old_top = self._top
        result = old_top.value
        self._top = old_top.next
        old_top.next = None  # Keep detached node from pointing into the rest.
        self._size -= 1
        return result

    def peek(self):
        if self._top is None:
            raise IndexError("peek from empty stack")
        return self._top.value

    def is_empty(self):
        return self._top is None

    def __len__(self):
        return self._size

    def to_list_top_first(self):
        # Inspection helper, traverses nodes: O(n).
        result = []
        cursor = self._top
        while cursor is not None:
            result.append(cursor.value)
            cursor = cursor.next
        return result

    def clear(self):
        # Detach nodes iteratively; O(n), non-recursive.
        while self._top is not None:
            self.pop()


stack = LinkedStack()
stack.push("A")
stack.push("B")
stack.push("C")
print(stack.to_list_top_first())  # ['C', 'B', 'A']
print(stack.peek())               # C, stack still has 3 elements.
print(stack.pop())                # C
print(stack.pop())                # B
print(len(stack))                 # 1
print(stack.pop())                # A
print(stack.is_empty())           # True

try:
    stack.pop()
except IndexError as exc:
    print(exc)                    # pop from empty stack
```

### What Happens to Memory in Python?

Each `push` creates a `_Node` object. Each `pop` sets `_top` to the next node; if no other references hold the old node, its memory can be reclaimed by the runtime's memory management mechanism.

Setting `old_top.next = None` prevents the detached node from keeping the lower part of the stack alive through its `next` link. In this code, nodes are **internal** components not returned to external callers. The `result` value may still be an object referenced elsewhere—**removing a node does not mean deleting data that other parts of the program still use**.

`clear()` in the example pops elements one by one until empty, taking `O(n)` time for `n` nodes. Using a loop rather than recursive destruction down the `next` chain also illustrates safe cleanup when the stack is very long.

## 10. C Implementation: Allocating and Freeing Each Node

In C, memory ownership responsibilities must be explicit. The example below provides this API:

- `stack_push` returns `true` when allocation and insertion succeed, `false` when allocation fails.
- `stack_pop` and `stack_peek` return `false` if empty or if the output pointer is invalid.
- `stack_clear` frees **every node** and returns the stack to an empty state.

```c
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct Node {
    int value;
    struct Node *next;
} Node;

typedef struct {
    Node *top;
    size_t size;
} LinkedStack;

void stack_init(LinkedStack *stack) {
    stack->top = NULL;
    stack->size = 0;
}

bool stack_is_empty(const LinkedStack *stack) {
    return stack->top == NULL;
}

bool stack_push(LinkedStack *stack, int value) {
    // If size has reached SIZE_MAX, do not overflow size.
    if (stack->size == (size_t)-1) {
        return false;
    }

    Node *node = malloc(sizeof *node);
    if (node == NULL) {
        return false;                 // Stack is unchanged.
    }

    node->value = value;
    node->next = stack->top;
    stack->top = node;
    ++stack->size;
    return true;
}

bool stack_peek(const LinkedStack *stack, int *out_value) {
    if (stack->top == NULL || out_value == NULL) {
        return false;
    }
    *out_value = stack->top->value;
    return true;
}

bool stack_pop(LinkedStack *stack, int *out_value) {
    if (stack->top == NULL || out_value == NULL) {
        return false;
    }

    Node *old_top = stack->top;
    *out_value = old_top->value;
    stack->top = old_top->next;       // Save next path before free.
    --stack->size;
    free(old_top);
    return true;
}

void stack_clear(LinkedStack *stack) {
    while (stack->top != NULL) {
        Node *old_top = stack->top;
        stack->top = old_top->next;
        free(old_top);
    }
    stack->size = 0;
}

int main(void) {
    LinkedStack stack;
    stack_init(&stack);

    if (!stack_push(&stack, 10) ||
        !stack_push(&stack, 20) ||
        !stack_push(&stack, 30)) {
        stack_clear(&stack);
        return 1;
    }

    int value = 0;
    while (stack_pop(&stack, &value)) {
        printf("%d ", value);        // 30 20 10
    }
    printf("\n");

    stack_clear(&stack);              // Safe when stack is already empty.
    return 0;
}
```

### Guarantees and Preconditions in C

The example assumes that `stack` pointers passed to functions are **valid, point to an initialized struct, and are not accessed concurrently without synchronization**. `stack_push` intentionally allocates the node **before updating `top`**: if `malloc` fails, it does not corrupt the existing stack.

`stack_pop` reads the value and `next` before calling `free` on the node. It returns a separate `bool` because any `int` value—including `0` or `-1`—could be valid data, so no numeric value should be overloaded to signal an empty stack.

`stack_clear` traverses `n` nodes and frees each one, taking **`O(n)` time** assuming each node `free` takes constant time in the model. If the struct stores pointers to separately heap-allocated data, you must also specify **whether the stack owns the target data or only the nodes holding the pointers** to prevent leaks or accidental frees.

## 11. Proving Correctness with Invariants

We can prove by **induction on the number of operations** that a linked stack returns results in valid LIFO order.

### Initial State

An empty stack has `top = null`, `size = 0`. The node chain is empty; the `top`, length, and acyclic invariants all hold.

### After a Successful push(x)

Suppose before the operation the nodes from top down are `[a, b, c, …]`, ordered from newest to oldest. Creating node `x` and setting `x.next` to the old `top` yields the new chain:

\[
[x,a,b,c,\ldots].
\]

The new node sits at the head without altering the links of nodes below it. As long as an existing node in the structure is not reused, no cycle is created. `size` increases by one, matching the new chain length. `x` is the newest element—satisfying LIFO.

### After a Successful pop()

With the pre-operation chain `[x,a,b,\ldots]`, the top value is `x`. Updating `top` to `old_top.next` produces the new chain:

\[
[a,b,\ldots].
\]

The operation returns `x` and decrements `size` by one while preserving the order of the remaining nodes. Thus `pop` returns **the most recently added element among those still present**.

### When an Operation Fails

- `pop`/`peek` on an empty stack reports an error and **leaves the state unchanged**.
- A `push` that fails during allocation must not modify `top` or `size`.

Consequently, the invariants are preserved across every valid sequence of operations. The cost of `push` and `pop` does not depend on the number of nodes in the chain, because they only access `top` and at most one `next` link.

## 12. Time and Space Complexity

Assume `n` elements are stored, each node has fixed size, and allocating, accessing, or freeing a node counts as `O(1)`.

| Operation | Time | Auxiliary space per operation | Reason |
|---|---|---|---|
| `push(x)` | `O(1)` | `O(1)` for one new node | Prepend new node before `top` |
| `pop()` | `O(1)` | `O(1)` during removal | Read `top`, advance to `next` |
| `peek()` | `O(1)` | `O(1)` | Read value from `top` |
| `is_empty()` | `O(1)` | `O(1)` | Compare `top` with `null` |
| `size()` with counter | `O(1)` | `O(1)` | Read metadata |
| `size()` without counter | `O(n)` | `O(1)` | Must count all nodes |
| Traverse entire stack | `\Theta(n)` | `O(1)` using only a cursor variable | Visit each node |
| Copy entire stack | `O(n)` if copying each node/value is `O(1)` | `O(n)` | Must create `n` nodes |
| `clear()` | `O(n)` | `O(1)` if freed iteratively | Process each node |

**Storage space of the stack:** `O(n)` to hold `n` nodes, each containing a value and at least one link. `size` and `top` require only `O(1)` metadata space.

Note that "`pop` uses `O(1)` auxiliary space" does not mean the stack still occupies the exact same number of bytes as before: a node can be **freed**. Conversely, an allocator or runtime may retain freed memory at a lower level for reuse, so the process byte count visible to the OS **does not necessarily drop immediately**.

For elements that are large objects with non-constant copy/destruction costs, add the cost of **initializing/copying/destroying values** to the analysis; `O(1)` here refers to **node linking steps** under the assumed model.

## 13. Comparing a Linked Stack with a Dynamic-Array Stack

A stack can also be implemented with a **dynamic array**, placing the top at the **end of the array** so `push` corresponds to `append` and `pop` corresponds to removing the last element.

| Criterion | Singly linked list stack | Dynamic-array stack |
|---|---|---|
| Top position | Head node `top` | Last element of data buffer |
| `push` | `O(1)` link update; typically allocates one node | `O(1)` **amortized** with geometric growth; expansion can be `O(n)` |
| `pop` | `O(1)`, detach head node | `O(1)` for end removal in common implementations; may depend on shrink policy |
| Memory overhead | Each node adds at least one link and allocation overhead | One contiguous storage region, possibly `capacity - size` spare slots |
| Allocation | Typically one node per `push` | Typically expands in batches |
| Cache locality | Nodes may be scattered | Elements are usually contiguous, favorable for traversal |
| Element addresses | Live nodes normally do not move when others are pushed | Reallocation can change element addresses |
| Capacity limits | Usually no fixed logical `capacity`, bounded by memory | Also bounded by memory, size limits, and allocation policy |

**Choosing a structure:** if you only need LIFO with small values and strong practical performance, a dynamic-array stack is often attractive due to fewer individual allocations and better memory locality. If you need head insertion/deletion by linking nodes, want to avoid moving existing nodes, or already have data in linked-node form, a linked stack is worth considering.

Do not conclude that **a linked stack is always faster** simply because `push` has `O(1)` worst-case link steps. Per-node allocation cost, fragmentation, pointer dereferencing, and cache misses can make it slower than a dynamic array in many real workloads.

### Compared to Queue and Heap

A singly linked stack **inserts and removes at the same end**, fitting LIFO. A FIFO queue needs to **enqueue at one end and dequeue at the other**; when implemented with a singly linked list, it usually maintains both `head` and `tail` so `enqueue/dequeue` are `O(1)`. A priority queue via a heap selects by **priority**, not insertion time. Choose the ADT based on the **processing order invariant**, then pick an appropriate data representation.

## 14. Application 1: Checking Properly Nested Brackets

One LIFO application is validating opening/closing brackets in an expression. When encountering an opening bracket, push it onto the stack; when encountering a closing bracket, pop the **most recent unmatched opening bracket** and compare. This is exactly LIFO.

```python
def balanced_brackets(text):
    openings = "([{"
    matching_open = {")": "(", "]": "[", "}": "{"}
    stack = LinkedStack()  # Using the class from section 9.

    for ch in text:
        if ch in openings:
            stack.push(ch)
        elif ch in matching_open:
            if stack.is_empty():
                return False
            if stack.pop() != matching_open[ch]:
                return False
        # Other characters do not participate in bracket matching.

    return stack.is_empty()


print(balanced_brackets("a * (b + [c])"))  # True
print(balanced_brackets("([)]"))           # False
print(balanced_brackets("(()"))            # False
print(balanced_brackets("())"))            # False
```

For an `n`-character string, each character is read once and each bracket is pushed or popped at most once; time is **`O(n)`** under the `O(1)` stack operation model, and auxiliary space is **`O(n)`** in the case where all characters are opening brackets.

**Example limitation:** this snippet checks only the ordering of three bracket pairs and **ignores other characters**. If the input is a programming language containing string literals, comments, and escapes, a real parser must distinguish brackets **inside literals/comments** from brackets that actually form syntax structure.

## 15. Application 2: Non-Recursive Graph DFS

**DFS (Depth-First Search)** can use an explicit stack to traverse a graph by exploring one branch deeply before backtracking. Replacing recursive calls with a stack lets you explicitly manage pending vertices.

Example using an adjacency list `graph`, where each vertex is a hashable key:

```python
def iterative_dfs(graph, start):
    seen = {start}
    stack = LinkedStack()
    stack.push(start)
    order = []

    while not stack.is_empty():
        vertex = stack.pop()
        order.append(vertex)

        for neighbor in graph.get(vertex, []):
            if neighbor not in seen:
                seen.add(neighbor)  # Mark on push: avoid duplicate pushes.
                stack.push(neighbor)

    return order


graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D"],
    "D": [],
}

print(iterative_dfs(graph, "A"))  # ['A', 'C', 'D', 'B']
```

In this example, the order in which neighbors are iterated **affects** the DFS order because a vertex pushed later is popped earlier. Marking vertices in `seen` **when pushing** ensures each vertex is pushed at most once; with adjacency lists, traversing edges and vertices takes **`O(V+E)`** total time for the explored subgraph, assuming hash-set operations cost `O(1)` expected. Space for `seen` and the explicit stack is **`O(V)`** beyond the graph itself.

**Distinguishing two goals:** this explicit DFS returns the **visitation order of vertices**, not a full DFS tree with entry/exit timestamps or edge classifications needed by some advanced graph algorithms. If you need to mirror the exact entry/exit behavior of recursive DFS, the stack may have to store **state frames** containing both the vertex and its neighbor-iteration position, not just the vertex itself.

## 16. Common Mistakes When Implementing a Linked Stack

| Mistake | Symptom | Fix |
|---|---|---|
| Setting `top = node` then `node.next = top` | New node points to itself, old chain lost | Set `node.next = top` first, then update `top` |
| `pop` accesses `top.next` when empty | Null dereference or exception | Check for underflow first |
| Freeing `top` before reading `next` | Use-after-free | Save node/`next` before freeing |
| Forgetting to update `size` | Metadata disagrees with node count | Increment after successful `push`, decrement after successful `pop` |
| `push` updates `top` before knowing allocation succeeded | Stack can be corrupted on OOM | Prepare node before linking |
| Not freeing nodes on removal in C | Memory leak | `free` each node exactly once |
| Using `None` or `-1` as the sole underflow signal | Confused with valid data | Use exceptions or a separate success status |
| Using the tail as top of a singly linked list without `prev` | `pop` may require an `O(n)` traversal | Use the head node as the top |
| Assuming the name `stack` means it lives on the call stack | Confuses ADT with function call frames | Distinguish data stacks from the runtime call stack |
| Two threads mutating `top` without synchronization | Lost nodes, wrong updates, or lifetime bugs | Use locks or a dedicated concurrent stack |

### A Linked Stack Is Not Automatically Thread-Safe

`push` and `pop` consist of only a few pointer assignments, yet **that does not make them atomic**. If two threads read and write `top` without synchronization, one update can overwrite another, losing data. In lock-free stack design, updating `top` typically uses appropriate atomic operations and must also handle the **ABA** problem and safe node reclamation (such as hazard pointers or epoch-based reclamation). That is a separate problem from a basic single-threaded stack implementation.

## 17. Practice Exercises

**Exercise 1 — State Trace.** A stack starts empty. Execute `push(1)`, `push(3)`, `push(5)`, `pop()`, `push(8)`, `peek()`, `pop()`. What do the two `pop` calls and one `peek` call return? What does the stack contain from top to bottom at the end?

**Hint:** First `pop` returns `5`; `peek` returns `8`; last `pop` returns `8`. Stack holds `[3, 1]` from top to bottom.

**Exercise 2 — Invariant Check.** A singly linked stack has `top → N3 → N2 → N1 → null`, `size = 3`. After `pop()`, describe `top`, `size`, and the link of the detached node.

**Hint:** `top = N2`, `size = 2`. Node `N3` is detached; if managed explicitly, you can set `N3.next = null` before freeing it.

**Exercise 3 — Bug Spotting.** Why is the snippet `stack.top = node; node.next = stack.top;` wrong for `push`?

**Hint:** After the first assignment, `stack.top` is already `node`, so `node.next` points to `node` itself. The old chain is lost from `top`, and the acyclic invariant is broken.

**Exercise 4 — Processing Time.** You need to execute `n` `push` operations followed by `n` `pop` operations on a linked-list stack. What are the total link steps and peak memory cost, assuming fixed-size nodes?

**Hint:** Total time `O(n)` under the `O(1)`-per-operation model; peak node count is `n`, so peak memory is `O(n)`.

**Exercise 5 — Structure Selection.** Why does a singly linked stack not need `tail`, whereas a singly linked queue usually stores both `head` and `tail`?

**Hint:** A stack only inserts and removes at the head, so `top` suffices. A queue enqueues at the tail and dequeues at the head for FIFO; keeping `tail` makes enqueue `O(1)`.

**Exercise 6 — Memory Safety.** In C, why must you read `old_top->next` before calling `free(old_top)`? When should you distinguish freeing a node from freeing the data it points to?

**Hint:** After `free`, `old_top` must not be accessed. If `value` is a pointer to separately managed memory, there must be a clear ownership contract for the target data; do not `free` it if the stack only borrows a reference.

**Exercise 7 — Application.** Given the bracket string `"([]{})"`, briefly explain the stack operations when encountering `']'` and `'}'`. For `"([)]"`, where does the algorithm detect the error?

**Hint:** For the valid string, `']'` must see `'['` at the top and `'}'` must see `'{'`. For `"([)]"`, upon seeing `')'`, the top is `'['`, which does not match `'('`, so it returns false.

## 18. Implementation Checklist

Before using a linked stack in a real system, check:

1. Are **LIFO semantics** properly expressed by `push`, `pop`, and `peek`?
2. Does **`top` point to the head of the list** so neither insertion nor removal has to find the preceding node?
3. Are the **empty and `size` invariants** preserved after every operation?
4. Is **a new node prepared before updating `top`**, especially when allocation can fail?
5. Does **`pop` handle underflow** and avoid accessing nodes after freeing?
6. Is **data ownership** clearly separated from node ownership?
7. Have **allocation/deallocation overhead, per-node memory, and cache locality** been weighed against a dynamic array?
8. Is **concurrent access** either disallowed, locked, or handled by a suitable thread-safe structure?
9. Have **boundary cases**—empty, one element, many elements, allocation failure, repeated `clear`—been tested?

## 19. Summary

**A singly linked list stack** is a clean LIFO implementation: each node stores `value` and `next`, while the stack holds a **`top`** reference to the head node. `push` prepends a new node before `top`; `pop` detaches the current node and advances `top` to `next`. Given a valid `top`, **both operations update a constant number of links**, typically analyzed as **`O(1)` per operation**.

The trade-offs of a linked representation are **per-node pointers and allocations**, generally poorer memory locality than contiguous storage, and node-lifetime management responsibilities. A dynamic-array stack has **amortized `O(1)`** `push` and often leverages cache well; a linked stack avoids relocating all elements during growth. Choosing between them should rest on **LIFO invariants, access patterns, memory cost, latency, and the implementation language**, rather than a single Big-O symbol.

Mastering `top` link manipulation also opens the door to many practical algorithms: **bracket checking, expression parsing, undo history, and depth-first graph traversal**. What matters most is not merely writing `push/pop`, but **preserving LIFO order, link invariants, deallocation responsibilities, and error contracts** across every case.
