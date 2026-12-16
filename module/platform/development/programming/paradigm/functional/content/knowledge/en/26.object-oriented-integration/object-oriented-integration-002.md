# Pure Methods in an Object-Oriented Model

## Learning Objectives

**Object-Oriented Programming (OOP)** organizes programs around objects, data, and methods. **Functional Programming (FP)** emphasizes transformations that can be reasoned about from inputs, immutable data, and controlling side effects. These two ways of thinking are **not mutually exclusive**: an object can carry data and provide **pure methods** (*pure method*) to compute results without modifying observable state.

For example, an immutable `Cart` can provide `totalCents()` to compute the sum, `containsSku(sku)` to answer a query, or `add(item)` to **return a new cart**. These methods have a form familiar to OOP, while exhibiting valuable properties of FP: easy to test, composable, independent of I/O, and amenable to reasoning via laws over values.

After this lesson, learners can:

- Define **purity**, **determinism**, **side effects**, and **referential transparency** for instance methods.
- Distinguish **reading immutable data of `this`** from **reading mutable state or environmental resources**.
- Write pure query and pure transformation methods in Java classes, `record`s, and value objects.
- Understand why `final`, getters, constructors, `Collections.unmodifiableList`, and `record` **do not automatically guarantee deep immutability**.
- Separate **business decisions** from databases, clocks, RNGs, logging, and event publishing.
- Use explicit data or snapshots to unit-test rules without mocking I/O in the core.
- Analyze exceptions, overflow, aliasing, caching, concurrency, and performance impacts when applying functional style to OOP.
- Recognize when to keep managed mutation in outer layers instead of forcing every API to be immutable.

> Primary examples use **Java 17 or later**, with `record`, `List.copyOf`, and a standalone synthesis program. Theoretical sections apply more broadly to object-oriented languages such as C#, Kotlin, or TypeScript. The focus is on the **semantic model of methods**, not a rule that only `static` or `record` counts as functional programming.

## 1. Where Can OOP and FP Meet?

Consider two ways to model calculating an order total.

The object-oriented approach with a method:

```java
long total = cart.totalCents();
```

Written as a function taking data:

```java
long total = Pricing.totalCents(cart);
```

If both only read immutable data of `cart`, write no external state, and return the same result for identical inputs, then **both can be pure**. Syntax alone—`cart.method()` vs. `Pricing.method(cart)`—does not determine purity.

In OOP, objects typically bind **state** with **behavior**; in FP, functions express transformations from input values to output values. A hybrid design can use:

- Immutable **value objects** carrying data and calculations directly tied to that data.
- Pure **domain services** expressing rules that coordinate multiple values.
- **Application services / adapters** managing I/O and effectful operations.
- **Interfaces** defining responsibility boundaries without automatically guaranteeing pure implementations.

### 1.1. Two Versions of the Same Method

State-mutating version:

```java
final class MutableCounter {
    private int count;

    int incrementAndGet() {
        return ++count; // Mutates the object's state.
    }
}
```

Immutable version:

```java
record Counter(int count) {
    Counter incremented() {
        return new Counter(Math.addExact(count, 1));
    }
}
```

With `MutableCounter`, two calls on the same object can return two different values. With `Counter`, calling `incremented()` **does not modify the receiver**, instead creating a new value representing the next state:

```java
Counter before = new Counter(5);
Counter after = before.incremented();

before.count(); // 5
after.count();  // 6
```

Each model has its place; this lesson focuses on keeping **decisions and computations within an object model** as easy to reason about as pure functions.

## 2. What Makes a Method Pure?

Conceptually, a pure function has two foundational requirements:

1. **The result depends only on specified inputs**: if input values do not change, the computation yields the same result under the chosen observation criteria.
2. **No externally observable side effects**: does not mutate shared state, does not perform I/O writes, and does not depend on external interactions not represented in the inputs.

For an instance method:

```java
result = object.method(argument);
```

the receiving object `object` (the receiver, i.e., `this`) is also **an implicit input**. The full model is:

```text
method : (ReceiverState, Argument) → Result
```

If `ReceiverState` is an immutable value and the method only uses the provided parameters, we can reason about it just like an ordinary function.

### 2.1. Pure Example

```java
record Rectangle(long width, long height) {
    long area() {
        return Math.multiplyExact(width, height);
    }
}
```

For a given `Rectangle`, `area()` only reads `width` and `height` and mutates no external state. Provided dimensions are valid and multiplication does not overflow, the result is deterministic:

```java
Rectangle r = new Rectangle(3, 4);

r.area(); // 12
r.area(); // 12
```

`Math.multiplyExact` can throw `ArithmeticException` on overflowing inputs. That is **error behavior determined by the inputs**, distinct from results changing due to a clock or external mutation. When speaking of a **total function**, we also need a policy for overflowing/invalid inputs; see section 11.

### 2.2. An Impure Example That Looks Like a Calculation

```java
final class Order {
    private int quantity;

    int quantity() {
        return quantity;
    }

    void setQuantity(int quantity) {
        this.quantity = quantity;
    }
}
```

`quantity()` does not directly modify data, but its result depends on **mutable state of the receiver**:

```java
Order order = new Order();

order.setQuantity(2);
int first = order.quantity(); // 2

order.setQuantity(3);
int second = order.quantity(); // 3
```

Because the receiver changes between the two calls, you cannot arbitrarily substitute `order.quantity()` with a fixed value in every context. In the strict FP sense on a mutable object model, that is not a pure computation independent of state history.

**Subtle point:** reading `quantity` may be a *read-only query* in OOP terminology, but “not mutating state itself” is **not enough** to infer a “pure function” in the strong sense.

## 3. `this` Is an Implicit Input: Distinguishing Two Ways of Reading State

In an instance method, Java passes the receiver implicitly via `this`:

```java
record Price(long cents) {
    long plus(long extraCents) {
        return Math.addExact(this.cents, extraCents);
    }
}
```

Conceptually, this can be expressed as:

```text
plus : (Price, long) → long

plus(price, extra) = price.cents + extra
```

A computation is not less pure simply because it is written as `price.plus(100)`. What matters is **whether the receiver retains the same value across related observations**.

### 3.1. Immutable Receiver

```java
record Point(int x, int y) {
    Point translated(int dx, int dy) {
        return new Point(
            Math.addExact(x, dx),
            Math.addExact(y, dy)
        );
    }
}

Point origin = new Point(0, 0);
Point next = origin.translated(3, 4);

// origin is still Point(0, 0).
// next is Point(3, 4).
```

`translated` is a clearly typed transformation:

```text
(Point, dx, dy) → Point
```

It does not modify the receiver, does not mutate arguments, and requires no clock or environmental resource.

### 3.2. Mutable Receiver

```java
final class MutablePoint {
    private int x;
    private int y;

    MutablePoint(int x, int y) {
        this.x = x;
        this.y = y;
    }

    MutablePoint translateInPlace(int dx, int dy) {
        x += dx;
        y += dy;
        return this;
    }
}
```

`translateInPlace` mutates the receiver. It may suit a builder or ownership-controlled data structure, but it is not a pure method.

### 3.3. Two Calls on the Same Receiver Differ from Taking Two Snapshots

If a mutable object changes, treat its **state at the moment of the call** as part of the logical input. To test or compute independently of timing, convert to an **immutable snapshot** and pass that snapshot to the computation.

For example, an application has a mutable `InventoryRepository` and an immutable `InventorySnapshot` type. The decision “does the order have enough stock?” should read the retrieved snapshot, while fetching the snapshot from the database remains in the outer layer. You cannot call a repository to read the latest state and treat the entire call as pure just because the method does not write to the database.

## 4. Avoid Confusing `final` with Immutability

`final` in Java is a rule about **reassigning a variable or reference**, not an operation that makes every object immutable.

```java
final List<String> items = new ArrayList<>();
items.add("A"); // Valid.
```

You cannot assign `items = new ArrayList<>()` after it has received a value, yet you can still modify the list's contents.

Similarly:

```java
final class Basket {
    private final List<String> items;

    Basket(List<String> items) {
        this.items = items;
    }

    List<String> items() {
        return items;
    }
}
```

The class is `final` and the field is `final`, yet:

- The constructor retains the **same reference** passed by the caller.
- The caller can mutate the original list.
- The getter returns the mutable list for the caller to mutate.
- Subsequent aggregate calls may return different results.

### 4.1. Defensive Copying for Collections

```java
record Basket(List<String> items) {
    Basket {
        items = List.copyOf(items);
    }
}
```

`List.copyOf` (Java 10+) creates or reuses a list that **cannot be modified via the list API**, while also rejecting `null` elements. It prevents the caller from modifying the captured list structure.

However:

```java
record Note(StringBuilder text) {}

List<Note> notes = List.of(new Note(new StringBuilder("A")));
List<Note> copied = List.copyOf(notes);

notes.get(0).text().append("B");

// copied also references the Note containing the mutated StringBuilder.
```

`List.copyOf` is only a **shallow copy**. If elements contain mutable objects, deep immutability is still not achieved. Use immutable value objects at every layer or a dedicated copying/ownership strategy.

### 4.2. `Collections.unmodifiableList` Is a View, Not a Snapshot

```java
List<String> source = new ArrayList<>();
source.add("A");

List<String> view =
    Collections.unmodifiableList(source);

source.add("B");

System.out.println(view); // [A, B]
```

`unmodifiableList` prevents modification **through the `view` reference**, but `source` can still be modified and change the contents observed by `view`. Therefore, if you need a value object stable over time, distinguish an **unmodifiable view** from an **immutable snapshot**.

## 5. `record` Helps Model Value Objects, but Does Not Guarantee Purity

Java `record` is suited for data with named components, compiler-generated accessors, `equals`, `hashCode`, and `toString`.

```java
record Money(long cents, String currency) {
    Money {
        Objects.requireNonNull(currency, "currency");
        if (cents < 0 || currency.isBlank()) {
            throw new IllegalArgumentException("Invalid money value");
        }
    }

    Money plus(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException("Different currencies");
        }

        return new Money(
            Math.addExact(cents, other.cents()),
            currency
        );
    }
}
```

In this example, `Money` has two immutable components: `long` and `String`. The `plus` method reads inputs, checks the currency, and creates a new `Money`, modifying neither the receiver nor `other`.

This is a **value object** in the modeling sense: the value is determined by its components rather than a database ID or object reference.

### 5.1. Value Equality Differs from Identity Equality

```java
Money a = new Money(1_000L, "VND");
Money b = new Money(1_000L, "VND");

a.equals(b); // true
a == b;      // false: two separately created objects.
```

`record` generates `equals` based on its components. Pure methods are usually easier to reason about when working with **values** rather than relying on `==` or object identity.

There is no requirement that every pure method return the **same reference** across calls. `a.plus(b)` can create distinct objects with equal contents; that is an allocation decision, not evidence of impurity.

### 5.2. Invariants Live in Constructors/Factories

```java
new Money(-1L, "VND"); // IllegalArgumentException.
```

A record does not automatically reject negative values; that rule is enforced by the **compact constructor**. If invalid input is a common business scenario that needs user-facing feedback, consider a factory returning `Result<Money, MoneyError>` rather than only throwing exceptions.

Immutability and data validity **are two related yet independent requirements**.

### 5.3. Do Not Arbitrarily Use `double` for Money

`double` represents real numbers in finite binary floating-point, which can round inaccurately for decimal fractions. The example above uses `long cents` to work in the smallest unit per the illustrative policy.

This still requires handling **overflow** and specifying currency, rounding rules, and unit conversions. An immutable value object cannot by itself make domain-incorrect arithmetic right.

## 6. Three Categories of Methods in an Object-Oriented Model

A practical classification:

| Method type | Example | Can be pure? | Reason |
| --- | --- | --- | --- |
| Query on value object | `line.totalCents()` | Yes | Reads immutable data, returns value |
| Transformation returning new object | `cart.add(item)` | Yes | Does not modify receiver |
| Pure domain service | `pricing.quote(cart, policy)` | Yes | Depends only on inputs, if policy is immutable |
| Mutator on object | `cart.addInPlace(item)` | Not in the strong sense | Modifies receiver |
| Query reading mutable state | `account.currentBalance()` | Depends on state history | Result changes with mutations |
| Repository query | `repository.findById(id)` | Typically no | Reads I/O and changing database |
| Clock / random | `clock.instant()`, `random.nextInt()` | Typically no | Depends on environment state |
| Logging / messaging | `logger.info(...)`, `publisher.send(...)` | No | Observable side effect |

Rows in the table classify **behavior**, not names. A method named `calculate` can still write to a database; conversely, a method named `withAddress` can be a pure transformation if it returns a new snapshot.

### 6.1. Pure Queries Are Not Just Getters

```java
record Temperature(double celsius) {
    double fahrenheit() {
        return celsius * 9.0 / 5.0 + 32.0;
    }
}
```

`fahrenheit()` is a derived computation, not merely returning a field. For a given `Temperature`, the result is determined by `celsius`.

### 6.2. Both Instance Methods and Static Methods Can Be Pure

```java
record Box(long width, long height) {
    long area() {
        return Math.multiplyExact(width, height);
    }
}

final class Geometry {
    static long area(Box box) {
        return Math.multiplyExact(box.width(), box.height());
    }
}
```

Both APIs can express the same logic. Choosing where to place a method should be based on **domain cohesion** (*cohesion*) and responsibility ownership, not a rule that “only static is FP.”

## 7. Transformation Methods Return New Objects Instead of Mutating the Receiver

Consider a shopping cart:

```java
record LineItem(String sku, long unitPriceCents, int quantity) {
    LineItem {
        Objects.requireNonNull(sku, "sku");

        if (sku.isBlank() || unitPriceCents < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid line item");
        }
    }

    long totalCents() {
        return Math.multiplyExact(unitPriceCents, quantity);
    }
}
```

An immutable cart:

```java
record Cart(List<LineItem> items) {
    Cart {
        items = List.copyOf(items);
    }

    Cart added(LineItem item) {
        Objects.requireNonNull(item, "item");

        List<LineItem> next = new ArrayList<>(items);
        next.add(item);

        return new Cart(next);
    }

    long totalCents() {
        long total = 0L;

        for (LineItem item : items) {
            total = Math.addExact(total, item.totalCents());
        }

        return total;
    }
}
```

Here:

- `Cart.added` returns a **new** `Cart`, keeping the old cart unchanged.
- `Cart.totalCents` computes the value from the immutable list and immutable line items.
- The `next` list is mutated **only locally within the method body**; it does not exist outside before being copied into the new `Cart`.
- The computation does not call a database, clock, logger, or modify any shared state.

### 7.1. Observational Example

```java
Cart empty = new Cart(List.of());

LineItem book =
    new LineItem("BOOK", 15_000L, 2);

Cart updated = empty.added(book);

empty.items().size();    // 0
updated.items().size();  // 1

empty.totalCents();      // 0
updated.totalCents();    // 30_000
```

What matters is not the number of objects allocated, but that **each state is represented by a value that can be inspected independently**.

### 7.2. Not Every “Change” Needs a Setter

In an immutable model:

```java
Cart next = cart.added(item);
```

is a **value evolution**. If the system needs to save the new version to the database, the outer layer performs:

```java
repository.save(next);
```

Calling `save` is an effect; `added` can be pure. Separating these two allows testing item-addition rules without starting a database.

### 7.3. Naming Announces Intent

- `withEmail(newEmail)` typically suggests returning a copy with a new email.
- `emailChangedTo(newEmail)` expresses a domain transformation.
- `setEmail(newEmail)` typically suggests mutation.
- `addInPlace(item)` explicitly states modifying the receiver.
- `added(item)` or `plus(item)` can suggest creating a new value.

These are **conventions**, not language rules. Readers must still check the implementation and contract of the data type.

## 8. Does Local Mutation Inside a Method Break Purity?

An over-stated rule is “a pure method must not contain any assignment.” In reality, what must be avoided are **externally observable side effects**, not every modification of a local variable.

```java
static long sumValues(List<Integer> values) {
    long sum = 0L;

    for (Integer value : values) {
        sum = Math.addExact(sum, value);
    }

    return sum;
}
```

The variable `sum` changes during calculation, but no external reference observes the intermediate steps. Provided `values` is not concurrently mutated and contains no nulls, the result depends solely on the input contents.

### 8.1. A Local Builder Can Be a Pure Implementation Detail

```java
static List<String> normalized(List<String> inputs) {
    List<String> result = new ArrayList<>();

    for (String value : inputs) {
        result.add(value.trim().toLowerCase(Locale.ROOT));
    }

    return List.copyOf(result);
}
```

`result.add` is local mutation; the caller only sees an immutable result list and the input is not modified.

**Necessary conditions:** do not leak `result` before completion, do not share it with another thread during processing, and published elements must also be stable per contract.

### 8.2. Mutation Can Leak Through Aliases

```java
static List<String> brokenAppend(
    List<String> input,
    String value
) {
    input.add(value);
    return input;
}
```

Although `input` is a local parameter, it **references the caller's list**, so `add` is an observable side effect. A local variable differs from **an object confined to local scope**. Potential aliasing is what must be analyzed.

### 8.3. Internal Optimization or External Immutability?

When processing very large datasets, carefully managed local mutation (like a `Collector`'s accumulator) can be a reasonable approach. What matters is that **ownership boundaries, object lifecycles, tests, and return contracts** allow callers to reason as if calling a pure transformation.

## 9. Referential Transparency: Can a Call Be Replaced by Its Result?

**Referential transparency** is often stated as: an expression can be replaced by its value without changing the program's observable behavior within the model under consideration.

Example:

```java
record Circle(int radius) {
    long diameter() {
        return Math.multiplyExact(radius, 2L);
    }
}
```

With `Circle c = new Circle(4)`, within the pure model:

```java
long a = c.diameter() + c.diameter();
```

has the same value result as:

```java
long d = c.diameter();
long b = d + d;
```

This substitution is valid because no effects or mutable state affect `diameter()`.

### 9.1. Counterexample: Reading a Clock

```java
final class LiveClockView {
    long currentMillis() {
        return System.currentTimeMillis();
    }
}
```

Two calls to `currentMillis()` can return different values, and you cannot arbitrarily store one result and reuse it in place of every reading under a “current time” contract.

### 9.2. Counterexample: Random Numbers

```java
final class Dice {
    private final Random random = new Random();

    int roll() {
        return random.nextInt(1, 7); // Java 17+.
    }
}
```

Each call depends on the random generator's state and also mutates that state. Treating `Dice.roll()` as a pure function leads to incorrect reasoning.

### 9.3. Counterexample: Database Queries

```java
Optional<Customer> findById(String id) {
    return repository.findById(id);
}
```

The result can change when the database is updated, not to mention I/O queries can fail. Even though the method is named `findById` and has no setter, it still reads environmental state.

### 9.4. At What Level Is It Observable?

A method can return a new object with the same value:

```java
record Key(String value) {}

Key key = new Key("A");

Key copy = new Key(key.value());

key.equals(copy); // true
key == copy;      // false
```

If the system observes `==`, identity hash codes, or synchronization locks, two new values are not equivalent in every aspect. When applying FP laws, define **value** comparison criteria and avoid letting domain logic accidentally depend on object identity.

## 10. Turning Implicit Dependencies into Explicit Parameters

Many methods look like computations yet depend on the clock or global configuration:

```java
boolean isExpired() {
    return Instant.now().isAfter(expiresAt);
}
```

Even if `expiresAt` is immutable, the result still changes with time. We can turn the current time into an input:

```java
record License(Instant expiresAt) {
    License {
        Objects.requireNonNull(expiresAt, "expiresAt");
    }

    boolean isExpiredAt(Instant now) {
        Objects.requireNonNull(now, "now");
        return now.isAfter(expiresAt);
    }
}
```

The new method depends only on `License` and `now`:

```java
License license = new License(
    Instant.parse("2030-01-01T00:00:00Z")
);

boolean expired = license.isExpiredAt(
    Instant.parse("2030-01-02T00:00:00Z")
);

// true
```

### 10.1. Outer Layer Reads the Clock

```java
final class LicenseApplicationService {
    private final Clock clock;

    LicenseApplicationService(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    boolean isCurrentlyExpired(License license) {
        Instant now = clock.instant();
        return license.isExpiredAt(now);
    }
}
```

`License.isExpiredAt` is the pure decision core; `isCurrentlyExpired` is **impure** because it reads `clock.instant()`. Injecting `Clock` makes testing the outer layer easier, but **dependency injection does not turn reading the time into a pure function**.

### 10.2. Similarly for Locale, Timezone, and Configuration

Calls to `Locale.getDefault()`, `ZoneId.systemDefault()`, `System.getProperty(...)`, or reading environment variables are **implicit dependencies**.

To create deterministic transformations, pass configuration explicitly:

```java
String normalized(
    String text,
    Locale locale
) {
    return text.toLowerCase(locale);
}
```

If business rules want the behavior to be independent of the user's locale, use `Locale.ROOT` when appropriate. Choosing “which locale” still needs to be decided by product requirements and language context.

## 11. Total Functions, Exceptions, and Overflow: Purity Alone Is Not Enough for Business Correctness

A method can have **no side effects** yet fail to define a result for all values from a business perspective.

```java
static int divide(int a, int b) {
    return a / b;
}
```

If `b == 0`, Java throws `ArithmeticException`. This is deterministic behavior for the same input, but not a function returning `int` successfully for every pair `(a,b)`.

### 11.1. Designing Typed Results for Valid Failures

If division by zero is an input error that needs to be expressed:

```java
sealed interface Division
    permits Quotient, DivideByZero {}

record Quotient(int value) implements Division {}

record DivideByZero() implements Division {}

static Division safeDivide(int a, int b) {
    if (b == 0) return new DivideByZero();

    return new Quotient(a / b);
}
```

Note: for `int`, `Integer.MIN_VALUE / -1` in Java overflows according to integer division rules without automatically throwing `ArithmeticException`. If the business domain forbids overflow, check or use overflow-detecting arithmetic rather than only handling `b == 0`.

### 11.2. `Optional` and `Result` Express Two Different Things

```java
Optional<Customer> found = repository.findById(id);
```

If not found is a valid normal case, `Optional.empty()` may suffice. If you need to distinguish `NotFound`, `InvalidId`, and `StorageUnavailable`, a sealed result or `Result<T, E>` carrying specific errors is more appropriate.

Pure business decision functions can return **a typed data variant** instead of throwing exceptions for expected errors. However, there is no requirement that every Java program must roll its own Result/Monad; the choice depends on error importance and existing APIs.

### 11.3. Value Object Invariants Shrink the Invalid Input Domain

```java
record Quantity(int value) {
    Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
    }
}
```

Once a `Quantity` is successfully constructed, methods on that value can rely on the invariant `value > 0`. At the boundary receiving user input, a validation factory with typed errors is useful if messages must be displayed instead of letting exceptions propagate to the UI.

## 12. Pure Methods in Entities, Aggregates, and Value Objects

In object-oriented design, we often distinguish:

- **Entity**: has domain identity (`orderId`, `customerId`) and a lifecycle.
- **Value object**: identified by the contents of its components.
- **Aggregate**: groups data and rules to protect invariants and consistency of a business boundary.

Pure methods can appear in **all three**, though state management differs.

### 12.1. Immutable Value Objects

```java
record Address(String street, String city) {
    Address {
        Objects.requireNonNull(street);
        Objects.requireNonNull(city);
    }

    Address withCity(String newCity) {
        return new Address(street, newCity);
    }
}
```

`withCity` returns a new value, leaving the receiver unchanged.

### 12.2. Entities Can Still Provide Pure Queries on Snapshots

```java
record OrderSnapshot(
    String orderId,
    List<LineItem> items
) {
    OrderSnapshot {
        Objects.requireNonNull(orderId);
        items = List.copyOf(items);
    }

    long totalCents() {
        return items.stream()
            .mapToLong(LineItem::totalCents)
            .reduce(0L, Math::addExact);
    }
}
```

`OrderSnapshot` has `orderId` carrying domain identity, yet when represented as an immutable snapshot, `totalCents` can still be pure.

**Do not confuse domain identity with object identity:** two snapshots with the same `orderId` but different data can be two versions of the same entity, not the same *value*.

### 12.3. Aggregates Can Evolve via State-Transition Functions

One approach is allowing an aggregate to accept a command and return **new state + events described as data**, without directly saving to a DB or publishing to an event broker.

```text
decide : (State, Command, ContextData)
      → Result<(NewState, List<DomainEvent>), DomainError>
```

That is a **modeling option**, not a mandatory OOP/DDD rule. If a system already uses mutable aggregates protected by transactions, you can place **pure policy calculations** inside or alongside the aggregate rather than immediately rewriting the entire architecture.

## 13. Functional Core – Imperative Shell in an OOP Application

A well-integrated design typically has two layers of responsibility:

- **Functional core:** receives values, computes decisions, and returns typed results without causing I/O.
- **Imperative shell:** receives requests, reads DB/clock, calls services, persists data, publishes events, and reports infrastructure errors.

Diagram:

```mermaid
flowchart TD
    A["HTTP / CLI / Job"] --> B["Application Service"]
    B --> C["Repository / Clock / Gateway"]
    C --> D["Data snapshot"]
    D --> E["Pure domain methods"]
    E --> F["Decision / New State / Intent"]
    F --> B
    B --> G["Persist / Send / Display"]
```

### 13.1. Distinguishing Domain Methods and Application Services

A domain method:

```java
static boolean hasEnoughCredit(
    long availableCents,
    long requiredCents
) {
    return availableCents >= requiredCents;
}
```

This is a pure comparison of two already-obtained values. An application service can do:

```java
boolean mayCheckout(String accountId, Cart cart) {
    long available = creditGateway.currentCredit(accountId);
    return hasEnoughCredit(
        available,
        cart.totalCents()
    );
}
```

Calling `currentCredit` is I/O / state reading, so `mayCheckout` is impure even though it calls a pure domain method.

### 13.2. Interfaces Do Not Turn I/O into Pure Functions

```java
interface CreditGateway {
    long currentCredit(String accountId);
}
```

Injecting `CreditGateway` allows swapping adapters in tests, yet the contract still describes **reading current state**, which can change over time and can fail.

Conversely:

```java
record CreditSnapshot(
    String accountId,
    long availableCents
) {}
```

is immutable data that can be fed into a pure computation. Do not equate **dependency inversion** with **referential transparency**.

### 13.3. Do Not Commit Simply Because a Pure Decision Returned “Allowed”

A decision based on a snapshot can become **stale** before commit (TOCTOU: time-of-check/time-of-use). Under concurrent transactions, the outer layer still needs transactions, optimistic locking, uniqueness, idempotency, or re-verification as required.

Purity makes decisions **easy to test**, but **does not replace data consistency guarantees**.

## 14. Composing Multiple Pure Methods

Pure methods can be chained without tracking mutated state between steps.

```java
record TextValue(String value) {
    TextValue {
        Objects.requireNonNull(value, "value");
    }

    TextValue trimmed() {
        return new TextValue(value.trim());
    }

    TextValue uppercased() {
        return new TextValue(value.toUpperCase(Locale.ROOT));
    }

    boolean isBlank() {
        return value.isBlank();
    }
}
```

Example:

```java
TextValue source = new TextValue("  java fp  ");

TextValue result = source
    .trimmed()
    .uppercased();

// source.value() = "  java fp  "
// result.value() = "JAVA FP"
```

Each transformation creates a new value object; `source` does not change.

### 14.1. Writing with Streams and Method References

```java
List<String> names = List.of(" An ", " Bình ", " Chi ");

List<String> normalized = names.stream()
    .map(String::trim)
    .map(s -> s.toUpperCase(Locale.ROOT))
    .toList();

// ["AN", "BÌNH", "CHI"]
```

`String::trim` is an unbound instance method reference. Because `String` is immutable and both mappers write no state, the pipeline is easy to reason about at the data-transformation level.

### 14.2. Not Every Method Reference in a Stream Is Pure

```java
List<String> audit = new ArrayList<>();

names.stream()
    .peek(audit::add)
    .toList();
```

`audit::add` has the effect of mutating an external list. Moreover, Stream pipelines can optimize, short-circuit, or execute in parallel; relying on side effects in `peek` for business logic is a mistake.

Do not pick `map`, `flatMap`, `Optional.map`, or `forEach` just because the syntax looks “functional.” **Purity belongs to callback behavior and data boundaries**, not API names.

### 14.3. Predicates and Pure Query Methods

```java
record Product(String sku, boolean active) {}

List<Product> products = List.of(
    new Product("A", true),
    new Product("B", false)
);

List<Product> available = products.stream()
    .filter(Product::active)
    .toList();
```

`Product::active` is a query on an immutable record. `filter` can use it as a `Predicate<Product>` to select data without mutating source elements.

## 15. Designing Methods with Laws: Identity, Composition, Non-Interference

Pure transformations form the basis for algebraic rewrites.

### 15.1. Identity

With an identity function `id(x) = x`:

```text
f(id(x)) = f(x)
id(f(x)) = f(x)
```

In Java:

```java
Function<TextValue, TextValue> id =
    Function.identity();

Function<TextValue, TextValue> trim =
    TextValue::trimmed;

TextValue a = trim.apply(new TextValue(" A "));
TextValue b = trim.compose(id).apply(new TextValue(" A "));

a.equals(b); // true
```

`compose` on `Function` describes applying `id` before `trim`. Two calls create objects that may differ under `==` yet are equal by content.

### 15.2. Composition

With pure `f` and `g`:

```text
map(g, map(f, xs)) ≈ map(g ∘ f, xs)
```

Example:

```java
Function<String, String> trim = String::trim;
Function<String, String> upper =
    s -> s.toUpperCase(Locale.ROOT);

List<String> twoPasses = names.stream()
    .map(trim)
    .map(upper)
    .toList();

List<String> oneComposition = names.stream()
    .map(trim.andThen(upper))
    .toList();

twoPasses.equals(oneComposition); // true
```

Equality holds at the **result value** level, given the same data and pure callbacks. If callbacks log or call a service, the two pipelines can differ in execution order/points when optimized or run in parallel.

### 15.3. Non-Interference

A mapper or predicate using the same source collection must not modify that collection while the Stream is traversing it:

```java
// Do not do this:
// names.stream().map(s -> {
//     names.add("extra");
//     return s.trim();
// }).toList();
```

Modifying the source during traversal can throw `ConcurrentModificationException` or produce undefined results per contract. Pure methods on immutable elements avoid one category of this risk.

## 16. Caching and Memoization: Does Optimization Break Purity?

An expensive calculation method might want to cache its result:

```java
final class CachedReport {
    private final List<Integer> data;
    private Long cachedTotal;

    CachedReport(List<Integer> data) {
        this.data = List.copyOf(data);
    }

    long total() {
        if (cachedTotal == null) {
            long sum = 0;
            for (int n : data) {
                sum = Math.addExact(sum, n);
            }
            cachedTotal = sum;
        }
        return cachedTotal;
    }
}
```

In terms of **return values in a single-threaded context with immutable data**, two calls to `total()` can yield the same result. However, the implementation contains **internal mutation** on `cachedTotal`. This raises important questions:

- Can the mutation be observed via reflection, profiling, or other access paths?
- Could multiple threads call `total()` concurrently and create a race?
- If computation throws an exception on the first call, does the cache remain in a consistent state?
- Are computation cost and timing part of the contract?
- Is a snapshot needed when inputs contain mutable objects?

### 16.1. Distinguishing Observably Pure APIs from Strictly Pure Implementations

A **properly managed** cached implementation can preserve function results and appear to callers as a pure query within a defined domain and conditions. However, do not conclude that **every mutable cache is pure**: it introduces internal state and concurrency constraints.

### 16.2. Safer Optimization Options

- **Precompute** in the constructor when data and cost allow.
- Use **synchronized memoization** and ensure intermediate state is never exposed.
- Use immutable data + an outer-layer cache with explicit lifecycle policies.
- Accept recomputation when the calculation is cheap, favoring simplicity and testability.

Performance must be measured on real workloads. Allocating new objects is not automatically too expensive, and caching is not automatically a worthwhile optimization.

## 17. Pure Methods and Concurrency Safety

With safely shared immutable data, multiple threads can call the same pure method without writing shared state.

```java
record PriceList(List<Long> cents) {
    PriceList {
        cents = List.copyOf(cents);
    }

    long sum() {
        long total = 0L;
        for (Long value : cents) {
            total = Math.addExact(total, value);
        }
        return total;
    }
}
```

If `PriceList` is validly constructed and `Long` values are immutable, `sum()` needs no locks to protect its own internal state during computation.

### 17.1. Immutability May Not Solve Every Concurrency Issue

An immutable object built from mutable objects can still contain aliases to data that changes later, e.g., `record Config(Map<...>)` without copying the data.

Furthermore, **passing objects across threads** must obey Java's publication and memory model rules (*safe publication*). Records have final fields supporting safe publication, but they do not fix issues with mutable state referenced inside.

### 17.2. A Pure Core Does Not Automatically Make I/O Safe

```java
void commit(CheckoutDecision decision) {
    paymentGateway.charge(decision);
}
```

The gateway call still needs handling for retries, idempotency, concurrency, timeouts, and errors. Even when `decision` is created purely, executing it must follow the external system's mechanisms.

### 17.3. Mutable Aggregates Can Use Snapshots for Calculations

In systems with existing mutable aggregates, a full rewrite is not strictly necessary:

```text
MutableAggregate
    └── snapshot() → ImmutableState
                           ↓
                    pureDecision(state, command)
                           ↓
                    ProposedNewState + Event
                           ↓
                transaction/commit in outer layer
```

The critical condition is that the snapshot must be **consistent at the time of capture**. If fields are read while another thread is mutating them, the snapshot data may not represent a valid state. Locking, versioning, or transactions are needed in the outer layer when appropriate.

## 18. Trade-offs of Bringing Functional Style into OOP

A good hybrid design does not force every object into an immutable record or require every change to copy the entire data graph.

| Goal | Benefit of pure methods | Cost / consideration |
| --- | --- | --- |
| Testing | No need to mock DB/clock for core | Environmental inputs must be extracted first |
| Reasoning | Results depend on values, minimal hidden state | Must define invariants and contracts |
| Concurrency | Fewer races from shared mutable state | Depends on nested data, object publication, and I/O |
| Refactoring | Easy to compose or move calculations | New objects may increase allocations |
| Persistence | Can persist snapshots/new state | ORM/entity lifecycles and transactions need adapters |
| Performance | Local mutation can still optimize | Persistent structures/caches have their own costs |
| Domain model | Rules stay close to relevant data | Do not cram all business logic into one class |
| External integration | Clear effect boundaries | Requires orchestration, error, retry, and commit code |

### 18.1. When Is Keeping Mutable Objects Reasonable?

- Temporary buffers during parsing or data collection with clear ownership.
- A builder not yet published externally.
- A mutable aggregate protected by transactions with pure decision methods separated out.
- High-performance structures with short lifecycles and transparent concurrency contracts.

What should be avoided is not **all assignments**, but **hidden/shared state that makes business outcomes hard to verify**.

### 18.2. Avoid Forcing Models into “Anemic Objects” or “God Objects”

If every method is just a getter and all business rules are dumped into a giant service, OOP loses the benefit of **encapsulating invariants**. Conversely, if an entity directly calls dozens of repositories and gateways in every method, the business core becomes overly dependent on infrastructure.

A balanced direction:

- Value objects hold invariants and calculations belonging to that value itself.
- Pure domain services coordinate multiple values when rules do not belong to a single object.
- Application services orchestrate I/O and transactions.
- Adapters execute infrastructure details.

## 19. Complete Java 17+ Program: Shopping Cart and Checkout Decision

The following program illustrates an OOP model containing **pure methods** and a pure decision-orchestration function. Save the entire snippet in `PureMethodsDemo.java` and compile with JDK 17+.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class PureMethodsDemo {

    record LineItem(
        String sku,
        long unitPriceCents,
        int quantity
    ) {
        LineItem {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank()) {
                throw new IllegalArgumentException("Blank SKU");
            }
            if (unitPriceCents < 0 || quantity <= 0) {
                throw new IllegalArgumentException(
                    "Invalid price or quantity"
                );
            }
        }

        long totalCents() {
            return Math.multiplyExact(
                unitPriceCents, quantity
            );
        }
    }

    record Cart(List<LineItem> items) {
        Cart {
            items = List.copyOf(items);
        }

        Cart added(LineItem item) {
            Objects.requireNonNull(item, "item");

            List<LineItem> next = new ArrayList<>(items);
            next.add(item);

            return new Cart(next);
        }

        boolean containsSku(String sku) {
            Objects.requireNonNull(sku, "sku");

            return items.stream()
                .anyMatch(item -> item.sku().equals(sku));
        }

        long totalCents() {
            long sum = 0L;
            for (LineItem item : items) {
                sum = Math.addExact(
                    sum, item.totalCents()
                );
            }
            return sum;
        }
    }

    record Customer(String id, boolean member) {
        Customer {
            Objects.requireNonNull(id, "id");
            if (id.isBlank()) {
                throw new IllegalArgumentException(
                    "Blank id"
                );
            }
        }
    }

    record DiscountPolicy(int percent) {
        DiscountPolicy {
            if (percent < 0 || percent > 100) {
                throw new IllegalArgumentException(
                    "Percent must be between 0 and 100"
                );
            }
        }

        long discountCents(long totalCents) {
            if (totalCents < 0) {
                throw new IllegalArgumentException(
                    "Negative total"
                );
            }

            // Round down using integer division.
            // For very large numbers, Math.multiplyExact throws overflow.
            return Math.multiplyExact(
                totalCents, percent
            ) / 100L;
        }
    }

    record Quote(
        long beforeDiscountCents,
        long discountCents,
        long payableCents
    ) {}

    sealed interface CheckoutDecision
        permits Accepted, Refused {}

    record Accepted(Quote quote)
        implements CheckoutDecision {}

    record Refused(String reason)
        implements CheckoutDecision {}

    static Quote quote(
        Cart cart,
        Customer customer,
        DiscountPolicy policy
    ) {
        Objects.requireNonNull(cart, "cart");
        Objects.requireNonNull(customer, "customer");
        Objects.requireNonNull(policy, "policy");

        long before = cart.totalCents();

        long discount = customer.member()
            ? policy.discountCents(before)
            : 0L;

        long payable = Math.subtractExact(
            before, discount
        );

        return new Quote(before, discount, payable);
    }

    static CheckoutDecision decideCheckout(
        Cart cart,
        Customer customer,
        DiscountPolicy policy,
        long availableCreditCents
    ) {
        if (availableCreditCents < 0) {
            return new Refused("Invalid balance");
        }

        if (cart.items().isEmpty()) {
            return new Refused("Empty cart");
        }

        Quote q = quote(cart, customer, policy);

        if (q.payableCents() > availableCreditCents) {
            return new Refused("Insufficient balance");
        }

        return new Accepted(q);
    }

    static void check(
        boolean condition,
        String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Cart empty = new Cart(List.of());

        LineItem book = new LineItem(
            "BOOK", 15_000L, 2
        );
        LineItem pen = new LineItem(
            "PEN", 20_000L, 1
        );

        // Create new values, keeping the old cart unchanged.
        Cart oneItem = empty.added(book);
        Cart cart = oneItem.added(pen);

        check(empty.items().isEmpty(),
            "Original cart must not be modified");

        check(oneItem.totalCents() == 30_000L,
            "Wrong single-line total");
        check(cart.totalCents() == 50_000L,
            "Wrong cart total");
        check(cart.containsSku("BOOK"),
            "Missing SKU BOOK");

        Customer member = new Customer("u-1", true);
        DiscountPolicy policy = new DiscountPolicy(10);

        Quote q = quote(cart, member, policy);

        check(q.beforeDiscountCents() == 50_000L,
            "Wrong amount before discount");
        check(q.discountCents() == 5_000L,
            "Wrong discount");
        check(q.payableCents() == 45_000L,
            "Wrong payable amount");

        // Same inputs yield equal value objects.
        check(q.equals(quote(cart, member, policy)),
            "Quote must have deterministic result");

        CheckoutDecision accepted = decideCheckout(
            cart, member, policy, 45_000L
        );

        CheckoutDecision refused = decideCheckout(
            cart, member, policy, 40_000L
        );

        check(accepted instanceof Accepted,
            "Sufficient credit must be accepted");
        check(refused instanceof Refused,
            "Insufficient credit must be refused");

        // I/O resides only in this outer layer.
        System.out.println(q);
        System.out.println(accepted);
        System.out.println(refused);
        System.out.println("Old cart: " + empty.items());
    }
}
```

Representative output:

```text
Quote[beforeDiscountCents=50000, discountCents=5000, payableCents=45000]
Accepted[quote=Quote[beforeDiscountCents=50000, discountCents=5000, payableCents=45000]]
Refused[reason=Insufficient balance]
Old cart: []
```

### 19.1. Purity Analysis of the Methods

| Method | Result | Property |
| --- | --- | --- |
| `LineItem.totalCents()` | `long` | Reads immutable fields and uses deterministic arithmetic |
| `Cart.added(item)` | new `Cart` | Does not modify receiver or item |
| `Cart.containsSku(sku)` | `boolean` | Query on list snapshot |
| `Cart.totalCents()` | `long` | Computes only over line items |
| `DiscountPolicy.discountCents(total)` | `long` | Pricing policy with explicit parameter |
| `quote(cart, customer, policy)` | `Quote` | Coordinates immutable values |
| `decideCheckout(..., availableCreditCents)` | `CheckoutDecision` | Decision based on passed balance snapshot |
| `main` | `void` | Runs checks and prints to console; has effects |

The methods above can throw exceptions on invalid inputs or numeric overflow per defined conditions. Within the domain of valid values, they neither read nor modify external resources.

### 19.2. Why Is `availableCreditCents` a Parameter?

In a real application, balance must be fetched from a repository/gateway and can change at any time. By passing its snapshot into `decideCheckout`, we separate:

```text
Fetch current balance (I/O)
          ↓
availableCreditCents
          ↓
decideCheckout(...)  (pure)
          ↓
Accepted | Refused
          ↓
Re-check / record transaction / deduct balance (I/O)
```

The program does **not** perform a payment transaction itself; it only expresses the decision. If an order is accepted, the outer layer still needs consistency mechanisms and idempotency to avoid double-charging or acting on stale snapshots.

### 19.3. Intentional Limitations of the Example

- Discounts are computed using **integer percentages** and integer division (rounding down). Real commercial contracts need explicit rounding rules.
- `Math.multiplyExact` and `Math.addExact` throw exceptions when exceeding `long` range; real systems may need value caps or `BigDecimal`.
- `LineItem` does not check for duplicate SKUs across lines. That is a domain decision: keep separate lines or merge items.
- `Quote` has no currency code; multi-currency applications require a stricter `Money` value object.
- `Accepted` in the example only means **eligible based on the input balance**, not that a bank has successfully processed payment.
- The example has no database/HTTP, so it does not replace integration and transaction tests.

## 20. Testing Pure Methods by Examples and Properties

Pure methods are easy to test because we only need to **construct input data and compare results**, without initializing infrastructure for the core.

### 20.1. Testing Calculations on Value Objects

```java
LineItem item = new LineItem("A", 1_000L, 3);

check(item.totalCents() == 3_000L,
    "Wrong line item total");
```

The test needs no mock `Clock` or `Database` because the method does not use them.

### 20.2. Verifying Non-Modification of Receiver

```java
Cart original = new Cart(List.of());
Cart updated = original.added(
    new LineItem("A", 2_000L, 1)
);

check(original.items().isEmpty(),
    "original was modified");
check(updated.items().size() == 1,
    "updated must have one item");
```

When the model uses immutable values, this form of testing verifies **non-interference**.

### 20.3. Verifying Determinism

```java
Quote first = quote(cart, customer, policy);
Quote second = quote(cart, customer, policy);

check(first.equals(second),
    "Same inputs must produce same quote");
```

`equals` comparison suits value records. `first == second` does not need to be true, because the calculation can allocate two separate objects.

### 20.4. Testing the Total Sum Property

For carts and line items whose values lie within the non-overflowing range:

```text
total(cart.added(item))
    =
total(cart) + item.totalCents()
```

Property-based testing can generate many datasets and verify this property. Constrain the domain to avoid overflow or define expected exceptions when overflowing.

### 20.5. Boundary and Error Testing

Cases to include:

| Case | Expectation |
| --- | --- |
| Empty cart | `totalCents() == 0`; checkout refuses |
| Line item with quantity = 0 | Constructor rejects |
| Negative price | Constructor rejects |
| Null/blank SKU | Constructor rejects |
| Sum exceeds `long` | `Math.*Exact` addition/multiplication reports overflow |
| Non-member customer | Does not receive member discount policy |
| Balance equals payable amount | Eligible per `>=` rule |
| Balance short by one cent | Refused |
| Input list modified after creating Cart | Cart unchanged thanks to `List.copyOf` |
| Calling `quote` multiple times on same input | Results equal by value |

### 20.6. Where Are Mocks Still Needed?

When testing an `ApplicationService` that calls `Repository`/`Clock`/`Gateway`, fakes or mocks can be used to control I/O. But do not drag infrastructure dependencies into tests of pure value objects just because the codebase is organized using OOP.

**Sensible test structure:** many unit tests for pure rules, several integration tests for adapters and real transaction/execution scenarios.

## 21. Common Misconceptions

1. **“Instance methods are never pure because of `this`.”** False. `this` can be understood as an implicit immutable input.
2. **“Only `static` methods are pure functions.”** False. Queries/transformations on immutable value objects are still pure.
3. **“A getter without a setter is pure.”** Not necessarily. It may read mutable state, global config, or a mutable nested object.
4. **“A `final` class is automatically immutable.”** False. `final` does not forbid mutating the object a reference field points to.
5. **“`record` guarantees deep immutability.”** False. A record can hold a mutable `List` or `StringBuilder`.
6. **“Returning `Collections.unmodifiableList` always creates a snapshot.”** False. It may just be a view over a mutable list.
7. **“Pure methods must never use loops or mutable local variables.”** False. Unexposed local mutation can be an implementation detail.
8. **“`cart.added(item)` must mutate Cart to make sense.”** False. It can return a new Cart while leaving the old Cart unchanged.
9. **“Two objects with the same value must have `==` true.”** False. Value equality and reference identity are distinct.
10. **“Injecting a repository makes repository calls pure.”** False. Dependency inversion does not eliminate I/O or external state.
11. **“Passing `Clock` into every domain method is enough for purity.”** Not enough: calling `clock.instant()` still reads state; passing an `Instant now` read at the outer layer is clearer.
12. **“A read-only database method causes no side effects so it is pure.”** False in the strong sense: results depend on mutable environmental state and queries can fail.
13. **“An immutable snapshot makes commits atomic.”** False. Transaction consistency and concurrency control must still be designed.
14. **“Throwing an exception always means a side effect.”** Inaccurate under simple classification; exceptions can be deterministic error results of inputs, though they affect totality and substitution laws.
15. **“Having a cache is always fast and safe.”** False. Mutable caches can cause races, hidden state, and management overhead.
16. **“Using Streams or method references makes callbacks automatically pure.”** False. Callbacks can log, mutate lists, or call APIs.
17. **“Pure methods only suit value objects, not entities.”** False. Immutable snapshots of entities can still have pure decision methods.
18. **“Immutability means business state cannot change.”** False. The next state can be modeled as a new value.
19. **“A result is pure as long as it is identical within one run.”** Insufficient. Must consider identical inputs across state history and hidden dependencies.
20. **“FP and OOP are inherently opposed.”** False. They address different aspects and can be combined in a cohesive architecture.

## 22. Practice Exercises

**Exercise 1 — Classification.** Determine which methods can be pure: `record Point(...).distanceSquared()`, `counter.incrementAndGet()`, `repository.findById(id)`, `config.getCurrentMode()` from a mutable object, and `new Price(...).plus(other)`.

**Exercise 2 — Receiver as input.** Write the conceptual signatures of `rectangle.area()` and `rectangle.scaled(factor)` when the receiver is immutable. Why is it not mandatory to convert them into static methods?

**Exercise 3 — `final` and `record`.** A `record Team(List<Member> members)` holds a mutable list passed by the caller. Point out two ways data inside `Team` could be modified. Propose ways to limit aliasing.

**Exercise 4 — Convert mutator to transformation.** Given `MutableCart.add(LineItem)` that mutates state. Write `Cart.added(LineItem)` returning a new Cart and prove the old cart is unmodified.

**Exercise 5 — Local mutation.** Why can a method summing via a `for` loop and `sum` variable be pure, whereas using `input.add(...)` is impure?

**Exercise 6 — Clock.** Convert `boolean isExpired() { return Instant.now().isAfter(expiresAt); }` into a method with explicit time. Where in the application is responsible for calling `Clock.instant()`?

**Exercise 7 — Dependency injection.** A domain service injects `InventoryRepository` and calls `countAvailable(sku)`. Is it pure? How can the stock-check decision be extracted into a pure calculation?

**Exercise 8 — Value equality.** Two `Money(1000,"VND")` are different instances with identical components. Compare `equals` and `==`, and state which comparison is appropriate for business-value tests.

**Exercise 9 — Exceptions and result types.** A division taking `(a,b)` can encounter `b == 0`. Write a function returning a two-variant sealed result instead of leaving the business error unrepresented.

**Exercise 10 — Stream.** Given `List<Product>` of records with `active`. Write a filtering pipeline using `Product::active`. If `Product` were a mutable class and another thread could change `active`, what changes in the purity argument?

**Exercise 11 — Caching.** An object immutable in input data uses a mutable `cachedTotal` to memoize. State at least three risks regarding observability, thread safety, and consistency.

**Exercise 12 — Functional core.** A service calls `gateway.currentCredit(id)`, `cart.totalCents()`, and then `gateway.charge(...)`. Separate which parts belong in a pure decision and which stay in the imperative shell. What must be controlled if the balance changes between checking and charging?

**Exercise 13 — Properties.** For `Cart.added(item)` and `Cart.totalCents()`, write an algebraic property usable for property-based testing. Specify the input domain to avoid overflow.

**Exercise 14 — Design trade-offs.** A system uses a transaction-protected mutable aggregate. Is it mandatory to immediately convert all state to immutable records? Propose how to add pure methods while preserving transaction boundaries.

**Exercise 15 — Testing.** Write at least six test cases for `DiscountPolicy.discountCents` and `decideCheckout`, covering balance at threshold, short by one cent, empty cart, 0% discount, 100% discount, and overflow.

**Exercise 16 — Modeling flaw.** An `OrderView` calls `System.out.println` inside `format()`. Why is `format()` impure? Propose two steps to separate data formatting and display execution.

### Sample Answer Hints

- **Exercise 1:** `Point.distanceSquared` and `Price.plus` can be pure when receiver/inputs are immutable and only perform computation; `incrementAndGet` mutates state; repository queries or mutable config depend on external state.
- **Exercise 2:** `area : Rectangle → long`, `scaled : (Rectangle, factor) → Rectangle` viewing `this` as an implicit parameter; instance methods preserve model cohesion.
- **Exercise 3:** The caller can mutate the original list, or mutate the list obtained through the accessor; with mutable elements there is also nested state mutation. Use `List.copyOf` in the constructor and immutable value objects for each `Member`.
- **Exercise 4:** Create a new list from `cart.items()`, add the item, return `new Cart(next)`; assert the old cart's list is unchanged.
- **Exercise 5:** `sum` is a local variable not exposed outside; `input.add` mutates an object belonging to the caller and produces an observable effect.
- **Exercise 6:** `isExpiredAt(Instant now)` only reads `expiresAt` and `now`; the application service reads `Clock` and passes that value down.
- **Exercise 7:** No, repository calls depend on external data. The outer layer fetches `availableQuantity` or a snapshot; a pure domain method compares against `requestedQuantity`.
- **Exercise 8:** Two objects can have `equals == true` yet `== == false`; value object tests use `equals`.
- **Exercise 9:** `sealed interface Division permits Quotient, DivideByZero` and a function returning `DivideByZero` if the denominator is 0, or `Quotient` if valid; also check overflow.
- **Exercise 10:** `products.stream().filter(Product::active).toList()`; with mutable state, results can depend on mutation schedule and thread interleaving.
- **Exercise 11:** Caching introduces internal mutation, risks races when multiple threads compute simultaneously, can go stale if nested inputs are mutable, and can alter timing/cost/exceptions.
- **Exercise 12:** Fetching credit, charging, and committing belong to the shell; `decideCheckout(cart,customer,policy,availableCredit)` is the pure core; committing requires transactions, versioning, or idempotency.
- **Exercise 13:** `total(cart.added(item)) == total(cart) + item.totalCents()` when additions/multiplications do not overflow; test valid carts and items.
- **Exercise 14:** No need to rewrite everything. Create consistent snapshots, extract policies computing on snapshots, and execute mutations/commits inside existing transactions.
- **Exercise 15:** Test zero discount, full discount, sufficient-credit threshold, short by one cent, empty cart, very large values triggering `Math.multiplyExact` overflow; add policy invariants.
- **Exercise 16:** `println` is I/O. `format(view) → String` in the core; `print(String)` or a UI adapter in the outer layer.

## Conclusion

**A method does not lose purity just because it lives inside an object.** When the receiver is viewed semantically as an explicit input, its data is immutable, and the method only computes results from received values, we can reap the full benefits of FP inside an OOP model: reasoning by values, independent testability, transformation composition, and reduced hidden state dependencies.

The practical integration approach is placing **invariants and data-related computations** in value objects, using **state-creating methods** instead of unnecessary mutation, passing **time/configuration/snapshots** as data, and separating **pure decision cores** from I/O, transactions, or external communication. At the same time, understand the limits of `final`, `record`, shallow copies, overflow, caching, and concurrency; do not treat immutability as an automatic fix for every problem. Good design is not choosing FP over OOP, but combining **objects' proper responsibility encapsulation** with **pure functions' clarity of reasoning**.
