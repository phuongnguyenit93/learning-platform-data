# Choosing `class` When Mutable Lifecycle, Inheritance, or Hidden State Is Needed

> **Module:** `JAVA_VERSION_JAVA16` · **Chapter:** Record Applications. Java 16 standardized `record`, adding a strong option for value-based data. This lesson focuses on cases where a **regular `class` remains a better fit**, based on stable Java rules that continue to apply in modern Java.

## Objectives

After this lesson, you will be able to:

1. Distinguish **objects with their own lifecycle and identity** from **values/snapshots**.
2. Design a `class` with mutable state that only permits valid state transitions.
3. Choose `class` when inheritance is genuinely needed, and distinguish inheritance from implementing an interface.
4. Protect **internal implementation state** when you do not want to expose it as part of the API contract.
5. Recognize cases where `record` is still a good fit even when the type has methods, collections, or is used alongside classes.

## 1. Understanding the Intentional Limits of `record`

A `record` describes an object primarily through **its declared components**:

```java
public record OrderSummary(long id, String status, int itemCount) {}
```

For the record above, Java generates a canonical constructor, `id()`/`status()`/`itemCount()` accessors, `equals()`, `hashCode()`, and `toString()` based on the components. Each component corresponds to a `private final` instance field. Therefore, a record is a convenient choice for **DTOs, query results, snapshots, and value objects** with an explicit data structure.

However, records impose intentional constraints:

- A record is implicitly `final` and directly extends `java.lang.Record`; it cannot `extends` an application-defined class and cannot be the superclass of another class.
- A record cannot declare additional instance fields beyond those tied to its components; it is not suited for holding hidden auxiliary instance state such as counters, internal caches, or state added after creation.
- Components cannot be reassigned after the object is initialized. However, mutable objects referenced by a component **can still change** if not defensively handled.
- Component names, types, and order form part of the structural API. The corresponding accessors are part of the public interface.
- A record **can still** implement interfaces, declare methods, define appropriate constructors, have `static` fields/methods, and validate data. It is not merely a "behaviorless struct."

For example, this record is valid and useful:

```java
public record Rectangle(int width, int height) {
    public Rectangle {
        if (width < 0 || height < 0) {
            throw new IllegalArgumentException("Dimensions must be non-negative");
        }
    }

    public long area() {
        return (long) width * height;
    }
}
```

`area()` computes its result purely from components, so no mutable state is required. **Do not choose a class simply because a type has methods.** Choose a class when the object's behavior requires one of the capabilities a record does not model well: a mutable lifecycle, true inheritance, or encapsulated implementation state.

## 2. When an Object Has a Mutable Lifecycle and State Transition Rules

Orders, sessions, active shopping carts, accounts with balances, or processing workflows typically outlive a single data read. They have a **stable identity** and **state that changes in response to events**.

For example, an order might transition through:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> CONFIRMED: confirm()
    DRAFT --> CANCELLED: cancel()
    CONFIRMED --> [*]
    CANCELLED --> [*]
```

In this illustrative model, `CONFIRMED` and `CANCELLED` are terminal states. There is no direct transition `CONFIRMED → CANCELLED`; if business rules require cancellation after confirmation, separate refund, inventory restocking, and state rules must be designed. The diagram represents **business rules**, not a Java limitation.

### 2.1. Using a Class to Guard State Transitions

File `Order.java`:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;

record OrderLine(String sku, int quantity) {
    OrderLine {
        sku = Objects.requireNonNull(sku, "sku").strip();
        if (sku.isEmpty() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
    }
}

public final class Order {
    public enum Status { DRAFT, CONFIRMED, CANCELLED }

    private final UUID id;
    private final List<OrderLine> lines;

    // State changes in a controlled manner throughout the order's lifecycle.
    private Status status = Status.DRAFT;
    private Instant confirmedAt;

    public Order(UUID id, List<OrderLine> lines) {
        this.id = Objects.requireNonNull(id, "id");
        this.lines = List.copyOf(Objects.requireNonNull(lines, "lines"));
        if (this.lines.isEmpty()) {
            throw new IllegalArgumentException("Order must have lines");
        }
    }

    public UUID id() {
        return id;
    }

    public List<OrderLine> lines() {
        return lines;
    }

    public Status status() {
        return status;
    }

    public Optional<Instant> confirmedAt() {
        return Optional.ofNullable(confirmedAt);
    }

    public void confirm(Clock clock) {
        if (status != Status.DRAFT) {
            throw new IllegalStateException("Only DRAFT can be confirmed");
        }

        Instant time = Instant.now(Objects.requireNonNull(clock, "clock"));
        confirmedAt = time;
        status = Status.CONFIRMED;
    }

    public void cancel() {
        if (status != Status.DRAFT) {
            throw new IllegalStateException("Only DRAFT can be cancelled");
        }
        status = Status.CANCELLED;
    }
}
```

Here, `final class` is a deliberate choice: the object **needs to change state**, yet does not need to be subclassed. Using `class` **does not imply** using inheritance.

Example usage, from a class in the same package:

```java
Order order = new Order(
        UUID.randomUUID(),
        List.of(new OrderLine("BOOK-01", 2))
);

order.confirm(Clock.systemUTC());

System.out.println(order.status());                 // CONFIRMED
System.out.println(order.confirmedAt().isPresent()); // true

// order.cancel(); // IllegalStateException per the illustrative rules
```

Benefits of this design:

- `id` does not change when state changes: the order's identity is preserved.
- `status` and `confirmedAt` have no public setters. All transitions go through `confirm()`/`cancel()` to enforce preconditions.
- `List.copyOf` prevents modifying the order lines via the original reference or the accessor. Because `OrderLine` contains only `String` and `int`, its elements are also immutable.
- Passing a `Clock` into the confirmation operation enables deterministic time testing without relying on the system clock.
- Fields are updated within the same object. There is no need to create a new order for each change.

**Note:** This class demonstrates business rules within a single execution thread; it **does not guarantee safety under concurrent mutations**. In real applications, concurrency may require synchronization, transactions, or optimistic locking at the persistence layer. `final` only prevents subclassing; it does not make an object immutable or thread-safe.

### 2.2. Why Not Represent a Mutable Order as a Record?

One could write a record like this:

```java
import java.util.UUID;

public record OrderSnapshot(UUID id, String status) {}
```

`OrderSnapshot` is **a point-in-time snapshot** and makes total sense when returning data from an API or emitting an event. However, every time an order transitions from `DRAFT` to `CONFIRMED`, you would have to create a new `OrderSnapshot`. They share the same `id`, yet are not the same instance and do not manage transition rules.

It is possible to model an entire application using immutable updates that produce a new state after every command; that is a valid architectural choice. However, when the requirement is **an entity with identity, lifecycle, and controlled internal state mutation**, `class` expresses it more naturally. Both types can coexist: `Order` manages the lifecycle, while `OrderSnapshot` or a DTO record carries data outward.

## 3. When Class Inheritance Is Needed

Java allows a class to directly extend only **one superclass**. A record cannot be a subclass or a superclass in a class inheritance hierarchy. If the design genuinely requires `extends`, use a class.

Inheritance is appropriate when there is a stable **"is-a"** relationship, subclasses share **both a contract and part of the implementation/state**, and the superclass enforces shared invariants.

### 3.1. Template Method Example with Shipping Fee Policies

Shipping policies share input/output validation steps, while each policy has its own fee calculation.

```java
import java.math.BigDecimal;
import java.util.Objects;

abstract class ShippingPolicy {
    public final BigDecimal quote(BigDecimal orderTotal) {
        Objects.requireNonNull(orderTotal, "orderTotal");
        if (orderTotal.signum() < 0) {
            throw new IllegalArgumentException("Negative order total");
        }

        BigDecimal fee = computeFee(orderTotal);
        if (fee == null || fee.signum() < 0) {
            throw new IllegalStateException("Invalid shipping fee");
        }
        return fee;
    }

    protected abstract BigDecimal computeFee(BigDecimal orderTotal);
}

final class FlatShippingPolicy extends ShippingPolicy {
    private final BigDecimal fixedFee;

    FlatShippingPolicy(BigDecimal fixedFee) {
        this.fixedFee = Objects.requireNonNull(fixedFee, "fixedFee");
        if (fixedFee.signum() < 0) {
            throw new IllegalArgumentException("Negative fee");
        }
    }

    @Override
    protected BigDecimal computeFee(BigDecimal orderTotal) {
        return fixedFee;
    }
}

final class FreeShippingOverThreshold extends ShippingPolicy {
    private final BigDecimal threshold;
    private final BigDecimal regularFee;

    FreeShippingOverThreshold(BigDecimal threshold, BigDecimal regularFee) {
        this.threshold = Objects.requireNonNull(threshold, "threshold");
        this.regularFee = Objects.requireNonNull(regularFee, "regularFee");
        if (threshold.signum() < 0 || regularFee.signum() < 0) {
            throw new IllegalArgumentException("Negative configuration");
        }
    }

    @Override
    protected BigDecimal computeFee(BigDecimal orderTotal) {
        return orderTotal.compareTo(threshold) >= 0
                ? BigDecimal.ZERO
                : regularFee;
    }
}
```

Usage:

```java
ShippingPolicy policy = new FreeShippingOverThreshold(
        new BigDecimal("500000"),
        new BigDecimal("30000")
);

BigDecimal fee = policy.quote(new BigDecimal("600000"));
System.out.println(fee); // 0
```

`quote()` is `final` so all policies pass through the same validation rules. Each subclass only implements `computeFee()`. This pattern is useful when you **want to lock down the skeleton algorithm** in the superclass.

### 3.2. Do Not Confuse Class Inheritance with Interface Polymorphism

If you only need a behavioral contract without mandatory shared state or shared implementation, an interface is usually simpler:

```java
import java.math.BigDecimal;

public interface ShippingCalculator {
    BigDecimal quote(BigDecimal orderTotal);
}

public record FixedShipping(BigDecimal fee)
        implements ShippingCalculator {
    public FixedShipping {
        if (fee == null || fee.signum() < 0) {
            throw new IllegalArgumentException("Invalid fee");
        }
    }

    @Override
    public BigDecimal quote(BigDecimal orderTotal) {
        if (orderTotal == null || orderTotal.signum() < 0) {
            throw new IllegalArgumentException("Invalid total");
        }
        return fee;
    }
}
```

These are **two separate files** (`ShippingCalculator.java` and `FixedShipping.java`), because Java allows at most one public top-level type per source file. The example shows that a record **can implement an interface** and participate in polymorphism. Therefore, "needing polymorphism" by itself is **not enough** reason to choose a class.

| Need | Suggested choice |
|---|---|
| Only implementing a method contract, where each instance's data is a value | `record implements Interface` may fit |
| Need a superclass holding shared implementation, invariants, or shared state | `abstract class` and subclasses |
| Do not want the class to be subclassed | `final class` |
| Need to restrict allowed subclasses in Java 17+ | Can consider `sealed class`, standardized in Java 17 |
| Types only need to reuse logic without a true is-a relationship | Prefer composition (holding/delegating to another object) |

**Java 16 scope:** `sealed class` was still a preview feature in Java 16, so this lesson does not use that syntax as a stable Java 16 feature. For projects running JDK 17 or newer, `sealed` is a modern option when a controlled hierarchy is needed.

## 4. When Implementation State Must Stay Hidden

Unlike a record, which advertises its component structure, a class can **completely hide its internal representation** and expose only the behavior callers actually need.

A type can:

- Keep fields `private` without providing accessors.
- Add or remove caches, counters, or algorithms without changing the public API.
- Allow controlled updates through business methods.
- Avoid exposing mutable objects such as `Map`, `List`, or arrays.

### 4.1. Example: Inventory with Two Internal Counters

Callers only need to know "how much stock is available to sell?" and be able to reserve or release units. Storing `physicalStock` and `reserved` separately is an implementation detail.

```java
public final class Inventory {
    private int physicalStock;
    private int reserved;

    public Inventory(int initialStock) {
        if (initialStock < 0) {
            throw new IllegalArgumentException("Negative initial stock");
        }
        this.physicalStock = initialStock;
    }

    public int availableToSell() {
        return physicalStock - reserved;
    }

    public void reserve(int quantity) {
        requirePositive(quantity);
        if (quantity > availableToSell()) {
            throw new IllegalStateException("Insufficient stock");
        }
        reserved += quantity;
    }

    public void release(int quantity) {
        requirePositive(quantity);
        if (quantity > reserved) {
            throw new IllegalStateException("Cannot release unreserved stock");
        }
        reserved -= quantity;
    }

    public void receive(int quantity) {
        requirePositive(quantity);
        physicalStock = Math.addExact(physicalStock, quantity);
    }

    private static void requirePositive(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}
```

Example:

```java
Inventory inventory = new Inventory(10);
inventory.reserve(3);
System.out.println(inventory.availableToSell()); // 7

inventory.release(1);
System.out.println(inventory.availableToSell()); // 8
```

The class provides no `setReserved()` or `setPhysicalStock()`: callers cannot directly put it into an invalid state, such as "20 units reserved when only 10 are in stock." If the implementation later switches from two counters to a different structure (such as tracking individual batches), the public API `reserve()`/`release()`/`availableToSell()` can remain unchanged.

This is a simple single-threaded model without physical stock dispatch; in concurrent applications or database-backed systems, inventory constraints must also be protected at transaction boundaries.

### 4.2. Classes Are Also Needed When Data Is **Immutable** but Representation Must Stay Hidden

Not only mutable objects require classes. Sometimes an immutable object has a **private constructor**, factories, and a behavioral API without wanting to expose its data structure.

```java
import java.util.Objects;

public final class Eligibility {
    private final int riskScore;

    private Eligibility(int riskScore) {
        this.riskScore = riskScore;
    }

    public static Eligibility assess(int latePayments, int activeLoans) {
        if (latePayments < 0 || activeLoans < 0) {
            throw new IllegalArgumentException("Negative input");
        }

        int score = Math.addExact(
                Math.multiplyExact(latePayments, 10),
                Math.multiplyExact(activeLoans, 2)
        );
        return new Eligibility(score);
    }

    public boolean canApply() {
        return riskScore < 40;
    }
}
```

The main point is not the illustrative scoring formula; it is a way to keep `riskScore` as an internal detail. Callers know the `assess(...)`/`canApply()` behavior without being coupled to a `riskScore()` component or a public constructor. This approach lets you change the formula and how the score is stored without having to preserve exposed fields. Do not treat the scoring example as a real-world decision policy.

If you need to encode data to JSON, map it in an ORM, or send it across an API boundary, you can create a **separate DTO record** that exposes only the required fields rather than turning the domain class into a serialization contract.

## 5. Common Misconceptions to Avoid

### 5.1. "Records Are Completely Immutable"

False: a record prevents reassigning component **references**, but does not automatically copy mutable contents.

```java
import java.util.ArrayList;
import java.util.List;

record BadSnapshot(List<String> tags) {}

List<String> source = new ArrayList<>(List.of("new"));
BadSnapshot snapshot = new BadSnapshot(source);

source.add("changed");
System.out.println(snapshot.tags()); // [new, changed]
```

If the data represents a snapshot, a record can still be used, but it must defend itself:

```java
import java.util.List;
import java.util.Objects;

record SafeSnapshot(List<String> tags) {
    SafeSnapshot {
        tags = List.copyOf(Objects.requireNonNull(tags, "tags"));
    }
}
```

`List.copyOf` creates a list that cannot be modified via the accessor, though it **does not deep-copy** mutable elements. This example is safe because the elements are immutable `String`s. Choosing between a record and a class depends on behavior/lifecycle needs, not merely the presence of a `List`.

### 5.2. "If a Class Is Mutable, Just Add Public Setters"

Avoid doing so. A class with a lifecycle typically needs **specific business commands** (`confirm()`, `cancel()`, `reserve()`), not setters for every field. Wide-open setters can bypass rules and create invalid states.

### 5.3. "If a Type Needs Methods, You Must Use a Class"

False: records can have instance methods, static methods, data validation, and implement interfaces. Only methods requiring **additional instance state or lifecycle-driven state mutation** are strong signals to choose a class.

### 5.4. "Classes Compare by Value by Default"

No. If not overridden, a class's `equals()` inherited from `Object` compares by **object identity**. A record automatically generates `equals()`/`hashCode()` from its components. For mutable entities with business identity, you must explicitly define equality rules. Avoid using mutable fields in `hashCode()` for objects placed in a `HashSet` or used as `HashMap` keys, since changing the hash can cause lookups to fail.

Example:

```java
record Point(int x, int y) {}

Point a = new Point(2, 3);
Point b = new Point(2, 3);
System.out.println(a.equals(b)); // true
```

With a class, even if two objects have identical fields, they are not automatically equal unless the corresponding comparison rules are implemented.

### 5.5. "Every Domain Object Should Be Either a JPA Entity Class or a Record"

There is no single type that fits every layer:

- **JPA entity:** typically a class matching the lifecycle, constructor, and proxy requirements of the persistence framework. Because a record is `final` and lacks a standard entity no-arg constructor, it is usually **unsuitable as a standard JPA entity**.
- **DTO/projection:** records can represent query results or exchanged data. Automatic mapping support depends on the library/framework version.
- **Value object:** a record fits when public components match the desired value structure; an immutable class is also reasonable if representation hiding or factory control is needed.

## 6. Quick Decision Matrix

| Design question | Favors `record` | Favors `class` |
|---|---|---|
| Do matching components mean the same value? | Yes | Not necessarily; has its own identity |
| Does the object change state over its lifecycle? | Mainly creates a new snapshot | Mutates internal state |
| Need to extend a superclass or act as a superclass? | Not supported | Supported when design fits |
| Only need to implement an interface? | Possible | Also possible |
| Auxiliary instance state beyond exposed data? | Not directly supported | Can keep `private` |
| Want to hide internal structure from the API? | Not its strength | Has factories and behavioral methods |
| Want concise values with generated accessors/equality? | Very convenient | Must be implemented manually if needed |
| Need an ORM-managed entity with lifecycle? | Usually unsuitable | Usually suitable |
| Have a collection that must be kept as a snapshot? | Usable with defensive copying | Also needs copying if immutability is desired |
| Want partial mutation via setters? | Not supported | Possible, though invariant-preserving commands are preferred |

### Decision Flow

```mermaid
flowchart TD
    A["Design a data type"] --> B{"Has a lifecycle with mutable instance state?"}
    B -- "Yes" --> C["Prefer class, encapsulate state transition commands"]
    B -- "No" --> D{"Needs class inheritance or hidden instance state?"}
    D -- "Yes" --> E["Prefer class, consider final/abstract as needed"]
    D -- "No" --> F{"Are public components the exact desired API?"}
    F -- "Yes" --> G["Consider record"]
    F -- "No" --> H["Consider immutable class with factories and behavioral API"]
```

This diagram is a **design guide**, not a mandatory rule: the same functionality can be implemented using different mutable or immutable architectures.

## 7. Exercises and Practical Scenarios

**Exercise 1 — Lifecycle:** Write a `Ticket` with states `OPEN`, `IN_PROGRESS`, `RESOLVED`. Allow `start()` only from `OPEN` and `resolve()` only from `IN_PROGRESS`. Keep `id` fixed, with no setter for `status`. Write a test case calling transitions out of order and describe the expected exceptions.

**Exercise 2 — Protecting hidden state:** Write a `ShoppingCart` holding a private `Map<String, Integer>`, providing `addItem(sku, quantity)`, `removeItem(sku)`, and `snapshot()` returning a record containing an immutable list of line items. Explain why you should not return the internal `Map` directly.

**Exercise 3 — Interface vs. inheritance:** For a payment processor with two strategies, one calling an external API and one running locally, design with an interface first. Only introduce an abstract class if you identify shared logic that must be guarded by a `final` method or genuinely shared state.

**Exercise 4 — Snapshot:** Design `OrderView` as a record for `Order` in section 2. Explain why `OrderView` can mirror an order at read time yet must not be treated as a lifecycle entity.

**Self-check:** Before concluding whether to use a class or a record, answer: "Does this object *represent* a value declared by its components, or does it *own* an identity, state transition rules, and implementation details that must stay hidden?"

---

## Conclusion

`record` is a stable addition since Java 16 for models centered on **value-based data**. `class` remains the right tool for entities **with a mutable lifecycle**, for intentional **class inheritance**, and for types that must **hide implementation state**. A modern Java application often uses **both**: classes manage business logic and lifecycles, while records represent DTOs, projections, snapshots, or value objects. Choosing according to the object's semantics keeps APIs clear and reduces the risk of breaking invariants.
