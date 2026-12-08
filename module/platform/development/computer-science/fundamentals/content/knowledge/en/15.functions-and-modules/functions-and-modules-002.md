# Pure Functions, Side Effects, and Testability

> **Chapter:** Functions and Modules  
> **Module:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting concepts to how programs operate on operating systems, networks, databases, and real-world problems.

Two functions both returning `15000` can be vastly different. One simply receives `price=5000` and `quantity=3`, computes, and returns the result. The other receives those same two parameters, while also **recording a transaction, sending a notification, and subtracting inventory stock**. Calling the first twice usually just recomputes the same value; calling the second twice may very well charge the customer twice.

That difference leads to three key ideas: a **pure function** produces a result solely from its input data under a defined model; a **side effect** is an observable effect beyond the value the function returns; and **testability** (or verifiability) is the ability to analyze, test, and reason about each component's behavior without simulating the entire surrounding environment.

Pure functions are not always best, because a useful program must **read files, accept requests, persist data, communicate over networks, and change real-world state**. The goal of this lesson is to know **where to place pure computation, where to isolate side effects, and how to combine the two** so a program remains correct, maintainable, and easy to verify.

After this lesson, you can:

1. Define pure functions and **referential transparency** under appropriate assumptions.
2. Distinguish explicit dependencies through parameters from implicit dependencies on time, global variables, files, networks, databases, or random generators.
3. Identify observable effects and distinguish mutating local variables from mutating shared state.
4. Write computational functions that do not mutate inputs and clearly define preconditions/postconditions.
5. Avoid aliasing bugs, mutable default arguments, and shallow-copy pitfalls in Python.
6. Organize modules following the **functional core, imperative shell** principle: pure computation in the core, I/O and orchestration at the boundary.
7. Test pure functions by examples, properties, and invariants; test side-effecting components using appropriate environment models.
8. Explain the benefits and limits of caching, parallelization, retries, and API design based on component purity.

## 1. A Function Is More Than a Named Block of Code

In programming, a **function** encapsulates reusable behavior. Yet to understand and verify a function, we must treat it as a **contract**:

| Component | Question | Example |
|---|---|---|
| **Inputs** | What does the function accept? | `unit_price_cents`, `quantity` |
| **Preconditions** | When is a call valid? | Non-negative price, positive integer quantity |
| **Outputs** | What value does the function return? | Integer total in cents |
| **Postconditions** | What must the result satisfy? | `total = price * quantity` |
| **Side effects** | What may the function do besides returning? | No file writes, no input mutation |
| **Error behavior** | What if inputs are invalid? | Raises `ValueError` per contract |

First example:

~~~python
def line_total_cents(unit_price_cents: int, quantity: int) -> int:
    """Non-negative price and positive quantity; return price times quantity."""
    if type(unit_price_cents) is not int or unit_price_cents < 0:
        raise ValueError("unit price must be a non-negative integer")
    if type(quantity) is not int or quantity <= 0:
        raise ValueError("quantity must be a positive integer")
    return unit_price_cents * quantity


assert line_total_cents(5000, 3) == 15000
assert line_total_cents(0, 2) == 0
~~~

On calls with valid inputs, the function only computes and returns a result. No external state is written. Given the same two arguments, the result always follows the same formula; this helps explain the function's purity.

**Note:** checking `type(x) is int` is a choice for a contract that **accepts only the exact `int` type**, rejecting `True` as a quantity even though `bool` is a subclass of `int` in Python. Another API might accept a broader domain; what matters is that the contract is consistent.

## 2. What Is a Pure Function?

In standard functional programming usage, a function is considered **pure** when it satisfies two core properties:

1. **The result is determined by its arguments and the fixed rules of the model.** Given the same inputs under the same agreed immutable context, we obtain the same result value.
2. **There are no observable side effects outside the call.** The function does not modify global variables, shared input objects, files, databases, the screen, network state, or external resources.

We can picture it as:

\[
f:X\longrightarrow Y,\qquad y=f(x).
\]

For a given value \(x\), calling `f(x)` can be understood as the **mathematical value** returned by the function, rather than an event that alters the outside world.

### 2.1. Examples of Pure Functions

~~~python
def square(x: int) -> int:
    return x * x


def normalise_name(name: str) -> str:
    return " ".join(name.strip().split()).casefold()


def is_even(n: int) -> bool:
    return n % 2 == 0
~~~

Assuming valid data types, these functions neither read changing external state nor write external state. Identical argument values lead to identical results.

For example, `normalise_name("  Lan   Anh  ")` returns `"lan anh"` without modifying the passed-in string because **Python strings are immutable** in ordinary usage.

### 2.2. An Impure Function

~~~python
visits = 0


def next_visit_number() -> int:
    global visits
    visits += 1
    return visits
~~~

The first call may return 1, the next call 2. The function takes no arguments, yet its result depends on **hidden state** in `visits`, which it also mutates.

~~~python
from datetime import datetime, timezone


def current_year() -> int:
    return datetime.now(timezone.utc).year
~~~

`current_year()` does not write to any global variable, yet its result still depends on the **clock outside its parameters**. Therefore, it is impure under a model that treats time as an input requiring explicit declaration.

### 2.3. "Not Mutating Inputs" Is Necessary but Not Sufficient

A function might not modify its arguments and still **call an API**, **read a file**, **write logs**, **read environment variables**, or **draw random numbers from a stateful generator**. You cannot conclude a function is pure merely from "no assignments to parameters."

Conversely, a function can use **mutable local variables** during computation and still be pure if all such mutations are **unobservable from the outside** and do not alter shared data.

## 3. Referential Transparency

An expression is **referentially transparent** when every occurrence of it can be replaced with its **corresponding value** without changing the program's observable behavior, within the scope of the model being considered.

For `square(4)`:

~~~python
result = square(4) + square(4)
~~~

We can reason:

\[
square(4)+square(4)=16+16=32.
\]

If `square(4)` is replaced by `16` everywhere, no external effect is lost.

### 3.1. Why Cannot Expressions with Side Effects Be Replaced Arbitrarily?

~~~python
counter = 0


def bump() -> int:
    global counter
    counter += 1
    return counter


result = bump() + bump()
~~~

Starting with `counter=0`, the two calls may return 1 and 2 respectively, yielding `result=3` and ending with `counter=2`. We cannot replace `bump()` with "the value of the first call" everywhere: the second call also **changes state**.

### 3.2. Ease of Reasoning When Composing Functions

Suppose:

~~~python
def double(x: int) -> int:
    return 2 * x


def add_three(x: int) -> int:
    return x + 3


def transform(x: int) -> int:
    return add_three(double(x))
~~~

When helper functions are pure, we can reason directly:

\[
transform(x)=2x+3.
\]

Proving a property of `transform` requires no simulation of clocks, networks, or DB state. If `double` secretly logs or `add_three` reads dynamic configuration, reasoning about **values** might still hold in some cases, yet **referential transparency** no longer holds with respect to **observable behavior**.

### 3.3. Exceptions and Termination Must Be Specified

In a model that accounts for errors, **raising exceptions**, non-termination, or returning a value can affect substitutability and expression composition. Conventions vary on whether a function that **deterministically** raises an exception is still called "pure."

To avoid ambiguity in this lesson:

- Pure computational examples have a **valid-input contract** and normal termination, or an explicitly specified deterministic error handling approach.
- Returning a result type like `Ok(value)`/`Err(reason)` instead of throwing exceptions can help **turn errors into data values**, making expression composition easier.
- **Exceptions are not automatically external writes**, yet ignoring error paths and termination is not a complete proof of program behavior.

Thus, when rigorous formal reasoning is required, state "pure **with respect to which contract and observation model**."

## 4. What Is a Side Effect?

A side effect is an **observable change or interaction** not solely reflected by the function's return value.

| Action | Can have side effects? | Reason |
|---|---|---|
| Returning `x*x` | No | Computed from arguments, changes nothing outside |
| Assigning `temp=x+1` to a local variable | Not necessarily | If temporary state neither escapes nor is observed |
| `items.append(x)` on a caller-held list | Yes | Mutates data observable after the call |
| `print(message)` | Yes | Writes to standard output stream |
| `open(...).read()` | I/O interaction, impure in standard model | Result depends on file content, read position, and environment |
| `write_file(...)` | Yes | Writes external state |
| Sending an HTTP request | Yes | Network interaction, may cause changes on another service |
| Running `UPDATE` on a DB | Yes | Mutates stored data |
| Calling `random.random()` | Impure in standard model | Depends on and usually updates RNG state |
| Reading the system clock | Impure in standard model | Result depends on hidden time |

**Reading external data does not necessarily mutate that data**, yet it remains an **I/O effect or external dependency** preventing the function from being treated as a mapping solely from its arguments. When "side effect" is used in the narrow sense of *state mutation*, reading a file is not a write; when analyzing **pure functions**, both I/O reads and I/O writes are typically placed at the effect boundary.

### 4.1. Logging Is Also an Effect

~~~python
def calculate_total_with_print(price: int, qty: int) -> int:
    total = price * qty
    print(f"Total: {total}")  # Observable effect.
    return total
~~~

The return value is still `price*qty`, yet calling it twice **prints two lines**. Replacing the call with a pure arithmetic value loses the print effect. Hence this function is **not completely pure**.

**Design solution:** the computation function returns the result, while the caller decides whether and where to print, log, or send it:

~~~python
def calculate_total(price: int, qty: int) -> int:
    return price * qty


value = calculate_total(5000, 3)
print(f"Total: {value}")  # Effect at the outer boundary.
~~~

The aim is not to "delete all `print`s," but to **place effects at authorized, controllable locations**.

### 4.2. Pure Functions Can Construct New Objects

~~~python
def append_copy(items: tuple[int, ...], value: int) -> tuple[int, ...]:
    return items + (value,)


before = (1, 2)
after = append_copy(before, 3)
assert before == (1, 2)
assert after == (1, 2, 3)
~~~

This function **creates a new value** without modifying `before`. Creating and **returning** a modified value does not mean mutating external state.

## 5. Local Variables, Mutable Data, and Immutable Data

In Python, `list` and `dict` are **mutable** data types, while `int`, `str`, and `tuple` of immutable elements are generally easy to use as **non-mutating** data.

### 5.1. Mutating Internal Workspace Can Still Be Pure

~~~python
def squares(numbers: tuple[int, ...]) -> tuple[int, ...]:
    output = []
    for number in numbers:
        output.append(number * number)
    return tuple(output)


assert squares((2, 3, 4)) == (4, 9, 16)
~~~

The function uses `output.append(...)`, but `output` is **created fresh on every call** and never escapes before being turned into the result tuple. No caller holds a reference to that temporary list. Under a model that does not observe memory allocations, the function can be treated as **behaviorally pure**.

### 5.2. Mutating Parameters Directly Breaks Purity

~~~python
def append_in_place(items: list[int], value: int) -> None:
    items.append(value)


data = [1, 2]
append_in_place(data, 3)
assert data == [1, 2, 3]
~~~

`append_in_place` returns no useful value, yet it **mutates caller-owned data**. Calling it twice appends two elements. Compare with the pure version:

~~~python
def appended(items: tuple[int, ...], value: int) -> tuple[int, ...]:
    return (*items, value)
~~~

### 5.3. You Do Not Always Need to Avoid Mutable Types

A function can accept a list and **only read** it; it can construct a new result list without mutating the input. However, if that list is **mutated by another thread during calculation** or contains mutable nested objects, results can depend on hidden state. Therefore, when calling a "pure" function on mutable data, specify a **snapshot or require data stability during the call**.

## 6. Aliasing and Shallow Copying: Hard-to-See Mutation Paths

**Aliasing** occurs when two names reference the same object.

~~~python
first = [10, 20]
second = first
second.append(30)

assert first == [10, 20, 30]
~~~

A function mutating `second` also changes data the caller can observe via `first`. If the contract promises **not to mutate inputs**, checking variable names inside the function is not enough: you must trace the actual referenced objects.

### 6.1. Shallow Copy Trap

~~~python
source = {"items": [{"price": 100}]}
copy_data = source.copy()
copy_data["items"][0]["price"] = 500

assert source["items"][0]["price"] == 500
~~~

`dict.copy()` creates a new outer dict, yet **still references** the inner list and dict. To turn nested data into a stable value, explicitly design a strategy for **encapsulation, immutable conversion, controlled deep copying, or ownership**.

### 6.2. Mutable Default Parameters

~~~python
def add_bad(item, items=[]):
    items.append(item)
    return items


first = add_bad("A")   # ["A"]
second = add_bad("B")  # ["A", "B"], not ["B"].
~~~

In Python, the default list `[]` is **created at function definition time**, then reused across calls that omit `items`. The function has **hidden state via its default object**.

Fix if you want a new list every time:

~~~python
def add_with_fresh_default(item, items=None):
    if items is None:
        items = []
    items.append(item)
    return items
~~~

This version avoids **sharing a default list across calls**, yet still **mutates in place** if the caller passes a list; thus it is not pure for all uses.

If you want a clearly pure interface, return a new value:

~~~python
def add_pure(item, items: tuple = ()) -> tuple:
    return (*items, item)


assert add_pure("A") == ("A",)
assert add_pure("B") == ("B",)
~~~

### 6.3. `frozen=True` Does Not Make Every Field Deeply Immutable

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Box:
    values: list[int]


box = Box([1, 2])
box.values.append(3)  # Still mutates the inner list!
~~~

`frozen=True` guards against ordinary **attribute reassignment**, but does not turn an inner `list` into an immutable type. If an unchanging collection is needed, choose `tuple[int, ...]` and ensure the tuple's elements cannot be mutated via other references either.

## 7. Hidden Dependencies: Time, Randomness, Configuration, and Storage

Not all hidden state uses the `global` keyword. A function can depend on its environment in subtler ways:

~~~python
import os


def calculate_price_bad(base_price: int) -> int:
    # Same base_price can return different results if env var changes.
    tax_rate_percent = int(os.environ.get("TAX_RATE_PERCENT", "0"))
    return base_price * (100 + tax_rate_percent) // 100
~~~

If `TAX_RATE_PERCENT` changes between two calls, the same `base_price` gives different outputs. The function is not pure with respect to `base_price` alone.

A version with explicit dependencies:

~~~python
def price_with_tax(base_price: int, tax_rate_percent: int) -> int:
    return base_price * (100 + tax_rate_percent) // 100


assert price_with_tax(10000, 10) == 11000
~~~

Here, the **tax rate is made a parameter**. Under valid input domains and defined rounding rules, the result depends explicitly on the arguments.

**Scope note:** integer division `//100` is one way to round down non-negative results; real tax software requires official rules on **taxable items, tax base, currency units, and rounding**. This example only illustrates separating dependencies, not tax compliance for any specific jurisdiction.

### 7.1. Clocks: Passing Time as Input

~~~python
from datetime import datetime, timezone


def is_expired(expires_at: datetime, now: datetime) -> bool:
    if expires_at.tzinfo is None or now.tzinfo is None:
        raise ValueError("datetimes must include time zones")
    return now >= expires_at


expiry = datetime(2030, 1, 1, tzinfo=timezone.utc)
instant = datetime(2029, 12, 31, tzinfo=timezone.utc)
assert is_expired(expiry, instant) is False
~~~

**The core** determines expiration from two time values without reading the clock itself. **The caller** can fetch `datetime.now(timezone.utc)` once and pass it in; during testing, it is easy to fix the timestamp and test boundary cases.

### 7.2. Randomness: Separating "Taking One Sample" from "Computing on the Sample"

~~~python
import random


def random_code_bad() -> int:
    return random.randrange(100000, 1000000)


def format_code(number: int) -> str:
    return f"{number:06d}"
~~~

`random_code_bad` depends on a stateful random generator. `format_code` is pure with respect to the passed number. You can separate **random sampling** at the I/O/orchestration layer from **sample processing** at the computation layer.

Passing an RNG object into a function helps **control the source of randomness**, yet if the function calls `rng.randrange()` and updates the RNG's state, **that function still has an effect on the RNG object**. **Dependency injection does not automatically turn every function pure.**

## 8. Why Are Pure Functions Easier to Test and Prove?

For a pure function with a sufficiently clear contract, verifying a call typically requires only:

1. **Input values** and preconditions.
2. **The formula or algorithm** of the function.
3. **Output values** and postconditions.

There is no need to spin up a mock database, start a server, grant file permissions, or adjust a real clock just to verify a pure calculation.

### 8.1. Partial Correctness in Hoare Logic

We can use the notation:

\[
\{P\}\ C\ \{Q\},
\]

where \(P\) is the precondition, \(C\) is the code block, and \(Q\) is the postcondition. In the sense of **partial correctness**, if \(P\) holds and \(C\) terminates normally, then \(Q\) holds.

For a line-total function:

\[
\begin{aligned}
P:&\ price\ge0,\ quantity>0,\\
C:&\ result\gets price\times quantity,\\
Q:&\ result=price\times quantity\land result\ge0.
\end{aligned}
\]

When arithmetic operations follow the chosen model, the postcondition follows directly from the assignment and the signs of the arguments.

### 8.2. Do Not Confuse "Pure" with "Proven Correct"

~~~python
def wrong_area(width: int, height: int) -> int:
    return width + height  # Pure, yet wrong if area is required.
~~~

`wrong_area` can be completely pure yet **fail to meet the area specification**. Purity makes verification **easier**; it does not automatically guarantee the algorithm is right.

Similarly, a function with side effects can be carefully designed and verified. It is harder to reason about because **external state** must be accounted for, not because it is inherently wrong.

### 8.3. Proving Function Composition

Suppose pure function A has contract \(\{P\}\ A\ \{Q\}\), and function B has contract \(\{Q\}\ B\ \{R\}\). We can compose A→B and deduce \(\{P\}\ A;B\ \{R\}\), provided the needed values/states are actually forwarded and no external assumption is broken.

The advantage of pure functions is the absence of **silent effects** that invalidate condition `Q` guaranteed by A right before B uses it.

## 9. Running Example: A Pure Quote-Calculation Core

Suppose a sales system computes a price quote from **line items**, a **discount rate**, and a **shipping fee**. We want a computation module that:

- Does not read prices from a DB inside the calculation function.
- Does not fetch the current time or environment config itself.
- Does not update stock, create orders, or charge customers.
- Does not mutate the received line items.
- Given identical input data, always returns the **same quote** per the defined formula.

This is the **business core**, suited to being written purely before wiring into an I/O-capable system.

### 9.1. Problem Specification

Each line item has `sku`, `quantity`, and `unit_price_cents`. We choose these rules:

1. `sku` is a non-empty string, `quantity` is a positive integer.
2. `unit_price_cents` is a non-negative integer, avoiding binary floating point when summing amounts in the smallest unit.
3. `discount_bps` is in **basis points** from 0 to 10000; 10000 corresponds to 100%.
4. `shipping_cents` is a non-negative integer.
5. Subtotal equals the **sum of each line's price**.
6. Discount amount is **rounded to the nearest cent, with exact half-cents rounded up**, for non-negative values.
7. Final total equals **subtotal − discount + shipping**.

For a quote, we **allow an empty tuple of lines**; if shipping is positive in that case, the quote total still equals shipping per the formula. A **placed order** may require at least one line, which is a **different** contract belonging to the ordering module.

### 9.2. Stable Input/Output Data Models

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Line:
    sku: str
    quantity: int
    unit_price_cents: int

    def __post_init__(self):
        if type(self.sku) is not str or not self.sku.strip():
            raise ValueError("sku must be a non-empty string")
        if type(self.quantity) is not int or self.quantity <= 0:
            raise ValueError("quantity must be a positive integer")
        if (
            type(self.unit_price_cents) is not int
            or self.unit_price_cents < 0
        ):
            raise ValueError("unit price must be non-negative")


@dataclass(frozen=True)
class Quote:
    subtotal_cents: int
    discount_cents: int
    shipping_cents: int
    total_cents: int
~~~

The fields of `Line` and `Quote` in this example are integers or strings, not mutable lists/dicts. `frozen=True` reduces paths for mutating attributes in ordinary Python usage. It **is not a security mechanism** against deliberate internal tampering, nor does it enforce business invariants on `Quote` if someone invokes its constructor directly with invalid numbers.

The calculation function below is responsible for constructing a `Quote` that satisfies **the formula**.

### 9.3. The Quote-Calculation Function

~~~python
def make_quote(
    lines: tuple[Line, ...],
    discount_bps: int,
    shipping_cents: int = 0,
) -> Quote:
    if type(lines) is not tuple or any(type(x) is not Line for x in lines):
        raise TypeError("lines must be a tuple of Line")
    if (
        type(discount_bps) is not int
        or not (0 <= discount_bps <= 10000)
    ):
        raise ValueError("discount_bps must be from 0 to 10000")
    if type(shipping_cents) is not int or shipping_cents < 0:
        raise ValueError("shipping must be non-negative")

    subtotal = sum(
        line.quantity * line.unit_price_cents for line in lines
    )

    # Non-negative rounding: add 1/2 then take integer part.
    discount = (subtotal * discount_bps + 5000) // 10000
    total = subtotal - discount + shipping_cents

    return Quote(
        subtotal_cents=subtotal,
        discount_cents=discount,
        shipping_cents=shipping_cents,
        total_cents=total,
    )


items = (
    Line("BOOK-001", 2, 10000),
    Line("PEN-002", 3, 1500),
)
quote = make_quote(items, discount_bps=1000, shipping_cents=1200)
assert quote.subtotal_cents == 24500
assert quote.discount_cents == 2450
assert quote.total_cents == 23250
~~~

**Units:** `discount_bps=1000` means **10%**, since 1000/10000 = 0.1. With `subtotal=24500`, the discount is 2450; adding 1200 shipping yields 23250.

This is **one illustrative rounding rule**, not a tax or discount rule applicable across all countries/products. If real requirements demand rounding **per line** instead of **on the subtotal**, results can differ. The contract must pick one approach and write tests accordingly.

### 9.4. Why Is This a Pure Core?

`make_quote`:

- Accepts only `lines`, `discount_bps`, `shipping_cents`.
- Reads only `Line` instances whose fields are assumed immutable.
- Never calls the clock, RNG, files, DB, or network.
- Never modifies arguments or global variables.
- Creates local values and returns a new `Quote`.

With the same valid argument values, it returns results **equal by value**. Each call may allocate **a distinct Quote object in memory identity**; the identity operator `is` distinguishes two allocations. When analyzing value-level purity, we examine **content behavior** without assuming newly allocated objects share identity.

### 9.5. Formal Contract of `make_quote`

With \(n=|lines|\), let:

\[
S=\sum_{i=0}^{n-1}quantity_i\cdot unitPrice_i.
\]

Discount amount per the chosen rule:

\[
D=\left\lfloor\frac{S\cdot discountBps+5000}{10000}\right\rfloor.
\]

Final total:

\[
\boxed{T=S-D+shipping.}
\]

Result postconditions:

\[
\begin{aligned}
&quote.subtotal=S,\\
&quote.discount=D,\\
&quote.shipping=shipping,\\
&quote.total=T,\quad T\ge0.
\end{aligned}
\]

Since \(0\le discountBps\le10000\) and \(S\) is a non-negative integer, the rounding rule in the example yields \(0\le D\le S\); adding `shipping>=0` implies \(T\ge0\). A complete specification can also state **no mutation of `lines`**, **preservation of line order**, and error behavior for out-of-domain inputs.

### 9.6. Substitutability with Another Implementation

We can replace `sum(... for ...)` with an accumulating `for` loop or another optimized algorithm, provided **all valid inputs** yield the same `Quote` and identical effect/error behavior per the contract.

This illustrates **modular verification**: other components do not care whether the quote is computed via a generator expression or a loop, relying only on the **input–output commitment**.

## 10. The Side-Effecting Layer: Reading Prices, Saving Orders, and Sending Notifications

A sales system cannot function by merely computing quotes in memory. It must also **read live data**, **persist transactions**, and possibly **send notifications**. Those operations have side effects or depend on the environment.

We can structure the flow as:

~~~text
HTTP request
    |
    v
Read catalog/unit prices from DB ----> data snapshot
    |                                     |
    |                                     v
    |                               make_quote(...)
    |                                     |
    |                              Quote (value)
    |                                     |
    v                                     v
Check permissions, buy conditions --> Persist order & reserve stock
                                            |
                                            v
                                     Emit event / response
~~~

**Pure computation** sits inside `make_quote(...)`; reading/writing, authorization, and orchestration sit in the **effectful layer**.

### 10.1. Pseudocode Orchestration Example

~~~python
def create_order(request, repository, notifier):
    # IMPURE: reads external data and depends on inventory state.
    lines = repository.load_priced_lines(request)

    # PURE CORE: computes solely from the passed data snapshot.
    quote = make_quote(
        lines,
        discount_bps=request.discount_bps,
        shipping_cents=request.shipping_cents,
    )

    # IMPURE: transactional write of order, stock reservation, returning real result.
    order_id = repository.commit_order(request, lines, quote)

    # IMPURE: sends notification; may fail after the order is already saved.
    notifier.order_created(order_id)
    return order_id
~~~

This is **Python-style pseudocode with application-defined dependency interfaces**, not a standalone runnable program. It **does not yet provide** guarantees regarding transactions, price stability during checkout, notification failure handling, or idempotency on retried requests.

The key takeaway is **identifying where effects live**. Splitting functions does not automatically solve those systems problems, but it places **verification obligations** at the right boundaries.

### 10.2. Functional Core, Imperative Shell

The **functional core, imperative shell** model means:

| Part | Role | Examples |
|---|---|---|
| **Functional core** | Deterministically transform input data into output data | Quote calculation, static rule checks, allocation planning |
| **Imperative shell** | Read/write the outside world, orchestrate effects | HTTP endpoint, DB repository, sending email, fetching time |

**The shell need not be just a few lines of code.** In complex systems, it may manage transactions, timeouts, retries, concurrency locks, access control, and monitoring. What matters is that computations capable of being pure are **separated from effect execution paths**, making them easy to verify independently.

### 10.3. Putting Effects at the Boundary Does Not Make Them Disappear

If `create_order` calls `repository.commit_order`, then `create_order` as a whole **remains impure**, even though `make_quote` is pure. **Purity does not automatically propagate upward from a child function to an enclosing function** when the enclosing function performs I/O.

The system still needs integration tests and real data-protection constraints. Extracting a pure core simply **isolates the scope of reasoning**.

## 11. Testing Pure Functions: Inputs, Outputs, and Properties

### 11.1. Testing Concrete Examples

~~~python
def test_make_quote_examples():
    lines = (Line("A", 2, 1000), Line("B", 1, 500))

    no_discount = make_quote(lines, discount_bps=0, shipping_cents=0)
    assert no_discount.subtotal_cents == 2500
    assert no_discount.discount_cents == 0
    assert no_discount.total_cents == 2500

    free_items = make_quote(lines, discount_bps=10000, shipping_cents=300)
    assert free_items.discount_cents == 2500
    assert free_items.total_cents == 300

    empty = make_quote((), discount_bps=0, shipping_cents=0)
    assert empty.total_cents == 0
~~~

These `assert` statements illustrate **self-checkable expectations**. They are not a claim that a test suite was executed during lesson authoring.

Because no DB or network is needed, each test can simply:

1. Construct inputs.
2. Call the function.
3. Compare outputs against expected results.

When a test fails, the cause lies in the test data, specification, or calculation—not an unavailable external service.

### 11.2. Edge-Case Testing

| Case | Input | Expectation |
|---|---|---|
| Empty lines | `lines=()`, shipping 0 | Quote 0 |
| Zero price | Line with price 0 | Valid, subtotal can be 0 |
| Zero quantity | `Line("A",0,100)` | Rejected per contract |
| Negative price | `Line("A",1,-100)` | Rejected |
| 0% discount | `discount_bps=0` | No discount |
| 100% discount | `discount_bps=10000` | Line items fully discounted |
| Out-of-range discount | `discount_bps=10001` | Rejected |
| Negative shipping | `shipping_cents=-1` | Rejected |
| Wrong type | `quantity=True` | Rejected per chosen contract |

### 11.3. Property-Based Testing

Beyond concrete examples, we can state **properties for all valid inputs**:

\[
\begin{aligned}
&subtotal\ge0,\\
&0\le discount\le subtotal,\\
&total=subtotal-discount+shipping,\\
&total\ge0.
\end{aligned}
\]

In the case of **no discount and no shipping**, we also have:

\[
makeQuote(lines,0,0).total=
\sum_{line\in lines}quantity(line)\cdot price(line).
\]

Example checking part of these properties:

~~~python
def check_quote_properties(lines, bps, shipping):
    quote = make_quote(lines, bps, shipping)
    assert quote.subtotal_cents >= 0
    assert 0 <= quote.discount_cents <= quote.subtotal_cents
    assert quote.total_cents == (
        quote.subtotal_cents - quote.discount_cents + shipping
    )
    assert quote.total_cents >= 0
~~~

A test-data generator can try many valid `Line` tuples, discount rates, and fees. This helps **uncover bugs** but does not replace a general proof.

### 11.4. Metamorphic Properties

For a quote with **0% discount** and **0 shipping**, changing **line order** does not alter the total:

~~~python
def test_order_independent_without_discount():
    a = Line("A", 1, 1000)
    b = Line("B", 2, 2000)
    left = make_quote((a, b), 0, 0).total_cents
    right = make_quote((b, a), 0, 0).total_cents
    assert left == right == 5000
~~~

That property comes from the **commutativity of integer addition**. In calculations with **per-line rounding** or floating-point accumulation, transformations that appear equivalent can yield different results; never assume metamorphic properties without checking the arithmetic model.

## 12. Testing Side-Effecting Components: Controlling the Environment

For a function that sends email or writes orders, the return value might be `None` while the primary job is **changing external state**. Testing only the return value is insufficient.

We need to ask:

- Did the function **send exactly one request** to the service?
- Is the request payload accurate?
- If the service returns an error, does the function follow specified error behavior?
- If the operation succeeds but the response is lost, does **retry** cause duplicate effects?
- Does it protect other users' data and maintain state consistency?

### 12.1. Illustrative Fake Repository

~~~python
class FakeRepository:
    def __init__(self):
        self.saved = []

    def save_quote(self, quote):
        self.saved.append(quote)
        return len(self.saved)


def save_computed_quote(lines, bps, shipping, repository):
    quote = make_quote(lines, bps, shipping)
    return repository.save_quote(quote)


def test_save_computed_quote():
    fake = FakeRepository()
    result_id = save_computed_quote(
        (Line("A", 1, 1000),), 0, 0, fake
    )
    assert result_id == 1
    assert len(fake.saved) == 1
    assert fake.saved[0].total_cents == 1000
~~~

`FakeRepository` lets us test **whether the orchestration function invokes `save_quote` with the right data**. It does not prove the real repository handles transactions properly, survives connection failures, or avoids duplicate writes under concurrency.

### 12.2. Mocks, Fakes, and Integration Tests

| Method | Used to verify | Limitations |
|---|---|---|
| **Pure-core unit test** | Formulas and invariants on input data | Does not test real I/O |
| **Fake repository** | Simple interactions and in-memory write state | May differ from real DB behavior |
| **Mock** | Expected call counts, arguments, and interaction order | Easily coupled to implementation details |
| **Integration test** | Interactions with DB, network, or services in test env | Slower, requires environment management |
| **End-to-end test** | User flows traversing multiple components | Hard to localize root causes and cover all cases |

A reliable system usually requires **multiple layers of evidence**, not just one test type.

## 13. Dependency Injection Helps Control Dependencies

**Dependency injection** is the technique of supplying dependencies to a function or object from outside, rather than having it construct/read global dependencies itself.

For example, instead of:

~~~python
from datetime import datetime, timezone


def is_subscription_expired_bad(expires_at):
    return datetime.now(timezone.utc) >= expires_at
~~~

we can write:

~~~python
def is_subscription_expired(expires_at, now):
    return now >= expires_at
~~~

The second function lets us **pin time during tests**; reading the clock happens outside. It also makes the time dependency **visible in the function signature**.

### 13.1. Passing a Time-Provider Function as a Dependency

Another option:

~~~python
def notify_if_expired(expires_at, clock, notifier):
    now = clock()
    if now >= expires_at:
        notifier.send("Subscription expired")
~~~

`clock` and `notifier` are supplied externally, making them easy to swap with fakes. However, **`notify_if_expired` does not become pure**: it still calls the clock and may send notifications. Dependency injection makes **effects easier to control and test**; it does not erase effects.

### 13.2. When to Pass a "Value" Instead of a "Service"

If the business rule only asks "has it expired?", passing **`now` as a value** keeps the function purer. If an operation must repeatedly fetch the time over a long workflow, passing a **`clock` service** may fit; the orchestration function will be impure, yet its dependency is explicitly managed.

**Useful rule:** separate functions that **read external data** from functions that **decide from already-read data** whenever the specification allows.

## 14. Module Contracts: Distinguishing Computational APIs from Effectful APIs

A module is more than a file holding functions. It also defines its **public interface**, which data it owns, and which side effects callers must expect.

Example separation of responsibilities:

~~~text
pricing/
  domain.py       → Line, Quote, and make_quote (computation)
  repository.py   → read/write price or quote data
  service.py      → orchestrate computation and I/O
  api.py          → handle HTTP request/response
~~~

This layout is an **organizational suggestion**, not a requirement to create these files in this lesson.

### 14.1. Interfaces Should Declare Effects

Function names and contracts should inform users of behavior:

| Function | Return value | Effects/conditions to document |
|---|---|---|
| `make_quote(lines,bps,shipping)` | `Quote` | Writes no external state |
| `load_product(sku)` | Product info | Reads DB, may fail or return changing data |
| `save_order(order)` | Order ID or error | Writes DB; needs transaction guarantees |
| `send_confirmation(order_id)` | Send status | Network I/O; may time out |
| `reserve_stock(sku,qty)` | Reservation outcome | Updates inventory; must preserve invariants |

A name like `get_price` is misleading if it **also charges a payment**. Functional boundaries should be clear enough that callers do not accidentally trigger expensive side effects.

### 14.2. Watch Costs and Effects at Module Import Time

In Python, module-level code may run when a module is **imported for the first time in a process**. If a file opens connections, sends requests, or alters a database at import time, merely **using one pure function** from that module can trigger initialization side effects.

One way to minimize surprises is placing connection setup or service startup in **explicit initialization functions** or orchestration layers, avoiding unnecessary I/O at module level. However, some modules must configure resources on load; when so, document the contract clearly and manage resource lifecycles.

## 15. Purity and Reasoning About Concurrent Programs

If a function only reads **immutable input values** and writes no shared state, multiple threads can call it with the same or different data without causing a **race condition from that function mutating shared data**.

This facilitates **parallelizing computation**: independent quote calculations can be distributed across workers without locking state inside the pure function.

### 15.1. Yet Parallel Performance Is Not Automatic

Pure functions assist **reasoning about data independence**, but do not guarantee multithreaded CPU-bound Python runs faster on every interpreter. For example, runtime limits like the GIL in certain CPython configurations, data-transfer costs, and process creation overhead all affect performance.

Similarly, if a function reads a list being mutated by another thread, the input is **not actually immutable during execution**, so conclusions about "pure and safe" no longer apply to that usage.

### 15.2. Side Effects Introduce Order Dependencies

~~~python
balance = 100


def debit(amount):
    global balance
    if balance >= amount:
        balance -= amount
        return True
    return False
~~~

Two threads calling `debit(80)` concurrently can fail due to non-atomic check-then-update under interleaving; you cannot infer that `if balance >= amount` protects the non-negative balance invariant.

Conversely, a pure calculation like `new_balance = old_balance - amount` is easy to prove arithmetically, yet applying that result **to shared state** still requires atomic updates, locks, or proper transactions.

**Conclusion:** extracting formulas into a pure core isolates the calculation, whereas **concurrency safety resides at state-ownership and update boundaries**.

## 16. Purity, Retries, and Idempotency

A pure calculation:

~~~python
make_quote(lines, bps, shipping)
~~~

called multiple times with identical inputs produces the **same value** per contract; it neither deducts extra stock nor creates duplicate orders.

An effectful operation:

~~~text
charge_card(payment_id, amount)
~~~

can alter state at a payment gateway. If sent twice, the outcome depends on the **payment API's contract**; you cannot deduce from the function name that it charges only once.

### 16.1. What Is Idempotency?

An operation is **idempotent** when repeating the same operation per its contract leaves the **effective state equivalent** to executing it once, within defined scope.

For instance, on simple state, "set status to `PAID`" can be idempotent if every call sets the same value without further side effects; "increment payment count by one" is usually **not idempotent**.

**Idempotent does not mean pure.** A `PUT` operation updating a record modifies the DB, so it is impure, yet it can be designed so repeated requests **produce no additional business effect**.

### 16.2. Why Do Retries Require a Separate Contract?

~~~text
Client                 Server
  | --- charge(123) ---> |
  |                      | commit payment
  | <--- network error - X
  |
  | --- charge(123) ---> |  retry
~~~

The client does not know whether the first attempt committed. If the server does not identify **one logical transaction** using an idempotency key and duplicate-controlled updates, retrying can double-charge the customer.

A pure function in the flow reliably recalculates the **amount**, yet it cannot replace **confirmation, transaction, and deduplication mechanisms** at the payment service.

### 16.3. Effect Ordering Is Part of the Contract

If a workflow runs:

~~~text
Save order → Charge payment → Send confirmation
~~~

then failing midway leads to a different state than:

~~~text
Charge payment → Save order → Send confirmation
~~~

You cannot freely **reorder** two effectful operations the way you commute pure additions. Intermediate states, recovery, compensation, or transactions must be designed per business rules.

## 17. Memoization and Caching: Optimizing Using Determinism

If a calculation depends solely on its input data, storing **computed results** to reuse for identical inputs can save time.

~~~python
from functools import lru_cache


@lru_cache(maxsize=None)
def fibonacci(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n < 2:
        return n
    return fibonacci(n - 1) + fibonacci(n - 2)


assert fibonacci(10) == 55
~~~

Fibonacci over non-negative integers is a deterministic mathematical function; each `F(k)` can be reused. This is a classic example of **memoization** and dynamic programming.

### 17.1. Caching Is Internal State, So Why Is It Still Near-"Pure"?

`lru_cache` **updates an internal cache**. If observing only **return values** for identical inputs, `fibonacci` remains accurate and behaves like a value-pure calculation. However, if the observation model includes **runtime, memory usage, or cache state**, effects are not completely unobservable.

In systems design, we often distinguish:

- **Mathematically pure functions** whose outputs depend on no external state.
- **Internally cached implementations** that preserve value-level purity under assumptions about keys and data.

This distinction lets us exploit caching without hiding operational consequences during resource analysis.

### 17.2. Do Not Arbitrarily Cache Functions with External Dependencies

~~~python
def price_from_database(sku):
    return db.query_price(sku)
~~~

If a price changes in the DB, caching an old result for `price_from_database("A")` can make the app use **stale** prices. Proper caching requires **expiration policies, data versioning, or invalidation** matching the contract.

**Do not assume caching makes a DB-dependent function pure.** It only changes how **results observed at one point in time** are stored and reused, while the source of truth can still change.

### 17.3. Cost Analysis After Memoization

With naive recursive Fibonacci, identical states are recomputed repeatedly. With memoization, each needed state is computed once under a constant-time cache lookup model, so actual computation calls for `F(0)..F(n)` grow linearly with n.

However, in Python:

- Fibonacci numbers have **bit lengths growing linearly with n**; adding large integers is not always constant-time when counting bit-level cost.
- Deep recursion can exceed the interpreter's limit.
- Caches require memory and need keys/results stable enough to reuse.

Thus, \(O(n)\) is usually understood as **state count and additions** under a unit-cost arithmetic model, not an absolute claim about all physical machine costs.

## 18. Error Handling: Errors Can Be Data

In some features, not finding a value or being unable to perform a calculation is a **valid business outcome**, not necessarily an infrastructure error.

For example, dividing two integers for an **exact integer quotient** can fail if the denominator is 0 or division is not exact:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class DivisionError:
    reason: str


def exact_divide(a: int, b: int) -> int | DivisionError:
    if type(a) is not int or type(b) is not int:
        return DivisionError("INVALID_TYPE")
    if b == 0:
        return DivisionError("DIVISION_BY_ZERO")
    if a % b != 0:
        return DivisionError("NOT_DIVISIBLE")
    return a // b


assert exact_divide(12, 3) == 4
assert exact_divide(7, 2) == DivisionError("NOT_DIVISIBLE")
assert exact_divide(7, 0) == DivisionError("DIVISION_BY_ZERO")
~~~

The function writes no external state and its result depends on the input pair. Both `int` values and `DivisionError` are returned as **data**, allowing callers to branch on the outcome type.

### 18.1. Benefits of Tagged Outcomes

A contract returning a "success or failure" type helps:

- Enumerate clearly the cases callers must handle.
- Test error paths just like success paths.
- Keep business decisions close to **data transformations**.
- Avoid returning `None` for multiple distinct failure reasons without explanation.

For example, one can specify:

~~~text
Result = Ok(value) | Err(reason)
~~~

This is **conceptual notation**; some languages provide native *sum types*, while Python can model them with dataclass unions, enums, or other result structures.

### 18.2. Not Every Error Should Become a Return Value

Out-of-memory errors, disk failures, dropped network connections, or programmer bugs do not necessarily fit the same business-error type as "not divisible." An API should distinguish:

| Category | Example | Possible policy |
|---|---|---|
| **Out-of-domain data** | `quantity=-1` | Reject with a clear message |
| **Valid but absent result** | Product not found | Return `None` or `NotFound` per contract |
| **Unmet business condition** | Insufficient stock | Return a structured rejection |
| **Infrastructure failure** | DB timeout, network drop | Report error, recover, or retry with control |
| **Programming bug** | Internal invariant broken | Detect, log, and fix |

When exceptions are used, a computational function can still be analyzed under a **deterministic contract covering both normal outputs and error branches**. Yet calling it "pure" in the strict sense requires stating **the exception observation model**. Never use the label "pure" to ignore consequences of throwing errors.

## 19. Purity Does Not Guarantee Good Performance

Pure functions and side-effecting functions are distinguished by **semantics and effects**, not complexity.

~~~python
def append_to_tuple(items: tuple[int, ...], x: int) -> tuple[int, ...]:
    return items + (x,)
~~~

`append_to_tuple` may be considered value-pure, yet constructing a new tuple from n elements requires Python to allocate a new object and copy references. Time and memory cost for a single concatenation is typically **\(\Theta(n)\)**.

Meanwhile:

~~~python
def append_to_list(items: list[int], x: int) -> None:
    items.append(x)
~~~

is an operation **with a side effect on the input list**, yet appending to a Python list has **amortized \(O(1)\)** cost under dynamic array allocation models.

### 19.1. Do Not Choose Designs Based Solely on Pure/Impure Labels

If appending a million items, recreating a tuple on each append can result in **quadratic** total work. A more reasonable approach:

1. Create a **new local list** inside the function.
2. Append all needed elements to that list.
3. Convert to a `tuple` **once** when returning.

~~~python
def build_sequence(values: tuple[int, ...]) -> tuple[int, ...]:
    result = []
    for value in values:
        result.append(value * 2)
    return tuple(result)
~~~

Under a fixed-width integer element model, this takes **\(\Theta(n)\)** time and \(O(n)\) auxiliary memory. Mutating `result` is internal and does not break observable purity.

### 19.2. Structurally Shared Immutable Data Structures

Some functional data structures (*persistent data structures*) can produce "new versions" that **share unchanged substructure** with older versions. They avoid full copies across many operations, though they introduce implementation complexity and trade-offs in allocation, caching, and access speed.

Therefore, do not assume:

- Pure is always slower because it copies.
- Impure is always faster because it mutates in place.
- Using immutable tuples/dicts alone automatically optimizes memory.

**Analyze the concrete data structures and operations.**

### 19.3. I/O Boundaries Often Dominate Real Time

If `make_quote` takes tiny computation while `repository.load_priced_lines` makes a slow network call, optimizing a few additions in the core may not noticeably improve latency.

Conversely, when pricing millions of lines, core complexity still matters. File reads, DB queries, network transfers, allocations, and concurrency locks must be measured via profiling/benchmarking in representative environments.

## 20. Connections to Operating Systems, Networks, and Databases

### 20.1. Operating System: I/O Communicates with External Resources

When a program reads a file, requests system time, or writes to a device, it communicates through mechanisms provided by the OS and runtime. These operations can:

- Fail due to permissions or missing resources.
- Have variable latency due to caches, disks, and CPU scheduling.
- Return different data across calls because the environment changed.

A function **analyzing file contents** can be written purely:

~~~python
def count_nonempty_lines(text: str) -> int:
    return sum(1 for line in text.splitlines() if line.strip())
~~~

A function **reading a file** is impure in the standard model:

~~~python
def count_lines_in_file(path: str) -> int:
    with open(path, encoding="utf-8") as handle:
        content = handle.read()
    return count_nonempty_lines(content)
~~~

Splitting the two lets us test the counting algorithm with given strings without creating real files, while file reading is tested for paths, permissions, encoding, and I/O errors.

### 20.2. Network: A Function Call May Execute Work on Another Machine

A function `fetch_user(user_id)` might look like a lookup while actually sending a request to an external service. Its result also depends on:

- The service's data at processing time.
- Whether the network is up.
- Whether the service replies or times out.
- Whether requests are retried or responses duplicated.
- Whether credentials and auth sessions remain valid.

Separating `fetch_user` from `format_user` (which takes a record and formats a display string) allows verifying `format_user` separately and isolating network error scenarios at the boundary.

### 20.3. Databases: Pure Computation Does Not Replace Transactions

Suppose:

~~~text
1. Read inventory quantity.
2. Compute new inventory = old inventory - ordered quantity.
3. Write new inventory.
~~~

Step 2 may be pure and arithmetically sound. Yet between step 1 and step 3, another transaction might update the inventory; that write pattern can cause **lost updates** or violate invariants.

One DB-level approach is a **conditional update** or transaction with an appropriate isolation level:

~~~sql
UPDATE inventory
SET quantity = quantity - :requested
WHERE sku = :sku
  AND quantity >= :requested;
~~~

The application must still validate `:requested` is a **positive** integer and check that exactly **one row** was updated per the contract. If the workflow spans order creation and payment, transactions and cross-component error handling are also required.

**Conclusion:** purity helps verify **calculations**, while real data invariants must be protected at **update and storage boundaries**.

## 21. Common Misconceptions

| Misconception | Why it is wrong | Corrected mindset |
|---|---|---|
| "A function with `return` is pure." | A function can return a value while logging/writing DB | Consider effects beyond the return value |
| "A parameterless function must be pure." | It can read time, globals, or files | Identify all dependencies |
| "Not mutating arguments is enough." | It can still read/write other state | Check I/O, globals, time, RNG |
| "One `append` makes any function impure." | `append` on a fresh local list need not be observable | Check whether memory is shared/escapes |
| "`frozen=True` prevents mutating all inner data." | Nested mutable fields can still change | Use immutable child data or ownership rules |
| "`copy()` always isolates all data." | Shallow copy keeps references to nested objects | Trace aliasing and data structure depth |
| "Passing RNG/clock makes a function pure." | Calling RNG/clock still interacts with state | Pass **already-read values** into the pure core |
| "Pure functions are automatically correct." | They can implement the wrong formula | Verify contracts and proofs |
| "Pure functions are always faster or slower." | Performance depends on algorithms and representations | Analyze operation counts, memory, and I/O |
| "Caching makes an external data source pure." | The source can still change; cache can go stale | Design versioning/expiration/invalidation |
| "Pure unit tests prove the whole app works." | I/O, transactions, and concurrency can still fail | Add integration testing |
| "Idempotent means no side effects." | A state-mutating update can still be idempotent | Distinguish pure, idempotent, read/write |
| "Any function calls can be reordered." | Charging/notifying operations depend on order | Reorder only based on effect contracts |
| "A pure function makes the whole app thread-safe." | Shared data in the shell can still race | Protect update boundaries |
| "Testing business rules requires starting a real server." | A pure core can be tested directly | Isolate computation and test the shell separately |

## 22. Process for Designing Testable Functions and Modules

For a new requirement, follow these steps:

**Step 1 — Identify computations vs. effects.** Separate data transformations from file reads, network calls, DB writes, reading time, sending notifications, or updating shared data.

**Step 2 — Write the contract.** Specify input types and domains, preconditions, return values, error behavior, and which states **are allowed to change**.

**Step 3 — Make dependencies explicit data when appropriate.** For instance, replace internal clock reads with a `now` parameter, and internal config lookups with `discount_bps` or a price snapshot.

**Step 4 — Choose stable input data.** Use immutable types, snapshots, or non-mutation guarantees during computation as needed.

**Step 5 — Write the computation core.** A function should perform **one clear job**, return a result, and avoid writing external state unnecessarily.

**Step 6 — Design the effectful shell.** The shell receives requests, authenticates, loads external data, invokes the core, coordinates writes, and handles exceptions or error results.

**Step 7 — Check module seams.** Do postconditions of the data source meet preconditions of the pure function? Can data change before use? Are transactions/snapshots needed?

**Step 8 — Write data-driven unit tests.** Check normal cases, edge cases, invalid domains, rounding boundaries, and stated invariants.

**Step 9 — Test effects.** Use fakes/mocks where useful plus integration tests for DB, API, network, permissions, timeouts, retries, and concurrency.

**Step 10 — Measure costs.** Check copy counts, operation counts, network/DB round trips, latency, and memory; do not optimize blindly just because a function is labeled "pure."

### 22.1. Quick Decision Table

| If the requirement is... | Consider designing as... |
|---|---|
| Sum amounts from known lines | Pure function taking a tuple of lines |
| Look up latest price in DB | I/O function with error contract and snapshot |
| Check if a token has expired | Pure function taking `expires_at` and `now` |
| Get current time | Clock-dependent operation at the boundary |
| Generate random codes | Effectful sampling; verify formatting separately |
| Deduct stock or process payment | Transactional update with deduplication |
| Cache expensive deterministic counts | Memoization when keys are complete and inputs stable |
| Return a quote to the user | Compose pure core with data-reading and HTTP layers |

## 23. Practice Exercises

Identify the **observable contract** rather than classifying a function by name alone. Exercises use Python 3 under the stated data assumptions.

**Exercise 1 — Basic Classification.**

~~~python
def f(x):
    return x * 2

def g(x):
    print(x)
    return x * 2
~~~

Which function is value-pure with no side effects? Why is the other impure?

**Exercise 2 — Global Variables.**

~~~python
count = 0

def get_number():
    global count
    count += 1
    return count
~~~

If `count=0`, what do two consecutive calls return? Would replacing the first call with a constant preserve final behavior?

**Exercise 3 — Referential Transparency.** With `square(5)`, can the expression be replaced by 25 in a pure calculation? With `random.random()`, why can we not arbitrarily replace every call with a fixed value?

**Exercise 4 — Input Mutation.** Is the following function pure? Write a version that does not mutate the input.

~~~python
def add_item(items, x):
    items.append(x)
    return items
~~~

**Exercise 5 — Mutable Defaults.** What happens when calling `add_bad("A")` then `add_bad("B")` from Section 6? Why does changing the default to `None` avoid hidden shared state yet fail to guarantee purity when a caller passes a list?

**Exercise 6 — Aliasing.** Given `a=[1,2]`, `b=a`, and `b.append(3)`, what is `a`? Why does binding another variable name not create a copy?

**Exercise 7 — Local Mutation.** `squares(numbers)` creates a local list, appends elements, and finally returns a tuple. Does that necessarily break purity? State the important assumption.

**Exercise 8 — Clocks.** Rewrite an `is_expired(expires_at)` function that reads the system clock into one testable with fixed data. For testing, pick one timestamp before and one equal to the deadline.

**Exercise 9 — Hidden Configuration.** Is a function that reads `TAX_RATE_PERCENT` from an environment variable to compute price pure with respect to `base_price`? How do you move that dependency into the function signature?

**Exercise 10 — Quotes.** Given `Line("A",2,10000)`, `Line("B",3,1500)`, a 10% discount, and 1200 shipping, compute subtotal, discount, and total under the Section 9 contract.

**Exercise 11 — Maximum Discount.** With lines having subtotal 2500, `discount_bps=10000`, and shipping 300, what is the final total? Can it be negative?

**Exercise 12 — Proving an Invariant.** From \(0\le discountBps\le10000\) and \(S\ge0\), prove `total>=0` under the lesson's formula; explain why using integer cents makes results more deterministic than adding binary floats in this model.

**Exercise 13 — Unit Tests vs. Integration Tests.** Which part of order creation can be tested by passing data directly? Which part needs testing with a repository/gateway or simulated environment?

**Exercise 14 — Dependency Injection.** If a function is passed a `clock` object and calls `clock()`, is it guaranteed pure? Distinguish passing a **timestamp** from passing a **time-fetching function**.

**Exercise 15 — Memoization.** Why can `fibonacci(10)` results be cached for reuse? Why is permanently caching `price_from_database("A")` error-prone if prices may change?

**Exercise 16 — Payment Retries.** If a client gets no response after calling `charge_card`, why is resending the same amount insufficient to prevent double charging? Name a required mechanism.

**Exercise 17 — Performance.** How much time does a pure tuple concatenation `items + (x,)` take for n elements under a reference-copying model? If repeated n times, what order can total work reach?

**Exercise 18 — Operating System.** Split "read a file and count non-empty lines" into two functions. Which has an I/O effect? Which can be tested with strings alone?

**Exercise 19 — DB and Concurrency.** The calculation `new_stock=old_stock-qty` can be pure, yet why does that not guarantee two concurrent orders keep stock non-negative?

**Exercise 20 — Module Design.** Propose placements for: validating HTTP requests, reading the price catalog, computing discounts, reserving stock, and sending notifications; identify which operations can belong to the pure core.

### Answers and Reference Notes

1. **`f`** is pure in the arithmetic model on valid arguments: it only computes `x*2`. **`g`** has a `print` effect despite returning the same value.
2. Two calls return **1, 2**, ending with `count=2`. Replacing the first call with a constant drops the increment, changing final state and the second call's result.
3. **Yes** for `square(5)`, because 25 is deterministic with no external effects. `random.random()` depends on and mutates generator state; replacing all calls with one constant changes behavior.
4. **Impure**, because it mutates the caller's list. You can write `def added(items:tuple,x): return (*items,x)` or build and return a new list without modifying the old one.
5. Results are **`["A"]`** and **`["A","B"]`** because the default list is reused; references returned earlier still point to the same list mutated by subsequent calls. Using `None` creates a fresh list when omitted, yet still `append`s to a caller-supplied list.
6. `a` becomes **`[1,2,3]`**. Both names reference one list; `b=a` does not copy.
7. **Not necessarily.** If the list is created fresh inside the function, never escapes before packing into a tuple, and affects no external data, mutation stays strictly local.
8. Write `is_expired(expires_at, now)`, returning `now>=expires_at`. With expiry `2030-01-01T00:00:00Z`, before expiry returns **False**, equal to expiry returns **True**.
9. **No**, because the environment tax rate can change. Change to `price_with_tax(base_price, tax_rate_percent)` and specify rounding/domain validity rules.
10. Subtotal \(2\times10000+3\times1500=\mathbf{24500}\); discount **2450**; total \(24500-2450+1200=\mathbf{23250}\) cents.
11. A 100% discount on items is **2500**, leaving **300** for shipping. Never negative within the specified domain.
12. Since \(D\) is rounded from a ratio in \([0,1]\) of non-negative integer S under the illustrative formula, \(0\le D\le S\). Hence \(T=S-D+shipping\ge0\). Integer cents avoid binary floating-point representation discrepancies in monetary sums; rounding rules must still be specified properly.
13. **`make_quote`** can be unit tested directly. Reading prices, saving orders, charging payment, and sending notifications need interaction and/or integration tests against appropriate dependencies.
14. **Not guaranteed.** Calling `clock()` still reads from a potentially changing source. Passing **`now` as a value** makes the time dependency explicit in the decision core.
15. Fibonacci is deterministic in n, so cached values remain valid for the same n. DB prices can change, so caching without expiration/versioning serves stale data.
16. The response may be lost **after the payment committed**. You need a logical transaction identifier (such as an **idempotency** key enforced consistently by the payment system) and retry handling.
17. Creating a concatenated tuple of n elements takes **\(\Theta(n)\)** time and memory once, under a reference-copying model. Concatenating from length 0 to n−1 step-by-step totals \(\sum_{i=0}^{n-1}\Theta(i+1)=\Theta(n^2)\).
18. `read_text(path)` is the **I/O** part, while `count_nonempty_lines(text)` processes only strings and can be tested with sample strings. Combining them creates an I/O-dependent operation.
19. Two requests may read the same old quantity and both write results, causing lost updates or overselling. You need **check-and-update at the concurrency boundary** via transactions, locks, or conditional updates.
20. HTTP validation, reading prices, reserving stock, and sending notifications belong in the **effectful communication/orchestration layer** (syntactic validation can partly be pure). **Computing discounts and quotes from resolved data** can live in the functional core. The shell handles coordination and transactional integrity.

## 24. Self-Assessment Checklist

- [ ] I can describe a function's contract including inputs, preconditions, results, and effects.
- [ ] I understand **pure functions** by value and **referential transparency**.
- [ ] I distinguish result determinism from **having no external effects**.
- [ ] I recognize globals, clocks, RNGs, config, files, networks, and DBs as potentially hidden dependencies.
- [ ] I understand why **reading external state** also complicates purity reasoning.
- [ ] I distinguish mutating **fresh local variables** from mutating **shared objects**.
- [ ] I can explain aliasing, shallow copying, and Python's mutable default argument trap.
- [ ] I know how to turn time or configuration dependencies into **explicit parameters**.
- [ ] I can write computational functions that do not mutate inputs and return clear value structures.
- [ ] I can analyze and verify output invariants of the illustrative quote function.
- [ ] I know how to place pure functions in a **functional core** and I/O in an **imperative shell**.
- [ ] I do not confuse dependency injection with automatically making every function pure.
- [ ] I can write data-driven unit tests, edge-case tests, and property tests for pure parts.
- [ ] I know when fakes/mocks and integration tests are needed for effectful functions.
- [ ] I distinguish **pure**, **idempotent**, and **concurrency-safe**.
- [ ] I understand cache limits when inputs or source data can change.
- [ ] I can analyze copying, memory, and I/O costs instead of assuming pure functions are always fast.
- [ ] I remember that real programs need side effects, yet we **must make them explicit, isolated, and controlled**.

**Key takeaway:** a pure function lets us reason about outputs **from arguments** without tracking every change in the outside world. That makes **composing contracts, testing, proving, and reusing results** easier. Yet real programs still require I/O, data writes, networking, and OS interaction; those side effects should be **moved to clear boundaries** and guarded by contracts, error handling, and suitable concurrency mechanisms. Thinking in terms of **pure computation core — effectful orchestration shell** is a reliable module-design discipline, not a promise that performance or correctness problems vanish on their own.
