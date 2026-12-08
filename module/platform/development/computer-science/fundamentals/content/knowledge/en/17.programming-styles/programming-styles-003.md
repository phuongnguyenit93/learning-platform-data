# Object-Oriented Programming: Objects, Responsibilities, and Collaboration

In a sales system, the requirement "a customer places an order" is not just calling one function. The program must record products, validate quantities, calculate totals, verify stock availability, persist the order, and respond to the user. We could put all of that into one very long function; yet when shipping rules, promotions, and payment methods change, that function often becomes hard to understand and hard to test. **Object-oriented programming** (OOP) proposes a way of organizing software: identify meaningful objects, give each object **clear responsibilities**, and let them **collaborate through interfaces/behavior** to fulfill a requirement.

OOP is not simply "writing many `class` definitions," nor is it a rule that "all data must live inside objects." A useful design must answer: Which object knows what information? Who is allowed to modify state? Who makes business decisions? Which components need to know about each other, and to what extent? Does an object protect its own invariants? Does collaboration across multiple objects accidentally create circular dependencies, state leaks, or inconsistent transactions?

The lesson **"Object-Oriented Programming: Objects, Responsibilities, and Collaboration"** belongs to the **Programming Styles** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. Its content connects computational thinking, data representation, logic, algorithms, data structures, and complexity with how programs operate over memory, operating systems, networks, and databases. The main examples use Python so learners can practice directly; where relevant, the lesson points out conclusions that depend on language, library, and environment.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **objects, classes, identity, state, behavior, attributes, and methods**, distinguishing a class from concrete instances.
2. Distinguish **entities** (objects with identity), **value objects**, and coordinating objects or services by responsibility.
3. Articulate the rule "**which object is responsible for what?**", avoiding objects that do too much or merely hold data for others to manipulate arbitrarily.
4. Use **encapsulation** and contracted methods to protect state invariants.
5. Explain **collaboration via messages/method calls**, and trace the processing flow of a request from entry point to specialized objects.
6. Distinguish **composition/association** from **inheritance**; choose inheritance when a substitutable contract relation holds.
7. Use **polymorphism** and abstract interfaces to reduce coupling to a concrete implementation.
8. Identify levels of **cohesion**, **coupling**, and signs of unhealthy design.
9. Design a small order model with input validation, valid states, inventory coordination, and a persistence boundary.
10. Test individual object behavior and collaboration separately; understand the limits of unit tests with databases, networks, and concurrency.
11. Analyze the impact of object decomposition on **complexity, memory, I/O, network round-trips**, and modifiability.
12. Compare OOP with procedural, functional, and data-oriented styles to choose based on the problem rather than slogans.

## 2. Mental Model: Objects Have Identity, State, and Behavior

An **object** in OOP is typically understood as a unit having:

- **Identity**: how one specific object is distinguished from other objects, depending on language and model.
- **State**: the values an object stores or references at a given point in time.
- **Behavior**: the operations the object provides; these may read or transition state according to rules.
- **Interface**: the valid ways external callers can interact with the object.
- **Invariants**: conditions that must hold across all states promised by the interface.

Example of a shopping cart:

~~~text
┌─────────────────────────┐
│ Cart                    │
├─────────────────────────┤
│ owner_id = "C05"        │  ← state
│ items = [...]           │
├─────────────────────────┤
│ add(product, quantity)  │  ← behavior
│ remove(product)         │
│ total_vnd()             │
│ snapshot_items()        │
└─────────────────────────┘
~~~

If the cart specifies that each line's quantity must be a positive integer, `add` should not accept negative quantities. If the item list is internal data, external code should not be free to mutate it through another path and break the invariant.

### 2.1. Classes Differ from Objects

A **class** describes structure and behavior used to create instances; an **object/instance** is a concrete entity created at runtime.

~~~python
class Counter:
    def __init__(self, start: int = 0) -> None:
        self._value = start

    def increment(self) -> None:
        self._value += 1

    def value(self) -> int:
        return self._value


a = Counter(2)
b = Counter(2)

a.increment()
print(a.value())  # 3
print(b.value())  # 2
print(a is b)     # False
~~~

`a` and `b` are two distinct instances, even though they started with the same value. They have separate state unless we intentionally point both at a shared resource. A class describes how to create and operate on instances; it does not mean all instances share a single `_value` variable.

### 2.2. Identity and Value Equality

In Python:

~~~python
a = {"code": "P01"}
b = {"code": "P01"}
alias = a

print(a == b)      # True: equal contents
print(a is b)      # False: two distinct dictionaries
print(alias is a)  # True: alias to the same object
~~~

Two objects can have equal contents yet not be the same object in memory. Meanwhile, **business identity** such as `order_id="O10"` differs from Python's `is`: two records loaded from a database into two separate objects can still represent **one logical order**.

**Do not equate** memory identity, business identifier keys, and equality comparison. Each concept has its own scope and rules.

### 2.3. Internal State Can Change Over Time

If an order moves through states:

~~~text
DRAFT ──submit()──> SUBMITTED ──confirm()──> CONFIRMED
   │                     │
   └────cancel()─────────┘
                         └──cancel()──> CANCELLED
~~~

then the object does not merely hold a status string; it must decide **which state transitions are valid**. For instance, one cannot arbitrarily `confirm()` a cancelled order if business rules forbid it. Behavior encapsulates these rules instead of letting every module freely assign `order.status="CONFIRMED"`.

## 3. From Problem to Objects: Don't Turn Every Noun into a Class

When reading requirements, highlighting nouns like "customer," "order," and "product" is a **heuristic for exploring the model**, not an automatic class-generation algorithm. Some nouns are simple values, some are entities with lifecycles, and some concepts belong as behavior or constraints rather than classes.

### 3.1. Scenario: Placing an Order

Mini-specification:

> A customer creates an order containing one or more order lines. Each line records a product code, a positive integer quantity, and a non-negative integer unit price in VND. Before confirmation, the system must verify sufficient stock. After successful confirmation, the order's item list cannot be modified in this example.

Possible concepts to choose:

| Concept | Role | Design decision |
|---|---|---|
| `Order` | Business entity with `order_id` and status | Holds order lines, transition rules |
| `OrderLine` | Value with code, quantity, unit price | Validates fields, calculates line subtotal |
| `Inventory` or `InventoryPort` | Service/object managing stock fulfillment | Provides stock reservation/deduction operations |
| `OrderRepository` | Storage/loading boundary for orders | Hides DB or in-memory details |
| `CheckoutService` | Coordinates a workflow across multiple components | Does not itself perform every line calculation |
| `CustomerId` | Identifier value or constrained string | Does not necessarily need its own wrapper object initially |

This table is **one option**. If the application is tiny, a few data structures and pure functions may be clearer. If the system includes order cancellation, refunds, multi-warehouse stock, or complex authorization, a different model will be needed. Choose objects based on **responsibilities, lifecycles, and expected changes**, not by counting nouns.

### 3.2. Entities and Value Objects

An **entity** is typically recognized by a stable ID even when other attributes change. Two orders with the same total price are not the same order.

A **value object** is characterized primarily by its contents; two values `Money(100_000, "VND")` can be considered equal if they have the same amount and currency. Value objects are often designed to be **immutable** so they are easy to share and compare.

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Money:
    amount: int
    currency: str

    def __post_init__(self) -> None:
        if type(self.amount) is not int or self.amount < 0:
            raise ValueError("amount must be a non-negative integer")
        if self.currency != "VND":
            raise ValueError("This example only supports VND")


a = Money(100_000, "VND")
b = Money(100_000, "VND")
print(a == b)  # True
~~~

Python's `frozen=True` prevents reassigning fields through standard dataclass mechanics, but does not provide deep immutability if a field holds a mutable container. The example uses two immutable fields (`int` and `str`), matching its intent. In real currency systems, separate specifications are needed for negative amounts, refunds, fractional subunits, exchange rates, rounding rules, and accounting rules.

### 3.3. Distinguishing Data Objects from Behavioral Objects

An immutable record holding only information can still be a useful model. `Money` or `OrderLine` does not need many methods to qualify as OOP.

Conversely, a class that merely wraps a dictionary and exposes getters/setters for everything without enforcing constraints or behavior may **not improve the model** over a plain record. The measure is **whether business decisions are placed in the right location and protected**, not the method count.

## 4. Responsibilities: Who Knows, Who Does, Who Coordinates?

**Responsibility** is what an object commits to knowing or doing. It can be divided into:

- **Knowing responsibilities**: knowing values, relationships, and directly related rules.
- **Doing responsibilities**: performing calculations, making valid state transitions, asking other objects to perform work.
- **Coordinating responsibilities**: orchestrating a workflow involving multiple distinct objects.

### 4.1. Assign Responsibility Where the Needed Information Lives

An order line knows `quantity` and `unit_price`, so it can calculate its own subtotal:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class OrderLine:
    product_id: str
    quantity: int
    unit_price_vnd: int

    def __post_init__(self) -> None:
        if type(self.product_id) is not str or not self.product_id.strip():
            raise ValueError("Invalid product_id")
        if type(self.quantity) is not int or self.quantity <= 0:
            raise ValueError("quantity must be a positive integer")
        if type(self.unit_price_vnd) is not int or self.unit_price_vnd < 0:
            raise ValueError("unit_price_vnd must be a non-negative integer")

    def subtotal_vnd(self) -> int:
        return self.quantity * self.unit_price_vnd


line = OrderLine("P01", 3, 50_000)
assert line.subtotal_vnd() == 150_000
~~~

This design follows the **Information Expert** principle: place a responsibility on the object that holds the data needed for it when doing so improves cohesion and correctness. We do not need a "GlobalCalculator" knowing the internal structure of every order line just to multiply two numbers.

### 4.2. One Object Should Not Know Everything

If `OrderLine` reads the database, processes payments, and sends emails, it is pulled away from its order-line responsibility. Changes in networking, databases, or email formatting would force edits to a class that only needs to understand product, quantity, and unit price.

Conversely, if `Order` has dozens of public fields while all rules live inside a giant `OrderManager`, the design can fall into an **anemic domain model**: data objects lose responsibility for preserving invariants, while external code constantly pokes at their state. Still, pure data models remain reasonable in simple CRUD apps, data pipelines, or systems prioritizing a functional style. What must be evaluated is the **appropriate placement of rules**, not banning plain data.

### 4.3. High Cohesion

An object has good cohesion when its responsibilities serve **one clear purpose** and change for related reasons.

Example:

- `OrderLine`: validates a line item, calculates subtotal.
- `Order`: holds line items, computes total, manages order status.
- `InventoryPort`: provides stock check/reservation operations under a contract.
- `OrderRepository`: saves and loads orders.
- `CheckoutService`: orchestrates the steps of a use case.

No method-count or line-count threshold automatically defines "high cohesion." A long class can still be reasonable if all its behavior serves one invariant; a tiny class can still be poor if it mixes two unrelated responsibilities.

### 4.4. Responsibilities and Changeability

Ask: "If the discount rule changes, what must be edited? If database technology changes, what must be edited? If the interface moves from CLI to HTTP, what must be edited?"

The goal is to prevent a local change from rippling across dozens of classes. For example, switching databases should not require rewriting quantity × unit price multiplication. Separating responsibilities **does not guarantee every change touches only one file**; it makes change relationships deliberate and more predictable.

## 5. Encapsulation: Protecting Invariants Instead of Exposing Every Field

**Encapsulation** organizes data and operations behind a boundary, providing permitted interactions and restricting external code from breaking internal rules.

### 5.1. The Problem with Freely Mutable Public State

~~~python
class UnsafeOrder:
    def __init__(self) -> None:
        self.status = "DRAFT"
        self.items = []

order = UnsafeOrder()
order.status = "CONFIRMED"
order.items.append({"quantity": -3})
~~~

Nothing stops a newly created order from jumping straight to confirmed status or holding a negative-quantity line. The class exists, yet **invariants are unprotected**.

### 5.2. Providing Meaningful Behavior

~~~python
from enum import Enum

class OrderStatus(str, Enum):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"


class Order:
    def __init__(self, order_id: str):
        if type(order_id) is not str or not order_id.strip():
            raise ValueError("Invalid order_id")
        self._order_id = order_id
        self._status = OrderStatus.DRAFT
        self._lines: list[OrderLine] = []

    @property
    def order_id(self) -> str:
        return self._order_id

    @property
    def status(self) -> OrderStatus:
        return self._status

    def add_line(self, line: OrderLine) -> None:
        if self._status is not OrderStatus.DRAFT:
            raise ValueError("Lines can only be modified in DRAFT status")
        if not isinstance(line, OrderLine):
            raise TypeError("line must be an OrderLine")
        self._lines.append(line)

    def lines(self) -> tuple[OrderLine, ...]:
        return tuple(self._lines)

    def total_vnd(self) -> int:
        return sum(line.subtotal_vnd() for line in self._lines)

    def submit(self) -> None:
        if self._status is not OrderStatus.DRAFT:
            raise ValueError("Only DRAFT orders can be submitted")
        if not self._lines:
            raise ValueError("Cannot submit an empty order")
        self._status = OrderStatus.SUBMITTED

    def confirm(self) -> None:
        if self._status is not OrderStatus.SUBMITTED:
            raise ValueError("Only SUBMITTED orders can be confirmed")
        self._status = OrderStatus.CONFIRMED

    def cancel(self) -> None:
        if self._status not in (OrderStatus.DRAFT, OrderStatus.SUBMITTED):
            raise ValueError("Cannot cancel order in current status")
        self._status = OrderStatus.CANCELLED


order = Order("O10")
order.add_line(OrderLine("P01", 2, 70_000))
order.submit()
order.confirm()

assert order.status is OrderStatus.CONFIRMED
assert order.total_vnd() == 140_000
~~~

In this design, callers **ask the object to perform work** via `submit()` or `confirm()`, rather than assigning an unchecked status string directly. Each method enforces transition preconditions.

### 5.3. Limits of Encapsulation in Python

Leading underscores such as `_lines` are an **internal convention**, not an absolute security barrier. Python callers can still access `order._lines` if they deliberately choose to. Encapsulation here is a **design contract and API convention**, not an in-process security boundary against untrusted code.

`lines()` returns a **new tuple** containing `OrderLine` instances declared frozen with immutable fields in this example. Thus callers cannot `append` to the internal list or alter an item through the returned value. If lines contained mutable lists/dicts, an outer tuple **would not be enough** to protect deep immutability.

### 5.4. Two Levels of Invariant Rules

- **Local invariants of `OrderLine`**: positive integer quantity, non-negative price, non-empty code.
- **Invariants of `Order`**: status in allowed set; cannot submit when empty; cannot add lines after submit; only valid state transitions allowed.

In practice there are also **cross-object invariants**: do not confirm an order if inventory cannot reserve stock; do not confirm payment if received funds do not match; do not oversell stock across concurrent buyers. Such invariants typically span beyond a single Python object and require coordination at the orchestration, storage, or transaction layer.

### 5.5. Not Every Field Needs a Getter/Setter

A set of `get_status()` and `set_status(any_value)` methods merely hides attribute syntax without **protecting invariants**. Behavioral operations `submit()`, `confirm()`, and `cancel()` express intent better because they forbid illegal transitions.

When state is intentionally designed as a public record or DTO, getters/setters may be unnecessary. Distinguish **domain objects with behavior** from **data transferred across boundaries**: the choice depends on the class's purpose.

## 6. Collaboration: Objects Exchange Requests, Not Full Internals

A multi-object program achieves goals by **invoking each other's behavior through published interfaces**. In OOP, method invocation is often described as "message passing," though in typical Python or Java that is an in-process method call, **not equivalent to sending a network message**.

### 6.1. Which Objects Share a Task?

Task: "confirm an order if all order lines have sufficient stock."

~~~text
Customer / Controller
           |
           | checkout(order_id)
           v
    CheckoutService
      |       |       |
      |       |       +------> OrderRepository
      |       |                persist order state
      |       |
      |       +--------------> Inventory
      |                        reserve/deduct stock by rule
      |
      +----------------------> Order
                               submit()/confirm()
                               total_vnd()
                                  |
                                  v
                                OrderLine
                                  subtotal_vnd()
~~~

In a sound design, `CheckoutService` does not need to know how an order line **computes its product**: it can ask `order.total_vnd()`, while `Order` asks `OrderLine.subtotal_vnd()`. Likewise, it does not need to know whether inventory is stored in a dictionary or a database; it only needs an appropriate reservation interface.

### 6.2. Sequence Diagram of a Call

The diagram below illustrates a use-case flow; it does **not** by itself prove atomicity across DB persistence and inventory reservation:

~~~mermaid
sequenceDiagram
    actor Customer
    participant API
    participant Checkout as CheckoutService
    participant Order
    participant Inventory
    participant Repo as OrderRepository
    Customer->>API: confirm order O10
    API->>Checkout: checkout(O10)
    Checkout->>Repo: get(O10)
    Repo-->>Checkout: order
    Checkout->>Order: lines()
    Order-->>Checkout: order lines
    Checkout->>Inventory: reserve_all(lines)
    alt Insufficient stock
        Inventory-->>Checkout: False
        Checkout-->>API: report out of stock
    else Stock reserved
        Inventory-->>Checkout: True
        Checkout->>Order: submit()
        Checkout->>Order: confirm()
        Checkout->>Repo: save(order)
        Repo-->>Checkout: saved
        Checkout-->>API: success
    end
    API-->>Customer: result
~~~

When saving to the DB fails **after** inventory reserved stock, the diagram requires an additional policy: shared transaction rollback, releasing an identified reservation, or a compensating workflow. Ignoring that produces a broken business system even if every individual class has valid code. We will analyze transaction boundaries in a later section.

### 6.3. Collaboration Differs from Moving Everything into a "Manager"

If `CheckoutService` directly mutates `order._status`, modifies `inventory._stock`, constructs SQL, and calculates every line item, it **knows too many details**. Other objects then become mere data containers manipulated from outside.

A balanced division:

- `OrderLine` decides the subtotal of its own line.
- `Order` enforces state-transition rules and sums its lines.
- `Inventory` owns reservation operations and remaining-stock invariants.
- `OrderRepository` handles retrieval/storage per contract.
- `CheckoutService` decides the **collaboration sequence** to execute the use case and handles errors outside domain objects.

Good collaboration typically looks like **"asking the responsible object to perform what it knows"** rather than "fetching all its attributes and computing externally."

### 6.4. Don't Reach Deeply Through Chains of Objects

Example:

~~~python
# Design smell if callers must understand multiple internal layers:
city = order.customer.profile.address.city
~~~

Attribute access chains themselves are **not always wrong**: for a read-only DTO/read model, they can be clear. However, if business logic in many places repeatedly depends on the deep shape of internal objects, changing `customer.profile.address` forces widespread edits.

When appropriate, place behavior closer to the object owning the data:

~~~python
# Idea: Order or ShippingAddress exposes a meaningful behavior
# if the domain has rules determining the delivery destination.
shipping_destination = order.shipping_destination()
~~~

Do not create hundreds of pointless forwarding methods merely to hide dots. **The right level of encapsulation is guided by invariants and expected changes**, not by counting dots.

## 7. Object Relationships: Association, Composition, and Ownership

In an OOP model, objects may **know about each other**, **contain or reference each other**, and **coordinate lifecycles**. Not every reference carries the same ownership semantics.

### 7.1. Association

An `Order` might reference a `CustomerId`, or a service might hold a reference to a repository.

~~~python
class OrderLookupService:
    def __init__(self, repository):
        self._repository = repository
~~~

This is an association: the service knows where to find orders via an interface. One cannot infer from a Python attribute alone that the service "owns" the entire lifecycle of the repository; the repository may be shared across multiple services.

### 7.2. Composition — Parts Belonging Meaningfully to a Whole

An order consists of order lines, and in a simple model, lines depend on the order's lifecycle:

~~~text
Order ("O10")
  ├── OrderLine(P01, 2, 70000)
  └── OrderLine(P21, 1, 40000)
~~~

In domain-modeling terms, order lines are **components** of the order. However, Python simply stores references in a list; the language does not automatically enforce all business ownership rules or "delete child objects when the order is deleted" in the UML sense.

Therefore, composition has two layers of meaning:

1. **Model:** whole–part relationship, invariants, and defined lifecycles.
2. **Implementation:** specific objects/IDs/references and ownership policies in language memory or a database.

### 7.3. Aggregation — A Weaker Collection

A class has many students, yet students continue to exist when the class ends. Where a model needs to distinguish this, it is a looser aggregate relationship than composition. However, fine-grained UML distinctions about aggregation often add little value if the problem has no specific lifecycle requirements.

**Do not try to use every UML arrow type** before understanding invariants and ownership. Ask: "If the parent object ceases to exist, do child objects still make sense and have permission to exist independently?"

### 7.4. Multiplicity and Uniqueness

An `Order` has many lines. If two lines have the same `product_id`, are they two valid lines or must they be merged? This is a **business rule**, not something that automatically follows from using a list, set, or map.

For instance, `_lines: list[OrderLine]` allows multiple lines with the same product ID. If the rule says "each product appears at most once," we can check before adding or use a keyed structure, while staying consistent with line ordering and price-history requirements.

### 7.5. Ownership Scope Affects Correctness Under Aliasing

If external code keeps a list and passes it into an object:

~~~python
class BadOrder:
    def __init__(self, lines: list[OrderLine]):
        self._lines = lines  # directly retains caller's list


lines = [OrderLine("P01", 1, 30_000)]
order = BadOrder(lines)
lines.append(OrderLine("P02", 1, 20_000))
~~~

A caller mutating `lines` can alter `order`'s contents without going through its business rules. When accepting a mutable structure, a constructor must decide whether to **retain the reference or copy it**. A shallow copy of the list suffices to block callers from adding/removing elements externally when each `OrderLine` is immutable as in this example; with mutable child elements, a stronger policy is needed.

## 8. Inheritance or Composition? Use the Right Relationship

**Inheritance** creates a relationship between subclass and superclass in which the subclass can reuse or specialize behavior defined by the superclass. **Composition** builds an object from component parts and delegates work to them.

Do not use inheritance just because two classes share some attribute names.

### 8.1. Example of Substitutable Inheritance

Suppose an application sends notifications across multiple channels. One approach defines an interface:

~~~python
from abc import ABC, abstractmethod

class Notifier(ABC):
    @abstractmethod
    def send(self, recipient: str, message: str) -> None:
        """Send notification per contract; may raise errors."""


class ConsoleNotifier(Notifier):
    def send(self, recipient: str, message: str) -> None:
        print(f"{recipient}: {message}")
~~~

`ConsoleNotifier` implements the sending interface. Any place using `Notifier` can swap in another implementation if all implementations **satisfy the same contract**. However, if one implementation silently drops notifications or requires stricter conditions, substitutability breaks.

### 8.2. Liskov Substitution Principle: More Important Than Class Names

A subclass must not break expectations that valid clients rely on from the superclass. Expressed by contract:

- Do not impose **stronger preconditions** unknown to existing clients.
- Do not weaken promised **postconditions and invariants**.
- Do not unexpectedly alter the meaning of errors or key side effects.

For example, a subtype of `Notifier` accepting only internal-domain addresses when `Notifier`'s contract promises to accept any valid recipient is not substitutable everywhere, unless the superclass contract already stated that restriction.

**Not every class in a system needs to sit in a deep inheritance tree.** Many cases simply need a small interface implemented directly.

### 8.3. Composition with Swappable Strategies

Suppose shipping fees depend on a calculation policy:

~~~python
from typing import Protocol

class ShippingPolicy(Protocol):
    def fee_vnd(self, weight_grams: int) -> int: ...


class FlatShipping:
    def __init__(self, fee: int):
        if type(fee) is not int or fee < 0:
            raise ValueError("fee must be non-negative")
        self._fee = fee

    def fee_vnd(self, weight_grams: int) -> int:
        if type(weight_grams) is not int or weight_grams < 0:
            raise ValueError("Invalid weight")
        return self._fee


class WeightShipping:
    def __init__(self, base_fee: int, per_kg: int):
        if any(type(x) is not int or x < 0 for x in (base_fee, per_kg)):
            raise ValueError("Fees must be non-negative")
        self._base_fee = base_fee
        self._per_kg = per_kg

    def fee_vnd(self, weight_grams: int) -> int:
        if type(weight_grams) is not int or weight_grams < 0:
            raise ValueError("Invalid weight")
        whole_kg_rounded_up = (weight_grams + 999) // 1000
        return self._base_fee + whole_kg_rounded_up * self._per_kg


class DeliveryQuote:
    def __init__(self, policy: ShippingPolicy):
        self._policy = policy

    def total_vnd(self, order_total: int, weight_grams: int) -> int:
        return order_total + self._policy.fee_vnd(weight_grams)


flat = DeliveryQuote(FlatShipping(20_000))
by_weight = DeliveryQuote(WeightShipping(10_000, 15_000))

assert flat.total_vnd(100_000, 1500) == 120_000
assert by_weight.total_vnd(100_000, 1500) == 140_000
~~~

`DeliveryQuote` **has a** `ShippingPolicy`; it does not need to inherit from each shipping fee type. In Python, `Protocol` supports compatibility based on **method structure** during static type checking; it does not automatically enforce all domain conditions at runtime.

The per-kg ceiling rule is an **illustrative rule**, not a universal shipping standard. If regional pricing, caps, or discounts apply, corresponding contracts and tests must be added.

### 8.4. When Is Inheritance Reasonable?

Consider it when:

- There is a meaningful **is-a** relationship satisfying substitutability.
- Multiple implementations share stable base behavior.
- A framework/library provides an extension point designed around inheritance.
- The development team controls the contract between superclass and subclass.

Be cautious when:

- Subclasses repeatedly override methods to disable parent behavior.
- A parent class change breaks unrelated subclasses.
- Deep inheritance trees obscure which method runs.
- A parent class is chosen just to reuse a few lines of code rather than for a substitutable contract.

**Prefer composition when assembling independent capabilities**, without turning that phrase into an absolute ban on inheritance.

## 9. Polymorphism: Collaborating with Behavior Rather Than Concrete Classes

**Polymorphism** allows multiple objects with different implementations to be used through **one compatible contract**. In Python, this can use duck typing, `Protocol`, or ABCs; other languages may use interfaces, virtual methods, or other mechanisms.

### 9.1. A Client Needs Not Know the Concrete Notifier Type

~~~python
class CollectingNotifier:
    def __init__(self) -> None:
        self.messages: list[tuple[str, str]] = []

    def send(self, recipient: str, message: str) -> None:
        self.messages.append((recipient, message))


def announce_confirmation(
    notifier: Notifier,
    recipient: str,
    order_id: str,
) -> None:
    notifier.send(recipient, f"Order {order_id} confirmed")


fake = CollectingNotifier()
announce_confirmation(fake, "customer@example.test", "O10")
assert fake.messages == [
    ("customer@example.test", "Order O10 confirmed")
]
~~~

Under Python's duck-typing runtime semantics, this works with `CollectingNotifier` even without inheriting `Notifier`, because it provides a matching `send` method. However, the type annotation `Notifier` is an ABC, so static type checkers may require a nominal subtype relationship; to accept structural typing statically, define a separate `Protocol`.

### 9.2. Polymorphism Does Not Eliminate Correctness Requirements

If an object has `send(...)` but:

- misreads the recipient address;
- sends twice when the API promises once;
- swallows all errors and reports success;
- delivers to another user;

then matching method names **are not enough** to satisfy the `Notifier` contract. Polymorphism is valuable when implementations are **substitutable in observable behavior**, not merely in signature.

### 9.3. Small Interfaces Reduce Coupling

If a service only needs to read stock quantities, do not force it to depend on a giant interface covering sales, payments, shipping, analytics, and user management. A focused interface lets clients know less:

~~~python
class StockReader(Protocol):
    def quantity_of(self, product_id: str) -> int: ...


class AvailabilityService:
    def __init__(self, stock: StockReader):
        self._stock = stock

    def can_fulfill(self, product_id: str, quantity: int) -> bool:
        if type(quantity) is not int or quantity <= 0:
            return False
        return self._stock.quantity_of(product_id) >= quantity
~~~

Yet `can_fulfill` only returns a decision **at read time**. It cannot promise stock will still be available when confirmation executes under concurrent transactions. Do not let a "clean" interface signature obscure business atomicity boundaries.

### 9.4. Polymorphism and Cost

An indirect call through an interface may carry small overhead or be optimized by the compiler depending on language/runtime. The main cost usually lies in the invoked work: DB queries, network calls, disk reads, or data-processing algorithms.

Do not abandon reasonable substitutability out of fear that "every method call is slow"; equally, do not build a dense web of abstraction layers around a constant-time addition. **Measure in the target environment and weigh design complexity** instead.

## 10. Explicit Dependencies: From Collaborating Objects to Dependency Injection

An object often needs other objects: repositories, inventory, notifiers, clocks, payment clients. How **dependencies are provided** determines the level of coupling among components.

### 10.1. Hidden Dependencies Make Classes Hard to Test

~~~python
# Illustrating a design smell:
class BadCheckout:
    def checkout(self, order_id: str) -> None:
        order = GLOBAL_DATABASE.find_order(order_id)
        GLOBAL_PAYMENT_GATEWAY.charge(order.total_vnd())
        GLOBAL_MAILER.send(order.customer_email, "Paid")
~~~

The class has one short method yet depends on three globals invisible in its constructor and signature. To unit-test its logic in isolation, we must configure global database, payment gateway, and mailer objects or monkeypatch them. Switching payment providers may force edits to the coordinating class.

### 10.2. Constructor Injection

~~~python
class CheckoutCoordinator:
    def __init__(self, order_repository, inventory, notifier):
        self._orders = order_repository
        self._inventory = inventory
        self._notifier = notifier
~~~

Dependencies are passed through the constructor, so the instantiator knows what the service needs. In a larger system, these dependencies can be typed with `Protocol`/interfaces to support static checking and swappable implementations.

**Dependency injection (DI)** is not a separate programming language, does not require a container, and does not automatically make injected dependencies thread-safe or transactionally sound. It clarifies **how components are wired**; business contracts still must be designed.

### 10.3. Composition Root

The **composition root** is where the program selects implementations and wires objects into a system:

~~~text
composition root (startup)
 ├── create database pool
 ├── create SqlOrderRepository(pool)
 ├── create SqlInventoryGateway(pool)
 ├── create EventNotifier(publisher)
 └── create CheckoutService(order_repo, inventory, notifier)
~~~

When running unit tests:

~~~text
test setup
 ├── create FakeOrderRepository()
 ├── create FakeInventory()
 ├── create CollectingNotifier()
 └── create CheckoutService(fake_repo, fake_inventory, fake_notifier)
~~~

Wiring at the "application shell" is allowed to know concrete implementations, leaving business classes minimally coupled to storage technology.

### 10.4. Not Every Dependency Must Be Held for the Whole Lifetime

Not every dependency needs to be stored in a `self._x` field. It can be passed as a method parameter:

~~~python
def create_shipping_quote(
    amount_vnd: int,
    weight_grams: int,
    policy: ShippingPolicy,
) -> int:
    return amount_vnd + policy.fee_vnd(weight_grams)
~~~

If the policy varies per request, passing it to the method clarifies scope. If a service uses a stable policy throughout its lifetime, constructor injection makes more sense. **Choose dependency scope by real lifetime**, rather than enforcing one universal pattern.

## 11. End-to-End Example: Objects Collaborating on a Use Case

We build an **in-process illustration**: the two domain types `OrderLine` and `Order` defined in sections 4–5; the coordinating service uses interfaces to access orders and reserve stock.

**Goals:**

- An order in DRAFT status has at least one valid line.
- Reservation succeeds when the **total quantity needed for each product** does not exceed available stock.
- If stock is insufficient, do not deduct inventory and do not confirm the order.
- If reservation succeeds, the order is submitted and then confirmed.
- Inventory and repository can be replaced with fakes in tests.

### 11.1. Contracts of Collaborating Objects

~~~python
from typing import Protocol

class OrderRepositoryPort(Protocol):
    def get(self, order_id: str) -> Order: ...
    def save(self, order: Order) -> None: ...


class InventoryPort(Protocol):
    def reserve_all(self, lines: tuple[OrderLine, ...]) -> bool:
        """Reserve all lines or none, per contract."""
        ...
~~~

`CheckoutService` does not need to know whether inventory lives in a dictionary, a DB, or another service. However, `reserve_all`'s contract itself must specify **all-or-nothing** handling across multiple lines, otherwise the use case could reserve some products and fail partway.

### 11.2. Coordinating Service

~~~python
class CheckoutService:
    def __init__(self, repo: OrderRepositoryPort, inventory: InventoryPort):
        self._repo = repo
        self._inventory = inventory

    def checkout(self, order_id: str) -> bool:
        order = self._repo.get(order_id)

        if order.status is not OrderStatus.DRAFT:
            raise ValueError("Order is no longer in DRAFT status")

        lines = order.lines()
        if not lines:
            raise ValueError("Cannot checkout an empty order")

        if not self._inventory.reserve_all(lines):
            return False

        order.submit()
        order.confirm()
        self._repo.save(order)
        return True
~~~

**Responsibilities are divided:** `CheckoutService` coordinates sequence; `Order` enforces state rules; `OrderLine` ensures field types/ranges; `InventoryPort` guarantees reserving all stock or none; `OrderRepositoryPort` provides load/save boundaries.

**Important limitation:** The code above has **no transaction spanning inventory and repository**. If `reserve_all` deducts stock and `save` fails, the two states diverge. This is an **example of responsibility separation**, not a production-safe checkout service.

### 11.3. Fake Inventory: Aggregating Quantities per Product Code

An order can contain two lines with the same product code. Checking each line independently against initial stock without aggregating would risk over-confirming.

~~~python
from collections import Counter
from threading import Lock

class InMemoryInventory:
    def __init__(self, initial: dict[str, int]):
        if any(type(v) is not int or v < 0 for v in initial.values()):
            raise ValueError("Stock must be a non-negative integer")
        self._stock = dict(initial)
        self._lock = Lock()

    def reserve_all(self, lines: tuple[OrderLine, ...]) -> bool:
        needed: Counter[str] = Counter()
        for line in lines:
            needed[line.product_id] += line.quantity

        with self._lock:
            if any(
                self._stock.get(product_id, 0) < quantity
                for product_id, quantity in needed.items()
            ):
                return False

            for product_id, quantity in needed.items():
                self._stock[product_id] = self._stock.get(product_id, 0) - quantity
            return True

    def quantity_of(self, product_id: str) -> int:
        with self._lock:
            return self._stock.get(product_id, 0)
~~~

`Counter` sums quantities per code; the lock protects the **entire check-and-deduct step** on one instance, provided all updates to that data honor the same lock. It **does not** protect inventory across multiple processes/DBs, nor does it place `repo.save` into the same transaction.

### 11.4. Fake Repository and Running the Example

~~~python
class InMemoryOrderRepository:
    def __init__(self):
        self._orders: dict[str, Order] = {}

    def add(self, order: Order) -> None:
        if order.order_id in self._orders:
            raise ValueError("Duplicate order_id")
        self._orders[order.order_id] = order

    def get(self, order_id: str) -> Order:
        return self._orders[order_id]

    def save(self, order: Order) -> None:
        if order.order_id not in self._orders:
            raise KeyError(order.order_id)
        self._orders[order.order_id] = order


order = Order("O10")
order.add_line(OrderLine("P01", 2, 70_000))
order.add_line(OrderLine("P01", 1, 70_000))

repo = InMemoryOrderRepository()
repo.add(order)
stock = InMemoryInventory({"P01": 3})
service = CheckoutService(repo, stock)

assert service.checkout("O10")
assert order.status is OrderStatus.CONFIRMED
assert stock.quantity_of("P01") == 0
assert order.total_vnd() == 210_000
~~~

This succeeds because the two lines for the same code are summed into a demand of 3 units. If stock only had 2, `reserve_all` returns `False`, stock is untouched, and the service returns `False`; the order remains DRAFT under this flow.

**Additional limitation:** The fake repository stores **the exact `Order` object** created by the caller. Mutations through another reference become visible even without calling `save`; the fake does not simulate DB serialization/transactions and provides no multi-thread isolation. It suits testing class collaboration, not proving real DB safety.

### 11.5. Why a Coordinating Service Is Not Always a "God Object"

A service is allowed to coordinate multiple objects if it focuses on **one clear use case**. The problem arises when it starts holding all structural details, computing every rule, building SQL, managing email, enforcing authorization, and handling dozens of unrelated use cases.

Pragmatic rule: **domain objects own local rules; services coordinate sequences across boundaries; adapters handle external details.** You do not need a new class for every statement.

## 12. When Multiple Objects Update Together: Transactions and Consistency

Proper responsibility separation in code is **not enough** to keep business logic correct when state lives in multiple places.

### 12.1. Counterexample: Reserving Stock Then Failing to Save the Order

~~~text
Time 1: Inventory.reserve_all(...) -> True, stock deducted
Time 2: Order.confirm() -> CONFIRMED in memory
Time 3: OrderRepository.save(...) -> network or DB failure
Time 4: request returns error; stock remains reserved
~~~

If the user retries, stock might be reserved again without idempotency. If the order is later saved via another path, states can become inconsistent.

When the repository and inventory live in **one database with suitable transactions**, operations typically need coordination in **one transaction**, checking updated row counts and committing/rolling back accordingly.

### 12.2. Conditional DB Operations

Illustrative SQL for one product:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND available >= :quantity;
~~~

The application must validate positive integer `quantity`, inspect updated row counts, handle rollback/errors, and tie this to the transaction creating or updating the order. For multiple products, a transaction must protect all affected rows at an appropriate isolation level.

**Do not** consider this SQL sufficient for checkout on its own: risks remain such as duplicate `order_id`, payment, retries, event notifications, and handling zero updated rows.

### 12.3. When Systems Do Not Share a Transaction

If stock reservation lives in one service, payment in an external gateway, and order persistence in another DB, a single SQL transaction generally cannot span every step. Solutions may require:

- **Reservations with an ID and expiration (TTL)**, rather than permanent immediate deduction.
- **Idempotency keys** so retries do not duplicate effects.
- **Outbox/reliable events** to publish notifications after commit.
- **Compensating steps** when part of a workflow fails.
- A **state machine** covering states such as PENDING, RESERVED, PAID, FAILED and transition rules.

These are **distributed systems design** problems not solved merely by creating classes; OOP helps model owners and contracts so coordination is easier to understand.

### 12.4. Cross-Object Invariants

Do not check only:

\[
order.status=\mathrm{CONFIRMED}.
\]

A stronger invariant may be needed:

\[
order.status=\mathrm{CONFIRMED}
\Rightarrow inventory\_reserved(order)=\mathrm{true}
\]

per the system contract. If payment is mandatory, confirmed payment status must also be included. That requires **confirmed success events**, not merely assigning a status string inside one object.

### 12.5. Contention Between Concurrent Requests

If two requests try to buy the last unit simultaneously, both can read stock 1 and decide to order. Two `Order` instances with completely correct `confirm()` methods still do not protect stock. The inventory-deduction invariant must be enforced at the **shared source of truth**, such as atomic conditional updates or DB transactions.

**Layering for clarity and synchronizing for correctness are complementary tasks.**

## 13. Object Contracts, Errors, and Correctness Conditions

An OOP method is not specified solely by its name and types. It has **preconditions, postconditions, invariants, errors, and side effects**.

### 13.1. Design by Contract

For `Order.add_line(line)`:

- **Precondition**: `line` is a valid `OrderLine`; order is in DRAFT.
- **Success postcondition**: the line appears once more at the end of the list; status is unchanged.
- **Failure postcondition**: the order keeps its prior status and line list per the illustrative contract.
- **Invariant**: every line has positive quantity and non-negative unit price; no lines added after submit.

Written logically:

\[
\{status=DRAFT\land valid(line)\}
\ add\_line(line)\
\{lines'=lines+[line]\}.
\]

This does not require a specialized contract library; it is a way of **reasoning about and testing** permitted behavior.

### 13.2. Input Errors Differ from System Errors

A clear API distinguishes:

- `ValueError` when values such as negative quantity violate rules;
- `KeyError` or domain error when an order ID does not exist;
- state-conflict error when trying to confirm a cancelled order;
- DB/network errors requiring retry or failure reporting;
- programming bugs when internal invariants were broken.

Do not turn every exception into `False` and leave clients unable to tell out-of-stock apart from DB failures. For instance, `reserve_all(...) -> bool` should reserve `False` strictly for **insufficient stock per contract**; system errors need a separate error path. When retrying an operation with side effects, add idempotency to avoid duplicate effects.

### 13.3. Encapsulation Does Not Replace External Input Validation

Domain objects enforce local rules, yet JSON inputs still require decoding and validation. Suppose Python receives:

~~~json
{"quantity": true, "unit_price_vnd": 70000}
~~~

In Python, `bool` is a subclass of `int`, so a generic `isinstance(quantity, int)` check can accept `True` as quantity 1. `OrderLine.__post_init__` in this lesson uses `type(quantity) is int` to separate Booleans from integers per the illustrative contract.

Limits on product-code length, monetary amounts, line counts, authorization, and JSON structure are still required; class constructors do not automatically shield the system from every malformed or adversarial payload.

### 13.4. Postconditions Must Reflect External Side Effects

A `Notifier.send()` call might finish **submitting a request** to an email system without guaranteeing the recipient read it. A `PaymentGateway.charge()` return value must be defined as "accepted," "pending," or "settled."

Effective interface collaboration requires **state and error contracts** expressed with accurate semantics, not just `send() -> None`.

## 14. Testing Object Behavior and Collaboration

Testing should occur at multiple levels:

1. **Value-object unit tests**: validation, equality, calculations.
2. **Domain-entity unit tests**: state machines, invariants, transitions.
3. **Coordinating-service unit tests**: verifying the service calls dependencies properly and handles outcomes per contract, using well-behaved fakes.
4. **Integration tests**: DB adapters, networking, transactions, serialization, and real dependencies.
5. **Concurrency/fault-tolerance tests** when multiple actors access shared state.

### 14.1. Testing a Domain Object

~~~python
def test_order_transitions() -> None:
    order = Order("T01")
    assert order.status is OrderStatus.DRAFT

    try:
        order.submit()
    except ValueError:
        pass
    else:
        raise AssertionError("Empty order must not submit")

    order.add_line(OrderLine("P01", 1, 100_000))
    order.submit()
    assert order.status is OrderStatus.SUBMITTED

    try:
        order.add_line(OrderLine("P02", 1, 50_000))
    except ValueError:
        pass
    else:
        raise AssertionError("Cannot add line after submit")

    order.confirm()
    assert order.status is OrderStatus.CONFIRMED
    assert order.total_vnd() == 100_000


test_order_transitions()
~~~

This code requires no DB or HTTP. It verifies **permitted states** and actual method postconditions.

### 14.2. Testing a Service with Fakes

~~~python
def test_checkout_insufficient_stock() -> None:
    order = Order("T02")
    order.add_line(OrderLine("P01", 2, 50_000))

    repo = InMemoryOrderRepository()
    repo.add(order)

    stock = InMemoryInventory({"P01": 1})
    service = CheckoutService(repo, stock)

    assert service.checkout("T02") is False
    assert order.status is OrderStatus.DRAFT
    assert stock.quantity_of("P01") == 1


test_checkout_insufficient_stock()
~~~

This test verifies the **in-process simulated contract**: insufficient stock does not deduct inventory or change order status. It does not prove the service works on a real DB when `save` fails, or when concurrent requests check out the same `order_id`.

### 14.3. Testing Collaboration: Check Results First, Call Details Second

One can build a fake notifier that collects messages:

~~~python
class RecordingNotifier:
    def __init__(self):
        self.sent: list[tuple[str, str]] = []

    def send(self, recipient: str, message: str) -> None:
        self.sent.append((recipient, message))


notifier = RecordingNotifier()
announce_confirmation(notifier, "customer@example.test", "T01")

assert notifier.sent == [
    ("customer@example.test", "Order T01 confirmed")
]
~~~

Checking only "`send` was called once" is often insufficient: inspect recipient, content, timing relative to business state, and ensure no message is sent when a transaction fails. Conversely, mocks asserting every internal call can break on valid refactorings even when **observable behavior** is unchanged.

### 14.4. Contract Testing Polymorphism

If multiple classes implement `ShippingPolicy`, run the same test suite against each policy, e.g.:

- Fee is always a non-negative integer within valid domain.
- Negative weight input is rejected per contract.
- No unintended mutation of input state.
- Fee formulas match business examples for each policy.

If one policy returns `-100` instead of a non-negative fee, having the right `fee_vnd` method name does not ensure substitutability.

### 14.5. A Fake Is Not a Real DB

`InMemoryOrderRepository` stores object references; a DB stores rows/bytes and enforces transactions. Fakes cannot replace verifying:

- Primary/foreign key constraints.
- Isolation across threads/processes.
- Retries and rollbacks on error.
- Reloading an order after external changes.
- Type mapping and numeric precision.
- Outbox/events after transactions.

Use **unit tests for fast reasoning**; use **integration tests to verify system boundaries**. The two layers complement rather than replace each other.

## 15. Cost and Performance Limits of Object Models

Object design can improve clarity, yet also affects allocation counts, memory, locality, and data access paths. OOP does not automatically guarantee efficient algorithms.

### 15.1. Cost Analysis of Order Total Calculation

For an order with \(n\) lines, `Order.total_vnd()`:

~~~python
def total_vnd(self) -> int:
    return sum(line.subtotal_vnd() for line in self._lines)
~~~

iterates over \(n\) lines and computes one subtotal per line. Assuming machine-word integers and constant-time list access, runtime is:

\[
T(n)=\Theta(n).
\]

Calling a method per line **does not turn the algorithm into \(\Theta(n^2)\)**. If each line performed a network call or DB query, the cost would be different; do not confuse a simple method call with a remote access.

### 15.2. Avoiding N+1 Queries

If there are 100 orders and each `Order.total_vnd()` **queries the database for its lines**, looping over 100 orders can trigger over 100 queries:

~~~text
1 query to fetch order list
100 queries to fetch lines per order
-------------------------------
101 queries, excluding other operations
~~~

This is an instance of the **N+1 query problem**. A design can load required data in batches, use joins, or apply eager loading where appropriate. Encapsulation should not hide expensive, uncontrolled I/O.

### 15.3. Object Graphs and Memory Overhead

One million Python objects with multiple fields, internal dictionaries, and pointers have different overhead from a contiguous numeric array. In scientific computing or columnar analytics, an **array of structures** layout may have worse locality than a **structure of arrays** or specialized numeric arrays in certain environments.

A logical object model can still exist at API boundaries while high-performance internals use vectorization and columnar layouts. **Programming style and physical memory layout do not have to be identical.**

### 15.4. Do Not Create Classes for Every Value

Creating an `Adder` class just to compute `a+b` or a multi-layer interface hierarchy for a simple loop adds complexity, lengthens call chains, and hurts readability without protecting any invariants. A pure function or simple record may be better.

When a problem centers on data transformations, a clear functional pipeline can reduce intermediate objects. When a problem has long-lived entities with lifecycles, state, and behavior evolving over time, OOP can be helpful.

### 15.5. When Measuring Performance, Measure the Right Layer

- **Algorithm analysis**: loop counts, item counts, operation complexity.
- **Memory profiling**: allocations, reference retention, object graph overhead.
- **I/O profiling**: query counts, network round-trips, payload sizes.
- **Concurrency profiling**: lock contention, wait times, throughput.
- **Benchmarking**: actual runtime on representative data and environments.

Do not conclude "interfaces are slow," "OOP is fast," or "composition saves memory" solely from class counts; look at the **actual work performed and runtime characteristics**.

## 16. Principles for Choosing Responsibilities and Controlling Dependencies

Many OOP principle sets exist, such as **GRASP**, **SOLID**, or design patterns. Use them as **evaluation questions**, not rigid rules forcing every application into the same structure.

### 16.1. Single Responsibility Principle (SRP)

Pragmatic phrasing: a module/class should have **one central responsibility and related reasons to change**. For example, `OrderLine` should not simultaneously generate PDFs, send emails, and select shipping methods.

**Do not misinterpret SRP as "a class must have only one method."** An `Order` with `add_line`, `submit`, and `cancel` can still be cohesive if those methods jointly serve the order's invariants and lifecycle.

### 16.2. Open/Closed Principle (OCP)

A design can extend behavior by adding a new implementation rather than editing a stable client directly. For instance, `DeliveryQuote` accepts `ShippingPolicy`, allowing new regional fee policies without rewriting the overall quote logic.

However, **no system is closed to all changes**. If the pricing contract fundamentally changes, modifying the interface is reasonable. Do not create interfaces for every class just because a second implementation might exist someday.

### 16.3. Liskov Substitution Principle (LSP)

As covered in Section 8, a subclass/implementation must satisfy the **contract** to be substitutable in client code. Matching method names or signatures is not enough if postconditions or errors diverge incompatibly.

### 16.4. Interface Segregation Principle (ISP)

Clients should depend on **focused interfaces** covering only what they need. For example, `StockReader` for read-only availability checks suits an availability screen; a reservation service needs a clearer contract like `InventoryPort.reserve_all`.

Avoid forcing all classes onto one huge interface with many unrelated methods where some implementations must raise `NotImplementedError`.

### 16.5. Dependency Inversion Principle (DIP)

High-level logic can depend on an **abstract contract** rather than directly depending on a specific database, HTTP client, or vendor.

~~~text
Before:
CheckoutService ──────────> SqlInventoryDatabase

After:
CheckoutService ──────────> InventoryPort <──────── SqlInventoryAdapter
                                      ^
                                      |
                               FakeInventory (test)
~~~

Arrows in the diagram represent interface dependencies, **not an automatic transaction** across adapters. DIP helps choose where contracts live and limits technology-change ripple.

### 16.6. Information Expert and Low Coupling (GRASP)

- **Information Expert:** assign responsibility where the needed data lives, provided it does not cross proper boundaries.
- **Low Coupling:** reduce unnecessary knowledge between components; internal model changes in one object should not force many others to change.
- **Controller:** an object can receive a use case and coordinate it, without becoming a dumping ground for all business rules.

A useful check: **"If we switch order persistence from a dictionary to a DB, how many places change? If we change submit rules, how many places change?"** The answer evaluates whether responsibilities align with change boundaries.

### 16.7. Which Patterns Fit, and When They Don't

| Pattern/idea | Problem addressed | Caution |
|---|---|---|
| **Strategy** | Swap pricing/discount rules behind an interface | Don't create dozens of classes for a trivial formula |
| **Repository** | Separate domain load/save from DB details | Don't hide N+1 queries or transactions |
| **Factory** | Multi-step object creation enforcing invariants | Don't add a factory when a constructor is clear |
| **Adapter** | Translate interfaces between systems/SDKs | Must translate errors and semantics, not just method names |
| **Observer/Event** | One change triggers multiple interested parties | Ordering, retries, duplicates, and consistency need rules |
| **State** | State with many complex transition rules | Enum + methods suffice for small state machines |
| **Unit of Work** | Group repository operations in one transaction | Transaction scope must match the source of truth |
| **Dependency Injection** | Separate choosing implementations from logic | Does not make dependencies thread-safe or business-correct |

The presence of patterns is not a measure of quality. A simple, clearly tested design is usually better than a multi-layer system built merely to "follow patterns."

## 17. Comparing OOP with Other Programming Styles

A problem can be solved in several styles. These styles are **not mutually exclusive**: an OOP system can still use pure functions, immutable data, and array-based algorithms.

### 17.1. Procedural Style

The procedural approach typically describes a **sequence of data-manipulation steps**:

~~~python
def total_procedural(lines: list[dict]) -> int:
    result = 0
    for line in lines:
        result += line["quantity"] * line["unit_price_vnd"]
    return result
~~~

Suited to short, clear tasks. However, if rules spanning multiple attributes are duplicated across dozens of functions, maintaining consistency can be hard.

### 17.2. Object-Oriented Style

~~~python
def total_object_oriented(lines: list[OrderLine]) -> int:
    return sum(line.subtotal_vnd() for line in lines)
~~~

The subtotal rule lives on `OrderLine`. Clients need not know field names or multiplication details, provided `OrderLine` fulfills its contract. However, objects carry creation/management overhead and may not fit when processing millions of flat records.

### 17.3. Functional Style

Another option separates **immutable data and pure functions**:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class LineData:
    quantity: int
    unit_price_vnd: int


def subtotal(line: LineData) -> int:
    return line.quantity * line.unit_price_vnd


def total_functional(lines: tuple[LineData, ...]) -> int:
    return sum(subtotal(line) for line in lines)
~~~

This code does not require `subtotal` to be a class method. It keeps clear benefits: functions do not mutate inputs; outputs are easy to test from inputs. Like every design, `LineData`'s valid domain still needs checking at appropriate boundaries; `frozen=True` does not validate positive quantities on its own.

### 17.4. Data-Oriented Style

For analytics over one million lines of quantities and prices, one can store two columns:

~~~python
quantities = [1, 3, 2]
unit_prices = [10000, 20000, 15000]

total = sum(q * p for q, p in zip(quantities, unit_prices))
assert total == 100000
~~~

Columnar layout helps certain libraries/CPUs optimize batch processing, while requiring the invariant that both arrays have equal length and matching indices represent the same row. In plain Python lists, SIMD advantages do **not** appear automatically; real performance depends on libraries, types, and physical layout.

### 17.5. Conditional Comparison Table

| Primary need | Often favorable style | Reason |
|---|---|---|
| Short algorithm with little state | Procedural or functional | Minimal abstraction, easy step tracing |
| Pure, reusable calculations | Functional / immutable values | Output depends on input, easy to test |
| Modeling entities with lifecycles and invariants | OOP | State and behavior stay together |
| Multiple implementations of one contract | OOP with interfaces/composition | Enables substitution and dependency injection |
| Processing large columnar datasets | Data-oriented / vectorized | Exploits locality and bulk operations |
| Synchronizing systems across network/DB | Service architecture & transactions | Requires idempotency, transactions, consistency |

**There is no universally best style.** A real system can use domain objects for orders, pure functions for discount math, repositories for the DB, and numeric arrays for reporting.

## 18. Common Mistakes in Object Design and Collaboration

| Mistake | Consequence | Fix |
|---|---|---|
| Treating every noun as a class | Explosion of classes with no responsibility | Create classes for meaning, invariants, or contracts |
| Classes with arbitrary getters/setters | Callers can still break invariants | Expose meaningful business operations |
| "God object" knowing and doing everything | Editing one concern ripples widely | Divide responsibilities by data and boundaries |
| Service directly mutates internal fields of objects | Encapsulation loses value | Ask the responsible object to perform behavior |
| Inheriting just to reuse a few lines | Subclasses bound to an unsuitable parent | Consider composition and shared functions |
| Overly deep inheritance hierarchies | Hard to trace method overrides | Keep `is-a` relationships with clear contracts |
| Assuming matching method names mean substitutability | An implementation breaks postconditions | Write contract and LSP tests |
| Creating an interface for every class | Extra complexity with no real variants | Abstract at boundaries that actually vary |
| Global registry / service locator | Hidden dependencies, hard-to-isolate tests | Constructor injection or explicit parameters |
| Service queries DB per item in a loop | N+1 queries and high latency | Batch queries, eager loading, I/O measurement |
| Assuming fake repositories behave like real DBs | Misses isolation/serialization bugs | Integration tests and persistence contracts |
| Returning internal mutable lists to callers | Callers mutate state bypassing validation | Snapshots, immutable data, or update APIs |
| Assuming `frozen=True` makes nested objects immutable | Inner lists/dicts remain mutable | Enforce deep immutability and ownership |
| Wiring classes and assuming transactions exist | Partial writes on failure | Place transactions at the source of truth |
| Network calls inside an uncontrolled critical section | Contention and deadlock/timeout risks | Scope locks carefully and order tasks properly |
| Unit-testing only with fakes | Misses DB, network, concurrency bugs | Add integration/concurrency tests |
| Not aggregating duplicate `product_id` quantities | Overselling stock | Aggregate by key before checking stock |
| Setting `order.status="CONFIRMED"` everywhere | Uncontrolled state transitions | Behavioral methods validating conditions |
| Unclear money/weight units | Wrong results despite matching numeric types | Define units and constraints explicitly |
| Assuming "OOP is always faster" | Ignores allocations, cache, I/O | Analyze algorithms and measure |
| Assuming OOP is bad in data processing | Misses domain-contract benefits | Mix styles per task |
| Using patterns just to show structure | Excessive classes/boilerplate | Add abstraction only to solve real problems |

## 19. Guided Practice Exercises

These exercises focus on **reasoning in OOP design**: identifying identity, responsibilities, invariants, and collaboration, not just reading syntax. Try solving each before checking the hints.

### Exercise 1 — Class and Instance

~~~python
class Lamp:
    def __init__(self):
        self.on = False

    def switch_on(self):
        self.on = True


a = Lamp()
b = Lamp()
a.switch_on()
print(a.on, b.on, a is b)
~~~

**Task:** Predict the output and explain why.

**Guided solution:** Prints `True False False`. `a` and `b` are two distinct instances, each with its own `on` state. Calling a method on `a` does not modify `b`. Class variables or intentionally shared objects could behave differently, but no sharing exists here.

### Exercise 2 — Identity and Equality

~~~python
x = {"id": "O10", "status": "DRAFT"}
y = {"id": "O10", "status": "DRAFT"}
z = x
print(x == y, x is y, x is z)
~~~

**Guided solution:** `True False True`. Dictionaries `x` and `y` have equal contents but are distinct objects; `z` is an alias for `x`. Sharing order code `O10` can represent the same **business** entity, yet that logical identity differs from memory `is`.

### Exercise 3 — Entity and Value Object

A system has `Customer(customer_id, name)` and `Money(amount, currency)`.

**Task:** Which concept leans toward an entity, and which toward a value object?

**Guided solution:** `Customer` is typically an entity because the ID preserves identity across name changes; `Money` is typically a value object because its value is determined by amount and currency. Still, equality rules must be specified: whether two copies with the same `customer_id` count as the same entity; amounts with different currencies are not directly equal.

### Exercise 4 — Setter Design Smell

~~~python
class Order:
    def __init__(self):
        self.status = "DRAFT"

    def set_status(self, value):
        self.status = value
~~~

**Task:** Does the class genuinely protect state-transition invariants? Propose a design.

**Guided solution:** No. `set_status("CONFIRMED")` bypasses submit preconditions, line checks, and stock reservation. Use an enum and `submit()`, `confirm()`, `cancel()` methods with preconditions. If confirmation also depends on inventory/DB, design collaboration and transactions rather than just putting an `if` inside a setter.

### Exercise 5 — Assigning Subtotal Responsibility

An order line has `quantity` and `unit_price_vnd`.

**Task:** Where should the subtotal be calculated? Is a `MathService` class required?

**Guided solution:** The order line knows the required data, so `OrderLine.subtotal_vnd()` is a clear choice per **Information Expert**. A separate `MathService` is not needed for simple multiplication. A pure function taking a line record is also valid if the system intentionally uses a data + functions style.

### Exercise 6 — Misplaced Responsibilities

An `OrderLine` class contains: `subtotal_vnd()`, `send_email()`, `execute_sql()`, `render_pdf()`.

**Task:** What is wrong? Propose how to split it.

**Guided solution:** `OrderLine` mixes domain math with infrastructure and presentation. Keep validation/subtotal calculation on the line; email belongs in a notifier, SQL in a repository/adapter, and PDF rendering in a formatter/reporting service. You do not need one class per operation, but reasons to change should be separated sensibly.

### Exercise 7 — Checking State Transitions

Take a newly created `Order("O10")` with no lines. Call `submit()`; then add a valid line, call `submit()` again, and call `confirm()`.

**Task:** What states and outcomes do the first and subsequent calls produce under the `Order` class shown?

**Guided solution:** The first `submit()` raises `ValueError` because the order is empty and leaves it DRAFT. After adding a valid `OrderLine`, `submit()` transitions to SUBMITTED and `confirm()` transitions to CONFIRMED. A subsequent `add_line()` call is rejected; lines cannot be modified after submit per contract.

### Exercise 8 — Sharing References to an Internal List

~~~python
class Bag:
    def __init__(self):
        self.items = []

    def get_items(self):
        return self.items


bag = Bag()
values = bag.get_items()
values.append("X")
print(bag.items)
~~~

**Guided solution:** Prints `["X"]`. The caller receives the exact same list and mutates it directly. To protect invariants, return an appropriate snapshot or allow updates only through validated methods. If nested elements are mutable, a shallow list copy alone does not protect everything.

### Exercise 9 — Composition or Inheritance?

A quote class needs a fee policy: flat shipping, weight-based, or regional.

**Task:** Should `DeliveryQuote` inherit from every policy class, or hold a `ShippingPolicy`?

**Guided solution:** Composition usually makes more sense: `DeliveryQuote` **has a** policy and calls `policy.fee_vnd()` through an interface. A quote is not a kind of fee policy. Policies can be polymorphic implementations of a shared contract. Validate inputs and postconditions across policies.

### Exercise 10 — LSP and Strengthened Preconditions

A `Notifier.send(recipient, message)` interface accepts any valid recipient per contract. A subclass accepts only recipients ending with a private domain and always throws on valid recipients from other domains.

**Task:** Is the subclass substitutable?

**Guided solution:** Not under the original contract allowing multiple valid domains. The subtype **strengthened preconditions**, breaking previously valid clients. Either define an interface with narrower conditions or design a provider-selection/capability-check mechanism so clients know the limits.

### Exercise 11 — Why Must Quantities Be Aggregated?

Stock for `P01` has 3 units. An order has two lines `OrderLine("P01", 2, ...)` and `OrderLine("P01", 2, ...)`.

**Task:** What goes wrong if each line is checked independently as `quantity<=3`? Why does `reserve_all` use `Counter`?

**Guided solution:** Both lines individually look "sufficient" yet total demand is 4, exceeding 3. Quantities must be summed per product code before checking total stock. `Counter` computes `needed["P01"]=4`. When stock is insufficient, `reserve_all`'s contract must leave stock untouched.

### Exercise 12 — Checkout Across Multiple Systems

A service deducts inventory successfully and then fails to save the order due to a DB timeout.

**Task:** Is `Order`'s correct state-transition logic enough to keep the system correct? Propose two directions.

**Guided solution:** No. A transaction spanning both stock deduction and order save is needed if in the same DB; if across separate services, use reservations with ID/TTL, idempotent retries, compensating actions, or an appropriate state workflow. Synchronization boundaries live at shared data sources, not only in one object's methods.

### Exercise 13 — Fake Repository vs. Real DB

In the example, `InMemoryOrderRepository.get` returns the stored object directly. A caller invokes `order.confirm()` without calling `save()`.

**Task:** Will the next `get` see the change? Does this accurately simulate a DB?

**Guided solution:** Yes, it sees the change immediately because the repository holds the same in-memory object, even without `save`. A real DB typically requires a write/commit operation, and reloading may construct a new object. Thus fakes simulate only part of the contract and do not prove transactions, isolation, or serialization.

### Exercise 14 — Wide Interfaces

A `CompanyService` interface has 45 methods for inventory, billing, email, reporting, and permissions; many implementing classes need only 2 methods.

**Task:** What might this indicate? Propose an improvement.

**Guided solution:** Potential violation of **Interface Segregation** and tight coupling. Split focused interfaces such as `StockReader`, `InventoryReserver`, `Notifier`, and `OrderRepository` tailored to actual client needs, without creating countless useless abstractions. Review tasks and change boundaries before splitting.

### Exercise 15 — Analyzing Operation Counts

An order has \(n\) lines. `Order.total_vnd()` calls `subtotal_vnd()` on each line, each multiplying two machine integers.

**Task:** What is the time complexity? Is it \(\Theta(n^2)\) because two methods are involved?

**Guided solution:** \(\Theta(n)\) under a constant-cost per-line operation model. The `sum` loop visits \(n\) lines, and each subtotal call takes constant time. Method call nesting by itself does not create a quadratic loop. If each child method queried a DB, round-trips and I/O costs would need to be counted.

### Exercise 16 — Detecting N+1 Queries

An application loads 200 orders in one query, then calls a method on each `Order` that runs its own query to fetch order lines.

**Task:** How many queries occur? How can this be improved?

**Guided solution:** At least **201 queries** for the stated steps. Use batch loading, joins, or eager loading appropriately and monitor data size/row counts. Avoid "clean encapsulation" that hides heavy I/O inside methods.

### Exercise 17 — Does DI Automatically Guarantee Concurrency Safety?

A `CheckoutService` receives `InventoryPort` via its constructor. Two requests on two workers simultaneously call `reserve_all` against one DB.

**Task:** Does using DI alone prevent overselling stock?

**Guided solution:** No. DI clarifies dependencies and eases swapping implementations; it does not enforce atomicity on DB state. Conditional updates/transactions or appropriately scoped ownership mechanisms must be used. Tests using only in-memory fakes cannot prove system-wide concurrency safety.

### Exercise 18 — OOP or Data-Oriented?

An application must multiply two million quantity–price pairs per second, with no long-lived per-line state. An initial design stores millions of dictionary objects.

**Task:** Should every pair be required to be a class instance?

**Guided solution:** No. Columnar numeric arrays/vectors and batch operations may fit better depending on libraries and hardware. A `PricingService` class can still be kept at the API boundary while processing data internally via arrays/vectors. Focus on correctness, memory cost, locality, and throughput.

### Exercise 19 — Designing a Notification Model

A requirement states that after confirming an order, email and push notifications must be sent. The team proposes having `Order.confirm()` directly instantiate an SMTP client and call a push API.

**Task:** What considerations arise regarding responsibilities, errors, and transactions?

**Guided solution:** `Order` can decide domain state; sending email/push over the network should go to an adapter/notifier or suitable event mechanism. Sending before DB commit risks notifying users of an unconfirmed order. Outbox/post-commit events, retries, and idempotency may be needed. It is not simply "add an interface and you're done."

### Exercise 20 — Designing from a Specification

Prompt: a library has `Book`, `Member`, and `Loan`. A member may have at most 3 open loans; each book copy may be lent in at most one active loan.

**Task:** Propose entities/value objects, responsibilities, and one cross-object invariant.

**Guided solution:** Choose `Member` (ID and borrowing-limit rule), `BookCopy` (specific copy ID), `Loan` (ID, loan timestamp, status), and `LibraryService/LoanService` orchestrating loan creation. A `LoanRepository` and `BookCopyRepository` manage persistence. Invariants to enforce:

\[
open\_loans(member)\le3,
\quad
active\_loan\_count(book\_copy)\le1.
\]

If multiple staff lend books concurrently, checking both conditions and recording the loan require appropriate transactions/constraints at the shared store. A check on local objects alone is insufficient. If book ID refers to a **title** rather than a **physical copy**, separate the two concepts because one title can have many borrowable copies.

## 20. Implementation Workflow and Pre-Handoff Design Checklist

To apply OOP to a new feature, follow this sequence instead of starting by listing classes.

### 20.1. Concise Design Workflow

1. **Write the use case as behavior**: what does the user request, and what outcomes and errors can occur?
2. **Identify data and constraints**: which values, identifier keys, units; invariants at field, object, and system levels?
3. **Sketch objects with real responsibilities**: entities, value objects, coordinating services, adapters; don't turn every noun into a class.
4. **Place rules appropriately**: local calculations on the data-holding object, state transitions on the state owner, I/O in adapters, orchestration in use-case services.
5. **Design interfaces from the caller's perspective**: which methods express business operations, their pre/postconditions, and whether they mutate state or retain references?
6. **Draw a simple collaboration diagram**: who calls whom, where data flows, and which steps need transactions, events, or retries?
7. **Choose composition and polymorphism purposefully**: introduce interfaces where real variation boundaries exist, not layers just to display patterns.
8. **Wire dependencies at the composition root**: external resources like DBs, clocks, payments, and notifiers need clear lifecycles and ownership.
9. **Write unit tests for objects and use cases**: verify valid states, errors, invariants, collaboration, and edge cases.
10. **Verify system boundaries with integration tests**: databases, networks, transactions, concurrency, real data, and failure paths.
11. **Evaluate complexity and operations**: count query counts, object graph sizes, copy costs, contention, and round-trips.
12. **Trim non-value abstractions**: if a class only forwards calls without protecting a contract or aiding change, reconsider keeping it.

### 20.2. Checklist on Objects and State

- [ ] Is it clear **which objects are entities and which are value objects**?
- [ ] Is business identity separated from in-memory object identity?
- [ ] Does state have documented **invariants and valid transitions**?
- [ ] Do key behaviors live on the **responsible object** rather than callers mutating fields?
- [ ] Are mutable objects prevented from leaking internal state directly?
- [ ] Have copying, shallow/deep immutability, and aliasing been considered?
- [ ] Are quantity, currency, unit, and value-domain rules validated?

### 20.3. Checklist on Collaboration and Architecture

- [ ] Does each object have a **cohesive purpose** and clear reasons to change?
- [ ] Do objects collaborate via **meaningful interfaces** rather than internal structure?
- [ ] Are **association, composition, and inheritance** chosen from actual semantics?
- [ ] If inheritance/polymorphism is used, are implementations **substitutable per contract**?
- [ ] Are interfaces focused on client needs rather than becoming "mega-interfaces"?
- [ ] Are dependencies like DBs, HTTP clients, clocks, and notifiers supplied explicitly?
- [ ] Does application startup manage dependency lifecycles and sharing scopes properly?
- [ ] Is each coordinating service scoped to one use case rather than becoming a "God object"?
- [ ] Do I/O boundaries handle errors, timeouts, and retries under clear policies?

### 20.4. Checklist on Correctness, Performance, and Testing

- [ ] Are there **tests for value objects**, domain rules, and state transitions?
- [ ] Are there tests for **collaboration branches**, including dependency failures?
- [ ] Are fake repository limitations documented rather than mistaken for real DB behavior?
- [ ] Do multi-record/multi-service updates use **transactions, idempotency, or compensation** as needed?
- [ ] Are cross-object invariants enforced **at the shared source of truth**, not only in Python objects?
- [ ] Have concurrent requests, locks/transactions, and duplicate requests been considered?
- [ ] Are DB or network costs per method documented to avoid N+1?
- [ ] For large datasets, has **object-based vs. columnar** representation been evaluated?
- [ ] Has performance been measured on representative data and environments rather than guessed from class counts?
- [ ] Is the design simple enough for others to understand **who owns which responsibility**?

### 20.5. Five Key Takeaways

1. **An object is not merely data plus methods**: it is a boundary for identity, behavior, invariants, and modeled responsibility.
2. **Assigning responsibility to the right place** increases cohesion and reduces how much components must know about each other's internals.
3. **Good collaboration requires clear contracts**: calling a method does not automatically guarantee transactions, email delivery, or external error handling.
4. **Composition, polymorphism, and DI are tools**, not goals in themselves; use them when they make the model easier to modify, test, or keep accurate.
5. **OOP should work alongside other styles**: pure functions for computation, structured data for interchange, vectorization for bulk processing, and proper transactions for persistent state.

**Conclusion:** The core of object-oriented programming is knowing **which object is responsible for what, and how objects collaborate to carry out correct behavior**. A system with hundreds of classes lacking clear invariants, ownership, or contracts can be harder to maintain than one with a few structures and functions. Conversely, when entities, value objects, coordinating services, and adapters are divided along proper boundaries, we can verify each part, substitute implementations cleanly, and connect domain rules reliably with memory, operating systems, networks, and databases.
