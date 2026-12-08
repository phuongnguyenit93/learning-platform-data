# Fixed-Size and Dynamic Array-Backed Stacks

A **stack** is a data structure following the **Last In, First Out (LIFO)** principle. Users only add, remove, or inspect elements at the **top** of the stack. Two common representations are a **fixed-size array** and a **dynamic array**: both store elements by index in a contiguous memory region, but they differ in capacity limits and resizing costs.

This lesson belongs to the **Stacks** chapter of the data structures module. Its goal is to clarify the relationship between **invariants, operations, time, and space**, so you know when to choose a fixed array, a dynamic array, or an alternative structure such as a linked list. This way of thinking is also useful when studying arrays, queues, hash tables, trees, heaps, and graphs.

After this lesson, you will be able to:

1. Represent a stack using an array and a counter or top index.
2. Implement **push, pop, peek, size, and is_empty** strictly according to LIFO.
3. Handle **overflow** (pushing when full) and **underflow** (popping when empty).
4. Explain why appending to a dynamic array usually has **O(1) amortized** cost, while an individual call can be **O(n)**.
5. Compare memory, data locality, reference lifetimes, and application suitability.

## 1. Logical Specification of a Stack and the LIFO Rule

Suppose we push A, B, and C onto an empty stack in order:

~~~text
push(A)           push(B)           push(C)

   top               top               top
    ▼                 ▼                 ▼
 ┌─────┐           ┌─────┐           ┌─────┐
 │  A  │           │  B  │           │  C  │
 └─────┘           ├─────┤           ├─────┤
                   │  A  │           │  B  │
                   └─────┘           ├─────┤
                                     │  A  │
                                     └─────┘

pop() returns C; the next pop() returns B; the final pop() returns A.
~~~

| Operation | Specification | Example on stack [A, B, C] (bottom to top) |
| --- | --- | --- |
| **push(x)** | Place x on top | push(D) yields [A, B, C, D] |
| **pop()** | Return and remove the top | Returns C, leaving [A, B] |
| **peek()** or **top()** | Read the top without removing | Returns C, stack unchanged |
| **is_empty()** | Check whether empty | False |
| **size()** | Current element count | 3 |
| **is_full()** | Has the current capacity been exhausted? | Applies only when capacity is defined |

**A stack is a behavioral contract**, not the name of a memory allocation strategy. Even though an array supports random access, a stack API should not allow arbitrary insertion/removal in the middle if the goal is to guarantee LIFO.

The specification must also state how errors are represented. For instance, when the stack is empty, pop may return a failure status, throw an exception, or return an optional/tagged result type. You cannot use the value 0 to signal emptiness if 0 is also valid data.

## 2. Representation Using Buffer, Size, and Top

An array-backed stack can store **size** as the current number of elements and **capacity** as the total number of allocated slots:

~~~text
capacity = 6; size = 3

index         0      1      2      3      4      5
           ┌─────┬─────┬─────┬─────┬─────┬─────┐
buffer     │  A  │  B  │  C  │  -- │  -- │  -- │
           └─────┴─────┴─────┴─────┴─────┴─────┘
                           ▲      ▲
                          top   next slot to push

Positions [0, size) hold logical elements.
Positions [size, capacity) are spare slots.
~~~

Under the **size as element count** convention:

- **push(x):** write to buffer[size], then increment size; requires available space.
- **pop():** decrement size, then read buffer[size]; requires size > 0.
- **peek():** read buffer[size - 1] without changing size; also requires size > 0.
- **is_empty():** size equals 0.
- **is_full():** size equals capacity.

**Most important invariant:**

\[
\boxed{0 \le \mathrm{size} \le \mathrm{capacity}}
\]

If size is greater than 0, the top index is **size - 1**. Elements from index 0 to size - 1 must preserve the exact order in which they were pushed and not yet popped. Slots from size up to capacity **are not logical data**, even if they still hold old bits.

### The top_index Convention

Another implementation stores **top_index** as the index of the top element, using **-1** to represent an empty stack. The two conventions are related by:

\[
\mathrm{top\_index} = \mathrm{size} - 1.
\]

When using the unsigned **size_t** type in C, representing by size is often more convenient because -1 is not needed as a sentinel value. Never mix the two conventions: if size is the element count, then **buffer[size] is the next slot to write, not the current top element**.

## 3. Fixed-Size Array Stack

A **fixed-size array** has a total capacity **C** determined at creation. Capacity does not change during the stack's lifetime; only size grows and shrinks.

~~~text
capacity=4

Initial:  size=0   [ -- ][ -- ][ -- ][ -- ]
push(10): size=1   [ 10 ][ -- ][ -- ][ -- ]
push(20): size=2   [ 10 ][ 20 ][ -- ][ -- ]
push(30): size=3   [ 10 ][ 20 ][ 30 ][ -- ]
push(40): size=4   [ 10 ][ 20 ][ 30 ][ 40 ]
                               full!

push(50): reports overflow; size and existing elements remain unchanged.
~~~

If **size < capacity**, push requires only an assignment and a counter increment, so it is typically **O(1)** time. When non-empty, pop and peek also take just a few operations, so **O(1)**.

### Overflow: Trying to Push When Full

When **size == capacity**, slot buffer[size] is outside the valid range. An API may return **false**, throw an exception, or reject the data per its contract. **Never write past the array bounds**, because in C/C++ that causes undefined behavior, crashes, or memory corruption.

### Underflow: Trying to Pop When Empty

When **size == 0**, pop and peek have no element to return. In C, if size has unsigned type **size_t**, decrementing --size from 0 wraps around to a huge number. Therefore, always **check size before decrementing**.

| Operation | Success precondition | Postcondition | Cost when valid |
| --- | --- | --- | --- |
| push(x) | size less than capacity | size increases by 1; x becomes top | O(1) |
| pop() | size greater than 0 | Returns old top; size decreases by 1 | O(1) |
| peek() | size greater than 0 | Returns top; size unchanged | O(1) |

## 4. Implementing a Fixed-Array Stack in C

This example uses four integer slots directly inside a struct. Operations return **bool** to distinguish success and failure; for pop/peek, data is written through an output parameter.

~~~c
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>

enum { STACK_CAPACITY = 4 };

typedef struct {
    int data[STACK_CAPACITY];
    size_t size;
} FixedStack;

static void stack_init(FixedStack *s) {
    s->size = 0;
}

static bool stack_is_empty(const FixedStack *s) {
    return s->size == 0;
}

static bool stack_is_full(const FixedStack *s) {
    return s->size == STACK_CAPACITY;
}

static bool stack_push(FixedStack *s, int value) {
    if (stack_is_full(s)) {
        return false; /* Overflow, state unchanged. */
    }
    s->data[s->size] = value;
    s->size += 1;
    return true;
}

static bool stack_pop(FixedStack *s, int *out) {
    if (out == NULL || stack_is_empty(s)) {
        return false; /* Underflow or invalid parameter. */
    }
    s->size -= 1;
    *out = s->data[s->size];
    return true;
}

static bool stack_peek(const FixedStack *s, int *out) {
    if (out == NULL || stack_is_empty(s)) {
        return false;
    }
    *out = s->data[s->size - 1];
    return true;
}

int main(void) {
    FixedStack s;
    stack_init(&s);
    stack_push(&s, 10);
    stack_push(&s, 20);
    stack_push(&s, 30);
    stack_push(&s, 40);

    printf("size=%zu, full=%d\n", s.size, stack_is_full(&s));
    printf("push(50)=%d\n", stack_push(&s, 50));

    int value;
    while (stack_pop(&s, &value)) {
        printf("%d ", value);
    }
    printf("\n");
    printf("empty=%d\n", stack_is_empty(&s));
    printf("pop_empty=%d\n", stack_pop(&s, &value));
    return 0;
}
~~~

Key output:

~~~text
size=4, full=1
push(50)=0
40 30 20 10
empty=1
pop_empty=0
~~~

The code assumes the pointer to FixedStack is valid, only a single thread operates on it, and elements are ints owning no external resources. If turned into a library, you must fully define parameter validation, object lifetimes, and concurrency safety.

### Memory Cost of a Fixed Array

With C slots of w bytes each, the element storage takes roughly **C × w bytes**, plus metadata and padding. This can be described as **O(C) space in the capacity parameter C**; if C is fixed as a constant, it is **O(1) with respect to the logical element count n**. Do not conclude from O(1) notation alone that the program consumes very few bytes: C could be a large constant.

When declaring a large FixedStack object inside a C function, that object may reside in the local variable storage associated with the program's **call stack**. The execution environment's call stack is a different concept from the **stack data structure**; a fixed-size buffer can also be allocated on the heap if an application needs it.

## 5. Dynamic Array Stack: When Depth Is Unknown Ahead of Time

A **dynamic array** maintains **buffer, size, and capacity**, with the invariant 0 ≤ size ≤ capacity. When full, the stack can **grow its capacity** as long as the system has memory available:

~~~text
Initially after push(A), push(B):
[ A ][ B ]                 size=2, capacity=2

push(C):
  allocate new four-slot region
  transfer A, B in exact order
  write C at position 2
[ A ][ B ][ C ][ -- ]       size=3, capacity=4

push(D):
[ A ][ B ][ C ][ D ]        size=4, capacity=4

push(E):
[ A ][ B ][ C ][ D ][ E ][ -- ][ -- ][ -- ]
                            size=5, capacity=8
~~~

Abstract procedure:

~~~text
push(x):
    if size == capacity:
        choose new capacity large enough for size + 1 elements
        attempt to allocate or expand buffer
        if failed: report error, leave previous state intact
        if buffer moved: preserve element order
    buffer[size] = x
    size = size + 1
~~~

A common growth policy is to **multiply capacity by a factor greater than 1** (for example, doubling). This avoids reallocating and copying all data on every single insertion. When storing complex objects, expansion must also respect copy/move/destruction rules and exception handling.

### Should the Buffer Shrink After pop?

Not necessarily. Pop can decrement size while keeping capacity unchanged for reuse:

~~~text
Before pop: size=5, capacity=8
[ A ][ B ][ C ][ D ][ E ][ -- ][ -- ][ -- ]

After pop returning E: size=4, capacity=8
[ A ][ B ][ C ][ D ][ -- ][ -- ][ -- ][ -- ]
~~~

Shrinking on every removal can cause repeated reallocations (*thrashing*) during a push/pop sequence near a threshold. You can use an explicit shrink operation or a shrink threshold much lower than the growth threshold (for example, size ≤ capacity/4). That is an implementation choice, not a mandatory trait of every dynamic stack.

## 6. Dynamic Stack Implementation in Python

In Python, **list.append()** and **list.pop()** without arguments both operate at the **end of the list**. This matches the stack top. The following class exposes only LIFO operations:

~~~python
class ArrayStack:
    def __init__(self):
        self._items = []

    def is_empty(self):
        return len(self._items) == 0

    def size(self):
        return len(self._items)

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


stack = ArrayStack()
for x in ("A", "B", "C"):
    stack.push(x)

print(stack.peek())       # C
print(stack.size())       # 3
print(stack.pop())        # C
print(stack.pop())        # B
print(stack.pop())        # A
print(stack.is_empty())   # True
~~~

**Note:** in standard CPython, list uses a dynamic array of **references** to objects and may over-allocate capacity. The internal capacity growth policy is not a fixed contract of the Python language. Calling **list.pop(0)** removes the first element and generally must shift the remaining references, which can take O(n), making it unsuitable when the end of the list is chosen as the top.

## 7. Manual Dynamic Stack Implementation in C

To see buffer management clearly, the next example uses **malloc/realloc** and **free** to manage an int buffer. The first allocation requests at least four slots; subsequent expansions double when safe. Each insert or remove function returns a success/failure status.

~~~c
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct {
    int *buffer;
    size_t size;
    size_t capacity;
} DynamicStack;

static void ds_init(DynamicStack *s) {
    s->buffer = NULL;
    s->size = 0;
    s->capacity = 0;
}

/* Ensure at least minimum slots; size is unchanged. */
static bool ds_reserve(DynamicStack *s, size_t minimum) {
    if (minimum <= s->capacity) {
        return true;
    }

    const size_t limit = SIZE_MAX / sizeof *s->buffer;
    if (minimum > limit) {
        return false; /* Prevent overflow when computing byte count. */
    }

    size_t next = s->capacity == 0 ? 4 : s->capacity;
    if (next > limit) {
        next = limit;
    }

    while (next < minimum) {
        if (next > limit / 2) {
            next = limit;
        } else {
            next *= 2;
        }
    }

    int *new_buffer = realloc(s->buffer,
                              next * sizeof *s->buffer);
    if (new_buffer == NULL) {
        return false;
    }

    s->buffer = new_buffer;
    s->capacity = next;
    return true;
}

static bool ds_push(DynamicStack *s, int value) {
    if (s->size == SIZE_MAX) {
        return false; /* Cannot compute size + 1. */
    }
    if (s->size == s->capacity &&
        !ds_reserve(s, s->size + 1)) {
        return false; /* Failed: stack remains unchanged. */
    }

    s->buffer[s->size] = value;
    s->size += 1;
    return true;
}

static bool ds_pop(DynamicStack *s, int *out) {
    if (out == NULL || s->size == 0) {
        return false;
    }
    s->size -= 1;
    *out = s->buffer[s->size];
    return true;
}

static bool ds_peek(const DynamicStack *s, int *out) {
    if (out == NULL || s->size == 0) {
        return false;
    }
    *out = s->buffer[s->size - 1];
    return true;
}

static void ds_destroy(DynamicStack *s) {
    free(s->buffer);
    s->buffer = NULL;
    s->size = 0;
    s->capacity = 0;
}

int main(void) {
    DynamicStack s;
    ds_init(&s);

    for (int x = 10; x <= 50; x += 10) {
        if (!ds_push(&s, x)) {
            fputs("Not enough memory to push element\n", stderr);
            ds_destroy(&s);
            return EXIT_FAILURE;
        }
        printf("push(%d): size=%zu, capacity=%zu\n",
               x, s.size, s.capacity);
    }

    int top;
    if (ds_peek(&s, &top)) {
        printf("peek=%d\n", top);
    }
    while (ds_pop(&s, &top)) {
        printf("pop=%d\n", top);
    }

    ds_destroy(&s);
    return EXIT_SUCCESS;
}
~~~

Output under the implemented growth policy:

~~~text
push(10): size=1, capacity=4
push(20): size=2, capacity=4
push(30): size=3, capacity=4
push(40): size=4, capacity=4
push(50): size=5, capacity=8
peek=50
pop=50
pop=40
pop=30
pop=20
pop=10
~~~

### Notable Safety Conditions

1. **Byte-count limit:** before allocating, verify that the element count does not exceed SIZE_MAX divided by the size of one element. If you multiply first and check afterward, integer multiplication can overflow and allocate a buffer that is too small.
2. **Temporary pointer for realloc:** when realloc fails, the old buffer still exists. Overwriting the buffer variable directly with NULL loses the reference to the old memory region.
3. **Commit metadata after success:** update buffer/capacity only after allocation succeeds; increment size only after writing the new element.
4. **No reallocation on pop:** decreasing size does not require shrinking the buffer. For int, no destructor is needed; for complex elements, ownership must be handled properly.
5. **Free exactly once:** ds_destroy calls free and resets metadata to the empty state. Do not use old pointers after the buffer has been freed.

This is a **single-threaded illustrative implementation**, assuming a valid DynamicStack pointer is passed; it is not yet a library supporting multithreading, objects with destructors, or every system failure mode.

## 8. Time and Space Analysis

Let **n = size**, **C = capacity**. Assume copying one element takes O(1), indexing and allocation operations are analyzed under the standard model, and domain logic cost on values is excluded from the data structure operation.

| Operation / characteristic | Fixed array | Geometrically growing dynamic array |
| --- | --- | --- |
| push when slots remain | **O(1)** | **O(1)** |
| push when full | Reports overflow in **O(1)** | May copy n elements, **O(n)** worst case |
| push over a sequence of insertions | **O(1)** per successful push before reaching C slots | **O(1) amortized** per push |
| pop when non-empty, no shrink | **O(1)** | **O(1)** |
| peek | **O(1)** | **O(1)** |
| is_empty, size | **O(1)** | **O(1)** |
| Element storage space | **Θ(C)** slots | **Θ(capacity)** slots at the given time |
| Extra space during expansion | No expansion | May temporarily require **O(n)** slots for the new buffer |

### Why Is Dynamic Array push O(1) Amortized?

Suppose capacity doubles each time. Starting from one slot, the capacity levels are 1, 2, 4, 8, 16, ... If each expansion must move all existing elements, the total number of moves across a sequence of n pushes is bounded by a geometric series:

\[
1+2+4+8+\cdots<2n.
\]

Together with n writes of new elements, the total work is **O(n)**. Dividing by n pushes, the **amortized** cost is **O(1)** per push. Starting at capacity 4 instead of 1 changes only a constant factor.

**Amortized is not probabilistic expectation:** it distributes the total cost across a whole sequence of operations; an individual push can still take O(n) when the buffer must be replaced. If an application has hard per-operation latency bounds, reallocation events must be handled separately—for example, by using a fixed-capacity stack or pre-reserving sufficient capacity.

### Why Can Growing by One Slot at a Time Become Θ(n²)?

If each full state adds only one slot and must copy all old data, n pushes can end up copying:

\[
1+2+\cdots+(n-1)=\frac{n(n-1)}{2}=\Theta(n^2).
\]

Hence, a **geometric** growth policy prevents most of the work from being spent on copying.

### Spare Capacity and Peak Memory

With a fixed array, space for C slots is reserved even when the stack is empty. With a dynamic array, space for capacity slots may exceed the element count n to keep pushes fast. After an append-only sequence under doubling, capacity is typically of the same order as n; however, **after many pops without shrinking**, capacity can remain very large even when n is small. Saying space is always O(n) in the current size is inaccurate in that case; **O(capacity)** is more precise.

When realloc must allocate a new buffer and copy data, both the old and new buffers may exist simultaneously, making **peak memory** higher than the memory for currently live elements.

### Locality and Address Lifetimes

Both array types store slots contiguously, so iterating from bottom to top can leverage multiple elements on the same cache line. Ordinary stacks mainly operate at one end, keeping the structure simple with low metadata overhead.

With a dynamic array, **element addresses can change on expansion**. In C, if realloc succeeds, never continue using old pointers into the pre-realloc region, **even if the numerical address appears unchanged**. Store indices and recompute addresses from the current buffer. With a fixed array, slot addresses remain stable as long as the containing object is neither moved nor freed.

## 9. Distinguishing the Stack Data Structure from the Call Stack

The two terms share a name but serve different roles:

- **Stack data structure:** a collection of elements manipulated in LIFO order; explicitly represented via an array or linked list.
- **Call stack:** the region and mechanism the runtime uses to manage function calls, return addresses, and part of local data.

Declaring a local FixedStack in C does not turn that object into the call stack; it remains simply **an object holding LIFO data**. Conversely, when writing a recursive algorithm, function calls use the call stack mechanism even if the program never creates a stack variable of its own.

A data stack is useful in **iterative DFS**, **bracket checking**, **expression conversion**, **undo/redo**, and simulating operations that require backtracking. Converting recursive DFS to iterative DFS with an explicit stack avoids function call-depth limits, though it still requires memory to hold unprocessed vertices/states.

## 10. When to Choose a Fixed Array, Dynamic Array, or Linked List?

| Criterion | Fixed array | Dynamic array | Singly linked list at head |
| --- | --- | --- | --- |
| Capacity | Explicit limit C | Grows up to resource limits | Depends on node allocation capacity |
| push/pop | O(1) within limit | push O(1) amortized, pop O(1) if no shrink | O(1) at head |
| Spare memory | Always reserves C slots | Reserves capacity slots, may have excess | Each node has next reference and allocator metadata |
| Element addresses | Stable while container does not move | May change when capacity grows | Nodes stay put over their lifetime but may be scattered |
| Locality | Contiguous slots | Contiguous slots | Depends on per-node allocation placement |
| Errors to handle | Overflow when full | Allocation failure / size overflow | Allocation, linking, and node lifetime errors |
| Implementation complexity | Usually simplest | Requires resizing logic | Requires managing nodes and pointers |

**Choose a fixed array** when a tight upper bound is known, memory must be budgeted upfront, and the application can reject elements past the limit. For instance, a protocol parser allowing at most 32 nesting levels.

**Choose a dynamic array** when depth is hard to predict, element count varies widely, and the dominant operations are push/pop/peek. It is usually a compact fit for traversal algorithms or expression processing.

**Consider a linked list** when nodes need stable individual addresses over their lifetime or you want to avoid moving a monolithic buffer. The trade-off is extra pointers, node allocations, and potentially worse memory locality.

### Application Example: Bracket Validation

To validate parentheses, square brackets, and curly braces in a string, push opening brackets onto a stack; on a closing bracket, pop and match it against the corresponding opening bracket:

~~~python
def valid_brackets(text):
    matching_open = {")": "(", "]": "[", "}": "{"}
    opening = set(matching_open.values())
    stack = []

    for ch in text:
        if ch in opening:
            stack.append(ch)
        elif ch in matching_open:
            if not stack or stack.pop() != matching_open[ch]:
                return False
    return not stack


print(valid_brackets("([]{})"))   # True
print(valid_brackets("([)]"))     # False
print(valid_brackets("(()"))      # False
~~~

For a string of length n, the algorithm reads each character once, and each push/pop at the end of the stack has O(1) amortized cost (or O(1) when not resizing). Total time is **O(n)**; auxiliary space is at most **O(n)** if n consecutive opening brackets appear. If a fixed stack of capacity C is used, you must explicitly handle the case where unclosed opening brackets exceed C; silently ignoring them would corrupt the check.

## 11. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Using buffer[size] in peek | Reads a slot not in the stack or out of bounds | When non-empty, top is buffer[size - 1]. |
| Decrementing size when size = 0 | Underflow, especially with unsigned integers | Check non-empty before decrementing. |
| Writing to buffer[size] when size = capacity | Buffer overflow | Fixed stack reports overflow; dynamic stack must expand successfully. |
| Incrementing size before expansion and hitting an error | Metadata mismatches buffer | Increment size only after writing succeeds. |
| Assigning buffer = realloc(buffer, ...) | May leak the old region when realloc fails | Use a temporary pointer variable, check, then assign. |
| Increasing capacity by one slot each time | Frequent copying, total can be Θ(n²) | Grow geometrically and check for integer overflow. |
| Using pop(0) on a Python list whose top is at the end | Breaks LIFO and can take O(n) | Both push and pop at the end. |
| Holding pointers into a dynamic buffer across expansion | Dangling/invalidated pointers | Store indices and recompute from current buffer. |
| Treating O(1) amortized as O(1) worst-case | Misjudges latency of a single push | Distinguish worst-case from amortized. |
| Ignoring object lifetimes on pop | May retain or free resources improperly | Follow ownership/destruction rules of the element type. |

## 12. Self-Check Exercises

**Exercise 1 — LIFO Trace.** An empty stack executes push(4), push(7), pop(), push(9), peek(), pop(). What do the two pops return, and what does peek return?

*Answer:* First pop returns **7**; peek returns **9**; final pop returns **9**. The stack retains [4].

**Exercise 2 — Fixed-Array Trace.** A stack has capacity 4. Execute push(A), push(B), push(C), pop(), push(D), push(E). What are size and top? Can you push(F)?

*Answer:* Stack is [A, B, D, E], **size = 4**, top is E. push(F) must report full without modifying existing elements.

**Exercise 3 — Underflow.** Why is reading buffer[--size] dangerous when size has type size_t and equals 0?

*Answer:* Unsigned integer wraps around to a huge value, causing out-of-bounds access. Check size > 0 first.

**Exercise 4 — Resizing.** A dynamic stack starts with size = 0, capacity = 0; first allocation reserves two slots, and subsequent expansions double. After five pushes, what are size and capacity? Which pushes trigger growth to four and eight slots?

*Answer:* **size = 5, capacity = 8**. The third push grows capacity from 2 to 4; the fifth push grows it from 4 to 8.

**Exercise 5 — Amortization.** Why can one push take O(n) while n pushes take only O(n) total when capacity doubles?

*Hint:* Total copying work across expansions is bounded by the geometric series 1 + 2 + 4 + ..., plus n writes of new elements.

**Exercise 6 — Choosing a Representation.** A device allows at most 32 nesting levels and must reject level 33; which stack should you choose? For DFS on a graph of unpredictable depth, what should you consider?

*Suggested answer:* A 32-slot fixed-array stack enforces the bound cleanly; DFS usually suits a dynamic array when depth is unknown upfront, while handling out-of-memory conditions.

**Exercise 7 — Element Addresses.** A C program holds a pointer to buffer[2], then a push triggers a successful realloc. May that pointer still be reused?

*Answer:* No. Recompute the address from the new buffer and a valid index.

**Exercise 8 — Bracket Checking.** For the text **([{}])**, when encountering `]`, what opening bracket on top is matched against it?

*Answer:* The bracket **[**. The inner curly braces have already been closed; `(` remains lower in the stack.

---

**Takeaways:** **A stack** is a **LIFO** contract; **fixed arrays** and **dynamic arrays** are just two representations. Under the size convention, the top is **buffer[size - 1]** when non-empty. Fixed arrays must report overflow when full; dynamic arrays can expand, making push **O(1) amortized** with individual **O(n)** cases. Whichever you choose, maintain **0 ≤ size ≤ capacity**, check for underflow, handle allocation failures, and manage reference lifetimes properly.
