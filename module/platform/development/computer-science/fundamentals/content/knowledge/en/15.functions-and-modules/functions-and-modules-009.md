# Managing Shared State and Reducing Implicit Dependencies

A function checking inventory stock may return `True` for the same product code on its first call, yet `False` on its second call even though the caller passed identical inputs. One test passes when run alone, yet fails when run after another test. A service records orders accurately under single requests, yet oversells stock when two requests arrive concurrently. The common thread is that **the program's output depends on state not fully visible in the function's signature**.

Consider this small example:

~~~python
stock = {"P01": 2}

def reserve(product_id: str) -> bool:
    if stock.get(product_id, 0) <= 0:
        return False
    stock[product_id] -= 1
    return True

print(reserve("P01"))  # True
print(reserve("P01"))  # True
print(reserve("P01"))  # False
~~~

Three calls with the exact same argument `"P01"` return different outcomes because the function **reads and mutates module-level state**. That may be the intended business behavior, yet the side effect is hidden from the signature; furthermore, the code is unsafe when multiple threads check and update simultaneously without proper synchronization.

The core of **"Managing Shared State and Reducing Implicit Dependencies"** is learning to identify **which state genuinely must be shared**, who owns it, its scope and lifetime, how to mutate it while preserving invariants, and how to make a function's dependencies **visible, replaceable, and testable**. This topic belongs to the **Functions and Modules** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, linking computational thinking, logic, algorithm design, and data modeling to how programs run across memory, operating systems, networks, and databases.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **local state**, **object state**, **shared state**, and read-only data.
2. Explain **explicit dependencies** and **implicit dependencies**, including globals, system time, runtime environments, random generators, files, caches, and external connections.
3. Recognize signs of **high cohesion** (or poor boundaries), **tight coupling**, call-order dependencies, and state leakage between tests.
4. Refactor a function relying on global state into one receiving state or services via **parameters** or **dependency injection**.
5. Apply **functional core, imperative shell**, data immutability, and explicit-contract APIs to isolate side effects.
6. State **state invariants** and protect them across multi-step read–modify–write flows.
7. Distinguish shared state across **functions**, **objects**, **threads**, **processes**, and **distributed services**.
8. Explain causes of **race conditions**, **lost updates**, lock/transaction requirements, and their limits.
9. Build repeatable tests with **fake clocks**, **fake repositories**, isolated fixtures, and concurrency tests when needed.
10. Evaluate the real costs of avoiding sharing: copying, allocation, synchronization, DB round trips, network latency, and consistency.

## 2. What Are Shared State and Implicit Dependencies?

### 2.1. State Is Information Persisting Across Steps

**State** is information a program retains or observes that can influence behavior at a later time. Examples:

- Remaining account balance.
- Items currently sitting in a queue.
- Shopping-cart contents for a user session.
- A configuration flag `maintenance_mode`.
- A cache holding prior query results.
- The current read offset of an open file.
- A counter value or random generator seed state.

Not all state is bad. Many programs exist precisely to **maintain and update state under control**. Problems arise when state is shared implicitly, outlives its proper scope, or lacks synchronization and invariant checks.

### 2.2. "Shared" Depends on Scope

State is **shared** whenever two or more actors can observe or affect the same logical state. Actors may be two functions, two objects, two threads, two HTTP requests, or two services.

| Scope | Example | Typical risk |
| --- | --- | --- |
| Function call | Local `subtotal` inside one call | Usually unshared, though it may hold references to shared objects |
| Object | Field `self.balance` | Multiple methods mutate it; object shared across callers |
| Module | Module-level `cache = {}` in Python | Every importer shares the same object |
| Process | Singleton cache or registry | Data from requests in the same worker can collide |
| Multiple threads | Counter/list in one process memory | Race conditions and update consistency issues |
| Multiple processes | Redis, shared memory, DB | In-process locks cannot protect cross-process writes |
| Multiple services | Shared database tables, event queues | Transactions, retries, versioning, distributed consistency |

Sharing **object identity in memory** and sharing **a logical record in a database** are fundamentally different mechanisms. You cannot send a Python memory reference over HTTP and expect the receiver to mutate the sender's in-memory object.

### 2.3. Explicit vs. Implicit Dependencies

A function has **explicit dependencies** when required values or services appear clearly via parameters, configuration objects, or published contracts.

~~~python
def price_after_discount(price: int, rate_percent: int) -> int:
    return price - price * rate_percent // 100
~~~

Its output, for accepted integers without external dependencies, is fully determined by the two arguments.

Conversely:

~~~python
CURRENT_DISCOUNT = 10

def price_after_current_discount(price: int) -> int:
    return price - price * CURRENT_DISCOUNT // 100
~~~

requires `CURRENT_DISCOUNT` even though it is absent from parameters. If that module variable changes, the same `price` gives a different result. That is an **implicit dependency**.

**Implicit dependencies need not be writable variables.** Reading the system timezone, current time, working directory, environment config, or network responses also creates dependencies even without mutating any global.

### 2.4. Pure Functions, Determinism, and Side Effects

Three related yet distinct concepts:

- **Pure function**: given identical inputs and semantics, returns identical outputs with no observable side effects beyond the return value under the chosen model.
- **Determinism**: identical complete state and inputs yield identical outputs, even if the function mutates state.
- **Side effect**: observable state changes beyond returning a value, such as writing files, updating DBs, mutating a caller-held list, or sending messages.

A function can be **deterministic yet impure**, like `counter.increment()` mutating a counter predictably. A function can read the clock without mutating anything and still be **impure** because its output depends on an unlisted time source.

## 3. Failure Modes When Depending on Global State

### 3.1. Same Arguments, History-Dependent Results

~~~python
last_result = None

def remember_result(value: int) -> int:
    global last_result
    previous = last_result
    last_result = value
    return -1 if previous is None else previous

print(remember_result(10))  # -1
print(remember_result(10))  # 10
~~~

Outputs depend on **call history**. If specified as a one-slot memory register, this fits the contract; if callers assume a computation depending only on `value`, it is a design flaw. Reading `remember_result(value)` alone reveals nothing about history.

### 3.2. Order-Dependent Tests

~~~python
ACTIVE_USERS = set()

def login(user_id: str) -> None:
    ACTIVE_USERS.add(user_id)

def is_logged_in(user_id: str) -> bool:
    return user_id in ACTIVE_USERS
~~~

A test asserting `assert not is_logged_in("u1")` behaves differently if an earlier test called `login("u1")` without resetting state.

When tests share global sets:

- Running one test alone may PASS.
- Running the full suite may FAIL.
- Reordering tests changes outcomes.
- Parallel test runs introduce timing-dependent flakiness.

**The fault is not a "picky" test runner**, but tests lacking independent initial state per contract.

### 3.3. Global Mutations Create Hard-to-See Blast Radius

~~~python
FEATURE_ENABLED = False

def render_page(user_id: str) -> str:
    if FEATURE_ENABLED:
        return f"new:{user_id}"
    return f"old:{user_id}"
~~~

Elsewhere setting `FEATURE_ENABLED = True` alters every subsequent call. Distinguish:

- **Startup application config** locked at boot and read-only.
- **Dynamic feature flags** changing at runtime, needing reload, version, and consistency rules.
- **Per-user/per-tenant flags**, which must never be collapsed into one process-wide Boolean global.

Using one global for three distinct needs causes subtle defects.

### 3.4. State "Hidden Inside an Object" Is Still Shared

Moving globals into attributes of a singleton object **does not fix implicit dependencies**:

~~~python
class Settings:
    discount_percent = 10

settings = Settings()

def calculate(price: int) -> int:
    return price - price * settings.discount_percent // 100
~~~

`calculate` still reads module-level `settings` without declaring the dependency. **Relocating state** does not **clarify dependencies**. The real step forward is deciding who creates, owns, and passes the dependency where needed.

## 4. Sources of Implicit Dependencies Beyond Globals

Functions can depend heavily on their environment even without the `global` keyword.

| Dependency source | Example | Testing or reproducibility issue |
| --- | --- | --- |
| Clock | `datetime.now()` | Results vary with wall-clock time |
| Time zone | System time, `TZ` env var | Day rollovers and schedules vary by host |
| Random numbers | `random.random()` | Decision sequences hard to reproduce |
| Environment variables | `os.environ["MODE"]` | Dev/test/prod diverge silently |
| Working directory | Relative paths | Running from another folder reads wrong files |
| Filesystem | File contents, permissions | Files modified or deleted externally |
| Network/DNS | HTTP, sockets | Timeouts, disconnects, API version drift |
| Database | Current `SELECT` results | Concurrent updates by other users |
| Cache | Cached entries, TTL | Unstable hit/miss or stale data |
| Singletons/registries | Module-level state | Tests bleed state across runs |
| Scheduler | Thread/async timing | Execution order shifts nondeterministically |
| ID generators | Counters or UUIDs | Values differ on every call |

Do not stuff **every physical detail** into every function's parameter list. Pick **appropriate abstraction boundaries**: e.g., accept a `Clock` with `now()`, rather than passing timezone file paths, hardware clock handles, and OS descriptors everywhere.

### 4.1. Clocks as Dependencies

~~~python
from datetime import datetime, timezone

def is_expired_bad(expires_at: datetime) -> bool:
    return datetime.now(timezone.utc) >= expires_at
~~~

The same `expires_at` returns different values at different times. While accurate to business time, testing boundary timestamps against the real wall clock is awkward.

Version separating the dependency:

~~~python
from datetime import datetime

def is_expired(expires_at: datetime, now: datetime) -> bool:
    return now >= expires_at
~~~

Now the comparison tests deterministically against fixed values. Callers supply `now` from an appropriate clock while ensuring compatible timezone semantics.

### 4.2. Random Generators as Dependencies

~~~python
import random

def choose_winner_bad(players: list[str]) -> str:
    return random.choice(players)
~~~

A testable version passes the source:

~~~python
import random

def choose_winner(players: list[str], rng: random.Random) -> str:
    if not players:
        raise ValueError("players must be non-empty")
    return rng.choice(players)


rng = random.Random(12345)
print(choose_winner(["A", "B", "C"], rng))
~~~

Seeding makes selections **reproducible within the specified algorithm and Python version**; it does not make pseudorandom numbers cryptographically secure. For security tokens, use a cryptographic random source rather than `random.Random(seed)` merely for testability.

### 4.3. Environment Config Should Have Clear Entry Points

Instead of calling `os.environ` inside every business function:

1. Read configuration at **startup**.
2. Validate and normalize types, ranges, and defaults.
3. Construct a config object with explicit change boundaries.
4. Pass config or relevant slices to modules that need them.
5. If hot reload is needed, use **versioned snapshots** rather than assuming static globals.

This documents the configuration of each run and reduces accidental drift across dev, test, and production.

## 5. State Lifetimes and Scopes: Choosing the Right Storage Level

A useful rule of thumb: **keep state in the smallest scope that satisfies the problem's sharing requirements**. Not all data belongs at module scope, nor must everything be recreated per call.

### 5.1. Call-Local State

~~~python
def calculate_total(items: list[tuple[int, int]]) -> int:
    total = 0
    for quantity, unit_price in items:
        total += quantity * unit_price
    return total
~~~

`total` exists solely for one call's calculation. Independent calls do not share `total`. Still, `items` can be shared if external code holds a reference; **name locality does not guarantee accessed objects are local**.

### 5.2. Object-Scoped State

~~~python
class Cart:
    def __init__(self) -> None:
        self._items: list[str] = []

    def add(self, product_id: str) -> None:
        self._items.append(product_id)

    def items(self) -> tuple[str, ...]:
        return tuple(self._items)


cart_a = Cart()
cart_b = Cart()

cart_a.add("P01")
assert cart_a.items() == ("P01",)
assert cart_b.items() == ()
~~~

Each `Cart` instance owns its own list. `items()` returns a fresh tuple of string IDs instead of handing callers the mutable internal list. If elements were mutable records rather than immutable strings, an outer tuple **would not deeply freeze those records**.

### 5.3. Module / Singleton State

~~~python
connections: dict[str, object] = {}

def register_connection(name: str, connection: object) -> None:
    connections[name] = connection
~~~

`connections` at module scope is shared across **the process holding that module instance**. This can be intentional for a registry, with consequences:

- Define who can add/remove entries and when.
- Callers depend on registry initialization order.
- Tests must isolate or clean up registry state.
- Test runners, hot reloaders, or custom imports may behave differently.
- Never assume process A's registry syncs automatically with process B's.

### 5.4. Request, Session, Application, and System-Wide Scopes

| Scope | Example | Expected lifetime |
| --- | --- | --- |
| Per call | Intermediate accumulator variable | Duration of the call |
| Per request | Correlation ID, request auth context | Duration of one request |
| Per session | User session shopping cart | Session duration with expiry rules |
| Per instance | Object's internal counter | While the instance is owned |
| Per process | Connection pool, local cache | Process lifetime |
| System-wide | Authoritative inventory, confirmed orders | Across requests/processes; needs persistent store |

Never put `global current_user` in a web server handling concurrent requests: requests will overwrite one another's users. Depending on the framework, per-request state should travel via parameters or managed request contexts, never module globals.

### 5.5. Mutable Defaults Create Surprising Sharing

~~~python
def add_label(label: str, labels: list[str] = []) -> list[str]:
    labels.append(label)
    return labels

print(add_label("A"))  # ['A']
print(add_label("B"))  # ['A', 'B'] — reuses the same default list
~~~

In Python, default list `[]` is created **at function definition time** and reused across calls omitting `labels`. Fix with:

~~~python
def add_label(label: str, labels: list[str] | None = None) -> list[str]:
    result = [] if labels is None else list(labels)
    result.append(label)
    return result


assert add_label("A") == ["A"]
assert add_label("B") == ["B"]
~~~

Even when a list is passed, this version **makes a shallow copy** and returns a new list. If in-place mutation is desired, use a distinct contract and API name. Pick one explicit policy; never shift semantics silently.

## 6. Aliasing, Mutation, Rebinding, and Leaked State

Sharing objects creates **aliasing**: two names or paths pointing to one object. To understand side effects, distinguish:

- **Rebinding:** pointing a name to another object.
- **Mutation:** altering an existing object's state.
- **Copy:** allocating a new object/container, possibly still sharing child elements.
- **Exposure:** returning an internal mutable object directly for external callers to manipulate.

### 6.1. Rebinding a Name Does Not Mutate an Object

~~~python
def rebind(values: list[int]) -> None:
    values = [99]

def mutate(values: list[int]) -> None:
    values.append(99)


numbers = [1]
rebind(numbers)
assert numbers == [1]

mutate(numbers)
assert numbers == [1, 99]
~~~

In Python, both parameters bind to the evaluated argument object. `values = [99]` only rebinds the local name; `values.append(99)` mutates the shared list. **Avoid the mechanical slogan "lists pass by reference, ints pass by value"**: Python's parameter binding is uniform.

### 6.2. Shallow Copies Do Not Stop All Sharing

~~~python
original = {
    "items": [{"sku": "P01", "quantity": 1}],
    "status": "DRAFT",
}

copied = original.copy()
copied["status"] = "READY"
copied["items"][0]["quantity"] = 5

assert original["status"] == "DRAFT"
assert original["items"][0]["quantity"] == 5
~~~

The outer dict is newly allocated, yet `items` and the line-item dict stay shared. If an API promises no mutation at any depth of the input, a shallow copy violates that postcondition.

`copy.deepcopy` works for plain JSON-like data within reason, yet account for its cost and never assume it is safe for sockets, locks, files, or custom objects.

### 6.3. Encapsulation: Never Return Internal Mutable Containers Unintentionally

~~~python
class BadCart:
    def __init__(self) -> None:
        self.items = []

    def get_items(self) -> list:
        return self.items


cart = BadCart()
cart.get_items().append("unverified-sku")
~~~

Even without an `add` method, callers mutate state through the returned list. When updates must pass validation, expose validated mutation methods and a read interface that withholds write access to the internal list:

~~~python
class ValidatedCart:
    def __init__(self) -> None:
        self._items: list[str] = []

    def add(self, product_id: str) -> None:
        if not product_id or not product_id.strip():
            raise ValueError("product_id must be non-empty")
        self._items.append(product_id)

    def snapshot_items(self) -> tuple[str, ...]:
        return tuple(self._items)
~~~

This restricts mutation paths on the public API; Python still permits accessing leading-underscore attributes by convention, so it is not an absolute security barrier.

### 6.4. Sharing Immutable Data Reduces Risk

When many functions only read validated config, an **immutable value** can be shared far more safely than a mutable object:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class PricingConfig:
    default_discount_percent: int
    max_discount_percent: int


config = PricingConfig(default_discount_percent=8, max_discount_percent=20)
~~~

`frozen=True` blocks dataclass attribute reassignment, yet **does not ensure deep immutability** if fields contain mutable lists or dicts. This example uses two immutable `int` fields so the model genuinely minimizes mutation paths.

### 6.5. Versioning Values Instead of Mutating in Place

For updatable configuration, construct a new config instance and **swap the reference at a controlled boundary**, instead of mutating fields across a shared singleton:

~~~text
CONFIG v1 ─────> request A consistently uses v1
    |
    +-- update via ConfigProvider ---> CONFIG v2
                                           |
                                           +--> request B uses v2
~~~

Specify cleanly which requests see which version and how swaps synchronize. **Per-request configuration snapshots** prevent two steps of one business transaction from seeing conflicting rule versions.

## 7. Reducing Implicit Dependencies with Parameters and Dependency Injection

**Dependency injection (DI)** supplies a function or class's collaborators from **outside**, rather than letting it implicitly look up or construct everything inside. DI requires no framework or container.

### 7.1. Code with a Hidden Dependency

~~~python
# Example illustrating limitation: business logic tied to global repository.
DB = {"P01": 5}

def available_bad(product_id: str) -> bool:
    return DB.get(product_id, 0) > 0
~~~

This function takes one argument yet secretly reads global `DB`. Testing `P01` out of stock forces mutating/restoring `DB`, risking interference with other tests.

### 7.2. Passing Data via Parameters

~~~python
def available(stock_by_product: dict[str, int], product_id: str) -> bool:
    return stock_by_product.get(product_id, 0) > 0


assert available({"P01": 2}, "P01")
assert not available({"P01": 0}, "P01")
~~~

The function becomes predictable and easy to test. Still, `stock_by_product` is a mutable dictionary; another caller could mutate it mid-flight. Under strict concurrency, passing a parameter **does not automatically create a snapshot or lock**.

### 7.3. Injecting an Interface Instead of a Concrete Store

When business logic uses an external store, rather than passing an entire dict or calling a global DB, inject a **repository interface** tailored to needed operations:

~~~python
from typing import Protocol

class StockReader(Protocol):
    def get_quantity(self, product_id: str) -> int: ...


class InMemoryStock:
    def __init__(self, initial: dict[str, int]):
        self._data = dict(initial)

    def get_quantity(self, product_id: str) -> int:
        return self._data.get(product_id, 0)


def can_order(reader: StockReader, product_id: str, quantity: int) -> bool:
    if quantity < 1:
        return False
    return reader.get_quantity(product_id) >= quantity


fake = InMemoryStock({"P01": 4})
assert can_order(fake, "P01", 3)
assert not can_order(fake, "P01", 5)
~~~

`Protocol` defines the interface for static type checks/design; **it performs no runtime validation**. `StockReader` only covers **reads**; it does not make **placing an order** atomic between check and inventory deduction.

### 7.4. Constructor Injection and the Composition Root

~~~python
class AvailabilityService:
    def __init__(self, reader: StockReader):
        self._reader = reader

    def can_order(self, product_id: str, quantity: int) -> bool:
        if quantity < 1:
            return False
        return self._reader.get_quantity(product_id) >= quantity


# Composition root: where components are instantiated and wired.
repository = InMemoryStock({"P01": 10})
service = AvailabilityService(repository)

assert service.can_order("P01", 4)
~~~

The **composition root** is the application startup region creating and connecting dependencies. Swapping in a test repository requires zero edits to business code; production passes a real DB adapter implementing the protocol.

DI makes **dependencies visible and implementations swappable**, yet does not guarantee dependencies are immutable, thread-safe, or side-effect-free. Those properties must still be defined and verified.

### 7.5. Do Not Inject Every Addition

Good DI does not mean wrapping every tiny operation in a service class. For simple math like `subtotal = quantity * price`, passing values directly is cleaner than stacked abstraction layers.

Create interfaces at **boundaries likely to vary or needing isolated tests**: clocks, RNGs, data stores, HTTP clients, config sources, message publishers, filesystems.

### 7.6. Service Locators Hide Dependencies

Patterns like:

~~~python
def checkout(order):
    payment_service = global_registry.get("payment")
    payment_service.charge(order)
~~~

still couple implicitly to `global_registry`. That is a **service locator**: the function pulls services from a global lookup. While useful at certain infrastructure boundaries, it hides dependencies from signatures.

To reduce hidden dependencies, prefer:

~~~python
def checkout(order, payment_service):
    payment_service.charge(order)
~~~

or constructor injection on a component with a clear lifecycle. Add contracts for errors, idempotency, and transactions; DI alone only addresses **dependency delivery**.

## 8. Functional Core, Imperative Shell: Separating Decisions from Side Effects

A pragmatic technique splits code into:

- **Functional core**: functions computing business rules on known inputs, never reading clocks, files, or DBs, and never sending network calls.
- **Imperative shell**: receives requests, loads external data, manages transactions and side effects, and calls the core with concrete values.

Diagram:

~~~text
              HTTP / CLI / Job
                    |
                    v
          IMPERATIVE SHELL
    - read config / clock / DB
    - authenticate and authorize
                    |
                    v
            FUNCTIONAL CORE
     - compute prices, apply rules
     - decide new target state
                    |
                    v
          IMPERATIVE SHELL
       - write DB / send notifications
       - return result or error
~~~

### 8.1. Starting with a Pure Pricing Function

Illustrative specification: subtotal is stored in **integer VND**, non-negative; discount is an integer percentage from 0 to 100; discount rounds down.

~~~python
def amount_after_discount(subtotal_vnd: int, discount_percent: int) -> int:
    if type(subtotal_vnd) is not int or subtotal_vnd < 0:
        raise ValueError("subtotal_vnd must be a non-negative integer")
    if type(discount_percent) is not int or not 0 <= discount_percent <= 100:
        raise ValueError("discount_percent must be from 0 to 100")

    discount_vnd = subtotal_vnd * discount_percent // 100
    return subtotal_vnd - discount_vnd


assert amount_after_discount(105, 10) == 95
assert amount_after_discount(100, 100) == 0
~~~

Easy to test without a DB, clock, or mocked network. Rounding rules must match **business specs**; this rule is illustrative, not universal across payment systems.

### 8.2. The Shell Decides Where Data Comes From

~~~python
def quote_order(
    subtotal_vnd: int,
    config: PricingConfig,
) -> int:
    if config.max_discount_percent < 0:
        raise ValueError("Invalid configuration")
    chosen_rate = min(config.default_discount_percent, config.max_discount_percent)
    return amount_after_discount(subtotal_vnd, chosen_rate)
~~~

This passes a config carrying two discount limits rather than reading globals. In real systems, rate-selection rules must match business contracts; `min(...)` illustrates capping at maximum discount. If pricing also handles taxes or shipping, split them into clearly named rules.

Design lesson: **name data meaningfully and pass only relevant parts**. If a shell passes a broad config object, the core should still depend only on specified fields rather than silently reading unrelated flags.

### 8.3. Separating Does Not Exempt the Shell from Testing

`amount_after_discount` passing unit tests does not prove the full checkout API works. The shell remains responsible for:

- Selecting active prices and policies.
- Authenticating callers and checking permissions.
- Resolving timestamps and data versions.
- Reading/writing inside appropriate transactions.
- Handling errors, retries, and idempotent responses.
- Avoiding half-committed state on failures.

The **functional core** narrows reasoning around external state; the **imperative shell** still needs integration tests and system-level invariant verification.

## 9. State Invariants and Update Interfaces

An **invariant** is a condition that must hold at all committed observation points. For inventory stock:

\[
stock(p)\in\mathbb{Z}_{\ge0}
\]

and when an order for \(q>0\) units succeeds:

\[
stock_{\text{after}}(p)=stock_{\text{before}}(p)-q.
\]

If the order fails for insufficient stock, inventory must remain unchanged under this illustrative contract.

### 9.1. Sharing a Dictionary Does Not Preserve Invariants

~~~python
stock = {"P01": 2}

def decrease_bad(product_id: str, quantity: int) -> None:
    stock[product_id] -= quantity
~~~

This allows negative stock, lets `quantity=-100` inflate stock, leaves missing keys unhandled, and lacks atomicity under concurrency.

Even when changed to:

~~~python
def decrease_still_unsafe(
    stock_by_product: dict[str, int],
    product_id: str,
    quantity: int,
) -> bool:
    if stock_by_product.get(product_id, 0) < quantity:
        return False
    stock_by_product[product_id] -= quantity
    return True
~~~

**the dependency is now explicit**, yet concurrency stays unprotected, `quantity>0` is unvalidated, and missing keys may still raise `KeyError` depending on inputs. Making dependencies visible and protecting invariants are **two separate requirements**.

### 9.2. State Transitions: Specify Before Implementing

A `reserve(product_id, quantity)` interface should specify:

- **Preconditions/validation:** valid product ID; `quantity` is a positive integer.
- **Initial state:** stock is a non-negative integer.
- **Success:** stock decreases by `quantity` and returns success status.
- **Insufficient stock:** stock stays unchanged, returns failure status.
- **System error:** never report success unless the update transaction committed.
- **Atomicity:** under multiple concurrent buyers, check and deduction must execute consistently at the store level.

We can express the pure state transition separately without touching a DB:

~~~python
def plan_reservation(available: int, requested: int) -> tuple[bool, int]:
    if type(available) is not int or available < 0:
        raise ValueError("Invalid available")
    if type(requested) is not int or requested <= 0:
        raise ValueError("requested must be positive integer")

    if available < requested:
        return False, available
    return True, available - requested


assert plan_reservation(5, 2) == (True, 3)
assert plan_reservation(1, 2) == (False, 1)
~~~

`plan_reservation` lets us test domain math independently. Yet calling it after reading DB state and writing back **without a proper transaction** still suffers race conditions. **Core correctness does not imply whole-system correctness.**

### 9.3. An Object Guarding Internal State

Inside a single process where multiple threads share an instance, both the invariant and lock can live together:

~~~python
from threading import Lock

class InMemoryInventory:
    def __init__(self, initial: dict[str, int]):
        if any(type(v) is not int or v < 0 for v in initial.values()):
            raise ValueError("Initial stock must be non-negative integers")
        self._stock = dict(initial)  # avoid aliasing caller's dict
        self._lock = Lock()

    def reserve(self, product_id: str, quantity: int) -> bool:
        if type(quantity) is not int or quantity <= 0:
            raise ValueError("quantity must be a positive integer")

        with self._lock:
            current = self._stock.get(product_id, 0)
            if current < quantity:
                return False
            self._stock[product_id] = current - quantity
            return True

    def quantity_of(self, product_id: str) -> int:
        with self._lock:
            return self._stock.get(product_id, 0)


inventory = InMemoryInventory({"P01": 1})
assert inventory.reserve("P01", 1)
assert not inventory.reserve("P01", 1)
assert inventory.quantity_of("P01") == 0
~~~

Within **one shared instance where every access routes through the lock-protected API**, check-and-update acts as a critical section. It **does not** synchronize across multiple processes, containers, or servers; a system-wide inventory requires shared storage transactions at the authoritative layer.

### 9.4. Atomicity vs. Isolation

Operation-level **atomicity** means a state transition appears as an indivisible unit without mid-step interference in the model. Database **isolation** defines how concurrent transactions observe one another per isolation level. Related, yet distinct.

An operation protected inside one Python object still needs transactions when spanning **multiple records**, **multiple systems**, or **durable storage**. Conversely, a valid DB transaction does not protect mutable objects living inside an application's local cache.

## 10. Race Conditions: Same Data, Schedule-Dependent Results

A **race condition** occurs when correctness depends on uncontrolled timing or interleaving of concurrent execution.

### 10.1. Lost Update Timeline

Product `P01` has 1 unit left. Two threads process orders of 1 unit via "read, check, write":

~~~text
Thread A                      Thread B
--------------------------    --------------------------
Read stock = 1                Read stock = 1
Check stock >= 1              Check stock >= 1
Plan write stock = 0          Plan write stock = 0
Write stock = 0               Write stock = 0
Report success                Report success
~~~

Both report success, confirming **two orders** for one unit of stock. Each thread individually appears arithmetically sound, yet the combined execution **breaks the business invariant**.

### 10.2. "Having a GIL" Is Not Proof of Transactional Safety

In Python, whether the runtime uses a Global Interpreter Lock depends on version/implementation, and does not make arbitrary sequences of statements atomic. Check-then-write spans multiple logical steps where I/O or context switches can interleave.

**Never rely on bytecode-level guesses instead of explicit synchronization contracts.** When multiple threads mutate shared state, proper synchronization (`Lock`, `Queue`, actors, event-loop rules) must cover the **invariant and critical region**.

### 10.3. Locks Must Span Both Check and Update

Wrong:

~~~python
with lock:
    current = stock["P01"]

if current > 0:
    with lock:
        stock["P01"] = current - 1
~~~

Even with two lock blocks, another thread can mutate `stock` between them, making `current` stale. Right idea for shared in-memory state:

~~~python
with lock:
    current = stock["P01"]
    if current > 0:
        stock["P01"] = current - 1
        reserved = True
    else:
        reserved = False
~~~

The invariant sits **inside one lock acquisition**, and every writer mutating that state uses the exact same lock. Notice `stock` and `lock` must belong to a common owner with matching lifetimes.

### 10.4. Overly Broad Locks Hurt Throughput; Narrow Locks Break Correctness

Holding a lock across a slow payment gateway or unbounded network call blocks other threads unnecessarily. Releasing a lock before completing the coordinated state transition breaks correctness.

Design strategies:

- Keep **critical sections small yet complete enough to uphold invariants**.
- Avoid slow I/O inside locks whenever possible.
- Separate **pure planning** from **atomic state transitions**.
- Establish consistent lock acquisition orders to avoid deadlocks.
- Re-check "pre-checked" conditions if state could change before committing.
- Prefer authoritative storage primitives/transactions once scope crosses one process.

### 10.5. Deadlocks and Reentrancy

Two threads deadlock if thread A holds lock X waiting on Y while thread B holds Y waiting on X. Apply a **consistent lock ordering** and minimize held locks.

Also watch **reentrancy**: if while holding a lock a function invokes a callback that re-enters the function or tries to acquire the same non-reentrant lock, execution hangs. Reentrant locks (`RLock`) only avoid self-deadlock; they do not fix invariants broken by mid-operation callbacks.

### 10.6. Async Does Not Eliminate Contention

In async/event-loop models, coroutines interleave at `await` points. If read–check–write splits across an `await`, another coroutine can alter shared state. Use `asyncio.Lock` or single-owner message queues when protecting invariants **inside one event loop**.

An event-loop lock does not synchronize across separate worker processes or distributed DBs. **Match synchronization scope to actual state scope.**

## 11. Shared State in Databases

In multi-server systems, durable databases typically act as the **shared source of truth**. Two web workers each have separate Python dicts; a `threading.Lock` in worker A will not protect a DB row updated concurrently by worker B.

### 11.1. Conditional Inventory Updates in the DB

Instead of:

~~~text
SELECT stock;
if stock >= q:
    UPDATE stock = stock - q;
~~~

use an atomic conditional update in SQL:

~~~sql
UPDATE inventory
SET stock = stock - :quantity
WHERE product_id = :product_id
  AND stock >= :quantity;
~~~

After validating `quantity > 0` and types, check the **affected row count**:

- 1 row updated: stock deduction succeeded atomically at the DB operation level.
- 0 rows updated: product missing or insufficient stock; distinguish if business rules require.
- DB error or rollback: **never** confirm success.

This expresses the guard and state transition directly at the shared data boundary. Production systems also wrap order creation and stock updates in one transaction with proper foreign keys, constraints, and isolation levels.

### 11.2. Optimistic Concurrency Control via Versions

Another option stores a version number:

~~~text
product_id = "P01"
stock = 5
version = 12
~~~

After reading, the app updates stock conditioned on the observed version:

~~~sql
UPDATE inventory
SET stock = :new_stock,
    version = version + 1
WHERE product_id = :product_id
  AND version = :observed_version;
~~~

If **0 rows update**, someone modified the row between read and write; reload, recompute, or report a conflict per policy. Never retry infinitely without bounds or overwrite blindly.

Invariants like non-negative stock still require explicit validation/constraints alongside version checks; **version checking alone is not a complete business spec**.

### 11.3. Transactions Across Multiple Tables

Placing an order typically updates:

1. `orders` row.
2. `order_items` rows.
3. Inventory stock.
4. Payment/order status per rules.

If step 3 fails after steps 1–2 commit, data becomes inconsistent. A transaction coordinates DB-managed writes and supports rollback per policy. However, **external emails or payment gateways** do not participate in the same DB transaction; integrate them with outbox/idempotency mechanisms.

### 11.4. Data Read from a DB Is Not a "Live" Object

~~~python
customer = {"id": "C05", "status": "ACTIVE"}
~~~

This dict is a **local snapshot** built from a DB row. When another worker updates that row, the dict does not refresh automatically.

Conversely, editing the local dict **does not update the DB** without an explicit write. Distinguishing local copies from the "source of truth" avoids stale-cache bugs.

## 12. Caches: Shared State with Expiration Limits

Caches speed up reads yet introduce state that can be **stale, invalidated late, leaked across users, or duplicated across workers**.

### 12.1. Cache Keys Must Include Every Dimension Affecting Output

Suppose a profile response depends on:

\[
response=f(user\_id,locale,permissions,data\_version).
\]

Keying only by `user_id` serves wrong languages or wrong permissions to subsequent callers. A fuller key:

~~~python
cache_key = (user_id, locale, permission_scope, data_version)
~~~

Yet **dumping everything into keys** fragments caches and wastes RAM. Include only dimensions affecting output plus security boundaries; never leak sensitive secrets in logged or exposed cache keys.

### 12.2. Cache Miss vs. Valid `None` Value

~~~python
CACHE = {"user:1": None}

# Ambiguous if None is also a valid cached value:
value = CACHE.get("user:1")
~~~

`value is None` cannot distinguish absent key from cached `None`. Use membership tests:

~~~python
if "user:1" in CACHE:
    result = CACHE["user:1"]
else:
    result = "CACHE_MISS"
~~~

or a sentinel:

~~~python
MISSING = object()
result = CACHE.get("user:1", MISSING)

if result is MISSING:
    print("Cache miss")
else:
    print("Cache hit, value may be None")
~~~

This illustrates a **shared-state data contract**: distinguish valid values from absent entries.

### 12.3. TTL and Invalidation

A cache contract should specify:

- **TTL units:** seconds, minutes, and start time.
- **Clock:** use an appropriate clock; in-process durations prefer monotonic clocks over wall clocks that can jump.
- **Stale data:** is stale data allowed, and for how long?
- **Invalidation:** who notifies the cache when source data changes?
- **Memory limit:** max entries/bytes and eviction policy.
- **Concurrency:** are concurrent creates/updates/evictions thread-safe?
- **Scope:** per-user/tenant, per-worker, or system-wide?

Injecting `Clock` and `Storage` into a cache API lets tests verify expiration cleanly without real waiting.

### 12.4. Never Return Shared Mutable Cached Values Unchecked

~~~python
cache = {"C05": {"roles": ["viewer"]}}

def get_cached_profile(customer_id: str) -> dict:
    return cache[customer_id]


profile = get_cached_profile("C05")
profile["roles"].append("admin")

assert cache["C05"]["roles"] == ["viewer", "admin"]
~~~

Callers mutate the cached object directly, bypassing authorization rules. Return immutable structures, sufficiently deep snapshots, or enforce updates through validated methods. Shallow-copying the outer dict does not protect nested mutable fields.

### 12.5. Per-Process Caches Differ from Shared Stores

With four worker processes, each holds its own local cache. The same key can hold four different values if invalidation is uncoordinated. That is not a parameter-passing quirk; it is **state scope**.

A distributed cache restores process-wide sharing yet introduces network hops, timeouts, consistency lag, serialization, key ownership, and access rules. Reducing implicit code dependencies is only half the design; **data consistency contracts must also be explicit**.

## 13. Shared State Over Networks: There Is No Single Memory Object

Service A sends JSON to service B:

~~~json
{"order_id": "O10", "quantity": 2}
~~~

Service B parses it into objects **in B's memory space**, not the Python dict in A's memory. Updating B's object leaves A's untouched. Two services share **a business truth** only through explicit protocols, shared stores, messages, or synchronization.

### 13.1. Data Synchronization Is Not Memory Aliasing

~~~text
Service A                      Network                 Service B
---------                      -------                 ---------
order_A                      JSON bytes             order_B
   |                          ------->                 |
   |                                                  | updates B
   |                                                  v
   |                                          order_A unchanged
   v
A sees changes only if it fetches and applies new data
~~~

When systems publish events like `OrderConfirmed` or `StockReserved`, consumers rebuild local projections from events—yet must handle **delayed, duplicated, out-of-order, dropped, or retried messages** per infrastructure guarantees.

### 13.2. Retries and Double Effects

Suppose A sends a payment request, B commits it, and the reply drops. A times out and retries. If B creates a new charge per request, the customer gets charged **twice**.

A common design uses **idempotency keys**:

~~~text
request_id = "req-123"
action     = "create_payment"
order_id   = "O10"
amount     = 200000
~~~

For the same logical request and idempotency key, B ensures retries produce no extra business effect beyond defined policy.

This requires **persisting processing status/outcomes**, validating matching request payloads, bounding key lifetimes, and handling concurrent duplicate requests atomically. **Merely putting `request_id` in JSON does not make an endpoint idempotent.**

### 13.3. Eventual Consistency and Stale Reads

When updates propagate through message queues, services observe changes at different times. Specify clearly:

- Which operations require **strong consistency** before reporting success?
- Which can tolerate **replication/propagation lag**?
- Do users need **read-your-writes** immediately after updating?
- If messages arrive duplicated or out of order, are version/sequence numbers needed?
- If downstream updates fail, where do retries or compensating actions live?

Never reason "both services refer to the same order" as if two Python variables pointed to one object. In distributed systems, **identity by ID** differs from **synchronized state copies**; consistency guarantees require explicit design.

### 13.4. Module Boundaries Are API Boundaries, Not Concurrency-Safety Boundaries

A module exposing one `reserve_stock()` function funnels codebase callers through one interface. That improves encapsulation, yet across multiple processes sharing a DB, a module interface **does not create cross-process atomicity**.

Enforce invariants at **the layer owning the source of truth**: DB transactions, conditional updates, consistent messaging, or a serialized owner service.

## 14. Testing Shared State: Repeatability and Isolation

Code with implicit dependencies is hard to test because setup and teardown needs are hidden. The goal is **data-independent, order-independent** tests.

### 14.1. Before and After Dependency Injection

Suppose a function checks expiration against current time:

~~~python
from datetime import datetime, timezone

def expired_bad(expires_at: datetime) -> bool:
    return datetime.now(timezone.utc) >= expires_at
~~~

Tests with `expires_at` near current time flake depending on CPU speed and scheduling. Fix by extracting the comparison:

~~~python
def expired(expires_at: datetime, now: datetime) -> bool:
    return now >= expires_at


deadline = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
before = datetime(2026, 11, 30, 23, 59, tzinfo=timezone.utc)
after = datetime(2026, 12, 1, 0, 1, tzinfo=timezone.utc)

assert not expired(deadline, before)
assert expired(deadline, deadline)
assert expired(deadline, after)
~~~

No waiting on the real clock to verify all three cases.

### 14.2. Fake Clock Behind an Interface

When multiple components query time during execution, inject a `Clock`:

~~~python
from datetime import datetime, timezone
from typing import Protocol


class Clock(Protocol):
    def now(self) -> datetime: ...


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(timezone.utc)


class FixedClock:
    def __init__(self, current: datetime):
        self._current = current

    def now(self) -> datetime:
        return self._current

    def advance_to(self, value: datetime) -> None:
        self._current = value


class ExpirationService:
    def __init__(self, clock: Clock):
        self._clock = clock

    def has_expired(self, expires_at: datetime) -> bool:
        return self._clock.now() >= expires_at


t0 = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)
t1 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
clock = FixedClock(t0)
service = ExpirationService(clock)

assert not service.has_expired(t1)
clock.advance_to(t1)
assert service.has_expired(t1)
~~~

Real specifications must clarify **time zones**, naive datetimes, and comparison rules. An interface makes the clock swappable; it does not resolve timezone bugs automatically.

### 14.3. Fake Repository and Testing Business Rules

~~~python
class FakeStock:
    def __init__(self, values: dict[str, int]):
        self.values = dict(values)

    def get_quantity(self, product_id: str) -> int:
        return self.values.get(product_id, 0)


def can_reserve(reader: StockReader, product_id: str, quantity: int) -> bool:
    if type(quantity) is not int or quantity <= 0:
        return False
    return reader.get_quantity(product_id) >= quantity


def test_can_reserve():
    reader = FakeStock({"P01": 3})  # isolated fixture for this test
    assert can_reserve(reader, "P01", 3)
    assert not can_reserve(reader, "P01", 4)
    assert not can_reserve(reader, "P02", 1)


test_can_reserve()
~~~

This tests **the sufficiency decision on a read state**, not atomicity of real inventory deduction. Concurrency invariants still need testing at the repository/DB layer.

### 14.4. Every Test Owns Its Fixture

A pragmatic rule:

~~~python
def make_cart() -> Cart:
    return Cart()


def test_add_one():
    cart = make_cart()
    cart.add("P01")
    assert cart.items() == ("P01",)


def test_cart_starts_empty():
    cart = make_cart()
    assert cart.items() == ()
~~~

Two tests share no cart object. Sharing a module-level cart couples tests to execution order. Against a real DB, use transaction rollbacks, isolated test data, or sandboxed environments—never assume creating a fresh Python object clears DB rows.

### 14.5. Which Test Double Helps with What?

| Type | Role | Limitation |
| --- | --- | --- |
| **Fake** | Lightweight working implementation, e.g., in-memory repository | May omit real transactions and network faults |
| **Stub** | Returns canned data to steer branches | Verifies little about interactions |
| **Mock** | Records/asserts calls and arguments | Easily couples to implementation details if overused |
| **Spy** | Observes real collaborator interactions | Does not substitute for verifying business outcomes |
| **Fixed clock** | Controls observed timestamps | Still needs real-clock integration checks for OS/timezone rules |
| **Seeded random source** | Reproduces a pseudorandom sequence | Does not prove uniform distributions or cryptographic safety |

Test doubles expose dependencies and speed up suites. Yet **fakes do not prove real adapters work**, especially around DB transactions, timeouts, retries, encodings, and concurrent contention.

### 14.6. Concurrency Testing and Its Limits

For a locked inventory, a test can spawn multiple threads concurrently trying to reserve 1 unit when stock is 1, verifying **only one succeeds** and final stock stays non-negative. Still, passing several runs does not prove safety under every interleaving schedule.

Combine:

1. **Invariant reasoning**: check and deduction are protected atomically per model.
2. **Schedule stress tests** where tools exist.
3. **Integration tests** on real DBs and multi-worker setups.
4. **Operational monitoring** to spot invariant violations, abnormal retries, or duplicate updates.

Concurrent tests can uncover subtle bugs, yet cannot replace picking the right synchronization mechanism.

## 15. Costs and Trade-Offs of Reducing Shared State

Cutting implicit dependencies improves clarity and testability, yet copying everything or recreating every resource per call is not always wise.

### 15.1. Comparing Memory Strategies

| Approach | Benefit | Cost/risk |
| --- | --- | --- |
| Return reference to mutable object | Zero copy overhead | Callers can mutate state unexpectedly |
| Return shallow copy | Isolates outer container | Mutable child objects remain shared |
| Return deep copy | Isolates nested structures where supported | Can take \(O(N)\) time/memory; unsafe for some objects |
| Return immutable structure | Blocks alias mutations | Conversion cost and shallow vs. deep immutability limits |
| Return read-only view | Blocks writes through interface | Still reflects owner mutations, not a snapshot |
| Return ID only and re-query | Avoids sharing internal objects | Adds latency; source state may change |

With \(N\) items costing constant work each to copy in the chosen model, copying takes \(\Theta(N)\) work; passing a reference costs little at the boundary, **yet** using the data afterward still pays traversal/processing costs.

### 15.2. Sharing a Connection Pool Can Be Sound Design

A DB connection pool is **intentional shared state**. Opening a fresh connection for every small query wastes substantial time and OS resources. Instead of letting every function grab a global connection, inject a **connection pool or repository** with an explicit lifecycle specifying:

- How connections are borrowed and returned.
- Pool size limits.
- Timeout and error handling.
- Which code may share a connection and whether it is thread-safe.
- Which transaction binds to which call.

Sharing is not inherently evil; **unowned, undocumented, invariant-violating sharing** is the risk.

### 15.3. Locks and Contention

Locks protect correctness within scope yet serialize concurrent callers under contention. Overly broad locks hurt throughput; overly narrow locks break invariants. Under high load, consider:

- Partitioning state by independent keys.
- Single-owner actors processing messages sequentially per key partition.
- Atomic primitives in the storage layer.
- Immutable structures and snapshots.
- Optimistic concurrency with bounded retries.

Do not pick patterns by buzzword; evaluate consistency needs, latency, contention levels, I/O cost, and allowed failure modes.

### 15.4. Stateless Does Not Mean No State Exists

An API is **stateless** when each request carries complete context and servers retain no per-session state in worker RAM between requests. Business state—orders, users, stock—still resides in a **shared DB**. State did not vanish; it moved to an explicit owner.

Stateless request handlers scale horizontally across workers, yet still rely on proper DB transactions, caching consistency, and idempotency.

### 15.5. When Is Shared State the Right Choice?

Shared state fits when **semantics require sharing**, such as:

- Process-wide connection pools.
- Shared job queues with atomic claim semantics.
- Caches with explicit expiration and authorization controls.
- Counters, quotas, or token buckets with clear owners/synchronization.
- Databases holding durable sources of truth.

The question is "**who owns and coordinates it?**", not "can we eliminate all state?"

## 16. Step-by-Step Refactoring of Implicitly Coupled Code

Suppose a legacy module looks like:

~~~python
DISCOUNT = 10
ORDERS = []
CLOCK = ...  # hidden time source

def create_order(subtotal):
    total = subtotal - subtotal * DISCOUNT // 100
    order = {"total": total, "created_at": CLOCK.now()}
    ORDERS.append(order)
    return order
~~~

This snippet relies on three module-level states: discount rate, clock, and orders list. It also returns the exact dict appended to `ORDERS`, letting callers mutate stored records without validation.

### 16.1. Step 1 — Document Contracts and Side Effects

Before editing, clarify:

- Must `subtotal` be a non-negative integer VND?
- Can `DISCOUNT` change at runtime?
- Must `created_at` carry a timezone?
- Is `ORDERS` process-wide or session-scoped?
- Does every order need a unique ID?
- May callers mutate saved records?
- On save failure, what should the function return/raise?
- Are transactions and duplicate prevention needed?

Skipping these questions and merely moving code into a class only **reshapes the bugs**.

### 16.2. Step 2 — Extract Pure Computation

~~~python
def calculate_payable(subtotal_vnd: int, discount_percent: int) -> int:
    if type(subtotal_vnd) is not int or subtotal_vnd < 0:
        raise ValueError("Invalid subtotal")
    if type(discount_percent) is not int or not 0 <= discount_percent <= 100:
        raise ValueError("Invalid discount")
    return subtotal_vnd - subtotal_vnd * discount_percent // 100
~~~

This function reads zero globals and tests cleanly across integer boundary cases.

### 16.3. Step 3 — Inject Clock and Repository

~~~python
from datetime import datetime, timezone

class FixedTime:
    def __init__(self, moment: datetime):
        self._moment = moment

    def now(self) -> datetime:
        return self._moment


class OrderRepository:
    def __init__(self):
        self._orders: list[dict] = []

    def save(self, order: dict) -> None:
        self._orders.append(dict(order))  # shallow snapshot for scalar records

    def count(self) -> int:
        return len(self._orders)


class OrderService:
    def __init__(self, repo: OrderRepository, clock, discount_percent: int):
        self._repo = repo
        self._clock = clock
        self._discount_percent = discount_percent

    def create(self, subtotal_vnd: int) -> dict:
        total = calculate_payable(subtotal_vnd, self._discount_percent)
        order = {"total_vnd": total, "created_at": self._clock.now()}
        self._repo.save(order)
        return dict(order)


clock = FixedTime(datetime(2026, 11, 29, tzinfo=timezone.utc))
repo = OrderRepository()
service = OrderService(repo, clock, discount_percent=10)

assert service.create(105)["total_vnd"] == 95
assert repo.count() == 1
~~~

This cleanly illustrates **separating dependencies and test state**. Note that the in-memory repository lacks locking, order IDs, concurrency control, durability, or rollback. Since records here hold scalar/immutable datetime values, shallow copying suffices; adding mutable nested structures requires revisiting the copy contract.

### 16.4. Step 4 — Move Wiring to the Startup Boundary

Instead of creating `OrderRepository()` or `SystemClock()` inside business methods, move implementation selection to the **application composition root**. Production injects a DB repository; tests inject fakes; `calculate_payable` stays identical.

Give each dependency an appropriate lifetime:

- Config snapshot: read-only shared value object.
- Clock: shareable stateless service.
- DB repository: shared facade/pool, with per-request/per-unit transactions/connections properly scoped.
- Request context: never leaked across concurrent requests.
- Cache: explicit invalidation, concurrency, and expiration policies.

### 16.5. Step 5 — Maintain Compatibility During Migration

When legacy modules have many callers, keep a temporary **adapter** preserving the old API while delegating to the injected service:

1. Add regression tests locking down preserved legacy behavior.
2. Add tests for the global-free core.
3. Migrate callers in batches.
4. Remove remaining direct global accesses.
5. Retire the adapter or publish a versioned API change.

**Never "fix" a global dict by replacing it with a 20-method global singleton** while leaving ownership, lifetimes, tests, and boundaries untouched. The goal is cutting **implicit dependencies**, not writing longer code.

## 17. Common Mistakes and How to Spot Them

| Misconception or bug | Consequence | Evaluation or fix |
| --- | --- | --- |
| "Global variables are always wrong" | Loses legitimate shared configs/pools | Intentional sharing needs clear owners, lifetimes, and boundaries |
| "Only globals are implicit dependencies" | Overlooks clocks, RNGs, files, DBs, env vars | List all data sources outside parameters |
| "Wrapping globals in a singleton fixes it" | Callers still rely on a hidden registry | Inject dependencies from composition root |
| "Passing as a parameter makes data thread-safe" | Multiple calls still alias one mutable dict | Identify owners and synchronize mutations |
| "Using `Lock` makes the whole system safe" | Locks only protect callers using that lock | Match synchronization scope to source of truth |
| "Locking individual statements is enough" | Check-then-write still races in between | Lock the entire atomic state transition |
| "Python's GIL makes logic atomic" | Lost updates and corrupted invariants | Rely on explicit sync contracts, not bytecode guesses |
| "DB transactions keep caches consistent" | Cache copies can still go stale | Design cache invalidation and consistency policies |
| "One global cache across all requests is safe" | Leaks tenant, permission, or locale data | Include scope dimensions in keys and enforce auth |
| "Assigning `copy = original` copies data" | Both names alias one mutable object | Distinguish aliases from copies |
| "Shallow copy isolates the whole object graph" | Nested records still mutate via aliases | Copy to sufficient depth or use immutable values |
| "Returning a tuple guarantees immutability" | Tuples can contain mutable lists/dicts | Check immutability at every level |
| "Just adding `frozen=True` suffices" | Child objects can still mutate | Enforce deep immutability when required |
| "Same arguments always yield same output" | Functions still read clocks, RNGs, or DBs | Pass snapshots/clocks/data sources explicitly |
| "Using a seeded RNG makes secure tokens" | Predictable pseudorandom sequences | Separate cryptographic RNGs from test seeds |
| "Passing fake tests proves real DB works" | Fakes omit isolation and timeouts | Run integration tests on real DBs |
| "Passing a multithreaded test a few times proves safety" | Fails to cover all interleavings | Combine invariants, sync, and stress tests |
| "Timeout means the server didn't run the request" | Retries duplicate side effects | Use idempotency and status verification |
| "JSON over HTTP is the same Python object" | Misunderstands cross-process updates | Model serialize–transmit–parse and explicit sync |
| "Stateless means zero state anywhere" | Ignores DB/queue/remote state | Distinguish handler state from business state |
| "Copying everything is always safe and fast" | High memory cost; may still share resources | Pick ownership/snapshots by actual need |
| "Callbacks inside locks are harmless" | Deadlocks, reentrancy, long blocking | Bound lock scope and avoid arbitrary callbacks |
| "Adding `request_id` stops duplicates" | Concurrent duplicate keys can still execute twice | Persist and check idempotency keys atomically |
| "Hiding internals automatically lowers coupling" | Callers still rely on global registries and hidden effects | Publish clear interfaces, lifecycles, and dependencies |
| "Same DB ID means same memory reference" | Local snapshots don't auto-refresh | Distinguish logical identity from in-memory objects |

**Quick self-check:** If a function can fail merely because it ran after another function, or changes behavior across environments without any hint in its signature, audit its **undeclared dependencies** first.

## 18. Practice Exercises with Guided Solutions

Exercises progress from tracing local state to multi-component architecture. For each, identify: **what state is shared, who owns it, which dependencies are hidden, what correctness invariant must hold, and how to test/fix it.**

### Exercise 1 — Same Arguments, Different Results

~~~python
counter = 0

def next_id(prefix: str) -> str:
    global counter
    counter += 1
    return f"{prefix}-{counter}"

print(next_id("INV"))
print(next_id("INV"))
~~~

**Task:** Predict output; why is this function impure? Is stateful ID generation always a bug?

**Solution guide:** Prints `INV-1` then `INV-2`. Reads/mutates module variable `counter`. Impure because identical `prefix` gives different outputs and mutates external state. Sequential ID generation legitimately needs state; the real concerns are **ownership, uniqueness, process scope, durability, and concurrency**. An in-process global counter does not guarantee uniqueness across multiple workers or restarts.

### Exercise 2 — Making Dependencies Explicit

Given:

~~~python
DISCOUNT_PERCENT = 10

def payable(price: int) -> int:
    return price - price * DISCOUNT_PERCENT // 100
~~~

**Task:** Rewrite so the calculation depends only on arguments.

**Solution guide:**

~~~python
def payable(price: int, discount_percent: int) -> int:
    if type(price) is not int or price < 0:
        raise ValueError("Invalid price")
    if type(discount_percent) is not int or not 0 <= discount_percent <= 100:
        raise ValueError("Invalid discount_percent")
    return price - price * discount_percent // 100
~~~

Callers resolve the discount policy externally and pass it in; computation tests never touch globals.

### Exercise 3 — Passes Alone, Fails Together

~~~python
visited = set()

def mark(x: str) -> None:
    visited.add(x)

def test_a():
    assert "P01" not in visited
    mark("P01")

def test_b():
    assert "P01" not in visited
~~~

**Task:** Why can `test_b` fail when run after `test_a`? Propose a fix beyond manual global clearing.

**Solution guide:** Both tests share global `visited`; test A leaves state behind. Create a dedicated `VisitedStore` or fresh set per test fixture and **inject** it where needed. Clearing globals in setup/teardown works on legacy code yet is error-prone and breaks under parallel test execution.

### Exercise 4 — Do Parameters Stop Aliasing?

~~~python
def set_flag(options: dict) -> None:
    options["debug"] = True

a = {"debug": False}
b = a
set_flag(a)
print(b["debug"])
~~~

**Task:** What prints? Does switching from globals to passing `options` prevent side effects?

**Solution guide:** Prints `True` because both names reference the same mutable dict. Injecting dependencies clarifies data flow yet **does not eliminate mutation**. If contracts forbid side effects, construct new data or pass immutable values/copies.

### Exercise 5 — Shallow Copy and Nested Objects

~~~python
source = {"tags": ["new"], "paid": False}
copy_1 = source.copy()

copy_1["tags"].append("vip")
copy_1["paid"] = True
print(source)
~~~

**Solution guide:** `source["tags"]` becomes `["new", "vip"]`, while `source["paid"]` stays `False`. Shallow copy duplicates the outer dict while sharing the list under `tags`. To avoid mutating `source` at any depth, copy deeply enough or design immutable values.

### Exercise 6 — Reading Current Time

`is_expired(expires_at)` calls the system clock directly.

**Task:** Give two testing problems and one refactor.

**Solution guide:** Tests near deadlines flake; tests depend on host timezones/clocks; simulating past/future timestamps is awkward. Refactor to pure `is_expired(expires_at, now)`, or inject a `Clock` with a fake in tests. Specify timezone and comparison rules precisely.

### Exercise 7 — Mutable Default State

~~~python
def collect(value: int, buffer: list[int] = []) -> list[int]:
    buffer.append(value)
    return buffer

x = collect(1)
y = collect(2)
print(x, y, x is y)
~~~

**Solution guide:** After the second call, both `x` and `y` point to `[1, 2]`, and `x is y` is `True`. The default list is allocated once at function definition. Fix with `None` default allocating a fresh list, or design an explicit in-place API contract.

### Exercise 8 — At What Scope Do Locks Work?

A web service runs four **processes** across two servers. Each worker owns its own `threading.Lock`, while all update `inventory` in one DB.

**Task:** Do per-worker locks prevent overselling globally?

**Solution guide:** No. Per-process locks only coordinate threads sharing that exact lock instance. Other processes/hosts write concurrently. Enforce invariants via transactions or conditional updates in the **authoritative DB** or equivalent cross-process coordination.

### Exercise 9 — Incorrect Lock Scope

~~~python
with lock:
    current = inventory["P01"]

if current >= 1:
    with lock:
        inventory["P01"] = current - 1
~~~

**Task:** Why are two separate lock blocks insufficient to protect the invariant?

**Solution guide:** Between releasing the first lock and acquiring the second, another thread can update stock, making `current` stale. Hold one lock across the entire **read–check–update** sequence, and ensure every mutator uses that lock. For multi-process stores, use DB transactions/primitives.

### Exercise 10 — Detecting Lost Updates

A product has 1 unit left. Two requests both read 1, both sell, and both write 0.

**Task:** Does a final stock of 0 prove the system worked properly?

**Solution guide:** No. Final stock is non-negative, yet the system confirmed **two orders** for one unit. Invariants must relate confirmed orders and inventory counts; state transitions must be atomic. Checking one final balance field misses the discrepancy.

### Exercise 11 — Conditional SQL Updates

~~~sql
UPDATE inventory
SET stock = stock - :qty
WHERE product_id = :product_id
  AND stock >= :qty;
~~~

**Task:** What must the app do before and after this query to treat an order as successful?

**Solution guide:** Validate `qty` is a positive integer; run within an appropriate transaction; check updated row count and handle errors/rollbacks. When creating an order and deducting stock together, coordinate in one transaction with consistency constraints; never emit confirmations before required state commits.

### Exercise 12 — Cache Missing a Key Dimension

A cache stores profile alerts by `user_id`. Output also depends on `locale` and `role`. Two requests for the same user with different roles get the same cached payload.

**Task:** Where is the bug, and is adding `locale` and `role` to the key alone enough?

**Solution guide:** The cache key omits dimensions affecting output, risking wrong language or leaking privileged data. Adding those dimensions to the key is part of the fix; also enforce authorization checks at appropriate layers, invalidation when roles change, limits on cached sensitive data, and cache lifetimes.

### Exercise 13 — Cache Miss vs. `None`

~~~python
cache = {"x": None}
result = cache.get("x")
~~~

**Task:** Does `result is None` prove key `"x"` is absent? Distinguish them in code.

**Solution guide:** No; `"x" in cache` is `True`. Check key membership first, or use a sentinel:

~~~python
MISSING = object()
result = cache.get("x", MISSING)
assert result is not MISSING
assert result is None
~~~

### Exercise 14 — Fake Repositories vs. Concurrency Correctness

`can_order(fake, "P01", 2)` returns `True` when the fake holds 3 units.

**Task:** What does this test prove, and what does it not prove?

**Solution guide:** It proves **decision logic on the state read from the fake** for this test case, yet proves nothing about real DB transactions, contention, timeouts, or rollbacks. Add integration/concurrency tests on the DB adapter and reason about invariants.

### Exercise 15 — HTTP JSON Is Not the Same Object

Client sends `{"items":[1,2]}` to server. Server parses it and appends 3.

**Task:** Does the list in client memory update automatically? Why?

**Solution guide:** Normally no. Data serializes over the network and parses into a separate object on the server. The client updates only if it receives a response/event and applies it. Equal data or domain IDs are not shared memory objects.

### Exercise 16 — Payment Retries

Server committed a transaction, yet the response dropped. Client retries.

**Task:** Why does a per-request handler that works individually still fail business correctness? Propose a mechanism.

**Solution guide:** If every request creates a new transaction, the business effect runs twice. Use an idempotency key with a durable status record updated atomically, verifying matching payloads and retry policies. Under concurrent duplicate requests, handle contention atomically rather than `if key in seen` followed by a separate write.

### Exercise 17 — Read-Only View vs. Snapshot

A service exposes `get_settings()` either as a read-only view of the live config object or an immutable point-in-time snapshot.

**Task:** How do both behave when configuration updates?

**Solution guide:** A read-only view stops callers from mutating through the view yet **reflects subsequent updates** from the owner. A snapshot freezes values at call time so multi-step operations see one consistent version, trading copy/storage overhead. Pick based on consistency requirements and update boundaries.

### Exercise 18 — Order-Dependent Tests

One test sets `MODE="test"` in the environment without restoring it; a subsequent test checks default behavior.

**Task:** Give two ways to improve this.

**Solution guide:** Inject configuration objects constructed per test instead of reading `os.environ` everywhere. When testing env parsing directly, use a fixture/monkeypatch that **restores state after the test** and avoid running process-env-mutating tests concurrently without isolation.

### Exercise 19 — Copy vs. Share Trade-Offs

An API receives a list of one million records and sums an integer field without mutating anything.

**Task:** Must it `deepcopy` before summing? Why?

**Solution guide:** Not necessarily. If data stays stable during computation per contract, a single \(O(n)\) read pass needs zero copies. `deepcopy` adds time/memory overhead; if concurrent writers can mutate data mid-read, solve consistency via snapshots, locks, or proper read isolation rather than merely promising "this function won't mutate."

### Exercise 20 — Moving Dependencies to the Composition Root

`ReportService`'s constructor calls `DatabaseClient.instance()`, `SystemClock.now()`, and `GlobalConfig.current()`.

**Task:** Identify at least three dependencies and propose an alternative design.

**Solution guide:** Implicit dependencies on DB client/singleton, clock, and config (plus potentially logger, filesystem, or network). Build interfaces/values (repository, clock, config snapshot) in the composition root and inject them into the constructor. Tests use fake DB, fixed clock, and custom config. Remember DI does not replace verifying DB transactions and network faults.

## 19. Summary and Checklist

Maintainable programs do not eliminate all state; they make **important state and side effects visible, controllable, and clearly owned**.

Five core principles:

1. **Declare dependencies:** values, time, config, data sources, and services needed by a function belong in its contract or are explicitly injected.
2. **Scope state properly:** per-call, per-request, per-object, per-process, or system-wide; never store per-user or per-transaction data in globals.
3. **Protect invariants on updates:** checks and writes must coordinate atomically at the scope of the source of truth; DI alone does not provide atomicity.
4. **Separate logic from side effects:** functional cores test domain rules cleanly; imperative shells manage I/O, transactions, networking, and resource lifecycles.
5. **Test independently and measure costs:** mock clocks/repositories where appropriate; test real transactions, concurrency, and external errors; weigh copy, lock, cache, and latency trade-offs explicitly.

Checklist before completing a function or module:

- [ ] Do I know **every piece of state** the output depends on, including clocks, RNGs, env, caches, files, and DBs?
- [ ] Are key dependencies **explicit in parameters, constructors, or contracts**?
- [ ] Is **ownership** clear—who owns state, who reads/mutates it, and when it expires?
- [ ] Is state stored in the **smallest scope meeting sharing needs**?
- [ ] Have **module globals, singletons, and mutable defaults** been avoided across tests/requests?
- [ ] Are **mutations** or returned mutable internals clearly disclosed?
- [ ] Are copies defined as **shallow/deep/snapshot/view**? Are child objects still shared?
- [ ] Are **state invariants** and update pre/postconditions documented and enforced?
- [ ] Under concurrency, do read–check–write sequences have **atomicity** at the right scope?
- [ ] Does the lock protect one object, one process, or a multi-process source of truth?
- [ ] With DBs, do transactions, constraints, row counts, and retries satisfy domain rules?
- [ ] With caches, do keys and scopes include **role/tenant/locale/version** where needed?
- [ ] Does the cache define **TTL, invalidation, staleness, and null values**?
- [ ] Over networks, are **serialization, timeouts, retries, idempotency, and duplicate messages** handled?
- [ ] Do unit tests use **isolated fixtures, fixed clocks, and fake repositories** appropriately?
- [ ] Do integration tests verify real adapters, DB transactions, and concurrent contention?
- [ ] Have costs of **copying, locking, I/O, and resource lifecycles** been analyzed?
- [ ] Do legitimately shared resources have explicit owners or interfaces instead of hidden registries?

**Conclusion:** Implicit dependencies cause a function's behavior to shift for reasons invisible at the call site; uncontrolled shared state makes code hard to test, hard to reason about, and buggy under concurrency. The solution goes beyond deleting the `global` keyword: **redesign the relationships among state, owners, dependencies, state transitions, and I/O boundaries**. When those relationships are explicit, you can verify business rules, test repeatably, control performance, and build modules that collaborate reliably.
