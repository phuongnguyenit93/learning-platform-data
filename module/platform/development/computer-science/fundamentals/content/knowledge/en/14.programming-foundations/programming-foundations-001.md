# Values, Variables, Names, and Program State

## 1. From a Single Line of Code to Program State

Consider three lines of Python:

~~~python
score = 7
score = score + 2
passed = score >= 8
~~~

The final result is that `score` represents the value 9 and `passed` represents the value `True`. However, simply saying "the program stores three lines" does not explain **why** the result changes. We need to distinguish:

- **Value:** the data that an operation acts on, such as 7, 9, `True`, the string `"Passed"`, or a list.
- **Name / identifier:** a symbol in source code used to refer to an entity or value according to language semantics, such as `score`.
- **Variable:** a concept that allows accessing or tracking data that can vary over time. Depending on the language, a variable may be modeled as a **named storage location** or as a **binding between a name and an object**.
- **Assignment:** an operation that changes the binding or the contents of a storage location, depending on the language.
- **Program state:** the set of information needed to determine the next steps of a program in the model being considered, such as variable values, objects in memory, the call stack, and the current instruction position.

This lesson belongs to the **Programming Foundations** chapter in the computer science fundamentals module. The goal is not merely to memorize variable syntax, but to understand how **logical thinking, information representation, algorithms, and execution state** connect with one another. These concepts continue to appear when studying data structures, operating systems, networking, databases, program correctness, and concurrency.

After this lesson, you will be able to:

1. Distinguish among name, value, object, type, storage location, and state.
2. Explain assignment, reading variables, updates, and misconceptions about the `=` sign.
3. Distinguish **rebinding a name** from **mutating an object**, and understand aliasing.
4. Understand scope, lifetime, function parameters, and local variables.
5. Trace state across statement steps, loops, and function calls.
6. Identify pitfalls involving references, copying, default values, closures, and shared data.
7. Design testable programs using immutability and by limiting unnecessary side effects.

## 2. What Is a Value?

A **value** is a piece of data that a program can create, read, compare, store, or pass to a function. For example:

| Python example | Data meaning | One classification |
| --- | --- | --- |
| `42` | The integer forty-two | `int` |
| `3.5` | Floating-point approximate number | `float` |
| `True` | Boolean true value | `bool` |
| `"xin chào"` | Character string | `str` |
| `None` | Special value indicating the absence of a normal value | `NoneType` |
| `[2, 4, 6]` | A three-element list | `list` |
| `{"id": 7, "active": True}` | Key–value mapping | `dict` |
| `(1, 2)` | A two-element tuple | `tuple` |

A **literal** is a direct syntactic representation of certain kinds of values in source code, such as `7`, `"abc"`, or `True`. A value can also **be computed** from an expression:

~~~python
base = 10
price = base * 1.08   # expression produces a numeric value
label = "CS" + "-101" # expression produces a new string
~~~

**Not every value has a programmer-assigned name.** The expression `2 + 3` produces the result 5 without needing to be bound to a name.

### 2.1. A Value's Representation and the Value Itself Can Be Distinguished

In the binary number system, the integer 13 can be represented by the bit string `00001101` in an unsigned 8-bit region. A numeric value **is not** the character string `"13"` itself, nor is it identical to its binary representation.

~~~python
a = 13
b = "13"

print(a == b)       # False: integer differs from string
print(a + 2)        # 15
print(b + "2")      # '132'
~~~

A string is textual data; an integer is a numeric value. **Intentional type conversion** is required if you want to turn a string into a number.

### 2.2. Values and Types

A **type** specifies a set of values and the operations or behaviors that are meaningful for them in a language model.

- Integers can be added, multiplied, and compared.
- Strings can be concatenated and searched for substrings.
- Lists can be indexed, and elements can be added or removed if the structure is mutable.
- Boolean values can be used in conditions and logical operations.

Different languages may specify **the same symbol with different behaviors**. For example, `+` may add numbers or concatenate strings; depending on the language, adding two different types may be rejected or trigger automatic conversion.

## 3. Names, Variables, and Bindings Are Not Always the Same Thing

Consider:

~~~python
temperature = 28
~~~

At the source-code level, `temperature` is a **valid name**. In Python, the assignment statement binds that name to an **integer object** with value 28 in the appropriate namespace.

In C:

~~~c
int temperature = 28;
~~~

`temperature` is an `int` variable with a declared **storage location and type**; the assignment places the value 28 into that location.

Both allow writing the expression `temperature + 2`, but **the object and storage models are not identical**.

### 3.1. Two Useful Mental Models

**Storage-location model** (close to C `int` variables):

~~~text
Name: temperature
       |
       v
+-------------------+
| int storage cell  |
| value: 28         |
+-------------------+
~~~

**Name–object binding model** (well suited for learning Python):

~~~text
Name temperature ------> int(28) object
~~~

If you execute `temperature = 30`:

- In the C model, the contents of the `int` cell are overwritten with 30.
- In the Python model, the name `temperature` is rebound to an object representing 30; the previous object 28 is not "modified into" 30.

Do not treat these pedagogical diagrams as exact blueprints of every runtime optimization. A compiler may keep values in registers or optimize away certain writes; we are describing **program-observable semantics**.

### 3.2. Must a Variable Be Mutable?

A **name** may or may not be rebound, depending on the language and declaration. An **object** may be mutable or immutable—that is an independent axis.

For example, in JavaScript:

~~~javascript
const items = [1, 2];
items.push(3);       // valid: mutates the array itself
// items = [4, 5];   // TypeError: cannot reassign a const binding
~~~

`const` prevents **rebinding the binding**, not automatically making the array object deeply immutable.

In Python, there is no general-purpose binding-level constant keyword equivalent to `const`; uppercase naming conventions like `MAX_RETRIES` signal intent, not automatic prevention of rebinding. The `Final` type annotation helps static type checkers express intent, but does not lock rebinding at runtime by default.

### 3.3. Names Can Point to the Same Object

~~~python
x = [10, 20]
y = x
~~~

Diagram:

~~~text
Name x ----+
           |
           v
       [10, 20]
           ^
           |
Name y ----+
~~~

Both names can observe **the same list**. Two names do not mean two copies of the data. This is called **aliasing**, which will be analyzed in a later section.

## 4. Assignment: A State Transition, Not a Mathematical Equation

In mathematics, the expression:

\[
x=x+1
\]

is an equation with **no solution** over ordinary integers. In many programming languages, the syntax:

~~~python
x = x + 1
~~~

is **an update statement**. To read it accurately:

1. Evaluate the right-hand side `x + 1` using the value of `x` in the state **before** the assignment.
2. Assign/rebind `x` to the result according to the language semantics.
3. Continue the program in the state **after** the assignment.

Example:

~~~text
Before: x = 5
Evaluate right-hand side: 5 + 1 = 6
After: x = 6
~~~

Assignment is a **state transition** from a prior state to a subsequent state, not a theorem claiming `5=6`.

### 4.1. A Simple State-Mapping Model

If we model the state of integer variables as a mapping:

\[
\sigma:\text{Name}\longrightarrow\text{Value},
\]

then before the assignment step, `σ(x)=5`; after `x = x + 1`:

\[
\sigma'(x)=\sigma(x)+1=6.
\]

Other names keep their previous values, unless evaluation has side effects or the language has related update mechanisms.

This model works well for learning **sequential algorithms on simple values**. With mutable objects and references, we need to add an **object store (heap/store)** to the model, because mutating an object can affect multiple names at once.

### 4.2. Statement Order Matters

~~~python
x = 2
y = x
x = 9

print(x)  # 9
print(y)  # 2
~~~

`y = x` takes the existing binding/value according to Python semantics; then `x` is rebound to 9. Integer objects are treated as **immutable**, so changing the binding of `x` does not change the integer that `y` points to.

With a list it is different because **the object's contents** can be changed:

~~~python
x = [2]
y = x
x[0] = 9

print(x)  # [9]
print(y)  # [9]
~~~

The difference is not that "Python assigns numbers by value but lists by reference" via some special argument-passing mechanism; in Python, names always bind to **objects**, but integers are immutable while lists can be mutated.

## 5. Reading Variables, Uninitialized Variables, and Name Errors

In a program, **reading** a variable requires a valid value or binding to exist at that point.

~~~python
def total_price(price: int, quantity: int) -> int:
    return price * quantity
~~~

The two parameters `price` and `quantity` have values when the function is validly called.

By contrast:

~~~python
def broken(flag: bool) -> int:
    if flag:
        result = 10
    return result
~~~

When `flag=False`, the execution path does not execute the assignment to `result` before `return`. In Python, because `result` is assigned in a branch inside the function body, it is treated as a local name, and that execution path raises `UnboundLocalError`.

### 5.1. Declaration Does Not Mean Initialization in Every Language

In some languages, the program must initialize a variable before reading it or has compile-time checks. In C, reading an uninitialized automatic variable gives no guaranteed behavior, and certain cases fall under **undefined behavior** according to language rules.

~~~c
int n;
/* Do not read n here while it is uninitialized. */
n = 5;
~~~

Do not assume "a newly declared variable starts at 0" in every location and every language. Variables with **static storage duration** in C have different initialization rules from automatic local variables without an initializer.

### 5.2. An Undefined Name Differs from a Name with Value None

~~~python
x = None
print(x)          # None

# print(y)        # NameError if y does not exist in the lookup scope
~~~

The name `x` has a valid binding to the `None` object. Meanwhile, `y` has no binding and cannot be read. "Empty/absent value" and "undefined name" are two distinct situations.

### 5.3. Why Clear Naming Supports Correctness

Compare:

~~~python
a = 24
b = 60
c = a * b
~~~

with:

~~~python
hours_per_day = 24
minutes_per_hour = 60
minutes_per_day = hours_per_day * minutes_per_hour
~~~

Both compute the same number, but the names in the second example convey **domain meaning, units, and relationships**. They reduce the chance of accidentally adding a value in seconds to a value in minutes.

Good names do not replace type checking or testing, but they lay a foundation for **specification and maintenance**.

## 6. Operators, Expressions, and Side Effects

An **expression** is a syntactic construct that is evaluated to produce a result or behavior depending on the language. A **statement** directs an action such as assignment, branching, looping, or returning.

~~~python
subtotal = 200 + 50  # arithmetic expression on the right-hand side
if subtotal >= 250:  # conditional expression
    print("Threshold met") # expression statement calling a function with I/O side effect
~~~

In Python, assignment is typically a statement; a conditional expression produces a Boolean result or is interpreted according to truthiness rules.

### 6.1. Side Effects

A function has a **side effect** if, during execution, it modifies observable state outside its return value, such as:

- Mutating a list passed in as an argument.
- Writing to a file or database.
- Sending data over a network.
- Modifying a global variable.
- Printing to the terminal.

~~~python
def pure_square(x: int) -> int:
    return x * x

def record_square(x: int, output: list[int]) -> int:
    result = x * x
    output.append(result)  # mutates list
    return result
~~~

`pure_square` is a **pure function in the current integer and computation model**: the same input yields the same output and it changes no external state. `record_square` both returns a value and mutates the `output` list.

These properties matter when writing tests, parallelizing, or reasoning about algorithms.

### 6.2. Short-Circuit Conditions

~~~python
items = []
if items and items[0] > 0:
    print("First element is positive")
~~~

In Python, `and` evaluates the left operand first and **does not evaluate the right operand** if the left side is already falsy. Because an empty `items` is falsy, `items[0]` is not accessed, avoiding an `IndexError`.

However, expressions with side effects need careful inspection: skipping evaluation of the right-hand side can change the amount of I/O or the number of updates performed.

### 6.3. Evaluation Order Depends on the Language

Do not infer that all languages evaluate all operands in the same order. Python specifies left-to-right evaluation in many cases; C/C++ have different sequencing rules, and certain expressions with unsequenced modifications can cause undefined behavior.

A safe programming practice is to **avoid placing multiple interdependent state mutations in a single hard-to-read expression**. If order matters, split them into explicit statements.

## 7. Rebinding a Name vs. Mutating an Object

A name can change its binding while the old object still exists. Conversely, an object can have its contents modified while the name's binding stays the same.

### 7.1. Rebinding: Changing Which Object a Name Points To

~~~python
items = [1, 2]
alias = items
items = [3, 4]

print(items)  # [3, 4]
print(alias)  # [1, 2]
~~~

The statement `items = [3,4]` creates a new list and binds `items` to it. `alias` still points to the original list.

~~~text
Before:
items ----+
          +---> [1, 2]
alias ----+

After:
items --------> [3, 4]
alias --------> [1, 2]
~~~

### 7.2. Mutation: Modifying the Object Itself

~~~python
items = [1, 2]
alias = items
items.append(3)

print(items)  # [1, 2, 3]
print(alias)  # [1, 2, 3]
~~~

`append` modifies the original list, so both names observe the change.

**Rule of thumb for reasoning:** for any statement, ask "does it change a **name binding** or change **object contents**?". If it mutates an object, look for all names/paths that may reference that same object.

### 7.3. Augmented Assignment Can Differ by Type

~~~python
x = 5
y = x
x += 1

print(x, y)  # 6 5
~~~

In Python, `int` is immutable, so `x += 1` binds `x` to a new value.

~~~python
x = [1, 2]
y = x
x += [3]

print(x)  # [1, 2, 3]
print(y)  # [1, 2, 3]
~~~

For a Python `list`, `+=` typically extends **the existing list**, so `y` also sees the change.

Do not mechanically rewrite `x = x + [3]` and `x += [3]` back and forth if the program has aliases. The two expressions can differ in **identity and side effects** for lists.

## 8. Value Equality vs. Object Identity

For objects, distinguish between:

- **Equality (`==` in Python):** are the two objects considered equal in content/semantics?
- **Identity (`is` in Python):** do the two expressions point to **the exact same object**?

~~~python
a = [1, 2]
b = [1, 2]
c = a

print(a == b)  # True: equal contents
print(a is b)  # False: two separately created lists
print(a is c)  # True: same object
~~~

### 8.1. Do Not Use `is` to Compare Ordinary Numbers or Strings

~~~python
x = 1000
y = 1000

print(x == y)  # value comparison, True
# Do not rely on x is y to check whether two numbers are equal.
~~~

The runtime may **reuse/intern** certain objects in specific contexts; never rely on `is` to compare integers or strings for equal content.

A common valid use of `is`:

~~~python
value = None
if value is None:
    print("No data")
~~~

`None` is a singleton in Python, so an identity check is appropriate.

### 8.2. Shared References: A Common Source of Cross-Function Bugs

~~~python
def add_tag(tags: list[str]) -> None:
    tags.append("new")

original = ["urgent"]
alias = original
add_tag(original)

print(alias)  # ['urgent', 'new']
~~~

The function does not return a new list; it **mutates the object provided by the caller**. If the caller expected no state change, this is a contract violation, even though the code raises no exception.

## 9. Copying Data: A New Name Is Not a New Copy

If you need to process data **without modifying the source**, you must first determine at what level the copy is made.

### 9.1. Binding Two Names to the Same Object

~~~python
original = [10, 20]
other = original

other[0] = 99
print(original)  # [99, 20]
~~~

`other = original` **does not copy** the list contents. Both names point to the same object.

### 9.2. Shallow Copy

~~~python
original = [[1], [2]]
shallow = original.copy()

print(shallow is original)       # False
print(shallow[0] is original[0]) # True

shallow.append([3])
print(original)                 # [[1], [2]]

shallow[0].append(9)
print(original)                 # [[1, 9], [2]]
~~~

`copy()` creates a **new outer list**, but the inner elements are still the old references. Appending an element to the new outer list does not increase the original list's length; mutating a shared inner list affects both.

### 9.3. Deep Copy

~~~python
from copy import deepcopy

original = [[1], [2]]
independent = deepcopy(original)

independent[0].append(9)
print(original)     # [[1], [2]]
print(independent)  # [[1, 9], [2]]
~~~

`deepcopy` attempts to recursively copy an object graph according to library rules; it maintains a memoization mechanism to handle duplicate references and many cyclic structures.

However, **not every resource can be deep-copied in the sense of complete independence**: file handles, sockets, database connections, locks, and library-managed objects may have special copying semantics or be unsupported. You must understand the object type's contract rather than assuming `deepcopy` creates a valid copy for everything.

### 9.4. Memory and Algorithmic Cost

- `other = original`: assigns one binding, typically O(1).
- `original.copy()` with `n` elements: copies `n` references, typically **O(n)** time/memory for the outer list.
- `deepcopy`: cost depends on the entire reachable object graph, not just the outer list's length.

This is an example showing how a decision about **state semantics** also changes **resource complexity**.

## 10. Scope of a Name: Where Is a Name Found?

**Scope** determines the region of a program in which a declaration or name binding can be referenced under the language's rules.

In Python, a common mnemonic for looking up a name that is not assigned at the read site is **LEGB**:

1. **L — Local:** the current function's scope.
2. **E — Enclosing:** any enclosing function scopes.
3. **G — Global:** the module-level namespace.
4. **B — Builtins:** built-in names such as `len`, `range`.

~~~python
value = "module"

def outer():
    value = "outer"

    def inner():
        value = "inner"
        return value

    return inner()

print(outer())  # inner
print(value)    # module
~~~

The name `value` inside `inner` is a local name that **shadows** names spelled the same in outer scopes. Shadowing does not automatically modify the values of variables with the same name in other scopes.

### 10.1. Local Names and `UnboundLocalError`

~~~python
count = 10

def broken():
    print(count)
    count = 20
~~~

In Python, because the body of `broken` contains the assignment `count=20`, `count` is treated as a local variable inside the function (unless declared `global`). Therefore, reading `count` before it is assigned raises `UnboundLocalError`, even though the module has `count=10`.

Fix according to intent:

- If you only need to read the global value, **do not assign** to the same name inside the function.
- If you need to create a new local value, use a different name.
- If you genuinely must mutate module state, use `global` intentionally and consider side effects.

### 10.2. `global` Changes Bindings in the Module Namespace

~~~python
counter = 0

def increment_global():
    global counter
    counter += 1

increment_global()
print(counter)  # 1
~~~

The `global` keyword specifies that assigning to `counter` inside the function assigns to **the module-level namespace**. It is not a thread-synchronization mechanism and does not make the increment atomic.

### 10.3. `nonlocal` for Names in Enclosing Functions

~~~python
def make_counter():
    count = 0

    def increment():
        nonlocal count
        count += 1
        return count

    return increment


next_number = make_counter()
print(next_number())  # 1
print(next_number())  # 2
~~~

`nonlocal` indicates that assigning to `count` inside `increment` updates the binding in the nearest appropriate enclosing function scope rather than creating a new local name.

If you replace `count += 1` **without `nonlocal`**, Python treats `count` as local to `increment` and fails when reading it before assignment.

### 10.4. Scope Is Not Lifetime

A name may be **invisible from a given source location** while the object bound to it remains alive through a closure or another reference.

For example, `count` inside `make_counter` cannot be accessed directly by name from outside, yet the closure `next_number` retains access to the created state.

## 11. Lifetime: When Does a Storage Region or Object Still Exist?

**Lifetime** is the duration during which a storage entity or object exists under the language/runtime semantics.

Do not conflate these concepts:

- **Scope:** the region of code where a name can be resolved.
- **Lifetime:** how long an object/storage region continues to exist.
- **Reachability:** whether there is a reference path from the considered runtime roots to the object.
- **Ownership:** a concept/rule regarding the right to manage or mutate a resource in certain languages.

### 11.1. A Function Returning an Object That Outlives the Call

~~~python
def create_group():
    group = ["A", "B"]
    return group

students = create_group()
print(students)  # ['A', 'B']
~~~

The local name `group` is no longer in use for that call once the function returns, but the list is still referenced by `students`. Therefore, you cannot conclude "once a function finishes, every object created inside it disappears."

### 11.2. Stack Frames and Heap at the Conceptual Level

When a function is called, the runtime typically manages information such as parameters, local variables, the return address, and execution state in an **activation record / stack frame**, or an equivalent implementation-defined structure.

Objects whose lifetime extends beyond a single call may be managed on the **heap or object store**. However, actual layout depends on the language and compiler: optimizations may place data in registers, stack regions, or other structures.

~~~text
Function call
  |
  +-- frame: local names and current execution state
  |
  +-- reference ------> object that may outlive the call
~~~

This is an explanatory diagram, not a guarantee that every language has identical stack and heap structures.

### 11.3. Garbage Collection and Resource Management

Python has automatic object lifecycle management; in CPython this typically uses **reference counting** combined with a cyclic garbage collector, while other Python runtimes may use different mechanisms.

Do not rely on the moment an object becomes unreferenced to close files, finish transactions, or release locks. For external resources, use **explicit resource management**:

~~~python
with open("example.txt", "w", encoding="utf-8") as f:
    f.write("An example line")
~~~

This example merely illustrates Python syntax and does not require running or creating files during the lesson. `with` ensures the file is closed when exiting the block in situations supported by the context manager.

**Memory collection** does not replace properly managing sockets, files, transactions, or locks.

## 12. Parameter Passing: Python, C, and Easily Confused Rules

When calling a function, data is passed to the function's parameters. Different languages have different argument-passing semantics.

### 12.1. Python: Parameters Are Local Names Bound to Passed Objects

~~~python
def change_number(x: int) -> None:
    x = 99

number = 5
change_number(number)
print(number)  # 5
~~~

The parameter `x` initially binds to the integer object passed via `number`; `x=99` merely **rebinds the local name `x`**, leaving `number`'s binding in the caller unchanged.

~~~python
def change_list(items: list[int]) -> None:
    items.append(99)

values = [5]
change_list(values)
print(values)  # [5, 99]
~~~

Here the parameter `items` and `values` point to **the same list object**; `append` mutates that object.

A clear way to describe this at a conceptual level is **call by sharing** or **pass object references by value**. Do not describe Python as having two different parameter-passing mechanisms simply because `int` and `list` produce different observable results.

### 12.2. Rebinding Inside a Function Does Not Modify the Caller's List

~~~python
def replace_list(items: list[int]) -> None:
    items = [100, 200]

values = [5]
replace_list(values)
print(values)  # [5]
~~~

If you want the caller to receive a new list, **return** it and reassign explicitly:

~~~python
def replace_list(items: list[int]) -> list[int]:
    return [100, 200]

values = [5]
values = replace_list(values)
print(values)  # [100, 200]
~~~

### 12.3. C: Arguments Are Passed by Value

In C, ordinary parameters receive **a copy of the argument's value**:

~~~c
void set_to_99(int x) {
    x = 99;
}

int main(void) {
    int number = 5;
    set_to_99(number);
    /* number is still 5 */
    return 0;
}
~~~

If you want a function to modify the caller's variable, you can pass **its address** via a pointer:

~~~c
void set_to_99(int *p) {
    *p = 99;
}

int main(void) {
    int number = 5;
    set_to_99(&number);
    /* number is now 99 */
    return 0;
}
~~~

Even in the pointer example, **the pointer value** is copied into parameter `p`; `*p=99` modifies the memory location that the pointer points to. This is the difference between **reassigning a pointer parameter** and **writing through a pointer**.

### 12.4. Understand the Contract Instead of Memorizing Slogans

To understand a function call, ask:

1. Which objects are **shared** between the function and the caller?
2. Can the function **rebind a parameter** or **mutate an object/storage location**?
3. What changes outside the function are observable?
4. Does the function return a value or a new object?

These questions are more accurate and useful than the vague rule "simple types pass by value, complex types pass by reference."

## 13. Closures: Functions Can Also Carry State

A **closure** is a function that can access bindings from the lexical scope in which it was created, even after the enclosing function call has finished.

~~~python
def make_multiplier(factor: int):
    def multiply(x: int) -> int:
        return factor * x
    return multiply


double = make_multiplier(2)
triple = make_multiplier(3)

print(double(5))  # 10
print(triple(5))  # 15
~~~

`multiply` reads `factor` from the enclosing scope. Each call to `make_multiplier` can create a closure carrying a binding to a different `factor` value.

### 13.1. Closures with Mutable State

~~~python
def make_counter():
    count = 0

    def next_value():
        nonlocal count
        count += 1
        return count

    return next_value


c1 = make_counter()
c2 = make_counter()

print(c1())  # 1
print(c1())  # 2
print(c2())  # 1
~~~

Two calls to `make_counter` create **two separate states** for `count`. However, if multiple places hold references to **the same closure `c1`**, they share `c1`'s state.

### 13.2. Late-Binding Pitfall in Loops

~~~python
functions = []
for i in range(3):
    functions.append(lambda: i)

print([f() for f in functions])  # [2, 2, 2]
~~~

In Python, these lambdas read the name `i` at **call time**, not capturing the value of `i` on each iteration as beginners often imagine. When the loop ends, `i=2`, so all three return 2.

If you need to store each iteration's value, you can use a default parameter:

~~~python
functions = []
for i in range(3):
    functions.append(lambda i=i: i)

print([f() for f in functions])  # [0, 1, 2]
~~~

Default values are **evaluated when the function definition expression executes**, so it retains the corresponding `i` value at the time each lambda is created.

## 14. Mutable Default Values: A Very Common State Bug

### 14.1. A Default List Is Created Once

~~~python
def add_item(item, items=[]):
    items.append(item)
    return items

print(add_item("A"))  # ['A']
print(add_item("B"))  # ['A', 'B'] - can be surprising
~~~

In Python, the default list expression `[]` is evaluated when **the function definition is executed**, not on each call. Calls that omit `items` reuse the same default list object; state from the previous call carries over to the next.

### 14.2. Appropriate Pattern When Each Call Needs a New List

~~~python
def add_item(item, items=None):
    if items is None:
        items = []
    items.append(item)
    return items

print(add_item("A"))  # ['A']
print(add_item("B"))  # ['B']
~~~

The `items=None` pattern followed by creating a new list avoids unintended sharing. If the caller **intentionally passes a list**, this function still **mutates that list**, and the contract must state so clearly.

A design that never mutates its input can use:

~~~python
def append_copy(item, items=None):
    base = [] if items is None else list(items)
    base.append(item)
    return base
~~~

Here, if `items` is a list, we create a **shallow copy** of the outer list; inner child objects may still be shared.

## 15. Distinguishing Immutability of Names, Objects, and Nested Structures

There are three separate questions:

1. **Can the name be rebound?**
2. **Can the object the name points to have its contents modified?**
3. **Can objects nested inside it be modified?**

Consider:

~~~python
record = ("An", [8, 9])
# record[0] = "Binh"    # TypeError: tuple does not support item assignment

record[1].append(10)
print(record)           # ('An', [8, 9, 10])
~~~

A `tuple` does not allow replacing the reference at `record[1]`, yet it contains a **mutable list**. Thus, immutability of the outer container does not mean the entire nested **object graph** is deeply immutable.

### 15.1. Immutable Values Reduce the Bug Surface

When using integers, strings, or tuples containing immutable components, reasoning is usually easier:

- Another function cannot silently mutate an integer object itself.
- Values can serve as keys in certain structures if they also satisfy hashability requirements.
- Changes must be represented by **new values/objects**, making update paths easy to trace.

However, **immutable does not mean stateless**: a name can still be rebound to a new value, a program still has state elsewhere, and immutable data can still be stored inside a mutable variable.

### 15.2. Resource Optimization with Immutable Data

Sharing immutable objects can save memory and is convenient in concurrent systems, because readers need not worry about an object's contents being mutated through another alias. However, if every update must create a very large new structure, memory/time cost may increase; **persistent data structures** with structural sharing can be used to balance this.

Choosing between in-place updates and creating new values directly affects **complexity, testability, and concurrency**.

## 16. Dynamic vs. Static Typing: Where Do Checks Happen?

In Python, **a name is not fixed to a single value type** by ordinary declarations:

~~~python
value = 10
value = "mười"
~~~

Both statements are valid under Python semantics. However, subsequent operations still require **values of compatible types**:

~~~python
value = "mười"
# value + 1     # TypeError
~~~

Python is a **dynamically typed** language: objects carry types, and operations are checked/resolved according to runtime semantics.

In a statically typed language like C:

~~~c
int value = 10;
/* value = "mười";  // Type incompatible as an ordinary int assignment */
~~~

The variable `value` has a declared type; many incompatibilities are caught at compile time.

### 16.1. Type Annotations in Python Do Not Lock Runtime Behavior

~~~python
age: int = 20
age = "twenty"  # Python runtime does not block this solely because of the annotation
~~~

A **static type checker** can warn about this mismatched assignment, but if you simply run standard Python, annotations do not automatically enforce rejection of assignments.

To validate input data from the network or files, **runtime validation** or a library/type with an appropriate checking contract is still required.

### 16.2. Explicit Type Conversion

~~~python
raw_age = "21"
age = int(raw_age)
print(age + 1)  # 22
~~~

`int("21")` converts a valid string to an integer. If the string cannot be parsed as a number, it can raise `ValueError`, which must be handled at the external data boundary.

Do not assume that numeric values stored in JSON, CSV, or HTML form fields already have the desired Python type; data transported over a network usually needs **decoding, validation, and conversion**.

## 17. Good Variable Names Are Part of the Specification

Names like `time`, `price`, `count` are better than `a`, `b`, `c`, yet sometimes still not clear enough. When a system has multiple units or data domains, clarify the meaning:

~~~python
duration_seconds = 90
timeout_milliseconds = 5000
score_out_of_10 = 8.5
student_id = "STU-104"
is_completed = True
~~~

These names convey:

- Units of measurement (seconds, milliseconds).
- Value domain (score out of 10).
- Identifier kind (student ID).
- Boolean meaning (whether completed or not).

### 17.1. Naming and Avoiding Shadowing Builtins

In Python:

~~~python
numbers = [3, 5, 7]
total = sum(numbers)
~~~

If you assign `sum = 0` in the same scope, you shadow the builtin name `sum`, and later `sum(numbers)` fails when attempting to call an integer as a function.

Avoid using names like `list`, `dict`, `sum`, `str` for variables without clear reason, especially in learning code.

### 17.2. Do Not Use Names to Pass Sensitive Information

Variable names can appear in stack traces, logs, or analysis tools. Do not embed passwords, tokens, or personal data in **symbol names** or commit them as literal values just for testing convenience. Sensitive data must be managed through proper configuration and secret-management mechanisms; naming a variable "secret" is not enough.

## 18. Step-by-Step State Tracing

One of the most fundamental skills in learning programming is **hand-simulating** statements and recording the state after each step.

Consider:

~~~python
balance = 100
fee = 5
balance = balance - fee
fee = fee + 2
balance = balance - fee
~~~

Trace table:

| Step | Statement just executed | `balance` | `fee` |
| ---: | --- | ---: | ---: |
| 0 | Uninitialized | Undefined | Undefined |
| 1 | `balance = 100` | 100 | Undefined |
| 2 | `fee = 5` | 100 | 5 |
| 3 | `balance = balance - fee` | 95 | 5 |
| 4 | `fee = fee + 2` | 95 | 7 |
| 5 | `balance = balance - fee` | 88 | 7 |

The key: at **each step**, the right-hand side is evaluated from the current state, and then the assignment changes the state for the next step.

### 18.1. State Includes More Than Printed Variables

If the program also keeps a list:

~~~python
balance = 100
history = []
history.append(balance)
balance -= 5
history.append(balance)
~~~

Result:

~~~text
balance = 95
history = [100, 95]
~~~

A trace table that records only `balance` while omitting the `history` object will not fully describe the observable state.

At a general modeling level, we can write:

\[
State=(pc,\ environment,\ store,\ external\ state),
\]

where:

- `pc` (*program counter*) indicates the current instruction/control position being executed.
- `environment` maps names in scope to locations or objects.
- `store` holds mutable data/objects.
- `external\ state` represents the modeled external state such as files, databases, queues, or messages.

Not every model needs all four parts; a sequential arithmetic problem may only need a table of integer variables.

### 18.2. State Transition Diagram

~~~text
S0: balance=100, fee=5
           |
           | balance = balance - fee
           v
S1: balance=95, fee=5
           |
           | fee = fee + 2
           v
S2: balance=95, fee=7
           |
           | balance = balance - fee
           v
S3: balance=88, fee=7
~~~

When studying logic and program verification, steps of the form `S_i → S_{i+1}` are the foundation for reasoning about **the correctness** of individual operations and the whole execution sequence.

## 19. Loops: State, Invariants, and Termination

A loop is where some variables change many times; therefore, distinguish:

1. **Control variables**: indices, counters, stop flags.
2. **Accumulator variables**: sums, products, best solution so far.
3. **Input data**: may stay unchanged or be modified per specification.
4. **Invariants**: predicates that must hold at predetermined checkpoints.

Example summing from 1 to `n`:

~~~python
def sum_1_to_n(n: int) -> int:
    if n < 0:
        raise ValueError("n phai khong am")

    i = 0
    total = 0

    while i < n:
        i += 1
        total += i

    return total
~~~

### 19.1. Establishing the Invariant

At the start of each condition check:

\[
0\le i\le n,
\]

\[
total=\sum_{k=1}^{i}k=\frac{i(i+1)}{2}.
\]

**Initialization:** `i=0`, `total=0`; the empty sum is 0.

**Maintenance:** assume it holds at `i<n`. The loop body increments `i` to `i+1` and adds that exact value to `total`. By the sum of consecutive integers formula:

\[
\frac{i(i+1)}{2}+(i+1)=\frac{(i+1)(i+2)}{2},
\]

so the invariant continues to hold.

**Termination:** when the condition `i<n` is false and `i≤n` still holds, we have `i=n`. Thus:

\[
total=\frac{n(n+1)}{2}.
\]

**Guaranteed termination:** the quantity `n-i` is a non-negative integer at the start of the loop and decreases by 1 each iteration down to 0, so the loop terminates.

This illustrates **total correctness** on integer inputs `n≥0` under Python integer semantics and the stated assumptions.

### 19.2. State Error When Forgetting to Update the Control Variable

~~~python
i = 0
while i < 3:
    print(i)
    # Missing i += 1
~~~

With this condition and state, `i` never changes, so the loop makes no progress toward the termination condition. A small error in updating state can cause the program to run forever.

**Correctness of computation** and **termination** must be treated as two separate requirements.

### 19.3. Loops Do Not Necessarily Need External Mutable Variables

A recursive function also expresses state progression through **parameters of successive calls**, such as `countdown(n-1)`. State can live on the **call stack**, not only in a variable updated with `+=`.

## 20. Pure Functions, Isolated State, and Testability

When a function depends only on its inputs and returns a result, it is easier to describe as a mathematical relation.

~~~python
def calculate_total(price: int, quantity: int) -> int:
    return price * quantity
~~~

Assuming inputs are valid integers, `calculate_total(7,3)` always returns 21 and modifies no external object.

By contrast:

~~~python
tax_rate = 0.1

def total_with_tax(price: float) -> float:
    return price * (1 + tax_rate)
~~~

This function depends on the module-level name `tax_rate`. If that name is rebound elsewhere, the same `price` can yield a different result. It is not pure under a mutable module-state model.

### 20.1. Passing Dependencies as Parameters

~~~python
def total_with_tax(price: float, tax_rate: float) -> float:
    return price * (1 + tax_rate)
~~~

Now the information used in the calculation is expressed explicitly in the parameters. Results are reproducible and easy to test.

### 20.2. Benefits of Local State

- **Easier to understand:** you know exactly which data affects the result.
- **Easier to test:** no need to set up and restore global variables in every test.
- **Easier to reuse:** the function works across multiple contexts.
- **Easier to parallelize:** lower risk of contention over shared data.
- **Easier to prove:** preconditions and postconditions are usually stated clearly in terms of inputs and outputs.

This does not mean every program must be completely stateless. Real applications need to store progress, transactions, caches, and connections; the goal is to **keep side effects explicit and manage their boundaries**.

### 20.3. Separating Pure Logic from I/O Operations

~~~python
def eligible(completed: bool, exam_score: float) -> bool:
    return completed and exam_score >= 7.0


def process_record(record: dict) -> bool:
    # Interaction with external data is the surrounding layer.
    return eligible(record["completed"], record["exam_score"])
~~~

`eligible` is easy to test using truth tables and boundary values. `process_record` also needs to handle missing keys, wrong types, invalid data, or fetching records from a DB in an outer calling layer. Separating logic gives each layer **appropriate contracts and tests**.

## 21. Stateful Objects: Encapsulating Behavior and Invariants

An object can bundle related values into **internal state** while providing methods to update them according to rules.

~~~python
class Wallet:
    def __init__(self, opening_balance: int = 0):
        if opening_balance < 0:
            raise ValueError("So du dau ky khong am")
        self._balance = opening_balance

    @property
    def balance(self) -> int:
        return self._balance

    def deposit(self, amount: int) -> None:
        if amount <= 0:
            raise ValueError("So tien nap phai duong")
        self._balance += amount

    def withdraw(self, amount: int) -> bool:
        if amount <= 0:
            raise ValueError("So tien rut phai duong")
        if amount > self._balance:
            return False
        self._balance -= amount
        return True


wallet = Wallet(100)
wallet.deposit(20)
print(wallet.withdraw(50))  # True
print(wallet.balance)       # 70
~~~

**Desired invariant:**

\[
balance\ge 0.
\]

If only the methods are called according to contract with appropriate integers and internal attributes are not modified directly, this invariant is preserved:

- Initialization checks for a non-negative balance.
- Deposit only increases the balance by a positive number.
- Withdrawal rejects amounts exceeding the balance.

### 21.1. Encapsulation in Python Relies Heavily on Convention

The name `_balance` indicates an attribute **intended for internal use by convention**, not an absolute secret area where the runtime blocks all access. Callers could still intentionally modify `wallet._balance`.

If the system requires stronger guarantees, it may need module boundaries, dedicated checks, immutable designs, or access/type mechanisms provided by another language.

### 21.2. Class Invariants Do Not Automatically Guarantee Concurrency Safety

Two concurrent `withdraw` calls could both read the old balance and cause errors if the check/deduction steps are not executed atomically in the runtime environment. The example above **only illustrates sequential semantics**, not a transaction-safe real-world e-wallet.

For real money or balances stored in a DB, transactions, consistency, idempotency against duplicate requests, and operational error handling are also required.

## 22. Shared State and Concurrency

Suppose two threads simultaneously update a counter variable:

~~~text
counter = 0

Thread A: read counter -> 0
Thread B: read counter -> 0
Thread A: write counter = 1
Thread B: write counter = 1

final counter = 1, despite two increments.
~~~

This is an example of a **lost update**. Each thread performs an increment that looks reasonable in isolation, but when interleaved, the final state fails to satisfy the desired condition.

### 22.1. Read–Modify–Write Differs from an Atomic Operation

The expression `counter += 1` can be interpreted as multiple logical steps: read value, compute result, write new value. **Never assume** the entire thing is a single atomic step just because it is written on one line.

Solutions may include:

- Using a **lock/mutex** to protect the critical update region.
- Using **atomic operations** provided by the language/runtime/operating system.
- Using message passing instead of sharing mutable data.
- Placing updates inside a **database transaction** with appropriate constraints and isolation levels.

Apply the right mechanism for the specific platform. Do not rely on the GIL of a particular Python implementation as proof of atomicity for compound operations or all Python configurations.

### 22.2. Two Distinct Issues: Mutated Data and Observed Data

An algorithm may need a **consistent snapshot** of state, not just protection against overwrites. If a thread reads a balance and then reads transaction history at two different times, it may observe a pair of values that never coexisted under business rules.

That is why data systems use isolation levels and structured update protocols. The notion of "program state" expands to **shared state across tasks**, no longer just variables inside one function.

## 23. Ephemeral State, Persistent State, and Distributed State

Not all state changes have the same lifetime or reliability guarantees.

| State type | Where typically kept | Example | Key concerns |
| --- | --- | --- | --- |
| **Local in function** | Frame or runtime structure | `total` while summing | Scope, lifetime, initialization |
| **In an object** | Process memory | `wallet._balance` in example | Aliasing, mutation rights, invariants |
| **In cache** | RAM/cache | Latest query result | Expiration, consistency, invalidation |
| **In a file** | Persistent storage | Written configuration file | I/O errors, write permissions, data sync |
| **In a database** | Database management system | Student progress | Transactions, constraints, contention |
| **Across multiple services** | Multiple processes/machines | Distributed order state | Delayed messages, retries, out-of-sync data |

### 23.1. A Variable in RAM Is Not Automatically Persistent Data

~~~python
progress = {"lesson_id": 12, "completed": True}
~~~

The variable `progress` exists only within the process under runtime semantics. If the process terminates, this state is not automatically saved to a DB or file.

For student progress to survive across subsequent logins, a durable write operation and corresponding error handling are required. Evidence that "`completed=True` was assigned in RAM" **does not mean** "the data record was successfully committed."

### 23.2. State and Events Are Different

A system may store **current state**:

~~~text
lesson.completed = true
~~~

or store an **event**:

~~~text
StudentCompletedLesson(student_id, lesson_id, timestamp)
~~~

State is a snapshot of the current outcome; an event describes an occurrence used to derive or update state. If an event is processed multiple times due to retries, the system must be designed to avoid awarding duplicate points or certificates.

### 23.3. There Is No Single Shared "Global Variable" Across All Machines

A module variable in service A typically belongs only to process/instance A. Service B or another instance does not automatically share that memory region. To coordinate state, you need a DB, message queue, RPC, actual shared memory, or an appropriate synchronization mechanism.

This bridges program-level variables and state with **operating systems, networking, and distributed systems**.

## 24. Debugging State: Observing Exactly What You Need to Know

A program can produce wrong results because **values**, **name bindings**, **side effects**, or **execution order** differ from the author's assumptions.

A useful debugging strategy is:

1. Identify the **expected state** before and after the operation.
2. Place observation points at key boundaries (function entry, function exit, before/after loops, at errors).
3. Observe **values** and, when shared objects exist, also observe **identity/reference relationships**.
4. Compare actual state against the written **invariant or postcondition**.
5. Use the smallest possible input that reproduces the bug.

### 24.1. Printing Values Does Not Reveal All Alias Relationships

~~~python
a = [1, 2]
b = [1, 2]
c = a

print(a, b, c)  # [1, 2] [1, 2] [1, 2]
print(a == b)   # True
print(a is b)   # False
print(a is c)   # True
~~~

If you only print contents, you cannot tell whether `b` is a copy or an alias of `a`. When bugs involve data being mutated "from somewhere," identity questions are often more helpful.

In Python, `id()` returns an identifier for an object during its lifetime under Python semantics, but **an `id()` value must not be treated as a stable memory address across all runtimes**.

### 24.2. Snapshots for Before-and-After Comparison

~~~python
from copy import deepcopy

data = {"marks": [7, 8]}
before = deepcopy(data)

data["marks"].append(9)

print(before)  # {'marks': [7, 8]}
print(data)    # {'marks': [7, 8, 9]}
~~~

In this example, `deepcopy` creates a sufficiently independent copy for a simple dictionary/list structure. For special resources like sockets, transactions, or objects with custom copy behavior, do not use `deepcopy` blindly.

### 24.3. Debuggers and Execution Stepping

Debuggers typically support:

- **Breakpoint:** pause at a line or condition.
- **Step over / step into:** step across a statement or enter a function call.
- **Watch:** monitor the value of an expression/variable.
- **Call stack:** inspect the call chain and current frames.
- **Conditional breakpoint:** stop when a state property holds.

In particular, when multiple threads exist, pausing to observe can **alter scheduling** and make race-condition bugs disappear. For concurrency bugs, combine logging, controlled reproducible tests, and appropriate analysis tools.

### 24.4. Logging Must Respect Sensitive Data

State can contain auth tokens, personal grades, or payment information. Do not log entire objects just for debugging. Log only the minimal necessary fields, use controlled identifiers/metrics, and comply with data-protection rules.

## 25. Testing and Proving a State-Update Operation

Consider a function that increments a score counter upon completing a lesson.

~~~python
def add_completed_lesson(completed: int, delta: int = 1) -> int:
    if completed < 0 or delta <= 0:
        raise ValueError("completed >= 0 va delta > 0")
    return completed + delta
~~~

### 25.1. Preconditions and Postconditions

For valid integer inputs:

- **Precondition:** `completed≥0` and `delta>0`.
- **Postcondition:** `result=completed+delta` and `result>completed`.
- **No mutation:** the function does not mutate a passed-in state object; the caller's `completed` value is not modified through an integer object reference.

This can be expressed in Hoare logic:

\[
\{completed\ge0\ \land\ delta>0\}
\quad
result:=completed+delta
\quad
\{result=completed+delta\ \land\ result>completed\}.
\]

Here `:=` denotes assignment in the specification, avoiding confusion with mathematical equality.

### 25.2. Boundary-Value Tests

~~~python
def test_add_completed_lesson():
    assert add_completed_lesson(0) == 1
    assert add_completed_lesson(5, 2) == 7
    assert add_completed_lesson(100, 1) == 101

    for x, y in [(-1, 1), (0, 0), (3, -2)]:
        try:
            add_completed_lesson(x, y)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid input was accepted")
~~~

These tests check **selected cases**; they do not by themselves prove correctness for all integers. On the other hand, Python integer addition under the stated model is simple enough for formal reasoning about the result relationship.

### 25.3. What Does Static Analysis Add?

A type checker can warn if a caller passes a string instead of an integer according to annotations. A flow analyzer can check whether a function calls an update branch under invalid conditions.

However, **not every type checker automatically verifies value domains** like `completed≥0` or termination for all functions. For data coming from APIs or DBs, runtime validation still plays its own role.

### 25.4. When Persisting State Updates

If lesson completion is saved to a DB, returning the new number **is not enough** to prove the system wrote it successfully. Beyond preconditions/postconditions of addition, you must check transactions, idempotency, network errors, student permissions, and duplicate-update prevention rules.

This illustrates why we must distinguish **the state of a pure function** from **the business state of a system**.

## 26. Common Misconceptions and How to Fix Them

| Misconception | Accurate explanation |
| --- | --- |
| "A variable name is the value itself." | A name is a symbol/access path; a value or object is the data the name can point to. |
| "Assignment `x=x+1` is a mathematical equation." | In programming it is a state-update operation, not an equality assertion. |
| "Python passes/assigns numbers by value and lists by reference using two different mechanisms." | Python names bind to objects; integers are immutable whereas lists can be mutated. |
| "Writing `b=a` creates a copy of the data." | It usually only creates a binding/copies a reference; for a Python list, both names point to one object. |
| "`==` and `is` are the same." | `==` compares equality; `is` checks identity. |
| "Tuple immutability means nothing inside can change." | A tuple prevents rebinding its slots, but mutable child objects can still be mutated. |
| "If a function parameter changes, the caller's variable always changes." | Rebinding a local name differs from mutating shared data. |
| "Local variables always vanish completely when a function returns." | Closures or returned references can keep objects/state alive. |
| "A mutable default list in a Python parameter is recreated on every call." | Mutable defaults are normally evaluated once at function definition time. |
| "Every loop needs global variables." | State can live in local variables, recursive parameters, or immutable structures. |
| "A single line `counter+=1` is always atomic." | Depends on execution model and operation type; concurrency requires explicit guarantees. |
| "Assigning data into a dict means it is saved in the DB." | Updating RAM differs from committing persistent data. |
| "Naming `MAX` in uppercase in Python makes it a constant." | That is primarily a convention, not a runtime lock against rebinding. |
| "Having a type annotation means Python automatically rejects wrong types on assignment." | Annotations serve tooling and documentation; runtime validation is needed if required. |
| "One passing test proves the program is correct for all states." | Tests only observe tested inputs and states unless covering the entire valid finite domain. |
| "Naming something `secret` makes the data secure." | Security requires proper storage, access control, and data protection mechanisms, not just naming. |

## 27. Practice Exercises with Answers

### Exercise 1. Tracing Two Assignments

**Prompt:** What is the output of the following code?

~~~python
x = 3
y = x + 2
x = x * 2
print(x, y)
~~~

**Solution:** `y=5` is computed while `x=3`. Then `x=6`. Output: `6 5`. Updating `x` does not recompute the value already assigned to `y`.

### Exercise 2. Is Assignment an Equation?

**Prompt:** Why is `count = count + 1` valid in many languages even though `count=count+1` is nonsensical as an arithmetic equation?

**Solution:** In this statement, `=` means **assign the result of the right-hand expression** to the variable/name on the left, i.e., a state transition. It does not test whether two expressions are equal. In Python, equality comparison uses `==`.

### Exercise 3. Value vs. Name

**Prompt:** `price=120`. What is "price", and what is "120"?

**Solution:** `price` is a **name** used in code, while `120` is an **integer value** represented by a literal. In the Python model, the name `price` is bound to an object holding the value 120.

### Exercise 4. Aliasing

**Prompt:** What is the output of the following?

~~~python
a = [2, 4]
b = a
a[1] = 9
print(b)
~~~

**Solution:** `[2,9]`, because `a` and `b` point to **the same list** and `a[1]=9` mutates that object.

### Exercise 5. Rebinding Is Not Mutation

**Prompt:** Why does the following output differ from Exercise 4?

~~~python
a = [2, 4]
b = a
a = [2, 9]
print(b)
~~~

**Solution:** `b` remains `[2,4]`. The statement `a=[2,9]` creates another list and **rebinds the name `a`**; it does not mutate the list referenced by `b`.

### Exercise 6. Equality and Identity

**Prompt:** Given `a=[1]`, `b=[1]`, `c=a`. What are the results of `a==b`, `a is b`, `a is c`?

**Solution:** `True`, `False`, `True`, respectively. Two lists can have equal contents while being two distinct objects; `c` is bound to the same object as `a`.

### Exercise 7. Shallow Copy

**Prompt:** Given:

~~~python
a = [[1], [2]]
b = a.copy()
b[0].append(7)
print(a)
~~~

**Solution:** `[[1,7],[2]]`. `b` is a different outer list, but the inner list at index 0 is still shared. To avoid modifying the original inner list, copy the inner lists or use an appropriate method such as `deepcopy` for simple data.

### Exercise 8. Local Scope

**Prompt:** What happens?

~~~python
total = 10

def f():
    total = 3
    return total

print(f())
print(total)
~~~

**Solution:** Prints `3` then `10`. `total` inside `f` is a local variable, shadowing the module-level name without updating it.

### Exercise 9. UnboundLocalError

**Prompt:** Why does the following function fail?

~~~python
level = 2

def next_level():
    level = level + 1
    return level
~~~

**Solution:** Because there is an assignment to `level` in the function, Python treats it as a local name. The right-hand side tries to read the local variable before it has been assigned. It can be fixed by passing the value as a parameter:

~~~python
def next_level(level):
    return level + 1
~~~

This cleanly separates input and output without needing global state.

### Exercise 10. Parameters and Integers

**Prompt:** Output?

~~~python
def bump(x):
    x += 1

n = 5
bump(n)
print(n)
~~~

**Solution:** `5`. The update inside the function only changes **the binding of parameter `x`** to a new integer; integers are immutable and the caller's binding `n` is unchanged.

### Exercise 11. Parameters and Lists

**Prompt:** Output?

~~~python
def bump(items):
    items.append(1)

n = [5]
bump(n)
print(n)
~~~

**Solution:** `[5,1]`. `items` and `n` reference the same list, and `append` mutates that object itself.

### Exercise 12. Mutable Default

**Prompt:** What happens?

~~~python
def f(x, history=[]):
    history.append(x)
    return history

print(f(1))
print(f(2))
~~~

**Solution:** `[1]` and `[1,2]` respectively, because default calls share a single list created when the function was defined. If a fresh list is needed, use default `None` and create `[]` inside the function body.

### Exercise 13. Closure Late Binding

**Prompt:** Output?

~~~python
functions = []
for i in range(3):
    functions.append(lambda: i)

print([f() for f in functions])
~~~

**Solution:** `[2,2,2]` under the Python semantics in the example. Each lambda reads the name `i` when called after the loop finishes. A way to capture 0,1,2 is `lambda i=i: i` at the time each lambda is created.

### Exercise 14. Proving a Loop

**Prompt:** For `sum_1_to_n` in Section 19, state the invariant and the termination measure.

**Solution:** At the start of the loop, `0≤i≤n` and `total=i(i+1)/2`. The quantity `n-i` is a non-negative integer that decreases by 1 each iteration. When `i=n`, the postcondition `total=n(n+1)/2` follows.

### Exercise 15. Copying Data and Cost

**Prompt:** For a list of `n` references, what are the time and auxiliary space complexity of `b=a.copy()` in terms of `n`?

**Solution:** Typically **O(n)** time and **O(n)** space to copy the outer list's references; it does not deep-copy all child objects. Meanwhile, `b=a` is typically O(1) because it only copies a binding to the same object.

### Exercise 16. Object Invariants

**Prompt:** An e-wallet must have a non-negative balance. Why is allowing any caller to directly write `wallet.balance=-100` dangerous?

**Solution:** Updating without going through validated methods breaks the `balance≥0` invariant. Update paths must be controlled, contracts established, data validated, and real systems also require transactions, concurrency control, and authorization.

### Exercise 17. Concurrent Updates

**Prompt:** Two threads both increment `counter`, yet the result only increases by 1. Why?

**Solution:** The two read–modify–write operations can interleave; both read the old value and then write the same new value, causing a **lost update**. Synchronization or atomic operations for the appropriate platform are needed.

### Exercise 18. RAM vs. DB

**Prompt:** An endpoint sets `student["completed"]=True` in a dict and returns HTTP 200. Is that enough to prove the result was durably saved in the database?

**Solution:** No. It only shows that an in-memory dict was modified along one execution path. Durable persistence and checks for transaction/commit, error handling, and concurrency conditions are required.

### Exercise 19. Types and Validation

**Prompt:** Given `score: float = 7.5`, will `score="seven"` be rejected by the Python runtime solely because of the annotation?

**Solution:** No. A static type checker may warn, but annotations are not an automatic type-locking mechanism on assignment in Python. Data from APIs still needs runtime validation if type and domain properties are mandatory.

### Exercise 20. Distinguishing Correctness and Testability

**Prompt:** A function reads a global variable `tax_rate` and returns the tax amount. Why can passing `tax_rate` as a parameter be better?

**Solution:** The conditions affecting the result become explicit, reducing hidden state dependencies and making tests reproducible and input–output relationships easier to prove. However, if the whole system must use a configured tax rate, a proper mechanism to fetch configuration and manage changes at the business boundary is still needed.

## 28. Checklist Before Using or Updating a Variable

When reading code with many names and objects, check:

1. **Which scope does this name belong to?** Local, enclosing, module, or builtin?
2. **What is its current value?** At which step was it created or updated?
3. **Is it reading, rebinding, or mutating an object?** The three operations have different effects.
4. **Is the object mutable or immutable?** Do other aliases observe mutations?
5. **Is a copy needed?** Is a shallow copy enough, or must child data be independent?
6. **Can a function parameter mutate the caller's data?** Is the contract explicit?
7. **Does hidden state affect the result?** Global, closure, cache, clock, or I/O?
8. **Is the variable initialized on every execution path?**
9. **Where are type and value range guaranteed?** Type checker, runtime validation, or caller assumptions?
10. **Are measurement units and variable names clear?** Seconds vs. milliseconds, points vs. percentages.
11. **Must any invariant hold after the update?** Balance, index, sum, business status?
12. **Are evaluation order and side effects clear?** Does it rely on an obscure language detail?
13. **Does state need to outlive a function call or application run?** Heap/object vs. DB persistence.
14. **Can multiple threads/processes access it concurrently?** Are synchronization or snapshots needed?
15. **What happens on empty, missing, duplicate, or mistyped data?**
16. **How should it be observed?** Trace tables, debuggers, unit tests, invariants, controlled logs.
17. **How does this change affect resources?** Shallow copy, deep copy, in-place mutation, allocating new objects?
18. **Is the name chosen so others understand the intent?**

## 29. Core Glossary

| Term | Concise meaning |
| --- | --- |
| **Value** | Data used in computation, such as numbers, strings, or composite structures |
| **Literal** | Direct syntactic representation of a value or value structure in code |
| **Name / Identifier** | Symbol used to refer to an entity under language rules |
| **Variable** | Mechanism for holding/accessing data that can vary with state, depending on the language model |
| **Binding / Rebinding** | Associating or re-associating a name with an object/value |
| **Assignment** | Operation that updates a binding or storage location |
| **Object** | Data entity having value/type/identity according to the language's object model |
| **Identity** | Whether two references point to the exact same object |
| **Equality** | Whether two values/objects are considered equal semantically |
| **Mutation** | Changing the contents of a mutable object or state |
| **Aliasing** | Multiple names/paths referencing the same location or object |
| **Shallow copy** | Copying the outer layer, typically sharing child objects |
| **Deep copy** | Copying inner components according to type/library rules |
| **Scope** | Region of code in which a name can be resolved |
| **Lifetime** | Duration during which an object/storage region exists |
| **Closure** | Function with access to bindings from its enclosing lexical scope |
| **State** | Information sufficient to describe execution status in the chosen model |
| **Side effect** | Observable state change beyond the return value |
| **Pure function** | Function whose output depends on inputs and has no observable side effects in the model |
| **Invariant** | Predicate maintained at specified points in a program |
| **Atomicity** | Guarantee that an operation or group of operations is observed as an un-interleaved unit in the model |
| **Persistent state** | State that endures across runs via a storage mechanism with a durability contract |
| **Type checking** | Checking type relationships under the type system and scope of the tool/language |

## 30. Summary: Understanding Variables Means Understanding How Programs Evolve

**Values** are data. **Names** are how source code refers to data or entities. **Variables and assignments** represent change over time, though exact models vary across languages: sometimes writing to a memory cell, sometimes rebinding a name to an object.

**Program state** is not merely a few integer variables. It can also include shared mutable objects, closures, the call stack, in-memory data, database transactions, and messages in distributed systems. When two names point to one object, mutation can cause effects elsewhere; when two tasks update together, an operation valid in isolation can produce wrong results due to interleaving.

To write reliable software, **distinguish rebinding a name from mutating an object**, declare preconditions/postconditions clearly, manage scope and shared state, write pure functions when appropriate, validate inputs, and identify invariants for every critical operation.

From these small concepts, learners can approach **algorithms, data structures, correctness proofs, resource optimization, and system design** with a consistent mental model: each statement reads a state, performs a computation or side effect, and transitions the program to the next state according to rules that can be analyzed and verified.
