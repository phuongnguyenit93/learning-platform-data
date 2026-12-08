# Encapsulation, Polymorphism, and Composition in Object-Oriented Design

A sales application needs to calculate order prices, persist data, and notify customers. Initially, all functionality might sit in one large class. When adding a new discount rule, switching databases, or changing email providers, developers must edit multiple conditional branches inside that class. A small change becomes risky because **every part of the system knows too many details about the other parts**.

**Object-Oriented Programming (OOP)** provides a way to organize programs around objects with **state** and **behavior**. Three key design tools are:

- **Encapsulation:** restricting how external code observes and modifies state, preserving the object's invariants.
- **Polymorphism:** allowing multiple objects to be used through a single interface, while concrete behavior is carried out by the appropriate object.
- **Composition:** building larger behavior by combining smaller objects/components, rather than forcing one class to inherit every capability.

These three ideas complement one another. Encapsulation creates **responsibility boundaries**; polymorphism enables **substituting implementations**; composition enables **assembling capabilities**. None of them guarantees correct or fast software on its own: effectiveness depends on designed contracts, implementation, tests, and system conditions.

Within computer science fundamentals, this lesson connects OOP with **abstraction, type systems, function contracts, data structures, complexity, databases, networks, and program correctness**. The goal is to know *when* to use these mechanisms and *why* they make systems easier to change.

## 1. Objects, Classes, State, and Behavior

An **object** is a program entity that can carry data and provide operations. A **class** in many languages is a blueprint describing initialization and shared behavior for objects.

Python example:

```python
class Counter:
    def __init__(self, start: int = 0) -> None:
        self.value = start

    def increment(self) -> None:
        self.value += 1

    def read(self) -> int:
        return self.value


a = Counter()
b = Counter(10)
a.increment()
print(a.read())  # 1
print(b.read())  # 10
```

The two objects `a` and `b` are two distinct **instances**, each with its own state. Method calls use `self` to reference the object being operated on.

### OOP Does Not Mean "Everything Must Be a Class"

A pure function summing numbers or checking a logical expression can be clearer than a class holding a single method. A system can combine **OOP**, pure functions, tabular data processing, and asynchronous programming. A programming style is a **way to organize a solution**, not a rule that every line of code must reside inside a class.

### Three Levels to Distinguish

| Level | Answers the question | Example |
| --- | --- | --- |
| Abstract model | What does the object mean, and which operations are valid? | An account can deposit and withdraw money |
| Public interface | How does external code invoke operations? | `deposit(amount)`, `withdraw(amount)`, `balance` |
| Implementation details | How is state stored and what algorithm runs? | Store `_balance_minor`, log entries, check limits |

Separating these levels is foundational to understanding **encapsulation**, **polymorphism**, and **composition**.

## 2. Encapsulation: Protecting Invariants Rather Than Just Hiding Variables

Suppose a bank account object has the rule **non-negative balance**. If other parts of the program can set the balance arbitrarily, the object can easily enter an invalid state:

```python
class WeakAccount:
    def __init__(self) -> None:
        self.balance = 0


account = WeakAccount()
account.balance = -10_000  # No class mechanism rejects this.
```

The problem is not merely exposing a data field. The problem is that external code can **break rules that other methods assume to be true**.

An **object invariant** is a condition that must hold at the points specified by the contract. A typical invariant:

\[
\operatorname{balance}(a)\ge 0.
\]

Encapsulation aims to maintain valid state across controlled operations so callers do not have to manually manage all internal relationships.

### Essence of Encapsulation

1. **Group related data and behavior** into one unit.
2. **Expose meaningful operations** for that unit.
3. **Restrict state-mutation paths**, so invariants are checked in one place.
4. **Hide or avoid committing to representation details**, allowing implementations to change.

A class does not necessarily need to hide every field or provide dozens of getters/setters. An immutable record holding coordinates or configuration parameters may sensibly expose public fields. The question is: **which parts must be protected to preserve the contract?**

## 3. Encapsulation via Precondition and Postcondition Contracts

We use integers in the smallest currency unit to avoid floating-point addition precision issues. This is an illustrative model of an account disallowing overdrafts, not a production financial system.

```python
class Account:
    def __init__(self, initial_minor: int = 0) -> None:
        self._require_nonnegative_int(initial_minor)
        self._balance_minor = initial_minor

    @staticmethod
    def _require_nonnegative_int(value: int) -> None:
        if type(value) is not int:
            raise TypeError("Amount must be an integer")
        if value < 0:
            raise ValueError("Amount cannot be negative")

    @property
    def balance_minor(self) -> int:
        return self._balance_minor

    def deposit(self, amount_minor: int) -> None:
        self._require_nonnegative_int(amount_minor)
        self._balance_minor += amount_minor

    def withdraw(self, amount_minor: int) -> None:
        self._require_nonnegative_int(amount_minor)
        if amount_minor > self._balance_minor:
            raise ValueError("Insufficient balance")
        self._balance_minor -= amount_minor
```

Usage:

```python
account = Account(2_000)
account.deposit(500)
account.withdraw(1_000)
print(account.balance_minor)  # 1500

# No public setter provided:
# account.balance_minor = -5  # Standard AttributeError.
```

### Contract of `withdraw`

**Precondition for a successful call:**

\[
\mathrm{amount}\in \mathbb Z,\quad
0\le\mathrm{amount}\le\mathrm{balance}_{\mathrm{old}}.
\]

**Postcondition on normal termination:**

\[
\mathrm{balance}_{\mathrm{new}}
=\mathrm{balance}_{\mathrm{old}}-\mathrm{amount},
\qquad \mathrm{balance}_{\mathrm{new}}\ge0.
\]

**Declared error paths:** wrong type raises `TypeError`; negative value or exceeding balance raises `ValueError`. In this implementation, those errors occur before modifying `_balance_minor`, so **state remains unchanged**.

From these rules, one can reason by induction: the new state is valid if the old state was valid and every updating method preserves the invariant. This is the link between OOP and **program correctness**.

### Why Is `_balance_minor` Not "Strictly Private"?

In Python, a leading underscore is an **internal-use convention**. Callers can still write `account._balance_minor = -5`, though doing so crosses the published boundary. Python also has `__name` mangling to avoid name collisions in inheritance; that mechanism is **not security or absolute access prevention**.

A system with security requirements must use **authorization, authentication, service-layer validation, and storage controls**, rather than relying on callers not knowing internal field names.

## 4. Caution: Returning Internal Objects Can Break Encapsulation

Hiding a field behind a private name is insufficient if a method returns a **reference to a mutable structure**.

```python
class UnsafeCart:
    def __init__(self) -> None:
        self._items: list[str] = []

    def add(self, item: str) -> None:
        self._items.append(item)

    def items(self) -> list[str]:
        return self._items  # Returns the internal list itself.


cart = UnsafeCart()
cart.add("Book")
external = cart.items()
external.clear()  # Clears state bypassing controlled operations.
```

If an invariant requires "only valid item codes" or "every addition must be logged," mutating the list directly bypasses those checks.

### A Less Leaky Interface

```python
class Cart:
    def __init__(self) -> None:
        self._items: list[str] = []

    def add(self, item: str) -> None:
        if not item:
            raise ValueError("Item code cannot be empty")
        self._items.append(item)

    def items(self) -> tuple[str, ...]:
        return tuple(self._items)


cart = Cart()
cart.add("Book")
snapshot = cart.items()
# snapshot.clear()  # tuple has no clear method.
```

Returning a tuple prevents callers from modifying the **internal list structure** through the return value. Because the elements here are immutable `str`, the snapshot is relatively straightforward. If elements were mutable objects, a tuple **only prevents modifying the outer container**, without making inner objects immutable.

### Trade-offs

Creating a snapshot via `tuple(self._items)` takes `O(n)` time and auxiliary memory proportional to the copied element references. Returning an iterator or read-only view avoids copying, but requires clear rules if state changes during iteration.

**Good encapsulation** preserves invariants and data ownership while weighing copy costs and actual read requirements.

## 5. Public/Private and Limits of Access Modifiers

Languages offer different encapsulation mechanisms.

| Language | Common mechanism | What to understand |
| --- | --- | --- |
| Python | `_name` by convention, `property`, modules/Protocols | Internal names are not security barriers |
| Java | `private`, `protected`, package-private, `public` | Compiler enforces access under Java rules |
| C++ | `private`, `protected`, `public`, `friend` | Access control and layout/ABI are related but distinct |
| TypeScript/JavaScript | TypeScript `private`, JavaScript `#private` fields | TypeScript `private` is mainly static checking; `#private` is JavaScript runtime privacy |

Java example:

```java
public final class Temperature {
    private final double celsius;

    public Temperature(double celsius) {
        if (!Double.isFinite(celsius)) {
            throw new IllegalArgumentException("Temperature must be finite");
        }
        this.celsius = celsius;
    }

    public double inCelsius() {
        return celsius;
    }
}
```

The `private final` field restricts modification from ordinary Java code; the constructor rejects non-finite values. **However**, making a type unmodifiable through public methods **does not prove** business formulas or the operating system as a whole are always correct.

### Do Not Turn Encapsulation into "Getters/Setters for Every Field"

Creating `setBalance(value)` allowing any balance can defeat the meaning of `deposit` and `withdraw`. Renaming an assignment operation **is not enough to protect invariants**.

Meaningful design:

- For **simple immutable values**, exposing values or accessors can be appropriate.
- For **state with transition rules**, prefer operations expressing business actions.
- For **structures with multiple invariants**, expose only enough operations to preserve them.

A good object does not just "keep data hidden"; it makes **valid usage easy and invalid usage harder**.

## 6. Inheritance and Composition Are Not the Same Relationship

**Inheritance** defines a type/class based on another class, allowing reuse or overriding of part of its behavior. In design, inheritance is commonly associated with **"is-a"**, yet it represents valid substitution only when behavioral contracts align.

**Composition** builds an object by **containing, referencing, or using** other component objects. The relationship is commonly stated as **"has-a / uses-a"**.

Example:

```text
A car HAS an engine.
An order HAS order lines.
A notifier USES a shipping transport.

A car IS NOT an engine.
An order IS NOT an order line.
```

Modeling `Car extends Engine` just to reuse `start()` lets callers treat a car as an engine, a semantically wrong relationship. Having `Car` contain an `Engine` component and invoke needed behavior is more appropriate.

### A Meaningful Inheritance Example

```python
from abc import ABC, abstractmethod


class Shape(ABC):
    @abstractmethod
    def area(self) -> float:
        pass


class Circle(Shape):
    def __init__(self, radius: float) -> None:
        if radius < 0:
            raise ValueError("Radius cannot be negative")
        self._radius = radius

    def area(self) -> float:
        import math
        return math.pi * self._radius**2
```

This is an **abstract class** expressing the `area` interface. A `Circle` can be used as a `Shape` in contexts needing only area, provided the full `Shape` contract is respected.

This example **does not yet** check `radius` for NaN or infinity; if the interface promises finite areas, domain checks and numeric limits must be added. Do not equate having an `area` method with satisfying all geometric invariants.

### Quick Comparison

| Perspective | Inheritance | Composition |
| --- | --- | --- |
| Typical relationship | A concrete kind is a specialization of a general abstraction | An object owns/uses other components |
| Reuse mechanism | Inherit or override behavior from base class | Invoke behavior on component objects |
| Extension point | Create subclass or provide another implementation | Configure/swap component implementing an interface |
| Risks | Coupling to parent details, rigid hierarchies, broken override contracts | Many small classes, delegation boilerplate, lifecycle management |
| When appropriate | Stable "is-a" contract where inheritance mechanics genuinely help | Multiple capabilities can be combined/swapped independently |

**Pragmatic rule:** consider composition before using inheritance **solely for code reuse**; yet do not turn composition into an absolute law, since some type hierarchies and frameworks benefit from clear inheritance.

## 7. Composition: Assembling Behavior from Small Components

Suppose an application sends notifications. It may send to the screen, email, or another service. Instead of one notification class checking every channel type via `if/elif`, we separate:

1. Component for **formatting content**.
2. Component for **transporting content**.
3. Component for **orchestrating delivery**.

Python example:

```python
from typing import Protocol


class Formatter(Protocol):
    def format(self, user: str, message: str) -> str: ...


class Transport(Protocol):
    def send(self, destination: str, body: str) -> None: ...


class PlainFormatter:
    def format(self, user: str, message: str) -> str:
        return f"Hello {user}: {message}"


class ConsoleTransport:
    def send(self, destination: str, body: str) -> None:
        print(f"[{destination}] {body}")


class NotificationService:
    def __init__(
        self, formatter: Formatter, transport: Transport
    ) -> None:
        self._formatter = formatter
        self._transport = transport

    def notify(self, user: str, destination: str, message: str) -> None:
        body = self._formatter.format(user, message)
        self._transport.send(destination, body)


service = NotificationService(PlainFormatter(), ConsoleTransport())
service.notify("Lan", "terminal", "Order created")
# [terminal] Hello Lan: Order created
```

Here, `NotificationService` **holds two components** behind small interfaces. It neither inherits `ConsoleTransport` nor needs to know whether transport uses `print` or a network API.

### Direct Benefits

- **Independent substitution:** change formatting without changing transport; change transport without changing formatting.
- **Isolated testing:** formatter can be tested as a string function; transport can be replaced by an in-memory fake collecting messages.
- **Fewer conditional branches:** concrete behavior is decided by configured components.
- **Configuration at startup:** the application decides which formatter/transport pair to wire.

### What Costs Does Composition Add?

Components must be constructed and managed, calls forwarded, and responsibility assigned for closing connections or releasing resources. Splitting a trivial addition into ten roleless classes can make the design **harder to understand**.

Composition works best when each component has an **independent responsibility, a describable contract, and an independent reason to change**.

## 8. Delegation: Forwarding Behavior to Components

In composition, an outer object often **delegates** part of its work to a component object.

Example:

```python
class Engine:
    def __init__(self) -> None:
        self.running = False

    def start(self) -> None:
        self.running = True

    def stop(self) -> None:
        self.running = False


class Car:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def start(self) -> None:
        self._engine.start()

    def stop(self) -> None:
        self._engine.stop()


engine = Engine()
car = Car(engine)
car.start()
print(engine.running)  # True
```

`Car.start()` **delegates** to `Engine.start()`. `Car` preserves a clean public boundary for the driver, while specific startup mechanics belong to `Engine`.

### Delegation Does Not Mean Forwarding Every Method

You do not need to expose every `Engine` method through `Car`. Car users need `start`, `stop`, and `drive`, not direct manipulation of internal engine controls.

Every delegated method exposed publicly is an **interface commitment** to maintain. Good design exposes only operations matching the **outer object's responsibility**.

### Lifecycle Relationships

In OOP, "composition" is sometimes used in a **broad sense** meaning assembling objects; in UML, **composition** in a narrow sense usually denotes a *whole–part* relationship with stronger **ownership and lifecycle** than aggregation.

In the `Car` example above, an `Engine` is passed in from outside; `engine` still exists and can be used independently. That is certainly **behavioral composition in the broad sense**, yet one must not infer from that code alone that `Car` holds exclusive ownership of `Engine`.

In systems with strict ownership rules, clarify: who creates, who destroys, who may replace, and whether one component may be shared among multiple objects.

## 9. Polymorphism: One Interface, Multiple Implementations

**Polymorphism** allows the same expression or call to work with multiple types/implementations and select behavior according to defined rules.

In the `Transport` example, `NotificationService` only knows:

```text
transport.send(destination, body)
```

It does not need to know whether `transport` is `ConsoleTransport`, `EmailTransport`, or a test implementation.

Another transport:

```python
class MemoryTransport:
    def __init__(self) -> None:
        self.messages: list[tuple[str, str]] = []

    def send(self, destination: str, body: str) -> None:
        self.messages.append((destination, body))


memory = MemoryTransport()
service = NotificationService(PlainFormatter(), memory)
service.notify("Minh", "inbox", "Order confirmed")

assert memory.messages == [
    ("inbox", "Hello Minh: Order confirmed")
]
```

This is a form of **interface polymorphism**: the same `send` call site invokes different concrete behaviors on different objects.

### Declared Type and Runtime Behavior

`NotificationService` is annotated to accept a `Transport` via Python `Protocol`. A static type checker can verify the object has a `send` method with a compatible signature, while at runtime Python invokes the method on the **concrete object currently held**.

`Protocol` does not by itself prove that a transport actually delivers messages to the right person or avoids duplicates. That is a **behavioral contract** requiring separate definition and testing.

## 10. Three Commonly Mentioned Forms of Polymorphism

"Polymorphism" has a broader meaning than just method inheritance. Programming language theory commonly distinguishes:

| Form | Idea | Example |
| --- | --- | --- |
| **Subtype polymorphism** | A value of a compatible type can be used where a base type/interface is expected | `Transport` and multiple implementations |
| **Parametric polymorphism** | A function or container uses generic type parameters | `Stack[T]`, `first(list[T]) -> T` |
| **Ad-hoc polymorphism** | The same operation name has multiple definitions depending on type/context | Overloading, `+` operator on numbers and strings per language rules |

### Parametric Polymorphism

```python
from typing import TypeVar

T = TypeVar("T")


def last(items: list[T]) -> T:
    if not items:
        raise ValueError("Empty list")
    return items[-1]
```

`last` needs no separate version for strings, integers, or domain objects. Type variable `T` preserves the relationship between input element type and return type in type hints.

### Ad-hoc Polymorphism

```python
print(2 + 3)          # 5
print("a" + "b")      # "ab"
```

The same `+` syntax is resolved by operand types and Python's operator rules. Not every pair of objects can be added: `"a" + 2` raises `TypeError`.

### Subtype Polymorphism

```java
interface Greeter {
    String greet(String name);
}

class FormalGreeter implements Greeter {
    public String greet(String name) {
        return "Dear " + name;
    }
}

class FriendlyGreeter implements Greeter {
    public String greet(String name) {
        return "Hi " + name;
    }
}

class Application {
    static String welcome(Greeter greeter, String name) {
        return greeter.greet(name);
    }
}
```

`Application.welcome` works with any compatible `Greeter` implementation; Java selects the appropriate overridden method based on the runtime object via dynamic dispatch.

**Note:** In Java, signature overloading and hierarchy overriding are two distinct mechanisms. Overload resolution is usually decided based on static types and compile-time resolution rules, not always by runtime class as overriding is.

## 11. Interfaces, Abstract Classes, and Duck Typing

A program needs a way to describe "which operations must be supported." Languages approach this differently:

- **Interface:** declares methods and type constraints using language syntax, such as `interface` in Java.
- **Abstract class:** can both define required operations and provide shared partial implementations.
- **Structural typing / Protocol:** compatibility based on having the required members.
- **Duck typing:** a program uses a value based on its actual operational capabilities, typically checked at runtime, without requiring declared inheritance.

### Duck Typing Example in Python

```python
class JsonPrinter:
    def write(self, text: str) -> None:
        print(f"JSON: {text}")


class LogPrinter:
    def write(self, text: str) -> None:
        print(f"LOG: {text}")


def output(printer, text: str) -> None:
    printer.write(text)


output(JsonPrinter(), '{"ok": true}')
output(LogPrinter(), "Started")
```

`output` does not require the classes to inherit a common parent; it simply calls `write`. If an object lacks `write`, an error occurs when that code branch runs.

### Why Are Contracts Still Needed?

Two objects both having `write(text)` may still differ in:

- Does it flush to device or only buffer?
- Does it preserve write order?
- On error, does it raise an exception or ignore it?
- Is it safe under concurrent calls?

**Matching signatures do not guarantee matching semantics.** For applications substituting multiple implementations, documenting `write`'s semantics and running contract test suites is essential.

### When Is an Abstract Class Appropriate?

If several classes share a common template algorithm with only a few varying steps, an abstract class can fit. However, if inheritance is only used to pull in a couple of utility methods, composing a helper or separate service reduces parent–child coupling.

Each choice brings trade-offs in type guarantees, reuse, testability, and substitutability.

## 12. Liskov Substitution Principle: Polymorphism Must Preserve Contracts

The **Liskov Substitution Principle (LSP)** requires that objects of a subtype/implementation can substitute for objects of the abstract type wherever used without breaking **expected correctness properties**.

A practical phrasing:

> If a module is written correctly against the contract of `T`, passing any implementation of `T` must not make that module fail merely because of the substituted implementation.

### Counterexample: Subclass Changing Withdrawal Rules

Suppose the contract states:

```text
withdraw(amount):
  - accepts non-negative integer
  - if sufficient balance, deducts exact amount
  - if insufficient, raises error and leaves balance unchanged
```

A subclass overriding `withdraw` to deduct an undeclared extra fee violates the postcondition:

\[
\mathrm{balance}_{new}
\ne\mathrm{balance}_{old}-\mathrm{amount}.
\]

Even though the method name and parameter type remain identical, callers relying on the balance rule will compute wrong results.

### Preconditions and Postconditions Under Substitution

Following *design by contract*, a substitutable implementation should:

- **Not strengthen preconditions** beyond what callers of the base type are allowed to pass.
- **Not weaken postconditions** or alter output guarantees callers rely on.
- **Preserve invariants and promised error rules**.

Suppose `Shape.area()` promises to return a finite non-negative float for every valid shape. A subclass that suddenly rejects all shapes with area over 100 — even though its return type is still `float` — has introduced an unannounced precondition or changed the contract.

### The Mutable Rectangle and Square Trap

In geometry, a square is a type of rectangle. Yet suppose a mutable `Rectangle` type allows:

```text
set_width(w)
set_height(h)
get_width()
get_height()
```

and users of `Rectangle`'s contract expect `set_width` to **change only width**, keeping height unchanged.

A `Square` subclass that always forces width equal to height must **change both dimensions** to stay a square. This breaks the mutable `Rectangle` contract, even though the geometric statement "a square is-a rectangle" holds.

**Design options:**

1. Use **immutable geometric values** with an area-reading interface if appropriate for the problem.
2. Use a common interface like `Shape` exposing operations true for all shapes.
3. Do not force mutable inheritance when invariants conflict.

LSP demands reasoning about **observable behavior**, not just class-name taxonomies.

## 13. Why Is "Composition Over Inheritance" Often Helpful?

A design with multiple independent axes of variation easily suffers from **subclass explosion**.

Suppose notifications have:

- three formatters: plain text, HTML, JSON;
- three transports: console, email, webhook;
- two retry policies: none, bounded retry.

If you create **one subclass per combination**, the number of combinations is:

\[
3\times3\times2=18.
\]

Adding a fourth transport variant creates `3\times4\times2=24` combinations to consider. That is not proof you are forced to write 24 classes, but illustrates why an **inheritance tree modeling all combinations** scales poorly.

With composition, we separate each behavioral dimension into its own component:

```text
NotificationService
    |
    +-- Formatter (Text / HTML / JSON)
    |
    +-- Transport (Console / Email / Webhook)
    |
    +-- RetryPolicy (None / BoundedRetry)
```

The application selects one implementation per interface instead of writing every combination separately. Still, **compatibility across components** must be checked: for instance, an HTML formatter may not fit every transport, and retrying non-idempotent operations can cause duplicate sends.

### Reducing Coupling Without Eliminating Contracts

Composition allows swapping strategies without modifying orchestrating code, yet interfaces must still specify:

- Parameters and results.
- Error behavior.
- Whether state is retained across calls.
- Whether concurrent calls are allowed.
- When retries are permitted.

Flexible design comes not from class count, but from **change boundaries and clear contracts**.

## 14. Strategy: Polymorphism and Composition in One Design

The **Strategy pattern** lets a coordinating object accept another object containing an **interchangeable algorithm/policy**. It combines composition and polymorphism.

For example, a business workflow needs to sum order-line pre-discount prices and apply a discount policy. We avoid binary floating-point rounding or unclear negative signs by using integers in the smallest currency unit.

```python
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class OrderLine:
    unit_price_minor: int
    quantity: int

    def __post_init__(self) -> None:
        if type(self.unit_price_minor) is not int:
            raise TypeError("Price must be an integer")
        if type(self.quantity) is not int:
            raise TypeError("Quantity must be an integer")
        if self.unit_price_minor < 0 or self.quantity < 0:
            raise ValueError("Price and quantity must be non-negative")


class DiscountPolicy(Protocol):
    def discount_minor(self, subtotal_minor: int) -> int: ...


class NoDiscount:
    def discount_minor(self, subtotal_minor: int) -> int:
        return 0


class FixedDiscount:
    def __init__(self, amount_minor: int) -> None:
        if type(amount_minor) is not int or amount_minor < 0:
            raise ValueError("Discount amount must be a non-negative integer")
        self._amount_minor = amount_minor

    def discount_minor(self, subtotal_minor: int) -> int:
        return min(self._amount_minor, subtotal_minor)


class CheckoutCalculator:
    def __init__(self, discount: DiscountPolicy) -> None:
        self._discount = discount

    def total_minor(self, lines: Sequence[OrderLine]) -> int:
        subtotal = sum(
            line.unit_price_minor * line.quantity for line in lines
        )
        discount = self._discount.discount_minor(subtotal)
        if type(discount) is not int or not 0 <= discount <= subtotal:
            raise ValueError("Discount policy returned invalid result")
        return subtotal - discount


lines = [OrderLine(1200, 2), OrderLine(300, 1)]
full = CheckoutCalculator(NoDiscount())
promo = CheckoutCalculator(FixedDiscount(500))
print(full.total_minor(lines))   # 2700
print(promo.total_minor(lines))  # 2200
```

### Identifying Roles

| Component | Role |
| --- | --- |
| `CheckoutCalculator` | **Context:** orchestrates total calculation |
| `DiscountPolicy` | **Polymorphic interface:** contract for discount algorithms |
| `NoDiscount`, `FixedDiscount` | **Concrete strategies:** specific discount calculations |
| `CheckoutCalculator._discount` | **Composition:** holds a strategy object |
| `OrderLine` | **Data type:** represents an order line with invariants |

This simultaneously illustrates:

- **Encapsulation:** fixed discount amount is held internally, inputs are validated.
- **Polymorphism:** the same `discount_minor` call works across multiple policies.
- **Composition:** calculator holds a policy instead of inheriting `FixedDiscountCalculator`.

### Why Does Calculator Also Check the Strategy's Result?

`Protocol` describes only signatures; it does not prevent another implementation from returning a negative discount or one exceeding the subtotal. If `CheckoutCalculator` maintains the invariant "final total is non-negative and at most the pre-discount subtotal," it must **guard the contract boundary** or rely on trustworthy proof/contract mechanisms.

If a discount policy could call external services or mutate state, error rules, timeouts, retries, and idempotency would also be required; the current example handles only in-memory calculation.

## 15. Decorator and Adapter: Useful Composition Variants

Not every problem calls for domain-class inheritance. Two other patterns built on composition are **Decorator** and **Adapter**.

### Decorator Adds Behavior Around an Interface

A transport can be wrapped to log send calls:

```python
class LoggingTransport:
    def __init__(self, inner: Transport) -> None:
        self._inner = inner

    def send(self, destination: str, body: str) -> None:
        print(f"Sending to {destination}")
        self._inner.send(destination, body)
```

`LoggingTransport` **exposes the same `send` interface** and delegates to `inner` after logging. The snippet uses `Transport` defined in Section 7.

In production systems, **do not log sensitive contents directly**, and define behavior when logging fails or the inner transport fails. If a decorator changes promised error rules or ordering, wrapping can break substitutability.

### Adapter Converts One Interface to Another

Suppose a legacy library has:

```python
class LegacyEmailClient:
    def deliver(self, address: str, content: str) -> None:
        print(f"Email -> {address}: {content}")
```

We create an adapter:

```python
class EmailTransportAdapter:
    def __init__(self, client: LegacyEmailClient) -> None:
        self._client = client

    def send(self, destination: str, body: str) -> None:
        self._client.deliver(destination, body)
```

`EmailTransportAdapter` acts as a `Transport` even though the original API uses the name `deliver`. `NotificationService` does not need to know details of the legacy email library.

An adapter does not merely rename functions in all cases; if the underlying library uses different result types, error conventions, or delivery rules, the adapter must also **translate semantics properly** or declare incompatibilities.

### Comparison Table

| Pattern | Core question | How composition is used |
| --- | --- | --- |
| Strategy | Which **algorithm/policy** to choose? | Context holds a strategy object |
| Decorator | How to add **behavior around** an existing operation? | Wrapper holds an implementation of the same interface |
| Adapter | How to bridge **two different interfaces**? | Adapter holds the original library/object and translates calls |

These are ways of describing solutions, not obligations to force a "pattern" onto every class.

## 16. Dependency Inversion and Interface Segregation

Two common OOP design principles are:

- **Dependency Inversion Principle (DIP):** high-level components should not be forced to depend directly on concrete details of low-level components when a suitable abstract contract exists. Both can depend on a **stable interface**.
- **Interface Segregation Principle (ISP):** consumers of an interface should not be forced to depend on operations they do not need.

These are **design principles**, not mathematical laws to apply mechanically to every line of code.

### Direct Coupling to Storage Technology

Tightly coupled example:

```python
class OrderService:
    def __init__(self) -> None:
        self._db = SQLiteOrderRepository("orders.db")

    def create(self, order) -> None:
        self._db.save(order)
```

This snippet assumes `SQLiteOrderRepository` has a suitable implementation in the project. The design problem is that `OrderService` **hard-codes one storage technology**, making testing without a real database or changing storage backends difficult.

### Depending on a Small Contract

```python
from typing import Protocol


class OrderWriter(Protocol):
    def save(self, order: "Order") -> None: ...


class OrderService:
    def __init__(self, writer: OrderWriter) -> None:
        self._writer = writer

    def create(self, order: "Order") -> None:
        self._writer.save(order)
```

Here `Order` is a domain type to be defined in a real application; the snippet mainly illustrates the **dependency relationship**. The application's wiring point is responsible for selecting and supplying the concrete implementation.

### Why Should Interfaces Be Small?

Suppose a `Storage` interface contains 30 methods: `save`, `delete`, `migrate`, `vacuum`, `backup`, `restore`, etc., while `OrderService` only needs `save`. Forcing every implementation to supply all 30 methods complicates test doubles, and adding admin methods to the interface can force edits across unrelated modules.

An `OrderWriter` containing only `save` fits the consumer's actual need. Yet a small interface still needs to document **save semantics, errors, and consistency**.

### Balance

You do not need an interface for every simple calculation. If there is only one implementation, little reason for substitution, and no infrastructure boundary, a direct function can be easier to understand.

**Abstraction adds value when it isolates real change**, not when it merely increases class count.

## 17. Testing Through Interfaces: Verifying Substitutability via Behavior

One major advantage of polymorphism and composition is **testing coordinating components without needing all real dependencies**.

### Testing with a Fake Transport

```python
def test_notification_uses_format_and_transport() -> None:
    memory = MemoryTransport()
    service = NotificationService(PlainFormatter(), memory)

    service.notify("Lan", "user-42", "Delivery succeeded")

    assert memory.messages == [
        ("user-42", "Hello Lan: Delivery succeeded")
    ]
```

`MemoryTransport`, `PlainFormatter`, and `NotificationService` were defined in Sections 7 and 9.

The test sends nothing over a real network yet still verifies **data flow across interfaces**.

### Testing Account Invariants

```python
def test_account_invariant() -> None:
    account = Account(200)
    account.withdraw(150)
    assert account.balance_minor == 50

    try:
        account.withdraw(100)
    except ValueError:
        pass
    else:
        raise AssertionError("Must reject withdrawal exceeding balance")

    assert account.balance_minor == 50
```

This test confirms key behaviors: successful updates, rejecting overdrafts, and **preserving state on error**.

### Contract Tests Across Multiple Implementations

If there are multiple `DiscountPolicy` implementations, one shared test suite can check:

\[
0\le \operatorname{discount}(subtotal)\le subtotal
\quad\text{for }subtotal\ge0.
\]

Example:

```python
def check_discount_contract(policy, subtotals: list[int]) -> None:
    for subtotal in subtotals:
        result = policy.discount_minor(subtotal)
        assert type(result) is int
        assert 0 <= result <= subtotal


check_discount_contract(NoDiscount(), [0, 100, 1000])
check_discount_contract(FixedDiscount(150), [0, 100, 1000])
```

This is a **finite example test suite**, not a proof over all non-negative integers. It can be extended with property-based testing and boundary reasoning.

### Do Not Use Mocks to "Prove" Real Infrastructure Always Works

A mock database might succeed on `save` instantaneously, whereas a real database has transactions, locks, dropped connections, payload limits, and uniqueness errors. Therefore distinguish:

1. **Unit tests / contract tests:** check software at interface boundaries.
2. **Integration tests:** check implementations against real databases, filesystems, or APIs (or environments closely matching their contracts).
3. **End-to-end tests:** verify business flows from input to output across the full stack.

**Substitutability in tests** is a benefit of composition, yet whole-system correctness still depends on **component contracts and execution environments**.

## 18. Case Study: Order Processing with Swappable Components

We build a simple application needing to:

1. Accept valid order lines.
2. Calculate total using a discount policy.
3. Persist the order result.
4. Send a notification after successful persistence.

The three independent concerns are **pricing**, **persistence**, and **notification**.

### Dependency Diagram

```mermaid
flowchart TB
    Client["API / UI"] --> Service["OrderApplicationService"]
    Service --> Calc["CheckoutCalculator"]
    Calc --> Policy["DiscountPolicy"]
    Service --> Repo["OrderRepository"]
    Service --> Notifier["NotificationService"]
    Notifier --> Formatter["Formatter"]
    Notifier --> Transport["Transport"]
    Policy -.-> P1["NoDiscount"]
    Policy -.-> P2["FixedDiscount"]
    Repo -.-> R1["MemoryOrderRepository"]
    Repo -.-> R2["SQL OrderRepository"]
    Transport -.-> T1["ConsoleTransport"]
    Transport -.-> T2["EmailTransport"]
```

Dashed arrows represent **selectable implementations** for an abstract boundary; the diagram does not imply the interface class instantiates every implementation.

### An Orchestration Example

```python
from typing import Protocol


class OrderRepository(Protocol):
    def save(self, order_id: str, total_minor: int) -> None: ...


class MemoryOrderRepository:
    def __init__(self) -> None:
        self.orders: dict[str, int] = {}

    def save(self, order_id: str, total_minor: int) -> None:
        self.orders[order_id] = total_minor


class OrderApplicationService:
    def __init__(
        self,
        calculator: CheckoutCalculator,
        repository: OrderRepository,
        notifier: NotificationService,
    ) -> None:
        self._calculator = calculator
        self._repository = repository
        self._notifier = notifier

    def place(
        self, order_id: str, lines: list[OrderLine], recipient: str
    ) -> int:
        if not order_id or not recipient:
            raise ValueError("Order ID and recipient are required")

        total = self._calculator.total_minor(lines)
        self._repository.save(order_id, total)
        self._notifier.notify(
            "Customer", recipient, f"Order {order_id}: {total}"
        )
        return total


repo = MemoryOrderRepository()
notifier = NotificationService(PlainFormatter(), ConsoleTransport())
app = OrderApplicationService(
    CheckoutCalculator(FixedDiscount(100)), repo, notifier
)
print(app.place("OD-1", [OrderLine(500, 3)], "terminal"))
# Prints notification then returns total 1400.
```

This snippet reuses `OrderLine`, `CheckoutCalculator`, and the notification classes introduced earlier. It is an **illustrative model**, not a full production order workflow.

### What Is Encapsulated?

- `CheckoutCalculator` encapsulates the discount policy and checks its result.
- `MemoryOrderRepository` encapsulates the map storing orders.
- `NotificationService` encapsulates formatter and transport.
- `OrderApplicationService` knows only the **interfaces** it needs to orchestrate.

### Where Is Polymorphism Used?

- `DiscountPolicy` has `NoDiscount` or `FixedDiscount`.
- `OrderRepository` can use an in-RAM map or a SQL implementation.
- `Transport` can print to console or send via an external service.

### Where Is Composition Used?

`OrderApplicationService` **is composed** of a calculator, repository, and notifier. `NotificationService` in turn has a formatter and transport. There is no need to create `SQLFixedDiscountEmailOrderService` to combine three choices.

### A Crucial Issue: Failure After Saving

Suppose `repository.save` succeeds, then `notifier.notify` raises a network error. The order may already be saved, yet the caller receives an error from `place`. If they **retry** the call, the system might overwrite/re-save or send duplicate notifications depending on implementation.

This is a **partial failure**. Encapsulation, polymorphism, and composition separate boundaries, yet **do not automatically create a transaction spanning database and network**.

A production design must specify:

- The return state of `place` when saving succeeds but notification fails.
- Whether `order_id` serves as a deduplication/idempotency key.
- Whether to use a **transactional outbox** to record the order and notification event in the same database transaction and deliver asynchronously.
- Whether message redelivery, deduplication, error monitoring, and at-least-once event handling are required.

This is a key link between object-oriented design and **correctness in distributed systems**.

## 19. Performance: Object Boundaries Have Costs

Encapsulation and polymorphism help swap implementations, yet not all implementations perform equally.

### Cost of Calls and Objects

A method call through an interface can incur dispatch overhead depending on language, runtime, and optimizer. Adding many objects can introduce costs:

- Memory allocation and garbage collection.
- Object headers, references, and metadata.
- Scattered pointer chasing across objects, causing cache misses.
- Extra delegation layers and exception handling.

In many applications, these overheads are tiny compared to database or network latency. Yet in tight loops processing hundreds of millions of items, **data layout and vectorization** may outweigh the benefits of a dense object hierarchy.

### Big O Is Still Not Enough

Suppose two `OrderRepository` implementations share a `save` method:

- Variant A writes to an in-RAM `dict`, expected lookup time typically `O(1)`.
- Variant B writes to a database over a network, each operation incurring connection latency, transactions, indexes, and I/O.

Both call sites share one line of code, yet **wall-clock time and durability guarantees** differ vastly. Before swapping implementations, compare:

1. Results and error rules.
2. Durability, consistency, and concurrency.
3. Request counts, total bytes, latency, throughput.
4. RAM, CPU, and operational cost.

### When Composition Is Overly Granular

A design splitting an in-memory calculation across dozens of intermediate classes delegating through many layers can be hard to profile and suffer poor locality. For bulk data processing, use **dense arrays, vectorized functions, or batch processing** inside a module while exposing a clean OOP interface externally.

There is no contradiction: **an object-oriented interface does not force the internal implementation to allocate one object per element**.

### Do Not Change Results to Gain Speed

Batching notifications reduces round-trips yet alters timing and send order. Caching results reduces queries yet introduces stale reads. Switching sequential floating-point summation to parallel summation can alter rounding errors.

Optimizations **behind interface boundaries** must preserve the **behavioral and non-functional contracts** callers are allowed to expect.

## 20. Concurrency, Ownership, and Invariants in Objects

An object whose invariants hold under **sequential** method calls is not necessarily safe under concurrent calls from multiple threads.

Consider `Account.withdraw` from Section 3. Two threads both read an initial balance of 100 and both try to withdraw 80:

```text
Initial balance = 100

Thread A: checks 80 <= 100  -> true
Thread B: checks 80 <= 100  -> true
Thread A: sets balance = 100 - 80
Thread B: sets balance = ... depending on scheduling
```

If check and update are not a single atomic operation under an appropriate synchronization mechanism, both requests may succeed while the business invariant "never withdraw beyond total balance" is broken. Exact outcomes depend on scheduling, yet the **core issue is an unsynchronized compound operation**.

### Encapsulation Alone Does Not Guarantee Thread Safety

Keeping `_balance_minor` behind public methods prevents well-behaved callers from **assigning the field directly**. It does not automatically make the sequence:

```text
read balance -> check -> subtract -> write balance
```

atomic.

Within one process, a **lock** can wrap the entire check/update transaction. In a database, transactions with locking/version checks and appropriate isolation levels can be used. If accounts span multiple services, distributed consistency mechanisms may be required.

**Do not rely on a Python version's GIL** to assume multi-step invariants are protected, because operations can interleave and semantics differ across runtimes and versions.

### Ownership and Aliasing Under Composition

If `NotificationService` accepts a `transport` from outside and stores a reference, external code can keep using or altering that transport's state. For instance, a transport may hold a connection or `closed` flag; if another caller closes the connection, subsequent `notify` calls can fail.

Contracts must answer:

- Is the component **exclusively owned** or shareable?
- Who is responsible for **closing connections / releasing resources**?
- Can a strategy be swapped while a request is in flight?
- Is the object **thread-safe** or **async-safe**?

In languages with ownership type systems like Rust, some sharing and mutation constraints are checked statically. In Python and many Java/JavaScript designs, usage discipline, synchronization, and API documentation play essential roles.

### Encapsulation and Immutable Objects

One way to reduce risk is using **immutable values** for data-modeling objects and returning new states on update:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class ImmutableBalance:
    amount_minor: int

    def __post_init__(self) -> None:
        if type(self.amount_minor) is not int or self.amount_minor < 0:
            raise ValueError("Invalid balance")

    def deposit(self, amount_minor: int) -> "ImmutableBalance":
        if type(amount_minor) is not int or amount_minor < 0:
            raise ValueError("Invalid amount")
        return ImmutableBalance(self.amount_minor + amount_minor)


old = ImmutableBalance(100)
new = old.deposit(50)
print(old.amount_minor)  # 100
print(new.amount_minor)  # 150
```

In this example, `old` is not mutated in place. Yet an application updating a **shared variable** pointing to an immutable value still needs coordination if multiple threads write that variable. *Immutable data* makes one class of bugs easier to reason about; it does not by itself solve race conditions on shared mutable references.

## 21. Recognizing Useful Object Boundaries

Good designs usually grow from **likely changes**, rather than a checklist of "required patterns."

Suppose you are designing a ticket-booking application. Ask:

1. **Which invariants must be protected?** E.g., sold seats must not exceed capacity.
2. **Which rules change frequently?** Seasonal pricing, promotions, refunds, fee rules.
3. **Which services might change?** Email, SMS, e-wallets, databases.
4. **Which components are commonly combined?** Pricing policy + payment channel + ticket delivery.
5. **Which results and errors belong in the contract?** Payment succeeded, sold out, unknown status after timeout.

From there:

| Need | OOP tool to consider | Reason |
| --- | --- | --- |
| Keep sold seats within capacity | **Encapsulate** state and check during booking | Centralize invariant protection |
| Multiple refund rules | **Polymorphism** via `RefundPolicy` | Avoid forcing callers to know every branch |
| Coordinate booking, payment, ticket delivery | **Compose** application service from interfaces | Assemble and swap infrastructure |
| Add logging around sending notifications | **Decorator** if preserving contract | Wrap behavior without editing original source |
| Use a vendor SDK with different method names | **Adapter** | Decouple business logic from SDK |
| Share a stateless algorithm | **Pure function** | Avoid creating unnecessary objects |

### Do Not Force Independent Axes into an Inheritance Tree

A ticket may be `Regular` or `VIP`, while payment channels may be `Card` or `BankTransfer`. With two independent dimensions, a class hierarchy with `VipCardTicket`, `VipBankTicket`, `RegularCardTicket`, etc. becomes hard to extend when adding a new payment method.

A better model may be a **Ticket** with separate pricing and payment policies. However, if ticket kinds genuinely carry **distinct invariants** that cannot be expressed cleanly via policies, an appropriate type hierarchy still has a place.

### When an Existing Class Grows Too Large

Signs of a "God Object":

- One class calculates totals, builds UI, reads files, writes SQL, and sends HTTP requests.
- Changing email providers forces edits to pricing logic.
- Testing a price calculation requires starting a database and network.
- Internal attributes are modified directly by many modules.

Improvement comes from **separating responsibilities with independent reasons to change**, without splitting down to one line per class.

## 22. Design Process: From Specification to Testing

A pragmatic workflow for OOP problems:

```mermaid
flowchart TD
    A["Identify behavior and invariants"] --> B["Choose responsible objects"]
    B --> C["Expose minimal interfaces"]
    C --> D{"Multiple suitable implementations?"}
    D -- "Yes" --> E["Create polymorphic abstraction"]
    D -- "Not yet" --> F["Use simple implementation"]
    E --> G["Compose into coordinating object"]
    F --> G
    G --> H["Write contract tests and error checks"]
    H --> I["Measure performance and integration tests"]
    I --> J{"Any contract violations?"}
    J -- "Yes" --> B
    J -- "No" --> K["Deploy and maintain"]
```

### Step 1 — Write Rules Before Class Names

Example for a shopping cart:

- Every line has valid price and quantity.
- Total equals the sum of price times quantity.
- Discount policies cannot make total negative.
- Adding/removing items keeps data consistent.

These rules form the **contract**, before choosing inheritance or composition.

### Step 2 — Place Responsibilities Where Needed Information Lives

`OrderLine` is responsible for its own price/quantity invariants. `CheckoutCalculator` computes total from lines and policy. `OrderRepository` persists state rather than having UI write SQL.

This reduces coupling: each part needs to know the **minimum details necessary to do its job**.

### Step 3 — Publish Small Yet Meaningful Interfaces

Do not just write `save(order)` and leave everything unspecified if the system relies on transaction guarantees. Documentation should state:

- What does success mean?
- What happens on duplicate IDs?
- On error, does partial state change?
- Can it be called concurrently?
- Which data types and units does the interface use?

### Step 4 — Choose an Extension Mechanism

- **No behavioral variation needed:** a plain function or class usually suffices.
- **Multiple interchangeable algorithms:** Strategy or polymorphic interface.
- **Independent collaborating components:** composition.
- **Stable "is-a" relationship with tight contract:** interface or inheritance can work.
- **Only translating a library API:** Adapter.
- **Adding behavior around operations:** Decorator when contracts remain unbroken.

### Step 5 — Write Tests from the Interface Consumer's Perspective

Test valid, invalid, empty, and boundary inputs, operation ordering, and post-error invariants. With multiple implementations of one interface, reuse a **contract test suite**.

### Step 6 — Measure on Real Workloads

With millions of objects, measure RAM, allocations, and cache effects. With network APIs, measure round-trips, retries, and tail latency. With multiple threads, test concurrency correctness and contention.

**Do not mistake the feeling of a "clean design" for proof of performance or correctness.**

## 23. Common Misconceptions

### "Encapsulation Means Making Every Field Private"

No. Encapsulation is about **protecting invariants and hiding uncommitted implementation details**. An immutable data object exposing readable fields can still be well designed.

### "Having Getters and Setters Means It Is Encapsulated"

No. A setter allowing a negative balance or a getter returning an internal mutable list lets external code break invariants.

### "Leading Underscores in Python Provide Security"

No. They are mainly an API convention; data security requires authorization and controls at appropriate layers.

### "Polymorphism Always Requires Inheriting a Parent Class"

No. It can use interfaces, Protocols, duck typing, generics, or language-specific overloading/trait mechanisms depending on the kind of polymorphism.

### "Same Method Name Means Substitutable"

No. Matching `withdraw` or `send` names with different postconditions, errors, durability, or ordering can violate LSP.

### "Code Reuse via Inheritance Is Always Better Than Composition"

No. Inheritance can lock subclasses into assumptions about the parent. Composition is often better when simply **using a capability** that should vary independently.

### "Composition Is Always Better Than Inheritance"

No. A type hierarchy with a stable contract or a framework requiring base classes can benefit from inheritance. Evaluate both meaning and cost of each option.

### "Composition Means Components Must Live and Die with the Container"

"Composition" is used broadly in software design; in UML it denotes stronger lifecycle ownership. A class holding a reference passed from outside **does not automatically own it exclusively**.

### "Using Strategy Eliminates All `if` Statements"

No. Deciding **which strategy to select** still requires configuration logic or business rules. Strategy centralizes interchangeable algorithm logic without removing the need to make choices.

### "Having an Interface Proves Correct Behavior"

No. `Protocol` and `interface` generally check structure/signatures only. Contracts, tests, and possibly proofs are needed to ensure business rules.

### "Passing Mock Tests Means Real Connections Are Guaranteed to Work"

No. Databases and networks involve timeouts, transactions, partial failures, latency, and retries; integration testing is required.

### "A Failure After Saving Automatically Rolls Back Previous Steps"

No. If saving an order succeeds and sending a notification fails, those two side effects are not automatically inside one atomic transaction. Recovery and deduplication must be designed.

### "More Classes Means Better Architecture"

No. Over-splitting increases coupling, reading overhead, object counts, and call-layer traversal time. Place boundaries by **responsibility and modifiability**.

### "Immutable Objects Solve All Concurrency Bugs"

No. Immutability prevents mutating a shared object, yet **reassigning shared state** or coordinating multiple resources still needs synchronization/transactions.

### "Same Big O Means Equal Performance Across Implementations"

No. Object counts, memory layout, dispatch, database queries, networking, and GC can make wall-clock times differ greatly.

## 24. Practice Exercises

For each exercise, answer three questions: **which invariant must hold, which interface is exposed, and which details may change?** If multiple solutions exist, explain your choice and trade-offs.

**Exercise 1 — Encapsulating Balance.** An `Account` object has `set_balance(value)` accepting any integer. Why does this API struggle to protect the "non-negative balance" invariant? Propose two replacement business operations.

**Exercise 2 — Withdrawals.** An account starts with 1,000 minor units. Execute `deposit(200)`, `withdraw(500)`, `withdraw(800)`. Per Section 3's contract, what are the final state and the outcome of the last operation?

**Exercise 3 — Mutable Leaks.** A `Cart` class returns `self._items` from `items()`. What can callers do to break item invariants? Propose a safer way to expose the data and state its cost.

**Exercise 4 — Privacy in Python.** Can `account._balance_minor = -10` be executed in normal Python even though the class uses `_`-prefixed names? What issue is this regarding API contracts vs. security?

**Exercise 5 — Is-a and Has-a.** For `Car` and `Engine`, should we use `Car extends Engine` or have `Car` hold an `Engine`? Explain using domain meaning and substitutability.

**Exercise 6 — Polymorphic Behavior.** `NotificationService` calls `transport.send(...)`. When given `ConsoleTransport` vs. `MemoryTransport`, which call stays identical and how do observable outcomes differ?

**Exercise 7 — Three Kinds of Polymorphism.** Classify each case: (a) `last(list[T]) -> T`; (b) `Greeter` having two implementations of `greet`; (c) `2 + 3` and `"a" + "b"` using `+` with different types.

**Exercise 8 — LSP and Hidden Fees.** `Account.withdraw(amount)` promises to deduct exactly `amount` on success. A subclass secretly deducts an extra 5% fee. Why is matching signatures insufficient for valid substitution? How can fees be designed transparently?

**Exercise 9 — Square/Rectangle.** Why might a mutable `Square` enforcing equal width and height fail to substitute properly for a mutable `Rectangle` whose `set_width` changes only width? Propose a less conflicting common interface.

**Exercise 10 — Three-Dimensional Composition.** There are 4 formatters, 3 transports, and 2 retry policies. Creating a class per combination produces how many combinations? How does composition eliminate needing classes for every combination?

**Exercise 11 — Strategy.** `CheckoutCalculator` receives `FixedDiscount(500)`, with two order lines `(1000,2)` and `(600,1)`. Compute pre-discount subtotal, discount, and final total using Section 14's code. What happens if a buggy policy returns a negative discount?

**Exercise 12 — Decorator.** `LoggingTransport` logs then calls `inner.send`. What conditions must hold for it to substitute for `Transport`? Give an example where a logging side effect breaks the contract.

**Exercise 13 — Adapter.** A legacy library only has `deliver(address,content)`, whereas the application calls `send(destination,body)`. What should the adapter do? Why is renaming the method sometimes not enough?

**Exercise 14 — Dependency Inversion.** `OrderService` directly instantiates `SQLiteOrderRepository` inside its constructor. What makes unit testing and switching databases harder? Propose a small interface and where implementations are chosen.

**Exercise 15 — Interface Segregation.** A `Storage` interface has 40 methods, yet a component only needs `save(order)`. How should it change to simplify test doubles and reduce coupling? Does every function need its own interface?

**Exercise 16 — Testing Invariants.** Propose at least five test cases for `Account`: initialization, deposit, withdrawal, invalid input, post-error operations.

**Exercise 17 — Partial Failure.** An application saves an order to SQL successfully and then fails to send an email. If the client retries the whole operation, what risks exist? Propose at least two mechanisms/rules to mitigate risk.

**Exercise 18 — Concurrency.** Two threads concurrently withdraw 80 from a balance of 100 in one `Account` object. Why is keeping balance in a `_private` field insufficient? Name one in-process atomicity mechanism and one database control approach.

**Exercise 19 — Ownership.** `NotificationService` receives a transport from outside; another part of code later closes that transport's connection. Who owns the resulting error? What contract should be published to prevent this?

**Exercise 20 — OOP and Large Data.** An algorithm averages hundreds of millions of numbers. Which design is likely more suitable: wrapping each number in an object and calling polymorphic `value()`, or processing dense numeric arrays in a function? Explain the balance between abstract interfaces and performance.

**Exercise 21 — Distinguishing Extension from Bug Fixes.** If a new `DiscountPolicy` class has the right signature yet can return a discount larger than subtotal, what must be checked? When would this error be caught by a type checker, a contract test, or a runtime check?

**Exercise 22 — System Design.** A ticketing system needs multiple refund policies, multiple payment providers, and non-negative seat counts. Sketch objects/interfaces using encapsulation, polymorphism, and composition; state one transaction or idempotency requirement that remains to be addressed.

**Exercise 23 — Inheritance or Plain Function?** You have a stateless Celsius-to-Fahrenheit conversion with no multiple strategies and no infrastructure dependencies. Do you need a `TemperatureConverterStrategyFactory` class? Explain.

**Exercise 24 — Edge Case.** A class's `get_items()` returns a tuple of `OrderLineMutable` objects. Callers cannot remove elements from the tuple. Can you conclude the entire cart is immutable? Why?

**Exercise 25 — Test Design.** A fake transport collects messages in RAM, passing interface tests. Can you conclude the real email transport will deliver once and in order under network errors? What additional tests are needed?

### Advanced Practice Suggestions

To test your understanding, write **two implementations of the same interface** and run the same test suite on both:

1. `MemoryTransport` storing messages in a list.
2. `FileTransport` writing messages to a UTF-8 file.

The public `send` specification must clarify: what success means, message ordering, newline handling, file error rules, handle ownership, and concurrency support. Do not assume full equivalence if one stores ephemerally in memory while the other promises durable storage.

Another advanced exercise is adding `PercentageDiscount` to `DiscountPolicy`. Specify **valid percentages, rounding rules to the smallest unit, and discount bounds** before writing code. Otherwise two implementations may differ by one currency unit despite both meaning "10% off."

## 25. Exercise Solutions and Explanations

### Exercise 1 — Protecting Invariants Instead of Arbitrary Setters

If `set_balance` accepts any integer, external code can set negative balances and bypass business rules. Expose `deposit(amount)` and `withdraw(amount)` checking inputs, balances, and error behavior. If admins need balance adjustments, define a separate operation with **permissions, reason codes, and audit logs**.

### Exercise 2 — State After Error

Initially 1,000. Deposit 200 → 1,200; withdraw 500 → 700. The 800 withdrawal is rejected with `ValueError` for exceeding balance. Per the given implementation, state remains **700**.

### Exercise 3 — Mutable Leaks and Snapshots

Callers can run `cart.items().clear()`, `append`, or mutate elements directly when given the internal list. One mitigation is returning `tuple(self._items)` for immutable elements. Creating the tuple costs `O(n)` time and memory to copy references. If elements are mutable, add an ownership or copying policy.

### Exercise 4 — Meaning of `_private`

In ordinary Python, assigning `account._balance_minor = -10` works if the class only uses `_balance_minor`. That **violates an API boundary convention**, not a Python security barrier. Protecting real assets requires authentication, authorization, transactions, and constraints at appropriate layers.

### Exercise 5 — Car and Engine

A `Car` **has/uses** an `Engine`, rather than being a kind of engine. Composition allows swapping engines without letting `Car` be treated as an `Engine` in nonsensical contexts. `Car` should expose only appropriate driving/control operations.

### Exercise 6 — One Call, Multiple Implementations

`NotificationService` still calls `self._transport.send(destination,body)`. With `ConsoleTransport`, the program prints the message. With `MemoryTransport`, it appends `(destination,body)` to a list for inspection. Detailed semantics differ per transport while the **call interface** stays constant.

### Exercise 7 — Kinds of Polymorphism

- (a) `last(list[T]) -> T`: **parametric polymorphism**.
- (b) `Greeter` with multiple implementations: **subtype/interface polymorphism**.
- (c) `+` operator for numbers and strings: **ad-hoc polymorphism** in general terminology.

Each language defines specific overloading/dispatch rules; do not conflate the three mechanisms.

### Exercise 8 — Hidden Fees Break Contracts

A subclass deducting an extra fee makes `balance_new != balance_old - amount` even with sufficient funds, violating the postcondition. One can design a public `FeePolicy` and declare `total_debit = amount + fee`, or introduce a new withdrawal API reflecting fees and calculations. Ensure callers accept the new contract rather than treating it as an internal change.

### Exercise 9 — Mutable Square and LSP

`Rectangle.set_width` under the original contract changes only width. `Square` must keep sides equal, so changing height as well alters observable behavior. One solution is a `Shape` interface exposing only `area` or immutable geometric values; another is separating mutation operations into interfaces tailored to each shape.

### Exercise 10 — Combination Count

The combinations total `4\times3\times2=24`. Composition lets us build **4 formatters + 3 transports + 2 retry policies** and wire chosen options as needed, instead of writing 24 combination classes. Compatibility among strategies—especially retries—still must be checked.

### Exercise 11 — Calculating Discounts and Blocking Invalid Policies

Pre-discount subtotal:

\[
1000\times2+600\times1=2600.
\]

`FixedDiscount(500)` returns `min(500,2600)=500`. Final total is **2,100** minor units. If a policy returns a negative discount, `CheckoutCalculator` raises `ValueError` before returning, thanks to `0 <= discount <= subtotal`.

### Exercise 12 — Decorator Compatibility

`LoggingTransport` must preserve `send`'s signature, outcome guarantees, error rules, and declared side effects of `Transport`. Logging secrets, duplicating messages, or raising exceptions when the logging backend fails and thus altering send outcomes would break the contract.

### Exercise 13 — Adapter

`EmailTransportAdapter.send(destination,body)` calls `LegacyEmailClient.deliver(destination,body)`. If the SDK uses error codes instead of exceptions, runs asynchronously, or enforces different length limits or address formats, the adapter must translate/validate those rules; renaming the method alone can mask semantic mismatches.

### Exercise 14 — Reducing Coupling to SQLite

Hard-coding `SQLiteOrderRepository` forces tests to provide a storage environment or hack initialization. Provide a small `OrderWriter.save(order)` interface so `OrderService` receives an implementation via constructor. The application selects `SQLiteOrderRepository` or `MemoryOrderRepository` at the **composition root**. Match duplicate-key rules, errors, transactions, and persistence guarantees.

### Exercise 15 — Splitting Interfaces per Consumer

Replace the 40-method interface with an `OrderWriter` requiring only `save` for this module. Test doubles need implement only relevant operations. Yet do not create an interface class for every trivial function; interfaces help when reducing coupling and declaring stable contracts.

### Exercise 16 — Testing Account

Tests can verify:

1. `Account()` starts at 0, `Account(100)` has balance 100.
2. `Account(-1)` raises `ValueError`.
3. `deposit(50)` adds exactly 50.
4. `withdraw(30)` subtracts 30 when sufficient.
5. `withdraw` exceeding balance raises `ValueError` **and leaves balance unchanged**.
6. Passing a string or Boolean (rejected by `type(value) is int`) raises `TypeError`.
7. Two sequences of valid operations with equivalent net deposits/withdrawals leave the expected state.

No need to read `_balance_minor` when `balance_minor` is already part of the public interface.

### Exercise 17 — Partial Failures and Retries

Saving successfully while email fails leaves callers unsure of state. Retries risk **creating duplicate records or sending multiple emails**. Use `order_id` as an idempotency key with uniqueness constraints, and use a **transactional outbox** saving the order + event in one transaction followed by deduplicated delivery. "Exactly-once" for **external effects** requires separate analysis and cannot be promised by retries alone.

### Exercise 18 — Concurrency

Naming `_balance_minor` only discourages direct API misuse; it does not protect check-then-update when two calls interleave. In a single process, use a **lock spanning the whole operation** per runtime rules. In SQL, use transactions with locking or conditional/versioned updates and verify outcomes under the chosen isolation level.

### Exercise 19 — Transport Ownership

Errors from closing a shared component can surface inside `notify` even though `NotificationService` did not close it. Contracts should specify **who creates, who closes, whether sharing is allowed, usable lifetime, and error rules**. Designs may accept a factory/connection pool rather than holding raw connections directly when lifecycles demand it.

### Exercise 20 — OOP and Bulk Data Processing

A **dense numeric array** and a loop/vectorized operation are more suitable than allocating an object with headers and dispatch per number. An application can still expose an object-oriented API at the outer layer while using optimal data layouts and algorithms inside. Measure CPU, RAM, cache, and bandwidth rather than guessing from class counts.

### Exercise 21 — Catching Misbehaving Policies

`DiscountPolicy`'s signature `discount_minor(int)->int` alone does not express `0<=discount<=subtotal`. Standard type checkers cannot reliably catch this violation. **Contract tests** catch it on tested inputs; **runtime guards** in `CheckoutCalculator` catch every invalid result when executed. Refinement types or formal verification can express stronger guarantees where used.

### Exercise 22 — Ticketing Design

One option:

- `SeatInventory` encapsulates seat counts and `reserve` with the invariant never to oversell capacity.
- `RefundPolicy` has various refund implementations.
- `PaymentGateway` is a common interface for payment providers.
- `BookingService` composes inventory, policy, and payment gateway.

**Transactions/locking** are needed when multiple buyers book seats simultaneously, plus **idempotency and reconciliation** for network payment calls to avoid double charges or double seat holds.

### Exercise 23 — Simple Function

A pure function converting °C to °F with clear formula and input domain usually suffices. Creating Strategy/Factory classes without varying algorithms or dependency boundaries complicates code without adding useful capability.

### Exercise 24 — Tuple Containing Mutable Objects

A tuple prevents replacing outer slots, yet `OrderLineMutable` elements can still be modified via references. Thus the **contents** of the cart are not immutable. Use immutable elements, appropriate copying, or contractual mutation restrictions.

### Exercise 25 — Mocks vs. Real Infrastructure

No. Mocks only verify the orchestrator invokes the interface as expected in constructed test cases. Add **integration tests** against email transports and network faults, retry/idempotency tests, load/ordering tests if promised, and end-to-end tests for critical scenarios. "Exactly-once" delivery in distributed systems must be specified in terms of **observable effects** and deduplication mechanisms.

## 26. Practice Checklist: Encapsulation, Polymorphism, and Composition

When designing or reviewing object-oriented software, check:

1. **What responsibility does the object model?** Are data and operations from unrelated domains mixed?
2. **Which invariants must always hold?** Can any public call break an invariant?
3. **Are state and interface separated?** Must callers know internal field names or collection types?
4. **Do getters leak mutable references?** If returning snapshots, have copy costs and depth been evaluated?
5. **Is every operation's contract clear?** What are preconditions, postconditions, errors, and side effects?
6. **Does inheritance truly express "is-a"?** Do subclasses preserve promised base-type behavior?
7. **Is inheritance used just to reuse a few functions?** Would composition or a helper function be simpler?
8. **Do capabilities vary independently?** Can formatter/transport/strategy be separated instead of multiplying combination classes?
9. **Are polymorphic interfaces small enough?** Are consumers forced to implement unused methods?
10. **Are implementations genuinely substitutable?** Have outputs, errors, limits, and side effects been compared?
11. **Which kind of polymorphism is needed?** Subtype/interface, parametric generics, or type-based overloading?
12. **Are strategy return invariants checked?** Method signatures alone are rarely enough.
13. **Are component ownership and lifecycles clear?** Who creates, who closes, and who shares?
14. **Is concurrency needed?** Which locks, transactions, or atomic operations protect multi-step updates?
15. **Is pure computation separated from I/O where appropriate?** Can logic be tested without a real database/network?
16. **Are tests written against public interfaces?** Testing invariants, errors, and running shared contract tests across implementations?
17. **Do integration tests cover real infrastructure?** Are timeouts, partial failures, retries, idempotency, and transactions addressed?
18. **Is there risk of excessive objects or tiny calls?** Have RAM, cache, CPU, network, and database been measured?
19. **Does swapping implementations alter guarantees?** E.g., in-RAM vs. SQL, sync vs. async, ordering, or durability?
20. **Are patterns used just for names?** If a simple function solves the problem, are complex abstractions needed?

### Comparison Table of the Three Core Tools

| Tool | Question to answer | Example | Common mistake |
| --- | --- | --- | --- |
| **Encapsulation** | Who can change state and which rules must hold? | `Account.withdraw` keeps balance non-negative | Arbitrary setters, returning internal lists |
| **Polymorphism** | Which implementations follow one shared contract? | `Transport.send` across backends | Checking signatures only, ignoring error behavior |
| **Composition** | Which capabilities should be assembled independently? | `NotificationService` using `Formatter` + `Transport` | Too many tiny classes, unclear ownership |

### Lesson Summary

**Encapsulation** helps objects preserve invariants and separates representation from usage. **Polymorphism** lets software call through a shared interface and substitute implementations without rewriting orchestration algorithms — provided implementations honor the **behavioral contract**. **Composition** builds complex behavior from independently changeable components, avoiding inheritance used merely for code reuse.

These three principles do not operate in isolation. Practical object-oriented design combines **function contracts, type systems, invariants, testing, performance analysis, and handling I/O/concurrency errors**. When we get the boundary right between what is exposed and what can change, we build extensible software while preserving **correctness, consistency, and maintainability**.
