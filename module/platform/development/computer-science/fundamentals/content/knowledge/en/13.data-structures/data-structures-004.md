# Stacks and Last-In, First-Out Processing

When a learner clicks **Undo** after making several edits to a note, the change to restore is usually the **most recent change**, not the first one. When a program parses an expression with nested parentheses, the next closing bracket must match the **most recently opened unclosed bracket**. When a function calls another function, execution must return to the **most recent pending call**.

These scenarios share a single principle: **Last In, First Out (LIFO)**. The data structure embodying that principle is the **stack**.

This lesson, belonging to the *Data Structures* chapter of computer science fundamentals, moves from the abstract model, memory implementations, and complexity analysis to real-world problems: bracket matching, expression evaluation, graph traversal, call stacks, operation history, and stream processing. The goal is not merely knowing how to call `append()` and `pop()`, but understanding **why LIFO fits a problem, when it fails, and what invariants guarantee correctness**.

## 1. LIFO Intuition: The Last Element Added Is Processed First

Imagine a stack of trays in a cafeteria. You place a new tray **on top**, and the next person typically takes the **topmost tray**. Without lifting the trays above it, you cannot directly take a tray in the middle.

~~~text
Initial:           Push A:             Push B:             Pop:

  (empty)            +-----+             +-----+         take B out
                     |  A  |             |  B  |           +-----+
                     +-----+             +-----+           |  A  |
                                         |  A  |           +-----+
                                         +-----+

Order pushed: A, then B.
Order popped: B, then A.
~~~

**LIFO** describes the rule selecting the next element during stack operations. It does not mean earlier elements **will never** be processed: older elements are still popped after everything above them has been removed.

### 1.1. The Top of the Stack Is the Primary Access Point

With a standard stack, callers can:

- Place an element onto the **top**.
- Remove and return the element at the **top**.
- Inspect the element at the **top** without removing it.
- Check whether the stack is empty.

A stack **does not promise arbitrary access to the \(i\)-th element**. An implementation may use an array—which does support indexed access—yet the **abstract interface of a stack** intentionally restricts operations to preserve the LIFO discipline.

### 1.2. When Is LIFO a Natural Choice?

LIFO fits when:

1. The newest information must be resolved **before** older information.
2. One task arises **inside** another task and must finish before returning to the outer task.
3. Execution must **backtrack** to the most recent state.
4. **Unmatched markers** must be remembered in nested order.

These are properties of **processing order**, not a requirement that all data lie contiguously in RAM.

## 2. Specifying a Stack as an Abstract Data Type

An **Abstract Data Type (ADT)** defines **the operations and observable behavior**, without forcing a specific memory layout.

We represent a stack as a sequence:

\[
S=[x_0,x_1,\ldots,x_{k-1}],
\]

where \(x_0\) is the **bottom** element and \(x_{k-1}\) is the **top** element.

| Operation | Precondition | Postcondition / result |
| --- | --- | --- |
| `push(x)` | Space available if stack has fixed capacity | New stack is \([x_0,\ldots,x_{k-1},x]\). |
| `pop()` | Stack is non-empty | Returns \(x_{k-1}\), stack becomes \([x_0,\ldots,x_{k-2}]\). |
| `peek()` or `top()` | Stack is non-empty | Returns \(x_{k-1}\), **does not remove** element. |
| `is_empty()` | None | True when \(k=0\). |
| `size()` | None | Returns element count \(k\). |

A minimal interface need not include all of the methods above; for instance, some libraries provide only `push`, `pop`, and an emptiness check.

### 2.1. Rules for Handling an Empty Stack

If `pop()` or `peek()` is called on an empty stack, **there is no valid top element**. An API must specify one of these behaviors:

- Raise an exception or return an explicit error.
- Return a result type like `Option`/`Result` representing "no value."
- Use a sentinel convention, but only if the sentinel **cannot be confused** with valid data.

Avoid silently returning `0` or `None` if `0` or `None` itself is a valid storable element, because the caller cannot distinguish "empty" from a "valid value."

### 2.2. Fixed Capacity vs. Dynamic Capacity

A stack backed by a fixed-size array of capacity \(C\) can hold at most \(C\) elements. Calling `push` when \(C\) elements are already present triggers **stack overflow under the stack's capacity contract**.

A stack backed by a dynamic array or linked list can usually grow until resources run out. "Growable" **does not mean infinite**: applications still have memory limits, object limits, and allocation policies.

**Underflow** is attempting to remove an element from an empty stack; **overflow** in this context is exceeding permitted capacity. Both cases must be governed by an explicit API contract.

## 3. Tracing Operations to Understand State

Suppose initially \(S=[]\). Execute sequentially:

~~~text
push("A")
push("B")
push("C")
pop()
push("D")
peek()
pop()
pop()
~~~

| Step | Operation | Stack after op (bottom → top) | Returned value |
| ---: | --- | --- | --- |
| 0 | Start | `[]` | — |
| 1 | `push("A")` | `["A"]` | — |
| 2 | `push("B")` | `["A","B"]` | — |
| 3 | `push("C")` | `["A","B","C"]` | — |
| 4 | `pop()` | `["A","B"]` | `"C"` |
| 5 | `push("D")` | `["A","B","D"]` | — |
| 6 | `peek()` | `["A","B","D"]` | `"D"` |
| 7 | `pop()` | `["A","B"]` | `"D"` |
| 8 | `pop()` | `["A"]` | `"B"` |

At the end `"A"` remains on the stack. `peek()` does not mutate the stack, so `"D"` stays on top for the subsequent `pop()`.

### 3.1. A Quick Reasoning Check

If we execute `push(1)`, `push(2)`, `push(3)` with no interleaved `pop`, subsequent `pop` calls must return `3, 2, 1`.

However, if `pop` and `push` are interleaved, we must **trace the current state**, rather than reversing the entire history. For example:

~~~text
push(1), push(2), pop(), push(3), pop()
~~~

yields `2, 3`, not `3, 2`. LIFO applies to the **top at each point in time**.

## 4. Implementing a Stack with a Dynamic Array: Python `list`

In Python, `list` is backed by a dynamic array, making it convenient for implementing a stack:

- `append(x)` adds to the **end of the list**, chosen as the top.
- `pop()` with no index removes the element at the **end of the list**.
- `items[-1]` reads the last element without removing it.

~~~python
items = []

items.append("A")
items.append("B")

assert items[-1] == "B"
assert items.pop() == "B"
assert items.pop() == "A"
assert items == []
~~~

Simply agree that the **end of the `list` is the top**. Using `insert(0,x)` or `pop(0)` instead could preserve a LIFO rule in reverse, but shifting elements at the front typically costs \(O(n)\) on Python lists. `append` and `pop()` at the end are far better suited.

### 4.1. Encapsulating to Prevent Arbitrary Mutation

~~~python
from typing import Generic, TypeVar

T = TypeVar("T")


class Stack(Generic[T]):
    def __init__(self) -> None:
        self._items: list[T] = []

    def push(self, value: T) -> None:
        self._items.append(value)

    def pop(self) -> T:
        if not self._items:
            raise IndexError("pop from empty stack")
        return self._items.pop()

    def peek(self) -> T:
        if not self._items:
            raise IndexError("peek from empty stack")
        return self._items[-1]

    def is_empty(self) -> bool:
        return not self._items

    def __len__(self) -> int:
        return len(self._items)


s = Stack[int]()
s.push(7)
s.push(11)
assert len(s) == 2
assert s.peek() == 11
assert len(s) == 2
assert s.pop() == 11
assert s.pop() == 7
assert s.is_empty()
~~~

The `Stack` class exposes only operations belonging to the **LIFO contract**. The leading underscore in `_items` is a convention marking an implementation detail; it **is not a security mechanism** preventing external code from tampering.

### 4.2. Representation Invariant

At all times after a method completes:

\[
\text{top element of ADT}
=\text{last element of }\_items.
\]

Additionally, the logical element count equals `len(_items)`. Each `push` appends one element to the end; each `pop` removes the last element; `peek` leaves the list unchanged.

That is the **representation invariant** linking the abstract meaning of the stack to its in-memory storage.

## 5. Implementing a Stack with a Linked List

A stack can also use a **singly linked list**. The top of the stack is the **head node**. Each node stores a value and a reference to the node directly beneath it.

~~~text
top/head
   |
   v
+-----+------+    +-----+------+    +-----+------+
|  C  | next | -> |  B  | next | -> |  A  | None |
+-----+------+    +-----+------+    +-----+------+

pop(): remove node C; head becomes node B.
push(D): create node D pointing to old head, then set head=D.
~~~

### 5.1. Reference Python Code

~~~python
class _Node:
    __slots__ = ("value", "next")

    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node


class LinkedStack:
    def __init__(self):
        self._head = None
        self._size = 0

    def push(self, value):
        self._head = _Node(value, self._head)
        self._size += 1

    def pop(self):
        if self._head is None:
            raise IndexError("pop from empty stack")

        node = self._head
        self._head = node.next
        self._size -= 1
        return node.value

    def peek(self):
        if self._head is None:
            raise IndexError("peek from empty stack")
        return self._head.value

    def is_empty(self):
        return self._head is None

    def __len__(self):
        return self._size


s = LinkedStack()
s.push("A")
s.push("B")
assert s.peek() == "B"
assert s.pop() == "B"
assert s.pop() == "A"
assert len(s) == 0
~~~

Each `push` creates a new node and links it at the front; each `pop` advances `_head` to the next node. There is no need to traverse the list.

### 5.2. Dynamic Array or Linked List?

| Criterion | Dynamic array (`list`) | Singly linked list |
| --- | --- | --- |
| `push` at top | Usually \(O(1)\) **amortized** | \(O(1)\) for linking, assuming node allocation completes in constant cost |
| `pop` at top | Usually \(O(1)\) **amortized** | \(O(1)\) |
| `peek` | \(O(1)\) | \(O(1)\) |
| Extra memory per element | Contiguous reference array, may have spare capacity | Each node has link reference and object overhead |
| Memory locality | Usually better because reference slots are contiguous | Usually worse because nodes scatter in RAM |
| Allocation | Batch growth | Usually allocates a node on every `push` |
| Simplicity in Python | Very high | Higher code and node-management cost |

In idiomatic Python, `list` is a sensible choice for general stacks. Linked lists help illustrate data structure mechanics, but are not automatically faster because node objects add overhead and non-contiguous access.

### 5.3. A Stack Is Not Synonymous with One Storage Layout

The **stack ADT** specifies only operations and LIFO order. **Dynamic arrays** and **linked lists** are **representation** choices. Other implementations may use fixed buffers, custom buffers, or immutable persistent structures.

Separating the **abstract contract** from the **physical structure** allows swapping implementations without altering external callers of `push`, `pop`, `peek`.

## 6. Complexity and Memory Cost Analysis

Suppose the stack currently holds \(n\) elements, stored as **fixed-size references**, excluding deep work inside the elements themselves.

| Operation | Dynamic array | Linked list |
| --- | --- | --- |
| Check empty | \(\Theta(1)\) | \(\Theta(1)\) |
| Peek top | \(\Theta(1)\) | \(\Theta(1)\) |
| `push` | Usually \(O(1)\) amortized, occasional \(O(n)\) on growth | \(O(1)\) assuming \(O(1)\) node allocation |
| `pop` | Usually \(O(1)\) amortized, some calls may relate to capacity changes | \(O(1)\) |
| Copy whole stack | \(O(n)\) | \(O(n)\) if copying node by node |
| Traverse all elements | \(O(n)\) | \(O(n)\) |

These bounds refer to the **structural operation model**, not millisecond latency guarantees from an allocator or runtime under all conditions.

### 6.1. Why Does a Dynamic Array Have \(O(1)\) Amortized `push`?

Suppose a dynamic array's capacity grows by a factor near 2 when full. Most `push` calls write into an existing free slot. Occasionally a call must:

1. Allocate a larger array.
2. Copy existing references.
3. Add the new element.

Expanding from \(n\) elements can cost \(O(n)\), yet if capacities follow roughly \(1,2,4,8,\ldots\), total copied references across \(N\) additions is bounded by a geometric sum:

\[
1+2+4+\cdots < 2N.
\]

Hence total work across \(N\) additions is \(O(N)\), giving **\(O(1)\) amortized cost per push**. This argument applies to an **idealized geometric growth strategy**; specific libraries may use different factors and allocation policies.

### 6.2. Time and Space Are Different Functions

A stack holding \(n\) elements requires **\(O(n)\)** storage for references or nodes, even though each `push`/`pop` has constant operation cost. If `push` retains large objects no longer referenced elsewhere, overall application memory also depends on object sizes and lifetimes.

For a stack created inside an algorithm reading \(n\) characters, state the **auxiliary space of the algorithm**: it may be \(O(n)\) worst case, or \(O(d)\) in nesting depth \(d\) depending on the problem.

### 6.3. Do Not Confuse Amortized with Worst-Case

Amortized \(O(1)\) does not mean **every `push` has a constant time bound** if the dynamic array occasionally reallocates and copies.

In real-time systems with strict per-operation deadlines, check **worst-case** behavior, allocation policies, and potential blocking. A fixed-capacity stack may be preferable if inputs are bounded upfront and overflow is handled explicitly.

## 7. Example 1 — Checking Balanced Brackets

Consider a string containing only bracket characters `()`, `[]`, and `{}`. Goal: determine whether the brackets have **matching types, proper nesting order, and complete closures**.

~~~text
()         valid
([])       valid
{[()]}     valid
([)]       invalid
(()        invalid
())(       invalid
~~~

**Why use a stack?** Upon encountering a closing bracket, we must check the **most recently opened unclosed** bracket. That is precisely the element at the top of the stack.

### 7.1. Algorithm

1. Initialize an empty stack.
2. Read characters from left to right.
3. If it is an **opening** bracket, push it onto the stack.
4. If it is a **closing** bracket, the stack must be non-empty and its top must be the corresponding opening bracket; otherwise reject. If it matches, pop the top.
5. After reading the entire string, accept **only if the stack is empty**.

~~~python
PAIRS = {")": "(", "]": "[", "}": "{"}
OPENERS = set(PAIRS.values())


def balanced_brackets(text: str) -> bool:
    stack = []

    for char in text:
        if char in OPENERS:
            stack.append(char)
        elif char in PAIRS:
            if not stack:
                return False
            if stack.pop() != PAIRS[char]:
                return False
        else:
            raise ValueError("Only bracket characters are accepted")

    return not stack


assert balanced_brackets("") is True
assert balanced_brackets("({[]})") is True
assert balanced_brackets("([])") is True
assert balanced_brackets("([)]") is False
assert balanced_brackets("(()") is False
assert balanced_brackets("())(") is False
~~~

This specification treats the **empty string as valid** because no bracket remains unclosed. If a problem requires at least one bracket pair, add an input condition or corresponding postcondition.

### 7.2. Execution Trace

For `{[()]}`:

| Character read | Action | Stack (bottom → top) |
| --- | --- | --- |
| `{` | Push | `["{"]` |
| `[` | Push | `["{","["]` |
| `(` | Push | `["{","[","("]` |
| `)` | Matches `(`, pop | `["{","["]` |
| `]` | Matches `[`, pop | `["{"]` |
| `}` | Matches `{`, pop | `[]` |

At the end of the string, the stack is empty, so it is valid.

For `([)]`, upon reaching `)`, the top of the stack is `[`, not `(`, so the string is rejected immediately. Merely counting openers/closers **cannot** catch nesting errors like this.

## 8. Proving Correctness of the Bracket-Checking Algorithm

To prove the algorithm is correct for all valid strings in the chosen domain, we need an **invariant**:

> After processing a prefix without detecting an error, the stack holds **precisely the unmatched opening brackets of that prefix**, preserving their order of appearance from bottom to top. Hence the top is the most recently opened unclosed bracket.

### 8.1. Initialization

Before reading any character, the empty prefix has no unmatched opening brackets. The stack starts empty, so the invariant holds.

### 8.2. Maintenance

- On encountering an opening bracket: it has no closing match yet, so push it onto the top; the invariant holds.
- On encountering a closing bracket: under nested bracket rules, it **must** match the most recent unclosed opening bracket. If the stack is empty or the top has a different type, no valid completion exists for the prefix read so far, so rejecting is accurate. If it matches, popping removes the newly completed pair, preserving the invariant.

### 8.3. Termination

If the algorithm did not reject early, after reading the whole string:

- Stack empty: every opening bracket was matched in proper order, so the string is valid.
- Stack non-empty: unclosed opening brackets remain, so the string is invalid.

Each iteration processes exactly one character from a finite string, so the algorithm **terminates**. Combining the invariant and termination gives a total correctness proof over the defined input domain.

### 8.4. Cost Analysis

For a string of length \(n\), each character is examined once and causes at most one `push` or `pop`:

\[
T(n)=\Theta(n)
\]

under the model of \(O(1)\) character lookup, comparison, and stack operations.

Maximum auxiliary space equals the maximum number of **simultaneously unclosed opening brackets**, denoted \(d\):

\[
S(n)=O(d),\qquad 0\le d\le n.
\]

When a string consists of \(n\) opening brackets, the stack grows to \(n\) elements, so worst-case auxiliary memory is \(O(n)\).

### 8.5. Brackets in Real Source Code

In Python, JavaScript, or JSON code, brackets inside **string literals** or **comments** are not necessarily structural delimiters. For example, `print(")")` is a line of code with a closing parenthesis **inside a string literal**. The `balanced_brackets` function above intentionally accepts only **bracket characters**, so it is not a programming language parser.

A real parser typically uses a **lexical analysis** layer to separate code, strings, comments, and escape characters before checking structural brackets. A stack is a helpful component, not a replacement for the full syntax rules.

## 9. Example 2 — Evaluating Postfix Expressions with a Stack

In **infix** expressions, operators usually sit between two operands:

~~~text
(3 + 4) * 2
~~~

In **postfix expressions (Reverse Polish Notation, RPN)**, operators follow **after** their operands:

~~~text
3 4 + 2 *
~~~

Postfix expressions need no parentheses to express operator precedence, provided each operator and its operand count (arity) are clearly defined.

### 9.1. Evaluation Rules

Reading tokens from left to right:

1. Token is an **operand**: push its value onto the stack.
2. Token is a **binary operator**: pop the **right** operand first, then pop the **left** operand; compute `left op right` and push the result.
3. At the end of the sequence, the stack must hold **exactly one** element: that is the result.

For `3 4 + 2 *`:

| Token | Action | Stack (bottom → top) |
| --- | --- | --- |
| `3` | Push 3 | `[3]` |
| `4` | Push 4 | `[3,4]` |
| `+` | Pop 4, 3; push 7 | `[7]` |
| `2` | Push 2 | `[7,2]` |
| `*` | Pop 2, 7; push 14 | `[14]` |

The result is 14.

### 9.2. Python Implementation with Error Checking

~~~python
def evaluate_postfix(tokens: list[str]) -> float:
    """Evaluate a postfix expression of numbers and +, -, *, /.

    Tokens are pre-split; each operator requires two operands.
    """
    stack: list[float] = []

    for token in tokens:
        if token not in {"+", "-", "*", "/"}:
            try:
                stack.append(float(token))
            except ValueError as exc:
                raise ValueError(f"Invalid token: {token}") from exc
            continue

        if len(stack) < 2:
            raise ValueError("Missing operand")

        right = stack.pop()
        left = stack.pop()

        if token == "+":
            result = left + right
        elif token == "-":
            result = left - right
        elif token == "*":
            result = left * right
        else:
            if right == 0:
                raise ZeroDivisionError("Division by zero")
            result = left / right

        stack.append(result)

    if len(stack) != 1:
        raise ValueError("Invalid postfix expression")
    return stack[0]


assert evaluate_postfix(["3", "4", "+", "2", "*"]) == 14.0
assert evaluate_postfix(["10", "2", "3", "*", "-"]) == 4.0
assert evaluate_postfix(["8", "2", "/"]) == 4.0
~~~

This snippet uses `float` to keep the illustration simple. For problems needing **exact integers**, **Decimal**, or expressions with very large numbers, choose appropriate numeric types and rounding rules. Infinity, NaN, overflow, and exponentiation require separate specifications.

### 9.3. Operand Pop Order Must Not Be Reversed

For `10 3 -`, we must compute:

\[
10-3=7,
\]

not \(3-10=-7\). The first popped element is the **right operand**. For subtraction and division, swapping the order yields the wrong answer.

### 9.4. Why Check the Final Element Count?

The expression `3 4` lacks an operator to combine the two values. If the function simply returned `stack[-1]`, it would silently ignore `3` and accept an invalid expression.

Conversely, `3 +` lacks two operands and must be rejected. **Stack underflow** during expression evaluation is not just an implementation bug, but also signals **syntactically invalid input**.

### 9.5. Cost

For \(n\) tokens with \(O(1)\) arithmetic operations, each token is read once; each operand is pushed and can be popped once. Therefore:

\[
T(n)=O(n),\qquad S(n)=O(n).
\]

In a valid expression of length \(n\) with bounded-cost operations, evaluation time is typically \(\Theta(n)\). Actual space depends on the **number of pending intermediate results**; stack size cannot exceed the number of tokens read.

## 10. Operator Stacks and Infix-to-Postfix Conversion

Stacks are also useful when **resolving operator precedence**.

Example:

~~~text
3 + 4 * 2
~~~

Because multiplication has higher precedence than addition, the postfix form is:

~~~text
3 4 2 * +
~~~

The idea behind the **shunting-yard** algorithm:

- Send operands directly to the output list.
- Hold **operators not yet emitted** on a stack.
- When encountering a new operator, pop operators from the top whose precedence dictates they must execute first (also accounting for left/right associativity).
- On `(`, push it as a marker; on `)`, pop operators until reaching the matching opening marker.
- At the end, emit remaining operators in pop order.

### 10.1. An Execution Trace

| Token | Postfix output | Operator stack (bottom → top) |
| --- | --- | --- |
| `3` | `3` | `[]` |
| `+` | `3` | `[+]` |
| `4` | `3 4` | `[+]` |
| `*` | `3 4` | `[+,*]` |
| `2` | `3 4 2` | `[+,*]` |
| End | `3 4 2 * +` | `[]` |

This is the core idea; a complete parser must also handle **unary operators**, negative signs before numbers, function calls, commas, invalid tokens, and precedence/associativity of each operator.

The stack arises because newer operators **can affect when older operators complete**, and parenthesized contexts must be resolved **from the inside out**.

## 11. Example 3 — Depth-First Graph Traversal with a Stack

In **Depth-First Search (DFS)**, we prioritize exploring one branch deeply before backtracking to alternative choices. This closely mirrors LIFO: newly discovered vertices are pushed onto the stack and processed before vertices waiting longer.

Consider the directed graph:

~~~text
A --> B --> D
|           ^
v           |
C ----------+
~~~

We can use an explicit stack to traverse vertices reachable from `A`.

### 11.1. Traversal with a Stack and Visited Set

~~~python
def dfs_reachable(graph: dict[str, list[str]], start: str):
    """Return a visit order of vertices reachable from start.

    Assumes: finite graph, adjacency lists consistently defined.
    """
    visited = set()
    stack = [start]
    order = []

    while stack:
        vertex = stack.pop()
        if vertex in visited:
            continue

        visited.add(vertex)
        order.append(vertex)

        # Reverse when pushing so with this adjacency list, the leftmost
        # neighbor is usually popped first on the next iteration.
        stack.extend(reversed(graph.get(vertex, [])))

    return order


graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D"],
    "D": [],
}

assert dfs_reachable(graph, "A") == ["A", "B", "D", "C"]
~~~

### 11.2. Role of `visited`

A graph may contain a cycle `A → B → A`. Without tracking visited vertices, the algorithm could push the same vertices onto the stack endlessly and **never terminate**.

In the version above, a vertex can be **pushed multiple times** via multiple edges, yet its adjacency list body executes **at most once per vertex** because `visited` is checked after `pop`.

On a finite graph, each vertex is processed at most once, and each edge of a processed vertex is scanned once to push its target. The number of pushes is finite, so the loop terminates.

### 11.3. Cost Analysis

Let \(|V|\) be the number of vertices and \(|E|\) the number of edges, represented via **adjacency lists** with expected \(O(1)\) hash-set checks.

- Each vertex's adjacency list is processed at most once.
- Each edge of processed vertices triggers at most one push.
- Pops never exceed pushes.

Therefore:

\[
T=O(|V|+|E|).
\]

In the **mark-on-pop** version, the stack may hold multiple duplicates of the same vertex, so pending items can reach \(O(|V|+|E|)\) in the worst case; `visited` and `order` take \(O(|V|)\) memory. Total auxiliary space is thus upper-bounded by \(O(|V|+|E|)\).

A **mark-on-push** variant keeps pending vertices at \(O(|V|)\), though visit order and traversal tree shape can differ from recursive DFS on some graphs with cross edges. Choose the variant based on **what the specification requires**: reachability only, visit order, or exact entry/exit timestamps for edge classification.

### 11.4. Comparison with BFS

**Breadth-First Search (BFS)** prioritizes vertices by distance layer, so it typically uses a **FIFO (First In, First Out) queue**, not a LIFO stack.

| Aspect | DFS — stack | BFS — queue |
| --- | --- | --- |
| Next element taken | **Most recently** added element | **Longest-waiting** element |
| Exploration direction | Deep along one branch first | Layer by layer |
| Fewest-edge path in unweighted graph | Not automatically guaranteed | Guaranteed by standard BFS |
| Underlying structure | Stack or recursion call stack | Queue / deque |

Replacing a stack with a queue produces a **different algorithm**, not just a variable rename.

## 12. The Call Stack and Recursion

When one function calls another, the execution environment usually must save the **context needed to return after the child call finishes**. A common model is the **call stack**.

Each **stack frame** may store information such as return address, local variables, parameters, or call management data, depending on the language, runtime, and optimizations.

### 12.1. Factorial Example

~~~python
def factorial(n: int) -> int:
    if n < 0:
        raise ValueError("n must be a non-negative integer")
    if n == 0:
        return 1
    return n * factorial(n - 1)


assert factorial(0) == 1
assert factorial(4) == 24
~~~

For `factorial(4)`, we can visualize:

~~~text
Descending calls:
factorial(4) waiting for 4 * factorial(3)
  factorial(3) waiting for 3 * factorial(2)
    factorial(2) waiting for 2 * factorial(1)
      factorial(1) waiting for 1 * factorial(0)
        factorial(0) returns 1

Unwinding (Last In, First Out):
      factorial(1) returns 1
    factorial(2) returns 2
  factorial(3) returns 6
factorial(4) returns 24
~~~

`factorial(0)` entered last yet finishes first; afterward pending caller frames resolve in turn. This is the natural LIFO relationship of nested calls.

### 12.2. Termination and Memory Cost

The decreasing measure for recursion is \(V=n\). For \(n>0\), the child call receives \(n-1<n\), eventually reaching the base case \(n=0\). That proves **termination** in the non-negative integer model.

For finite \(n\), call depth is \(\Theta(n)\); under a model with \(O(1)\) control info per frame, stack space is \(O(n)\). However, when computing with arbitrarily large integers in practice, **intermediate values** can occupy many bits, so total memory and arithmetic time do not depend solely on frame count.

Python has a **recursion depth limit**. A mathematical algorithm guaranteed to terminate in finitely many steps can still raise `RecursionError` before reaching its base case if nested too deeply. A termination proof **does not guarantee successful execution for every input on a finite runtime**.

### 12.3. Converting Recursion to an Explicit Stack

For certain algorithms like DFS, the call stack can be replaced by a manually managed stack. This:

- Gives control over how pending state is stored and processed.
- Can avoid runtime call-depth limits.
- Does not automatically reduce total work or memory to \(O(1)\).

If a recursive algorithm must perform an action **after a child call returns**, the iterative version must store enough state to track **which phase of the frame** it is in; simply pushing a list of nodes does not always reproduce the exact behavior.

## 13. Example 4 — Undo and Redo Using Two Stacks

In a learning content editor, we often want:

- **Undo:** revert to the state immediately prior to the latest change.
- **Redo:** reapply the most recently undone operation.

The simplest model uses **two stacks**:

1. `undo_stack` holds states **before each edit**.
2. `redo_stack` holds states available to **redo**.

### 13.1. Transition Rules

On a new edit:

- Push current state onto `undo_stack`.
- Apply the edit to become the new current state.
- **Clear `redo_stack`**, because the old redo branch is no longer valid.

On Undo:

- If `undo_stack` is empty, nothing to undo.
- Push current state onto `redo_stack`.
- Pop the previous state from `undo_stack` as the new current state.

On Redo, perform the reverse between the two stacks.

### 13.2. Python Code

~~~python
class EditorHistory:
    def __init__(self, initial_text=""):
        self.current = initial_text
        self.undo_stack = []
        self.redo_stack = []

    def edit(self, new_text):
        self.undo_stack.append(self.current)
        self.current = new_text
        self.redo_stack.clear()

    def undo(self):
        if not self.undo_stack:
            return False
        self.redo_stack.append(self.current)
        self.current = self.undo_stack.pop()
        return True

    def redo(self):
        if not self.redo_stack:
            return False
        self.undo_stack.append(self.current)
        self.current = self.redo_stack.pop()
        return True


editor = EditorHistory("A")
editor.edit("AB")
editor.edit("ABC")

assert editor.undo() is True
assert editor.current == "AB"
assert editor.undo() is True
assert editor.current == "A"

assert editor.redo() is True
assert editor.current == "AB"

editor.edit("AX")
assert editor.redo() is False
~~~

Here the state is an **immutable string**, so saving references to older strings preserves previous versions. If `current` is a **mutable** list or dictionary, simply pushing the same reference onto history allows subsequent mutations to corrupt history; store an **independent snapshot**, inverse operations, or use immutable structures.

### 13.3. History Cost and Limits

Saving the **entire document** on every edit can consume huge memory if documents are large and edits are frequent. Production applications may use:

- **Inverse commands** instead of full copies.
- **Patches / diffs** of changes.
- **Periodic snapshots** plus an operation log.
- **Undo depth limits** or history pruning policies.

`push`/`pop` remain fast, yet **the cost of storing each element** can be enormous. System analysis must not equate "O(1) stack operation" with "O(1) storage of an entire document."

### 13.4. Browser History Is Not Necessarily Two Pure Stacks

**Back / Forward** actions look like two stacks, yet real browsers also involve history replacement, redirects, caching, tab history, and document lifecycles. The two-stack model is a **useful learning abstraction**, not a claim that every browser is implemented exactly like the Undo/Redo snippet.

## 14. Example 5 — Monotonic Stack and Next Greater Element

A data analytics app has a sequence of numbers:

~~~text
[2, 1, 2, 4, 3]
~~~

For each position \(i\), find the **value of the first element to the right** that is **strictly greater** than \(a_i\). If none exists, return \(-1\).

Result:

~~~text
Input:   [ 2,  1,  2,  4,  3]
Output:  [ 4,  2,  4, -1, -1]
~~~

Scanning all subsequent positions at each index could take \(O(n^2)\) worst-case time.

### 14.1. Monotonic Stack Idea

Scan left to right, maintaining a stack of **indices whose next greater element to the right has not yet been found**.

Upon encountering a new value \(x\):

- While the stack is non-empty and its top index has value **strictly less than** \(x\), pop that index. \(x\) is the nearest greater element to the right of the popped index.
- Then push the current index, since no elements to its right have been read yet.

The values corresponding to remaining indices on the stack are **non-increasing** from bottom to top. This is a **monotonically decreasing (non-increasing) stack** by value.

~~~python
def next_greater_to_right(values: list[int]) -> list[int]:
    result = [-1] * len(values)
    stack = []  # Stores indices not yet resolved

    for i, value in enumerate(values):
        while stack and values[stack[-1]] < value:
            previous_index = stack.pop()
            result[previous_index] = value
        stack.append(i)

    return result


assert next_greater_to_right([2, 1, 2, 4, 3]) == [
    4, 2, 4, -1, -1
]
assert next_greater_to_right([5, 5, 1]) == [-1, -1, -1]
assert next_greater_to_right([]) == []
~~~

### 14.2. Why Is the Condition `<` Rather Than `<=`?

The specification asks for a **strictly greater** element. If a new value **equals** a waiting element, it is not the answer. Using `<=` in the `while` loop would find **greater than or equal to**, a different problem.

### 14.3. Why Is the Algorithm Correct?

While index \(i\) remains unpopped on the stack, none of the scanned elements to its right **exceeded** \(a_i\); otherwise the first qualifying one would have popped it.

When a value at \(j>i\) is large enough to pop \(i\), it is the first such position to the right because we scan sequentially from left to right. Thus the value assigned to \(i\) is correct.

Any indices remaining on the stack after the scan ends have no greater element to their right, so leaving \(-1\) is right.

### 14.4. Why Is It Still \(O(n)\) Despite a `while` Inside a `for`?

Each index is:

- **Pushed exactly once.**
- **Popped at most once.**

Across the entire algorithm, there are \(n\) pushes and **at most \(n\) pops**. Therefore, even though one outer iteration may perform many pops, **total pops across all outer iterations** is \(O(n)\).

Thus:

\[
T(n)=O(n),\qquad S(n)=O(n).
\]

This is a classic example of **amortized analysis**: do not see two nested loops and assume \(O(n^2)\) when each element can be removed only once.

Applications of monotonic stacks include **next warmer day**, **stock span / nearest qualifying price**, **largest rectangle in a histogram**, and many nearest-element sequence queries.

## 15. Stacks and Backtracking: Storing Unresolved Choices

In multi-branch problems, we can:

1. Choose an option.
2. Explore the consequences of that option deeply.
3. If the current branch fails, return to the **most recent untried choice**.

That is the essence of **backtracking**. A stack can store:

- Current position under consideration.
- Untried choices remaining.
- State to restore when backtracking.

### 15.1. Maze Pathfinding

~~~text
START -- A -- B -- dead end
          \
           C -- GOAL
~~~

If the algorithm picks `B` first, upon hitting a dead end it must return to `A` to try branch `C`. A stack storing the context "at A, choice C remains" returns to the most recent branch point.

### 15.2. Difference from Graph DFS `visited`

In backtracking that enumerates **all simple paths** or **all configurations**, we often must **unmark a choice upon backtracking** so it can appear in another solution.

In graph DFS finding **reachable vertices**, a global `visited` set is typically retained to avoid processing the same vertex multiple times. Never copy one problem's `visited` mechanism into another without checking **what may be reused across solution branches**.

### 15.3. Cost Can Grow Very Rapidly

A stack organizes branch order, yet **does not inherently reduce the number of branches to try**. A problem with \(b\) choices per level and depth \(d\) can have up to \(b^d\) branches in the search tree.

Backtracking time can be **exponential** even though every push/pop is \(O(1)\). Pruning, constraints, and branch ordering govern overall performance.

## 16. Stacks in OS Memory and Networking

The word *stack* appears in several fields, not always denoting the same abstract structure.

### 16.1. Call Stack and Stack Memory

In many systems, each thread has a **call stack region** managing function calls. This region has a size limit and is governed by calling conventions, memory guard pages, allocation rules, and runtime optimizations.

**Stack overflow from deep recursion** differs from **ADT stack overflow when a fixed array fills**, though both involve storage limits under a stack discipline. Furthermore, local variables are not always forced onto physical stack memory: compilers can optimize, keep values in registers, or allocate elsewhere.

### 16.2. The Network Stack Is Not Simply LIFO

The term **network stack** usually refers to a **protocol stack** of layers such as IP, TCP, HTTP, etc. Here *stack* describes **layered protocol functions**, not that packets are always processed in ADT LIFO order.

When designing a network application, distinguish:

- **Protocol stack:** layered organization of protocol responsibilities.
- **Call stack:** function call contexts during packet handling.
- **ADT stack:** a LIFO structure used internally for a specific algorithm.

### 16.3. Events, Tracing, and Error Handling

A **stack trace** is a snapshot of call frames at the moment of an error, showing the chain of calls that reached a function. It is not a log of **every push/pop operation** ever executed in the system.

In an event handler, if requests should be served **in arrival order**, a FIFO queue is usually right rather than a stack. Using a stack for incoming requests can starve older requests indefinitely while newer ones keep arriving on top.

**Choosing a data structure means choosing an ordering policy**, not merely picking a fast operation.

## 17. Safety When Using Stacks in Real Programs

### 17.1. Not Automatically Thread-Safe

A stack shared across threads can suffer **race conditions** if operations like "check non-empty then pop" are not synchronized atomically.

~~~text
Thread A: checks stack is non-empty
Thread B: pops last element
Thread A: pop -> stack is now empty
~~~

Even if a single operation is implemented atomically by a runtime in one specific scenario, a **sequence of two operations** may still not be atomic.

For multi-threaded applications, use locks, concurrent data structures, or an atomic `try_pop` interface. Never rely on interpreter quirks, the GIL, or scheduling luck for correctness across runtimes.

### 17.2. Checking Depth Limits

When a stack processes untrusted input, a string of millions of opening brackets can grow the stack to \(O(n)\), consuming large memory. Consider:

- Limiting input length.
- Limiting **nesting depth** per specification.
- Stopping and reporting an error when exceeded.
- Avoiding deep recursion that risks crashing the call stack.

For example, a parser may allow at most depth \(D\). Once pushing would exceed \(D\), it returns a "depth exceeded" error. Auxiliary space is then bounded by \(O(D)\) tied to a **published business limit**, instead of assuming all inputs are short.

### 17.3. Avoiding Retaining References Longer Than Needed

A stack holding large objects can prevent them from **being freed**, even when no longer needed elsewhere, because the stack retains references. When finished, pop or clear the stack according to proper lifetimes.

In Undo/Redo applications, storing too many snapshots can also cause unbounded RAM growth. History limits and compression/diffs can matter more than optimizing `push`/`pop`.

### 17.4. Error Contracts Must Be Explicit

Never call a `pop` API on a stack assuming input will always be valid. With user data:

- Validate before popping.
- Define exceptions/errors returned.
- Keep state consistent if an operation fails.
- Do not silently skip malformed tokens in parsers or expression evaluators.

A data structure can be correct while its **usage** is buggy if preconditions are ignored.

## 18. Testing and Proving the Stack Contract

### 18.1. Properties to Test

| Property | How to test |
| --- | --- |
| LIFO | Push \(a\), push \(b\); pops must return \(b\) then \(a\). |
| Peek non-destructive | Before and after `peek`, size is unchanged. |
| Accurate size | Each push increments by 1; each valid pop decrements by 1. |
| Empty state | After popping everything, `is_empty()` must be true. |
| Underflow | `pop` and `peek` on empty stack follow contract. |
| Data preservation | Pop returns the exact pushed element without altering contents. |
| Duplicate support | Pushing two equal values still stores two **occurrences**. |
| Value independence | `0`, `None`, or empty string are valid elements if type/API allows. |

### 18.2. A Simple Test

~~~python
s = Stack[object]()

assert s.is_empty()
s.push(None)
s.push(0)
s.push("")

assert len(s) == 3
assert s.peek() == ""
assert len(s) == 3
assert s.pop() == ""
assert s.pop() == 0
assert s.pop() is None
assert s.is_empty()

try:
    s.pop()
    raise AssertionError("Must raise error when popping from empty stack")
except IndexError:
    pass
~~~

This test illustrates that **`None` can be validly pushed**; thus a `pop` method returning `None` to signal "empty stack" without an extra result type creates ambiguity.

### 18.3. Representation Invariant and Correctness

For array-backed `Stack`:

\[
|\text{stack}|=\operatorname{len}(\_items),
\quad
\operatorname{top}(S)=\_items[-1]\quad\text{when non-empty}.
\]

- **Base:** a new stack is empty; invariant holds.
- **Push:** new element is appended at the end, becoming the top; size increases by 1.
- **Pop:** last element is removed and returned; size decreases by 1.
- **Peek:** returns last element without altering representation.

Every valid operation sequence preserves LIFO. That is a **correctness proof of the interface**, independent of whether the stack is used for brackets, DFS, or Undo.

### 18.4. Application Testing Differs from ADT Testing

A stack can obey LIFO properly while the **algorithm using it is still wrong**. For example:

- A parser pops an opener without checking bracket type.
- A postfix evaluator reverses the two operands of subtraction.
- DFS omits `visited` on a cyclic graph.
- Undo shares one mutable object instead of snapshots.

Test at both layers: **the data structure satisfies its contract**, and **the algorithm using it satisfies the business specification**.

## 19. How to Recognize Whether a Problem Should Use a Stack

Ask yourself:

**Question 1 — Which task should be resolved first?** If it is the **most recently created task**, LIFO may fit. If it is the longest-waiting task, a queue usually fits better.

**Question 2 — Is there a nested relationship?** Open–close pairs, function calls, subtasks inside outer tasks, or backtracking all suggest a stack.

**Question 3 — Is middle access needed?** If frequently searching, deleting, or updating arbitrary elements, a pure stack is too restrictive.

**Question 4 — Must full history be kept or only unresolved items?** Undo may need snapshots. Bracket checking only needs unclosed openers. Next-greater only needs **indices still awaiting an answer**.

**Question 5 — Can elements repeat or have distinct identities?** Pushing the same value twice creates **two occurrences**. To distinguish tasks, store **IDs and states** rather than bare label strings.

**Question 6 — How large can inputs grow?** Assess max stack depth, overflow policy, and memory impact.

**Question 7 — Are there multiple threads or machines?** Single-process LIFO does not guarantee distributed ordering, atomicity, fairness, or exactly-once delivery.

### 19.1. Quick Selection Table

| Problem | Suitable structure | Reason |
| --- | --- | --- |
| Balanced nested brackets | Stack | Closing bracket matches most recent unclosed opener. |
| Postfix expression evaluation | Stack | Operators consume most recent operands/intermediate results. |
| DFS, deep branch traversal | Stack or recursion | Prioritizes newly discovered branches. |
| Multi-step undo | One or two stacks | Restores latest operation, manages redo. |
| Next greater element | Monotonic stack | Tracks unresolved positions, eliminating each at most once. |
| Process requests by arrival order | FIFO queue | Serves earliest arriving requests first. |
| Fewest-edge path in unweighted graph | Queue (BFS) | Traverses by distance layer. |
| Key-based element lookup | Hash map or search tree | Stacks do not support random lookup by key. |
| Priority queue by importance | Priority queue / heap | Selects by priority, not push time. |

## 20. Guided Practice Exercises

### Exercise 1 — Tracing LIFO

**Problem:** Starting from an empty stack, run `push(5)`, `push(8)`, `pop()`, `push(3)`, `peek()`, `pop()`. What do the two pops return, and what remains on the stack?

**Hint:** After two pushes: `[5,8]`; first pop returns 8, leaving `[5]`; push 3 gives `[5,3]`; peek returns 3 without removing; second pop returns 3, leaving `[5]`.

### Exercise 2 — LIFO or FIFO?

**Problem:** A system must handle requests strictly in customer arrival order. Should it use a stack?

**Hint:** No, if the goal is serving in arrival order. A stack picks the newest request first; older requests may starve. A FIFO queue is the direct model.

### Exercise 3 — Underflow

**Problem:** On an empty stack, why can `pop()` not simply return `None` without extra conventions?

**Hint:** If the stack permits pushing `None` itself as a valid element, callers cannot distinguish "popped None" from "empty stack." Use an exception or a result type separating values from errors.

### Exercise 4 — Bracket Validation

**Problem:** Classify `{[()]}`, `([)]`, `{[]}()`, `((]`.

**Hint:** `{[()]}` and `{[]}()` are valid. `([)]` fails when `)` sees top `[`; `((]` fails because `]` does not match nearest `(`. Counting total openers/closers is insufficient.

### Exercise 5 — Proving Bracket Validation

**Problem:** State an invariant for the loop using a stack to check balanced brackets.

**Hint:** After any prefix with no error detected, the stack holds from bottom to top **precisely the unclosed opening brackets**. Any closing bracket must match the top because it is the most recent unclosed opener.

### Exercise 6 — Postfix Evaluation

**Problem:** Evaluate `8 2 / 3 1 - *`.

**Hint:** `8 2 /` gives 4; `3 1 -` gives 2; `4 2 *` gives 8. Result is 8. For division and subtraction, remember to pop the **right operand first**, then the left operand.

### Exercise 7 — Invalid Postfix Expressions

**Problem:** Why are `5 6` and `5 +` both invalid in an evaluator supporting only binary operators?

**Hint:** `5 6` leaves two elements at the end with no operator combining them. `5 +` has only one operand when encountering `+`, causing underflow. Valid inputs must finish with **exactly one** result.

### Exercise 8 — Dynamic Array Complexity

**Problem:** Why is `push` on a dynamic-array-backed stack described as \(O(1)\) amortized while occasionally taking \(O(n)\)?

**Hint:** Most pushes write into an available slot. When full, a larger buffer is allocated and \(n\) old references are copied. If capacity grows geometrically, total copies across \(N\) pushes remain \(O(N)\), yielding \(O(1)\) amortized cost.

### Exercise 9 — Cyclic DFS

**Problem:** A graph has edges `A→B` and `B→A`. If a stack traverses neighbors without checking visited status, what can happen?

**Hint:** The program can endlessly push A, then B, then A, ... without terminating. A `visited` mechanism or exploration-state tracking per spec is required to avoid infinite work on cycles.

### Exercise 10 — Undo and Mutable Objects

**Problem:** Why can `undo_stack.append(current_dict)` followed by mutating `current_dict["title"]` in place break Undo?

**Hint:** The stack stores a **reference to the same mutated dict**, not an independent snapshot. Upon popping, its contents have already changed. Use proper copies, immutable objects, diffs, or inverse commands.

### Exercise 11 — Monotonic Stack

**Problem:** For `[3,1,4,2]`, find the nearest strictly greater element to the right of each position.

**Hint:** Result `[4,4,-1,-1]`. The stack holds unresolved indices. Upon seeing 4, pop positions with smaller values (1 then 3) and assign result 4.

### Exercise 12 — Why Is Next-Greater Linear?

**Problem:** The next-greater algorithm has a `while` loop inside a `for` loop. Why is total time still \(O(n)\)?

**Hint:** Each index is **pushed exactly once** and **popped at most once**. Total pushes/pops never exceed \(2n\), so even if one outer step pops many items, overall cost remains linear in the constant-time operation model.

### Exercise 13 — Call Stack

**Problem:** When computing `factorial(4)` recursively, which call finishes first and why?

**Hint:** `factorial(0)` hits the base case first and returns 1. Then `factorial(1)`, `factorial(2)`, `factorial(3)`, and `factorial(4)` return in turn because call frames finish **from the inside out** per LIFO.

### Exercise 14 — Choosing the Right Model

**Problem:** A service must process high-priority tasks first, yet prevent low-priority tasks from waiting forever. Is a single LIFO stack enough?

**Hint:** Not enough. LIFO does not define priority and can starve older tasks. A priority queue with fairness policies (*aging*, quotas, or tiering) may be needed depending on requirements.

## 21. Checklist for Applying Stacks in Algorithm Design

~~~text
[ ] The problem truly requires LIFO order, not FIFO or priority.
[ ] I know what information the "top" element represents.
[ ] I have defined exact push, pop, and peek operations.
[ ] I have rules for pop/peek on an empty stack.
[ ] If the stack has fixed capacity, I handle overflow.
[ ] I separated the stack ADT from its array/node representation.
[ ] I stated an invariant for pending data in the stack.
[ ] I handled all branches, including empty input and duplicates.
[ ] I preserved operand order in postfix evaluation.
[ ] I included visited or progress tracking in graph traversal.
[ ] I accounted for push/pop costs and maximum stack size.
[ ] I did not confuse amortized cost with per-operation worst-case bounds.
[ ] I checked aliasing if storing snapshots or mutable objects.
[ ] I did not assume the stack is automatically thread-safe.
[ ] I checked memory limits and recursion depth.
[ ] I know when a queue, heap, map, or another structure is better.
~~~

**Conclusion:** A **stack** is an abstract data type providing **Last-In, First-Out (LIFO)** ordering through the core operations `push`, `pop`, and `peek`. Stacks can be implemented with dynamic arrays, linked lists, or other representations, as long as observable behavior honors the contract.

In bracket matching, expression evaluation, graph traversal, backtracking, call-context management, and undo history, a stack retains **the exact most recent information needed for processing or restoration**. Understanding **invariants, operation ordering, memory bounds, and amortized costs** enables using this structure accurately rather than merely calling a library method. When connecting to operating systems, networks, and databases, the decisive question remains: **does LIFO ordering genuinely match the system's processing rules and specification?**
