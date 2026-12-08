# Side Effects and Distinguishing Computation from State Updates

A function that adds two numbers can be thought of simply as: take \(a,b\), compute \(a+b\), and return the result. Yet another function that also returns \(a+b\) might simultaneously write to a log, increment a global counter, mutate a caller's list, or send a network request. Two functions yielding **the same return value** do not necessarily have **the same program behavior**.

That is why we must distinguish **computing a value** (*computation*) from **updating state** (*state update*) and **side effects** (*side effects*). This distinction determines whether a program is easy to understand, test, run concurrently, cache, retry, or port across execution environments.

In the **Programming Foundations** chapter of the COMPUTER_SCIENCE_FUNDAMENTALS module, we use logic, computation models, data structures, and Python/JavaScript examples to reason about side effects. Examples involving operating systems, files, databases, and networks show that side effects are not "evils to eradicate completely"; they are how software **acts upon the world**, but must be governed by explicit contracts.

## 1. Concepts to Keep Separate

### 1.1. Computing a Value

An ideal computation can be represented as a function:

\[
f:X\to Y,\qquad y=f(x).
\]

Examples:

\[
square(x)=x^2,\qquad
sum(a,b)=a+b.
\]

Given the same inputs and the same arithmetic semantics, the result is identical. Computing \(x^2\) does not require overwriting \(x\), sending data, or mutating a shared object. The function only needs to compute and return **a value**.

In code:

~~~python
def square(x: int) -> int:
    return x * x


assert square(4) == 16
assert square(-3) == 9
~~~

This is an example of a **pure function** in the appropriate domain of Python integers: the result is determined by its inputs and the function changes no externally observable state.

### 1.2. What Is State?

**Program state** is the set of information that can influence execution behavior at a given point. Depending on modeling granularity, state can include:

- Values of currently live variables.
- Memory contents, heap objects, and reference relationships.
- File contents, file-read cursor positions, message queues.
- Data persisted in a database or active session.
- System clock, random number generator state, session state, external service state.

At a given point, state can be described by a mapping \(\sigma\) from variable names/memory locations to values. For example:

~~~text
sigma0 = {counter: 0, name: "An"}
sigma1 = {counter: 1, name: "An"}
~~~

From \(\sigma_0\) to \(\sigma_1\), the counter value changes. **State is updated**, even though a program could return the same value as a program that did not update counter.

### 1.3. What Is a Side Effect?

In programming, a **side effect** typically refers to changes or interactions **observable outside the return value of an expression/function**, for instance:

- Assigning to a global variable or mutating a shared object.
- Modifying a mutable parameter that the caller still holds a reference to.
- Writing to a file, writing to a database, sending messages over a network.
- Printing to screen, writing logs, triggering an operating system action.
- Changing session state, counters, or a stateful random number generator.

**The scope of observation matters.** A function can create a local list, append elements, and return **a new list** without modifying the caller's existing data. At the machine-step level, it allocates and writes memory; yet at the **function interface** level, it can still be regarded as pure if its output depends only on inputs and produces no observable changes outside its result.

### 1.4. Are Computation, State Updates, and Side Effects Identical?

Not entirely:

| Concept | What it describes | Example |
| --- | --- | --- |
| Value computation | Determining a result from inputs | \(a+b\), finding max in a tuple |
| Local variable mutation | Updating internal execution state | Incrementing index i in a loop |
| Observable side effect | Change/interaction beyond the return value | Mutating caller's list, writing file, sending HTTP |
| External state dependency | Reading values not passed as parameters | Reading globals, clock, configuration |
| Pure function | Result determined by parameters with no observable side effects | Summing a tuple, returning a new object |
| Impure function | Violates at least one of the conditions above | Reading clock, incrementing global variable |

**Reading** external state is not necessarily *writing* a side effect, yet it can make a function **impure** because the same parameters can yield different results. That is why you should not equate "a function that does not modify data" with "a pure function."

## 2. Formal Model: Same Return Value, Different Final State

One way to model a computation step is:

\[
\langle C,\sigma\rangle
\longrightarrow
\langle C',\sigma'\rangle.
\]

Here \(C\) is the remaining computation and \(\sigma\) is the state; the program transitions to \(C'\) and new state \(\sigma'\).

A terminating evaluation can be written:

\[
\langle e,\sigma\rangle\Downarrow(v,\sigma'),
\]

meaning expression \(e\) in initial state \(\sigma\) produces value \(v\) and final state \(\sigma'\). An ideal computation that alters no **observable** state can be described by \(\sigma'=\sigma\) at the appropriate level of abstraction.

### 2.1. Counter Increment Example

~~~python
counter = 0


def add_with_count(a: int, b: int) -> int:
    global counter
    counter += 1
    return a + b


assert add_with_count(2, 3) == 5
assert counter == 1
assert add_with_count(2, 3) == 5
assert counter == 2
~~~

The return value remains 5 in both calls, yet after each call counter increases by 1. Recording only **return value** misses the side effect.

Abstractly represented:

\[
\langle add\_with\_count(2,3),\{counter=0\}\rangle
\Downarrow
(5,\{counter=1\}).
\]

A pure version:

~~~python
def add(a: int, b: int) -> int:
    return a + b
~~~

does not increment counter. Replacing the first function with the second preserves **addition**, while discarding **all observable behavior**.

### 2.2. Side Effects and Event Traces

For I/O, modeling only in-memory state is insufficient. Results can be modeled as:

\[
\langle e,\sigma\rangle\Downarrow(v,\sigma',\tau),
\]

where \(\tau\) is the **trace of observable events**, such as WriteFile, SendMessage, LogEvent. Two calls that both return true, where one sends an email and the other does not, are not behaviorally equivalent.

Event traces are especially valuable when analyzing operating systems, networked applications, and concurrent programs: **the order of side effects** can also matter.

### 2.3. Same Expression, Different Evaluation Order

In languages that allow side effects inside expressions, results can depend on **evaluation order**. For instance, when an operation both reads and increments a shared variable, two evaluation orders can yield different intermediate values.

Do not guess order intuitively by reading left to right. Programming languages have their own evaluation rules; some orders are specified, while some behaviors are unspecified or invalid across different languages. A safe way to reason is to **separate update operations from value computation** and make order explicit.

## 3. Pure Functions, Impure Functions, and Referential Transparency

### 3.1. Two Criteria for a Pure Function

At the defined interface level, a function is considered pure when:

1. **Output is determined by parameters and given semantics:** it does not depend on mutable global variables, clocks, external data sources, or hidden state history.
2. **No observable side effects:** it does not mutate externally existing objects, write files/DBs, or send messages as part of computing its result.

~~~python
def price_with_tax(price: int, tax_percent: int) -> int:
    return price * (100 + tax_percent) // 100


assert price_with_tax(200, 10) == 220
~~~

Assume price and tax_percent are integers in the contract; calculation rounds down using Python floor division. For real currency, you must also specify smallest units, rounding policy, currency, numeric bounds, and tax-rate changes.

A function that merely reads a global variable is not necessarily pure:

~~~python
tax_percent = 10


def current_price(price: int) -> int:
    return price * (100 + tax_percent) // 100


assert current_price(200) == 220
tax_percent = 20
assert current_price(200) == 240
~~~

Same parameter 200 yet different results. The function writes nothing externally, but **depends on hidden state**. To purify the computation, pass tax_percent explicitly as a parameter.

### 3.2. Referential Transparency

An expression is **referentially transparent** if it can be replaced by its value in the same context without changing observable behavior.

For example, if f is a pure function and f(3)=10, then the expression:

~~~text
f(3) + f(3)
~~~

can be replaced by:

~~~text
10 + 10
~~~

without losing any side effect. Yet if f writes two log lines or increments a counter twice, replacing two calls with two 10s **deletes those side effects**. If f reads a clock, the two calls need not even return the same value.

This concept explains why pure expressions are easier to reason about, optimize, cache, and reuse.

### 3.3. Deterministic Does Not Mean Pure

A function can always produce the same output and the same side effects for a given input and still be **impure**, because it logs or mutates state. Conversely, a calculation reading a random state outside its parameters is **non-deterministic with respect to parameters**, even if it writes nothing externally.

| Property | Question |
| --- | --- |
| Deterministic in inputs | Do identical inputs under given semantics yield identical outputs? |
| Side-effect free | Are there observable changes/interactions beyond the return value? |
| Pure | Does it satisfy both parameter-dependence and no side effects? |
| Correct per spec | Does it satisfy the input–output contract and intended effects? |

**Pure does not automatically mean correct.** A pure function can compute the wrong answer; an impure function can be the right implementation of a requirement such as saving data to a database.

## 4. Variables, Assignment, Mutable and Immutable Data

A line of code often looks very simple:

~~~python
x = 5
x = 7
~~~

Yet it expresses **updating the binding of variable x**. After the second line, the value bound to x changes from 5 to 7. This differs from a mathematical expression like \(x+2\), which only describes the value of an expression.

### 4.1. Rebinding a Name Is Not Mutating an Object

In Python, assignment can **point a variable name to another object**, whereas list operations can **modify the contents of the existing object**.

~~~python
a = [1, 2]
b = a
a = [9]

assert a == [9]
assert b == [1, 2]
~~~

After `a=[9]`, name a references a new list; b still references the old list. No operation modified the old list's contents.

Conversely:

~~~python
a = [1, 2]
b = a
a.append(9)

assert a == [1, 2, 9]
assert b == [1, 2, 9]
assert a is b
~~~

Here both names reference **one mutable object**; `append` mutates its contents. Anyone observing via b sees the change too.

### 4.2. Immutable Objects Do Not Mean No State

Values such as int, str, and tuple in Python are immutable under their respective rules: an object's contents cannot be directly altered after creation. Yet a variable can still **be rebound to another value**:

~~~python
name = "An"
name = name + " Nhiên"

assert name == "An Nhiên"
~~~

We did not modify characters of the original string in place; the variable name was rebound to a new string. The distinction is **immutability of object contents** versus **mutability of a name binding or outer structure**.

A tuple can also contain a reference to a mutable list. The tuple itself does not change which references occupy its slots, yet the referenced list's contents can still change:

~~~python
t = ([1, 2],)
t[0].append(3)
assert t == ([1, 2, 3],)
~~~

Thus, "using a tuple" does not automatically guarantee the whole object graph has *deep immutability*.

### 4.3. Shallow Copy and Deep Copy

~~~python
original = [[1], [2]]
shallow = original.copy()

shallow[0].append(9)

assert original == [[1, 9], [2]]
assert shallow == [[1, 9], [2]]
assert shallow is not original
assert shallow[0] is original[0]
~~~

Shallow copying creates only a new outer container; **nested elements can still be shared**. If deeper independence is required, `copy.deepcopy` can be used for suitable structures, though it carries cost and limitations with resources, custom objects, or special reference relationships.

It is usually better to define **precisely which objects are allowed to mutate**, and design APIs and types accordingly, rather than copying everything in every situation.

## 5. Side Effects Through Parameters and Aliasing

A common hazard is a function **mutating an object received via a parameter** without the caller realizing it.

### 5.1. A Function That Looks Like a Computation Yet Mutates Its Input

~~~python
def add_item_bad(items: list[str], item: str) -> list[str]:
    items.append(item)
    return items


cart = ["book"]
new_cart = add_item_bad(cart, "pen")

assert new_cart == ["book", "pen"]
assert cart == ["book", "pen"]  # original cart was mutated too.
assert new_cart is cart
~~~

A contract that returns a list easily misleads the caller into thinking they got an independent value. Yet in this implementation, **items and cart point to the same list**. The mutation is observable through every reference to that object.

If the function is designed to **update the cart in place**, its name and documentation should say so clearly, e.g. `append_item_in_place`. If it is a function **computing the list after adding**, we can return a new result:

~~~python
def add_item_pure(items: tuple[str, ...], item: str) -> tuple[str, ...]:
    return items + (item,)


cart = ("book",)
new_cart = add_item_pure(cart, "pen")

assert cart == ("book",)
assert new_cart == ("book", "pen")
~~~

The second function takes a tuple of immutable strings and produces a new tuple. Within this domain, no shared object is mutated; the formulation fits mathematical reasoning cleanly. For structures holding mutable objects, check **immutability of inner elements**.

### 5.2. Protecting Inputs by Intentional Copying

If the API must accept a list, it can build a new copy:

~~~python
def add_item_copy(items: list[str], item: str) -> list[str]:
    result = items.copy()
    result.append(item)
    return result


before = ["book"]
after = add_item_copy(before, "pen")

assert before == ["book"]
assert after == ["book", "pen"]
assert after is not before
~~~

This function does not mutate the input list. **However**, shallow copying does not guarantee independence if list elements are mutable objects such as dicts. Keeping or breaking shared inner references must match the contract.

### 5.3. Two API Styles with Different Goals

| API | Behavior | Characteristics |
| --- | --- | --- |
| `append_in_place(items, x)` | Mutates caller's items | Fewer allocations, but has a side effect that must be documented |
| `with_appended(items, x)` | Returns a new collection | Easier to reason about, may require extra memory |
| `sort_in_place(items)` | Reorders the passed-in data itself | Changes order observable via other references |
| `sorted_copy(items)` | Creates a new sorted copy | Leaves input collection unchanged |

**There is no absolute rule** that returning a copy is always better. For large datasets, repeated copying can be prohibitively expensive. What matters is **clarity about object ownership, mutability, and side effects**.

## 6. JavaScript: `const`, Objects, Arrays, and Side Effects

In JavaScript, a variable declared with `const` **cannot be reassigned**, yet the contents of the referenced object/array can still be mutated.

~~~javascript
const items = ["book"];
items.push("pen");

console.assert(items.length === 2);

// Cannot rebind the name items to another array:
// items = [];
~~~

Therefore, **`const` does not mean an immutable object**. Immutability of a structure depends on usage and appropriate protection mechanisms.

### 6.1. Methods That Mutate the Receiver Object

~~~javascript
const a = [3, 1, 2];
const b = a;

a.sort((x, y) => x - y);

console.assert(a.join(",") === "1,2,3");
console.assert(b.join(",") === "1,2,3");
console.assert(a === b);
~~~

`sort` here sorts **array a itself**; b shares the reference and observes the new order. For numbers, a comparator avoids JavaScript's default lexicographical string sort.

To separate the data:

~~~javascript
const original = [3, 1, 2];
const copy = [...original];
copy.sort((x, y) => x - y);

console.assert(original.join(",") === "3,1,2");
console.assert(copy.join(",") === "1,2,3");
~~~

Spread syntax creates a **shallow** copy, similar to copying the outer container. Nested objects inside can still be shared.

### 6.2. `map` Does Not Guarantee a Pure Callback

~~~javascript
let totalCalls = 0;

const values = [1, 2, 3];
const mapped = values.map(x => {
  totalCalls += 1;
  return x * 2;
});

console.assert(mapped.join(",") === "2,4,6");
console.assert(totalCalls === 3);
~~~

**`map` creates a new result array**, yet the callback can cause side effects by updating `totalCalls`. Simply using `map` does not make the whole snippet pure.

Pure callback version:

~~~javascript
const doubled = [1, 2, 3].map(x => x * 2);
console.assert(doubled.join(",") === "2,4,6");
~~~

A pure expression style aids reasoning about results, while performance still depends on the implementation and result-array allocation cost.

### 6.3. `Object.freeze` Is Not Deep Freezing

~~~javascript
const user = Object.freeze({
  name: "An",
  settings: { theme: "light" }
});

user.settings.theme = "dark";
console.assert(user.settings.theme === "dark");
~~~

`Object.freeze` only freezes **direct properties** of the passed object; nested objects are not automatically frozen. Deep immutability requires additional mechanisms or conventions.

### 6.4. Avoid Mixing Return Values and State Mutations

~~~javascript
function incrementCounter(state) {
  state.counter += 1;
  return state.counter;
}

const state = { counter: 0 };
console.assert(incrementCounter(state) === 1);
console.assert(state.counter === 1);
~~~

An alternative separating computation from mutating the object:

~~~javascript
function nextCounter(state) {
  return { ...state, counter: state.counter + 1 };
}

const initial = { counter: 0 };
const next = nextCounter(initial);

console.assert(initial.counter === 0);
console.assert(next.counter === 1);
~~~

Object spread creates a shallow copy, so take care with deeply nested fields or objects with getters/setters, prototypes, and special properties. The goal here is illustrating a **return new state** contract rather than **mutate existing state**, not claiming spread is always a complete copy mechanism.

## 7. Is a Loop Using Local Variables a Side Effect?

An important question: "Can an algorithm that increments i in a loop still be considered a pure computation?" The answer depends on **the observation boundary**.

~~~python
def sum_values(values: tuple[int, ...]) -> int:
    total = 0
    for value in values:
        total += value
    return total


assert sum_values((2, 3, 5)) == 10
~~~

Inside the function, `total` **changes on every iteration**. Yet the function does not modify `values`, uses no global state, and creates no externally observable side effect. With integer inputs and normal Python semantics, it is **pure at the function-interface level**.

This explains why **imperative programming** and **pure functions** are not mutually exclusive: a function may use local assignments to implement a computation, as long as those updates are not exposed externally through shared state or behavior beyond the return value.

### 7.1. Two Ways to Compute the Same Value

~~~python
def sum_by_loop(values: tuple[int, ...]) -> int:
    acc = 0
    for x in values:
        acc += x
    return acc


def sum_by_recursion(values: tuple[int, ...]) -> int:
    if not values:
        return 0
    return values[0] + sum_by_recursion(values[1:])
~~~

Both can yield the same sum on inputs small enough for the recursive version to run, yet they differ in **execution cost**:

- The loop version uses constant auxiliary memory for the accumulator in the usual model, ignoring integer bit-width.
- The recursive version on tuples slices `values[1:]`, creating a new tuple at every level; it can take **quadratic time** due to total copy length, plus call-stack space growing with element count.
- For long sequences, Python enforces a recursion depth limit, so the recursive version is not guaranteed to finish normally for every memory-supported size.

**Pure does not automatically mean fast.** State design and algorithm choice must still account for complexity and runtime limits.

### 7.2. Local Updates vs. External State

We can divide observation boundaries into layers:

~~~text
[Operations inside function]
    |-- local variables i, acc
    |-- newly created objects used strictly internally
    v
[Function output]
    |-- return value
    |-- were any parameters mutated?
    v
[Process state]
    |-- globals, shared caches, file handles
    v
[External world]
    |-- files, databases, network, users
~~~

An operation may be a **state update** at the machine level yet not an **observable side effect** at the function interface. When designing an API, specify the observation level the contract guarantees.

## 8. Side Effects via Mutable Default Parameters in Python

A classic bug is using a mutable object as a **parameter default value**:

~~~python
def collect_bad(item: str, collected: list[str] = []) -> list[str]:
    collected.append(item)
    return collected


first = collect_bad("A")
second = collect_bad("B")

assert first == ["A", "B"]
assert second == ["A", "B"]
assert first is second
~~~

In Python, default expressions are evaluated when **the function is defined**, not creating a new list on each call. Hence one list is reused across multiple calls that omit `collected`.

This is a form of **hidden mutable state**, causing later calls to depend on earlier ones. Safe way when each call should start with a fresh list:

~~~python
def collect_explicit(
    item: str, collected: list[str] | None = None
) -> list[str]:
    if collected is None:
        collected = []
    collected.append(item)
    return collected


first = collect_explicit("A")
second = collect_explicit("B")

assert first == ["A"]
assert second == ["B"]
assert first is not second
~~~

However, if the caller explicitly passes a list, this function **still mutates that list**. Mutating parameters can be intentional, but must be stated in the contract. If you want the function never to mutate the caller's list, copy or return a new structure, e.g.:

~~~python
def collect_without_mutation(
    item: str, collected: tuple[str, ...] = ()
) -> tuple[str, ...]:
    return collected + (item,)


assert collect_without_mutation("A") == ("A",)
assert collect_without_mutation("B") == ("B",)
~~~

An immutable default like `()` cannot be mutated directly. This shows how data-structure choices determine risks around shared state and side effects.

## 9. Expressing State Updates as Explicit Computations

Sometimes business logic **must update state**, such as decrementing inventory, transitioning an order to a new status, or incrementing a view count. We can still split it into:

1. **Computing the next state** from current state and event.
2. **Writing the next state** to storage.

The first step can be a **pure function**:

\[
transition:S\times Event\to Result(S,Error).
\]

It does not need to mutate a database; it simply returns the new state or an error. The second step is the operation **with side effects**, as it writes state where other components can observe it.

### 9.1. Example: Order State Transition

A simple order has three statuses: PENDING, PAID, and CANCELLED. Rules:

- From PENDING, event PAY transitions to PAID.
- From PENDING, event CANCEL transitions to CANCELLED.
- PAID and CANCELLED are terminal states with respect to these two events.
- Any unlisted transition is rejected.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Order:
    order_id: str
    status: str


def transition(order: Order, event: str) -> Order:
    if order.status == "PENDING" and event == "PAY":
        return Order(order.order_id, "PAID")

    if order.status == "PENDING" and event == "CANCEL":
        return Order(order.order_id, "CANCELLED")

    raise ValueError("Invalid state transition")


initial = Order("ord-17", "PENDING")
paid = transition(initial, "PAY")

assert initial.status == "PENDING"
assert paid.status == "PAID"
assert paid.order_id == initial.order_id
~~~

With `order_id` and `status` as immutable strings, a frozen dataclass prevents directly mutating `Order` fields. `transition` depends solely on its two parameters, returns a new `Order`, and writes nothing to a DB. It **computes the result of a state transition**, without performing durable persistence.

To persist the order:

~~~text
old = storage.load(order_id)              # Read I/O effect
new = transition(old, "PAY")               # Pure state computation
storage.compare_and_save(old.version, new) # Write I/O effect
~~~

This is **architectural pseudocode**, not a complete Python API. The write step must check version or use appropriate transactions/locks to prevent lost updates under concurrent requests.

### 9.2. Computing Decisions Without Immediately Emitting Effects

A variant returns **effect intents** (commands) alongside the new state:

\[
decide:S\times Event\to (S',Commands).
\]

For instance, when transitioning an order to PAID, the function can return:

~~~text
NewState: status = PAID

Commands:
  - SaveOrder(order_id, PAID)
  - PublishEvent(OrderPaid(order_id))
~~~

The decision function builds only **data describing** desired effects; another layer executes SaveOrder and PublishEvent. This design lets you test "when PAY happens, should it save and publish?" without actually writing to a DB or sending messages.

However, **returning commands as data does not automatically guarantee commands execute exactly once**. When executing commands, you must address partial failures, retries, consistency, transactions, and idempotency.

### 9.3. Transition Functions and State Machines

Modeling with `transition` links introductory programming to **state transition systems** and **program correctness**. If \(s\) is a valid state, e is an allowed event, and \(s'=transition(s,e)\), we can prove a business invariant:

\[
I(s)\land Allowed(s,e)
\implies I(s').
\]

For instance, if Order always holds a status from a fixed set and never transitions from CANCELLED back to PAID, those properties can be proved on the pure function. When moving to real storage, add proof that **writes do not break the invariant under concurrency or failure**.

## 10. I/O, Files, Databases, and Networks: Side Effects Cannot Pretend to Be Pure Computations

A useful program normally needs to read input, display output, persist information, or communicate with other components. These are activities at **the boundary between the program and its environment**.

### 10.1. Reading and Writing Files

~~~python
def compute_report(values: tuple[int, ...]) -> str:
    total = sum(values)
    return f"Total: {total}\n"


def save_report(path: str, report: str) -> None:
    with open(path, "w", encoding="utf-8") as file:
        file.write(report)
~~~

`compute_report` turns input into a string without writing anything. `save_report` **writes a file** at `path`—an intentional side effect. It can fail due to permissions, disk space, path errors, or hardware failures.

**Separating computation from I/O** lets you test formatting logic without real files:

~~~python
assert compute_report((2, 3, 5)) == "Total: 10\n"
~~~

When testing `save_report`, use a temporary test environment and inspect the written file. Never assume a successful `file.write` means data is **durable on physical media**: buffering, flushing/syncing, and device status are additional OS-level concerns.

### 10.2. Reading a File Also Makes a Function Impure

~~~python
def read_configuration(path: str) -> str:
    with open(path, "r", encoding="utf-8") as file:
        return file.read()
~~~

This function does not modify the file, yet its result depends on **the file's current contents**, not only the path. The same path at two times can return two different strings. Therefore it is **impure with respect to parameter `path`**, even without an explicit write.

Distinguish two questions:

- **Reading external state:** can make the output undetermined by parameters alone.
- **Writing external state:** creates a side effect changing the outside world or device.

In some effect models, reads are also classified as **effects** because they interact with the environment. Terminology varies slightly, so state clearly whether you mean **side effect** or more broadly **effect/dependency**.

### 10.3. Databases and Transaction Boundaries

Suppose an application transfers 10 units from account A to B:

~~~text
read(A.balance)
read(B.balance)
A.balance = A.balance - 10
B.balance = B.balance + 10
commit
~~~

Computing the new balances is simple, yet **writing both values** is a side effect with business significance. If A is written and an error happens before writing B, the total balance can become wrong. Under concurrent transactions, two requests can read the same balance and overwrite each other if uncontrolled.

A pure function can compute the transfer:

~~~python
def transfer_balances(
    from_balance: int,
    to_balance: int,
    amount: int,
) -> tuple[int, int]:
    if amount <= 0 or from_balance < amount:
        raise ValueError("Invalid amount or insufficient balance")
    return from_balance - amount, to_balance + amount


assert transfer_balances(100, 30, 10) == (90, 40)
~~~

With non-negative integers representing **the smallest currency unit** and no overflow, the function preserves:

\[
from'+to'=from+to.
\]

Yet a real transaction must also verify currency, authorization, limits, fees, audit history, and consistency. An **atomic transaction** and suitable conditional updates in the database are needed to apply the transfer safely.

**A pure function computing balances right does not automatically ensure the DB updates right.** Those are two distinct layers of responsibility.

### 10.4. Networks and the Implications of Retries

Sending an HTTP request, sending an email, or publishing to a message queue is a side effect visible to another system. If the function is called **twice**, the receiver might process it **twice**, unlike calling a pure addition function twice.

Example:

~~~text
send_payment(order_id, amount)
# Network drops response.
send_payment(order_id, amount)  # Retry
~~~

After the first call, the application **cannot be sure** whether the receiver processed it. Retrying without idempotency can create two payments. An explicit retry contract is needed, such as an **idempotency key**, transaction status lookup, saving processed results, or a consistent coordination mechanism.

An **idempotent** action satisfies the conceptual property:

\[
F(F(s))=F(s)
\]

where F is the operation on observable state within the considered scope. Even when final data state matches, two calls could still emit **two log records or two notifications** if those effects are not covered by the same policy. Therefore define **the scope of effects that must be idempotent**.

### 10.5. Logging Is Also a Side Effect

~~~python
def calculate_with_log(a: int, b: int) -> int:
    result = a + b
    print(f"Computed {result}")
    return result
~~~

A `print` line alters the output stream. It can break snapshot tests, affect performance, and leak data if sensitive info is printed. Never treat logs as "not counting" in the observation contract.

On the other hand, logging is essential for operating systems; the right approach is **keeping logging in layers responsible for side effects** and ensuring contents never leak sensitive data, rather than eliminating all logs.

## 11. Clocks, Randomness, and Configuration: Hidden Function Dependencies

Not all sources of impurity write data. A function can **only read** yet still change output because of the environment.

### 11.1. Clock Dependency

~~~python
from datetime import datetime, timezone


def greeting_now() -> str:
    hour = datetime.now(timezone.utc).hour
    return "Good morning" if hour < 12 else "Good afternoon"
~~~

The same call `greeting_now()` can return different results depending on UTC time. To test decision logic easily, pass hour as a parameter:

~~~python
def greeting_by_hour(hour: int) -> str:
    if not 0 <= hour <= 23:
        raise ValueError("Hour must be from 0 to 23")
    return "Good morning" if hour < 12 else "Good afternoon"


assert greeting_by_hour(9) == "Good morning"
assert greeting_by_hour(18) == "Good afternoon"
~~~

The application layer **reads the clock** and passes the value to the pure function. Thus calculation logic is easy to test without changing the system clock.

### 11.2. Random Numbers

~~~python
import random


def random_discount() -> int:
    return random.choice([0, 5, 10])
~~~

The function writes no files, yet its result depends on RNG state rather than solely the fixed list of choices. You can design a **pure function taking a pre-drawn choice**:

~~~python
def discount_for_draw(draw: int) -> int:
    discounts = (0, 5, 10)
    if not 0 <= draw < len(discounts):
        raise ValueError("draw is out of range")
    return discounts[draw]


assert discount_for_draw(2) == 10
~~~

The randomness layer selects `draw`; the discount-decision layer is pure computation. If security guarantees are required, use a **cryptographically secure random source**, not ordinary `random`.

### 11.3. Configuration and Environment Variables

~~~python
import os


def service_url() -> str | None:
    return os.getenv("SERVICE_URL")
~~~

The same call can return different values when environment variables change between runs or across deployment environments. Reading configuration at one boundary, validating it, and **passing configuration as parameters** reduces hidden dependencies.

Still, a function pure with respect to a configuration parameter can still receive **invalid configuration**; precondition checks and error policies are still needed. Purity does not replace input validation.

### 11.4. Reading State from a DB Is Not a Pure Operation

A function fetching current balance:

~~~text
get_balance(account_id)
~~~

can return different numbers over time because other transactions updated the account. It might only "read" at the API level yet lacks referential transparency in `account_id`. Unconditional caching or skipping a call can serve **stale data**.

To cache safely, specify data versioning, TTL, refresh rules, and required consistency. **Memoization** is naturally safe for pure functions; for functions reading volatile state, it requires an explicit cache policy.

## 12. Shared State, Concurrency, and Race Conditions

When multiple tasks concurrently access and mutate a shared state region, a program can produce different results depending on **step interleaving**. This is a major issue for globals, shared caches, shared memory, job queues, and databases.

### 12.1. Why `counter += 1` Is Not Guaranteed Atomic

Incrementing a counter conceptually consists of:

~~~text
old = READ counter
new = old + 1
WRITE counter = new
~~~

Suppose counter starts at 0. Two threads both increment, under one schedule:

~~~text
Thread A: READ counter -> 0
Thread B: READ counter -> 0
Thread A: compute 0 + 1 -> 1
Thread B: compute 0 + 1 -> 1
Thread A: WRITE counter = 1
Thread B: WRITE counter = 1
~~~

Both tried to increment once, yet the final value is 1 instead of 2. This is a **lost update**, a type of race condition. Never assume a short-looking assignment executes as an atomic step on every runtime.

### 12.2. Protecting Update Regions

One multithreaded solution uses a **synchronization lock** around the read–modify–write block:

~~~python
import threading

counter = 0
counter_lock = threading.Lock()


def increment_safely() -> int:
    global counter
    with counter_lock:
        counter += 1
        return counter
~~~

This example illustrates protecting `counter` among threads **sharing the exact same `counter_lock` within one process**. It does not protect updates to the same data from **multiple independent processes** or multiple servers. For DB data, use transactions, atomic updates, locks, or DBMS concurrency mechanisms.

Locks solve one class of race conditions while introducing risks: **deadlocks**, lock contention, and reduced parallelism. Do not treat locks as a universal cure-all for state bugs.

### 12.3. Immutable State Reduces Some Risks Without Eliminating Concurrency Issues

When multiple threads **read** an unmodified immutable structure, reading is easier to reason about because no task changes its contents. Yet concurrency issues can still exist in:

- Selecting the **latest state version**.
- Ordering multiple applied events.
- Writing the new state to the DB.
- Synchronizing queues and external side effects.
- Merge rules when two actors derive new states from the same old version.

For example, if two requests both read balance 100 and each computes a new balance of 90, both pure computations are right individually, yet writing both results will not subtract 20 total. You need **version checks or transactions**, not merely turning calculation functions pure.

### 12.4. Consistency of a Snapshot

A graph traversal or table-processing algorithm normally assumes **inputs do not change while running**. If data mutates mid-run, results may correspond to no valid state at all.

Common designs:

- Take a **snapshot** of the data and run the computation on that snapshot.
- Use **immutable/persistent data structures** to retain multiple versions.
- Use locks or transactions over the necessary scope.
- Design algorithms tolerant of concurrent modification with an explicit specification.

**Data immutability does not replace scheduling and transaction invariants.** You must prove both computation logic and how updates are executed.

## 13. Side Effects in Correctness Proofs

A proper specification does not describe only return values. When a program has side effects, **postconditions** must also describe post-execution state.

### 13.1. Pre–Post Specifications via Hoare Triples

A Hoare triple for partial correctness has the form:

\[
\{P\}\ C\ \{Q\}.
\]

Example incrementing a counter in an overflow-free integer model:

\[
\{counter=k\}
\quad counter:=counter+1
\quad\{counter=k+1\}.
\]

For a local assignment, k can be the old value of the variable. If counter is shared, you must specify **whether other tasks can interleave**; sequential proofs alone are insufficient for concurrent programs.

### 13.2. Business Invariants During Updates

For the pure money transfer in Section 10, an arithmetic invariant is:

\[
a'+b'=a+b.
\]

Computing \(a'=a-d\), \(b'=b+d\) conserves the sum. Yet when **saving to a DB**, you must guarantee both changes are written consistently; writing only one side violates the stored-data invariant.

The proof can be factored into layers:

1. **Correct computation:** transition function returns a new state satisfying preconditions.
2. **Correct application:** write mechanism applies the new state atomically or changes nothing on failure per policy.
3. **Correct concurrency:** no other request invalidates the precondition between check and update.

Layer-1 proofs are usually straightforward with pure functions; layer-2 and layer-3 proofs belong to transactions and concurrency control.

### 13.3. Side Effects Can Expand Postconditions

Suppose `send_receipt` returns true yet **fails to send an email**, even though the specification requires sending a receipt. If tests check only the `True` return value, they miss the bug.

A better specification:

~~~text
Preconditions:
    Order is paid
    Recipient email is valid

Success postconditions:
    System has requested sending receipt for order_id
    Returns appropriate status code

Failure postconditions:
    Returns structured error
    Retry/idempotency policy is defined
~~~

Do not conflate "enqueued to queue" with "user received email" if the system only has evidence of the first step. **Side effects have different commitment levels**: command created, sent, accepted, processed, durably committed.

### 13.4. Termination and Failures Must Also Be Considered

A pure computation can fail to terminate, raise an exception, or exhaust resources. "No side effects" **does not automatically guarantee termination or total correctness**.

An I/O operation can time out; **whether data was written or not** may remain unknown, especially if the response was lost. Thus distinguish:

- **Partial correctness:** if it completes normally, outputs and state satisfy postconditions.
- **Termination:** is completion guaranteed under the stated assumptions?
- **Committed effects:** how far has the external world changed, and is safe retry possible?

These concepts connect program logic with resilient service and system design.

## 14. Testing Pure Functions vs. Impure Functions

### 14.1. Pure Functions Are Easy to Test by Input–Output

~~~python
def total_price(prices: tuple[int, ...]) -> int:
    if any(price < 0 for price in prices):
        raise ValueError("Prices must be non-negative")
    return sum(prices)


assert total_price(()) == 0
assert total_price((100, 200, 300)) == 600
~~~

Under this integer model and contract, tests simply pass inputs and assert outputs. No DB, network, or clock is needed.

You can test **properties** instead of just a few examples:

\[
total\_price(x\mathbin{+\!\!+}y)
=total\_price(x)+total\_price(y)
\]

for non-negative price tuples \(x,y\), where \(+\!\!+\) denotes tuple concatenation. This is an additive property proved from the definition of sum, useful for testing over automatically generated inputs.

### 14.2. Impure Functions Require Checking State or Event Traces

~~~python
class FakeStorage:
    def __init__(self) -> None:
        self.saved: list[tuple[str, str]] = []

    def save_status(self, order_id: str, status: str) -> None:
        self.saved.append((order_id, status))


def mark_order_paid(storage: FakeStorage, order_id: str) -> None:
    storage.save_status(order_id, "PAID")


fake = FakeStorage()
mark_order_paid(fake, "ord-17")

assert fake.saved == [("ord-17", "PAID")]
~~~

In tests, **FakeStorage** records calls, confirming the program requested a status save. However, a fake **does not prove** a real DBMS enforces atomicity, handles network faults, checks permissions, or persists durably. You also need **integration tests** and contract verification for real adapters.

### 14.3. Injecting Dependencies Instead of Accessing Globals

A function needing the current time can accept a time value or provider:

~~~python
from datetime import datetime, timezone


def expired(expires_at: datetime, now: datetime) -> bool:
    return now >= expires_at


deadline = datetime(2026, 12, 1, tzinfo=timezone.utc)
before = datetime(2026, 11, 30, tzinfo=timezone.utc)
after = datetime(2026, 12, 2, tzinfo=timezone.utc)

assert expired(deadline, before) is False
assert expired(deadline, after) is True
~~~

The caller is responsible for **reading the clock** and passing `now`. The comparison function can be tested without waiting for real wall-clock time. One requirement is that passed timestamps be validly comparable, e.g., sharing timezone conventions.

**Dependency injection** here does not necessarily require a framework. An explicit function parameter can be completely sufficient.

### 14.4. Tests Must Also Verify Negative Side Effects

A correct program may be required **not to do** something on error. For instance, when an order status is invalid, it must not write to the DB. Tests should check:

~~~text
Given: Order(status="CANCELLED")
When:  Event("PAY")
Then:  returns InvalidTransition error
And:   storage.save_status was NOT called
~~~

If tests check only that an error was returned while code already wrote state before detecting the error, a dangerous side effect goes unnoticed.

### 14.5. Single-Threaded Output Tests Are Not Enough for Shared State

A test suite calling a function sequentially in a fixed order may pass, while in production two concurrent tasks cause a race condition. Consider **multithreaded tests**, load tests, interleaving modeling, step-by-step fault injection, and transaction verification.

Pure programming can **shrink the surface area of shared state** to verify, yet does not eliminate issues at I/O and concurrency boundaries.

## 15. The "Functional Core, Imperative Shell" Architecture

A useful program organization pattern is a **pure computation core (functional core)** paired with an **execution shell with side effects (imperative shell)**.

~~~text
HTTP / file / message
        |
        v
Read data and validate format
        |
        v
  Functional Core
  - check business rules
  - compute result, new state
  - decide list of commands to execute
        |
        v
  Imperative Shell
  - write DB / file
  - call APIs
  - publish events
  - write logs / metrics
        |
        v
Structured response to caller
~~~

This is a **design principle**, not a requirement to use a functional programming language. Python, JavaScript, Java, C++, and many other languages can separate layers this way.

### 15.1. An Inventory-Decrement Workflow

Suppose a request purchases `quantity` units of a product with current inventory `available`. Computation part:

~~~python
def remaining_stock(available: int, quantity: int) -> int:
    if available < 0 or quantity <= 0:
        raise ValueError("Invalid quantity data")
    if quantity > available:
        raise ValueError("Insufficient stock")
    return available - quantity


assert remaining_stock(10, 3) == 7
~~~

This is a pure function: it does not mutate stock, only computes remaining count. The execution shell can:

~~~text
1. Authenticate permissions and receive request.
2. Read current version of stock from DB.
3. Call remaining_stock(current, requested).
4. Write new stock **conditioned on version still matching**.
5. If write succeeds, issue result/receipt.
6. If version conflict, return conflict or retry
   using freshly read state.
~~~

If you only "read 10, compute 7, write 7" without concurrency control, two requests buying 3 units each can both write 7, when 6 total should be subtracted leaving 4. **A pure calculation function does not solve lost updates.** Transactions or conditional DB updates are still required.

### 15.2. Advantages and Limitations

**Advantages:**

- Business rules have few environment dependencies, making data-driven unit testing easy.
- Side-effect regions are localized and easy to audit, log, and authorize.
- Computations can be reused across batch jobs, APIs, and simulations.
- Easier to write state verification rules using invariants.
- Reduces risk of accidentally repeating a write when merely recomputing a value.

**Limitations:**

- Some workflows require large data streams, streaming, or continuous I/O; boundaries must be designed to avoid loading everything into RAM.
- Copying large state can consume significant memory and CPU; persistent data structures, copy-on-write, or clear ownership may be needed.
- Decision computation and writes still need mechanisms for **conflicts, errors, and atomicity**.
- Not everything can be completely "purified": reading from and acting on the world always require actual interaction points.

Good organization **places side effects in well-defined, controlled locations**, rather than pretending they do not exist.

## 16. Cost and Trade-Offs: Purity Is Not the Only Optimization Axis

Advice like "always copy to avoid mutating" makes small-data code clear, yet is not a universal performance rule for every problem.

### 16.1. Copying an Entire Array on Every Update

Suppose an array has n elements. Copying the whole array to change one slot generally takes \(O(n)\) new elements; mutating a single valid slot directly in a random-access array takes \(O(1)\) operations in the RAM model.

~~~python
def set_copy(values: list[int], index: int, value: int) -> list[int]:
    result = values.copy()
    result[index] = value
    return result


def set_in_place(values: list[int], index: int, value: int) -> None:
    values[index] = value
~~~

Both can be right under **two different API contracts**. The first preserves the caller's list at the cost of allocation/copy time and space; the second allocates less while causing a side effect through its parameter. Neither is universally optimal without knowing data size, update frequency, and state-sharing needs.

### 16.2. Persistent Data Structures and Structural Sharing

A **persistent** data structure preserves old versions after creating a new version. It can **share unchanged branches** rather than copying the entire dataset. For instance, a balanced tree updating along a root-to-leaf path only allocates new nodes along that path while reusing the remaining subtrees.

This reduces cost compared to full copying while adding implementation complexity and version-management overhead. Furthermore, "persistent" in data structures means **preserving versions**, not "durably saved on disk" in storage systems.

### 16.3. Caching and Optimizing Pure Expressions

If a pure function is expensive, **memoization** can reuse results for prior inputs:

~~~python
from functools import lru_cache


@lru_cache(maxsize=128)
def expensive_math(n: int) -> int:
    return n * n + 2 * n + 1


assert expensive_math(10) == 121
~~~

The cache itself holds internal state and calls alter cache statistics/order; however, at the **arithmetic output boundary** of the cached function, values stay consistent with inputs. When analyzing full observable effects such as RAM usage or cache metrics, the cache layer must still be accounted for.

Never apply unconditional memoization to functions reading current prices, DB balances, permissions, or clocks. External values can change over time; caches require versioning, TTLs, or explicit invalidation.

### 16.4. Computational Complexity and I/O Complexity Differ

A pure function can take \(O(n^2)\) time; a simple DB write can take milliseconds or fail over the network. Big-O operation counts **do not replace** measuring I/O, allocations, concurrency, and real latency.

For critical applications, evaluate **correctness**, **latency**, **memory**, **safe retryability**, **consistency**, and **observability**, rather than optimizing solely for fewer mutation statements.

## 17. Indirect Side Effects: Callbacks, Generators, Exceptions, and Lifecycles

Not every side effect is visible as an assignment inside the function you are reading. A function may **invoke someone else's code**, return a generator that runs later, or manage resources with their own lifecycle.

### 17.1. Callbacks Can Break the Purity of the Enclosing Function

~~~python
def transform(values: tuple[int, ...], operation) -> tuple[int, ...]:
    return tuple(operation(value) for value in values)


assert transform((1, 2, 3), lambda x: x * 2) == (2, 4, 6)
~~~

If the `operation` callback is pure, `transform` can be considered pure on the appropriate domain. Yet if the callback modifies a global or writes a file, `transform` **inherits side effects when calling the callback**.

~~~python
seen = []


def observe_then_double(x: int) -> int:
    seen.append(x)
    return x * 2


result = transform((1, 2), observe_then_double)
assert result == (2, 4)
assert seen == [1, 2]
~~~

Looking only at `transform`'s body is not enough to conclude it is pure; examine **the contracts and behavior of called functions**.

This is why some languages/libraries design **effect types**, mutability annotations, or capability restrictions on callbacks to represent possible effects at the type level. Not every language provides such a system.

### 17.2. Generators Can Defer Side Effects

~~~python
observed = []


def generate_numbers():
    observed.append("start")
    yield 1
    observed.append("continue")
    yield 2


g = generate_numbers()
assert observed == []            # Generator body has not run yet.
assert next(g) == 1
assert observed == ["start"]
assert next(g) == 2
assert observed == ["start", "continue"]
~~~

`generate_numbers` returns a **generator object** without executing most of its body at call time. Side effects happen when the generator is **driven via `next` or a loop**. This is crucial for lazy evaluation, iterators, streams, and data pipelines: effects can occur **later than where the expression was created**.

Code reviews should ask not only **where the iterator was created**, but also **when it is consumed, how many times, and whether it might stop mid-way**.

### 17.3. Are Exceptions Side Effects?

Raising an exception may not mutate an external variable, yet it **alters observable control flow**: the function does not return normally and transfers control to an error handler. In many effect systems, **exceptions are modeled as a computational effect**.

Implicit exception control can be avoided with tagged result types:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Success:
    value: int


@dataclass(frozen=True)
class Failure:
    reason: str


def divide_exact(a: int, b: int) -> Success | Failure:
    if b == 0:
        return Failure("DIVISION_BY_ZERO")
    if a % b != 0:
        return Failure("NOT_DIVISIBLE")
    return Success(a // b)


assert divide_exact(12, 3) == Success(4)
assert divide_exact(10, 3) == Failure("NOT_DIVISIBLE")
assert divide_exact(5, 0) == Failure("DIVISION_BY_ZERO")
~~~

The function returns an explicit value wrapping success or failure. Using `Result`/`Success`/`Failure` types can make error flows easy to trace and test, though not every exception should be turned into a return value: error-handling policy depends on severity, interface, and language.

### 17.4. Resource Acquisition and Release

Opening a file, locking a mutex, starting a transaction, or opening a network connection all involve **resource lifecycle** behavior. Even a function that merely "constructs an object" can produce effects if the constructor opens a connection, registers a callback, or logs.

Distinguish **pure data construction** from **effectful resource initialization**. Whenever a resource is opened, ensure a cleanup/release policy even when exceptions occur. Tools such as Python context managers or scoped resource management in other languages support this.

Never assume "a constructor just sets a few fields" across every library; some libraries perform I/O immediately during initialization, while others defer it until later method calls.

## 18. Design Workflow for Controlling Side Effects

When building a new function or feature, follow this sequence:

**Step 1 — State inputs and outputs.** List explicit inputs, returned outputs, and possible failure cases. Do not overlook implicit state such as time, configuration, or DB data.

**Step 2 — Identify what state exists.** Distinguish local variables, mutable objects, process state, durable storage, and external systems.

**Step 3 — List intentional side effects.** File/DB writes, event publishing, emails, cache updates, logging, mutating caller objects. If none are needed, prefer a pure input-to-output function.

**Step 4 — Draw boundaries between computation and I/O.** Put business rules, data transformations, and condition checks into environment-independent functions. Keep writes, service reads, and command execution in dedicated layers.

**Step 5 — Define ownership and mutability.** Who owns the data structure? Does the caller still use old references? Are shallow copy, deep copy, read-only views, or immutable structures needed?

**Step 6 — Choose a multi-call contract.** Is the function idempotent? Do repeated calls add extra effects? Are deduplication keys and retry policies needed?

**Step 7 — Specify effect ordering.** Must the DB be written before publishing an event? What if event publishing succeeds while the DB write fails? Are outbox, transactions, or recovery strategies needed?

**Step 8 — Consider concurrency.** Can two requests read the same stale state? What locks, compare-and-swap, optimistic concurrency, or transaction isolation levels are needed?

**Step 9 — State postconditions including effects.** On success, which states must change? On failure, which changes are forbidden or must roll back? Do not check only the return value.

**Step 10 — Design two-tier tests.** Test pure calculations with examples/properties; test the side-effect layer with suitable fakes/mocks and integration tests against real environments.

**Step 11 — Evaluate costs.** Copying data, allocating new versions, caching, locking, and transactions all have costs; choose based on n, call frequency, and memory/latency budgets.

**Step 12 — Document guarantee boundaries.** E.g., "does not mutate parameters," "returns new state," "writes DB in one transaction," "events may be redelivered," "timeout leaves server outcome unknown."

### 18.1. Short Function Contract Template

~~~text
Function: update_order(order_id, event)

Inputs:
    order_id, event
    current versioned data from storage

Pure computation:
    new_order = transition(old_order, event)

Observable effects:
    write new_order to storage
    write structured log
    optionally publish event upon successful write

Success:
    durable state matches transition rules
    return success result

Failure:
    do not report success without evidence
    state uncertain outcomes explicitly
    retry per idempotency policy

Concurrency:
    use version check / appropriate transaction

Tests:
    test all valid/invalid transitions
    test no write occurs when validation fails
    test version conflicts and retries
~~~

This contract clarifies what is **computation**, what is **state update**, and which layer owns each side effect.

## 19. Common Misconceptions

| Misconception | Why it is inaccurate | Accurate understanding |
| --- | --- | --- |
| "Returning the right value means no side effects" | It may log, mutate a list, or send an email | Check state and event traces too |
| "No assignments means a pure function" | It may read a clock, DB, or call an impure callback | Check all dependencies and observables |
| "Every assignment makes a function impure" | Local variable assignments unexposed externally are implementation details | Define observation boundaries |
| "`const` in JavaScript makes an object immutable" | `const` only prevents rebinding the variable | Object/array contents may still be mutable |
| "Python tuples guarantee deep immutability" | A tuple can hold references to mutable lists | Inspect nested structures |
| "Copying a list always gives fully independent data" | `.copy()` is usually a shallow copy | Determine required copy depth |
| "Using `map` automatically prevents side effects" | The callback passed to `map` can mutate state | Check the callback's contract |
| "Same input always giving same output guarantees purity" | The function can still write files or increment a counter | Purity requires no side effects too |
| "A function that only reads a DB is pure" | DB data can change even with identical arguments | Reading external state is an implicit dependency |
| "Pure functions are always faster" | They may copy data and increase allocations | Analyze algorithm and concrete costs |
| "Using immutable types eliminates all race conditions" | Writing the new state can still conflict | Control versioning and concurrency |
| "Locks solve all concurrency issues" | Deadlocks, contention, and DB/network effects remain | Pick mechanisms matching data scope |
| "Having a transaction means events are sent exactly once" | DB and message broker may be separate systems | Use outbox/idempotency or suitable protocols |
| "A timeout means the effect did not happen" | The response may be lost after the server processed it | Maintain unknown state and reconcile |
| "Caching is always safe if a function does not write data" | The function may read changing external values | Caching requires purity or refresh rules |
| "Side effects are always bad and must be eliminated" | DB writes, I/O, and display are software's purpose | Manage side effects at clear boundaries |
| "Exceptions are just ordinary return values" | They alter control flow and skip later statements | Define error contracts and cleanup |
| "Testing the return value suffices for update functions" | It might return true while failing to write or writing wrong state | Verify effects and final state too |

## 20. Practice Exercises and Guided Solutions

### Exercise 1 — Classifying Computation and Side Effects

Examine these operations:

~~~text
A. return a + b
B. global_count = global_count + 1
C. print("hello")
D. local_sum = local_sum + x
E. file.write("done")
F. return datetime.now()
~~~

Classify each as pure value computation, local update, side effect, or external state dependency.

**Answer:** A is pure value computation if a, b, and addition belong to the defined domain. B updates shared state, a side effect. C and E have I/O side effects. D is a local update; **D alone is not enough** to conclude the entire function is impure. F reads the clock, an environment dependency outside parameters; output can vary even without an explicit write.

### Exercise 2 — Aliasing in Python

~~~python
a = [1, 2]
b = a
b.append(3)
a = [7]
~~~

After this snippet, what do a and b hold? Which line mutates a shared object?

**Answer:** b is `[1,2,3]` and a is `[7]`. `b.append(3)` mutates the original list referenced by both a and b; `a=[7]` merely rebinds name a to a new list. Rebinding a name and mutating an object are two different actions.

### Exercise 3 — Fixing a Function Not to Mutate Its Input

~~~python
def add_tag(tags: list[str], tag: str) -> list[str]:
    tags.append(tag)
    return tags
~~~

Rewrite so it does not mutate the caller's list.

**Reference answer:**

~~~python
def add_tag_copy(tags: list[str], tag: str) -> list[str]:
    return [*tags, tag]


original = ["cs"]
result = add_tag_copy(original, "math")

assert original == ["cs"]
assert result == ["cs", "math"]
~~~

This is a shallow copy, independent enough at container level and for immutable string elements. If elements were mutable dicts, check deep-independence requirements.

### Exercise 4 — Identifying an Impure Function That Writes No State

~~~python
rate = 10

def apply_rate(amount: int) -> int:
    return amount * rate // 100
~~~

Is `apply_rate` pure with respect to parameter `amount`? How can it be improved?

**Answer:** No, because `rate` is external state that can change. If `rate` changes, the same `amount` produces different outputs. Write `def apply_rate(amount, rate)` and pass `rate` explicitly. Also specify rounding policy and value bounds in real implementations.

### Exercise 5 — Mutable Default Parameters

~~~python
def remember(x, history=[]):
    history.append(x)
    return history
~~~

What do `remember(1)` followed by `remember(2)` return? Why? How to fix?

**Answer:** The first call returns `[1]`, yet that same list is mutated further so after the second call the shared object becomes `[1,2]`. The function reuses one default list. Replace with `history=None`, creating `[]` when `history is None`; if you also want to avoid mutating caller-supplied lists, copy them or return a new tuple.

### Exercise 6 — Hidden Side Effects Inside `map`

~~~javascript
let sum = 0;
const output = [2, 3].map(x => {
  sum += x;
  return x * 2;
});
~~~

What are `output` and `sum` after execution? Why is the snippet impure overall?

**Answer:** `output` is `[4,6]`; `sum` is 5. The callback mutates an external variable, so having `map` return a new array **does not eliminate side effects**. Separate the pure mapping `map(x => x*2)` from the summation as its own computation on the input.

### Exercise 7 — Right Return Value, Wrong State

A function returns true after saving an order. Due to a bug, it writes status PAID even for CANCELLED orders. Why is asserting only `True` insufficient?

**Answer:** The update contract also requires **only valid state transitions**. Tests must inspect the persisted status after the call, invalid-transition rejections, and verify `storage.save` is not called on illegal transitions. You can test the pure `transition` function separately from the storage layer.

### Exercise 8 — Lost Update

Two buyers buy the same item; stock is 10, each buys 3. Both tasks read 10, compute 7, and write 7. What might final stock be and why is that wrong?

**Answer:** Stock might end at 7 even though both orders report success, whereas valid stock after two successful orders must be 4. This is a lost update when two tasks overwrite based on stale reads. Use transactions, version-checked conditional updates, or appropriate synchronization; making the calculation function pure **is not enough**.

### Exercise 9 — Clock Injection

A function picks a promotion based on current time and reads the clock directly inside the function. How can you test the 23:59 case without changing the machine's clock?

**Hint:** Extract `choose_promotion(now, rules)`, passing a constructed `now`. The application layer reads the real clock and passes it in. Tests pass a valid timezone-aware 23:59 timestamp and assert output like any normal computation.

### Exercise 10 — HTTP Retries and Idempotency

A system sends an invoice-creation request, receives no response, and retries. Why can't you assume the first attempt failed? How can you reduce the risk of creating two invoices?

**Answer:** The request may have been processed while the response was lost. Use a request ID / idempotency key recognized by the server, saving and replaying the result per contract; callers can also query status to reconcile. This mechanism must have appropriate scope, expiration, and consistency.

### Exercise 11 — Comparing Copying vs. In-Place Mutation

Given a list of n elements: Function A creates a copy and edits one slot; Function B edits one slot directly. Compare costs under a constant-time array-access model and side-effect risks.

**Answer:** A takes \(O(n)\) time and \(O(n)\) auxiliary memory to copy the outer list; B edits the slot in \(O(1)\) time and \(O(1)\) auxiliary space, yet mutates the original object visible to all aliases. If nested data is mutable, A's shallow copy may still share child elements.

### Exercise 12 — Snapshots vs. Live State

A BFS algorithm traverses user relationship data; meanwhile another service adds and deletes edges. Why is a snapshot consistency contract needed?

**Answer:** If edges change mid-traversal, the BFS output may correspond to no fixed graph state. Take a snapshot, use versioning, or design an algorithm explicitly specified for concurrent changes. A BFS function correct on a static graph is not automatically correct when inputs mutate concurrently.

## 21. Summary

**Computing a value** determines outputs from inputs; **updating state** changes program or system information; **side effects** are observable changes or interactions outside the return value. One function can involve all three, yet good software design keeps **the boundaries between them clear**.

A pure function produces identical outputs from identical parameters with no observable side effects; it supports mathematical reasoning, testing, caching, and reuse. Still, real programs must read files, write DBs, send messages, handle errors, and update business state. Therefore, the goal is not eliminating every side effect, but **placing them behind explicit contracts with clear concurrency, failure, retry, and access controls**.

Python and JavaScript examples show that rebinding a name differs from mutating an object; `const` or tuples do not guarantee deep immutability; shallow copies can leave aliases; callbacks can turn an apparently pure function impure. Clocks, configuration, and DB reads are **non-parameter dependencies** even without writes. In concurrent and distributed systems, computing the right new state must be paired with applying side effects consistently.

When designing any feature, ask: **"What value does this function compute?", "Where does it read state?", "Which state does it mutate?", "Who can observe those changes?", and "What happens on retries or mid-way failures?"** Answering these questions is the foundation of understandable, verifiable, and reliable programs.
