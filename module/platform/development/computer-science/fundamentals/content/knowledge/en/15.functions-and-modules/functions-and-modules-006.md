# Modules, Public Interfaces, and Internal Details

When a program is only a few dozen lines, placing every function in one file may still be readable. Yet once an application handles orders, pricing, database writes, notifications, and networking, letting every part know how every other part works internally causes a change in one place to break many others.

Suppose a total-calculation function initially uses a loop, then gets optimized using another summation strategy. Must the code calling that function change? **No, provided the interface and committed behaviors stay intact.** Conversely, if the function arbitrarily switches units from dollars to cents, returns `None` instead of an integer, or raises an undocumented new error, callers can break even though the function name did not change.

That is why we separate **modules**, **public interfaces (APIs)**, and **implementation details**. This mindset belongs to computer science foundations because it connects abstraction with function contracts, program correctness, dependency graphs, testing, complexity, and how software interacts with operating systems, networks, and databases.

The goal of this lesson is designing clear module boundaries, using modules without depending on their implementation, and knowing when a change is a **safe refactor** versus a **contract change requiring coordination**.

## 1. Modules as Organizational Units and Responsibility Boundaries

Conceptually, a **module** is a software unit grouping related elements—functions, types, constants, objects, or state—and providing a defined way for other parts to use them.

In **Python**, a file `pricing.py` is a standard module; a package can hold multiple modules and subpackages. In other languages, a module may correspond to a namespace, library, compilation unit, or language-specific module construct. **Do not equate "module" with "a single file" in every language.**

A well-designed module typically has:

- **Clear responsibility:** e.g., pricing calculation, input validation, order persistence.
- **Usable interface:** callers know what to pass, what comes back, and how errors work.
- **Isolated internals:** algorithms, data structures, file layouts, or optimization mechanisms are not mandatory knowledge for callers.
- **Controlled dependencies:** which components are called, and in which direction dependencies point.

### Three Layers of an Example

An order-management program can be viewed as:

```text
       Ordering Application
               |
               | calculate_total(lines)
               v
   +--------------------------+
   | Public interface         |
   | of the pricing module    |
   +--------------------------+
               |
               v
   +--------------------------+
   | Internal details         |
   | - iterate data           |
   | - validate each line     |
   | - accumulate subtotal    |
   | - optimize if needed     |
   +--------------------------+
```

The application should depend on the meaning of `calculate_total`, not whether it uses `for`, `sum`, or another strategy underneath. That lets us change internals **without updating every call site**, as long as the contract holds.

### Modules Do Not Automatically Build Security Walls

Module boundaries are **design organization and encapsulation** tools. They do not turn internal data into secrets shielded from malicious code or code running in the same process. In Python especially, a leading underscore is a **privacy convention**, not a security access-control mechanism.

## 2. What Is a Public Interface?

A **public interface** is what a module deliberately permits other components to use, along with a commitment that such usage will continue to hold meaning.

An interface may include:

| Element | Example | What callers usually need to know |
| --- | --- | --- |
| Function name | `calculate_total` | Name and how to call it |
| Parameters | `lines`, `discount_minor` | Types, value domains, units, and meaning |
| Return type | `int` | Units, special cases, bounds |
| Intended errors | `ValueError` | When raised and how callers handle them |
| Side effects | Write data, send alerts | Does it modify state outside the function? |
| Ordering or timing | Enqueue task, synchronous processing | What is guaranteed upon return |
| Published cost or limits | `O(n)`, max payload | Affects caller's solution choice |

**A function signature is not the entire contract.** Two functions both typed `calculate_total(lines) -> int` still differ if one returns **major currency units** and the other **minor units (cents)**, or if one mutates inputs and the other does not.

### Interfaces Exist at Multiple Levels

A module can have interfaces toward:

- **Programmers consuming a library:** exported functions, classes, constants, exceptions.
- **Another component in the same app:** methods between classes/modules.
- **Out-of-process systems:** HTTP endpoints, RPCs, events, message schemas.
- **Operational environment:** CLI flags, config variables, input file formats.

This lesson focuses on **module programming interfaces**, yet the principle "outsiders depend only on contracts, not internals" applies equally to network APIs and databases.

## 3. Internal Details Do Not Mean Unimportant Details

**Internal details** are implementation choices used to fulfill committed behavior, which module consumers should not be forced to rely upon.

For instance, to sum line totals, the implementation might:

1. Loop line-by-line and increment a total.
2. Call a built-in summation helper.
3. Split data into batches and aggregate.
4. Push part of the calculation into the database when the contract and context allow.

Choices can differ significantly in **time, memory, and I/O**, yet all can return the same sum if semantics and published conditions hold.

However, "internal" **does not mean freely changeable without care**. For example:

- Switching algorithms so valid inputs produce different values → **breaks contract**.
- Switching from no logging to logging personal data → may violate privacy or security requirements.
- Switching from bounded response times to unbounded blocking → may violate operational contracts.
- Switching from non-mutating to sorting the input in place → callers observe differences.

A change is truly a **compatible implementation change** only when every behavior and guarantee callers may rely upon stays intact.

### Change Classification Table

| Change | Usually belongs to? | What to verify? |
| --- | --- | --- |
| Renaming local variables | Internal | Does not alter results |
| Switching `for` to `sum` | Potentially internal | Results, errors, ordering, promised complexity |
| Renaming a public function | Interface | Does it break callers? |
| Changing return value units | Public contract | Every call site may need updates |
| Adding a **required** parameter | Interface | Are existing calls still valid? |
| Changing currency rounding rule | Public semantics | Do actual monetary totals change? |
| Switching internal `list` to a tree | Potentially internal | Traversal order, results, timing, errors |
| Changing exceptions on invalid data | Potentially public change | Are callers catching the old exception? |

## 4. Running Example: A Pricing Module with an Explicit Contract

Suppose we want a module calculating **total order price in minor currency units** (integers), without handling taxes or currency conversion.

**Requirements specification:**

- Input is a sequence of `(unit_price_minor, quantity)` pairs.
- Each `unit_price_minor` and `quantity` is a non-negative integer.
- `discount_minor` is a non-negative integer, no larger than subtotal before discount.
- Output is an integer in minor units: subtotal minus discount.
- Input elements are not mutated.
- Contract-violating inputs are rejected with `TypeError` or `ValueError`.
- Empty sequence with zero discount returns 0.

A Python implementation:

```python
# pricing.py
from collections.abc import Iterable

__all__ = ["calculate_total"]


def _require_nonnegative_int(name: str, value: int) -> None:
    if type(value) is not int:
        raise TypeError(f"{name} must be an integer")
    if value < 0:
        raise ValueError(f"{name} must be non-negative")


def _line_subtotal(unit_price_minor: int, quantity: int) -> int:
    _require_nonnegative_int("unit_price_minor", unit_price_minor)
    _require_nonnegative_int("quantity", quantity)
    return unit_price_minor * quantity


def calculate_total(
    lines: Iterable[tuple[int, int]],
    discount_minor: int = 0,
) -> int:
    """Total amount in minor units; does not mutate input lines."""
    _require_nonnegative_int("discount_minor", discount_minor)

    subtotal = 0
    for unit_price_minor, quantity in lines:
        subtotal += _line_subtotal(unit_price_minor, quantity)

    if discount_minor > subtotal:
        raise ValueError("Discount exceeds subtotal")
    return subtotal - discount_minor
```

Caller code:

```python
# app.py
from pricing import calculate_total

lines = [(1250, 2), (300, 3)]
print(calculate_total(lines, discount_minor=200))
# (1250 * 2 + 300 * 3) - 200 = 3200
```

Here:

- **`calculate_total`** is the public operation used by the application.
- **`_require_nonnegative_int`** and **`_line_subtotal`** are internal helpers by naming convention.
- **`__all__`** lists names exported by `from pricing import *` in Python; it signals intended public surface, **not blocking** direct imports of other names.
- Internal helpers can be restructured without `app.py` knowing, as long as `calculate_total`'s contract holds.

**Important note:** Python `int` has arbitrary precision within resource bounds. Porting this algorithm to fixed 32/64-bit integers in another language requires adding overflow bounds before multiplication and addition. Integer minor units avoid binary float rounding on integer sums/products, though they do not solve taxes, percentage splits, or rounding by themselves.

### Invalid-Contract Inputs

```python
calculate_total([(100, -2)])  # ValueError
calculate_total([(100, 1)], discount_minor=200)  # ValueError
```

Callers can design forms to reject negative quantities or present clear error messages. Because the module specifies this behavior, callers need not inspect internal variables.

## 5. Function Contracts: Signatures, Semantics, Errors, and Side Effects

For a module to remain stable in use, API docs must explain **enough for callers to know what they may expect**. A standard view in program correctness is:

\[
\{P\}\ C\ \{Q\},
\]

where `P` is the precondition, `C` is the operation/program, and `Q` is the postcondition if the operation finishes normally. Real contracts also specify error paths and side effects.

For `calculate_total` in Section 4:

**Preconditions:** lines are pairs of non-negative integers; discount is a non-negative integer not exceeding subtotal.

**Postconditions:** returns:

\[
\mathrm{total}
=\sum_{i=1}^{n}(\mathrm{unitPrice}_i\times\mathrm{quantity}_i)
-\mathrm{discount}.
\]

**Side effects:** mutates no tuples, integers, or input data sources; however, if `lines` is an iterator/generator, traversing **consumes the iterator**. Thus "does not mutate input" **does not mean the same iterator can be traversed repeatedly**.

**Error paths:** out-of-range items or discounts raise the documented errors; an iterable raising I/O or arbitrary errors mid-iteration propagates the error without producing a result.

### Often-Forgotten Contract Elements

| Question | Example needing specification |
| --- | --- |
| Does input order matter? | Sorting, floating-point summation, output ordering |
| Can data be mutated? | `sort_inplace` mutates array, `sorted_copy` does not |
| Is the result a copy or reference? | Returning an internal list lets callers alter state |
| Can it be called repeatedly? | Reading a stream advances read position |
| What about empty inputs? | Empty sum = 0; empty average needs a policy |
| Is it concurrency-safe? | Can two threads call on the same object? |
| How are errors reported? | Exceptions, `Result` types, error codes, status flags |
| Are there performance constraints? | `O(n)`, auxiliary memory, timeouts, item limits |

Not every function needs a long spec. Detail should simply prevent **API users from guessing** behaviors that affect correctness.

### Docstrings Hold Contracts, Not Automated Verification

```python
def normalize_range(value: float, minimum: float, maximum: float) -> float:
    """Clamp value into [minimum, maximum].

    Requires: minimum <= maximum and all values are finite numbers.
    Returns: minimum if value < minimum, maximum if value > maximum,
             otherwise value.
    Modifies no external state.
    """
    if value < minimum:
        return minimum
    if value > maximum:
        return maximum
    return value
```

**Analyzing an intentional gap:** the docstring requires `minimum <= maximum` and finite values, yet the code **does not validate** them. Passing `NaN` or an inverted range violates the promise. Docs, type hints, and implementation must be **cross-checked**; none of the three automatically verifies the other two.

A version enforcing these checks adds:

```python
import math


def normalize_range_checked(value: float, minimum: float, maximum: float) -> float:
    if not all(math.isfinite(x) for x in (value, minimum, maximum)):
        raise ValueError("Values must be finite")
    if minimum > maximum:
        raise ValueError("minimum cannot exceed maximum")
    return min(max(value, minimum), maximum)
```

This shows **implementation details** include range validation, while **public behavior** encompasses commitments for valid inputs and rules for invalid inputs.

## 6. Namespaces, Imports, and Inter-Module Dependencies

**Namespaces** separate identifiers belonging to distinct functional areas. If two modules both define `parse`, module-prefixed names prevent ambiguity:

```python
import json
import urllib.parse

data = json.loads('{"count": 3}')
parts = urllib.parse.urlparse("https://example.org/items?page=2")
```

`json.loads` and `urllib.parse.urlparse` show clearly which module owns each operation. In Python, dots also signify accessing **attributes** of a module or package object.

### `import module` vs. `from module import name`

```python
import pricing

print(pricing.calculate_total([(250, 2)]))
```

compared with:

```python
from pricing import calculate_total

print(calculate_total([(250, 2)]))
```

Both are valid, with trade-offs:

- `import pricing` keeps the module name at call sites; when disambiguating multiple APIs, `pricing.calculate_total` clarifies context.
- `from pricing import calculate_total` brings the function directly into the current namespace; concise, yet more prone to name collisions.
- A name imported via `from ... import name` is a **binding to the object at import time**, not a live link that updates if the module attribute is later rebound.

For example:

```python
# config.py
TIMEOUT_SECONDS = 5
```

```python
# consumer.py
import config
from config import TIMEOUT_SECONDS

config.TIMEOUT_SECONDS = 10
print(config.TIMEOUT_SECONDS)  # 10
print(TIMEOUT_SECONDS)         # 5
```

`5` is an immutable integer bound to `TIMEOUT_SECONDS` inside the consumer module; rebinding `config.TIMEOUT_SECONDS` does not update the separately imported name. This differs from **mutating contents of a mutable object** referenced by two names.

### Avoid `import *`

```python
from pricing import *
```

Python uses `__all__` if defined, or selects public names per wildcard-import rules. However, `import *` **obscures where names come from**, risks shadowing names, and hides dependency graphs.

In application code, `import pricing` or explicit selective imports are clearer, especially across projects with similarly named modules.

## 7. Modules, Packages, and Python Directory Structure

As software grows, a module can become a package grouping related responsibilities. Illustrative layout:

```text
shop/
├── __init__.py
├── pricing.py
├── orders.py
├── persistence.py
└── _validation.py

app.py
```

`shop` is a regular package with `__init__.py`. Python also supports **namespace packages** without `__init__.py` under suitable conditions, though this example uses a regular package for clarity.

### Import Names vs. Relative Paths

Inside a properly configured package layout:

```python
# shop/orders.py
from .pricing import calculate_total
```

The leading dot in `.pricing` specifies a **relative import** within the current package. Running `shop/orders.py` directly as a standalone script outside package context can fail on relative imports because package context is missing.

One way to execute a package module with properly configured Python path/package context is:

```text
python -m shop.orders
```

This only makes sense when `shop.orders` is designed to run as an executable module and module search paths are configured. **There is no rule that every library module must be directly runnable.**

### Using `__init__.py` to Define the Package Surface

We can expose a function at package level:

```python
# shop/__init__.py
from .pricing import calculate_total

__all__ = ["calculate_total"]
```

Users can then write:

```python
from shop import calculate_total
```

**Re-exporting** spares callers from knowing which submodule (`pricing.py`) holds the function. However, it creates a **package-level commitment**: if you later rename or split `pricing.py`, the package must keep providing `calculate_total` to preserve compatibility.

### Packages Do Not Necessarily Match Service Boundaries

A Python package groups modules in one process, whereas a **service** in distributed systems is an independently deployed component communicating over a network. Libraries, modules, packages, processes, and services are **organizational units at different layers**.

Turning a package function into an HTTP API is a major shift: it adds serialization, latency, timeouts, authentication, retries, and network failures. Never treat it as merely "moving code somewhere else."

## 8. Import Lifecycle and Module-Load Side Effects

In Python, when a module is first imported normally, **module-level code** executes to create names, objects, and module state. The module is cached in `sys.modules` so subsequent imports reuse it, barring explicit reloads or custom loaders.

Example prone to side-effect issues:

```python
# bad_notifications.py
print("Loading module")
connection = connect_to_external_service()
send_startup_notification(connection)
```

If a test file merely imports one function from this file, it **opens connections or sends alerts at import time** before any business call runs. That makes programs unpredictable, hard to test, and prone to failing when environment configs are absent.

### Separating Definitions from Execution

```python
# notifications.py
def send_startup_notification(connection) -> None:
    # Performs behavior only when explicitly requested.
    connection.send("service started")


def main() -> None:
    connection = create_connection_from_config()
    send_startup_notification(connection)


if __name__ == "__main__":
    main()
```

`create_connection_from_config` and `connection.send` are **interface illustrations** needing concrete implementations in a real app. The point: on ordinary **module import**, code inside `if __name__ == "__main__":` does not execute; when run as the main program, it executes.

### What Is Reasonable at Module Top Level

- Declaring immutable constants.
- Defining functions, classes, types, and exceptions.
- Lightweight, pure configuration independent of external resources.

What warrants caution:

- Opening network or database connections.
- Writing/deleting files.
- Starting workers or threads.
- Reading secrets and crashing on unconfigured environments.
- Running expensive computations.

Import-time side effects are not forbidden under all circumstances, yet they must be **intentional, documented, and aligned with application lifecycle**.

## 9. Dependency Graphs: Who May Know About Whom?

A multi-module project can be modeled as a **directed graph**:

- Each vertex is a module or module group.
- An edge `A → B` means `A` uses an interface of `B` or depends on `B`.

For example:

```mermaid
flowchart TD
    UI["Application / user interface"] --> Checkout["checkout"]
    Checkout --> Pricing["pricing"]
    Checkout --> OrderAPI["Order storage interface"]
    SQLite["SQLite implementation"] --> OrderAPI
    Memory["In-memory implementation"] --> OrderAPI
```

This is a **conceptual dependency diagram**, not claiming Python automatically reverses imports from SQLite toward a protocol layer. Concrete implementations may import the protocol for static type checks or simply implement matching methods structurally.

### Cohesion and Coupling

Two helpful properties when splitting modules:

**Cohesion:** do functions inside one module serve one related responsibility? `pricing` holding pricing rules makes sense; `pricing` also handling UI rendering, networking, and system logging mixes too many roles.

**Coupling:** how many details of another module does this module know and rely on? If `checkout` accesses `database._connection._cursor`, swapping database libraries breaks `checkout`.

The goal is not **eliminating all dependencies**—programs must collaborate to work—but **pointing dependencies toward small, stable contracts**.

### How Changes Propagate

Compare two layouts:

```text
Detail-coupled design:
UI -> checkout -> sqlite_driver -> concrete schema
                 \-> pricing._internal_discount_table

Contract-coupled design:
UI -> checkout -> OrderRepository (interface)
               -> calculate_total (pricing interface)
SQLiteRepository -> OrderRepository
```

In the second layout, swapping SQLite for another technology **can** require replacing only the Repository implementation and startup wiring, provided transaction, error, and data guarantees hold. If the new backend lacks equivalent consistency guarantees, swapping is no longer purely internal.

### Cyclic Dependency Graphs

A module graph is easier to understand when major relationships form layers without needless cycles. If `A` depends on `B` and `B` depends on `A`, both become hard to initialize independently, test, and evolve separately.

**Not every cycle is automatically buggy**, yet dependency cycles are a strong signal to re-examine responsibility boundaries and import choices.

## 10. Circular Imports: Broken Example and Fixes

Suppose we have two Python modules:

```python
# a.py
from b import make_b


def make_a():
    return "A"
```

```python
# b.py
from a import make_a


def make_b():
    return "B"
```

While `a.py` is importing `b`, `b` tries to fetch `make_a` from `a` before `a` has reached the `def make_a()` line. In normal execution, this triggers a **partially initialized module** error.

### Why Not Just "Re-import"?

In Python, a module enters the import cache while its loading/initialization is still underway. Module A importing B before A finishes leaves B seeing A missing expected names.

Moving imports inside functions sometimes sidesteps startup failures, yet **does not necessarily fix the design flaw**: the two modules remain tightly coupled and hard to isolate.

### Meaningful Ways to Reorganize

1. **Extract shared definitions** into a third module depending on neither A nor B.
2. **Invert dependencies toward an interface** placed in a common layer, passing concrete implementations from outside.
3. **Merge the two modules** if they actually serve one cohesive responsibility lacking a meaningful seam.
4. **Guard type-only imports** using non-runtime typing syntax where supported by Python version and static type checkers.

Extracting shared definitions:

```text
Before: a -> b -> a

After:  a -> shared
        b -> shared
```

Creating extra files is not always better. If a giant `shared.py` accumulates unrelated scraps, **cohesion** worsens. Choose boundaries around concepts and reasons to change.

## 11. Dependency Injection: Supplying Capabilities Instead of Hard-Coding Implementations

**Dependency injection (DI)** provides needed dependencies from outside rather than hard-coding their creation inside the consuming module. Core logic depends on an **interface**, while the application chooses concrete implementations at initialization.

For instance, order checkout needs to save a record. We define a protocol:

```python
# repository_api.py
from typing import Protocol


class OrderRepository(Protocol):
    def save(self, order_id: str, total_minor: int) -> None:
        """Save order by ID per published semantics."""
        ...
```

Business module does not construct a SQLite connection itself:

```python
# checkout.py
from repository_api import OrderRepository
from pricing import calculate_total


def checkout(
    repository: OrderRepository,
    order_id: str,
    lines: list[tuple[int, int]],
) -> int:
    if not order_id:
        raise ValueError("Order ID cannot be empty")

    total_minor = calculate_total(lines)
    repository.save(order_id, total_minor)
    return total_minor
```

An in-memory implementation:

```python
# memory_repository.py
class MemoryOrderRepository:
    def __init__(self) -> None:
        self.orders: dict[str, int] = {}

    def save(self, order_id: str, total_minor: int) -> None:
        self.orders[order_id] = total_minor
```

At application assembly:

```python
# app.py
from checkout import checkout
from memory_repository import MemoryOrderRepository

repo = MemoryOrderRepository()
total = checkout(repo, "ORDER-001", [(2000, 2), (500, 1)])
print(total)                 # 4500
print(repo.orders["ORDER-001"])  # 4500
```

`checkout` never inspects `repo.orders` and does not know how `save` works. Swapping in a SQL repository leaves `checkout` untouched if the new implementation honors the required **storage contract**.

### Distinguishing Syntax from True Contract

The `Protocol` above defines method signatures, yet leaves key questions unanswered:

- If `order_id` already exists, does `save` overwrite, reject, or check version?
- When `save` returns, is data durably flushed or merely buffered?
- If the DB disconnects, what exceptions are raised?
- Are multi-step transactions supported across operations?

Thus two repositories sharing `save` **are not necessarily drop-in replacements** if transaction and failure semantics differ. DI improves **software modularity**, yet cannot reconcile differing **system semantics**.

### When Is Complex DI Unnecessary?

A short script with a single execution path and no need to swap/mock data sources can call small functions directly. Building interfaces and adapters around every addition adds code and cognitive overhead.

Introduce abstraction boundaries when there is a **concrete reason**: multiple implementations, isolated testability, likely changing data sources, or isolating I/O and state.

## 12. Pure Modules vs. Side-Effecting Modules

A function is **pure** when, in the chosen model, identical inputs produce identical outputs and it causes no observable side effects beyond its return value.

For example:

```python
def apply_discount(subtotal_minor: int, discount_minor: int) -> int:
    if subtotal_minor < 0 or not 0 <= discount_minor <= subtotal_minor:
        raise ValueError("Invalid values")
    return subtotal_minor - discount_minor
```

This is trivial to test without a DB, clock, or network. Conversely:

```python
def store_payment(database, order_id: str, amount_minor: int) -> None:
    database.execute(
        "INSERT INTO payments(order_id, amount_minor) VALUES (?, ?)",
        (order_id, amount_minor),
    )
```

depends on a **concrete database interface**, has side effects, can fail on I/O, and needs transaction management. The `?` placeholder syntax belongs to certain SQL APIs (like SQLite); never assume every driver shares it.

### Separating the Pure Core from the I/O Boundary

A pragmatic organization:

```text
                    +------------------+
HTTP / CLI / UI --->| Input/validation |
                    | orchestration    |
                    +--------+---------+
                             |
                     +-------v-------+
                     | Pure          |
                     | computation   |
                     +-------+-------+
                             |
                    +--------v--------+
                    | Storage/network |
                    | side effects    |
                    +-----------------+
```

Business calculation rules can be tested across thousands of inputs **without real connections**. Connection layers are verified separately with integration tests checking latency, transactions, timeouts, and permissions.

There is no rule that every module must be pure. File-writing and HTTP modules exist to perform I/O. What matters is **identifying side effects clearly** and keeping them inside manageable boundaries.

### Resource Handling Is Part of the Contract

A function `read_report(path)` might promise to **close the file** upon reading. If a refactor accidentally leaves file descriptors open, that is a resource-management bug even if the returned string matches.

Constructs like `with open(...) as file:` in Python clarify resource lifetimes. Database and network modules likewise must specify who opens/closes connections, connection-pool reuse, and concurrency safety.

## 13. Testing Through the Public Interface Instead of Internal Structure

A module may be refactored repeatedly: changing loops, introducing new data structures, renaming helpers. If tests depend on **local variables or underscore-prefixed helpers**, those tests break even when public behavior stays intact.

### Black-Box Contract Testing

For `pricing.calculate_total`:

```python
from pricing import calculate_total


def test_calculate_total() -> None:
    assert calculate_total([]) == 0
    assert calculate_total([(100, 0)]) == 0
    assert calculate_total([(250, 2), (100, 3)]) == 800
    assert calculate_total([(250, 2), (100, 3)], 50) == 750
```

The test need not know whether `_line_subtotal` exists. It tests outputs against the published formula.

### Testing Error Paths Is Also Interface Testing

```python
import pytest
from pricing import calculate_total


def test_invalid_discount() -> None:
    with pytest.raises(ValueError):
        calculate_total([(100, 1)], discount_minor=200)


def test_negative_quantity() -> None:
    with pytest.raises(ValueError):
        calculate_total([(100, -1)])
```

This test code uses **pytest** syntax and requires pytest installed to run. Crucially, `ValueError` on these inputs is part of the contract callers rely on.

### Property-Based Testing: Checking Laws Beyond Examples

With non-negative integers and zero discount, the total of two concatenated line lists equals the sum of each list's total:

\[
\operatorname{total}(A+B,0)
=\operatorname{total}(A,0)+\operatorname{total}(B,0).
\]

Another relation:

\[
\operatorname{total}(A,0)\ge0.
\]

These properties can be tested across many randomly generated valid datasets. **A finite test suite is not a full mathematical proof**, yet it excels at finding counterexamples when implementations change.

### When Are Tests on Internals Useful?

There is no absolute ban on testing private helpers. For complex internal algorithms, direct unit tests assist debugging, verify algorithmic invariants, and catch precision bugs early. Still, remember those tests **couple to internal organization**, so failures during refactoring do not necessarily mean the public API broke.

A balanced strategy:

1. **Contract tests** protect public behavior across implementation changes.
2. **Internal unit tests** support developing tricky algorithms and structures.
3. **Integration tests** verify modules collaborating with real databases, networks, and files.
4. **End-to-end tests** validate business flows under stated environment assumptions.

## 14. Interfaces Across Different Languages

Separating public from internal is not Python-specific. Different languages express boundaries differently.

### JavaScript ES Modules

```javascript
// pricing.js
function validateQuantity(quantity) {
  if (!Number.isSafeInteger(quantity) || quantity < 0) {
    throw new RangeError("Invalid quantity");
  }
}

export function lineTotalMinor(priceMinor, quantity) {
  if (!Number.isSafeInteger(priceMinor) || priceMinor < 0) {
    throw new RangeError("Invalid priceMinor");
  }
  validateQuantity(quantity);
  const result = priceMinor * quantity;
  if (!Number.isSafeInteger(result)) {
    throw new RangeError("Result exceeds safe integer range");
  }
  return result;
}
```

```javascript
// app.js
import { lineTotalMinor } from "./pricing.js";

console.log(lineTotalMinor(1250, 3)); // 3750
```

Here `lineTotalMinor` is **exported** while `validateQuantity` is not. Standard ESM consumers cannot import unexported names through the module interface.

**Arithmetic note:** JavaScript `Number` represents integers exactly only within the safe integer range. Checking `Number.isSafeInteger(result)` catches unsafe products here, yet for **exact mathematical sums across arbitrarily large inputs**, use `BigInt` or appropriate arithmetic **before** precision-losing operations occur. Do not rely on post-rounding checks as a general integer-arithmetic solution.

### Java and Access Modifiers

In Java, `public`, `protected`, package-private (no modifier), and `private` restrict member access per language rules. A public class can keep state `private` and expose only `public` methods.

```java
public final class Counter {
    private int value = 0;

    public void increment() {
        value++;
    }

    public int getValue() {
        return value;
    }
}
```

This guards access to `value` in ordinary Java source code, yet **does not ensure concurrency safety**: two threads calling `increment()` simultaneously can lose updates. Moreover, `int` can overflow. Access boundaries and correctness/concurrency contracts are separate dimensions.

### C/C++ and Header/Source Files

In many C/C++ projects, header files publish **declarations** of functions/types usable by other modules, while source files hold implementations.

```c
/* pricing.h */
#ifndef PRICING_H
#define PRICING_H

int line_total_checked(int unit_price, int quantity, int *out);

#endif
```

```c
/* pricing.c */
#include "pricing.h"
#include <limits.h>

int line_total_checked(int unit_price, int quantity, int *out) {
    if (out == 0 || unit_price < 0 || quantity < 0) return -1;
    if (quantity != 0 && unit_price > INT_MAX / quantity) return -1;
    *out = unit_price * quantity;
    return 0;
}
```

This interface returns status **0 on success, −1 on error**, writing the result via `out`. Document clearly whether `*out` changes on error; above, errors return before assigning, leaving `*out` untouched.

Header/source separation aids organization and compilation, yet **does not automatically seal all symbols** at binary link level. Compiled libraries also involve **ABI (Application Binary Interface)** concerns, symbol visibility, and struct layout compatibility across versions.

### Quick Comparison

| Language/mechanism | Tools for public/internal | Key reminder |
| --- | --- | --- |
| Python | Modules, packages, `__all__`, `_name` convention | Internals are largely convention, not a security barrier |
| JavaScript ESM | `export` and `import` | Only exported names form the standard ESM module interface |
| Java | `public`, `private`, modules/packages | Access modifiers differ from behavioral or concurrency guarantees |
| C/C++ | Headers, linkage, namespaces, visibility, modules where supported | Source API and binary ABI require separate care |

The shared goal is **letting users know what is committed**, not forcing one syntax across all languages.

## 15. API Evolution and Backward Compatibility

When other consumers—including sibling modules in the same repo—use a module, changing its interface can force caller updates. Classify changes as:

- **Compatible change:** existing valid calls keep receiving committed behavior, e.g., faster speed with identical outputs.
- **Conditionally compatible change:** adding optional parameters with sensible defaults, while checking positional calls, error paths, and environments.
- **Breaking change:** removing public names, reordering required parameters, changing return units, altering exception semantics, or changing side-effect contracts.

### Example Incompatible Change

Initially:

```python
def calculate_total(lines, discount_minor=0) -> int:
    ...
```

Someone changes it to:

```python
def calculate_total(lines, tax_rate, discount_minor=0) -> int:
    ...
```

Existing calls like `calculate_total(lines, 200)` now pass `200` as `tax_rate` instead of `discount_minor`. Even if the code runs, results are **semantically wrong**.

Safer evolution strategies:

- Keep the old signature and add **keyword-only** parameters with defaults.
- Introduce a new function for the new rule while keeping the old one during a transition period.
- Emit `deprecation` warnings with migration guidance.
- Keep regression tests for prior-version call patterns.

### Example Adding a Keyword-Only Parameter

```python
def calculate_total(
    lines,
    discount_minor=0,
    *,
    shipping_minor=0,
) -> int:
    ...
```

`shipping_minor` can only be passed by name, leaving the second positional argument of existing calls intact. Maintainers must still specify units, validity, ordering, and errors; **syntactic compatibility does not prove semantic compatibility**.

### Semantic Versioning and Its Limits

Libraries often use **Semantic Versioning** (`MAJOR.MINOR.PATCH`) to communicate change levels for a **defined public API**:

- MAJOR: incompatible changes.
- MINOR: compatible feature additions.
- PATCH: compatible bug fixes.

This is a **versioning convention**, not an automated correctness guarantee. A PATCH release can still introduce regressions; if no public API is defined, changes cannot be classified meaningfully.

### "Error Behavior" Is Also Part of the API

Suppose a module used to return `None` when a key was missing, then switches to raising `KeyError`. Callers may have written:

```python
result = repository.find("ID-100")
if result is None:
    show_not_found()
```

After the change, the `if` branch never runs on missing keys because the exception unwinds past it. That is a **public change** even though the method name and success return type stayed identical.

### When Can Internal Changes Still Break Consumers?

If callers **secretly depended** on `pricing._line_subtotal`, renaming that internal helper breaks them. Two lessons follow:

1. API providers must **publish boundaries** and honor commitments.
2. Consumers must **avoid depending on uncommitted details** unless knowingly accepting the risk.

"It worked in the previous version" does not turn every internal attribute into a supported long-term commitment.

## 16. Modules at OS, Network, and Database Boundaries

Module boundaries shield business code from **low-level infrastructure mechanics**, yet I/O realities do not disappear. Module contracts must reflect system failure modes.

### 16.1. Operating System and File Resources

Suppose the public API is:

```python
def load_settings(path: str) -> dict[str, str]:
    ...
```

Simply promising "reads settings from a file and returns a dict" omits:

- Which encoding? UTF-8 or something else?
- If the file is missing, raise `FileNotFoundError`, return defaults, or create a new file?
- What error fires for malformed content?
- Does the API open and close the file descriptor within the call?
- Can it handle huge files, or are there size limits?
- If another process edits the file mid-read, is snapshot consistency needed?

**How the file is read** (`open`, buffering, line parser) can stay internal, whereas **input format, outputs, errors, and consistency guarantees** belong in the contract if callers depend on them.

### 16.2. Databases and Transactions

An interface call:

```python
repository.save(order_id, total_minor)
```

looks like setting a key in a Map, yet when backed by SQL:

- Connections can drop or time out.
- Unique constraints or foreign keys can fail.
- Operations may require transactions for atomicity.
- Reading immediately after writing depends on consistency, transaction isolation, and connections used.
- Concurrent processes can race on the same record.

If the application needs "save order and deduct stock, or fail both together," a lone `save` method is insufficient. Design explicit **transaction boundaries** or higher-level transactional operations.

### 16.3. Networks and Timeouts

A remote call interface:

```python
result = payment_service.charge(request)
```

differs from in-memory computation because it can suffer:

1. **Timeouts:** caller receives no reply in time.
2. **Uncertain outcomes:** server processed the work, yet the response dropped.
3. **Retries:** resending can duplicate side effects.
4. **Rate limits:** downstream service rejects current request rate.
5. **Partial failure:** one step succeeds while another fails.

A good contract distinguishes **success, definite failure, and unknown outcome due to transport failure** when the business requires it. For side-effecting calls like charging money, use idempotency keys or reconciliation—never blind "retry on every error."

### 16.4. Synchronous vs. Asynchronous Interfaces

A synchronous function returns the value directly:

```python
def read_record(record_id: str) -> dict:
    ...
```

An asynchronous coroutine:

```python
async def read_record_async(record_id: str) -> dict:
    ...
```

cannot be swapped in by merely changing `def` to `async def` without updating callers. In Python, calling a coroutine function returns a **coroutine object**; callers generally must `await` it in an async context or schedule it. That is an **interface and lifecycle change**, not an internal optimization.

Furthermore, an `async` module performing long blocking synchronous I/O inside still stalls the event loop. Asynchrony must be designed and tested end to end.

### System Boundary Summary Table

| Infrastructure | Details that can stay hidden | Behaviors usually needing disclosure |
| --- | --- | --- |
| Files / OS | Parser, buffering, chunked reading | Encoding, permissions, I/O errors, limits, resource closure |
| SQL / Database | Driver, internal SQL, specific connections | Types, locks, transactions, consistency, errors |
| HTTP / RPC | Client library, internal serialization, pools | Timeouts, retries, auth, idempotency, payload limits |
| Cache | Hash tables, eviction internals | Freshness, TTL, cache errors, access scoping |
| Message queue | Broker, storage, partition count | Ordering, redelivery, acks, durability, deduplication |

## 17. Performance: Module Boundaries Have Costs, Yet Can Improve Design

A small in-process function call costs orders of magnitude less than allocating large objects or making HTTP calls. Never treat **"every function is a module"** or **"every module is a service"** as mechanical rules.

### Do Not Just Count Lines of Code

`calculate_total` over `n` lines takes `O(n)` additions/multiplications in a unit-cost arithmetic model. Yet if another implementation queries the database **for each line item**, end-to-end latency is dominated by:

\[
T(n)\approx n\cdot L_{\mathrm{roundtrip}}+T_{\mathrm{CPU}}+T_{\mathrm{transfer}},
\]

where `L_{\mathrm{roundtrip}}` is per-roundtrip overhead/latency assuming sequential calls. Both might look like "one `for` loop," yet real performance differs drastically.

### Interfaces Can Enable Optimization

Suppose a storage module exposes:

```text
load_one(id) -> record
load_many(ids) -> list[record]
```

An application needing 1,000 keys can call `load_many` to cut round trips if the backend supports batching. Adding a batch operation **expands the public surface for real operational need**, rather than staying purely internal.

However, `load_many` must specify:

- Does output order match input key order?
- Are missing keys omitted or marked with missing entries?
- Does a duplicated key return one or two entries?
- Does a partial failure abort the entire batch?
- What is the maximum keys per call?

Skipping the new contract while optimizing requests invites data bugs.

### Should You Publish Big-O Guarantees?

If a lookup structure promises `O(\log n)` worst-case and callers rely on that bound, swapping to a linear `O(n)` scan **breaks a guarantee** even though lookup values match. Distinguish:

- **Functional behavior:** returned values are accurate.
- **Committed non-functional behavior:** time, memory, or latency bounds.

Do not promise `O(1)` universally when true complexity is **expected/amortized `O(1)`**. Unqualified performance claims mislead callers.

### Avoid Premature Optimization

Splitting modules by responsibility makes profiling each part straightforward. When profiling finds a DB bottleneck, optimize storage or round trips **behind the repository boundary**. Conversely, slicing every small calculation into an RPC introduces severe overhead.

Proper workflow: **specify → design boundaries → test correctness → measure → optimize bottlenecks → regression test**.

## 18. Designing a Module from a New Requirement

Suppose the team needs a feature **finding overdue orders** to display to admins and send reminders.

### Step 1 — Write Caller Requirements

For example:

> "Return incomplete orders whose `deadline` precedes `now`, ordered by ascending deadline, up to `limit` items."

Clarify dates/times, time zones, `<` vs. `<=`, permissions, and whether stable snapshots are needed while data mutates.

### Step 2 — Propose the Public API

```python
def find_overdue_orders(
    now_utc: int,
    limit: int = 100,
) -> list[OrderSummary]:
    ...
```

Here `now_utc` is agreed to be integer UTC seconds since a published epoch; `OrderSummary` is a record type defined/published alongside the interface.

Additional specification:

- `limit` is an integer in `1..500`.
- Only incomplete orders with `deadline < now_utc`.
- Sorted by ascending `deadline`, ties broken by ascending `order_id`.
- Empty list if no orders match.
- Connection failures map to a documented error type callers can handle.

### Step 3 — Keep Query Details Behind the Interface

Internally, the implementation may:

- Use SQL with indexes on status, deadline, and ID.
- Use an in-memory Map with an ordered data structure.
- Call another storage service API.

These differ in speed and cost, yet swapping implementations must preserve **filtering, ordering, limits, and error rules**.

### Step 4 — Separate Reminder Sending

Finding overdue orders and **sending reminders** do not belong forced inside one function:

```text
find_overdue_orders(...) -> list of orders
send_reminder(order_id)   -> delivery outcome
```

Combining them causes a caller simply viewing the list to accidentally email customers. Separating operations lets callers control **when side effects occur**.

### Step 5 — Plan Test Paths

- Test filter logic on plain data without SQL.
- Test boundary `deadline == now_utc`.
- Test tie-breaking when two orders share a deadline.
- Test `limit=0`, `limit=500`, and `limit=501`.
- Test DB failure, timeout, and empty result sets.
- Test authorization if exposed externally.

This exemplifies a **public interface specific enough** for callers to trust while leaving internal storage and algorithms replaceable.

## 19. Misconceptions Leading to Hard-to-Maintain Designs

### "Putting every function in its own file gives good modular architecture"

No. Splitting into many files organizes code, yet does not create **responsibility boundaries**. If a tiny change forces edits across 20 mutually calling files, modularization increased coupling instead of reducing it.

### "Functions starting with an underscore in Python cannot be called outside"

False. `_helper` is a **convention** signaling non-supported internals; Python still allows `from module import _helper` in most cases. Naming conventions communicate boundaries, not security enforcement.

### "Having `__all__` locks down everything else"

No. `__all__` controls wildcard imports (`from module import *`) and documents public intent. It does not block `module._helper`. Access control requires actual authorization mechanisms beyond naming conventions.

### "Type hints alone prove an API is correct"

No. Static type hints catch type mismatches, yet cannot enforce `quantity >= 0`, "sorted by ascending deadline," "never mutates input," or "durable persistence."

### "Two methods with the same name and return type are interchangeable"

No. `save(id,value)` in RAM vs. SQL differ in transactions, timeouts, durability, and consistency. Substitutability depends on **all behaviors the application relies upon**.

### "Everything in a module is public if it can be imported"

Do not design that way. **The public API is the supported, documented surface**, distinct from arbitrary runtime symbols reachable via import. Consumers should stick to official docs and contracts.

### "Switching `for` to `sum` is always just a refactor"

Often yes, yet verify numeric types, order of evaluation, exceptions, and source side effects. For example, changing floating-point addition order alters trailing bits; iterating twice over a single-pass iterator breaks on the second pass.

### "A module imports once, so any initialization code is safe"

No. Imports happen in test runners, reloads, worker processes, or custom hooks. Opening connections, sending notifications, or writing files at module scope creates hard-to-control import side effects.

### "All circular imports are solved by moving imports inside functions"

Deferring imports delays startup errors, yet leaves responsibility coupling intact. If two modules mutually depend conceptually, **extract shared parts, invert dependencies, or merge the modules**.

### "More interfaces always make code more maintainable"

No. An interface with no substitutability need, no distinct contract, and only one implementation adds indirection noise. Every abstraction layer needs a **clear purpose and obligation**.

### "Async is just an internal speedup without API changes"

Changing `def` to `async def` in Python alters how callers invoke and await results. Callers and tests must adapt; it is not a purely internal change.

### "No need to document errors because callers can catch `Exception`"

Catch-all exception blocks hide programming bugs, infrastructure outages, and ambiguous failures. Contracts must distinguish **actionable caller errors** from internal faults that should not be blindly swallowed.

### "Testing through the public interface guarantees the module is bug-free"

No. Tests may miss edge cases, invalid data, call ordering, or realistic loads. Contract tests preserve substitutability, yet must pair with invariant reasoning and integration tests.

### "Modules can hide all performance costs"

No. If an app calls a network API thousands of times, latency dominates. You may need to **expand the interface** with batching, streaming, or redesign. Good abstraction does not erase physical constraints.

## 20. Practice Exercises

Work through each exercise before reading the answers. Specify: **who uses the module, what is committed on the interface, what is an implementation choice, and when a change breaks the contract.**

**Exercise 1 — Classifying Components.** For `pricing.py` in Section 4, classify `calculate_total`, `_line_subtotal`, `__all__`, and local variable `subtotal` as public or internal. Does `__all__` block `from pricing import _line_subtotal`?

**Exercise 2 — Changing Computation.** A team converts `calculate_total` from a `for` loop to `sum`. Which invariants must hold for this to be a compatible implementation change? Give an error scenario if `lines` is a generator with side effects.

**Exercise 3 — Input Validation.** For `calculate_total([(100, 2)], discount_minor=300)`, what is the subtotal, and what must the function do per contract? What about an empty list with 0 discount?

**Exercise 4 — Namespaces.** `json_codec` and `binary_codec` both define `decode`. Compare `import json_codec` vs. `from json_codec import decode` when a program also uses `binary_codec.decode`.

**Exercise 5 — Import Name Binding.** Suppose `config.TIMEOUT_SECONDS = 5`. Another module runs `from config import TIMEOUT_SECONDS`, then `config.TIMEOUT_SECONDS = 10` in the same process. If `5` is an `int`, does the separately imported `TIMEOUT_SECONDS` become `10`?

**Exercise 6 — Circular Imports.** `orders.py` imports a function from `notifications.py` at the top; `notifications.py` imports a constant defined after that import in `orders.py`. What error can occur? Propose two architectural fixes.

**Exercise 7 — Spotting Breaking Changes.** A function initially has `def find_user(id: str) -> User | None` returning `None` if absent. The new version raises `KeyError`. Is this purely internal? Why?

**Exercise 8 — Dependency Injection.** With `checkout(repository, order_id, lines)` in Section 11, what benefits come from passing `MemoryOrderRepository` in tests and `SQLiteOrderRepository` in production? Name at least two semantic differences to verify before swapping.

**Exercise 9 — Import-Time Side Effects.** A module sends a "Service started" email upon import. What happens when a test runner imports it to test one function? Propose a reorganization.

**Exercise 10 — Errors vs. Meaningful Outputs.** A Map has `get(k) -> Value | None`. If `None` is also a storable value in the Map, why is this signature insufficient to distinguish "missing key" from "stored value is `None`"? Propose an alternative contract.

**Exercise 11 — Contract Tests.** Write at least five test scenarios for `calculate_total` via its public API, covering success, empty, and error inputs. Why is testing `_line_subtotal` alone insufficient?

**Exercise 12 — Arithmetic Across APIs.** Version 1 returns totals in **minor units**; version 2 divides by 100 and returns a `float` in major units. Why is this a semantic break even if users see "the same monetary amount"?

**Exercise 13 — Performance Contracts.** A lookup module promises `O(\log n)` worst-case, then switches from a balanced tree to a linear scan. Even if returned values match, can it violate its contract?

**Exercise 14 — Sync vs. Async.** Switching a Python function from `def read_item(id)` to `async def read_item(id)`, does `item = read_item("A")` still receive the record immediately? What must change?

**Exercise 15 — System Dependencies.** Why are an in-memory Map and a networked key–value store with identical `get` and `put` signatures not automatically drop-in replacements? Name at least three extra requirements to specify.

**Exercise 16 — Module Design.** An app finds overdue orders and sends reminder emails. Why does splitting `find_overdue_orders` and `send_reminder` prevent unintended side effects? If reminders must send at most/exactly once, what else is required?

**Exercise 17 — Package Boundaries.** A package `shop` wants to expose `calculate_total` at package level. How should `__init__.py` be structured? If `pricing.py` is later renamed, what must stay intact so package-level imports don't break?

**Exercise 18 — Design Problem.** An API initially has only `load_one(id)`. Clients repeatedly fetch 5,000 items over the network. Should `load_many(ids)` be added? Analyze performance, missing keys, result ordering, and request limits.

### Answers and Reference Notes

**Exercise 1.** `calculate_total` is public API; `_line_subtotal` is an internal helper by Python convention; `subtotal` is a local variable outside the interface. `__all__` controls `from pricing import *` exports, yet **does not block** direct import of `_line_subtotal`. Callers should still avoid relying on private names for long-term compatibility.

**Exercise 2.** Output values and units, error checks, input handling, side effects, and promised complexity guarantees must hold. Using `sum(f(x) for x in lines)` may be compatible; however, if the new implementation iterates `lines` once to count and a second time to sum, **a generator is exhausted on the first pass**, corrupting results. Reordering steps when `lines` yields items via I/O can also alter side-effect ordering.

**Exercise 3.** Subtotal is `100*2=200` minor units; discount `300` exceeds subtotal, so the function must **raise `ValueError`** rather than returning a negative total. For an empty list and zero discount, the result is **0**.

**Exercise 4.** `import json_codec` enables `json_codec.decode(...)`, avoiding confusion with `binary_codec.decode(...)`. `from json_codec import decode` places `decode` directly in the namespace, risking shadowing if `decode` is imported from the second module. Prefer clear origin qualification.

**Exercise 5.** No. The separately imported `TIMEOUT_SECONDS` stays bound to integer `5`, whereas `config.TIMEOUT_SECONDS` is `10`. To always read the module's current attribute value, use `import config` and read `config.TIMEOUT_SECONDS`.

**Exercise 6.** Importing from a **partially initialized module** can fail because the constant is not yet defined when the second module loads. Fixes: extract the shared constant/logic into a third module depending on neither, or invert dependencies by passing interfaces/callbacks. Merging may also make sense if both belong to one responsibility.

**Exercise 7.** This is a **public error-behavior change**. Callers handling `None` via conditionals now exit via an unhandled exception before reaching that branch. Announce the change, provide a migration path, or introduce a new API to preserve compatibility.

**Exercise 8.** DI enables testing `checkout` without a live database and swapping backends at startup. At minimum, align semantics on: **duplicate-ID behavior**, **storage errors**, **transactions/durability**, and **read-after-write consistency**; identical `save` signatures do not guarantee matching behavior.

**Exercise 9.** Simply importing the module during testing can **send real unintended emails**. Move sending into an explicitly invoked function, separate app startup, and use `if __name__ == "__main__":` for script entry. Tests can inject a fake mail gateway.

**Exercise 10.** `None` becomes ambiguous between absent key and stored `None` value. Raise `KeyError` on missing keys, return a result record with **`found` flag and `value`**, or use an `Option`/`Result` type per language design.

**Exercise 11.** Test at least: empty list; single line; multiple lines; zero quantity; discount equal to subtotal; discount exceeding subtotal; negative price; negative quantity; wrong types; single-pass iterable/generator inputs. Testing `_line_subtotal` alone fails to verify **multi-line summation, discounts, and public API errors**.

**Exercise 12.** `3200` minor units differs in type and scale from `32.0` major units; callers summing/storing integer minor amounts break or suffer `float` precision errors. Changing return representation is a **breaking change** absent an explicit compatibility layer.

**Exercise 13.** Yes. If `O(\log n)` **worst-case** is a published guarantee, switching to `O(n)` violates non-functional commitments on large datasets even if answers match.

**Exercise 14.** No. Calling `async def` returns a **coroutine object**, not the finished record. Callers generally need `await read_item("A")` inside an async function or an event-loop scheduler. That is an interface change.

**Exercise 15.** Beyond key lookup semantics, specify network timeouts/errors, retry rules, write durability, consistency levels, access permissions, serialization, size limits, and outage behavior. At least three of these are critical operational commitments depending on the app.

**Exercise 16.** Separating lookup from emailing stops **merely reading the list** from triggering email side effects. For exactly-once delivery across networks/workers, add tracking identifiers/idempotency, persisted delivery status, retry control, and recovery for lost responses; calling a function once does not ensure exactly-once delivery.

**Exercise 17.** In `shop/__init__.py`, write `from .pricing import calculate_total` and `__all__ = ["calculate_total"]`. Callers using `from shop import calculate_total` remain insulated from submodule layout. If `pricing.py` moves, update the **internal re-export** so the package keeps exposing `calculate_total` with identical semantics.

**Exercise 18.** Adding `load_many` is worthwhile to cut thousands of round trips down to fewer requests if the backend supports batching. Specify: whether output preserves input order, how missing IDs are represented, duplicate-ID handling, partial errors, batch size limits, and pagination/chunking. Measure cost and verify correctness rather than blindly minimizing request counts.

## 21. Module Design and Usage Checklist

Before publishing or modifying a module, ask:

1. **Is the module's responsibility clear?** Do internal functions relate to one concept, or mix unrelated roles?
2. **Which names must callers know?** Can we narrow the API surface while still meeting needs?
3. **How is the public interface documented?** Are signatures, types, units, pre/postconditions, errors, and side effects clear?
4. **Which names are internal?** Do conventions and docs discourage depending on them?
5. **What are the language's actual enforcement rules?** What do `__all__`, `export`, or `public/private` enforce and not enforce?
6. **Is importing safe and minimal in side effects?** Does importing open connections, write files, or send messages?
7. **Do dependencies point in a clean direction?** Are there circular imports or high-level modules reaching into low-level privates?
8. **Is dependency injection needed?** Must data/network sources be swapped in tests or across environments?
9. **Can pure computation be separated from I/O?** Which module owns resource lifecycles?
10. **Do implementation swaps preserve values, errors, and effects?** Could ordering, units, consistency, or empty-input behavior shift?
11. **Are changes backward-compatible?** Could positional calls, defaults, exception types, or return types break?
12. **Does the interface have reasonable cost?** Does it force excessive round trips, copies, or tiny chatty calls?
13. **Which non-functional contracts apply?** Latency bounds, size limits, concurrency safety, durability?
14. **Do tests verify public behavior?** Are empty, boundary, error, and property cases covered?
15. **Is infrastructure integration-tested?** Databases, networks, timeouts, and transactions need separate tests from pure logic.
16. **Do docs state what is NOT guaranteed?** E.g., tie-break order, thread safety, or unknown states on dropped responses?
17. **Are versioning and migration paths clear?** Do consumers have notice and transition guidance for breaking API changes?
18. **Can implementations swap without editing callers?** This is the practical test of a clean abstraction boundary.

### End-of-Lesson Summary Table

| Question | Public interface | Internal details |
| --- | --- | --- |
| What do callers invoke? | Function names, parameters, types, results | Helper functions, local variables |
| What must stay true? | Value, error, and side-effect contracts | Algorithms preserving invariants |
| When swapping algorithms? | Ideally zero caller changes | Swap loops, structures, strategies |
| When swapping databases? | Preserve Repository contract if feasible | Swap drivers, SQL, pools, table layouts |
| When optimizing performance? | Preserve all committed guarantees | Change caches, batching, indexing, memory layout |
| When bumping versions? | Announce breaking changes and migration | Refactor freely without publishing internals |
| When testing? | Contract tests verify external behavior | Unit tests assist verifying tricky internals |

**Modules** structure software around understandable, controllable responsibilities. **Public interfaces** let parts of a system collaborate over clear commitments; **internal details** are where data structures, algorithms, optimizations, and storage technologies evolve. Those boundaries deliver value when consumers avoid relying on unpromised details, implementers uphold committed behavior, and tests verify compatibility—enabling software to adapt to real-world change while preserving **correctness, maintainability, and reliability**.
