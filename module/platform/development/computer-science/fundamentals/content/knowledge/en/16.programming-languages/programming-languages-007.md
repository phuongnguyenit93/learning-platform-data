# Function Types, Function Values, and Capturing Environments with Closures

## 1. Functions Are More Than Named Blocks of Code

Consider this Python program:

~~~python
def square(x: int) -> int:
    return x * x

f = square

print(square(4))  # 16
print(f(4))       # 16
~~~

Here, `square` is not just "the name of a block of code". After `def` executes, the name `square` is bound to **a function object**. The statement `f = square` binds another name to that same function object; it **does not call the function**. Only when `f(4)` or `square(4)` appears is the function invoked with argument 4.

This seemingly simple observation leads to three foundational concepts in programming language theory:

1. **Function type:** describes what argument types a function accepts and what result type it returns; in richer type systems, it can also express side effects and other constraints.
2. **Function value:** a function treated as data—assigned to names, passed as arguments, stored in data structures, or returned from other functions.
3. **Closure:** a function value that carries along the **lexical environment** containing bindings its body needs to keep working even after the enclosing scope that created it has finished.

This topic belongs to the **Programming Languages** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. It connects data types, logic, information representation, name scope, program state, complexity, API design, and practical concerns like UI callbacks, event handling, middleware, transactions, and asynchronous programming.

### 1.1. Distinguish Four Easily Confused Operations

~~~python
def twice(x):
    return 2 * x

name = twice          # 1. Assign a function value
result = twice(3)     # 2. Call the function, receiving 6
functions = [twice]   # 3. Store the function value in a list
other = functions[0]  # 4. Retrieve the function value and bind another name

print(other(5))       # 10
print(result)         # 6
~~~

| Expression | Refers to | Observed result |
| --- | --- | --- |
| `twice` | Function value | Can be assigned/passed without executing body |
| `twice(3)` | Function call | Evaluates and returns 6 |
| `[twice]` | List containing function | Does not invoke `twice` |
| `functions[0](5)` | Retrieve a function from list, then call | Returns 10 |

Parentheses in a call are a **crucial semantic detail**. Passing `callback()` to an API expecting **a callback to invoke later** runs the function prematurely.

### 1.2. Learning Outcomes

After this lesson, learners can:

- Read and write function types in forms like `A → B` or `(A,B) → C` and match them to code signatures.
- Recognize function values as passable/storable data distinct from call results.
- Explain **higher-order functions** and examples such as `map`, `filter`, `sorted(key=...)`, callbacks, and dependency injection.
- Identify **free variables, bound/local variables, lexical environments**, and closure creation.
- Trace closures reading and updating state across calls; distinguish `nonlocal`, mutation, and rebinding.
- Understand **capture**, **late binding**, object lifetimes, and differences across Python, JavaScript, and C.
- Design testable closures, avoid unintended shared state, and understand performance and concurrency limits.

## 2. Function Types: Describing Input–Output Contracts

In mathematics, a function `f` maps values from set `A` to set `B`:

\[
f:A\rightarrow B.
\]

In programming languages, similar notation expresses a **function type**:

\[
A\rightarrow B.
\]

It reads as "a function accepting an input of type `A` and producing a result of type `B`".

For example, a function incrementing an integer:

~~~python
def increment(x: int) -> int:
    return x + 1
~~~

is represented as:

\[
Int\rightarrow Int.
\]

If a function takes two `int` arguments and returns a `bool`:

~~~python
def is_greater(a: int, b: int) -> bool:
    return a > b
~~~

it can be written:

\[
(Int,Int)\rightarrow Bool.
\]

**Note:** function type notation is an academic model. Exact language signatures also depend on keyword parameters, default arguments, variadic args, generic types, methods, and exception mechanisms.

### 2.1. Domain, Codomain, and Image/Range

Three related concepts:

- **Domain:** set of allowed input values.
- **Codomain:** declared target set for outputs.
- **Image/Range:** set of values the function actually returns on valid inputs.

For instance, `absolute(x)=|x|` has integer inputs and integer outputs, yet actual return values are non-negative. A signature `Int → Int` **does not state** "result is always non-negative"; expressing that requires **specifications or richer type systems**.

### 2.2. Types Do Not Prove Business Logic

These two functions share the same Python signature:

~~~python
def area_a(width: int, height: int) -> int:
    return width * height

def area_b(width: int, height: int) -> int:
    return width + height
~~~

Both match `(Int,Int) → Int` in a simple type model. Yet only `area_a` computes rectangle area correctly.

**Types** restrict invalid operation combinations; **specifications and tests/proofs** verify business formulas.

### 2.3. Void-Returning Functions and Side Effects

A function may print to screen, write files, or mutate an object instead of returning interesting data:

~~~python
def show_message(message: str) -> None:
    print(message)
~~~

Signature:

~~~text
(str) -> None
~~~

states it takes a string and returns `None` in Python. Yet reading `str → None` alone does not tell you it **writes to stdout**. Some languages and type systems use **effect systems** to track or constrain side effects like I/O, state mutation, or exceptions.

Never conclude "a function has no side effects" just because its return type is not `None`, nor "a function is pure" just because its signature is `Int → Int`.

### 2.4. Total Functions, Partial Functions, and Exceptions

A total mathematical function on `A` produces a `B` for **every** element of `A`. A programming function can:

- Fail to terminate on some inputs.
- Raise an exception.
- Depend on external state.
- Be undefined for parts of its input domain.

~~~python
def reciprocal(x: float) -> float:
    return 1.0 / x
~~~

The signature suggests `Float → Float`, yet with `x=0.0` Python division raises `ZeroDivisionError`. A tighter contract adds precondition `x≠0` or uses a result type encoding errors, such as `Result[Float, Error]` in suitable languages/libraries.

This is the difference between a **type signature** and a **complete behavioral specification**.

## 3. Writing Function Types in Python, TypeScript, and C

### 3.1. Python: `Callable`

Python expresses function types via `typing.Callable` (or `collections.abc.Callable`):

~~~python
from collections.abc import Callable

UnaryIntFunction = Callable[[int], int]

def apply_twice(f: UnaryIntFunction, value: int) -> int:
    return f(f(value))

def add_one(x: int) -> int:
    return x + 1

print(apply_twice(add_one, 3))  # 5
~~~

`Callable[[int], int]` describes a callable taking **one `int` argument** and returning `int` in type annotations. Annotations **do not force Python runtime to check every call automatically**; static checkers like mypy/pyright or dedicated runtime validators enforce checks within their scopes.

A function can take multiple arguments as well:

~~~python
BinaryIntOp = Callable[[int, int], int]

def calculate(a: int, b: int, op: BinaryIntOp) -> int:
    return op(a, b)

print(calculate(7, 3, lambda x, y: x - y))  # 4
~~~

### 3.2. Callables Are Broader Than Plain Functions

In Python, a **callable object** can be a function, method, instantiable class, or an instance defining `__call__`:

~~~python
class Multiplier:
    def __init__(self, factor: int):
        self.factor = factor

    def __call__(self, x: int) -> int:
        return self.factor * x

triple = Multiplier(3)
print(triple(5))  # 15
print(callable(triple))  # True
~~~

Thus "callable value" (`callable`) is broader than "object created with `def`". Sometimes a `__call__` object is a clearer alternative to closures when explicit state and interfaces are needed.

### 3.3. TypeScript: Arrow Function Types

~~~typescript
type IntTransformer = (x: number) => number;

function twice(f: IntTransformer, x: number): number {
  return f(f(x));
}

const plusOne: IntTransformer = (x) => x + 1;
console.log(twice(plusOne, 3)); // 5
~~~

Syntax `(x: number) => number` denotes a function accepting one `number` and returning `number`. Unlike Python, TypeScript checks types before emitting JavaScript; **TypeScript types do not exist as automatic runtime input checks**.

### 3.4. C: Function Pointers Do Not Carry Lexical Environments Automatically

~~~c
#include <stdio.h>

int square(int x) {
    return x * x;
}

int apply(int (*fn)(int), int value) {
    return fn(value);
}

int main(void) {
    printf("%d\n", apply(square, 5)); /* 25 */
    return 0;
}
~~~

`int (*fn)(int)` declares a **pointer to a function** taking `int` and returning `int`. It lets functions be passed as arguments, yet **plain C function pointers do not automatically bundle an environment of captured variables** like lexical closures in Python or JavaScript.

When a stateful callback is needed in C, APIs typically pass a **function pointer alongside a context pointer**; we examine this pattern later.

## 4. Function Values and First-Class Functions

A language has **first-class functions** when functions can be used like ordinary values in key contexts: assigned, passed to functions, returned, and stored in data structures.

### 4.1. Binding a Function to Another Name

~~~python
def greet(name: str) -> str:
    return f"Hello, {name}"

say_hello = greet
print(say_hello("Lan"))  # Hello, Lan
~~~

`say_hello = greet` creates **another name binding**, not a copy of the code or an independent state space. Multiple names can refer to the same function object.

### 4.2. Functions Inside Data Structures

~~~python
def add(x: int, y: int) -> int:
    return x + y

def multiply(x: int, y: int) -> int:
    return x * y

operations = {
    "add": add,
    "multiply": multiply,
}

print(operations["add"](4, 5))       # 9
print(operations["multiply"](4, 5))  # 20
~~~

This is a **dispatch table**. It separates selecting a behavior by name from executing it. In apps with many operations, it replaces long `if/elif` chains cleanly.

However, when operation names come from untrusted data, allow only keys in an explicit allowlist and check permissions/context; never pass user strings to `eval`.

### 4.3. Passing a Function Value vs. Passing a Call Result

~~~python
def on_complete():
    print("Completed")

def register(callback):
    print("Registering")
    callback()

register(on_complete)
~~~

Output:

~~~text
Registering
Completed
~~~

If you instead write `register(on_complete())`:

1. Python immediately invokes `on_complete()` and prints `Completed`.
2. Because `on_complete` has no explicit `return`, its return value is `None`.
3. `register` receives `callback=None`, prints `Registering`, then tries calling `None()`, raising `TypeError`.

The difference between **`on_complete`** and **`on_complete()`** is essential when building callbacks, events, or async APIs.

## 5. Higher-Order Functions: Taking or Returning Functions

A **higher-order function** does at least one of the following:

1. Accepts a function as an argument.
2. Returns a function as its result.

Example:

~~~python
from collections.abc import Callable

def transform(values: list[int], f: Callable[[int], int]) -> list[int]:
    return [f(x) for x in values]

def double(x: int) -> int:
    return x * 2

print(transform([1, 2, 3], double))  # [2, 4, 6]
~~~

`transform` does not need to know whether callers want doubling, squaring, or something else. It relies solely on **the contract that `f` takes `int` and returns `int`**.

### 5.1. `map`: Transforming Each Element

~~~python
nums = [1, 2, 3]
result = list(map(lambda x: x * x, nums))
print(result)  # [1, 4, 9]
~~~

`lambda x: x*x` is a **function-creating expression**. `map` takes a function and iterable, and `list(...)` consumes `map`'s iterator. In Python 3, `map` returns a **lazy** iterator; calling `map` does not immediately evaluate all results.

### 5.2. `filter`: Selecting Elements Matching a Predicate

~~~python
nums = [1, 2, 3, 4, 5]
evens = list(filter(lambda x: x % 2 == 0, nums))
print(evens)  # [2, 4]
~~~

The function passed to `filter` acts as a **predicate** deciding which elements to keep. Evaluating each item incurs the callback's cost, so overall runtime cannot be guessed from the name `filter` if the predicate is expensive.

### 5.3. `sorted(key=...)`: Supplying Behavior Instead of Rewriting Sorting

~~~python
students = [
    {"name": "Mai", "score": 7},
    {"name": "An", "score": 9},
    {"name": "Binh", "score": 8},
]

ordered = sorted(students, key=lambda row: row["score"], reverse=True)
print([row["name"] for row in ordered])  # ['An', 'Binh', 'Mai']
~~~

`sorted` executes the sorting algorithm. `key` tells it which key to extract from each record. We **customize one behavioral detail** without rewriting the sorting algorithm.

Here, `ordered` is a new outer list, yet the dictionary elements still **share references** with `students`. Mutating a dict afterward affects both views.

### 5.4. Cost of Higher-Order Functions

Each loop iteration incurs function call/dispatch overhead. Traversing `n` items where `f` costs `T_f` per item:

\[
T_{\text{transform}}=O\bigl(n\cdot (1+T_f)\bigr)
\]

under a model where every application of `f` has uniform bound `T_f`.

If `f` is constant time, total cost is `O(n)`; if `f` scans an `n`-element list each call, total cost becomes `O(n²)`. **Passing functions as values** never makes the body's work disappear.

## 6. `lambda` and `def`: Two Ways to Create Functions in Python

~~~python
def add_three(x):
    return x + 3

add_three_lambda = lambda x: x + 3

print(add_three(7))         # 10
print(add_three_lambda(7))  # 10
~~~

Both `def` and `lambda` create function objects, yet differ in syntax and expressiveness:

- `def` defines a multi-statement function body.
- `lambda` in Python holds only **a single expression**, without normal `return`, `for`, or `try` statements.
- `lambda` does not mean "cannot be named": the example above binds the `lambda` function object to `add_three_lambda`.
- Functions created with `def` can equally be treated as values, passed, or returned.

**Choose for clarity:** if a short expression improves readability, `lambda` fits; if logic is long, validates inputs, or needs docstrings/dedicated tests, `def` is far more maintainable.

## 7. Lexical Scope: Names Are Resolved from Where the Function Is Defined

**Lexical scope (static scope)** resolves names based on **where the function is written/defined in source structure**, not merely where it is called.

Consider:

~~~python
rate = 2

def make_price():
    rate = 5

    def calculate(x):
        return x * rate

    return calculate

pricing = make_price()
print(pricing(10))  # 50
~~~

`calculate` reads `rate` from its **enclosing function scope `make_price`**, where it was defined. After `make_price` returns, `pricing` still works and returns 50.

Changing the module-level `rate` does not change the `rate` binding captured inside the created closure.

### 7.1. Lexical Scope vs. Dynamic Scope

A language with **dynamic scope** resolves names along the runtime call stack. Python uses lexical scope for normal variables; never assume a function reads same-named local variables from **its caller**.

~~~python
x = 10

def show():
    return x

def caller():
    x = 99
    return show()

print(caller())  # 10
~~~

Because `show` is defined at module level, `x` in `show` resolves in the module namespace, **not** `caller`'s local `x=99`. This clearly demonstrates lexical scope.

### 7.2. LEGB in Python

A handy mnemonic for Python name lookup in common cases:

1. **L – Local:** current function scope.
2. **E – Enclosing:** lexically enclosing function scopes.
3. **G – Global:** module namespace.
4. **B – Builtins:** built-in names like `len`, `range`.

~~~python
label = "module"

def outer():
    label = "outer"

    def inner():
        label = "inner"
        return label

    return inner()

print(outer())  # inner
print(label)    # module
~~~

An inner scope binding **shadows** an outer binding with the same name. Shadowing differs from mutating the object an outer name refers to.

## 8. Free Variables and Bound Variables

To explain closures precisely, separate names declared inside a function body from names drawn from outside.

~~~python
def make_adder(offset):
    def add(x):
        return x + offset
    return add
~~~

Inside `add`:

- `x` is a **parameter**, bound on each call to `add`.
- `offset` is not defined inside `add`, but comes from the enclosing `make_adder` scope. It is a **free variable** of `add` from the perspective of `add`'s body.
- Global or builtin names may also appear inside a function, though **how environments and bindings are stored** depends on the language/runtime.

Conceptually, a **closure** is a pair:

\[
\text{Closure}=(\text{code},\ \text{environment}),
\]

where `code` is the function body and execution info, and `environment` supplies the lexical bindings the function needs at runtime.

Calling `make_adder(5)` creates a function value `add` able to access `offset=5` even after the outer call finishes.

~~~python
plus_five = make_adder(5)
plus_ten = make_adder(10)

print(plus_five(3))  # 8
print(plus_ten(3))   # 13
~~~

Each call to `make_adder` creates **its own environment binding** for `offset`.

### 8.1. Why Must the Environment Travel with the Function?

Returning only **`add`'s code** without knowing where `offset` lives would make `x + offset` impossible to evaluate. The closure retains enough lexical context so later calls locate `offset`.

Diagram:

~~~text
make_adder(5)
    |
    | creates add(x): return x + offset
    v
closure C1 -----------------------------+
  code: add(x)                          |
  env:  offset -----> 5                 |
                                        |
plus_five ------------------------------+

make_adder(10)
    |
    v
closure C2
  code: add(x)
  env:  offset -----> 10

plus_ten ----------> C2
~~~

This illustrates **semantics**, not a claim that a given runtime physically lays out closures with exact two fields. Compilers may optimize using cells, copies, or flat records while preserving observable behavior.

### 8.2. Not Every Local Variable Needs to Remain in the Captured Environment

~~~python
def factory(scale):
    scratch = [1, 2, 3]

    def multiply(x):
        return x * scale

    return multiply
~~~

`multiply` uses `scale` but not `scratch`. An implementation need not keep `scratch` alive merely because it was local to `factory`. Distinguish **the active call frame** from **bindings actually retained by closures**.

### 8.3. Inner Functions Not Returned Can Still Form Closures

~~~python
def outer(value):
    def inner():
        return value * 2
    return inner()  # called immediately, inner itself is not returned

print(outer(4))  # 8
~~~

`inner` still reads from the outer environment. The difference is that `inner` runs before `outer` finishes, so **escaping its creating scope** does not arise here.

## 9. Closures Outlive the Call That Created Them

A hallmark of closures is that the **lifetime of captured bindings** can exceed the execution duration of the enclosing function call.

~~~python
def make_greeting(prefix: str):
    message_count = 0

    def greet(name: str) -> str:
        return f"{prefix}, {name}!"

    return greet

hello = make_greeting("Hello")
good_morning = make_greeting("Good morning")

print(hello("An"))         # Hello, An!
print(good_morning("Mai")) # Good morning, Mai!
~~~

When `make_greeting("Hello")` returns, local variable `prefix` is no longer on an active `make_greeting` stack frame. Yet closure `hello` still **retains access to that call's `prefix` binding**.

Here `message_count` is unused by `greet`, so implementations need not keep it alive. Runtimes optimize this differently.

### 9.1. Scope Is Not Lifetime

- **Scope:** the source region where a name can be referenced under lexical rules.
- **Lifetime:** the duration a storage slot or object remains alive.
- **Reachability:** whether reference paths exist from runtime roots to that object.

`prefix` lies in `make_greeting`'s lexical scope, yet the returned closure still uses that binding. Therefore, it is false to say "once an outer function returns, all of its local data is immediately destroyed".

### 9.2. Closures from Separate Calls Have Separate Environments

~~~python
def factory(value: int):
    def read():
        return value
    return read

a = factory(5)
b = factory(8)

print(a())  # 5
print(b())  # 8
~~~

Two calls to `factory` create **two distinct `value` bindings**. `a` does not affect `b`'s `value`. This distinction becomes crucial when closures encapsulate **mutable state**.

## 10. Stateful Closures: `nonlocal` and Rebinding

Closures need not be pure or immutable. They can **read and update** a binding in their lexical environment.

~~~python
def make_counter(start: int = 0):
    count = start

    def next_value() -> int:
        nonlocal count
        count += 1
        return count

    return next_value


counter_a = make_counter()
counter_b = make_counter(10)

print(counter_a())  # 1
print(counter_a())  # 2
print(counter_b())  # 11
print(counter_a())  # 3
~~~

**State trace:**

| Event | A's `count` | B's `count` | Returned |
| --- | ---: | ---: | ---: |
| Create `counter_a` | 0 | Not yet | Function A |
| Create `counter_b` | 0 | 10 | Function B |
| `counter_a()` | 1 | 10 | 1 |
| `counter_a()` | 2 | 10 | 2 |
| `counter_b()` | 2 | 11 | 11 |
| `counter_a()` | 3 | 11 | 3 |

Each call to `make_counter` creates a fresh environment. Each call to `next_value` reuses **the environment bound to that closure**.

### 10.1. Why Is `nonlocal` Needed in Python?

If you write:

~~~python
def broken_counter():
    count = 0

    def next_value():
        count += 1  # UnboundLocalError
        return count

    return next_value
~~~

Because `next_value`'s body contains an assignment to `count`, Python treats `count` as local to `next_value` unless `nonlocal` or `global` is declared. `+=` needs to read before assigning, yet the new local variable has no value yet, causing `UnboundLocalError`.

`nonlocal count` tells Python to **rebind the variable from the enclosing function scope** rather than creating a new local variable.

### 10.2. `nonlocal` Differs from `global`

~~~python
level = 100

def outer():
    level = 5

    def inner():
        nonlocal level
        level += 1
        return level

    return inner

f = outer()
print(f())    # 6
print(level)  # 100
~~~

`nonlocal` targets `level` in the enclosing function scope, **not** the module-level name. Using `global` here would target the module global and alter behavior.

### 10.3. Multiple Closures Sharing the Same Enclosing State

~~~python
def make_balance(initial: int = 0):
    if initial < 0:
        raise ValueError("Balance must be non-negative")

    balance = initial

    def read() -> int:
        return balance

    def deposit(amount: int) -> int:
        nonlocal balance
        if amount <= 0:
            raise ValueError("Deposit must be positive")
        balance += amount
        return balance

    return read, deposit


read_balance, deposit = make_balance(100)
print(read_balance())  # 100
print(deposit(25))     # 125
print(read_balance())  # 125
~~~

Both `read` and `deposit` were created in **the same invocation** of `make_balance`, so they share access to that invocation's `balance` binding.

This example illustrates in-memory state in a sequential program. It is **not** a complete e-wallet implementation: it lacks withdrawals, concurrency control, DB persistence, retries, transactions, and access control.

### 10.4. Function Types Do Not Reveal Hidden State

Formally, `read` might be typed as:

\[
()\rightarrow Int,
\]

yet its output depends on **state held inside the closure**, not just its (empty) argument list. Hence a `() → Int` signature alone never tells you whether a function is pure.

## 11. Rebinding vs. Mutation: Does a Closure Hold a Binding or an Object?

Compare two cases.

**Case 1 — rebinding the outer name with `nonlocal`:**

~~~python
def make_holder():
    item = [1]

    def read():
        return item

    def replace():
        nonlocal item
        item = [9]  # rebinds item in the enclosing environment

    return read, replace


read, replace = make_holder()
old_list = read()
replace()
print(old_list)  # [1]
print(read())    # [9]
~~~

After `replace()`, `item` points to the new list `[9]`. `old_list` still points to the old list `[1]`.

**Case 2 — mutating the shared object:**

~~~python
def make_holder():
    item = [1]

    def read():
        return item

    def update():
        item.append(9)  # does not rebind item

    return read, update


read, update = make_holder()
old_list = read()
update()
print(old_list)  # [1, 9]
print(read())    # [1, 9]
~~~

Here `update` mutates the **existing list itself**; both `old_list` and `read` observe the updated contents.

### 11.1. `nonlocal` Is Not Needed to Mutate an Object

~~~python
def make_bucket():
    values = []

    def add(x):
        values.append(x)  # mutates object; does not rebind values

    def get():
        return values

    return add, get


add, get = make_bucket()
add(3)
add(5)
print(get())  # [3, 5]
~~~

Because there is no `values = ...` assignment inside the inner functions, **`nonlocal values` is unnecessary** just to call `values.append(...)`.

### 11.2. Returning Internal Mutable Objects Exposes State Mutation

~~~python
add, get = make_bucket()
external = get()
external.append(99)
print(get())  # [99]
~~~

`get` returns the **internal list itself**, allowing callers to bypass `add` and mutate state. For a read-only contract, return a **copy**, an immutable container, or a read-only view:

~~~python
def make_safe_bucket():
    values = []

    def add(x):
        values.append(x)

    def snapshot():
        return tuple(values)  # shallow snapshot; callers cannot append

    return add, snapshot
~~~

`tuple(values)` creates a new tuple holding references to elements, so if elements are mutable objects, nested contents remain shared. Protecting state requires considering **nested structures** as well.

## 12. The Late-Binding Trap in Loops

In Python, closures look up **variable bindings at call time**, rather than snapshotting the variable's value at closure-creation time as beginners often expect.

~~~python
functions = []

for i in range(3):
    functions.append(lambda: i)

print([f() for f in functions])  # [2, 2, 2]
~~~

### 12.1. Exact Trace

| Step | `i` in loop's enclosing scope | Action |
| --- | ---: | --- |
| Iter 1 | 0 | Create first function reading name `i` |
| Iter 2 | 1 | Create second function also reading name `i` |
| Iter 3 | 2 | Create third function also reading name `i` |
| Loop ends | 2 | `i` is not reassigned again |
| Call all three | 2 | Each reads current `i`, all returning 2 |

At module level, `i` is a module variable read at call time; inside a function, `i` is a **free variable in one shared cell** referenced by all lambdas created in the loop. Both yield the same output here.

### 12.2. Fix 1: Default Argument Capturing Current Value

~~~python
functions = []

for i in range(3):
    functions.append(lambda i=i: i)

print([f() for f in functions])  # [0, 1, 2]
~~~

The default expression `i=i` is evaluated **when each lambda is created**. Each function gets its own default parameter value instead of reading the changing `i` at call time.

Understand clearly: this relies on **default argument evaluation**, not a claim that "Python closures capture by value".

### 12.3. Fix 2: Creating a New Environment via a Factory Function

~~~python
def make_reader(value: int):
    return lambda: value

functions = [make_reader(i) for i in range(3)]
print([f() for f in functions])  # [0, 1, 2]
~~~

Each call to `make_reader` creates a **separate `value` binding**, keeping closures independent.

The factory pattern expresses capture intent clearly and scales well when multiple bindings or validations are needed.

### 12.4. When a Variable Is Updated After Closure Creation

~~~python
def outer():
    value = 10

    def read():
        return value

    value = 20
    return read

f = outer()
print(f())  # 20
~~~

`read` reads the enclosing `value` binding **after it was reassigned**. To capture `10`, pass it into a factory creating its own binding or bind it via an appropriate default.

## 13. Comparing Closures in JavaScript: `var` vs. `let`

JavaScript also has lexical scope and closures, with an important rule for loop bindings.

### 13.1. `var` Uses One Binding in a Standard `for` Loop

~~~javascript
const functions = [];

for (var i = 0; i < 3; i++) {
  functions.push(() => i);
}

console.log(functions.map((f) => f())); // [3, 3, 3]
~~~

With `var` here, all functions share the same `i` binding; after the loop, `i=3` (unlike Python's `i=2`, due to loop increment semantics). Because the functions are called **after the loop ends**, all return 3.

### 13.2. `let` Creates a Fresh Binding per Iteration in a `for` Loop

~~~javascript
const functions = [];

for (let i = 0; i < 3; i++) {
  functions.push(() => i);
}

console.log(functions.map((f) => f())); // [0, 1, 2]
~~~

With `let` in a `for` header, JavaScript creates **per-iteration bindings** per its specification, so each closure retains 0, 1, and 2 respectively.

### 13.3. Capture Is Not Just Syntax

Never assume "closures always capture values at definition time" or "closures always capture by reference" across all languages. Rules vary:

- Python uses lexical name bindings, with `nonlocal` for rebinding outer locals.
- JavaScript has distinct scope/binding rules for `var`, `let`, and `const`.
- C++ lambdas have explicit capture syntax by **value** or **reference**.
- Rust differentiates closure traits/behavior by usage and data ownership.

Read the **capture contract** of the language and data types instead of generalizing from one Python snippet.

## 14. Partial Application: Fixing Some Arguments

**Partial application** creates a new function by **fixing some arguments** of a multi-argument function.

~~~python
def calculate_price(base: int, tax_rate: float) -> float:
    return base * (1 + tax_rate)

from functools import partial

price_with_vat = partial(calculate_price, tax_rate=0.1)

print(price_with_vat(100))  # 110.00000000000001 or binary float representation
~~~

Mathematically the answer is 110, though **binary float representation can introduce rounding artifacts**; for exact decimal currency, use minor-unit integers or `Decimal` with an explicit rounding policy.

The point here is **eliminating repetition of `tax_rate`** across subsequent calls.

An integer-only example:

~~~python
from functools import partial

def linear(a: int, b: int, x: int) -> int:
    return a * x + b

double_plus_one = partial(linear, 2, 1)
print(double_plus_one(5))  # 11
~~~

`partial(linear, 2, 1)` returns a **callable object** expecting the remaining argument `x`.

### 14.1. Partial Application via Closure

~~~python
def make_linear(a: int, b: int):
    def transform(x: int) -> int:
        return a * x + b
    return transform

f = make_linear(2, 1)
print(f(5))  # 11
~~~

`transform` captures `a` and `b` from the enclosing scope, acting directly as a single-argument transformation.

### 14.2. Partial Application Is Not Identical to Currying

**Currying** converts a multi-argument function into a chain of single-argument functions:

\[
(A,B)\rightarrow C
\]

becomes:

\[
A\rightarrow(B\rightarrow C).
\]

Example:

~~~python
def curried_add(a: int):
    def add_b(b: int):
        return a + b
    return add_b

print(curried_add(2)(3))  # 5
~~~

- `curried_add(2)` returns a function expecting `b`.
- `curried_add(2)(3)` calls it with `b=3`.

**Partial application** fixes a subset of arguments; **currying** transforms call structure into nested single-argument functions. They are closely related yet not synonymous in all contexts.

## 15. Function Composition: Building Behavior from Small Parts

Mathematically, composition `g∘f` means applying `f` first, then passing its result to `g`:

\[
(g\circ f)(x)=g(f(x)).
\]

We can write this using a higher-order function:

~~~python
from collections.abc import Callable
from typing import TypeVar

A = TypeVar("A")
B = TypeVar("B")
C = TypeVar("C")

def compose(
    g: Callable[[B], C],
    f: Callable[[A], B],
) -> Callable[[A], C]:
    def combined(x: A) -> C:
        return g(f(x))
    return combined


def add_one(x: int) -> int:
    return x + 1

def double(x: int) -> int:
    return x * 2

first_add_then_double = compose(double, add_one)
first_double_then_add = compose(add_one, double)

print(first_add_then_double(3))  # 8
print(first_double_then_add(3))  # 7
~~~

### 15.1. Types of Composition

If:

\[
f:A\rightarrow B,\qquad g:B\rightarrow C,
\]

then:

\[
g\circ f:A\rightarrow C.
\]

`f`'s output type must align with `g`'s input type. You cannot arbitrarily compose a function returning a file object with one expecting an integer without a valid adapter.

### 15.2. Order Matters Greatly

In our example:

- `double(add_one(3))=double(4)=8`.
- `add_one(double(3))=add_one(6)=7`.

Thus `g∘f` means "`f` first, `g` second". That order is easy to flip when reading nested calls.

### 15.3. Side Effects and Exceptions

If `f` logs, mutates globals, or raises exceptions, composition still organizes calls yet **no longer obeys pure algebraic laws unconditionally**. Reordering two stateful functions can alter logs or state.

Equivalence transformations in compilers or refactoring must preserve **observable behavior**, not merely output types.

## 16. Decorators: Functions Returning Functions to Wrap Behavior

Python supports **decorators**, typically a function taking another function and returning a replacement or wrapper callable.

~~~python
from functools import wraps

def trace_call(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        print("start", fn.__name__)
        result = fn(*args, **kwargs)
        print("end", fn.__name__)
        return result
    return wrapper


@trace_call
def multiply(a, b):
    return a * b

print(multiply(3, 4))
~~~

Output:

~~~text
start multiply
end multiply
12
~~~

### 16.1. `@decorator` Rebinds the Function Value

Conceptually:

~~~python
@trace_call
def multiply(a, b):
    return a * b
~~~

is equivalent to defining the function and running:

~~~python
def multiply(a, b):
    return a * b

multiply = trace_call(multiply)
~~~

`trace_call` returns closure `wrapper`, capturing `fn` pointing to the original function. Calling `multiply(3,4)` afterward invokes **wrapper**, not the bare original function.

### 16.2. Why Use `wraps`?

`functools.wraps` copies metadata such as `__name__` and `__doc__`, and sets `__wrapped__` so introspection tools can locate the original function. It **does not automatically ensure** `wrapper` preserves all type constraints, runtime signatures, or purity.

### 16.3. A Naive Decorator Can Alter Error Behavior

If `fn(*args,**kwargs)` raises an exception, `print("end",...)` in the example **never runs**, because control leaves `wrapper` before reaching that line.

If end logging must always execute, use:

~~~python
def trace_call(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        print("start", fn.__name__)
        try:
            return fn(*args, **kwargs)
        finally:
            print("end", fn.__name__)
    return wrapper
~~~

When an exception occurs, `finally` executes under Python semantics, though the program does not resume normally—the exception propagates unless caught.

## 17. Callbacks: Separating When Behavior Is Provided from When It Runs

A **callback** is a function/callable passed to another component to be invoked at an appropriate time.

A synchronous example:

~~~python
def process_score(score: int, on_result):
    accepted = score >= 7
    on_result(accepted)

def show_result(accepted: bool):
    print("Passed" if accepted else "Not passed")

process_score(8, show_result)  # Passed
~~~

`process_score` decides **when** the callback runs, whereas `show_result` decides **what happens when invoked**.

### 17.1. Callbacks Are Not Automatically Asynchronous

A callback might be invoked:

- **Immediately** inside the current call (synchronous).
- **Later** when an event fires (event-driven).
- On a **subsequent event-loop turn**.
- On **another thread or process** if specified by the API contract.

Never infer threads or Promises merely from the word `callback`. Timing depends on the API and execution model.

### 17.2. Closures Carry Context for Callbacks

~~~python
def make_score_handler(student_id: str):
    def on_result(accepted: bool):
        status = "PASS" if accepted else "RETRY"
        print(student_id, status)
    return on_result

handler_a = make_score_handler("S-101")
handler_b = make_score_handler("S-205")

handler_a(True)   # S-101 PASS
handler_b(False)  # S-205 RETRY
~~~

`handler_a` and `handler_b` share the same logic while carrying distinct `student_id` bindings. Callers do not have to pass `student_id` back on every invocation because the closure retains its environment.

### 17.3. Callback Lifetimes and Retained Resources

If an event manager holds references to callbacks long-term, closures keep all captured objects alive. That is intended when state is needed, yet can prevent large objects from being **reclaimed** until the callback is unregistered or dereferenced.

In GUIs, long-lived services, or event systems, provide **unregister/cleanup** mechanisms. Avoid capturing a massive application object in a closure just to read one small ID.

## 18. Dependency Injection: Passing Behavior into a Component

In software design, **dependency injection** provides a component's dependencies from outside instead of hard-coding data sources or I/O internally.

A lightweight way is passing **function values**.

~~~python
from collections.abc import Callable

def make_eligibility_checker(
    get_scores: Callable[[str], list[int]],
    passing_score: int,
) -> Callable[[str], bool]:
    def is_eligible(student_id: str) -> bool:
        scores = get_scores(student_id)
        return bool(scores) and max(scores) >= passing_score

    return is_eligible


data = {
    "S-001": [5, 8],
    "S-002": [2, 4],
}

def fetch_scores(student_id: str) -> list[int]:
    return data.get(student_id, [])

eligible = make_eligibility_checker(fetch_scores, passing_score=7)

print(eligible("S-001"))  # True
print(eligible("S-002"))  # False
print(eligible("S-XXX"))  # False
~~~

Here:

- `make_eligibility_checker` accepts **data-fetching behavior** via `get_scores`.
- Closure `is_eligible` captures `get_scores` and `passing_score`.
- Calls to `is_eligible(student_id)` fetch scores at **call time**, applying the threshold captured at closure creation.
- `is_eligible` does not care whether scores come from a dictionary, file, API, or database.

**Business note:** this uses a **toy rule** ("max score ≥ threshold"). A real certification engine might require passing the final exam, completing mandatory lessons, attempt limits, and more; do not treat this demo as complete.

### 18.1. Swapping Dependencies Without Touching Core Logic

We can swap `fetch_scores` for a test double:

~~~python
def mock_scores(student_id: str) -> list[int]:
    return [9] if student_id == "TEST" else []

test_checker = make_eligibility_checker(mock_scores, 7)

assert test_checker("TEST") is True
assert test_checker("OTHER") is False
~~~

This showcases **functions as values**: core logic needs no real database during unit tests. Injecting a controlled dependency makes tests **fast, reproducible, and isolated**.

### 18.2. Which Version of Configuration Does a Closure Retain?

~~~python
passing_score = 7
checker = make_eligibility_checker(fetch_scores, passing_score)
passing_score = 10
~~~

Parameter `passing_score` inside `make_eligibility_checker` binds to **integer object 7**, unaffected by rebinding the outer `passing_score` name to 10 afterward. `checker` continues using threshold 7.

By contrast, `get_scores` reads dictionary `data` at call time. If `data` is mutated, `checker` sees the updated scores. Thus a closure can combine a **fixed threshold** with a **dynamic data source**.

### 18.3. Passing Functions Does Not Create Security Boundaries

An injected `get_scores` might touch sensitive data if implemented that way. A closure does not authenticate callers, validate ownership of `student_id`, or replace authorization layers.

In APIs, enforce **access control and data validation** at trusted boundaries rather than treating "hiding a function inside a closure" as security.

## 19. Pure Functions vs. Stateful Closures

In functional programming, a **pure function** is normally understood as:

1. Given identical inputs in a deterministic model, it always returns the same result.
2. It produces no observable side effects outside its return value.

Example:

~~~python
def square(x: int) -> int:
    return x * x
~~~

However, **not every closure is pure**.

### 19.1. Pure Closures Over Immutable Captured State

~~~python
def make_multiplier(factor: int):
    def multiply(x: int) -> int:
        return factor * x
    return multiply

triple = make_multiplier(3)
print(triple(4))  # 12
print(triple(4))  # 12
~~~

For integers and with `factor` never modified after creation, `triple` behaves like a pure `int → int` function: identical arguments produce identical outputs with no side effects.

### 19.2. Closures with Mutable State

~~~python
def make_counter():
    count = 0

    def next_count():
        nonlocal count
        count += 1
        return count

    return next_count

f = make_counter()

print(f())  # 1
print(f())  # 2
~~~

`f()` receives the **exact same empty argument list** yet returns different outputs because its captured environment changes. The type `() → int` hides this state dependence.

### 19.3. Impact on Testing

Tests for stateful closures must decide:

- Create a **fresh** closure per test for isolation?
- Or test a **sequence of transitions** on one closure?
- Test resets, errors, retries, or invalid inputs?
- Check for external state (globals, DB, clocks, RNG) causing flakiness?

~~~python
def test_counter_isolation():
    a = make_counter()
    b = make_counter()

    assert a() == 1
    assert a() == 2
    assert b() == 1
~~~

This tests specific cases, without proving every behavior if code or inputs grow more complex.

### 19.4. Memoization: Using Closure State to Optimize

**Memoization** caches computed results to avoid recomputing identical inputs:

~~~python
def memoize(fn):
    cache = {}

    def wrapped(x):
        if x not in cache:
            cache[x] = fn(x)
        return cache[x]

    return wrapped


calls = {"count": 0}

def expensive(x: int) -> int:
    calls["count"] += 1
    return x * x

cached_square = memoize(expensive)

print(cached_square(5))  # 25
print(cached_square(5))  # 25
print(calls["count"])   # 1
~~~

`wrapped` captures **`fn` and `cache`**. Calling with `x=5` runs `expensive` only once. Yet important hidden assumptions apply:

- Inputs must be **hashable** dictionary keys.
- `fn`'s result must stay valid to **reuse** for `x`; if `fn` depends on wall-clock time or live DB rows, cached values go stale.
- The cache can grow unboundedly in memory with distinct keys.
- Concurrency issues arise if multiple threads read/mutate `cache` unsynchronized.

Memoization is a powerful application of **encapsulated state**, without automatically making functions pure or caches thread-safe.

## 20. Advanced Function Types: Generics and Compatibility

A function call is type-compatible when argument types, return types, and other type-system constraints match the expected signature.

### 20.1. Generics: One Contract Across Many Types

~~~python
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")
U = TypeVar("U")

def map_one(value: T, transform: Callable[[T], U]) -> U:
    return transform(value)

print(map_one(4, lambda x: x * 2))  # 8
print(map_one("ab", lambda s: s.upper()))  # AB
~~~

`T` and `U` are **type variables**, not runtime values. The contract states: input has type `T`, callback maps `T` to `U`, overall function returns `U`.

In Python, `TypeVar` and `Callable` primarily serve static checkers and type specifications; runtime does not automatically reject type-mismatched arguments.

### 20.2. Higher-Order Function Types in Inputs or Outputs

A function taking a function:

\[
(A\rightarrow B)\rightarrow C.
\]

A function returning a function:

\[
A\rightarrow(B\rightarrow C).
\]

A function both taking and returning a function may look like:

\[
(A\rightarrow B)\rightarrow(A\rightarrow C)
\]

in suitable contexts. When reading these types, **parentheses are crucial**: `(A→B)→C` does not mean the same thing as `A→(B→C)`.

### 20.3. Variance of Parameters and Results Under Subtyping

Suppose `Dog` is a subtype of `Animal`. A general rule for function types in sound subtyping systems is:

- **Parameter** types are *contravariant*.
- **Return** types are *covariant*.

A function handling **any `Animal`** works where a callback expecting **`Dog`** is required; a function guaranteed to return **`Dog`** works where **`Animal`** is needed:

~~~text
Function accepting Animal works where callback expecting Dog is needed
  (because every Dog is also an Animal).

Function returning Dog works where returning Animal is needed
  (because Dog is an Animal).
~~~

This gives the intuition behind function subtyping, **not a claim that every language or method declaration applies identical variance checks**. Real type systems have specific rules for methods, generics, optional parameters, and overloads.

### 20.4. Types Do Not Express Side Effects, Complexity, or Permissions

Two functions both typed `(str) → bool` can differ drastically:

- One checks a string prefix in memory.
- One makes an API call over the network.
- One mutates a DB and returns status.
- One reads mutable closure state.

**Good API contracts** document side effects, exceptions, latency, and permissions, not just type signatures.

## 21. Asynchronous Closures: Call Timing and Changed State

In web apps or event-loop services, callbacks are often created at one time and invoked later.

Consider JavaScript:

~~~javascript
let currentCourse = "CS-101";

const showCurrent = () => {
  console.log(currentCourse);
};

currentCourse = "CS-202";
showCurrent(); // CS-202
~~~

`showCurrent` reads the `currentCourse` binding when invoked, after it was reassigned. "Capture" here does not mean snapshotting `"CS-101"`.

### 21.1. Snapshotting an Immutable Value Before Creating a Callback

~~~javascript
let currentCourse = "CS-101";
const fixedCourse = currentCourse;

const showFixed = () => {
  console.log(fixedCourse);
};

currentCourse = "CS-202";
showFixed(); // CS-101
~~~

`fixedCourse` binds the primitive string `"CS-101"` and is never reassigned, so the callback prints `"CS-101"`.

**Yet for mutable objects**, storing a `const` reference does not create a deep snapshot:

~~~javascript
const state = { course: "CS-101" };
const show = () => console.log(state.course);

state.course = "CS-202";
show(); // CS-202
~~~

`const` prevents rebinding `state`, not mutating `state.course`.

### 21.2. Stale Closures and Outdated Data

A callback can retain a **value from when it was created** after business state moves on. For instance, if a factory creates a callback with `passingScore=7` and the system later updates the threshold to `8`, the old closure still uses `7`. This may be:

- **Right**, if the spec says "preserve the rule version active when issued".
- **Wrong**, if the spec says "always apply the latest rule".

There is no universal answer. Clarify the **snapshot vs. live-data contract**.

### 21.3. Cleanup and Unregistering

If an async callback stays registered in a queue or event listener, its closure keeps running state alive even after the UI view or business object is no longer used.

In real designs, provide **unregister**, task cancellation, or explicit lifecycle ownership. Local variables leaving scope do not automatically clean up registered callbacks.

## 22. Closures and Concurrency: Encapsulated State Is Not Automatically Thread-Safe

A closure hides state from direct external variable names, yet **does not make updates atomic**.

~~~python
def make_counter():
    count = 0

    def next_value():
        nonlocal count
        count += 1
        return count

    return next_value
~~~

If multiple threads call `next_value` concurrently, `count += 1` is logically **read–compute–write**. Never assume it is atomic across all Python implementations/runtimes or platforms.

### 22.1. Protecting Shared State with a Lock

~~~python
from threading import Lock

def make_locked_counter():
    count = 0
    lock = Lock()

    def next_value() -> int:
        nonlocal count
        with lock:
            count += 1
            return count

    return next_value


f = make_locked_counter()
print(f())  # 1
print(f())  # 2
~~~

This closure captures **`count` and `lock`**. Within one process, updates inside `with lock` synchronize under `threading.Lock` semantics.

**Limitation:** this lock does not synchronize across **multiple processes or machines**. If counters live in a DB or serve multiple instances, use storage-layer transactions or atomic updates.

### 22.2. Thread Safety vs. Reentrancy

- **Thread safety:** correct behavior under concurrent access from multiple threads per documented model.
- **Reentrancy:** an operation can be re-entered or called nested before a prior call finishes without corrupting state.

A stateful closure can fail on either or both counts. Choose locks, immutable designs, or isolated per-request environments based on requirements.

### 22.3. Simple Function Types Cannot Detect Race Conditions

`() → int` does not reveal whether a callback may run concurrently, acquire locks, or mutate shared state. Such properties belong in contracts or language effect/concurrency models where supported.

## 23. How C Represents Callbacks and Explicit Context

C supports **function pointers**, yet does not automatically construct lexical closures carrying environments like Python. A common C idiom passes **callback function + context pointer**.

~~~c
#include <stdio.h>

typedef void (*Callback)(void *context, int value);

void apply(Callback cb, void *context, int value) {
    cb(context, value);
}

struct Offset {
    int amount;
};

void print_with_offset(void *context, int value) {
    struct Offset *offset = (struct Offset *)context;
    printf("%d\n", value + offset->amount);
}

int main(void) {
    struct Offset offset = {5};
    apply(print_with_offset, &offset, 10); /* prints 15 */
    return 0;
}
~~~

Here:

- `print_with_offset` is a regular function whose address serves as the callback.
- `&offset` is a pointer to the **context data**.
- `apply` forwards that context pointer back when invoking the callback.
- The callback reads `amount=5` from the context.

Conceptually, the pair:

~~~text
(function pointer, context pointer)
~~~

plays the role of `(code, environment)`, **built and managed manually by the programmer**.

### 23.1. Context Lifetime Is a Core Responsibility

In this example, `apply` invokes the callback **synchronously before `main` returns**, so `&offset` remains valid.

If an API stored `&offset` to invoke **after `offset`'s lifetime ended**, the pointer would dangle, causing memory corruption/undefined behavior. You must manage context ownership and lifetimes explicitly rather than pushing stack pointers into queues.

This explains why closures in memory-managed languages are more convenient—yet they still **do not manage lifetimes of external system resources automatically**.

## 24. Closure vs. Class / Callable Object

Closures are not the only way to bundle state and behavior.

**Closure form:**

~~~python
def make_multiplier(factor: int):
    def multiply(x: int) -> int:
        return factor * x
    return multiply

double = make_multiplier(2)
print(double(5))  # 10
~~~

**Callable object (`__call__`) form:**

~~~python
class Multiplier:
    def __init__(self, factor: int):
        self.factor = factor

    def __call__(self, x: int) -> int:
        return self.factor * x

double = Multiplier(2)
print(double(5))  # 10
~~~

Both produce a **callable object**. The choice depends on your goals:

| Criterion | Closure | Object/class with `__call__` |
| --- | --- | --- |
| Small state, concise behavior | Often succinct | More boilerplate syntax |
| State needing multiple methods | Can return multiple closures | Class usually expresses structure more clearly |
| Structured introspection and serialization | Varies by runtime, often awkward | Classes with explicit attributes are cleaner, though not automatically serializable |
| Reconfiguring public parameters | Create new closure or add setter API | Explicit attributes or methods |
| Hiding state from direct access | Enclosing locals are harder to reach by normal names | Conventions/private visibility per language |
| Behavioral variants | Factory producing varied closures | Multiple classes or configs |
| Testing state transitions | Test through closure API | Test via methods and inspectable state |

### 24.1. Closures Are Not a Security Boundary

Variables in a closure environment are not encrypted secrets or immune to inspection. Many runtimes allow inspecting closure cells via debuggers or metadata. For API tokens, passwords, or secrets, apply proper secret storage and access controls **beyond putting them in a closure**.

### 24.2. Do Not Turn Every Function into a Class

Conversely, if all you need is "make a function that adds k", a small closure is clearer than an entire class definition. Choose based on **contracts, lifetimes, and readability**, not dogma claiming "functional beats OOP" or vice versa.

## 25. Real-World Case Study: Building Learning Result Graders with Closures

A learning platform may need multiple **score graders** per curriculum:

- Program A passes at score `≥7`.
- Program B passes at score `≥8`.
- Each grader counts how many evaluations it has performed.
- On evaluation, the system emits an event to an externally supplied callback.

Instead of keeping thresholds and counters in globals and copying functions, use **one factory creating independent closures**.

### 25.1. Specification and Function Types

Factory inputs:

- `min_score`: integer passing threshold.
- `emit`: callback receiving student ID and pass/fail Boolean.

Factory output:

- A function taking `student_id` and `score`.
- Returns tuple `(passed, sequence)`.
- `sequence` is the **evaluation count of that specific closure**.
- If `score` is outside `0..10`, raise an error and **do not increment the counter**.

Type representation:

\[
emit:(String,Bool)\rightarrow Unit,
\]

\[
make\_grader:(Int,\ emit)\rightarrow((String,Int)\rightarrow(Bool,Int)).
\]

`Unit` denotes "no meaningful data returned", matching Python's `None` return here.

### 25.2. Illustrative Implementation

~~~python
from collections.abc import Callable

EventSink = Callable[[str, bool], None]
Grader = Callable[[str, int], tuple[bool, int]]


def make_grader(min_score: int, emit: EventSink) -> Grader:
    if not (0 <= min_score <= 10):
        raise ValueError("Threshold must be in 0..10")

    processed = 0

    def grade(student_id: str, score: int) -> tuple[bool, int]:
        nonlocal processed
        if not (0 <= score <= 10):
            raise ValueError("Score must be in 0..10")

        passed = score >= min_score
        emit(student_id, passed)
        processed += 1
        return passed, processed

    return grade


events: list[tuple[str, bool]] = []

def append_event(student_id: str, passed: bool) -> None:
    events.append((student_id, passed))


grade_a = make_grader(7, append_event)
grade_b = make_grader(8, append_event)

print(grade_a("S-01", 7))  # (True, 1)
print(grade_a("S-02", 6))  # (False, 2)
print(grade_b("S-03", 7))  # (False, 1)
print(events)
~~~

Last line output:

~~~text
[('S-01', True), ('S-02', False), ('S-03', False)]
~~~

### 25.3. Environment Trace Table

| Event | A's `processed` | B's `processed` | Result | New event |
| --- | ---: | ---: | --- | --- |
| Create `grade_a` | 0 | Not yet | Closure A | — |
| Create `grade_b` | 0 | 0 | Closure B | — |
| `grade_a("S-01",7)` | 1 | 0 | `(True,1)` | `("S-01",True)` |
| `grade_a("S-02",6)` | 2 | 0 | `(False,2)` | `("S-02",False)` |
| `grade_b("S-03",7)` | 2 | 1 | `(False,1)` | `("S-03",False)` |

There are **two closures and two independent counters**, yet both share **one `append_event` callback**, which mutates **one shared `events` list**. Thus "local state" inside each grader does not imply **all program-wide side effects are isolated**.

### 25.4. Analyzing State Under Errors and Side Effects

If `grade_a("S-04", 11)` is called, range validation runs **before** calling `emit` and before `processed += 1`, so per contract:

- The function raises `ValueError`.
- No event is emitted.
- A's counter does not increment.

Yet if `emit` itself raises an error **after executing partial side effects**, `grade` has not incremented `processed`, while external state may already have changed. Production apps must define **transaction and retry semantics** when consistency between counters and event stores matters.

### 25.5. Why Is This Design Easy to Test?

We can inject a test callback recording events into a test-local list:

~~~python
def test_grader():
    seen = []

    def fake_sink(student_id: str, passed: bool) -> None:
        seen.append((student_id, passed))

    grade = make_grader(7, fake_sink)

    assert grade("S-01", 7) == (True, 1)
    assert grade("S-02", 5) == (False, 2)
    assert seen == [("S-01", True), ("S-02", False)]
~~~

The test **needs no DB or network**, because `emit` is injected from outside. This combines **function values**, **higher-order functions**, **closures**, and **dependency injection**.

### 25.6. What Cannot Be Inferred from This Demo

This illustrative snippet does not guarantee:

- Concurrent calls to `grade_a` across threads will not race on the counter.
- A DB-writing callback completes atomically with counter updates.
- Callers are authorized to grade a given student.
- Retried requests do not emit duplicate events.
- API inputs always arrive as `int`; type hints do not replace boundary validation.
- The function suffices for real certification or grading without full curriculum rules.

Closures **organize state and behavior**, without automatically providing security, durability, or concurrency guarantees.

## 26. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "`f = g` calls function `g`." | It assigns a function value; `g()` calls with zero arguments. |
| "Functions cannot live in lists/dicts." | In first-class function languages, function values store/pass like data. |
| "Every callable is a `def` function." | Objects with `__call__` and other entities can also be callable. |
| "`Int → Int` proves business correctness." | Types express part of a contract; identical types can compute wrong formulas. |
| "Function types express all side effects." | Simple signatures do not encode I/O, state, exceptions, or races. |
| "A closure is an anonymous function." | Named functions can be closures; the essence is retaining an environment. |
| "Any nested function is a closure." | A nested function uses enclosing bindings; a closure is the function value plus needed environment. |
| "Closures always snapshot values at creation." | Capture rules depend on the language; Python reads bindings when called. |
| "Every closure created in a Python loop gets its own `i`." | `for` loops reuse one binding, causing late-binding pitfalls. |
| "Python needs `nonlocal` to mutate an outer list." | `nonlocal` is for rebinding the outer name, not needed for `list.append`. |
| "Two closures from two factory calls share all variables." | Each factory call normally creates its own environment. |
| "Two closures from the same factory call never share state." | They can share bindings in that single invocation's environment. |
| "A closure is pure because it takes inputs and returns." | Reading mutable state or performing I/O makes it impure. |
| "Memoization is always valid and free of memory cost." | Caches require pure/stable outputs, bounded memory, hashable keys, and concurrency care. |
| "Callbacks always execute asynchronously." | Callbacks can run synchronously or later depending on the API. |
| "`@decorator` only changes a function's display name." | Decorators can replace the function with a wrapper changing runtime behavior. |
| "Partial application and currying mean the same thing." | Partial fixes some args; currying converts to nested single-arg functions. |
| "Closures are encrypted security sandboxes." | Not security boundaries; runtimes/debuggers may introspect them. |
| "Private closure state is automatically thread-safe." | Atomicity, synchronization, and external dependencies still matter. |
| "C function pointers automatically capture local variables." | C requires explicit context pointers and manual lifetime management. |
| "Classes always beat closures or vice versa." | Choose based on state complexity, contracts, lifetimes, and readability. |

## 27. Exercises with Answers and Explanations

### Exercise 1. Function vs. Call Result

**Prompt:**

~~~python
def add_one(x):
    return x + 1

f = add_one
print(f(4))
~~~

**Answer:** Prints `5`. `f=add_one` binds a function value; `f(4)` calls it.

### Exercise 2. Passing Callbacks Properly

**Prompt:**

~~~python
def say():
    print("hello")

def call_later(fn):
    fn()

call_later(say)
~~~

**Answer:** Prints `hello` once. Passing `say()` runs `say` upfront, returns `None`, and `call_later` then tries calling `None` and raises `TypeError`.

### Exercise 3. Function Types

**Prompt:** What approximate type does `is_even(x: int) -> bool` have? What about `combine(a: str,b: str)->str`?

**Answer:** `Int → Bool` and `(String,String) → String` respectively. These types do not specify side effects or pre/postconditions.

### Exercise 4. Higher-Order Functions

**Prompt:**

~~~python
def apply(f, x):
    return f(x)

print(apply(lambda n: n * 3, 4))
~~~

**Answer:** Prints `12`. `apply` is higher-order because it accepts a function argument; the lambda creates a tripling function.

### Exercise 5. Closures Retain Bindings

**Prompt:**

~~~python
def outer():
    x = 5
    def inner():
        return x + 1
    return inner

f = outer()
print(f())
~~~

**Answer:** Prints `6`. `inner` is a closure reading `x` from the `outer` invocation that created it.

### Exercise 6. Independent Environments

**Prompt:**

~~~python
def factory(k):
    return lambda x: x + k

a = factory(2)
b = factory(5)
print(a(3), b(3))
~~~

**Answer:** Prints `5 8`. Two `factory` calls create distinct `k` bindings.

### Exercise 7. `nonlocal`

**Prompt:**

~~~python
def make_counter():
    n = 0
    def next_value():
        nonlocal n
        n += 1
        return n
    return next_value

a = make_counter()
print(a(), a(), a())
~~~

**Answer:** Prints `1 2 3`. All three calls share and update the same closure binding `n`.

### Exercise 8. Omitting `nonlocal`

**Prompt:** Removing `nonlocal n` from `next_value` in Exercise 7 causes what?

**Answer:** Calling `next_value` makes Python treat `n` as local due to assignment `n+=1`. Reading the right-hand side before initialization raises `UnboundLocalError`.

### Exercise 9. Mutation Without `nonlocal`

**Prompt:**

~~~python
def make_accumulator():
    values = []
    def add(x):
        values.append(x)
    def read():
        return list(values)
    return add, read

add, read = make_accumulator()
add(2)
add(4)
print(read())
~~~

**Answer:** Prints `[2, 4]`. `add` mutates the list `values` points to without rebinding `values`, so `nonlocal` is unnecessary.

### Exercise 10. Late Binding

**Prompt:**

~~~python
funcs = [lambda: i for i in range(4)]
print([f() for f in funcs])
~~~

**Answer:** In Python 3, prints `[3, 3, 3, 3]`. The lambdas inside the comprehension share its single `i` binding, which ends at 3 before the functions are called.

### Exercise 11. Fixing Late Binding

**Prompt:** Replacing `lambda: i` in Exercise 10 with `lambda i=i: i` produces what?

**Answer:** Prints `[0, 1, 2, 3]` because each default argument evaluates when its lambda is created.

### Exercise 12. JavaScript `var` vs. `let`

**Prompt:** Both `for(var i=0;i<3;i++)` and `for(let i=0;i<3;i++)` store `()=>i` and invoke after the loop ends. What are the outputs?

**Answer:** With `var`, `[3, 3, 3]`; with `let` in this loop header, `[0, 1, 2]`. Per-iteration binding creation for `let` is the key difference.

### Exercise 13. Rebinding vs. Object Mutation

**Prompt:**

~~~python
def outer():
    xs = [1]
    def read():
        return xs
    def replace():
        nonlocal xs
        xs = [9]
    return read, replace

read, replace = outer()
old = read()
replace()
print(old, read())
~~~

**Answer:** Prints `[1] [9]`. `replace` rebinds `xs` to a new list; `old` keeps referencing the old list.

### Exercise 14. Two Closures Sharing an Environment

**Prompt:**

~~~python
def make_pair():
    n = 0
    def inc():
        nonlocal n
        n += 1
    def read():
        return n
    return inc, read

inc, read = make_pair()
inc()
inc()
print(read())
~~~

**Answer:** Prints `2`. Both closures share the same `n` binding from their creating environment.

### Exercise 15. Currying

**Prompt:**

~~~python
def add(a):
    return lambda b: a + b

print(add(4)(7))
~~~

**Answer:** Prints `11`. `add(4)` returns a function capturing `a=4`; calling it with `7` yields `11`.

### Exercise 16. Ordered Composition

**Prompt:**

~~~python
def compose(g, f):
    return lambda x: g(f(x))

double = lambda x: x * 2
plus_one = lambda x: x + 1

print(compose(double, plus_one)(3))
print(compose(plus_one, double)(3))
~~~

**Answer:** Prints `8` then `7`. Evaluation order `g(f(x))` matters.

### Exercise 17. Event Callbacks

**Prompt:**

~~~python
events = []

def make_callback(tag):
    def cb(value):
        events.append((tag, value))
    return cb

a = make_callback("A")
b = make_callback("B")
a(1)
b(2)
print(events)
~~~

**Answer:** Prints `[('A', 1), ('B', 2)]` in standard Python list/tuple spacing. Both closures hold distinct `tag` values while mutating the shared `events` list.

### Exercise 18. Cache Memory Growth

**Prompt:** A memoization closure uses a dictionary storing one result per distinct input. After calls with `m` distinct keys, how does cache memory grow assuming constant-size keys and values?

**Answer:** Memory scales as **O(m)** for `m` entries plus dictionary overhead. Wrapping in a closure does not make cached memory vanish while the function stays alive.

### Exercise 19. Failing Callback

**Prompt:** A wrapper calls `callback()` then prints `"done"`. If `callback` raises an unhandled exception, is `"done"` guaranteed to print?

**Answer:** No. Control exits the wrapper before reaching the print statement unless exception handling or `finally` is used.

### Exercise 20. Closures and Preprocessing

**Prompt:** A factory builds an `O(n)` lookup table and returns an `O(1)` query closure. For `q` queries, what is total computational cost in this model?

**Answer:** `O(n+q)`, assuming each query is `O(1)` with no extra I/O cost. When `q` is large, holding the prebuilt table in a closure avoids rebuilding `O(n)` on every call.

### Exercise 21. C Callbacks and Lifetime

**Prompt:** A C API registers a callback with a context pointer pointing to a local variable of a function that already returned. Later, the API invokes the callback. What can go wrong?

**Answer:** The local variable's lifetime has ended; dereferencing the dangling pointer triggers **undefined behavior**. Ensure context lifetime outlives all possible callbacks or use proper ownership strategies.

### Exercise 22. Function Types and Side Effects

**Prompt:** Two callbacks share type `(str) → bool`. One reads RAM; the other calls a network API. Do matching signatures imply identical costs and side effects?

**Answer:** No. Basic function types do not capture latency, I/O, exceptions, external state, or permissions. Additional contracts are required.

## 28. Checklist for Designing Functions, Closures, and Callbacks

Before passing functions as values or designing factories returning closures, ask:

1. **Passed or already called?** Are `f` and `f()` clearly distinguished?
2. **What is the function type?** Argument count, types, return type, and error behavior?
3. **What is the business contract beyond types?** Preconditions, postconditions, purity, latency?
4. **Which free variables are referenced?** From which lexical scope do they come?
5. **When is the environment created?** Per factory call, or shared across multiple closures?
6. **Can bindings be reassigned?** Is `nonlocal` needed?
7. **Are captured objects mutable?** Could external aliases mutate them?
8. **Is capture a snapshot or live binding?** Which language rules govern it?
9. **Is there a loop / late-binding trap?** Would `lambda i=i` or a factory prevent it?
10. **Does the closure hide state?** Must tests create fresh closures per case?
11. **When does the callback run?** Synchronously, event loop, another thread, or process?
12. **Can wrapped calls raise exceptions?** Does a wrapper need `try/finally`?
13. **Which resources stay retained long-term?** Is there callback cleanup/unregistration?
14. **Can the closure run concurrently?** Does it need locks or an immutable design?
15. **Is there caching?** What are eviction, memory bounds, and staleness policies?
16. **Are DB/network interactions safe?** Are authentication, authorization, transactions, and retries handled?
17. **Can it be tested with fake callbacks/repositories?** Are results reproducible?
18. **Closure or class?** Which gives the simplest interface with clear state and lifetimes?
19. **Have total costs been measured?** How often is the function called and how costly is its body?
20. **Are claims scoped accurately?** Never mistake a sequential demo for concurrency or security guarantees.

## 29. Glossary

| Term | Brief Meaning |
| --- | --- |
| **Function type** | Type describing how a function accepts arguments and returns results |
| **Signature** | Declared call interface info, such as names, types, and default arguments |
| **Function value** | A value representing a function that can be passed, stored, or invoked |
| **First-class function** | Treating functions as ordinary values in primary language contexts |
| **Higher-order function** | A function taking functions as arguments or returning a function |
| **Callable** | Any entity invocable under language rules |
| **Lambda** | Expression syntax creating a function value in certain languages |
| **Lexical scope** | Name resolution determined by source structure where a function is defined |
| **Dynamic scope** | Name resolution following the runtime call stack in supporting languages |
| **Free variable** | A name referenced inside a function body yet bound outside that body |
| **Binding** | Association of a name with a value, location, or object in a model |
| **Closure** | A function value bundled with the lexical environment needed to run |
| **Capture** | How a function retains or accesses bindings/data from enclosing scopes |
| **Nonlocal** | Python syntax for assigning to a binding in an enclosing function scope |
| **Rebinding** | Changing which object/value a name points to |
| **Mutation** | Modifying the contents of a mutable object or state location |
| **Aliasing** | Multiple reference paths pointing to the same object |
| **Late binding** | Resolving a binding at call time rather than creation time, risking loop bugs |
| **Partial application** | Fixing some arguments to yield a function of fewer remaining arguments |
| **Currying** | Transforming a multi-argument function into nested single-argument functions |
| **Composition** | Combining functions via `g(f(x))` |
| **Decorator** | Mechanism taking a function/object and returning a wrapper altering behavior/metadata |
| **Callback** | A function passed to another component to be called at an appropriate time |
| **Dependency injection** | Supplying dependencies externally rather than hard-coding them |
| **Pure function** | A function without observable side effects whose result depends solely on inputs |
| **Memoization** | Caching computed outputs to reuse for matching inputs |
| **Lifetime** | Duration an object or resource remains valid |
| **Environment** | Collection of bindings needed to resolve names during execution |
| **Thread safety** | Correct behavior under concurrent multi-threaded access per documented model |
| **Effect system** | Type/analysis system describing or constraining computational side effects |

## 30. Summary: Functions Are Data, Closures Are Data Plus Context

**Function types** answer how a value may be **invoked**. They document arguments and return types, without revealing whether a function is business-correct, fast, pure, thread-safe, or secure.

**Function values** let us pass behavior as data: using `map` and `filter`, dispatching via dictionaries, passing callbacks, composing behaviors, writing decorators, or swapping dependencies in tests. This underpins **higher-order functions** and modern APIs.

**Closures** add one essential ingredient: **the lexical environment allowing a body to read and, where permitted, update bindings from outside its body**. Through closures, a factory creates independent counters, callbacks remember student IDs, evaluators carry custom configs, or functions partially apply arguments.

Yet closures do not automatically snapshot immutable copies, provide security boundaries, or ensure thread safety. Understanding **binding, mutation, aliasing, lifetimes, error handling, and side effects** is essential to using them properly.

From this foundation, you can connect **data types, function logic, data structures, correctness, algorithmic cost, and software architecture** into one cohesive model: *a function is a value with a call interface; a closure is a function value carrying the exact context needed for calls to retain meaning across time and space in a program*.
