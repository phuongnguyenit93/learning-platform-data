# Pass-by-Value, Pass-by-Reference, and Call-by-Sharing

When calling a function, a program must decide **how the function's parameters relate to the caller's data**. A beginner may see two snippets that both "pass a list into a function," yet one changes the list outside while the other does not:

~~~python
def add_item(items):
    items.append("new")

def replace_items(items):
    items = ["new"]

a = ["old"]
add_item(a)
print(a)                 # ['old', 'new']

replace_items(a)
print(a)                 # ['old', 'new'] — not replaced with ['new']
~~~

To understand the output, we must distinguish **the value passed**, **the variable/location owned by the caller**, **the object in memory**, **a reference to an object**, and two different actions: **mutating an object** versus **rebinding a variable**. Across different languages, terms like "pass-by-value," "pass-by-reference," "pointer," and "call-by-sharing" have specific definitions; no single simplified rule applies mechanically to every language.

The lesson **"Pass-by-Value, Pass-by-Reference, and Call-by-Sharing"** belongs to the **Functions and Modules** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. It connects computational thinking, data representation, logic, and program correctness with API design, data structures, memory, performance, and scenarios across operating systems, networks, and databases.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish an **argument** at a call site from a **parameter** in a function definition.
2. Explain **pass-by-value**, **pass-by-reference**, and **call-by-sharing** (*pass-by-object-sharing*) with exact semantics.
3. Distinguish **rebinding a parameter** from **mutating the object the parameter points to**.
4. Draw diagrams of two variables referencing one object; trace identity, aliases, and changes.
5. Predict outputs of Python, JavaScript, Java, and C/C++ code when functions accept scalars, containers, or references/pointers.
6. Understand why **mutable** and **immutable** do not mean "pass-by-value" and "pass-by-reference."
7. Write function contracts stating clearly whether the function may **mutate arguments**, **retain references**, **return copies**, or **have side effects**.
8. Recognize risks of shallow copies, deep copies, mutable default arguments, aliasing, and concurrent modification.
9. Analyze the costs of passing data, copying, holding references, and serializing across a network.
10. Design and test functions and modules that are predictable, maintainable, and faithful to their specifications.

## 2. What Are Arguments, Parameters, Variables, and Objects?

Consider the call:

~~~python
def calculate_total(price, quantity):
    return price * quantity

unit_price = 120_000
amount = 3
result = calculate_total(unit_price, amount)
~~~

- `price` and `quantity` are **formal parameters** in the function definition.
- `unit_price` and `amount` are argument expressions evaluated at the call site.
- The results of evaluating arguments bind to parameters according to the **language's call semantics**.
- `result` is a variable in the caller's scope assigned the return value.

In Python, a variable is a **name bound to an object**; do not picture every variable as a "box directly storing raw bits of a value" in the same way. In C, an object variable typically designates a typed region of storage. In C++ references, a reference name has distinct binding rules. These models share conceptual parallels, yet do not share identical memory semantics.

### 2.1. Three Questions on Any Function Call

When reading code, ask separately:

1. **What value crosses the call boundary?** An integer, a copy of a struct, a pointer, an object reference, or another mechanism?
2. **Can the function parameter change the caller variable's binding?** For instance, does `parameter = ...` make `caller_variable` point to a different object?
3. **Can the function mutate the same object the caller is using?** For instance, is `parameter.append(...)` or `parameter.field = ...` observable outside?

These answers are not always identical. A function may be **unable to rebind the caller's variable** yet still **mutate an object referenced by both sides**.

### 2.2. Name-to-Object Binding Diagrams

Before calling `add_item(a)`:

~~~text
Caller scope:
  a ─────────────┐
                 v
          LIST #1 ["old"]
~~~

During function execution:

~~~text
Caller scope:         Function scope:
  a ─────────────┐      items ──────┐
                 v                   │
          LIST #1 ["old"] <──────────┘
~~~

Both names reference **LIST #1**. Calling `items.append("new")` mutates LIST #1; both `a` and `items` observe the updated contents.

If inside the function we execute `items = ["new"]`:

~~~text
Caller scope:                   Function scope:
  a ──> LIST #1 ["old","new"]      items ──> LIST #2 ["new"]
~~~

Only the binding of `items` inside the function switches to LIST #2. The caller's `a` **is not rebound**. That is the core point for understanding Python's call mechanism.

## 3. Pass-by-Value

Under pass-by-value semantics, the result of evaluating the argument expression is **used to initialize a separate parameter** on the callee side. Modifying the parameter variable (a local lvalue) does not directly change the caller's variable.

### 3.1. Integers in C: Copying a Value

~~~c
#include <stdio.h>

void increment(int number) {
    number = number + 1;
}

int main(void) {
    int n = 10;
    increment(n);
    printf("%d\n", n); // 10
    return 0;
}
~~~

`n` evaluates to an integer value and is passed to parameter `number`. Inside the function, `number` is its own parameter variable. Assigning `number = number + 1` **does not alter** `n`.

Picture it as:

~~~text
Caller:      n      = 10
                    |
                    | copy value
                    v
Function:    number = 10 -> 11

Return:      n is still 10
~~~

This reasoning matches the semantics of an `int` parameter in C. The compiler may pass the value in a register or on the stack per calling conventions; **physical location does not define the language mechanism**.

### 3.2. Passing by Value Can Mean Copying a Struct

In C, passing a non-pointer `struct` parameter has its **struct value copied** per language semantics:

~~~c
#include <stdio.h>

typedef struct {
    int x;
    int y;
} Point;

void move_copy(Point p) {
    p.x += 100;
}

int main(void) {
    Point original = {2, 5};
    move_copy(original);
    printf("%d\n", original.x); // 2
    return 0;
}
~~~

Here copies of both fields reside in parameter `p`; modifying `p.x` leaves `original.x` unchanged.

**Watch out for pointer fields:** if a struct contains a pointer, copying the struct copies the **pointer value**, not the pointee object. The function can then still mutate shared data through that copied pointer.

### 3.3. Pass-by-Value Does Not Necessarily Copy Referenced Data Graphs

This is a critical pitfall when interpreting "language X is pass-by-value." If a variable's value is a **pointer or an object reference**, copying that value into the parameter copies only the **access handle**, not the entire object graph behind it.

In C, a pointer is a value. In Java, the value of a reference-typed variable is an **object reference**, which is passed by value. In JavaScript, objects are accessed via reference values; parameters are initialized with argument values. In Python, binding parameters to objects is also conveniently described as **call-by-sharing**. Names differ, yet predictions for rebinding and mutation are closely aligned.

## 4. True Pass-by-Reference

In true pass-by-reference under a language model where a parameter **aliases the caller's variable/lvalue**, assigning through the parameter can alter the target variable or object being referenced, rather than modifying a local copy.

C++ provides a clear example with **reference parameters**:

~~~cpp
#include <iostream>

void increment(int& number) {
    number += 1;
}

int main() {
    int n = 10;
    increment(n);
    std::cout << n << '\n'; // 11
}
~~~

Here `int& number` is a C++ reference bound directly to `n`. Updating `number += 1` affects the very integer object designated by `n`.

### 4.1. Reference Diagram

~~~text
Caller:      n = 10
                 ^
                 |
Function:  int& number
                 |
            number += 1

After call:  n = 11
~~~

In C++, **reference parameters** have different semantics from value parameters. However, not every `&` in C/C++ means the same mechanism: `&n` in a C expression produces the **address of n**, whereas `int& number` in C++ declares a **reference** type.

### 4.2. Read-Only Reference Passing and Optimization

In C++, `const T&` is often used to let a function **read an object of type T** without copying T just for parameter passing:

~~~cpp
#include <string>

std::size_t name_length(const std::string& name) {
    return name.size();
}
~~~

By parameter type, the function cannot modify the object through `name`. Yet `const` here **does not make an externally owned object globally immutable**: other aliases, lifetimes, and concurrency still matter. Moreover, actual call cost and optimizations depend on the compiler and object type; for small values like `int`, pass-by-value is typically simple and fast.

### 4.3. Distinguishing References from Pointers in C/C++

A C function taking a pointer:

~~~c
#include <stdio.h>

void increment_by_pointer(int *number) {
    if (number != NULL) {
        *number += 1;
    }
}

int main(void) {
    int n = 10;
    increment_by_pointer(&n);
    printf("%d\n", n); // 11
    return 0;
}
~~~

C is still **pass-by-value**: it copies the **pointer value** into parameter `number`. The function uses `*number` to access and modify the original object. This achieves an effect similar to "modifying by reference" for the caller, yet in C parameter semantics it **does not make C a pass-by-reference language**.

This distinction is vital when reading API signatures or analyzing what a function can mutate.

## 5. Call-by-Sharing in Python

Python is commonly explained as **pass-by-object-reference**, **call-by-sharing**, or **pass-by-assignment**. An accurate learner-level formulation is:

> When a function is called, each parameter becomes a local name **bound to the object** resulting from evaluating the argument. Rebinding the parameter name does not rebind the caller's name; however, if the object is mutable, aliases can observe mutations.

### 5.1. Rebinding a Parameter: Does Not Change the Caller's Name

~~~python
def rebind_number(number: int) -> None:
    number = number + 10
    print("Inside:", number)

x = 5
rebind_number(x)       # Inside: 15
print("Outside:", x)   # Outside: 5
~~~

The integer object 5 is not "changed into 15"; `number + 10` creates a new integer value, and `number` is **rebound**. The name `x` stays bound to 5.

### 5.2. Mutation: Changing a Shared Object

~~~python
def append_tag(tags: list[str]) -> None:
    tags.append("new")

labels = ["hot"]
append_tag(labels)
print(labels)  # ['hot', 'new']
~~~

`append` mutates the list object. Caller and function both hold references to that list, so after the call the caller sees the new element.

**This is not evidence that Python can directly rebind the caller's variable via `tags = other_list`.** Check the next example to verify the difference.

### 5.3. Same List Parameter Type, Yet Rebinding Leaves the Original List Unchanged

~~~python
def replace_local(items: list[str]) -> None:
    items = ["fresh"]
    items.append("added")

values = ["old"]
replace_local(values)

print(values)  # ['old']
~~~

Inside the function, `items` is rebound to a new list before `append` runs. Mutation affects the **new list**, not the caller's old list.

### 5.4. Slice Assignment: Mutating the Original List's Contents

If you want to replace the **contents of the existing list**:

~~~python
def replace_contents(items: list[str]) -> None:
    items[:] = ["fresh", "added"]

values = ["old"]
alias = values

replace_contents(values)

print(values)           # ['fresh', 'added']
print(alias)            # ['fresh', 'added']
print(alias is values)  # True
~~~

`items[:] = ...` is a **list slice assignment**, mutating the existing list object. Because `alias` points to that exact list, it sees the new contents. By contrast, `items = [...]` only rebinds a local name.

### 5.5. Essential Code-Reading Rules

In Python, identify the **target of the operation**:

| Statement inside function | Nature | Can it alter data the caller observes? |
|---|---|---|
| `x = other` | Local name rebinding | No, from rebinding alone |
| `x += 1` on `int` | Creates new int and rebinds name | Does not change caller's variable |
| `items.append(v)` | List mutation | Yes, if the same list is shared |
| `items[0] = v` | List mutation | Yes, if same list |
| `items[:] = new_items` | List mutation via slice assignment | Yes, if same list |
| `items = list(items)` | Creates new list and rebinds name | Does not alter old list from assignment alone |
| `record["status"] = v` | Dictionary mutation | Yes, if dictionary is shared |
| `record = {"status": v}` | Name rebinding | Does not change previous dictionary |

**Note:** Do not assume every `+=` always only rebinds or always mutates: **augmented assignment** behavior depends on the object type and its in-place method. For lists, `items += [...]` usually mutates in place; for tuples, concatenation produces a new tuple.

## 6. Mutable vs. Immutable: Object Mutability Is Not Parameter Passing Mode

**Mutable** means an object permits modifying its state/contents through certain operations. **Immutable** means an object's value cannot be altered after creation under the type's interface and semantics.

Common examples in Python:

| Type | Typically mutable? | Typical operations |
|---|---|---|
| `int`, `float`, `bool` | No | Arithmetic creates new values |
| `str`, `bytes` | No | Concatenation creates new strings/bytes |
| `tuple` | Tuple structure cannot change | May contain mutable child objects |
| `list` | Yes | `append`, `extend`, item assignment |
| `dict` | Yes | Add, delete, update key–value pairs |
| `set` | Yes | `add`, `remove` |
| `frozenset` | No | Set operations return new values |

**Do not conclude:** "Python passes `int` by value and `list` by reference." Python's parameter-binding mechanism is **consistent** across types. Observable differences stem from object mutability and which operation is performed.

### 6.1. Same `+=` Operator, Different Results

~~~python
def update_number(number: int) -> None:
    number += 1

def update_list(items: list[int]) -> None:
    items += [3]

n = 5
a = [1, 2]

update_number(n)
update_list(a)

print(n)  # 5
print(a)  # [1, 2, 3]
~~~

For integers, `number += 1` produces/obtains a new integer and rebinds the parameter. For lists, `items += [3]` uses in-place list extension, expanding the shared list.

Another comparison:

~~~python
def update_tuple(values: tuple[int, ...]) -> None:
    values += (3,)

t = (1, 2)
update_tuple(t)
print(t)  # (1, 2)
~~~

Tuples disallow altering slots or length; `+=` creates a new tuple and rebinds the local name.

**Proper reading habit:** ask whether the method/operator creates a new object or mutates an existing one, then ask which objects are shared.

### 6.2. Tuple Does Not Mean Deep Immutability

~~~python
def change_inner(values: tuple[list[int], str]) -> None:
    values[0].append(99)

data = ([1], "tag")
change_inner(data)
print(data)  # ([1, 99], 'tag')
~~~

The tuple itself cannot be changed to point to a different list at index 0, yet the list it holds remains mutable. Thus an object can be **immutable in its outer shell** while retaining **shared mutable child state**.

### 6.3. Mutability Is an API Design Choice

Suppose we have a name-normalizing function:

~~~python
def normalize_name(name: str) -> str:
    return name.strip().casefold()

raw = "  Lan  "
normalized = normalize_name(raw)

print(raw)         # "  Lan  "
print(normalized)  # "lan"
~~~

Because `str` is immutable, the function returns a new string. Callers decide whether to rebind `raw = normalize_name(raw)` or keep both values.

By contrast, with lists:

~~~python
def remove_empty_in_place(values: list[str]) -> None:
    values[:] = [value for value in values if value.strip()]

tags = ["A", "", "B"]
remove_empty_in_place(tags)
print(tags)  # ['A', 'B']
~~~

Here the postcondition explicitly states **mutating the received list object**. The `_in_place` suffix and type hints help users anticipate behavior, while contracts and tests confirm it.

## 7. Aliasing: Multiple Paths to the Same Object

**Aliasing** occurs when multiple variables, fields, or data-structure slots reference the same object. This happens beyond function parameters: two fields inside one record can also share an object.

### 7.1. Distinguishing an Alias from Two Equal-Content Copies

~~~python
a = [1, 2]
b = a
c = list(a)

print(a == b)  # True: equal contents
print(a is b)  # True: same object

print(a == c)  # True: equal contents
print(a is c)  # False: two distinct list objects

a.append(3)
print(b)       # [1, 2, 3]
print(c)       # [1, 2]
~~~

- `==` generally checks **value equality** as defined by the type.
- `is` checks **object identity** in Python.
- Equal values do not imply identical objects.
- One object can be observed through multiple names.

**Do not use `is` in place of `==`** when comparing ordinary values. For small integers or strings, runtimes may intern/share certain objects; never rely on runtime optimizations as business rules.

### 7.2. Shallow Copy and Nested Data

~~~python
order = {
    "items": [{"sku": "P01", "quantity": 1}],
    "status": "draft",
}

copy_1 = order.copy()
copy_1["status"] = "checked"
copy_1["items"][0]["quantity"] = 9

print(order["status"])               # draft
print(order["items"][0]["quantity"]) # 9
~~~

`dict.copy()` creates a new outer dictionary. Child values (such as the `items` list) remain references to the same child objects. Updating `status` on the copy leaves the original's outer field untouched, while mutating a dict inside the nested list affects both.

Diagram:

~~~text
order  ──> DICT #1 ──"items"──┐
                              |
                              v
                          LIST #1 ──> ITEM #1
                              ^
                              |
copy_1 ──> DICT #2 ─"items"───┘
~~~

### 7.3. Deep Copy and Its Limits

~~~python
from copy import deepcopy

original = {"items": [{"quantity": 1}]}
copied = deepcopy(original)

copied["items"][0]["quantity"] = 5

print(original["items"][0]["quantity"])  # 1
print(copied["items"][0]["quantity"])    # 5
~~~

For simple structures of dicts and lists, `deepcopy` recreates child components so the two branches no longer share line-item dicts. However, this is **not** a guarantee that "every object can be safely deep-copied": objects wrapping files, locks, sockets, database connections, or OS resources may require custom rules.

Deep copying can cost time and memory proportional to the traversed structure; never treat it as an \(O(1)\) operation just because it looks like a single function call.

### 7.4. Aliasing Can Escape via Return Values

~~~python
def get_items(order: dict) -> list:
    return order["items"]

order = {"items": ["P01"]}
received = get_items(order)
received.append("P02")

print(order["items"])  # ['P01', 'P02']
~~~

The function never calls `append` itself, yet it **returns a reference to the internal list**. The caller can mutate `order`'s state through the returned list. If the API should disallow that, return a copy:

~~~python
def get_items_snapshot(order: dict) -> list:
    return list(order["items"])
~~~

This is only a **shallow copy**. If each item is a mutable dict, callers can still mutate shared child items. An API must decide the actual degree of isolation for returned data.

## 8. Mutable Default Parameters: Unintended Sharing Across Calls

A classic Python pitfall:

~~~python
def collect(item, result=[]):
    result.append(item)
    return result

print(collect("A"))  # ['A']
print(collect("B"))  # ['A', 'B'] — may surprise callers
~~~

The default expression `[]` is evaluated when the function is **defined**, and that default list object is reused across calls **omitting the `result` argument**. It does not create a fresh empty list per call.

### 8.1. The Usual Fix

~~~python
def collect(item, result=None):
    if result is None:
        result = []
    result.append(item)
    return result

print(collect("A"))  # ['A']
print(collect("B"))  # ['B']
~~~

Every call omitting `result` gets a fresh list. However, when a caller **does pass a list**, the function still mutates that list per contract:

~~~python
shared = []
collect("X", shared)
print(shared)  # ['X']
~~~

If the requirement is **never mutate the caller's list**, copy even when an argument is supplied:

~~~python
def collected_copy(item, values=None):
    result = [] if values is None else list(values)
    result.append(item)
    return result
~~~

The two APIs differ in side effects; neither is universally "right" for every problem. What matters is **choosing and publishing the contract**.

### 8.2. Dataclasses and `default_factory`

For records with mutable fields, Python `dataclasses` commonly use `default_factory`:

~~~python
from dataclasses import dataclass, field

@dataclass
class Basket:
    items: list[str] = field(default_factory=list)

x = Basket()
y = Basket()
x.items.append("P01")

print(x.items)  # ['P01']
print(y.items)  # []
~~~

The factory creates a new list for each instance. That does not stop a caller from later assigning the same list to two instances; aliasing still must be governed by contract.

## 9. Changing Caller Values: Returning New Values vs. Mutating

Some problems call for functions **transforming values**; others call for **updating existing state**. That choice affects understandability and testability.

### 9.1. Returning a New Value

~~~python
def add_tax(price_vnd: int, tax_percent: int) -> int:
    if price_vnd < 0 or not 0 <= tax_percent <= 100:
        raise ValueError("Invalid input values")
    return price_vnd + price_vnd * tax_percent // 100

price = 100_000
with_tax = add_tax(price, 10)

print(price)      # 100000
print(with_tax)   # 110000
~~~

The function returns a new value without modifying any record or variable `price`. This pattern is generally easy to test, fits immutable data, and reduces side effects.

### 9.2. Returning Multiple Results via Tuples or Records

In Python:

~~~python
def divide_with_remainder(a: int, b: int) -> tuple[int, int]:
    if b == 0:
        raise ZeroDivisionError("b must be non-zero")
    return divmod(a, b)

quotient, remainder = divide_with_remainder(17, 5)
print(quotient, remainder)  # 3 2
~~~

There is no need to pass "two output variables" for the function to mutate directly. Return values can be tuples, `NamedTuple`, dataclasses, or dicts depending on naming and API extensibility needs.

### 9.3. Intentional Mutation for Large Datasets

If a list holds millions of items, mutating in place can avoid allocating a huge copy:

~~~python
def clamp_in_place(values: list[int], low: int, high: int) -> None:
    if low > high:
        raise ValueError("low cannot exceed high")

    for i, value in enumerate(values):
        values[i] = min(high, max(low, value))
~~~

This function mutates the list object and every alias sees the result. **The contract must clearly state mutation**, rather than misleading users into thinking it returns a new value.

If a pure transformation returning a new list is desired:

~~~python
def clamped_copy(values: list[int], low: int, high: int) -> list[int]:
    if low > high:
        raise ValueError("low cannot exceed high")

    return [min(high, max(low, value)) for value in values]
~~~

Under a constant-cost machine-integer access/arithmetic model, both perform \(\Theta(n)\) work across \(n\) items. However, the copying version needs \(O(n)\) space for the output list, whereas the in-place version uses \(O(1)\) auxiliary space beyond the input in a straightforward implementation.

**Trade-off:** in-place mutation saves copies yet introduces side effects and aliasing risks; returning new copies is easier to reason about yet incurs allocation cost.

## 10. Scope, Globals, Closures, and `nonlocal`

Not every post-call observable change comes through parameters. A function can access **variables outside its local scope** per language rules.

### 10.1. Assigning Local Names vs. `global`

~~~python
count = 0

def increment_global() -> None:
    global count
    count += 1

increment_global()
print(count)  # 1
~~~

Here `global count` directs assignments to the module-level `count`. The module variable changes not because of "pass-by-reference," but because the function accesses **shared state outside parameters**.

A function mutating a mutable global object might not even rebind the name:

~~~python
events: list[str] = []

def record_event(name: str) -> None:
    events.append(name)

record_event("started")
print(events)  # ['started']
~~~

`events.append` mutates the list referenced by the module name without rebinding `events`. That is still a side effect even though the function takes only a string argument.

### 10.2. Closures and `nonlocal`

~~~python
def make_counter():
    count = 0

    def next_value():
        nonlocal count
        count += 1
        return count

    return next_value

counter = make_counter()

print(counter())  # 1
print(counter())  # 2
~~~

`next_value` retains access to `count` in `make_counter`'s enclosing scope. `nonlocal` specifies that assignments in the nested function update the **enclosing non-global binding** instead of creating a new local name. This is a **scoping and closure** rule, not pass-by-reference parameter passing.

### 10.3. Side Effects Create Inter-Call Dependencies

If a function uses globals or mutable closures, two calls with identical arguments can return different results due to **accumulated state**. For correctness reasoning, include that state in the specification:

\[
(state_{\text{before}},input)
\longrightarrow
(state_{\text{after}},output).
\]

Parameter-passing mechanics are only **one piece** of side-effect analysis; state can also be shared via module variables, singletons, caches, files, databases, or network connections.

## 11. Comparing Parameter Mechanics Across Languages

The phrase "pass-by-reference" is frequently used loosely in developer communities. Accurate understanding requires distinguishing **what value a variable holds**, **the parameter type**, and **what operations in the function do**.

| Language/mechanism | What is passed semantically | Does parameter rebinding affect caller variable? | Can shared objects be mutated? |
| --- | --- | --- | --- |
| C — `int` parameter | Integer value is copied | No | Not via the integer parameter alone |
| C — `T*` parameter | Pointer value is copied | Does not change caller's pointer variable | Yes, via dereference if valid |
| C++ — `T` parameter | Separate T value initialized (copy/move) | No | Possibly via pointer/reference fields inside T |
| C++ — `T&` parameter | Reference bound to target object/lvalue | Can modify target object through reference | Yes if permitted |
| Java — primitive types | Primitive value is copied | No | Not via primitive alone |
| Java — object reference types | Reference value is copied | Does not rebind caller's reference variable | Yes if object and API allow |
| JavaScript — primitives | Primitive value passed to parameter | No | Cannot mutate immutable primitives |
| JavaScript — objects | Reference value to object passed in | Does not rebind caller's variable | Yes if object is mutable |
| Python | Parameter bound to evaluated argument object | No via parameter name rebinding | Yes if object is mutable |

This table covers common cases. Languages also feature nuances like **move semantics**, **copy-on-write**, **ownership/borrowing**, **in/out parameters**, or **value types with internal references**, which must be read under each language's exact contract.

### 11.1. Java: Objects Can Mutate, Caller Variables Cannot Be Rebound via Parameters

~~~java
import java.util.ArrayList;
import java.util.List;

public class Example {
    static void addItem(List<String> items) {
        items.add("new");
    }

    static void replaceList(List<String> items) {
        items = new ArrayList<>();
        items.add("replacement");
    }

    public static void main(String[] args) {
        List<String> names = new ArrayList<>();
        names.add("old");

        addItem(names);
        System.out.println(names); // [old, new]

        replaceList(names);
        System.out.println(names); // [old, new]
    }
}
~~~

Java is **pass-by-value**, even when the value is an object reference. `items.add` mutates the shared list; `items = new ArrayList<>()` only changes the reference held in the local parameter variable.

The common saying "Java passes objects by reference" can be helpful shorthand for "**it does not copy the whole object**," yet it is **not** *pass-by-reference* in the sense of rebinding the caller's reference variable.

### 11.2. Java: Arrays Follow the Same Rule

~~~java
static void modify(int[] values) {
    values[0] = 99;         // Mutates original array.
    values = new int[]{5};  // Only rebinds parameter variable.
}

int[] data = {1, 2};
modify(data);
// data still references the old array, now holding {99, 2}.
~~~

Arrays are objects in Java. Parameter `values` receives a copy of the array reference; element assignment mutates the shared array, while `values = ...` does not alter `data`.

### 11.3. JavaScript: Primitives and Objects

~~~javascript
function changeNumber(n) {
  n = n + 10;
}

function changeObject(profile) {
  profile.name = "New";
}

function replaceObject(profile) {
  profile = { name: "Replacement" };
}

let score = 5;
const user = { name: "Old" };

changeNumber(score);
changeObject(user);
replaceObject(user);

console.log(score);      // 5
console.log(user.name);  // "New"
~~~

JavaScript initializes parameters with **values of argument expressions**. For primitives like numbers, rebinding the parameter leaves the caller's variable unchanged. For objects, the reference value lets the function mutate that object. Rebinding the parameter to a new object does not rebind the caller's variable.

Using `const user = {...}` only forbids **rebinding variable `user`**, not mutating the object. `user.name = "New"` remains valid unless another mechanism restricts mutation (such as freezing within defined limits).

### 11.4. C: Pointers Can Mutate Pointees, Not Caller Pointer Variables

~~~c
#include <stdio.h>

void reset_pointer_locally(int *p) {
    p = NULL;  // Modifies only local copy of pointer p.
}

void set_value(int *p) {
    if (p != NULL) {
        *p = 42;  // Mutates integer object pointed to by p.
    }
}

int main(void) {
    int x = 5;
    int *ptr = &x;

    reset_pointer_locally(ptr);
    printf("%d\n", ptr != NULL); // 1

    set_value(ptr);
    printf("%d\n", x); // 42
    return 0;
}
~~~

If a C function must modify **the caller's pointer variable itself**, a common mechanism is a **pointer to a pointer**:

~~~c
void reset_pointer(int **p) {
    if (p != NULL) {
        *p = NULL;
    }
}

int *ptr = NULL;
// Once ptr points to a valid object:
// reset_pointer(&ptr);  // Reassigns ptr through its address.
~~~

This is still **passing a pointer value** `&ptr` to parameter `p`. Because `p` points to **pointer variable `ptr`**, `*p = NULL` updates the caller's variable.

**Resource ownership note:** setting a pointer to `NULL` does not free dynamically allocated memory it pointed to. If that pointer was the sole owner, doing so leaks memory; this example illustrates binding semantics only, not allocation management.

### 11.5. C++: Passing by Value, Reference, and Pointer

~~~cpp
#include <iostream>

void by_value(int x) { x = 9; }
void by_reference(int& x) { x = 9; }
void by_pointer(int* x) {
    if (x) { *x = 9; }
}

int main() {
    int n = 1;

    by_value(n);
    std::cout << n << '\n';  // 1

    by_reference(n);
    std::cout << n << '\n';  // 9

    n = 1;
    by_pointer(&n);
    std::cout << n << '\n';  // 9
}
~~~

- `by_value` modifies a value copy.
- `by_reference` uses a C++ reference to the original object.
- `by_pointer` receives a copied pointer yet modifies the object via dereferencing.

C++ also supports **move semantics** and rvalue references `T&&`, transferring resources in compatible types. Do not equate "move" with "copying all data," "zero cost," or "source variable always empty": post-move state depends on the type's rules and contract.

### 11.6. Why You Should Avoid Blanket Slogans Like "Language X Always..."

Each language defines **lvalue**, **reference value**, **reference parameter**, **object identity**, and **assignment** differently. For Swift, Rust, Go, Kotlin, C#, etc., rules around value/reference types, copy-on-write, pointers, ownership, or `ref/out/in` parameters should not be guessed directly from Python.

When switching languages, inspect the **function signature and actual semantics** of that language, then trace what a specific operation can mutate. Terminology helps communication; actual semantics governs program behavior.

## 12. Function and Module Contracts: Avoiding Unannounced Side Effects

A useful function contract covers:

- **Inputs/preconditions:** data types, valid domains, non-empty requirements, needed invariants.
- **Outputs/postconditions:** return values, not-found cases, exceptions or errors.
- **Side effects:** may it mutate input objects, module state, files, network, or DB?
- **Ownership and sharing:** does the function retain references to input objects after returning?
- **Mutability:** does it return an internal reference, shallow copy, deep copy, or immutable value?
- **Concurrency and lifetime:** can callers mutate objects while the function runs? Are resources held after completion?
- **Cost:** copying vs. in-place mutation, measured in elements, bytes, I/O, or latency?

### 12.1. Separating Two APIs: Returning New vs. In-Place Mutation

~~~python
def sorted_copy(numbers: list[int]) -> list[int]:
    """Return a new sorted list; do not mutate input list."""
    return sorted(numbers)


def sort_in_place(numbers: list[int]) -> None:
    """Sort the input list itself and return nothing."""
    numbers.sort()


values = [3, 1, 2]

new_values = sorted_copy(values)
print(values)      # [3, 1, 2]
print(new_values)  # [1, 2, 3]

sort_in_place(values)
print(values)      # [1, 2, 3]
~~~

Both contracts are valid, yet **cannot be swapped** if callers rely on keeping the original intact. API names should hint at behavior; tests should confirm no unexpected mutation occurs.

### 12.2. Input-State Invariants

If the contract says "does not mutate the list," a simple check is:

~~~python
before = [3, 1, 2]
original_contents = before.copy()
original_id = id(before)

result = sorted_copy(before)

assert before == original_contents
assert id(before) == original_id
assert result == [1, 2, 3]
assert result is not before
~~~

This works for a one-level list of integers. For nested structures, checking contents and identity must extend to **child branches**; a shallow copy does not prove full data independence.

### 12.3. Modules Can Hide Shared State

Suppose two modules both import a singleton cache:

~~~python
# Conceptual illustration:
shared_cache = {}

def read(key):
    return shared_cache.get(key)

def write(key, value):
    shared_cache[key] = value
~~~

A read function taking no cache parameter still depends on global state. In tests, execution order can affect results due to leftover cache entries from earlier tests. To reduce hidden dependencies, **pass dependencies explicitly**:

~~~python
def read_from(cache: dict, key):
    return cache.get(key)
~~~

Python's parameter-passing mechanism stays identical, yet **shared-state dataflow** becomes explicit and easier to test. Using dependency injection, immutable values, or isolated fixtures per test keeps side effects under control.

## 13. Cost and Memory: Is Pass-by-Reference Truly Cheaper?

A parameter holding a reference/pointer usually has fixed machine-word size, whereas copying an \(n\)-element structure can take \(\Theta(n)\) work. Still, distinguish **call-boundary cost** from **work performed inside the function**.

### 13.1. List Copies vs. Shared Lists

~~~python
def count_positive(values: list[int]) -> int:
    return sum(1 for x in values if x > 0)


def count_positive_after_copy(values: list[int]) -> int:
    copied = list(values)
    return sum(1 for x in copied if x > 0)
~~~

For \(n\) machine integers:

- The first scans \(n\) items: \(\Theta(n)\) work, no copied list needed.
- The second copies \(n\) references and scans \(n\) items: still \(\Theta(n)\) total time, plus \(\Theta(n)\) extra memory for the copied list.
- Binding parameter `values` when calling either function **does not copy the input list**.

If elements are complex objects, `list(values)` creates only a **shallow copy**, not cloning nested objects.

### 13.2. Passing a Large Object by Reference Does Not Guarantee \(O(1)\) Operations

~~~python
def count_rows(table: list[dict]) -> int:
    return len(table)

def sum_amounts(table: list[dict]) -> int:
    return sum(row["amount"] for row in table)
~~~

Under Python's list model:

- `len(table)` costs \(O(1)\).
- Summing across all rows takes \(\Theta(n)\) reads/additions for \(n\) rows (assuming bounded per-operation cost).

Both receive a **reference to the same list object** under Python binding rules. Speed differs because of **work inside the function**, not how the argument is passed.

### 13.3. Value Passing of Large Structs and Compiler Optimizations

In C/C++, passing a large struct by value semantically initializes a separate parameter object. This **can** entail significant copying, though compilers may apply optimizations, moves, or copy elision when language rules permit.

Conversely, passing by reference avoids copying yet introduces aliasing, lifetime, and indirection concerns. Do not claim "pass-by-reference is always faster" without considering type size, compiler optimizations, and usage patterns.

### 13.4. Performance and Ownership Are Separate Questions

A reference is cheap to pass, yet **not necessarily safe to retain** past the call. In C/C++, dangling pointers/references occur if code outlives the target's lifetime. In Python/Java, runtimes keep objects alive while strong references exist, yet retaining large structures in caches/closures increases memory usage and causes logical leaks (failing to release when no longer needed).

APIs should define **who owns data**, **who may mutate it**, **how long it remains valid**, and **who releases resources** where the language requires.

## 14. Object Sharing in Systems: Multithreading, Processes, Networks, and Databases

The idea of "multiple paths to the same state" also appears in operating systems and distributed systems. Yet not every situation where two components see state changes involves **an object reference in shared memory**.

### 14.1. Multiple Threads and Mutable Data

Two threads in the same process can access shared objects or memory regions. If both modify state without coordination, results depend on operation interleaving.

An update of the form:

~~~text
current = counter
counter = current + 1
~~~

algorithmically consists of read, compute, and write. If two threads both read 0 and both write 1, the result can be 1 instead of 2—a **lost update** without proper synchronization.

In Python, never rely on "there is a GIL, so business updates to data structures are safe." Execution engines and Python versions vary, application updates span multiple steps, and safety must rest on explicit synchronization contracts. Use `threading.Lock` when protecting invariants:

~~~python
from threading import Lock

class Counter:
    def __init__(self):
        self.value = 0
        self._lock = Lock()

    def increment(self) -> None:
        with self._lock:
            self.value += 1


counter = Counter()
counter.increment()
print(counter.value)  # 1
~~~

Locks protect critical sections among callers using **the same lock** per contract. If other code mutates `counter.value` without acquiring that lock, the invariant can still break.

**Lesson:** sharing objects across threads is not just rebinding vs. mutation; it is also **atomicity, synchronization, visibility, and update timing**.

### 14.2. Separate Processes Do Not Directly Share Python Objects

Suppose process A holds a list:

~~~python
data = [1, 2, 3]
~~~

Process B normally cannot take A's `data` variable as a Python reference and call `append` directly on the list in A's memory space. Processes generally have **isolated address spaces**; communicating requires pipes, queues, sockets, shared memory, or an intermediary service.

When sending data through a serialized queue, the receiver reconstructs a **corresponding value** in its own space. Mutating the receiver's copy does not change the sender's list. Even with shared memory or remote object proxies, custom semantics apply and must be documented.

### 14.3. Over a Network: Sending Data Is Not Passing a Memory Reference

Suppose an HTTP API receives JSON:

~~~json
{"items": [1, 2, 3]}
~~~

The server parses it into an object/list in **the server's memory space**. This is not the client's original list object. If the server runs:

~~~python
request_data["items"].append(4)
~~~

no general mechanism causes the list in the browser's memory to update automatically. Only when the server **sends a response** and the client **processes that response** per contract does the client update its state.

Picture it as:

~~~text
Client memory               Network bytes               Server memory
LIST #A [1,2,3]  --serialize-->  "[1,2,3]" --parse--> LIST #B [1,2,3]
     |                                                        |
     |                                                        +-- append(4)
     |                                                            [1,2,3,4]
     v
Still [1,2,3], unless the client explicitly processes the result and updates.
~~~

Networked data also brings **data types, numeric precision, encoding, schema versions, authorization, and latency**. Same-runtime object-reference semantics do not apply directly across JSON and HTTP.

### 14.4. Databases: Identifying Keys, Not Memory Pointers

In a database, multiple services can access the row with `customer_id="C05"`. That is a **logical record identifier**, not a pointer to one shared Python dictionary.

When app A loads the row into a local dict:

~~~python
customer = {"id": "C05", "status": "ACTIVE"}
~~~

app B updating the source row in the DB does not automatically update `customer`. To observe current state, app A must re-query, subscribe to update events, or use an application sync mechanism.

Specifically, "read record, edit local copy, overwrite entire record" can cause **lost updates** under concurrent requests. Use transactions, locks, version checks (*optimistic concurrency control*), or conditional updates as needed.

### 14.5. Caches Add Another Sharing Layer

A module might cache mutable objects and return cached objects directly:

~~~python
cache: dict[str, dict] = {
    "C05": {"name": "Lan", "tags": ["new"]}
}

def get_profile(customer_id: str) -> dict:
    return cache[customer_id]

profile = get_profile("C05")
profile["tags"].append("vip")

print(cache["C05"]["tags"])  # ['new', 'vip']
~~~

A caller thinking it edited a copy actually mutated the cached structure. When a cache serves multiple threads/requests, this side effect can leak data from one request to another.

One solution returns **snapshots** or immutable values; another allows updates only via an explicit, synchronized `update_profile` API. Design choices depend on data size and consistency requirements.

## 15. Thinking in Terms of Ownership, Lifetime, and Mutation Rights

Alongside "by value or by reference," many designs emphasize **ownership** and **lifetime**.

### 15.1. Three Crucial Questions

1. **Who creates and owns the resource?** Such as memory, file descriptors, connections, buffers.
2. **Who is allowed to mutate state?** Can multiple parties mutate it, or must edits go through one controller?
3. **How long is a reference valid?** When might the object be freed, closed, or have ownership transferred?

In Python, object memory is usually runtime-managed, yet **OS resources** like files and sockets still have lifecycles requiring closure. In C/C++, dereferencing pointers/references past an object's lifetime causes undefined behavior. "Passing by reference for speed" while ignoring lifetimes is an unsafe optimization.

### 15.2. File Example: References Can Outlive Underlying Resources

~~~python
def read_first_line(path: str) -> str:
    with open(path, "r", encoding="utf-8") as stream:
        return stream.readline()
~~~

The function returns the **string value** read. The `with` block closes the stream on scope exit via Python's context-manager protocol. Returning the `stream` object instead for the caller to read later after closure would fail.

This is a **resource lifetime contract** issue, not simply pass-by-value vs. pass-by-reference.

### 15.3. Shared Ownership and Immutable Values

One way to minimize aliasing bugs is sharing **immutable objects**: many places read the same value while none mutate it in place. Updates construct a new value and swap it through a controlled boundary.

This pattern works well with caches, functional programming, concurrency, and testing. In exchange, creating new versions uses memory/work; persistent data structures use **structural sharing of immutable nodes** to avoid full copies.

**Sharing immutable structures** differs from sharing mutable objects. References are still shared, yet the risk of one party unexpectedly observing another's mutation is curtailed.

### 15.4. You Cannot Infer Mutation Rights from Outer Container Types Alone

An object frozen at its top level may hold a field referencing a mutable list; a tuple containing a dict still permits mutating that inner dict; a getter returning an internal list directly lets callers mutate it externally.

To offer a truly read-only API, combine one or more techniques:

- Expose no direct mutation path to internal state.
- Return values/copies under an explicit isolation contract.
- Use collections/types immutable to sufficient depth for the domain.
- Use a runtime/library **read-only view** under documented conditions.
- Gate all update paths to preserve invariants.

A read-only view can still **reflect updates** made by the original owner; thus it is not always a point-in-time immutable snapshot. Distinguish **read-only view** from **snapshot copy** in contracts.

## 16. Step-by-Step Analysis of a Function Call's Effects

When reading tricky code, follow these steps:

1. **Identify what arguments evaluate to**: numbers, strings, objects, pointers, tuples, records, mutable containers?
2. **Identify the language's parameter mechanism and signature**: value, C++ reference, C pointer, Python call-by-sharing…
3. **Sketch pre-call state**: what object does each variable point to; are there aliases?
4. **Trace each statement by effect target**:
   - Local name rebinding?
   - Mutating a field/element of an object?
   - Calling an in-place mutating method?
   - Returning an existing object or constructing a new one?
5. **Track ownership and copies**: shallow copy, deep copy, fresh value, move, view?
6. **Identify side effects outside parameters**: module state, closures, caches, files, DB, requests?
7. **Check lifetime and concurrency**: is the alias still valid; can another thread/process mutate it?
8. **Verify postconditions**: what changes does the caller observe afterward, and are they specified?
9. **Evaluate cost**: is data copied or serialized; how expensive is internal work?

### 16.1. Tracing a Synthesis Example

~~~python
def transform(values: list[list[int]]) -> list[list[int]]:
    local = values.copy()
    local[0].append(7)
    local.append([8])
    return local


original = [[1], [2]]
result = transform(original)

print(original)  # [[1, 7], [2]]
print(result)    # [[1, 7], [2], [8]]
print(result is original)       # False
print(result[0] is original[0]) # True
~~~

**Step-by-step explanation:**

1. `values` and `original` both point to the original outer list.
2. `values.copy()` allocates a new outer list bound to `local`, yet both outer lists point to the same inner lists `[1]` and `[2]`.
3. `local[0].append(7)` mutates the first inner list, so `original[0]` also sees `7`.
4. `local.append([8])` appends a new inner list **only to outer list `local`**, not `original`.
5. The function returns `local`; hence `result is original` is `False`, while `result[0] is original[0]` is `True`.

This example shows why "the function returns a copy" **does not mean** "the function cannot mutate the caller's data" when the copy is shallow and shares child objects.

### 16.2. Quick Diagnostic Table

| When you see | Ask |
|---|---|
| `parameter = new_value` | Does the language allow rebinding caller variables via parameters? |
| `parameter.field = value` | Which object is being mutated, and does it have aliases? |
| `container.append(value)` | Is this the caller's container? |
| `container = container + [x]` | Does `+` create a new container or act in place? |
| `container += [x]` | Does the type support in-place mutation? |
| `copy.copy(x)` | Which child structures remain shared? |
| `copy.deepcopy(x)` | Are there resources or custom objects unsafe to copy? |
| `return internal_list` | Can callers mutate internal state via the returned list? |
| `return tuple(data)` | Outer mutation is prevented, yet are child elements still mutable? |
| `cache[key] = object` | Is the cache storing a copy or the caller's exact object? |
| `send_json(data)` | Is it serializing bytes and reconstructing a distinct object at the receiver? |
| `const T&` / `T*` / `T&` | What are the language's contract rules for mutation, lifetime, and aliasing? |

## 17. Common Misconceptions

| Misconception | Accurate explanation |
|---|---|
| "Python uses pass-by-value for int, pass-by-reference for list" | Python binds objects identically for both; observed differences come from mutation and rebinding |
| "Reassigning a parameter changes the caller's variable" | In Python/Java/JavaScript, rebinding a parameter does not change the caller's variable |
| "Java passes objects by true pass-by-reference" | Java passes **reference values** by value; it cannot rebind caller variables via parameters |
| "Taking a pointer in C is pass-by-reference" | C still passes the **pointer value**; dereferencing lets you mutate the pointee |
| "Every C++ reference allows mutation" | `const T&` restricts mutation through that reference |
| "Pass-by-value always clones the entire object graph" | If the passed value is a reference/pointer, the target object is not cloned |
| "Tuples are always completely immutable" | Tuples can hold mutable lists/dicts |
| "Assigning `a = b` creates a copy" | For Python objects, it binds another name to the same object, not a copy |
| "Shallow copy is enough to isolate nested data" | Nested child structures may remain shared |
| "`const`/`frozen` makes everything deeply immutable" | Check child objects and other aliases |
| "Returning an object from cache is read-only" | Callers can mutate cached objects if mutable references are returned directly |
| "Data sent over HTTP is the client's object" | Through standard serialization/parsing, the server gets a distinct object in its own memory |
| "Pass-by-reference is always faster" | Depends on data types, optimizations, caching, aliasing, and internal work |
| "Default `[]` parameters are created per call" | In Python, default objects are created once at function definition and reused |
| "A function without mutable parameters has no side effects" | It can still mutate global state, closures, files, DBs, or caches |
| "Two calls with the same arguments always return the same result" | Only when external state/randomness is controlled under matching contracts |

## 18. Practice Exercises with Guided Solutions

Sketch variable–object diagrams before reading the solutions. Whenever a line alters data, decide whether it is **rebinding a name/variable** or **mutating a shared object**.

### Exercise 1 — Rebinding an Integer Parameter

~~~python
def increase(n):
    n += 5
    return n

x = 10
y = increase(x)
print(x, y)
~~~

**Task:** Predict the output and explain the relationship between `x` and `n`.

**Solution guide:** Prints `10 15`. Initially `x` and `n` both bind to integer object `10`; `n += 5` obtains `15` and rebinds `n`. The caller's `x` still points to `10`; `return` hands `15` out to bind `y`.

### Exercise 2 — One List, Two Aliases

~~~python
def add(items):
    items.append("B")

a = ["A"]
b = a
add(b)
print(a, b, a is b)
~~~

**Solution guide:** Prints `['A', 'B'] ['A', 'B'] True` (in Python's list display format), because both names reference the same list mutated in place via `append`. No external variable is rebound.

### Exercise 3 — Rebinding a List Inside a Function

~~~python
def change(items):
    items = ["X"]
    items.append("Y")

a = ["A"]
change(a)
print(a)
~~~

**Solution guide:** Prints `['A']`. `items = ["X"]` creates a different list and rebinds the local parameter, so `append` only mutates that new list. List `a` is untouched.

### Exercise 4 — Slice Assignment

~~~python
def change(items):
    items[:] = ["X", "Y"]

a = ["A"]
b = a
change(a)
print(a, b, a is b)
~~~

**Solution guide:** Prints `['X', 'Y']` for both `a` and `b`, and `a is b` is `True`. Slice assignment mutates the existing list's contents, so all aliases observe the update.

### Exercise 5 — `+=` on Lists and Tuples

~~~python
def f_list(x):
    x += [3]

def f_tuple(x):
    x += (3,)

a = [1, 2]
b = (1, 2)
f_list(a)
f_tuple(b)
print(a, b)
~~~

**Solution guide:** `a` becomes `[1, 2, 3]` because list `+=` mutates in place. `b` remains `(1, 2)` because tuple `+=` creates a new tuple and rebinds the local parameter name. Both use Python's identical call mechanism.

### Exercise 6 — Tuple Containing a List

~~~python
def mutate(values):
    values[0].append(5)

t = ([1], "ok")
mutate(t)
print(t)
~~~

**Solution guide:** Prints `([1, 5], 'ok')`. The tuple cannot change length or reassign slots, yet the list at index 0 remains mutable and shared.

### Exercise 7 — Shallow Copy

~~~python
def change(data):
    local = data.copy()
    local["items"][0]["qty"] = 9
    local["status"] = "new"
    return local

original = {"items": [{"qty": 1}], "status": "old"}
result = change(original)
print(original)
print(result)
~~~

**Solution guide:** `original["items"][0]["qty"]` becomes `9` because shallow copy still shares the child list and dict. `original["status"]` stays `"old"` because `local["status"] = "new"` modifies only the new outer dict. `result["status"]` is `"new"`. Deep copying or recreating child structures is needed for full independence.

### Exercise 8 — Function Returning an Internal Reference

~~~python
def get_all(state):
    return state["values"]

state = {"values": [1, 2]}
result = get_all(state)
result.append(3)
print(state["values"])
~~~

**Solution guide:** Prints `[1, 2, 3]`. Instead of returning a copy, the function returns the list inside `state` directly. The caller can mutate internal state through the returned reference.

**Follow-up question:** Changing it to `return list(state["values"])` prevents the caller's `append(3)` from mutating the original list; however, if the list holds mutable records, child items can still be shared.

### Exercise 9 — Mutable Default

~~~python
def remember(x, store=[]):
    store.append(x)
    return store

a = remember(1)
b = remember(2)
print(a, b, a is b)
~~~

**Solution guide:** Both `a` and `b` refer to **the exact same default list**, holding `[1, 2]` after the second call. Thus both print `[1, 2]` and `a is b` is `True`. Fix by defaulting to `None` and creating a fresh list when `None`.

### Exercise 10 — Alias vs. Copy of the Original Object

~~~python
a = [1, 2]
b = a
c = a.copy()

b[0] = 8
print(a, b, c)
print(a == c, a is b)
~~~

**Solution guide:** `a` and `b` are both `[8, 2]`, while `c` is `[1, 2]`. Hence `a == c` is `False` and `a is b` is `True`. Shallow copy suffices for outer independence when elements are immutable integers.

### Exercise 11 — C Pass-by-Value

~~~c
void make_zero(int x) {
    x = 0;
}

int n = 5;
make_zero(n);
// What is n?
~~~

**Solution guide:** `n` remains 5 because parameter `x` receives a copy of the integer value. To modify `n` via a C function, pass `&n` to a pointer parameter `int*` and assign `*p = 0` when the pointer is valid.

### Exercise 12 — C++ Pass-by-Reference

~~~cpp
void make_zero(int& x) {
    x = 0;
}

int n = 5;
make_zero(n);
// What is n?
~~~

**Solution guide:** `n` becomes 0 because `int&` is a reference to the caller's integer object itself. This differs from C passing a copy of the `int` value.

### Exercise 13 — C Pointer Passed by Value

~~~c
void redirect(int *p) {
    p = NULL;
}

void write_value(int *p) {
    if (p != NULL) {
        *p = 7;
    }
}

int n = 5;
int *ptr = &n;

redirect(ptr);
write_value(ptr);
// What is n? Does ptr still point to n?
~~~

**Solution guide:** The caller's `ptr` still points to `n` because `redirect` only reassigns the local pointer copy inside the function. `write_value` modifies `n` via dereferencing, so `n = 7`. C does not become pass-by-reference simply because a function accepts `int*`.

### Exercise 14 — Java Passing Reference Values

~~~java
static void change(int[] arr) {
    arr[0] = 8;
    arr = new int[]{9};
}

int[] data = {1, 2};
change(data);
// What is data[0]? What is data.length?
~~~

**Solution guide:** `data[0]` is 8 and `data.length` stays 2. Element assignment mutates the shared array; reassigning `arr` to a new array does not alter the caller's `data` variable.

### Exercise 15 — JavaScript and `const`

~~~javascript
function update(profile) {
  profile.status = "ACTIVE";
  profile = { status: "NEW" };
}

const p = { status: "PENDING" };
update(p);
console.log(p.status);
~~~

**Solution guide:** Logs `"ACTIVE"`. Even though `p` is declared `const`, the object remains mutable; the function updates `status` on the old object and then rebinds the local parameter to a new object. The caller still references the mutated old object.

### Exercise 16 — Module Variable Changed Without Mutable Parameters

~~~python
count = 0

def next_number():
    global count
    count += 1
    return count

print(next_number(), next_number())
~~~

**Solution guide:** Prints `1 2`. The function modifies the global binding via `global`. Two calls with zero arguments observe changing state; this is not an example of pass-by-reference through parameters.

### Exercise 17 — Reading from Cache and Mutating

~~~python
cache = {"u1": {"roles": ["reader"]}}

def get_user(key):
    return cache[key]

user = get_user("u1")
user["roles"].append("admin")
print(cache["u1"]["roles"])
~~~

**Solution guide:** Prints `['reader', 'admin']`. The API directly returns a mutable object stored in the cache. If callers must not alter permissions directly, redesign update rights and access paths; a shallow copy of the outer dict **is not enough** because the `roles` list remains shared.

### Exercise 18 — Same Reference Over a Network?

A client sends JSON `{"items":[1,2]}` to a server. The server parses it and appends `3` to its list.

**Task:** Does the list in client memory automatically become `[1,2,3]`? Why?

**Solution guide:** Normally **no**. JSON is serialized into wire data and parsed into a separate object in the server's memory space. To change client state, the server must send a response/event and the client must apply an update. Do not confuse "same initial value" with "same runtime object."

### Exercise 19 — Snapshot vs. View

An API fetches the current transaction list and returns it to a caller. Two designs exist:

1. Return the cached list directly.
2. Return an independent snapshot of the records at read time.

**Task:** Which design stops callers from mutating cache contents via the return value? What costs and limits apply?

**Solution guide:** Returning a **sufficiently deep independent snapshot** prevents reverse mutation via aliases. However, copying costs time/memory proportional to data size, and snapshot/synchronization rules are needed when source data changes. A mere `list(cache_items)` isolates the outer list while leaving child records shared. A read-only view can still reflect updates from the owner, unlike a fixed point-in-time snapshot.

### Exercise 20 — Designing a Function Contract

`apply_discount(order, percent)` is used in a sales module. Team A wants it to mutate `order` in place; Team B wants it to return a new order.

**Task:** List the points that must be agreed upon to prevent bugs.

**Solution guide:** The contract must specify: type and domain of `percent`, which monetary fields are updated, whether `order` is mutated, whether nested records are mutated, whether child items are shared, monetary rounding rules, error handling, and DB transaction guarantees when persisting. You can separate into two clearly named APIs like `discounted_copy(order, p)` and `apply_discount_in_place(order, p)`, with tests verifying that the copy leaves input untouched and in-place preserves invariants.

## 19. Summary and Checklist

Remember six principles:

1. **Pass-by-value and pass-by-reference describe function-call binding semantics**, not merely whether an object can be mutated.
2. **In Python, parameters bind to the passed objects**: rebinding a name leaves the caller's name intact, yet mutating a shared object is observable outside.
3. **In C, parameters always receive values**, even pointer values; in C++, `T&` enables true references; in Java, object reference values are passed by value.
4. **Mutable/immutable differs from aliasing**: an immutable outer container can still hold mutable child data; shallow copies can still share substructures.
5. **Function contracts must declare side effects, ownership, and return scope**: this enables safe module composition.
6. **Memory spaces and system boundaries matter**: within one process objects can be shared; over JSON and networks data is transmitted and reconstructed, not shared as memory objects.

Checklist when reading and writing functions:

- [ ] Have **arguments** and **parameters** been distinguished?
- [ ] Which mechanism does this language and signature use: **pass-by-value, pass-by-reference, or object-sharing**?
- [ ] Is it clear which lines **rebind variables** and which **mutate objects**?
- [ ] Is the object **mutable**? Are there mutable children inside an immutable outer shell?
- [ ] Are there multiple **aliases** to the same object? Who holds mutation rights?
- [ ] When copying data, is it clearly a **shallow copy**, **deep copy**, view, or snapshot?
- [ ] Do default arguments accidentally create **reused mutable objects**?
- [ ] Does the function return **internal data** letting callers perform unauthorized mutations?
- [ ] Is there state outside parameters like **globals**, closures, caches, files, or DBs?
- [ ] Are network-transmitted payloads **serialized/deserialized** into distinct objects?
- [ ] Under **multithreading**, do mutations require locks/transactions or stronger immutability?
- [ ] Are **valid inputs, return values, errors, side effects, and lifetimes** documented?
- [ ] If skipping copies to optimize, have cost, aliasing, and safety been analyzed?
- [ ] Do tests verify **contents, object identity, and post-call state** where needed?
- [ ] Do modules agree on **who owns data and who may mutate it** before integration?

**Conclusion:** To understand a function call, do not ask only "by value or by reference?"—ask **what value is passed, how the parameter is bound, whether the object is mutable, how many aliases exist, and which operation actually runs**. Distinguishing those semantic layers lets you design functions with fewer unintended side effects, predict outcomes accurately, control memory and complexity, and build modules that cooperate reliably across real programs and systems.
