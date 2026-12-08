# Variables in Source Code, Storage Locations, and Values at Runtime

Consider two lines of Python:

~~~python
progress = [1, 2]
backup = progress
~~~

If we later call `progress.append(3)`, why does `backup` also "see" element 3? Is `backup` a copy of `progress`? Do these two variables occupy two memory slots or the same slot? If we used a C program instead, would the answer be different? And if the compiler keeps a value in a **CPU register** instead of RAM, does that variable still "have an address" the way we imagine?

These questions arise because three concepts are often mixed up:

- **Variable/name in source code**: how the programmer names or binds a value.
- **Storage location at runtime**: where state is held according to the language model and implementation.
- **Value at a point in time**: the data an expression reads, which can change after statements execute.

In the **Programs and Memory** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module, this lesson connects **information representation, computation models, data structures, algorithms, and complexity** with how programs operate on **CPU, virtual memory, operating systems, networks, and databases**. We use Python 3 to clearly observe reference semantics, use several C examples to understand memory locations and pointers, and distinguish **learning models** from **implementation details**.

Objectives after this lesson:

1. Distinguish **variable name, binding, address, location, object, and value**.
2. Trace assignments, reassignments, and mutations of mutable objects.
3. Understand **name scope**, **lifetime**, **stack frame**, **heap**, global data regions, and registers.
4. Identify **aliasing, shallow/deep copy, function parameters, closures**, and bugs caused by shared state.
5. Understand why **an address in a process is not synonymous with a physical RAM address**, and why a variable can be optimized away.
6. Apply this knowledge to **testing, memory analysis, correctness, and concurrency safety**.

## 1. Three layers to distinguish: name, location, and value

Consider:

~~~python
score = 70
score = score + 5
~~~

We can state three different things:

- `score` is a **name** appearing in source code.
- At runtime, the runtime provides a **storage/binding mechanism** to look up the meaning of that name.
- Immediately after the first statement, the expression `score` has the value 70; after the second statement, it has the value 75.

In a language where variables reference/point to objects, a **name** can be rebound to a **different object**. In a language using statically typed storage cells, a **variable** is often modeled as a **storage location** holding a value of that type.

Do not assume both semantics mean "a single box in RAM."

### 1.1. A conceptual diagram

~~~text
SOURCE CODE
    score = 70
      |
      | name for the program to reference
      v
RUNTIME BINDING
    score ----> selected value/object
                     |
                     v
               represented as bits
               where the runtime manages it
~~~

The diagram does not assert that Python must reserve a dedicated RAM cell for the name `score`, or that the object 70 has exactly one copy. The compiler and runtime may optimize.

### 1.2. A value is different from its representation

The integer \(70\) is an **abstract value**. In a computer, it is represented by a sequence of bits along with conventions for width, sign, and decoding. The same arithmetic value can be represented differently across:

- A 32-bit signed integer.
- A 64-bit signed integer.
- Python's arbitrary-precision integer.
- The character string `"70"`.
- A value encoded in JSON or a network protocol.

Therefore:

\[
\text{logical value}\ne\text{bit sequence independent of type and format}.
\]

To interpret bits correctly, you must know the **data type and representation conventions**.

### 1.3. A name can take different values over time

~~~python
level = "beginner"
level = "intermediate"
level = "advanced"
~~~

The name `level` does not permanently identify the string `"beginner"`. It is sequentially bound to different values/objects during execution.

In a trace model, state the **point in time** clearly:

| Milestone | Statement just executed | Result of reading `level` |
| --- | --- | --- |
| \(t_1\) | `level = "beginner"` | `"beginner"` |
| \(t_2\) | `level = "intermediate"` | `"intermediate"` |
| \(t_3\) | `level = "advanced"` | `"advanced"` |

## 2. A small formal model: environment and store

To understand languages with variables that reference storage locations, programming language semantics literature often separates:

- **Environment** \(\rho\): maps **variable names** to **abstract locations**.
- **Store** \(\sigma\): maps **abstract locations** to **values**.

\[
\rho:\mathrm{Name}\to\mathrm{Location},
\qquad
\sigma:\mathrm{Location}\to\mathrm{Value}.
\]

If \(\rho(x)=\ell_1\) and \(\sigma(\ell_1)=8\), then reading the name `x` is modeled as:

\[
\sigma(\rho(x))=8.
\]

### 2.1. Assignment is a store update in the memory-cell model

In a language where `x := 10` writes to **the location of x**, after the assignment:

\[
\sigma'=\sigma[\ell_1\mapsto10].
\]

The environment mapping \(\rho\) can **stay unchanged**, while the store changes the value at location \(\ell_1\).

~~~text
Before:
 Environment           Store
 x ----------> L1      L1: 8
 y ----------> L2      L2: 3

After x := 10:
 Environment           Store
 x ----------> L1      L1: 10
 y ----------> L2      L2: 3
~~~

This model is appropriate for reasoning about **mutable variables held in memory cells**. It is not a mandatory description of **every assignment in Python**, where a more direct view is **names bound to objects**.

### 2.2. Direct binding model in Python

For Python, a namespace can be described by a mapping:

\[
\mathrm{Name}\longrightarrow\mathrm{Object}.
\]

~~~python
x = [8]
y = x
x = [10]
~~~

Before the final assignment, `x` and `y` reference the same list containing 8. Afterward, `x` references a new list containing 10, while `y` still points to the first list.

~~~text
After x = [8]; y = x:
   x ----+
         +----> List A: [8]
   y ----+

After x = [10]:
   x ---------> List B: [10]
   y ---------> List A: [8]
~~~

If the statement were `x[0] = 10` instead of `x = [10]`, **List A would be mutated** and `y` would also see the value 10.

### 2.3. Why use two descriptions?

**Language semantics** specifies the values and effects a programmer can observe. Meanwhile, "binding," "location," and "object" are abstract models that help describe those semantics precisely.

When reasoning about C, the fact that a variable has a **type, size, and storage region** is central. When reasoning about Python, **names and multiple references pointing to the same object** are usually more important.

Do not claim:

> "Every variable is a RAM box and every assignment overwrites bits in that box."

That claim is not true for all languages and also ignores compiler optimizations.

## 3. Assignment: before and after states

In imperative code:

~~~python
completed = 4
completed = completed + 1
~~~

`=` is **assignment**, not mathematical equality. The second statement:

1. Evaluates the right-hand side with the current `completed` equal to 4.
2. Computes `4 + 1` as 5.
3. Rebinds the name `completed` so the next read yields 5.

We can write:

\[
completed_{\text{after}}
=completed_{\text{before}}+1.
\]

### 3.1. Tracing multiple variables

~~~python
x = 2
y = 5
x = x + y
y = x - y
~~~

| Step | Statement | `x` after step | `y` after step |
| ---: | --- | ---: | ---: |
| 1 | `x = 2` | 2 | Unassigned |
| 2 | `y = 5` | 2 | 5 |
| 3 | `x = x + y` | 7 | 5 |
| 4 | `y = x - y` | 7 | 2 |

An execution trace states not only the final result, but also **when each value becomes readable**.

### 3.2. Swapping statement order can change the result

If we swap the last two statements to:

~~~python
y = x - y
x = x + y
~~~

with \(x=2,y=5\), `y` becomes -3 and then `x` becomes -1. This is a different program. **Read–write dependencies** determine when two steps can be reordered.

### 3.3. "Having no value yet" does not default to 0

In Python:

~~~python
def example():
    print(total)    # Error if total is an unassigned local name
    total = 10
~~~

Calling `example()` causes Python to raise `UnboundLocalError` because `total` is determined to be a local name yet has no binding at the time it is read. There is no rule that "uninitialized variables automatically equal 0."

In C, reading an **uninitialized** local variable of a basic type can lead to undefined behavior in situations defined by the language standard; bytes that happen to be found there must not be treated as a reliable value.

## 4. Data types govern how a value is interpreted

Consider the same literal notation `42`:

~~~python
a = 42
b = 42.0
c = "42"

assert a == b
assert a != c
assert type(a) is int
assert type(b) is float
assert type(c) is str
~~~

In Python:

- `a` references an object of type `int`.
- `b` references an object of type `float`.
- `c` references an object of type `str`.

The numeric values 42 and 42.0 can compare equal under the rules between `int` and `float`, yet they have **different types and different memory representations**. The string `"42"` is two characters, not the integer 42.

### 4.1. Static typing and dynamic typing

In a **statically typed** language, the declaration:

~~~c
int score = 70;
score = 75;
~~~

usually means `score` is an `int` object in the corresponding scope; you cannot directly assign it a string as a valid `int` value.

In Python:

~~~python
score = 70
score = "seventy"
~~~

The name `score` is bound sequentially to **objects of different types**; type checking of operations generally happens at runtime.

**Note:** "static typing" does not mean every value must be known before runtime, and "dynamic typing" does not mean data has no type. Both have **type rules**, differing in when and how checks occur.

### 4.2. Dependence on representation width

In C, the sizes of `int`, `long`, and other types are platform-dependent within the constraints of the standard. In Python, `int` supports large integers within resource limits.

~~~python
large = 2**100
assert large > 2**64
~~~

This does not mean that value fits in **a single 64-bit memory cell**: large numbers may require multiple internal data words. When comparing algorithm costs, we must sometimes account for **the bit length of numbers**, rather than assuming every integer addition has constant cost for arbitrarily large values.

## 5. Reference variables, object identity, and aliasing

**Aliasing** occurs when two or more names/references allow access to **the same mutable entity**.

~~~python
course_a = {"completed": ["L1"]}
course_b = course_a

assert course_a is course_b

course_b["completed"].append("L2")
assert course_a["completed"] == ["L1", "L2"]
~~~

There are not two independent copies of the dictionary. There are two names referencing **one object**.

### 5.1. Equal value does not mean the same object

~~~python
a = [1, 2]
b = [1, 2]

assert a == b
assert a is not b
~~~

In Python:

- `==` asks whether they are **equal according to the value comparison definition**.
- `is` asks whether they are **the same object**.

For lists, `==` compares elements, whereas the two separate `[1, 2]` expressions in the example create two distinct lists.

### 5.2. Mutating an object and changing a binding are two different effects

~~~python
a = ["L1"]
b = a

a = a + ["L2"]    # Creates a new list and rebinds a

assert a == ["L1", "L2"]
assert b == ["L1"]
assert a is not b
~~~

Whereas:

~~~python
a = ["L1"]
b = a

a += ["L2"]       # For lists, extends the object in place

assert b == ["L1", "L2"]
assert a is b
~~~

This is why `a = a + [...]` and `a += [...]` **do not necessarily have the same effect on aliases**. The exact rule depends on the object type and how that type implements the operators.

### 5.3. Do not infer identity semantics from ID numbers

`id(obj)` in Python returns an integer identifying the object and distinguishing objects that are **simultaneously alive**. In CPython, this number is often related to the object's address, but there is **no language guarantee that it is a physical RAM address**, or that the ID of a deallocated object will never be reused.

Do not use `id` to create durable business keys, cross-process identifiers, or long-term storage mechanisms.

### 5.4. Immutability does not mean every inner component is immutable

A tuple in Python does not allow replacing an element at a tuple position, yet it can contain a mutable object:

~~~python
item = (["L1"], "course-1")
item[0].append("L2")

assert item[0] == ["L1", "L2"]
~~~

The tuple keeps the same reference to the list; **the inner list can still be modified**. You must distinguish **immutable outer structure** from **deep immutability** of the entire object graph.

## 6. Parameter passing: what do names inside a function point to?

In Python, arguments are objects; when calling a function, **local parameters are bound to the passed objects**. This is sometimes called *call by sharing* or *pass-by-object-reference*. It differs from the misconception that Python deep-copies every object or that a function can change the caller's variable simply by reassigning a parameter.

### 6.1. Reassigning a parameter does not reassign the caller's variable

~~~python
def replace_local(items: list[int]) -> None:
    items = [9, 9]  # Rebinds the local name


values = [1, 2]
replace_local(values)
assert values == [1, 2]
~~~

The input list object is not modified. The local name `items` references a new list; the name `values` in the caller still references the old object.

### 6.2. Mutating a passed object can be observed outside

~~~python
def append_item(items: list[int]) -> None:
    items.append(9)


values = [1, 2]
append_item(values)
assert values == [1, 2, 9]
~~~

The `append` call modifies the object reachable by both the `items` parameter and the `values` variable.

### 6.3. C has a different argument-passing model

C is usually described as **pass-by-value**: an argument is used to initialize a separate parameter object. However, if the argument is a **pointer**, the copied pointer can still point to the same memory region as the caller:

~~~c
void increment(int *value) {
    if (value != NULL) {
        *value += 1;
    }
}

int main(void) {
    int score = 10;
    increment(&score);
    return score == 11 ? 0 : 1;
}
~~~

`increment` receives **a copy of the pointer value**; when using `*value`, it accesses **the original object** pointed to by the pointer. Thus, "pass-by-value" does not prevent a function from modifying the caller's data through a valid pointer.

### 6.4. Designing interfaces with side-effect contracts

A name like `sorted_copy(values)` usually suggests creating a new result, while `sort_in_place(values)` suggests modifying the input. Regardless of naming, API documentation should clearly state:

- Is mutating arguments allowed?
- Is a shallow or deep copy created?
- Does the returned object share identity with the input?
- After an exception, can the input have been partially modified?

This is how reference awareness becomes a **testable contract**.

## 7. Scope: where is a variable name resolved?

**Scope** specifies the locations in source code where a name is recognized and how that name is looked up.

In Python, a common mnemonic for name resolution is the **LEGB** scopes:

1. **Local** — the current function scope.
2. **Enclosing** — enclosing functions.
3. **Global** — the module namespace.
4. **Builtins** — built-in names.

### 7.1. Same name in two scopes

~~~python
status = "global"


def display_status():
    status = "local"
    return status


assert display_status() == "local"
assert status == "global"
~~~

Two `status` names in two scopes are not the same binding merely because they are spelled identically.

### 7.2. `global` and `nonlocal`

~~~python
attempts = 0


def record_attempt():
    global attempts
    attempts += 1


record_attempt()
assert attempts == 1
~~~

`global` indicates that assignment inside the function targets a name in the module namespace. This helps illustrate the mechanism, though **mutable global state** often makes programs harder to test in isolation if many places can modify it.

`nonlocal` allows rebinding a binding in an enclosing function scope:

~~~python
def make_counter():
    count = 0

    def increment():
        nonlocal count
        count += 1
        return count

    return increment


counter = make_counter()
assert counter() == 1
assert counter() == 2
~~~

`count` remains accessible to the closure even after the call to `make_counter()` has finished. This leads to an important question: **does a value's lifetime always coincide with the lifetime of the function call that created it?** The answer is no.

### 7.3. Scope differs from object visibility

A local name can go out of scope, while the object it once referenced stays alive if another reference exists. Scope is the question of **where a name can be used**; lifetime is the question of **how long data continues to exist**.

### 7.4. A name does not imply a fixed storage location

In Python, the same name `item` in a `for` loop is rebound on each iteration:

~~~python
for item in ["L1", "L2", "L3"]:
    last = item

assert last == "L3"
assert item == "L3"
~~~

After that loop, the name `item` remains bound to the final element in the current scope. Other languages have different loop-variable scoping rules; do not generalize from Python to all languages.

## 8. Lifetime: how long does data exist?

**Lifetime** is the period during which an object or storage location is considered to exist and can be validly used according to the language's semantics.

Several cases:

| Kind of state | Example | Key point |
| --- | --- | --- |
| Local to a call | Temporary variable used to sum | The local name is no longer in scope after the function finishes |
| Returned object | List created in a function then `return`ed | Can live on because the caller holds a reference |
| Closure | Variable `count` in `make_counter` | The nested function's environment can be kept longer than the outer call |
| Module state | Configuration or cache in module namespace | Typically tied to the module/process lifecycle, with runtime exceptions |
| Dynamic allocation in C | Memory region from `malloc` | Exists until validly freed, or per program termination conditions |
| Data committed to a DB | Enrollment record | Can outlive the process that created it |

### 8.1. An object returned from a function remains usable

~~~python
def build_progress():
    completed = ["L1", "L2"]
    return completed


result = build_progress()
assert result == ["L1", "L2"]
~~~

The local name `completed` of the call leaves scope when the function ends, but the list object is returned and still has the reference `result`. The belief that **"every value created in a function is erased when the function returns"** is false in Python.

### 8.2. Lifetime and reachability

In runtimes with **garbage collection**, an object can typically be reclaimed when it is no longer **kept alive according to runtime rules**. An object may stay alive longer than expected because it is still referenced from:

- A global cache.
- An Undo history list.
- A closure.
- A callback or event listener.
- A large data structure that has not been cleaned up.

This is one cause of **memory retention**: the program no longer needs the data in business terms, yet still holds references that prevent the runtime from reclaiming it.

### 8.3. Lifetime and accessibility are not synonymous

A local name no longer being accessible from current code does not guarantee the object has been destroyed immediately. Conversely, a pointer in C can still hold an old address after the memory region is `free`d, yet the pointed-to object **no longer has a valid lifetime** to access.

Distinguishing **still having address bits** from **still having permission to use the object** is foundational to memory safety.

## 9. Stack frames, heap, global data, and registers

A familiar pedagogical diagram of a process's address space:

~~~text
Virtual address space of a process (illustrative)

    +-------------------------------------+
    | Mapped regions / libraries          |
    +-------------------------------------+
    | Stack / per-thread regions          |
    | Call frames, temporary data         |
    +-------------------------------------+
    | Heap / dynamic allocation region    |
    | Objects, data structures            |
    +-------------------------------------+
    | Global / static data                |
    +-------------------------------------+
    | Machine code / read-only regions    |
    +-------------------------------------+

    Diagram is not to scale and does not reflect
    exact addresses or region order on every OS.
~~~

This is a **conceptual model**, not a rule that all programs and architectures have the exact same layout. Actual layout depends on **operating system, runtime, ABI, ASLR, allocator, memory protection, and optimizations**.

### 9.1. Stack and stack frames

When calling a function, many systems store a **call frame** containing return information, parameters, local variables, or temporaries, depending on calling conventions and optimizations.

~~~text
main()
  |
  +---> enroll()
           |
           +---> validate()
                    |
                    +---> parse_course_id()

When parse_course_id() returns, control returns
to validate(), then enroll(), then main().
~~~

Nested calls usually complete in **LIFO** order. However, do not claim that **every local variable actually resides on the physical stack**: the compiler can keep them in registers, eliminate them, or allocate them elsewhere while preserving language semantics.

### 9.2. Heap

**Heap** in the memory context is the region/mechanism for dynamic allocation of objects whose lifetimes do not necessarily match a single call frame.

In Python, lists and dicts are typically managed by the runtime as dynamically allocated objects; a local name may simply hold a **reference** to that object.

~~~python
def make_items():
    return ["L1", "L2"]


items = make_items()
assert items[0] == "L1"
~~~

The list continues to exist after the function finishes. `items` does not need to be a copy of the list's contents placed in a "local stack" region.

### 9.3. Static and global data

In C, objects with **static storage duration** have lifetimes lasting throughout program execution according to standard rules. In Python, variables in a module namespace are bound during module execution/import, but can be rebound and do not necessarily correspond to a C-style static data cell.

### 9.4. CPU registers

A CPU has **registers** that hold values currently being processed, such as operands, indices, or addresses. A compiler can place a source variable in a register, or even not reserve a long-term storage location for it at all. Some expressions are precomputed or eliminated when their results are unnecessary.

This helps explain why **a name in source code does not guarantee a one-to-one mapping to a RAM address**.

## 10. C: automatic objects, pointers, and dynamic allocation

C makes the difference between **value**, **address**, and **storage lifetime** even clearer.

### 10.1. An `int` local variable and its address

~~~c
#include <stdio.h>

int main(void) {
    int score = 70;
    int *pointer = &score;

    printf("score = %d\n", score);
    printf("address = %p\n", (void *)&score);

    *pointer = 75;
    printf("score = %d\n", score);
    return 0;
}
~~~

The symbols:

- `score`: an object of type `int`, initial value 70.
- `&score`: the address of the `score` object under C semantics.
- `pointer`: a **pointer object** holding a suitable address value.
- `*pointer`: the **dereference** operation to access the pointed-to object.

After `*pointer = 75`, reading `score` yields 75. This is a form of **aliasing**: accessing the same object via its direct name or via a pointer.

### 10.2. Addresses are not arbitrary integers

You must not treat any arbitrary integer as a valid address and dereference it. In C, pointer validity depends on memory region, type, alignment, object lifetime, and other rules. Casting an integer without a proper origin into a pointer and reading from it can cause undefined behavior or memory protection faults.

`%p` in `printf` displays a pointer in an implementation-defined format; you should not infer from the printed string that it is a **physical RAM address**.

### 10.3. Safe dynamic allocation with `malloc`/`free`

~~~c
#include <stdlib.h>

int main(void) {
    int *score = malloc(sizeof *score);
    if (score == NULL) {
        return 1;          /* Allocation failed */
    }

    *score = 70;
    *score += 5;

    int result = *score;
    free(score);
    score = NULL;          /* Do not keep the old pointer in this variable */

    return result == 75 ? 0 : 1;
}
~~~

Meaning:

1. `malloc` requests a memory region large enough to hold one `int`.
2. On success, it returns a pointer to the allocated region.
3. The program initializes the value before reading it.
4. `free` ends permission to use the allocated region under the contract.
5. The name `score` is set to `NULL` to avoid accidentally reusing the old pointer **through that specific variable**.

Setting `score = NULL` **does not make other copies of the pointer valid** and does not automatically update aliases. If `other = score` before `free`, `other` can become a **dangling pointer** after freeing.

### 10.4. Avoiding leaks and use-after-free

Bugs to recognize:

- **Memory leak:** an allocated region with no remaining way to reclaim it programmatically, often from losing the owning pointer.
- **Use-after-free:** accessing memory after the object's lifetime has ended.
- **Double-free:** invalidly freeing a region that was already freed earlier.
- **Buffer overflow:** writing beyond the boundaries of the permitted object region.

These bugs do not just crash programs; they can also be security vulnerabilities. There is no rule that "if it hasn't crashed yet, the pointer is still valid."

## 11. Arrays, contiguous addresses, and index offsets

In C, elements of an array of the same type are laid out **contiguously according to array representation rules**. For example:

~~~c
int scores[3] = {70, 80, 90};
int first = scores[0];
int second = scores[1];
~~~

With `sizeof(int)=4` on a specific system, the starting addresses of consecutive elements may be 4 bytes apart. However, **do not assume every system has 4-byte `int`s**.

### 11.1. Address formula in the contiguous array model

If an element has size \(w\) bytes and the first element has base address \(B\), the \(i\)-th element is at:

\[
\operatorname{addr}(a[i])=B+i\cdot w
\]

in the appropriate linear model, for \(0\le i<n\).

Example with \(B=1000\), \(w=4\):

~~~text
Element         a[0]       a[1]       a[2]
Address         1000       1004       1008
Value             70         80         90
~~~

These are **simulated addresses** to help understand offset calculation, not addresses measured from a real program.

### 11.2. Why is indexed access typically \(O(1)\)?

With an array supporting direct access, an element's location is computed from \(B\), \(i\), and the element size in a constant number of operations. Hence, in the RAM model with a valid index, accessing `a[i]` is \(O(1)\).

However:

- Data may not be in CPU cache yet.
- A memory page may have to be loaded from elsewhere or wait on a device.
- Bounds checks may require extra operations.
- Element values may be objects of complex size.

Thus \(O(1)\) does not mean **every access has identical latency**.

### 11.3. A Python list is not a C `int` array

In standard CPython, `list` manages an array of **references to Python objects**, rather than automatically storing each Python integer as a contiguous C `int`.

~~~python
scores = [70, 80, 90]
assert scores[1] == 80
~~~

The reference slots may lie contiguously in an internal buffer; the integer objects themselves may reside elsewhere. This is a **helpful implementation detail to visualize** for CPython, not a layout guarantee for every Python interpreter.

### 11.4. Memory padding, alignment, and endianness

A structure's representation may include **padding** to satisfy alignment requirements. The byte order of a multi-byte value depends on the **endianness** of the platform or protocol.

For example, the 32-bit number `0x12345678` may be arranged in byte order as:

~~~text
Big-endian:     12 34 56 78
Little-endian:  78 56 34 12
~~~

When exchanging data over a network or writing binary files, an **explicit public data format** is required. Do not send raw bytes of a C `struct` assuming another machine shares the same padding, type widths, and byte order.

## 12. Objects, references, and identity in Python

Python has an **object model**: values manipulated by a program are objects with identity, type, and value. Names in namespaces are bound to objects.

~~~python
course = {"id": "CS-101", "open": True}
alias = course

assert alias is course
assert alias["id"] == "CS-101"
~~~

### 12.1. An object can be shared by multiple structures

~~~python
lesson = {"title": "Biến và bộ nhớ"}
catalog = [lesson]
featured = {"lesson": lesson}

lesson["title"] = "Biến, vị trí và giá trị"

assert catalog[0]["title"] == "Biến, vị trí và giá trị"
assert featured["lesson"]["title"] == "Biến, vị trí và giá trị"
~~~

`catalog`, `featured`, and `lesson` all hold reference paths to **the same dictionary**. This is an **object graph**, not a table in which every structure automatically owns a copy.

### 12.2. Garbage collection and references

In CPython, memory management typically includes **reference counting** and a collector to handle appropriate reference cycles. Other Python implementations may use different strategies.

Do not write code relying on the assumption that "immediately upon `del x`, the object is definitely reclaimed and external resources are closed at once."

~~~python
items = ["L1"]
alias = items
del items

assert alias == ["L1"]
~~~

`del items` removes **the binding of the name `items`** in that scope; the list object remains accessible through `alias`. When you need to close a file, socket, or transaction on time, use **context managers/explicit closing**, rather than waiting for garbage collection timing.

### 12.3. Object memory is not equal to name memory

A large list can be referenced by many names. If you do `backup = original`, the assignment **does not automatically copy millions of elements**. If you use `backup = original.copy()`, it creates a new container and copies the element references at the outer level.

Memory cost therefore depends on **how many objects are actually created** and how data is shared, not just the number of variable names.

## 13. Shallow copy, deep copy, and object graphs

Suppose a course profile contains a list of lessons:

~~~python
profile = {
    "course": "CS-101",
    "lessons": [{"id": "L1", "done": False}],
}
~~~

### 13.1. Name assignment: does not create a copy

~~~python
alias = profile
assert alias is profile
~~~

Any modification to the `profile` object is also observed through `alias`.

### 13.2. Shallow copy

~~~python
shallow = profile.copy()

assert shallow is not profile
assert shallow["lessons"] is profile["lessons"]

shallow["course"] = "CS-102"
assert profile["course"] == "CS-101"

shallow["lessons"][0]["done"] = True
assert profile["lessons"][0]["done"] is True
~~~

The outer dictionary is a new object, but **the nested list and dictionary remain shared**.

### 13.3. Deep copy

~~~python
import copy

original = {
    "course": "CS-101",
    "lessons": [{"id": "L1", "done": False}],
}

deep = copy.deepcopy(original)
deep["lessons"][0]["done"] = True

assert original["lessons"][0]["done"] is False
assert deep["lessons"][0]["done"] is True
~~~

`deepcopy` attempts to create appropriate copies of referenced objects according to Python's mechanism, keeping a memo to handle certain shared/cyclic structures. However, it **cannot be assumed to independently duplicate every resource** such as sockets, database connections, processes, or locks. Some custom types also define custom copying rules.

### 13.4. Choosing between copying and sharing

| Option | When useful | Trade-offs |
| --- | --- | --- |
| Assigning the same reference | Need coordination on the same object | Edits can propagate to multiple reference holders |
| Shallow copy | Need a new outer container, immutable elements, or intentional sharing | Nested mutable objects remain shared |
| Deep copy | Need an independent snapshot of a copyable structure | Costs time/memory and has limits with special resources |
| Immutable / versioned data | Want stable values, easy version comparison | May incur cost of creating new versions or supporting structures |

In Undo/Redo applications, **storing an alias** instead of a snapshot of mutable state is a common bug: editing the current state simultaneously alters "history."

## 14. Closures: variables can outlive the call that created them

In the scope section, we saw `nonlocal`. Consider another example: creating independent counters.

~~~python
def make_counter(start: int = 0):
    count = start

    def increment(step: int = 1) -> int:
        nonlocal count
        count += step
        return count

    return increment


counter_a = make_counter()
counter_b = make_counter(100)

assert counter_a() == 1
assert counter_a(2) == 3
assert counter_b() == 101
assert counter_a() == 4
~~~

The call `make_counter()` has finished, yet the returned `increment` function can still access the `count` binding belonging to the enclosing environment. Each created counter has **its own environment** and therefore an independent state transition sequence.

### 14.1. Why aren't local names necessarily lost after `return`?

In a simple "local variables live on the stack" model, one might imagine `count` disappears with `make_counter`'s stack frame. However, a closure needs to keep an environment that can continue to be referenced; the runtime must implement storage matching those semantics.

An implementation may **move captured data to a region with longer lifetime management**, or organize it as an environment object. This illustrates that **lifetime cannot be deduced solely from where a name appears in source code**.

### 14.2. Late binding in Python closures

A famous bug:

~~~python
funcs = []

for i in range(3):
    funcs.append(lambda: i)

assert [f() for f in funcs] == [2, 2, 2]
~~~

The functions created in this loop all look up the same `i` binding in the enclosing scope when **called later**; by call time, `i` has its final value of 2.

If you want to capture **the value at each iteration**:

~~~python
funcs = []

for i in range(3):
    funcs.append(lambda i=i: i)

assert [f() for f in funcs] == [0, 1, 2]
~~~

Here the default parameter is evaluated when creating each lambda, making each function hold its own default value. With mutable objects, **keeping a reference at creation time** does not automatically create a **deep copy** of that object; you must still consider aliasing.

### 14.3. Closures are also a form of state

For `counter_a`, the `count` state is not directly exposed, yet changes after each call. When testing, calling the **same function object** twice in a row can return two different results because state has changed.

If you need a **pure** function that produces the same output for the same input, pass state in and return new state instead of keeping hidden state in a closure.

## 15. Memory management: allocation, reclamation, and ownership

For a program to run reliably, it must not only compute correct results, but also manage **the lifecycles of objects and resources**.

### 15.1. Who has the right to use and free?

In C:

~~~c
int *numbers = malloc(10 * sizeof *numbers);
if (numbers == NULL) {
    /* Report error and exit per contract */
} else {
    /* Initialize and use valid elements. */
    free(numbers);
    numbers = NULL;
}
~~~

The program is responsible for ensuring:

- Not using the memory region before allocation succeeds.
- Not reading uninitialized values.
- Not accessing beyond ten elements.
- Not calling `free` on the same allocated region improperly multiple times.
- Not continuing to dereference after the allocated region's lifetime ends.

The concept of **ownership** helps answer who is responsible for freeing and who is permitted to borrow/access the memory region. Different languages and libraries may apply different rules.

### 15.2. Ownership and borrowing in languages with supportive type systems

Some languages, such as Rust, express ownership and borrowing in the type system to prevent many improper memory usage scenarios **at compile time**.

Do not equate:

- **Ownership**: authority and responsibility for managing data.
- **Mutability**: whether data can be changed.
- **Aliasing**: how many reference paths point to the data.
- **Lifetime**: during what period the data is valid.

They are related yet distinct concepts. An immutable object can still be referenced from many places; a uniquely owned region can still be mutable.

### 15.3. Garbage collection is not magic

In systems with GC, the runtime handles reclaiming many objects that are no longer kept alive. However, GC **does not replace**:

- Deciding how long to keep a cache.
- Closing sockets and connections.
- Ending transactions.
- Bounding Undo history.
- Clearing references that are no longer needed.

If a global list intentionally retains one million objects, GC generally **cannot guess that the application wants to discard them**. From the runtime's perspective, they are still referenced.

### 15.4. Reference cycles

~~~python
a = []
b = []

a.append(b)
b.append(a)
~~~

The two lists reference each other in a cycle. When no external references remain, the runtime needs a cycle-handling strategy if it is to reclaim them; **pure reference counting** is insufficient to free every cycle.

Reclaimability and timing depend on the implementation, finalizer rules, and program state. Do not build business logic around a deterministic reclamation timestamp.

### 15.5. Non-memory resources need their own lifecycles

~~~python
def read_course_file(path: str) -> str:
    with open(path, encoding="utf-8") as file:
        return file.read()
~~~

`with` makes it explicit that the file is closed upon exiting the block under the context manager's contract. Similarly, database connections or locks can be managed within a clear scope.

**When a Python object disappears** is not a reliable enough policy for releasing all external resources.

## 16. Compilers can optimize source variables

Learners often picture:

> "Each variable declaration creates exactly one RAM cell, and every assignment writes into that cell."

That is a helpful teaching model for simple algorithms, but not a guarantee from modern compilers or runtimes.

### 16.1. An example computation that may not need a separate cell

~~~c
int add_two(int x) {
    int y = x + 2;
    return y;
}
~~~

An optimizing compiler can generate machine code that **computes x+2 and returns it directly** without creating a separate RAM slot for `y`. The value may reside in a register or be computed in another way.

The core requirement is that the program preserves **observable behavior** under language semantics in valid conditions, not that it keeps every storage step exactly as a beginner imagines.

### 16.2. Eliminating unnecessary assignments

~~~python
def compute_score(base: int) -> int:
    provisional = base + 5
    final = provisional * 2
    return final
~~~

Semantically, the two names `provisional` and `final` help readers understand the steps. However, a compiler/JIT may choose to represent the steps using **fewer storage locations** when doing so does not change required behavior.

Do not infer from the Python example that every interpreter performs identical optimizations. This is a **capability of compilation/execution systems**, not a concrete guarantee about bytecode or assembly.

### 16.3. SSA: multiple versions of a variable

In compiler intermediate representations, **Static Single Assignment (SSA)** places each defined value in a distinct named version:

~~~text
Source code:
    x = 3
    x = x + 1
    x = x * 2

Conceptual representation:
    x_1 = 3
    x_2 = x_1 + 1
    x_3 = x_2 * 2
~~~

SSA makes **which value depends on which value** clearer, aiding analyses and optimizations. The names `x_1`, `x_2` do not mean the runtime must allocate three separate RAM cells.

### 16.4. Branching and value merging

~~~text
if condition:
    x = 10
else:
    x = 20
use(x)
~~~

In SSA, the compiler often uses a merging construct such as a **phi function** where two control-flow paths meet:

~~~text
True branch:  x_1 = 10
False branch: x_2 = 20
merge:        x_3 = phi(x_1, x_2)
~~~

Here `phi` is **intermediate-representation notation**, not a Python function called at runtime in all implementations.

### 16.5. Why can a debugger report "optimized out"?

When a program is compiled with high optimization, a name in source code can:

- Exist for only a short interval.
- Be held in different registers at different times.
- Be recomputed when needed.
- Be eliminated if it does not affect the result.

A debugger may not display a variable's value at a specific point, even though the name appears in code. This is not automatically a debugger bug; it can reflect **the difference between the source-code model and optimized machine code**.

## 17. Virtual memory: program addresses are not physical RAM addresses

In modern operating systems, a process typically sees a **virtual address space**. The CPU together with memory management hardware and the OS maps these virtual addresses to physical page frames or related storage mechanisms as needed.

~~~text
Process A                     Physical memory (illustrative)
-----------------           --------------------------------
Virtual addr 0x1000 --+
                      +----> physical page frame X

Process B
-----------------
Virtual addr 0x1000 --------> physical page frame Y

Two processes can use the same virtual address VALUE
without necessarily accessing the same physical memory.
~~~

Conversely, the OS can also create **shared memory regions** so multiple processes map to the same physical pages under specified mechanisms.

### 17.1. Memory pages and mapping tables

Memory regions are commonly managed in **pages**. Page tables and related hardware structures support translating addresses, checking permissions, and handling invalid accesses.

A page may have permissions such as:

- Read.
- Write.
- Execute.

If a program tries to write to a read-only region or access an unmapped/invalid address, the operating system may raise an error signal/trap or take other handling actions. Error names and behaviors depend on the platform.

### 17.2. A page fault is not always an application bug

A **page fault** is an event when an access requires handling by the memory management mechanism; it can:

- Trigger on-demand page allocation.
- Load data from storage if the mapped region permits.
- Detect an invalid access and report an error.

Therefore, do not equate **every page fault** with "the program has a bad pointer"; many page faults are handled normally to continue execution.

### 17.3. ASLR and addresses changing between runs

**Address Space Layout Randomization (ASLR)** can vary where memory regions are mapped across runs to make certain attacks harder.

Consequently, the numeric value of an address printed today is not a reliable ID for an object on a subsequent run. An address is also not a **business key** to store in a database.

### 17.4. Virtual memory and actual allocation

An allocation request can be accepted by the allocator/runtime without physical memory necessarily being committed immediately in the way users imagine. The system may apply **on-demand allocation, paging, and various resource policies**.

Do not conclude "having created a 1 GiB region in virtual addresses means the process definitely occupies 1 GiB of physical RAM." You must distinguish **virtual size**, **resident memory**, live object volume, and system limits.

## 18. CPU cache and data locality

Even when two storage approaches have the same asymptotic complexity, real-world speed can differ greatly due to **memory locality**.

### 18.1. Contiguous arrays and linked lists

~~~text
Array:
  [A][B][C][D][E][F]
   ^  ^  ^  ^
  Elements are close together

Linked list:
  [A,next] ----> [B,next] ----> [C,next]
    at X           at Y           at Z
  Nodes can be scattered in memory
~~~

Reading an array sequentially can take better advantage of caches and prefetching because data is nearby. A linked list must follow pointers to the next node; nodes may be far apart, increasing access latency.

### 18.2. Complexity and empirical behavior

For an array of \(n\) elements:

- Indexed access in the RAM model is typically \(O(1)\).
- A single scan is typically \(O(n)\).

However, the expression \(O(n)\) **does not describe** cache misses, memory bandwidth, vectorization, or page fault costs.

A program with fewer arithmetic operations but random memory accesses can run slower than one performing a linear scan, depending on data and hardware.

### 18.3. Why might "the same data" not use the same memory?

One million integers can be stored:

- As a `list` referencing Python `int` objects.
- In a fixed-type numeric array from a library.
- In a memory-mapped binary file.
- In a database table with indexes and metadata.

These options have **different object models, overhead, layout, type precision, and access patterns**. Comparing memory requires specifying the **concrete representation**, not just saying "one million numbers."

## 19. Concurrent execution: same data, multiple threads reading/writing

A single-threaded program can be reasoned about sequentially:

\[
S_0\to S_1\to S_2.
\]

However, if two threads/processes operate on shared state, reads and writes can **interleave** in different ways.

### 19.1. Lost update

Suppose a shared variable `completed_count = 0`. Two tasks both execute the logic:

~~~text
read completed_count
add 1
write completed_count
~~~

One execution schedule:

~~~text
Task A: read 0
Task B: read 0
Task A: compute 1
Task B: compute 1
Task A: write 1
Task B: write 1
~~~

The result is **1** despite two increment requests. This is a **lost update**.

### 19.2. A single line `+=` does not automatically guarantee atomicity

~~~python
completed_count += 1
~~~

This expression can comprise separate read, compute, and write operations at the execution level. Do not rely on it being a single line of code or on accidental details of a runtime version to prove it is **an atomic action** across threads.

### 19.3. Locks protect state within the same process

~~~python
import threading


class Counter:
    def __init__(self) -> None:
        self._value = 0
        self._lock = threading.Lock()

    def increment(self) -> None:
        with self._lock:
            self._value += 1

    def get(self) -> int:
        with self._lock:
            return self._value


counter = Counter()
counter.increment()
assert counter.get() == 1
~~~

When all threads follow this interface for **the same instance**, the lock protects the read–modify–write update. This mechanism **does not synchronize multiple independent processes** holding separate copies of state, or different machines over a network.

### 19.4. What if state is kept in a database?

When completed lesson counts are stored in a database, you must consider:

- Transactions.
- Atomic updates.
- Unique constraints per learner and lesson.
- Transaction isolation policies.
- Retry mechanisms after conflicts.

Do not compute `completed_count` solely by adding 1 on a stale snapshot if two requests can process the same lesson simultaneously. **Storing the set of completed IDs with a unique constraint** may reflect the "count each lesson once" business rule better than an unprotected increment counter.

## 20. Memory model: visibility order and synchronization

When multiple threads share data, the issue is not just **two increments interleaving**. CPUs, compilers, and runtimes can also optimize, buffer, or reorder operations within what the language permits.

### 20.1. Source order is insufficient to infer observed order across threads

Suppose two variables:

~~~text
data = 0
ready = false
~~~

One thread has logic:

~~~text
data = 42
ready = true
~~~

Another thread:

~~~text
if ready:
    use(data)
~~~

You cannot claim this pattern is always safe in every language just because **in source code** the write to `data` precedes `ready`. You need a **synchronization/happens-before** mechanism under **the language and platform's memory model**.

In C/C++, unsynchronized conflicting accesses across threads can create a **data race** with serious consequences under language rules. In Java, C#, Rust, Python, or other runtimes, use documented synchronization primitives rather than inferring from a generic diagram.

### 20.2. Atomicity, visibility, and ordering

Three related yet distinct properties:

- **Atomicity:** an operation is observed as an indivisible unit under the contract.
- **Visibility:** when is data written by one thread visible to another thread?
- **Ordering:** in what observable order do operations take effect?

An atomic write to one variable **does not automatically make a multi-variable sequence an atomic transaction**. To preserve an invariant between `count` and `total`, you may need to put both under the same lock, swap an immutable object via an atomic mechanism, or use an appropriate transaction.

### 20.3. Which mechanism when?

| Problem | Mechanisms often considered | What to verify |
| --- | --- | --- |
| Multiple threads incrementing a counter | Lock or atomic counter | Increment semantics and memory ordering |
| One producer, one consumer | Concurrent queue | Enqueue/dequeue rules, queue closing |
| Multiple requests updating a DB row | Transaction, CAS/version, constraint | Isolation, deadlock, retry |
| Multiple processes sharing data | Shared memory + sync, or DB/IPC | Cross-process synchronization mechanism |
| Multiple machines updating one entity | Distributed protocol, suitable transaction | Consistency, timeouts, idempotency |

There is no "single Python lock" that automatically solves every layer.

## 21. Memory, storage, and data across process boundaries

When an object is serialized to JSON, written to a database, or sent over a network, **in-process internal references** no longer retain their meaning unless the protocol is designed to describe those relationships.

### 21.1. Serialization transmits value representations

~~~python
import json

course = {
    "id": "CS-101",
    "completed": ["L1"],
}

payload = json.dumps(course)
restored = json.loads(payload)

assert restored == course
assert restored is not course
assert restored["completed"] is not course["completed"]
~~~

`restored` has equivalent data values in the example, but consists of **new containers**. Python's object identity is not carried across into JSON.

### 21.2. JSON does not automatically preserve all reference relationships

~~~python
shared = ["L1"]
data = {"a": shared, "b": shared}

restored = json.loads(json.dumps(data))

assert restored["a"] == restored["b"]
assert restored["a"] is not restored["b"]
~~~

Initially `data["a"]` and `data["b"]` pointed to **the same list**. After encoding and decoding with standard JSON as shown, the two attributes receive **two separate lists** with identical data.

If business logic needs to preserve **shared references** or graph cycles, the schema must explicitly express **object IDs and relationships**, rather than expecting standard JSON format to preserve in-memory identity.

### 21.3. Logical IDs differ from memory addresses

A course with ID `"CS-101"` can be:

- Read into a dict in process A.
- Read into another object in process B.
- Serialized over HTTP.
- Recorded in a database row.

Different objects in RAM represent **one business entity** via a stable identifier. **Python's `id(obj)` address is not `course_id`**.

### 21.4. Database data outlives program lifetime

A committed record can persist across application restarts. A local variable named `course` is merely how a call **temporarily represents** that data. Modifying `course["title"]` in RAM does not necessarily update the database unless the program performs a write operation per the data-access layer's contract.

In an ORM, change-tracking mechanisms may cause writes to happen later at flush/commit. That is **specific behavior of the ORM and transaction**, not a rule of every Python dict or object.

### 21.5. Caches and stale data

Two processes can hold **two copies** of the same business entity in RAM at different times. If one updates the database, the other's copy does not transform automatically.

Hence, beyond memory knowledge, systems need rules for **cache invalidation, versioning, consistency, and state synchronization**.

## 22. Storage cost analysis: how much memory is really needed?

When analyzing an algorithm, we typically examine **auxiliary space complexity** in terms of input size \(n\).

### 22.1. Accumulator: state that does not grow with \(n\)

~~~python
def count_completed(flags: list[bool]) -> int:
    count = 0
    for flag in flags:
        if flag:
            count += 1
    return count
~~~

Aside from the input list, the function keeps a counter and loop variable (assuming machine-word-sized values and references in a simple cost model).

\[
S_{\mathrm{aux}}(n)=O(1).
\]

Time is \(\Theta(n)\) because all \(n\) elements must be traversed in the general case.

### 22.2. Copying a list: linear auxiliary memory

~~~python
def copy_scores(scores: list[int]) -> list[int]:
    return scores.copy()
~~~

The copy creates a new container with \(n\) reference slots, so it typically needs \(O(n)\) additional memory for **the outer list structure**. It does not automatically deep-copy the inner objects.

### 22.3. Recursion and the call stack

~~~python
def recursive_sum(values: list[int], i: int = 0) -> int:
    if i == len(values):
        return 0
    return values[i] + recursive_sum(values, i + 1)
~~~

For a list of length \(n\), there can be \(\Theta(n)\) nested calls, so call management memory is typically \(O(n)\) under a model where each frame uses \(O(1)\) control data. Python has a **recursion depth limit**, so this code may fail to run for very large \(n\) even though the mathematical algorithm terminates.

If we use a loop:

~~~python
def iterative_sum(values: list[int]) -> int:
    total = 0
    for value in values:
        total += value
    return total
~~~

we generally avoid call frames growing linearly. However, with large Python integers, the size of the **accumulated value** can grow by bit count, requiring careful interpretation of the \(O(1)\) model by object/variable count.

### 22.4. Logical memory and process memory

The number of objects created by an algorithm does not equal:

- The RSS of the entire process.
- Total virtual memory.
- Allocated memory not yet returned to the OS.
- CPU cache size.
- File or database size.

An allocator can retain previously used regions for reuse. Therefore, when measuring memory, define **what is being measured** and avoid inferring from a single metric.

### 22.5. `sys.getsizeof` does not deeply measure the whole object graph

~~~python
import sys

values = [[1, 2, 3], [4, 5, 6]]
outer_size = sys.getsizeof(values)

assert isinstance(outer_size, int)
assert outer_size > 0
~~~

`sys.getsizeof(values)` reflects the size reported by the object through that interface, possibly plus related GC overhead; it **does not automatically sum the sizes of all referenced sublists and ints**. To measure fully, you must define how to handle **shared objects**, otherwise double-counting easily occurs.

## 23. Tools for observing and debugging memory

Understanding variable and memory models helps you ask the right questions when running a debugger or profiler.

### 23.1. Tracking identity and state in Python

~~~python
values = ["L1"]
alias = values

print("Same object?", values is alias)
print("Before:", values, alias)

values.append("L2")
print("After:", values, alias)
~~~

The expected output shows two names referencing one list and both observing the contents after the update.

You do not need to print `id` to prove aliasing in the example: the `is` operator is the check for **object identity**.

### 23.2. Snapshotting Python allocations with `tracemalloc`

A standard Python library tool:

~~~python
import tracemalloc

tracemalloc.start()

items = [str(i) for i in range(1000)]
current, peak = tracemalloc.get_traced_memory()

print("Current traced bytes:", current)
print("Peak traced bytes:", peak)

del items
tracemalloc.stop()
~~~

`tracemalloc` tracks allocation blocks via mechanisms it observes in Python; it is **not an exact measurement of all physical RAM of the process** or all allocations from C extensions. Exact byte counts vary across versions and environments.

### 23.3. Debuggers and breakpoints

When encountering a bug:

1. Pause before the suspected statement.
2. Inspect the **value and type** of variables.
3. Check whether multiple names reference the same object.
4. Step through statements one by one.
5. Inspect the **new state** after the statement.
6. Check error paths and side effects that occurred.

This is a practical application of the model:

\[
S_{\text{before}}
\xrightarrow{\text{statement}}
S_{\text{after}}.
\]

### 23.4. Memory bug detection tools in C/C++

Appropriate environments can use:

- **AddressSanitizer (ASan)** to help detect many memory access bugs such as use-after-free and out-of-bounds.
- **UndefinedBehaviorSanitizer (UBSan)** to help detect certain kinds of undefined behavior.
- **Valgrind/Memcheck** on supported platforms to check many read/write errors and leaks.
- **Debuggers** to inspect the call stack, pointers, and memory regions.

Every tool has limitations and can miss bugs. A run with "no warnings" **does not prove the program is safe for all inputs and all execution schedules**.

### 23.5. Testing aliasing and copying

~~~python
def test_shallow_copy_shares_nested_list():
    source = {"lessons": ["L1"]}
    copy_of_source = source.copy()

    copy_of_source["lessons"].append("L2")

    assert source["lessons"] == ["L1", "L2"]
    assert copy_of_source is not source


def test_deep_copy_independent_nested_list():
    import copy

    source = {"lessons": ["L1"]}
    snapshot = copy.deepcopy(source)
    snapshot["lessons"].append("L2")

    assert source["lessons"] == ["L1"]
    assert snapshot["lessons"] == ["L1", "L2"]
~~~

These tests verify **operation semantics** on specific data; they do not replace the specification of a business function that might also hold external resources or custom objects.

## 24. Case study: from in-RAM state to durable learning progress

Let's design a "mark lesson as completed" feature in a learning platform.

**Requirements:**

1. Each course has a valid set of lessons \(L\).
2. For each learner, the set of completed lessons \(C\) must satisfy \(C\subseteq L\).
3. Repeatedly marking the same lesson must not increase the completed lesson count.
4. Data must persist after process restarts.
5. Two concurrent requests must not create two separate completions for the same learner–lesson pair.

### 24.1. In-memory model

~~~python
class CourseProgress:
    def __init__(self, lesson_ids: set[str]):
        self._all_lessons = frozenset(lesson_ids)
        self._completed: set[str] = set()

    def complete(self, lesson_id: str) -> bool:
        if lesson_id not in self._all_lessons:
            raise ValueError("Bài học không thuộc khóa học")
        if lesson_id in self._completed:
            return False

        self._completed.add(lesson_id)
        return True

    def completed_ids(self) -> frozenset[str]:
        return frozenset(self._completed)


progress = CourseProgress({"L1", "L2"})
assert progress.complete("L1") is True
assert progress.complete("L1") is False
assert progress.completed_ids() == frozenset({"L1"})
~~~

At the single-threaded object level:

- `_all_lessons` references an immutable set of valid IDs.
- `_completed` references a mutable set.
- `complete` mutates the set's contents when the ID is valid and not yet recorded.
- `completed_ids` creates a `frozenset` so callers are not granted permission to mutate the internal set.

### 24.2. Distinguishing "object state" from "system state"

If there are two workers:

~~~text
Worker A:
  completed = {}
  complete("L1") -> {"L1"}

Worker B:
  completed = {}
  complete("L1") -> {"L1"}
~~~

Both workers may return **newly added** according to their own RAM copies, while business logic wants a single completion. Each process's memory **does not synchronize automatically**.

### 24.3. Persisting via business keys and unique constraints

A conceptual database model:

~~~sql
CREATE TABLE lesson_completions (
    learner_id VARCHAR(100) NOT NULL,
    course_id VARCHAR(100) NOT NULL,
    lesson_id VARCHAR(100) NOT NULL,
    completed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (learner_id, course_id, lesson_id)
);
~~~

The composite primary key expresses the constraint **each learner–course–lesson has at most one record**. You should add **foreign keys, validity checks, authorization rules, and business rules** appropriate to the real schema.

One write approach is using **conflict-handling insert** of the corresponding DBMS within an appropriate transaction. Exact syntax varies across database management systems.

### 24.4. Storage locations have multiple layers

~~~text
HTTP request
    |
    v
Application service
    |
    | parse learner_id, course_id, lesson_id
    v
Domain validation
    |
    | eligible, lesson exists?
    v
Database transaction
    |
    | insert completion if absent
    | enforce unique constraint
    v
Commit / reject / conflict
    |
    v
Response to client
~~~

In each layer, a name like `lesson_id` may be a **different local variable** referencing different string objects, yet carrying **the same business identifier value**. System correctness does not rely on those names having the same RAM address.

### 24.5. Distinguishing state before and after commit

~~~text
Request parsed:
  only know the input values

Validation succeeded:
  know the request satisfies conditions against the data read

INSERT executed but not yet committed:
  changes still depend on the transaction

Commit succeeded:
  reached a durability milestone under DB guarantees

Client receives response:
  can know the outcome if the message is received

Client timeout:
  not sure whether the transaction committed
~~~

A statement `status = "done"` in a program does not replace **transaction guarantees, idempotency, timeouts, and reconciliation**.

### 24.6. Invariants and testing

Properties to test:

\[
C\subseteq L,\qquad
0\le |C|\le |L|.
\]

And on the database:

- No two records with the same business key.
- Invalid lesson IDs are rejected.
- Re-marking does not increase total completions.
- Two parallel requests with the same ID do not produce two distinct completion outcomes.
- Enrollment/completion is not authorized simply because the client sent an `is_admin=True` flag.

Testing RAM objects is necessary but **insufficient**; you must test transactions and authorization at the authoritative layer.

## 25. Common misconceptions about variables and memory

| Misconception | Why it is wrong | More accurate understanding |
| --- | --- | --- |
| "Every variable corresponds to one RAM cell." | Some languages use object bindings; compilers can keep values in registers or optimize them out. | Distinguish name semantics from storage implementation. |
| "Assigning `b = a` creates a copy of the object." | For Python lists/dicts, it binds another name to the same object. | Use copying with a clear contract when independent data is needed. |
| "`==` and `is` are the same." | One compares values, one compares identity. | Pick the right relation to check. |
| "A local variable leaves scope, so the object is definitely destroyed." | The object may be returned, stored in a closure, or held by another reference. | Scope differs from lifetime. |
| "If an object is immutable, nested objects are also immutable." | A tuple can contain a mutable list. | Distinguish outer immutability from deep immutability. |
| "A printed virtual address is a physical RAM address." | Operating systems use virtual memory mapping. | Distinguish process addresses from physical addresses. |
| "`id` is a durable ID." | Object IDs are meaningful within the runtime and may be reused under runtime rules. | Use business keys/UUIDs when long-lived identity is needed. |
| "C local variables always live on the stack." | Compilers can use registers or optimize away. | Storage duration and physical layout are different concepts. |
| "`free(p)` automatically turns all aliases into NULL." | Pointer copies can still hold the old address value, though invalid to dereference. | Manage object ownership and lifetime. |
| "Python has GC, so there are no memory leaks." | Objects can be kept alive by caches/history or extensions. | Inspect the reference graph and retention policies. |
| "Two update statements form one transaction." | Exceptions or other threads can interleave. | Use transactions/locks per atomicity requirements. |
| "`x += 1` is always atomic." | Semantics depend on language, runtime, and data type. | Use documented synchronization when sharing state. |
| "JSON serialization preserves object identity." | JSON transfers values and does not preserve shared Python references by default. | Model IDs/relationships explicitly when needed. |
| "\(O(1)\) memory means the process never increases RAM." | Big-O depends on the model and omits various overheads and resources. | Specify auxiliary space, object graph, and measurements. |
| "Reading `None` means address 0." | `None` is a special Python object; a NULL pointer is a different C concept. | Do not equate logical values across languages. |
| "A function returning means all side effects are durable." | Writes may still be buffered, uncommitted, or not yet at the destination service. | Define the completion point in I/O contracts. |

### 25.1. A method for debugging misconceptions

When a piece of code behaves unexpectedly, ask in order:

1. Which **name** is being read or assigned?
2. What is the **value** of the expression at that moment?
3. Does the name point to **the same or a different object** compared to another name?
4. Does the statement **rebind a binding** or **mutate object contents**?
5. What is the **scope** of the name, and what is the **lifetime** of the object?
6. Does the state reside in **RAM, a file, a database, or a remote machine**?
7. Do **exceptions, concurrency, or commit timing** affect it?

Asking the right questions usually finds the cause faster than adding `print` to every line.

## 26. Practice exercises with solutions and analysis

### Exercise 1 — Before and after assignment

**Problem:** `x = 5; y = x; x = 8`. What are `x` and `y` at the end?

**Solution hint:** `x=8`, `y=5`. With Python integers, `y=x` binds `y` to the value-5 object; rebinding `x` does not automatically change `y`.

### Exercise 2 — List aliasing

**Problem:** After the statements:

~~~python
a = [1]
b = a
b.append(2)
~~~

what is the value of `a`?

**Solution hint:** `[1, 2]`, because `a` and `b` reference the same list and `append` mutates that list in place.

### Exercise 3 — Rebinding vs. updating

**Problem:** Compare:

~~~python
a = [1]
b = a
a = a + [2]
~~~

and:

~~~python
a = [1]
b = a
a += [2]
~~~

Does `b` have the same value in both cases?

**Solution hint:** No. In the first case `b=[1]` because `a` is bound to a new list. In the second case `b=[1,2]` because `+=` on an existing list mutates the shared object.

### Exercise 4 — Equality and identity

**Problem:** Two lists `[4,5]` are created separately. What do `a == b` and `a is b` yield?

**Solution hint:** `a == b` is true because corresponding elements are equal; `a is b` is false because the two lists are different objects.

### Exercise 5 — Scope and shadowing

**Problem:** `name="module"` at module scope; inside function `f`, `name="local"` then `return name`. After calling `f()`, has the module-level name changed?

**Solution hint:** No. Assigning `name` in the function creates a local binding. Without intentionally using `global name`, the module binding is not rebound simply because the spelling matches.

### Exercise 6 — Closures retain state

**Problem:** Why does `counter=make_counter()` keep incrementing on each call even after `make_counter` has returned?

**Solution hint:** The returned nested function retains access to the enclosing environment containing the `count` binding. Required objects/environments can outlive the call that created them.

### Exercise 7 — Late binding

**Problem:** The loop `for i in range(3): funcs.append(lambda: i)` creates three lambdas, called after the loop finishes. What is the result?

**Solution hint:** `[2,2,2]` because all read the `i` binding at call time. To get `[0,1,2]`, you can use `lambda i=i: i` to capture separate default values at creation time.

### Exercise 8 — Shallow copy

**Problem:** `source={"items":[1]}` and `clone=source.copy()`. If `clone["items"].append(2)`, does `source["items"]` change?

**Solution hint:** Yes, to `[1,2]`. The outer dictionaries are distinct, yet the inner list remains shared.

### Exercise 9 — Stack frames and lifetime

**Problem:** Function `make_list()` creates a list and returns it. Why is the list still usable in the caller?

**Solution hint:** An object's lifetime does not have to end with a local name or stack frame. The caller holds a reference to the returned object, so it remains valid.

### Exercise 10 — Array address

**Problem:** In the contiguous array model, base \(B=4096\), each element 8 bytes, what is the address of the 5th element under 0-based indexing?

**Solution hint:** \(4096+5\cdot8=4136\). This is an offset calculation in the model, not a claim that an actual array has that base.

### Exercise 11 — Use after `free`

**Problem:** In C, `p` is allocated with `malloc`, `q=p`, then `free(p)`. Can `*q` be read?

**Solution hint:** No. `q` is an alias of an allocated region whose lifetime has ended; dereferencing is invalid even though `q` still holds the old pointer value.

### Exercise 12 — Virtual memory

**Problem:** Two processes both print the virtual address `0x1000`. Are they guaranteed to be modifying the same RAM byte?

**Solution hint:** No. Each process has its own virtual address space and mappings; the same virtual address number does not imply the same physical page. Shared memory must be set up via a dedicated mechanism.

### Exercise 13 — Accessing Python lists

**Problem:** Why can a Python list of one million numbers use more memory than a fixed-type integer array with the same element count?

**Solution hint:** In standard CPython, a list holds **references to integer objects** along with management overhead. A fixed-type numeric array can generally store values more densely. Actual cost depends on type, runtime, and representation.

### Exercise 14 — Is \(O(1)\) always equally fast?

**Problem:** Two indexed array accesses are both \(O(1)\). Why can one be much slower than the other?

**Solution hint:** Cache hits/misses, page faults, locality, memory protection, system load, and many hardware factors affect latency. Big-O does not capture constants or I/O costs.

### Exercise 15 — Lost update

**Problem:** Two threads both read counter 5, both compute 6, and both write 6. How many valid increments are reflected?

**Solution hint:** Only one in the final result, even though two requests occurred. Synchronized or atomic increment operations per the contract are required.

### Exercise 16 — Atomicity and multiple variables

**Problem:** A system stores `completed_count` and `last_completed_id`. If the two fields are updated in two separate steps, what can happen?

**Solution hint:** Another thread or a mid-way failure can observe an inconsistent state. You must identify invariants and use locks/transactions or suitable versioned structures.

### Exercise 17 — Serialization and identity

**Problem:** A dict has two keys referencing the same list. After `json.dumps` then `json.loads`, are the two resulting lists guaranteed to be the same object?

**Solution hint:** No. Standard JSON describes structural values and does not preserve Python aliasing relationships. The two list values may be equal while being two distinct objects.

### Exercise 18 — Business ID vs. object ID

**Problem:** Why shouldn't `id(course)` be stored as the primary key of a `courses` table?

**Solution hint:** `id` is a runtime object identifier that can differ across processes/runs and may be reused according to rules. You need a system-defined, durable business ID.

### Exercise 19 — Space complexity

**Problem:** A function iterates over \(n\) values and keeps only `sum` and `count`. What is the auxiliary memory in terms of \(n\) under the machine-word size model?

**Solution hint:** \(O(1)\). If it created a copy of the entire input list, auxiliary memory could grow to \(O(n)\). For very large integers, the bit count storing the value must also be factored in.

### Exercise 20 — Persisting progress in a DB

**Problem:** Two workers each start with an empty RAM set, and both record `"L1"` as a completed lesson. Why isn't having the right Python object enough to prevent duplicate recording?

**Solution hint:** Two processes have separate memory and do not see each other's updates. You need business IDs and unique constraints/transactions at the authoritative storage source, plus appropriate conflict handling.

## 27. Checklist when reading or designing stateful programs

~~~text
[ ] I distinguish names in source code from values at runtime.
[ ] I know whether I am using a variable-cell model or a name-to-object reference model.
[ ] I recognize whether an assignment creates a binding or mutates an existing object.
[ ] I distinguish == from is / value equality from shared identity.
[ ] I know which names are aliases of the same mutable object.
[ ] I recognize that scope and lifetime are not the same concept.
[ ] I understand function parameters can share objects with the caller.
[ ] I have clear contracts for when a function mutates arguments or returns a snapshot.
[ ] I do not use shallow copy when independence of nested structures is required.
[ ] I do not assume every source variable has its own RAM cell.
[ ] I know stack, heap, global storage, and registers are distinct models.
[ ] I distinguish a process's virtual addresses from physical addresses.
[ ] I do not use id(obj) or addresses as durable business keys.
[ ] I do not access freed C memory or out-of-bounds array positions.
[ ] I have mechanisms to reclaim allocated regions and close external resources.
[ ] I do not expect GC to free caches or history that remain referenced.
[ ] I know which state is shared across threads or processes.
[ ] I use synchronization when performing read-modify-write on shared data.
[ ] I do not treat multiple assignment statements as an atomic transaction.
[ ] I recognize RAM data differs from committed database data.
[ ] I specify side effects after timeouts or retry requests.
[ ] I analyze allocation, copying, and locality costs when needed.
[ ] I know the limitations of measured memory metrics.
[ ] I test both before/after states and failure cases.
~~~

**Conclusion:** A variable in source code is **a means to express and access data**, not a "RAM cell" of fixed shape across all languages. At runtime, you must distinguish **names and bindings**, **storage locations**, **objects and values**, **identity and equality**, and **name scope and data lifetime**. Python clearly shows reference relationships and aliasing; C directly shows addresses, pointers, and memory management responsibilities; compilers and operating systems show that actual storage is also subject to optimizations and virtual memory.

In real systems, state can reside in **a process's RAM, shared regions, files, databases, or remote services**. A local assignment is not synonymous with a durable transaction, and two separate updates are not automatically atomic under concurrent execution. Understanding these boundaries accurately helps us **prove algorithms, choose data structures, detect memory bugs, control side effects, and design reliable software**. The most important practical question is always: **"At this moment, which names reference which data, who manages that data, and what can the next operation change?"**
