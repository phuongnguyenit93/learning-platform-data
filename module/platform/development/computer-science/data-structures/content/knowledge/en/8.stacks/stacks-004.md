# Overflow, Underflow, and Choosing Error-Handling Policies

A *stack* follows the **Last In, First Out (LIFO)** principle. This principle is easy to grasp when a stack holds a few elements, but implementing it correctly also requires defining behavior at two boundaries: **removing data when the stack is empty** (*underflow*) and **adding data when no capacity remains** (*overflow*). Without specifying these cases upfront, the same program may sometimes throw an exception, sometimes return an ambiguous value, or silently lose data.

This lesson belongs to the **Stacks** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, emphasizing **invariants, operations, and time/space complexity** when selecting an appropriate structure. Here, we analyze how to specify errors at stack boundaries, choose handling policies for each problem, and verify that **the stack remains valid after both successful and failed operations**.

## 1. First, Define the Stack's Contract

A stack has the basic operations:

| Operation | Meaning | Usual condition |
| --- | --- | --- |
| `push(x)` | Place `x` on top | Succeeds if capacity remains or more space can be allocated |
| `pop()` | Retrieve and remove the top element | Stack is non-empty |
| `peek()` / `top()` | Read the top element without removing it from the stack | Stack is non-empty |
| `is_empty()` | Check whether the stack is empty | Always callable |
| `size()` | Count current elements | Always callable |
| `is_full()` | Check whether it is full | Only clearly meaningful when a finite capacity is specified |

A **behavioral specification (*contract*)** must state the preconditions, postconditions, and error outcomes. For example:

- If `push(x)` succeeds, `size` increases by exactly `1`, `x` becomes the new top, and the order of previous elements does not change.
- If `pop()` succeeds, it returns the former top element, `size` decreases by exactly `1`, and the element beneath it becomes the new top.
- If `peek()` succeeds, it returns or allows inspecting the top **without modifying** the stack.
- If an operation cannot be performed, the error policy must define **how the error is reported and the resulting stack state**.

In applications that may store `None`, `null`, `0`, `false`, or an empty string as valid data, **do not use those values to represent an error without a mechanism to distinguish them**.

### 1.1. Viewing the Stack as a Sequence

Suppose from bottom to top, the stack holds the sequence `S = [A, B, C]`:

```text
        TOP
         ▼
       ┌───┐
       │ C │  ← element popped first
       ├───┤
       │ B │
       ├───┤
       │ A │
       └───┘
       BOTTOM
```

Correct operations must guarantee:

```text
push(D): [A, B, C]  → [A, B, C, D]
pop():  [A, B, C]  → [A, B]       returns C
peek(): [A, B, C]  → [A, B, C]    returns C
```

The **LIFO invariant** does not permit arbitrarily removing elements from the middle or dropping old elements when full while still calling it a standard stack operation.

## 2. Invariants of a Fixed-Array Stack

For a stack with capacity `C` elements, using array `data[0..C-1]` and variable `n` representing the **current number of elements**. We choose the convention where `n` is also the **index of the next free slot**:

\[
0 \le n \le C.
\]

- When **empty**: `n = 0`; no valid top index exists.
- When **non-empty**: the top sits at `data[n-1]`.
- When **full**: `n = C`; no valid slot remains to write `data[n]`.
- Slots `data[0] ... data[n-1]` hold the logical elements in bottom-to-top order; remaining slots **do not logically belong to the stack**.

For `C = 3`:

```text
Empty (n=0)             One element (n=1)       Full (n=3)
┌───┬───┬───┐           ┌───┬───┬───┐           ┌───┬───┬───┐
│ _ │ _ │ _ │           │ A │ _ │ _ │           │ A │ B │ C │
└───┴───┴───┘           └───┴───┴───┘           └───┴───┴───┘
  n=0                     n=1                     n=3
                                                     ↑
                                               top at n-1=2
```

**Do not confuse the two common conventions for `top`:**

1. `top` is the **index of the top element**: when empty `top = -1`; when full `top = C-1`.
2. `top` is the **index of the next free slot** (equal to `size`): when empty `top = 0`; when full `top = C`.

Both conventions are valid, but you **must apply one consistently** across `push`, `pop`, `peek`, and full/empty checks. The rest of this lesson uses `n=size`.

### 2.1. Specification of `push` and `pop`

```text
push(x):
    if n == C:
        handle OVERFLOW per policy
        do not write data[n]
    else:
        data[n] = x
        n = n + 1

pop():
    if n == 0:
        handle UNDERFLOW per policy
        do not read data[-1] as top
    else:
        n = n - 1
        result = data[n]
        clear reference in data[n] if needed
        return result
```

In a sequential model, when reporting errors via exceptions or failure status, an easily verifiable contract is **not modifying the logical sequence of stack elements**. This is a good choice for most applications because the caller can handle the error without guessing how far the stack was mutated.

## 3. Underflow: Reading or Removing the Top When Empty

**Stack underflow** occurs when requesting `pop` or `peek` while the stack **has no elements**. For example:

```text
S = []
S.pop()   → error: no element to return
S.peek()  → error: no top to read
```

This is an error **in the logical state of the data structure**; it does not mean memory has run out. In hand-written C/C++ code, skipping this check can cause the program to read index `-1` or an invalid location, resulting in *undefined behavior*; in Python, calling `list.pop()` on an empty list raises `IndexError`.

### 3.1. Underflow Can Be a Programming Bug or a Normal Business Condition

- A parser trying to pop an opening parenthesis from an empty stack upon seeing `')'`: it can report invalid input; this is an expected **data error**.
- A program handling undo when the user has made no actions yet: the Undo button should typically **be disabled** or `try_pop` should return a no-data status, rather than crashing the app.
- A recursive algorithm simulated with a stack that assumes a top always exists, yet calls `pop` when empty: this may be an **internal invariant bug** that should be caught early.

The error policy depends on who is responsible for the precondition: user input, a multi-caller API, or an internal algorithm with proven state guarantees.

### 3.2. Why Are Sentinel Values Ambiguous?

The code below is **not safe if `None` is valid data**:

```python
def ambiguous_pop(stack):
    if not stack:
        return None
    return stack.pop()

print(ambiguous_pop([]))       # None: failure
print(ambiguous_pop([None]))   # None: succeeded in popping data None
```

The caller cannot tell whether `None` represents a real element or an empty error. One approach is to return **two components** `(success, value)`; another is to use exceptions or a `Result/Option` type with clearly separated **success and failure branches**.

## 4. Overflow: The Stack Is Full or Cannot Expand Capacity

In a **fixed-capacity stack**, calling `push` when `n == C` causes **capacity overflow**. This is a **completely predictable** state when the structure exposes a capacity bound:

```text
capacity = 3
push(A) → [A]
push(B) → [A, B]
push(C) → [A, B, C]
push(D) → overflow: no fourth slot
```

Under a contract that preserves contents on failure, the stack stays `[A, B, C]`; `D` is **not added**.

### 4.1. Dynamic Stacks Are Not Truly "Infinite"

With a dynamic-array stack, when the current buffer fills up, the program can **increase capacity and copy/move elements**. If the system still has resources and policy permits, `push` still succeeds. Even so, a dynamic stack **does not have infinite capacity**:

- Memory allocation may fail or hit heap/budget/quota limits.
- Index sizes, container limits, or runtime limits may be exceeded.
- A single resize can take considerable time and temporarily hold both the old and new regions.

**Running out of contracted capacity** and **running out of physical memory** are two distinct failure modes. They may require different messages, handling, and error codes; do not automatically treat every allocation failure as an expected "stack full".

### 4.2. Call Stack Overflow Is a Different Issue

When a function calls another function, the execution environment typically keeps call frames on a **call stack** managed by the runtime/process. Excessively deep recursion can exceed limits or exhaust resources reserved for the call stack:

```python
def recurse_forever():
    return recurse_forever()

# Do not call this example: illustrates recursion with no base case.
```

Python typically raises `RecursionError` upon hitting the runtime-imposed recursion limit; in C/C++ or other native code, overflowing the call stack can cause crashes or unsafe behavior. **This is not** the `size == capacity` condition of a stack data structure you allocate on the heap.

A recursive DFS following a path of depth `d` uses `O(d)` call-frame space. Switching to iterative DFS with an explicit stack lets you **control how capacity is stored and how capacity errors are reported**, though it still needs `O(d)` auxiliary space in deep cases; it does not eliminate resource limits by itself.

## 5. Common Error-Handling Policies

No single policy fits every stack. Choose one and document it as the **API contract** before implementing.

| Policy | On overflow/underflow | When appropriate | What to avoid |
| --- | --- | --- | --- |
| **Throw an exception** | `push` when full throws; `pop/peek` when empty throws | Exceptional conditions or API precondition violations | Using exceptions for routine control flow unintentionally |
| **Return tagged status** (`try/Result`) | `try_push` returns `False`; `try_pop` returns `(False, ...)` | Full/empty is a frequent outcome and loops decide what to do | Using a valid data value as an error marker |
| **Check before operating** | `is_full/is_empty`, then call operation | Sequential code, UI wanting to disable buttons | Assuming pre-checks suffice under concurrency |
| **Auto-expand** | Grow capacity when pushing while resources allow | Dynamic stack without a fixed limit | Forgetting memory budgets and allocation error handling |
| **Block/wait with timeout** | Wait until condition changes | Certain synchronized structures with specific operational conditions | Unbounded waits, deadlocks, unintended semantic shifts |
| **Reject operation / backpressure** | Keep old stack, signal caller to slow down/wait | When load or memory must be bounded | Silently dropping data the caller assumed was saved |
| **Fail fast on internal invariant breach** | Assertion or explicit programming error | Conditions impossible if code is correct | Using assertions instead of handling untrusted external input |

### 5.1. Desirable Properties When an Operation Fails

For most basic stacks, aim for these guarantees:

1. **No loss of existing data:** a failed `push` does not alter `size` or element order.
2. **No fabricated values:** a failed `pop` does not pretend to return an element.
3. **Observable cause:** distinguish `EMPTY`, `FULL`, `ALLOCATION_FAILURE`, or input errors when needed.
4. **Retryable:** after a contracted error, the stack still satisfies its invariants and remains usable.
5. **Do not overpromise:** if `push` can invoke complex constructors/moves or an allocator that throws, state the exact exception-safety guarantee of the implementation.

### 5.2. When Should You Not "Automatically Drop Old Elements"?

Some circular buffers have an overwrite-oldest policy when full. **This is no longer standard LIFO stack `push` behavior unless specified separately.** For example, if the stack is `[A, B, C]`, calling `push(D)` and silently dropping `A` to get `[B, C, D]` makes Undo unable to return to action `A`.

If a product **deliberately** uses finite history (retaining only the `K` most recent undo actions), it can be called a **bounded history stack** with an *evict oldest* policy. In that case, explicitly state that this operation differs from a fixed-capacity stack and that evicting the oldest item may require a deque, ring buffer, or dedicated storage management.

### 5.3. Blocking Is Unnatural for a Pure Stack

A stack can be wrapped in synchronization primitives to wait when empty or full. However, when users expect tasks to be processed in arrival order and want producers blocked when the system is full, a **queue with backpressure** usually fits better than a stack because a stack processes later arrivals first. Pick a stack only when LIFO order is genuinely required.

Waiting only makes sense when **another party** can push/pop elements and a proper wakeup mechanism exists. A standalone thread waiting in `pop()` on an empty stack with no producer will hang. Never attach an infinite `sleep/retry` loop to an error without a progress model.

## 6. Bounded Stack Implementation and Two API Styles in Python

The code below uses a **fixed-capacity array**. It demonstrates two error-reporting styles on the same structure: exceptions (`push/pop/peek`) and status returns (`try_push/try_pop/try_peek`).

```python
class BoundedStack:
    def __init__(self, capacity: int):
        if type(capacity) is not int or capacity <= 0:
            raise ValueError("capacity must be a positive integer")

        self._capacity = capacity
        self._data = [None] * capacity
        self._size = 0

    def __len__(self):
        return self._size

    def is_empty(self):
        return self._size == 0

    def is_full(self):
        return self._size == self._capacity

    def push(self, value):
        if self.is_full():
            raise OverflowError("stack is full")

        self._data[self._size] = value
        self._size += 1

    def pop(self):
        if self.is_empty():
            raise IndexError("cannot pop from empty stack")

        self._size -= 1
        value = self._data[self._size]
        self._data[self._size] = None  # Clear old reference on removal
        return value

    def peek(self):
        if self.is_empty():
            raise IndexError("cannot peek empty stack")
        return self._data[self._size - 1]

    def try_push(self, value):
        if self.is_full():
            return False
        self.push(value)
        return True

    def try_pop(self):
        if self.is_empty():
            return (False, None)
        return (True, self.pop())

    def try_peek(self):
        if self.is_empty():
            return (False, None)
        return (True, self.peek())

    def snapshot(self):
        """Copy of logical elements, from bottom to top."""
        return self._data[:self._size]


s = BoundedStack(2)
assert s.is_empty()
assert s.try_pop() == (False, None)

assert s.try_push(None) is True
assert s.try_push("B") is True
assert s.is_full()
assert s.try_push("C") is False
assert s.snapshot() == [None, "B"]

assert s.try_peek() == (True, "B")
assert s.try_pop() == (True, "B")
assert s.try_pop() == (True, None)  # None here is REAL data
assert s.try_pop() == (False, None) # Failure, separated by False flag
assert s.is_empty()
```

### 6.1. Analyzing the Code Invariants

- `_size` is always in `[0, _capacity]`.
- `_data[0:_size]` is the logical data sequence from bottom to top.
- `push` checks fullness **before writing**; if full, it raises `OverflowError` and leaves the stack unchanged.
- `pop` checks emptiness **before decrementing size**; if empty, it raises `IndexError` and leaves the stack unchanged.
- `peek` only returns the value **without removing the element**.
- `try_pop` and `try_peek` return a tuple with a success flag and a value, avoiding confusion between `None` data and emptiness.
- Reassigning a popped slot to `None` prevents a long-lived stack from retaining removed objects through its internal array.

`push/pop/peek` each cost **`O(1)`** under the fixed-array read/write model; `snapshot` copies `n` elements and takes **`O(n)`** time and auxiliary space. The stack allocates `C` slots immediately upon creation, using **`O(C)`** space regardless of current `size`.

**Example limitations:** no multithreaded synchronization; initial allocation `[None] * capacity` can itself fail if memory is exhausted. This is a fixed-cap stack and does not auto-expand.

### 6.2. Exception APIs and `try_` APIs Can Coexist

Some programs prefer handling errors at a higher call site:

```python
s = BoundedStack(1)
try:
    s.pop()
except IndexError as error:
    print("No element:", error)

s.push("A")
try:
    s.push("B")
except OverflowError as error:
    print("Cannot push:", error)

assert s.snapshot() == ["A"]  # Failed operation did not lose A
```

Programs that treat full/empty as **normal control-flow branches** can pick `try_push` and `try_pop`, avoiding overusing exceptions on hot paths. Both styles are valid when **the caller knows the contract and checks the outcome**.

## 7. Dynamic Stack: Growing Capacity and Resource Errors

If a fixed bound is not desired, Python `list` natively supports operations at the end:

```python
stack = []
stack.append("A")             # push
stack.append("B")

top = stack[-1]               # peek, if non-empty
value = stack.pop()           # pop = "B"
assert top == value == "B"
```

With an exponentially growing dynamic array implementation, `push` usually has **amortized `O(1)`**, though a single reallocation/copy step can cost `O(n)`. `pop` at the end is usually `O(1)` in basic data structure analysis (depending on the container's shrinking policy). **You cannot conclude** that every `append` call always takes constant time or will always succeed: the system still has memory limits.

If a contract requires a **maximum capacity**, a self-expanding stack must add a `max_items` check **before pushing**. Conversely, if the contract forbids losing data when full, handle the error per the chosen policy rather than arbitrarily dropping older elements.

### 7.1. Amortized Cost Differs from Latency Bounds

For a full dynamic array of `C` slots, the next `push` may need to allocate a `2C` region and copy `C` elements. Even though a sequence of `m` pushes has total work `O(m)` under doubling, that specific expansion still takes `O(C)`.

In applications with **strict deadlines**, consider pre-reserving capacity, using a linked stack with an appropriate memory management policy, or techniques to avoid reallocation pauses. Do not pick a dynamic array merely because of the "`O(1)` amortized" label while ignoring per-call worst-case latency.

## 8. Does a Linked-List Implementation Avoid Overflow?

A stack can use a **singly linked list**, keeping the top at `head`:

```text
push(X): add node X at head
pop():  retrieve and remove node at head

top ──► [C] ──► [B] ──► [A] ──► null
```

Linked operations `push/pop/peek` are all `O(1)` assuming node allocation/deallocation is available. There is no bulk element relocation as in dynamic array resizing. However, **a linked list does not eliminate resource limits**:

- Each node needs extra memory for `next`, allocator metadata, and can cause fragmentation.
- Node allocation can fail; the allocator may not have constant latency.
- If the stack has a specified item limit, it must report full upon reaching that limit **even if RAM remains**.
- In languages with manual memory management, `pop` must manage ownership and free each node exactly once; forgetting causes leaks, while using a freed node causes dangling pointers.

**Emptiness is independent of storage:** an empty linked list still has no top to `pop` or `peek`. Switching from an array to a linked list cannot solve underflow on its own.

## 9. Error Policy Is Part of API Design

When writing an API, specify:

1. **Allowed value domain:** are `None/null`, large objects, or types with destructors allowed?
2. **Capacity:** fixed by item count, fixed by bytes, or dynamic? Is `capacity=0` allowed?
3. **Behavior on overflow:** exception, `Result`, return `False`, block, or trim history per an explicit policy?
4. **Behavior on empty:** exception, `Option`, flagged tuple, or logged failure?
5. **Post-error state:** do existing elements stay intact? Can partial allocation or half-completed resizing occur?
6. **Concurrency requirements:** must operations be atomic/thread-safe? Could another thread interleave between `is_empty` and `pop`?
7. **Performance requirements:** is worst-case `O(1)` or amortized `O(1)` needed? Are there explicit memory or latency limits?

### 9.1. Designing Clear Result Types

In languages supporting sum types or generics, you can express:

```text
push(value) -> Result<Unit, PushError>
  PushError = Full | AllocationFailure

pop() -> Result<Value, PopError>
  PopError = Empty

peek() -> Option<Value>
  None   = no top element
  Some(v)= top holds v, even if v is a special value
```

These are **illustrative signatures**, not universal syntax across all languages. The key point is that errors and data live in **distinct variants**, rather than forcing callers to guess from a magic number or dummy object.

### 9.2. Assertions Are Not Error Handling for External Data

`assert not stack.is_empty()` can be helpful when an internal algorithm has proven the stack must be non-empty. But if a user enters unmatched brackets or repeatedly clicks Undo when nothing was edited, those are **expected data/runtime conditions** that must be handled per contract, not crashed with assertions.

In some languages or build modes, assertions can be disabled. Therefore they **do not replace** mandatory bounds checks to prevent out-of-bounds array access.

## 10. Concurrency: Check-Then-Act Can Still Fail

In a single-threaded program, calling `is_empty()` before `pop()` is often convenient. With multiple threads sharing one stack:

```text
Thread A: checks stack is non-empty → True
Thread B: pop() removes the last element
Thread A: pop() → underflow
```

This is a **check-then-act race**. Likewise, two threads both checking `not is_full()` and then calling `push` can exceed capacity or corrupt data if unsynchronized.

For safe concurrent use:

- Use a **mutex/lock** guarding the entire `push/pop/peek`, or use a properly designed concurrent structure.
- If the API needs an atomic `try_pop`, **checking and removing data** must occur inside the **same synchronized critical section**, not as two separate calls.
- If blocking is supported, combine a condition variable with a condition-checking loop under the lock per protocol, while specifying timeouts, cancellation, and wakeup signaling.
- Never assume an example stack using a Python list or manual array is thread-safe across all runtimes.

**A sequential contract does not prove thread safety.** Adding cross-thread sharing is a new requirement demanding its own invariants, linearization points, and synchronization.

## 11. Choosing the Right Policy by Application

| Application | What does underflow usually mean? | How should overflow / limits be handled? |
| --- | --- | --- |
| **Undo in an editor** | No more actions to undo; disable Undo or return flagged `None/False` | History may be bounded by budget; publish oldest-eviction policy |
| **Bracket checker / parser** | Closing bracket with no opening bracket; invalid input data | Bound nesting depth; report input-too-deep error instead of crashing |
| **Iterative DFS** | Empty stack can be a **normal termination condition** | Dynamic stack grows with vertices to visit; monitor memory budget |
| **Postfix expression evaluation** | Not enough operands for the operator | If bounded, report expression too large or too deep |
| **Runtime call stack** | Not popped via user API like a custom stack | Deep recursion can hit frame/stack limits; check depth |
| **Navigation history / breadcrumbs** | No parent state left to go back to | May retain at most `K` states if product specifies |
| **Internal structure with proven count** | Underflow is a programming bug violating an invariant | Prefer explicit detection over silently ignoring the operation |

### 11.1. Example: Valid and Invalid Bracket Checking

```python
def parentheses_balanced(text: str) -> bool:
    stack = []
    for ch in text:
        if ch == "(":
            stack.append(ch)
        elif ch == ")":
            if not stack:
                return False  # Logical underflow: no matching '('
            stack.pop()
    return len(stack) == 0

assert parentheses_balanced("(())") is True
assert parentheses_balanced("(()") is False
assert parentheses_balanced("())") is False
```

Here, **being empty upon seeing a closing parenthesis** means invalid input; **being empty at the end of the string** means valid input. The algorithm runs in **`O(n)` time** and `O(d)` auxiliary space, where `d` is the maximum depth of unclosed opening parentheses.

If a system must enforce `d <= D` to prevent excessive memory use, it can return a dedicated `NESTING_TOO_DEEP` error when approaching the limit rather than waiting for an allocation failure.

### 11.2. Example: DFS Terminates Naturally When Stack Is Empty

```python
def dfs(start, neighbors):
    visited = set()
    pending = [start]

    while pending:
        node = pending.pop()  # No underflow: checked in while condition
        if node in visited:
            continue
        visited.add(node)
        pending.extend(neighbors.get(node, []))

    return visited
```

Here `pending` is a dynamic work stack; **empty** is the loop termination condition, not an error. When a vertex can be pushed onto the stack multiple times before being marked visited, the number of pending entries can grow large; for tight space analysis, specify how and when vertices are marked. For an adjacency-list graph handled this way, total pushes/visits can reach `O(V+E)` and peak pending stack space can be `O(V+E)` when duplicate edges/pushes occur; `visited` uses `O(V)` entries.

If the pending stack must stay within `O(V)`, you can track already-scheduled vertices with a `scheduled` set; this trades extra lookups and updates a new invariant.

## 12. Boundary and Invariant Testing

A good test suite checks more than return values; it verifies **the stack state after an error is reported**.

| Initial state | Operation | Result per bounded stack contract | Resulting state |
| --- | --- | --- | --- |
| `[]` | `pop()` | `IndexError` or `Empty` | `[]` |
| `[]` | `peek()` | `IndexError` or `None` for `Option` | `[]` |
| `[]` | `push(A)` | Success | `[A]` |
| `[A]` with `C=1` | `push(B)` | `OverflowError` or `Full` | `[A]` |
| `[A]` | `peek()` | Returns `A` | `[A]` |
| `[A]` | `pop()` | Returns `A` | `[]` |
| `[None]` | `try_pop()` | Returns `(True, None)` | `[]` |
| `[]` | `try_pop()` | Returns `(False, None)` | `[]` |

### 12.1. Testing Against a Reference Model

For a bounded stack in Python, you can compare a predefined sequence of operations against a reference list with the same capacity limit. After every operation:

- `snapshot()` must equal the model's element sequence from bottom to top.
- `size` is non-negative and does not exceed `capacity`.
- `peek` (when data exists) must equal the model's last element and leave the state unchanged.
- When `push` is rejected due to fullness or `pop` due to emptiness, existing data must remain **unchanged**.
- After popping the last element, `is_empty()` must be true; the next `push` must work normally.

Randomized or property-based testing can uncover tricky boundary sequences. However, test results **do not replace** proving that each operation preserves the invariants.

### 12.2. Testing Resource Failures and Concurrency Bugs

If the goal is to test allocation failures, use controlled **fault injection** or a test allocator rather than trying to exhaust the machine's physical RAM. For multithreaded stacks, test contended schedules around `full/empty` boundaries, ensuring capacity is never exceeded, an element is never returned twice, and no element is lost to a race.

Do not inspect only the final `size`: two operations can corrupt LIFO order and coincidentally produce the same size. Verify the **LIFO sequence**, error states, and invariants.

## 13. Common Mistakes

1. **Skipping the empty check and reading `data[n-1]` when `n=0`.** In C/C++ arrays this is an invalid access; in Python a negative index can silently point to the last allocated slot, causing subtle logic bugs.
2. **Skipping the full check and writing `data[C]`.** A fixed array has indices `0..C-1` only; writing out of bounds can corrupt memory.
3. **Using `0`, `-1`, `null`, or `None` for errors when those values are valid data.** Use a success flag, `Result/Option`, or exceptions.
4. **Updating `size` before knowing whether the operation succeeded.** If writing or allocation fails midway, `size` can go out of sync with the data.
5. **Assuming a dynamic stack can never fill up.** It still has memory and container limits; `push` can fail.
6. **Confusing container stack overflow with recursion call stack overflow.** The two issues have different causes and remedies.
7. **Mixing the `top=-1` and `top=0` empty conventions.** Pre/postconditions and read/write indices will be wrong.
8. **Silently dropping the bottom element when full without publishing a policy.** That alters LIFO behavior and can break undo/parsers.
9. **Believing `if not is_empty(): pop()` is always thread-safe.** Checking and popping must happen inside the same atomic region.
10. **Claiming `push` is always `O(1)` without specifying fixed vs. dynamic arrays.** For a dynamic array, a resize can take `O(n)` even though total cost across pushes is `O(1)` amortized.
11. **Forgetting to clear references from popped slots in object arrays.** The stack is logically empty, yet the internal array may keep objects alive unnecessarily.

## 14. Practice Exercises and Hints

**Exercise 1.** A stack has `capacity=2`, initially empty. Execute `push(10)`, `push(20)`, `push(30)`, `pop()`, `pop()`, `pop()` in order. Under the "throw exception and leave state unchanged on error" policy, write the outcome and stack state after each step.

*Hint:* `[] → [10] → [10,20]`; `push(30)` reports **Full** and leaves state unchanged; two `pop` calls return `20`, `10`; the last call reports **Empty** and the stack stays empty.

**Exercise 2.** Under the convention where `top` is the index of the top element (empty `-1`), write the full check for an array of capacity `C` and the index read by `peek`.

*Hint:* Full when `top == C-1`; `peek` reads `data[top]` only when `top >= 0`. Do not directly reuse `top == C` from the `top = size` convention.

**Exercise 3.** An API's `pop()` returns `None` when empty while also allowing `push(None)`. Design an alternative signature.

*Hint:* `try_pop() -> (bool, value)` or `Result<T, Empty>` to distinguish `(True, None)` from `(False, None)`.

**Exercise 4.** Choose a suitable error policy for (a) Undo, (b) a bracket parser, and (c) a control system with a hard RAM limit. Explain why.

*Hint:* Undo usually treats empty as a normal state; a parser returns a data error with the offending position; a RAM-constrained system needs a bounded stack or quota control and must not silently drop items.

**Exercise 5.** One thread checks `is_full() == False`, then gets preempted; another thread pushes an element that fills the stack. What happens when the first thread resumes and executes `push`?

*Hint:* Relying on the stale check creates a race. `push` must check and update atomically or be protected by a lock.

**Exercise 6.** A dynamic-array stack doubles capacity when full. Can one specific `push` be `O(n)`? Does that contradict `O(1)` amortized?

*Hint:* Yes, because resizing must copy or move many elements; no contradiction, because total copying across `m` pushes is bounded by `O(m)`.

**Exercise 7.** A stack is used for DFS. If you want to cap the number of pending items, how should you handle reaching the threshold? Should you silently drop a pending vertex?

*Hint:* Do not silently drop it, or the algorithm could miss reachable vertices. You can report a budget-exceeded error, switch traversal strategies, or bound inputs by contract.

## 15. Key Takeaways

- **Underflow**: `pop/peek` on an empty stack; this is a logical state error, not automatically an out-of-RAM error.
- **Overflow**: `push` on a full fixed stack; dynamic stacks can grow but still have resource limits.
- **Call stack overflow** from deep recursion differs from overflowing an application-built data stack.
- For an array of capacity `C` with `n=size`, the invariant must be `0 <= n <= C`; empty at `n=0`, full at `n=C`, and top at `data[n-1]` when non-empty.
- **Keep stack contents unchanged when an operation is rejected** and pick an explicit error API: exceptions, `Result/Option`, or a success flag alongside data.
- **Never confuse data values with error sentinels**, especially when the stack may store `null/None`.
- **Error policy is part of the specification**, directly affecting correctness, UX, memory safety, concurrency, and latency bounds.

When designing a stack, test the three cases **empty**, **single element**, and **full** right away. For each operation, define **success conditions, failure reporting, preserved state, and guaranteed cost**. Those decisions turn a simple LIFO structure into a reliable building block for parsers, undo histories, graph algorithms, and task processors.
