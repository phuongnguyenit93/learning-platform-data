# Call Stack, Stack Frames, and Local Data

When a program is executing function A, function A calls B, and B calls C, the system must remember **which call is currently running**, **where to resume after C returns its result**, as well as the parameters and local variables of each invocation. A single function definition written in source code can still have multiple distinct **activations**, especially in recursion.

The **call stack** is a model for understanding how active calls are managed. Each call has a **stack frame (activation record)** containing or representing the information needed to execute and return. For ordinary synchronous calls, frames enter and exit according to the **last-in, first-out (LIFO)** rule.

We must distinguish the **conceptual model** from **actual memory layout**. In compiled languages like C, some local data and call information may be placed on the machine stack, yet the compiler may optimize them into registers or other regions. In Python, local names are typically bound to **object references** managed by the runtime; you cannot conclude every local object resides on the native stack.

This lesson belongs to the **Programs and Memory** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, connecting computational thinking, information representation, logic, algorithms, data structures, and complexity with how programs run on operating systems, networks, databases, and real-world problems.

## 1. Learning objectives

After this lesson, learners can:

1. Explain why a call stack is needed and the **LIFO** rule.
2. Distinguish a **function definition** from a **function call/activation**.
3. Describe the conceptual components of a **stack frame**, including parameters, local state, and continuation point.
4. Draw the call stack at a specific point in time and trace results as functions return.
5. Distinguish **name scope** from **object lifetime**.
6. Understand argument passing in Python, and the difference between **rebinding a name** and **mutating a mutable object**.
7. Distinguish the call stack, the **dynamic memory heap**, and an **explicit stack** created by the programmer.
8. Analyze **recursion depth**, call count, and frame memory.
9. Explain **stack unwinding** when an exception propagates across multiple calls.
10. Understand the impact of **closures, generators, async/await, and threads** on execution context.
11. Use tracebacks and tests to pinpoint at which step bad data appears.
12. Choose recursion, iteration, or an explicit stack suited to resource limits.

## 2. Why must a program remember where to return?

Consider the program:

~~~python
def square(x):
    return x * x

def add_then_square(a, b):
    total = a + b
    return square(total)

def main():
    result = add_then_square(2, 3)
    print(result)

if __name__ == "__main__":
    main()
~~~

Output:

~~~text
25
~~~

Execution flow:

~~~mermaid
flowchart TD
    A["main()"] --> B["add_then_square(2, 3)"]
    B --> C["square(5)"]
    C --> D["Return 25 to add_then_square"]
    D --> E["Return 25 to main"]
    E --> F["print(25)"]
~~~

While **square(5)** runs, **add_then_square** is waiting for it to return a result; **main** is in turn waiting for **add_then_square**. To resume properly, the runtime must preserve the state of the two unfinished calls.

### 2.1. Function definition vs. function call

**square** is the definition of a function. **square(5)** is one specific activation.

Calling **square(2)** and then **square(3)** are two different activations. During recursion, the same **factorial** definition can have multiple activations waiting on each other simultaneously, with different values of parameter `n`.

## 3. Call stack and the LIFO principle

A **stack** is a data structure supporting:

- **Push:** place an element on top.
- **Pop:** remove the top element.
- **Peek/top:** inspect the top element without removing it.

The **call stack** applies a similar organization to **the contexts of active calls**.

~~~text
           TOP OF CALL STACK (logical model)
        +----------------------------+
        | square(x = 5)              |
        +----------------------------+
        | add_then_square(a=2,b=3)   |
        | total = 5                  |
        +----------------------------+
        | main(): waiting for result |
        +----------------------------+
           BOTTOM OF ILLUSTRATION
~~~

When calling **square**, a new frame is pushed on top. When **square** returns its result, its context ends and the **add_then_square** call resumes. Afterward, that call returns to **main**.

The illustration does not claim the stack in process memory always has its **top at a higher address**; the layout only helps identify activation order.

## 4. What does a stack frame (activation record) contain?

A stack frame is state tied to **one execution**. Conceptual components may include:

| Component | Purpose |
| --- | --- |
| **Parameters** | Arguments of the current call |
| **Local names/values** | Data needed within the function's scope |
| **Continuation location** | Where control returns after the call finishes |
| **Caller info** | Restoring the previous calling context |
| **Intermediate values** | Data supporting expressions and statements |
| **Runtime state** | Exception info, VM, debugging, or optimization metadata |

Not all components reside in a single contiguous memory block. A **calling convention (ABI)** may pass arguments and results in registers; a compiler may omit some variables or keep them in registers.

### 4.1. One definition, multiple frames

~~~python
def greeting(name):
    message = "Xin chao " + name
    return message

a = greeting("Lan")
b = greeting("Minh")
~~~

The two calls have separate parameter and local variable values. There is no rule that the first call's **message** automatically becomes the next call's variable.

## 5. Tracing the stack step by step

For the program in Section 2:

| Time | Active frames (bottom → top) | What is happening |
| --- | --- | --- |
| T1 | main | Preparing to call add_then_square |
| T2 | main → add_then_square | a=2, b=3, total=5 |
| T3 | main → add_then_square → square | x=5; square computes 25 |
| T4 | main → add_then_square | square just returned 25 |
| T5 | main | add_then_square just returned 25 |
| T6 | None of the frames above remain | main has completed |

### 5.1. Where does each value travel?

- **a, b, and total** belong to the `add_then_square` call.
- **x** belongs to the `square` call.
- After `square` returns 25, the result is passed to the expression **return square(total)**.
- After `add_then_square` returns 25, the name **result** in `main` is bound to that result.
- **main** then calls `print`.

What learners should observe is that **a suspended call does not lose the local names it needs while a child call runs**.

## 6. Return and the resumption point

~~~python
def multiply(a, b):
    return a * b

def calculate():
    x = 10
    y = multiply(x, 3)
    z = y + 4
    return z

print(calculate())  # 34
~~~

While `multiply` runs, `calculate` must **wait for the result** before knowing what `y` equals. After `multiply` returns 30, `calculate` resumes at the assignment to `y`, then computes `z=34`.

### 6.1. Two meanings of return

An ordinary **return** statement:

1. Provides a value to the calling expression.
2. Ends the current call, transferring control back to the caller.

Without an explicit `return`, a Python function returns **None**:

~~~python
def display_total(total):
    print(total)

result = display_total(42)
print(result)  # None
~~~

**print** produces an output side effect; it does not replace **return**.

### 6.2. Where the return value is stored is an implementation detail

In machine code, a result may be passed via a register or a specific memory location per the ABI. The illustration "values travel from child frame to parent frame" is a **logical model**, not a description of the physical location of individual bytes.

## 7. Scope: where is local data visible?

~~~python
def calculate_total(scores):
    total = 0
    for score in scores:
        total += score
    return total

print(calculate_total([10, 20]))  # 30

# print(total)  # NameError outside the function.
~~~

**total** is a local name inside `calculate_total`. Outside the function, that name does not automatically have meaning.

### 7.1. Scope and lifetime are different

- **Scope:** the region of source code in which a name can be resolved according to language rules.
- **Lifetime:** the duration for which an object, value, or execution context remains alive in the runtime.

A locally scoped name can still **point to an object that lives on after the function finishes**.

### 7.2. Each call has its own bindings

~~~python
def add_one(value):
    result = value + 1
    return result

first = add_one(5)
second = add_one(10)
~~~

The two calls produce 6 and 11. One call does not share the local name **result** with the other in the sense of sharing the same activation binding.

## 8. Parameters and per-call data

~~~python
def is_passing(score, threshold):
    return score >= threshold

a = is_passing(80, 70)
b = is_passing(60, 70)
~~~

The two calls have separate parameter sets. The threshold choice is passed explicitly; there is no need to read a global variable that could change unexpectedly.

### 8.1. Languages pass parameters differently

- **C:** ordinary parameters are passed by value; a **pointer** is also a value passed, through which the pointed-to object can be accessed.
- **Python:** parameter names are bound to **the objects received from the caller**, often called *call by sharing*.
- Some languages support pass-by-reference or out parameters with different semantics.

Therefore, the statement "functions always copy all input data" is inaccurate.

### 8.2. Units and data invariants

A function expecting **timeout_seconds** must not be passed milliseconds without conversion. Even though both are numbers, their business meanings differ. A function contract must state **types, units, value ranges, and side effects**.

## 9. Python: rebinding a name vs. mutating a mutable object

### 9.1. Rebinding a parameter

~~~python
def increase(value):
    value = value + 1
    return value

number = 10
new_number = increase(number)

print(number)       # 10
print(new_number)   # 11
~~~

Rebinding the name **value** inside the function does not rebind the caller's name **number**.

### 9.2. Mutating a shared object

~~~python
def append_score(scores):
    scores.append(90)

original_scores = [70, 80]
append_score(original_scores)

print(original_scores)  # [70, 80, 90]
~~~

Parameter **scores** and name **original_scores** reference the same list object. **append** mutates the list, so the result is observed in both places.

### 9.3. Reference diagram

~~~mermaid
flowchart LR
    Caller["original_scores (caller)"] --> L["List [70, 80]"]
    Callee["scores (callee)"] --> L
~~~

The diagram shows **two distinct names, one object**. When the list is mutated, there is no requirement to rebind the name in the caller.

### 9.4. Copying to avoid unintended mutation

~~~python
def with_new_score(scores, score):
    copied = scores.copy()
    copied.append(score)
    return copied

a = [70, 80]
b = with_new_score(a, 90)

print(a)  # [70, 80]
print(b)  # [70, 80, 90]
~~~

Copying takes **O(n)** time and memory for `n` elements. **list.copy** is a shallow copy: nested inner objects can still be shared.

## 10. Local names disappear while objects may stay alive

~~~python
def build_scores():
    scores = [75, 80, 90]
    return scores

saved_scores = build_scores()
print(saved_scores)  # [75, 80, 90]
~~~

After `build_scores` returns, that call context is no longer active. However, the list has a reference in **saved_scores**, so it remains usable.

**Do not infer that all data created in a function is destroyed when its stack frame ends.**

### 10.1. Aliases

~~~python
first = {"score": 80}
second = first
second["score"] = 95

print(first["score"])  # 95
~~~

Both names reference the dictionary; changes via **second** also appear when reading via **first**.

### 10.2. Memory reclamation

In a garbage-collected environment, an object can remain alive as long as effective references keep it alive. CPython also uses **reference counting** and a cycle collector.

Do not rely on exact object destruction timing in a Python runtime as a business contract, especially for files, sockets, or database connections.

## 11. Call stack, memory heap, and data stack differ

Three easily confused terms:

1. **Call stack:** contexts of active function calls.
2. **Memory heap:** region/mechanism for dynamically allocating objects.
3. **Stack data structure:** a LIFO structure built by the programmer, e.g., a list using `append`/`pop`.

In addition, a **heap data structure** for priority queues is another structure altogether, not the memory heap.

### 11.1. Process memory model

~~~text
+------------------------------------------+
| Program code and runtime data            |
+------------------------------------------+
| Dynamically allocated data/objects       |
+------------------------------------------+
| Mapped regions, libraries, other res.    |
+------------------------------------------+
| Execution stack of a thread              |
+------------------------------------------+
~~~

The figure above is **not a fixed address map** for every process. In reality there may be multiple stacks, multiple dynamic allocation regions, mapped regions, and layouts depending on the OS.

### 11.2. Comparison table

| Criterion | Call stack context | Memory heap |
| --- | --- | --- |
| Purpose | Holds call state and continuation point | Manages allocated data with flexible lifetimes |
| Conceptual lifetime | Tied to call execution duration | Follows references, ownership, or memory management |
| Termination mechanism | Completion, return, or unwind | GC/free/allocator and runtime rules |
| Example | `factorial(n=3)` waiting on `factorial(2)` | List returned to caller and kept in use |

### 11.3. Do not equate local variables with the native stack

In C, automatic variables may be stored on the stack, yet can also reside in registers or be optimized away. In Python, local bindings typically reference objects allocated and managed by the runtime. Distinguish **logical scope** from **physical location**.

## 12. Local variables, registers, and compiler optimizations

Compilation tools can transform how code executes while preserving language-specified behavior:

- A local variable may be kept in a **register**.
- A temporary variable may not need its own memory location.
- A small call may be **inlined** in some cases.
- Return values may be passed via registers or other mechanisms.
- A debugger may show some optimized-out variables no longer exist as distinct memory slots.

Thus, **the stack frame in this lesson is a model for reasoning**, not a specification that every runtime builds identical physical frames for each source-level call.

## 13. Shadowing: same name, different binding

~~~python
threshold = 70

def local_threshold():
    threshold = 80
    return threshold

print(local_threshold())  # 80
print(threshold)          # 70
~~~

The local name **threshold** shadows the module-level name. The two bindings are distinct.

### 13.1. `global`

~~~python
total = 0

def add_to_global(value):
    global total
    total += value

add_to_global(5)
print(total)  # 5
~~~

**global** makes reassignment affect the module-level binding. This creates dependence on state from previous calls.

### 13.2. A more explicit approach

~~~python
def add_to_total(current_total, value):
    return current_total + value

total_a = add_to_total(0, 5)
total_b = add_to_total(0, 10)
~~~

Not every global variable is bad: constants or shared components with proper lifecycles and synchronization can still be reasonable. Risk usually comes from **implicitly mutated mutable state**.

## 14. Closures: a function retaining data after its enclosing function ends

~~~python
def make_multiplier(factor):
    def multiply(value):
        return factor * value
    return multiply

double = make_multiplier(2)
triple = make_multiplier(3)

print(double(5))  # 10
print(triple(5))  # 15
~~~

When **make_multiplier(2)** returns, that call frame is no longer active. Yet the returned **multiply** function can still access the **factor=2** binding in its lexical environment. This is a **closure**.

Closures do not require the runtime to keep the entire old frame on the native call stack. Needed data can be managed by a separate mechanism.

### 14.1. `nonlocal`

~~~python
def make_counter():
    count = 0

    def next_value():
        nonlocal count
        count += 1
        return count

    return next_value

counter_a = make_counter()
counter_b = make_counter()

print(counter_a())  # 1
print(counter_a())  # 2
print(counter_b())  # 1
~~~

The two calls to `make_counter` have two independent `count` states. A local name in an enclosing scope can continue existing through **bindings retained by closures**.

## 15. Recursion creates multiple frames for the same function

~~~python
def factorial(n):
    if type(n) is not int or n < 0:
        raise ValueError("n phai la so nguyen khong am")
    if n <= 1:
        return 1
    return n * factorial(n - 1)

print(factorial(4))  # 24
~~~

Call chain:

~~~text
factorial(4)
  needs 4 * factorial(3)
    needs 3 * factorial(2)
      needs 2 * factorial(1)
        factorial(1) -> 1
      factorial(2) -> 2
    factorial(3) -> 6
  factorial(4) -> 24
~~~

### 15.1. Stack shape at deepest point

~~~text
             TOP
        +----------------+
        | factorial(1)   |
        +----------------+
        | factorial(2)   |
        | waiting n=1    |
        +----------------+
        | factorial(3)   |
        | waiting n=2    |
        +----------------+
        | factorial(4)   |
        | waiting n=3    |
        +----------------+
            BOTTOM
~~~

Even with the same **factorial** definition, different `n` parameter values belong to individual calls.

### 15.2. Correctness conditions for recursion

Recursion needs:

1. A **base case** with a direct result.
2. A **recursive step** that reduces the problem.
3. An argument that valid inputs **make progress toward the base case**.

Without a base case or valid progress, calls can continue until resource limits are exceeded.

## 16. Indirect recursion

~~~python
def is_even(n):
    if n == 0:
        return True
    return is_odd(n - 1)

def is_odd(n):
    if n == 0:
        return False
    return is_even(n - 1)

print(is_even(4))  # True
print(is_odd(5))   # True
~~~

The example assumes `n` is a non-negative integer. For negative `n`, repeatedly subtracting 1 never reaches 0.

Calls can follow the chain:

~~~text
is_even(4)
  -> is_odd(3)
    -> is_even(2)
      -> is_odd(1)
        -> is_even(0)
~~~

**Indirect recursion** occurs when functions call each other, forming a call path back to the initial function. It still creates multiple frames with their own parameters.

In practice, parity checks on integers only need **n % 2 == 0** rather than recursing over `n`.

## 17. Total call count is not equal to stack depth

To evaluate memory, distinguish:

- **Total function calls:** affects time cost.
- **Simultaneously active frames:** determines **stack depth**.
- **Data held by frames:** can increase actual memory usage.

### 17.1. Factorial

`factorial(n)` has O(n) calls and O(n) depth in the simple model.

### 17.2. Halving

~~~python
def count_halvings(n):
    if type(n) is not int or n < 1:
        raise ValueError("Can so nguyen duong")
    if n == 1:
        return 0
    return 1 + count_halvings(n // 2)
~~~

At each step `n` roughly halves: **O(log n)** calls, **O(log n)** depth.

### 17.3. Naive recursive Fibonacci

~~~python
def fibonacci_naive(n):
    if n <= 1:
        return n
    return fibonacci_naive(n - 1) + fibonacci_naive(n - 2)
~~~

Total work grows **exponentially** because many states are recomputed; yet the deepest single branch only has O(n) active frames simultaneously.

### 17.4. Reference table

| Pattern | Typical time | Stack depth |
| --- | --- | --- |
| Decrease n by 1, one child call | O(n) | O(n) |
| Halve n, one child call | O(log n) | O(log n) |
| Split into two halves, linear work per level | O(n log n) | O(log n) |
| Naive recursive Fibonacci | Exponential | O(n) |

Estimates assume basic operations on machine-sized numbers cost constant time and exclude large data copies inside each frame.

## 18. Recursion limits and stack overflow

~~~python
def countdown(n):
    if n == 0:
        return
    countdown(n - 1)

# countdown(100000) may exceed the recursion limit.
~~~

In CPython, Python recursive calls are typically bounded and can raise **RecursionError** when too deep. A program with native code or another runtime may risk **stack overflow** or unexpected termination; do not treat `RecursionError` as a mechanism that automatically makes a recursive algorithm right.

### 18.1. Do not raise limits arbitrarily

Increasing the recursion limit can increase resource consumption and does not fix infinite recursion. Proper fixes may be:

- Verify the base case.
- Use iteration.
- Use an explicit stack.
- Bound data depth.
- Track `visited` when traversing potentially cyclic structures.

### 18.2. Running out of stack vs. running out of heap

An algorithm can:

- Use too many **call frames**, causing stack/depth errors.
- Retain too many **objects**, causing dynamic allocation out-of-memory.
- Hit both if it both recurses deeply and creates large data at each level.

You must identify which resource grows first before picking a solution.

## 19. Converting factorial to iteration

~~~python
def factorial_iterative(n):
    if type(n) is not int or n < 0:
        raise ValueError("Can so nguyen khong am")

    result = 1
    for value in range(2, n + 1):
        result *= value

    return result

print(factorial_iterative(4))  # 24
~~~

Comparison:

| Criterion | Recursion | Iteration |
| --- | --- | --- |
| Multiplications in n in simple model | Θ(n) | Θ(n) |
| Simultaneously active frames | Θ(n) | O(1) |
| Memory for control state | O(n) | O(1) |
| Recursion limit risk | Yes for large n | Independent of iteration count |

For arbitrary-precision integers, `n!` grows in bit length with `n`; do not infer total bit-level cost is just O(n), since each multiplication is no longer constant-time.

## 20. Using an explicit stack for tree traversal

Some recursive algorithms can use a **stack data structure** instead:

~~~python
def preorder(tree, root):
    stack = [root]
    result = []

    while stack:
        node = stack.pop()
        result.append(node)

        for child in reversed(tree.get(node, [])):
            stack.append(child)

    return result


tree = {
    "A": ["B", "C"],
    "B": ["D", "E"],
    "C": [],
    "D": [],
    "E": [],
}
print(preorder(tree, "A"))
# ['A', 'B', 'D', 'E', 'C']
~~~

The algorithm's stack here holds **tree nodes**, not function call frames. To traverse **left first**, we push the **right child first**, because a stack is LIFO.

The example assumes the data is an **acyclic tree**. If applied to general graphs, a **visited** mechanism is needed to avoid infinite loops.

### 20.1. Switching to an explicit stack does not eliminate memory cost

A wide tree or an algorithm with many pending work items can still need O(V) memory for the stack or `visited`. The main benefit is **avoiding `n` language recursion levels on deep data**, not magically turning large data into O(1) RAM.

## 21. Exceptions and stack unwinding

~~~python
def parse_score(text):
    return int(text)

def load_score(row):
    return parse_score(row["score"])

def main():
    try:
        score = load_score({"score": "invalid"})
        print(score)
    except ValueError:
        print("Diem khong hop le")

main()
~~~

`int("invalid")` raises **ValueError**. `parse_score` does not return normally; the exception propagates through `load_score` to **except ValueError** in `main`.

~~~text
main
  -> load_score
    -> parse_score
       ValueError
    <- unwind
  <- unwind
main catches error and continues along except branch
~~~

### 21.1. What is stack unwinding?

When an exception is not handled immediately, the runtime exits calling contexts under its exception mechanism until it finds a matching handler or terminates the top-level call.

Functions along the path **do not necessarily execute normal returns**. Traceback info can record the call chain where the error occurred.

### 21.2. `finally`

~~~python
def example():
    try:
        return "ok"
    finally:
        print("cleanup")

print(example())
# cleanup
# ok
~~~

The `finally` block executes when leaving `try` via normal control paths, including `return` and exceptions. However, there is no guarantee it runs if the process is forcibly terminated at the OS level.

Avoid placing **return** inside `finally` merely for cleanup, as it can mask pending exceptions or return values.

## 22. Cleaning up resources differs from popping a frame

A function may open:

- Files.
- Network sockets.
- Database connections.
- Transactions.
- Synchronization locks.

A call frame ending **does not automatically guarantee** every external resource is closed or rolled back per policy.

### 22.1. Context managers

~~~python
def read_first_line(path):
    with open(path, "r", encoding="utf-8") as stream:
        line = stream.readline()
        return line.rstrip("\n")
~~~

**with** uses the context manager protocol to run resource-closing steps upon exiting the block along normal paths, including `return` or exceptions.

### 22.2. Transactions

~~~python
def update_score(repository, student_id, score):
    with repository.transaction():
        repository.update_score(student_id, score)
~~~

This is **illustrative repository interface code**. You must verify whether the context manager **commits on success and rolls back on error** or handles another policy. Protecting database consistency is the responsibility of transaction design, not an automatic property of the call stack.

## 23. Closures and tracebacks can retain references

A call ending does not mean every object it used is freed immediately:

- **Closures** can retain bindings in outer scopes.
- **Generators/coroutines** can retain suspended state.
- **Tracebacks/frame objects** can retain diagnostic info and references.
- A **returned value** can be retained by the caller for a long time.

If a program retains many tracebacks or callbacks with large payloads, memory can grow not because **the call stack is deep**, but because **objects still have references keeping them alive**.

Do not assume CPython frame layout details remain identical across all versions.

## 24. Each thread has its own execution stack

In common threading models, each **thread** has its own execution stack to manage its call chain, yet threads can **share process objects and resources**.

~~~text
Process
├── Thread A
│   └── stack: handle_request -> validate
├── Thread B
│   └── stack: worker -> process_task
└── Shared data region per runtime model
    ├── Cache
    ├── Mutable objects
    └── Connections and resources
~~~

### 24.1. Separate locals do not guarantee thread safety

~~~python
def add_result(results, value):
    results.append(value)
~~~

Two threads can call the function with the same **results**. Parameter names belong to each call, yet the list object is shared. Therefore, you must consider **synchronization levels and thread-safety contracts**.

### 24.2. Race condition

~~~text
Thread A reads counter=5
Thread B reads counter=5
Thread A computes and writes 6
Thread B computes and writes 6
Result: 6 instead of 7
~~~

This is a non-atomic read–modify–write scenario under shared state. Fixes may involve locks, atomic operations, message passing, or transactions, depending on the environment.

You cannot infer "using locals" means "no races" when a local references a shared object.

## 25. Generators and async: suspendable state

### 25.1. Generators

~~~python
def numbers():
    current = 1
    yield current
    current += 1
    yield current

generator = numbers()
print(next(generator))  # 1
print(next(generator))  # 2
~~~

**yield** suspends the generator and preserves the state needed to resume next time. It is not like a **return that permanently ends** execution.

### 25.2. Asynchronous coroutines

~~~python
async def fetch_then_process(client):
    response = await client.fetch()
    return response["value"] * 2
~~~

This illustrates an asynchronous interface. Upon hitting **await**, the coroutine can yield control and resume once the result is ready. Needed state is saved by runtime mechanisms.

### 25.3. Logical stack vs. native stack

A suspended coroutine does not necessarily keep a chain of frames on an active native stack. The virtual machine can represent continuation state using dedicated objects or structures.

Thus **the synchronous call stack model** remains useful, yet does not fully describe the lifecycle of every coroutine and generator.

## 26. Different languages and runtimes implement things differently

| Environment | Core model | Inferences to avoid |
| --- | --- | --- |
| **C/C++** | Automatic storage duration, ABI, native stack, pointers | Do not claim every local has a fixed stack slot |
| **JVM/Java** | Each thread has a JVM stack and frames per VM model | Do not equate objects with frame slots |
| **Python/CPython** | Frames/bindings and runtime-managed objects | Do not equate locals with native stack regions |
| **JavaScript** | Execution contexts, closures, event loop | Do not assume async maintains one physical call chain |
| **Go** | Goroutines and runtime-managed stacks | Do not treat a goroutine as a fixed OS thread |

### 26.1. Tail-call optimization

A call in tail position of a function can be optimized to avoid frame growth in some languages/runtimes. However, **not every environment guarantees tail-recursion optimization**.

Do not rely on CPython automatically turning tail recursion into a loop to avoid `RecursionError`.

## 27. Lifetime and ownership: C vs. Python example

In C:

~~~c
int* invalid_pointer(void) {
    int local = 42;
    return &local;  /* Invalid: local's lifetime ends upon return. */
}
~~~

The **local** object has automatic lifetime ending when leaving the function. Using that address to access the value after return is invalid under language rules.

Safe approach for this example:

~~~c
int valid_value(void) {
    int local = 42;
    return local;
}
~~~

In Python:

~~~python
def make_list():
    result = [1, 2, 3]
    return result
~~~

The list can keep living after the function returns because the object is runtime-managed and the caller retains a reference to it.

**The two languages have different lifetime rules**; do not impose C's memory-region model on every Python object.

## 28. Reading stack traces to debug

~~~python
def parse_percentage(text):
    return int(text)

def validate_record(row):
    return parse_percentage(row["percentage"])

def import_records(rows):
    for row in rows:
        validate_record(row)

import_records([{"percentage": "not-a-number"}])
~~~

When `ValueError` occurs, the traceback shows the call path:

~~~text
import_records
  -> validate_record
    -> parse_percentage
       ValueError
~~~

### 28.1. Investigation workflow

1. Identify the **exception type** and immediate cause.
2. Inspect the **frame/call site** where the error arose.
3. Trace backward through arguments at each step.
4. Check against the function's **data contract**.
5. Write a reproducing test and fix at the appropriate boundary.

### 28.2. Do not swallow errors

Catching every **Exception** and returning `None` can prevent callers from distinguishing **missing data**, **invalid data**, and **infrastructure failures**.

### 28.3. Beware sensitive information

Logs and tracebacks can contain sensitive paths, arguments, or objects; control what gets logged. Do not print tokens, passwords, secret keys, or sensitive personal data just for debugging convenience.

## 29. Memory, depth, and input safety

With external data such as deeply nested JSON trees, multi-level nested documents, or cyclic graphs, an unbounded recursive program can consume excessive resources.

You should define:

- **Depth limits** suited to the problem.
- **Element/edge count limits** processed.
- A **visited** mechanism if structures may contain cycles.
- **Timeouts and memory limits** for large tasks.
- Clear error reporting when requests exceed limits.

In manually memory-managed languages, writing past buffer bounds can also cause memory corruption, including overwriting control info. System protections do not replace bounds checks and safe design.

## 30. End-to-end example: call chain when aggregating scores

A service wants to compute the pass ratio of learners:

~~~python
def validate_score(score):
    if type(score) is not int or not 0 <= score <= 100:
        raise ValueError("Diem phai la int trong [0, 100]")
    return score


def passing_count(scores, threshold):
    count = 0
    for score in scores:
        checked = validate_score(score)
        if checked >= threshold:
            count += 1
    return count


def passing_ratio(scores, threshold=70):
    if not scores:
        return None
    count = passing_count(scores, threshold)
    return count / len(scores)


def main():
    scores = [65, 80, 90]
    ratio = passing_ratio(scores, threshold=70)
    print(ratio)


if __name__ == "__main__":
    main()
~~~

Output:

~~~text
0.6666666666666666
~~~

### 30.1. Frame chain

~~~mermaid
flowchart TD
    A["main"] --> B["passing_ratio"]
    B --> C["passing_count"]
    C --> D["validate_score"]
    D --> E["Return score to passing_count"]
    E --> F["Return count=2 to passing_ratio"]
    F --> G["Return ratio=2/3 to main"]
    G --> H["print"]
~~~

Each call to **validate_score** runs for 65, 80, and 90 and completes before the next. Thus there are **three total calls**, yet never three `validate_score` frames alive simultaneously in this loop.

### 30.2. Local data at each step

- **scores** in `main` and helper functions are distinct names that can reference the same list.
- **count** belongs to one `passing_count` call.
- **checked** is reassigned across iterations of **the same call**.
- **ratio** in `main` is only assigned after `passing_ratio` completes.

In Python, a **for** loop does not create a new function scope; the variable **checked** belongs to `passing_count`'s scope.

### 30.3. Empty-data path

If `scores=[]`, `passing_ratio` returns **None** and never calls `passing_count`. The call stack for this run is **shallower** than for a non-empty list.

### 30.4. Invalid-data case

If a score is 120, `validate_score` raises **ValueError** and the exception propagates through `passing_count` and `passing_ratio` unless handled in a suitable frame.

### 30.5. Complexity

For `n` scores assuming O(1) machine-number comparisons:

- **passing_count**: O(n) time.
- **passing_ratio**: O(n) time when `n>0`.
- **Call depth**: O(1) in `n`.
- **Active frame memory**: O(1) in `n` in this model, excluding the input list.

This clearly illustrates **n function calls** does not imply **n simultaneously active frames**.

## 31. Testing logic and edge cases

~~~python
def test_passing_ratio():
    assert passing_ratio([65, 80, 90], 70) == 2 / 3
    assert passing_ratio([70], 70) == 1.0
    assert passing_ratio([69], 70) == 0.0
    assert passing_ratio([], 70) is None


def test_invalid_score():
    try:
        passing_ratio([65, 120, 90], 70)
    except ValueError:
        pass
    else:
        raise AssertionError("Phai tu choi diem sai")
~~~

### 31.1. Contract limitation of the example

The illustrative function **does not yet check `threshold`** is in `[0,100]`. If receiving `threshold` from an API or untrusted data, add validation at the appropriate boundary.

This is a **data contract** issue, not a call-stack issue; stating limitations clearly prevents confusing teaching code with a complete production implementation.

### 31.2. Verifying input is not mutated

~~~python
scores = [65, 80, 90]
before = scores.copy()

ratio = passing_ratio(scores)

assert scores == before
assert ratio == 2 / 3
~~~

These functions do not intentionally mutate the list; however, nothing prevents another part of a program from mutating the shared object without proper contracts or synchronization.

## 32. Misconceptions to avoid

| Misconception | Why is it wrong? | Accurate understanding |
| --- | --- | --- |
| A function has only one frame | Recursion creates multiple calls to the same definition | Frames attach to **invocations** |
| The call stack stores every object | Objects can live independently of frames | Distinguish frames from dynamic memory |
| Every local resides physically on the native stack | Runtimes/compilers have multiple implementation strategies | Local is a scope/binding concept |
| When a function returns, all data immediately vanishes | Objects can be returned or retained by closures | Lifetime depends on references/ownership |
| Rebinding a Python parameter changes the caller's variable | Rebinding differs from mutation | Check whether an object is shared |
| Returning a list means returning a copy | Usually the same referenced object is returned | Copy when the contract requires |
| The call stack is the same as a list stack you create | One manages calls, the other stores algorithm data | Both are LIFO yet serve different roles |
| Total `n` calls means depth `n` | Sequential calls finish one frame before the next | Count the deepest path |
| Recursion always uses O(n) stack | Can be O(log n) or another level | Analyze input reduction rate |
| Catching `Exception` frees all resources automatically | Explicit close/rollback mechanisms are needed | Use `with`/`finally`/transactions |
| Threads have separate locals so they are thread-safe | The same mutable object can be shared | Consider races and synchronization |
| `await` always preserves a native stack | Coroutines can store state separately | Distinguish continuations from physical stacks |
| Tracebacks are safe to print with any data | Can leak sensitive info and retain references | Log under control |

## 33. Practice exercises

### Exercise 1 — Tracing the call stack

~~~python
def double(x):
    return x * 2

def add_three(x):
    return double(x + 3)

def run():
    return add_three(4)
~~~

Compute `run()` and write the logical call stack at the moment `double` is running.

### Exercise 2 — Separate local frames

Function `f(x)` creates **total=x+1**, then returns `total`. If `f(1)` and `f(10)` are called sequentially, is `total` in both calls the same binding?

### Exercise 3 — Print vs. return

~~~python
def show_total(a, b):
    print(a + b)

result = show_total(2, 3)
~~~

What is `result`? Why does the screen display 5 yet `result` does not equal 5?

### Exercise 4 — Shadowing

~~~python
value = 10

def get_value():
    value = 20
    return value

print(get_value())
print(value)
~~~

Predict both outputs.

### Exercise 5 — Aliasing

~~~python
def append_score(scores):
    scores.append(100)

data = [70]
append_score(data)
print(data)
~~~

Predict the output and write how to return a new list without modifying `data`.

### Exercise 6 — Object lifetime

~~~python
def make_list():
    values = [1, 2, 3]
    return values

answer = make_list()
~~~

Why does `answer` remain usable after `make_list` ends?

### Exercise 7 — Closure

~~~python
def make_counter():
    count = 0
    def next_value():
        nonlocal count
        count += 1
        return count
    return next_value

a = make_counter()
b = make_counter()
print(a(), a(), b())
~~~

Predict the output and explain scope/lifetime.

### Exercise 8 — Recursive factorial

For `factorial(4)`, list the `n` parameters of frames at the deepest point and the order of return values.

### Exercise 9 — Call count vs. depth

Why does naive recursive Fibonacci have an exponential total call count yet only O(n) simultaneous depth?

### Exercise 10 — Halving recursion

Write an iterative version counting how many times a positive integer is halved until reaching 1, then compare auxiliary memory with the recursive version.

### Exercise 11 — Tree traversal

Tree A has children B and C; B has children D and E. When using a LIFO stack for preorder and wanting left-first, in what order must the two children be pushed?

### Exercise 12 — Exceptions

~~~python
def parse(x):
    return int(x)

def load():
    return parse("not-number")

def main():
    try:
        return load()
    except ValueError:
        return "invalid"
~~~

What does `main()` return and which frames are unwound?

### Exercise 13 — Resource cleanup

Why is opening a file with **with** safer when a function has multiple returns/exceptions than calling `open` and only calling `close` on the final line?

### Exercise 14 — Threads and locals

Two threads both call `update(shared_dict)`. Parameter `data` in each call is a local variable yet references the same `shared_dict`. Can you conclude there is no race condition?

### Exercise 15 — Generators

A generator yields a value and reuses a local variable on the next `next` call. Why does the model "when a function returns, all locals vanish" fail to fully describe this behavior?

### Exercise 16 — Resource limits

An API recursively traverses a JSON tree hundreds of thousands of levels deep. List at least three risks or protective measures.

### Exercise 17 — Python vs. C

Why is returning the address of an automatic local variable in C dangerous, whereas returning a list from a Python function can be valid?

### Exercise 18 — Complexity

A loop calls `validate_record` 1,000,000 times **sequentially**. Are there 1,000,000 simultaneous `validate_record` frames? Distinguish total calls from depth.

## 34. Solution hints

**Exercise 1.** `add_three(4)` calls `double(7)`, result **14**. Logical stack: **run → add_three → double**.

**Exercise 2.** No. The two calls create two contexts, returning **2** and **11** respectively.

**Exercise 3.** `result` is **None** because the function only prints. Printing to screen does not make a function return 5.

**Exercise 4.** Prints **20** then **10**. The local name in `get_value` shadows the module-level name without rebinding the outer variable.

**Exercise 5.** Prints **[70,100]**. Returning a new copy:

~~~python
def with_appended_score(scores):
    copied = scores.copy()
    copied.append(100)
    return copied
~~~

**Exercise 6.** The caller receives a reference to the list, so the object stays alive while **answer** holds it; the scope of local name `values` has ended.

**Exercise 7.** Prints **1 2 1**. Two calls to `make_counter` create independent `count` bindings; closures retain the environment needed for `next_value`.

**Exercise 8.** At the deepest point there are **n=4,3,2,1**. Return values going back up: **1 → 2 → 6 → 24**.

**Exercise 9.** Branching calls create huge total work across branches processed one after another. Along any single deepest call path, the number of waiting frames in `n` is only O(n).

**Exercise 10.** Example:

~~~python
def count_halvings_iterative(n):
    if type(n) is not int or n < 1:
        raise ValueError("Can so nguyen duong")
    steps = 0
    while n > 1:
        n //= 2
        steps += 1
    return steps
~~~

Time O(log n), control memory O(1) in the simple model. Recursion has O(log n) frames.

**Exercise 11.** Push **right child first**, then **left child**. Preorder: **A, B, D, E, C**.

**Exercise 12.** `main` returns **"invalid"**. `ValueError` is raised in `parse`, propagates up through `load`, and is caught by `main`; `parse` and `load` do not complete via normal `return`.

**Exercise 13.** Context managers handle block exit including returns or exceptions along normal paths; a `close` at the end could be bypassed.

**Exercise 14.** No. The local names are separate yet can reference the same `shared_dict` and mutate the same object; synchronization must be considered.

**Exercise 15.** `yield` suspends and preserves needed state; the next `next` resumes from the suspension point rather than starting fresh like an ordinary new call.

**Exercise 16.** Risks: recursion/stack limit, high CPU and memory, cyclic data if allowed by model, denial of service. Measures: explicit stack, depth/size limits, `visited` when needed, timeouts, and controlled error reporting.

**Exercise 17.** In C, a local's automatic lifetime ends after the function returns; its address is no longer valid to access. In Python, a list is a runtime-managed object that remains alive while the caller holds a reference.

**Exercise 18.** No. There are **1,000,000 total calls**, yet each finishes before the next. The depth of `process_records → validate_record` is constant in the record count; call count does not equal simultaneous frames.

## 35. Self-check checklist

### Control flow

- [ ] Distinguished a function definition from **one invocation**?
- [ ] Can draw active frames at a specific point in time?
- [ ] Know where a parent call resumes after a child function returns?
- [ ] Distinguished `return`, `print`, and `raise`?
- [ ] Understand LIFO order in synchronous call chains?

### Data and memory

- [ ] Distinguished **scope, binding, and lifetime**?
- [ ] Distinguished **rebinding a parameter** from **mutating an object**?
- [ ] Are any objects surviving after the function returns?
- [ ] Are closures, tracebacks, or generators retaining data?
- [ ] Avoided claiming "all locals always reside on the native stack"?
- [ ] Distinguished call stack, memory heap, and explicit stack?

### Resources

- [ ] Counted total calls separately from **maximum depth**?
- [ ] Does recursion have a base case and guaranteed progress?
- [ ] Accounted for large data retained by frames?
- [ ] Set depth limits for untrusted inputs?
- [ ] Used `with`/`finally`/transactions appropriately for resources?
- [ ] Considered races when multiple calls access a mutable object?

### Practice

- [ ] Aware of the runtime's recursion limit?
- [ ] Able to convert to an explicit stack when needed?
- [ ] Understand async/generators differ from terminating returns?
- [ ] Know how to read stack traces without exposing sensitive data?
- [ ] Tested empty data, wrong types, large depth, and exceptions?

## 36. Summary

The **call stack** lets programs keep track of active calls: new frames are activated, older frames wait, and when a child call finishes, the parent context resumes. A **stack frame** is tied to **a specific activation**, not merely the function definition in source code.

**Local variable scope** differs from **object lifetime**. A local name can go out of scope when a function returns, while a returned object, closure-captured variable, or suspended generator remains. Physical data placement depends on compilers, virtual machines, operating systems, and runtimes, so you must distinguish the logical stack model from actual byte layout.

Recursion makes multiple waiting frames explicit, yet risks exceeding stack limits; iteration and explicit stacks are suitable alternatives for deep problems. Exceptions, I/O resources, threads, and async add requirements for cleanup, synchronization, and lifecycle tracking.

When facing a confusing program, ask: **"Which calls are currently active, what state does each hold, which call receives the next result, and what data remains after a frame ends?"** Being able to answer those questions is foundational to reasoning accurately about programs and memory.
