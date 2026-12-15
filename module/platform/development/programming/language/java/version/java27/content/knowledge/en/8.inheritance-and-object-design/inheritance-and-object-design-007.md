# Liskov Substitution Principle and Separation of Concerns in Java 27

In object-oriented design, **inheritance is not merely about reusing code**. A subtype must also uphold the guarantees that callers of the supertype depend on. At the same time, distinct responsibilities should reside in appropriate components so that when requirements change, the system does not require edits across unrelated places.

This lesson belongs to the **Inheritance and Object Design** chapter of the **Java 27 and Related Knowledge** module. Its focus is the **Liskov Substitution Principle (LSP)** and **Separation of Concerns (SoC)**, connecting directly to the Single Responsibility Principle (SRP), Interface Segregation Principle (ISP), interfaces, composition, records, sealed types, and contract testing. Examples use officially supported Java features without legacy APIs or syntax.

## 1. Subtypes and Polymorphism in Java

Java supports subtyping through multiple mechanisms:

- A class `extends` another class.
- A class `implements` one or more interfaces.
- An interface `extends` another interface.
- A class or record implements interfaces matching its responsibilities.

Example:

```java
interface Shape {
    double area();
}

final class Circle implements Shape {
    private final double radius;

    Circle(double radius) {
        if (!Double.isFinite(radius) || radius < 0 || radius > 1_000_000) {
            throw new IllegalArgumentException("Invalid radius");
        }
        this.radius = radius;
    }

    @Override
    public double area() {
        return Math.PI * radius * radius;
    }
}
```

A variable typed as `Shape` can point to a `Circle` instance:

```java
Shape shape = new Circle(2.0);
System.out.println(shape.area()); // approximately 12.566370614359172
```

When executing `shape.area()`, Java uses dynamic method dispatch to invoke the implementation matching the actual object. However, **successful compilation does not prove every implementing class behaves as callers expect**. That is the problem LSP addresses.

## 2. What Is the Liskov Substitution Principle (LSP)?

In practical terms, LSP states:

> If a program behaves correctly when using objects of a base type `T`, substituting an object of a subtype `S` must not violate the correctness guarantees the program relies on within `T`'s contract.

The word "substitution" is key. LSP does not mean every subtype must yield identical outputs. Subtypes may differ in algorithm, speed, storage layout, or exact return values. What is mandatory is **upholding the observable contract from the perspective of supertype callers**.

For example, a shipping fee interface guarantees that for any distance from 0 to 1,000 km, the method returns a non-negative fee. Two fee policies can return different amounts and still be substitutable provided both satisfy those guarantees.

### 2.1. Behavioral Contracts

A useful contract typically specifies:

| Element | Question to answer | Example |
|---|---|---|
| Preconditions | What inputs are valid? | Distance from 0 to 1,000 km |
| Postconditions | What must the result guarantee? | Non-negative fee |
| Invariants | What must always hold true about object state? | Account balance is non-negative |
| Exceptions | When may exceptions be thrown and which types? | Out-of-range inputs are rejected |
| Side effects | Does it mutate state or call external systems? | A fee calculation writes no data |
| Temporal rules | Must operations follow an order? | Do not pay a canceled order |

Java checks many **type and signature** rules, yet cannot automatically prove postconditions or business invariants. Behavioral contracts must be stated clearly in APIs and verified through design, testing, and code review.

### 2.2. Practical Substitution Rules

When creating a subtype or implementation, ask:

1. **Do not strengthen preconditions:** if the supertype accepts an input, the subtype must not silently reject that valid input.
2. **Do not weaken postconditions:** if the supertype promises a non-negative value, the subtype must not return a negative value.
3. **Preserve invariants:** subtype operations must not break properties callers are entitled to rely on.
4. **Preserve exception and side-effect guarantees:** avoid surprising contract violations such as unexpectedly mutating data or throwing exceptions on inputs the API promises to handle.
5. **Respect sequential behavior:** an implementation must uphold its contract across sequences of calls, not only isolated single calls.

You can **weaken** preconditions or **strengthen** postconditions without breaking LSP, provided all original guarantees remain intact. For instance, a subtype supporting extra inputs is harmless, whereas one supporting only half the original inputs breaks callers.

## 3. Example LSP Violation: Strengthening Input Preconditions

Suppose an application supports multiple shipping fee policies. The published contract defines valid distances as 0 to 1,000 km.

```java
record DistanceKm(int value) {
    DistanceKm {
        if (value < 0 || value > 1_000) {
            throw new IllegalArgumentException("Distance out of range");
        }
    }
}

interface ShippingFeePolicy {
    // Contract: distance != null; returns a non-negative fee
    // for every valid DistanceKm from 0 to 1,000 km.
    long feeFor(DistanceKm distance);
}
```

The implementation below **violates LSP**:

```java
final class LocalOnlyFee implements ShippingFeePolicy {
    @Override
    public long feeFor(DistanceKm distance) {
        if (distance.value() > 10) {
            throw new UnsupportedOperationException(
                    "Only supported within a 10 km radius"
            );
        }
        return 10_000L;
    }
}
```

Failure scenario:

```java
ShippingFeePolicy policy = new LocalOnlyFee();
long fee = policy.feeFor(new DistanceKm(25));
```

`DistanceKm(25)` is a **valid input under `ShippingFeePolicy`'s contract**. Yet `LocalOnlyFee` throws `UnsupportedOperationException`. Callers programming against `ShippingFeePolicy` cannot safely substitute implementations.

**The issue lies in the contract, not in the `throw` statement itself.** Throwing an exception for invalid inputs already documented in the contract is normal; throwing an unexpected exception for an input the supertype promised to handle indicates a violation.

### 3.1. How to Fix It

Several options exist depending on the domain:

- If all policies genuinely only accept up to 10 km, update the shared contract and input type to express that exact limit.
- If fee policies are expected to support up to 1,000 km, every implementation must return a valid result across that entire range.
- If certain carriers operate only in a limited area, **do not** force them to implement an interface promising all distances. Separate availability checks from quoting.

Example of an API that makes non-support explicit:

```java
import java.util.OptionalLong;

interface LimitedShippingQuote {
    // May return empty even when distance is valid.
    OptionalLong quoteIfSupported(DistanceKm distance);
}

final class LocalQuote implements LimitedShippingQuote {
    @Override
    public OptionalLong quoteIfSupported(DistanceKm distance) {
        return distance.value() <= 10
                ? OptionalLong.of(10_000L)
                : OptionalLong.empty();
    }
}
```

Here, `OptionalLong.empty()` is **an explicit part of the new contract**, so there is no false promise that every valid distance produces a quote.

Note: simply adding `boolean supports(...)` to an old interface while still letting callers invoke `feeFor(...)` arbitrarily does not automatically fix the design flaw. The API must make valid usage and unsupported outcomes clear.

## 4. Another Example: Mutable Rectangle and Square with Setters

In geometry, a square is a type of rectangle. However, suppose a rectangle API allows setting width and height **independently**:

```java
class MutableRectangle {
    private int width;
    private int height;

    MutableRectangle(int width, int height) {
        this.width = width;
        this.height = height;
    }

    public void setWidth(int width) {
        this.width = width;
    }

    public void setHeight(int height) {
        this.height = height;
    }

    public int width() {
        return width;
    }

    public int height() {
        return height;
    }
}
```

A valid client may expect:

```java
void resize(MutableRectangle rectangle) {
    rectangle.setWidth(10);
    rectangle.setHeight(5);

    if (rectangle.width() != 10 || rectangle.height() != 5) {
        throw new IllegalStateException("Contract violated");
    }
}
```

If `MutableSquare extends MutableRectangle` and overrides both setters to **always keep both sides equal**, calling `setHeight(5)` also changes width to `5`. That violates the guarantee that dimensions vary independently. Hence, the subtype makes sense in *mathematical classification* yet is **not substitutable in terms of API behavior**.

A cleaner design is usually two independent types implementing a read-only shape interface:

```java
interface Shape2D {
    double area();
}

record Rectangle(double width, double height) implements Shape2D {
    Rectangle {
        if (!Double.isFinite(width) || width < 0 || width > 1_000_000
                || !Double.isFinite(height) || height < 0 || height > 1_000_000) {
            throw new IllegalArgumentException("Invalid dimensions");
        }
    }

    @Override
    public double area() {
        return width * height;
    }
}

record Square(double side) implements Shape2D {
    Square {
        if (!Double.isFinite(side) || side < 0 || side > 1_000_000) {
            throw new IllegalArgumentException("Invalid side");
        }
    }

    @Override
    public double area() {
        return side * side;
    }
}
```

Callers depend only on `area()` and do not assume every shape has width and height setters. Both `Rectangle` and `Square` satisfy the `Shape2D` contract if the contract requires a non-negative area for valid dimensions.

**Conclusion:** an *is-a* relationship in naming or class diagrams is **not enough** to justify inheritance. You must consider every behavior calling code is entitled to rely upon.

## 5. What Java Inheritance Checks—and What It Does Not

Java provides several compile-time checks to enforce override consistency:

| Rule | Java check |
|---|---|
| Valid target method | `@Override` lets the compiler catch signature typos or missing overridable methods |
| Return type | Permits return-type substitutability, including valid covariant return types |
| Access level | Overriding methods cannot narrow accessibility |
| Checked exceptions | Overriding methods cannot declare broader checked exceptions per override rules |
| `final` | `final` instance methods cannot be overridden |
| `private` | Private superclass methods are not overridden like ordinary inherited methods |
| `static` | Static methods can be hidden per rules, with no instance-style dynamic override |

Covariant return type example:

```java
class ReportSource {
    public Number count() {
        return 1;
    }
}

class CachedReportSource extends ReportSource {
    @Override
    public Integer count() {
        return 1;
    }
}
```

For eligible reference types, a subtype can return a narrower type. Yet **a valid return type does not guarantee a valid return value**: if the contract promises a non-negative count, returning `-1` is still behaviorally broken.

### 5.1. Checked Exceptions and Practical Contracts

Suppose a superclass method declares:

```java
class DataSource {
    public String read() throws java.io.IOException {
        return "ok";
    }
}
```

An overriding method cannot arbitrarily declare `throws java.sql.SQLException` instead of `IOException` unless Java's checked-exception override rules allow it. The compiler prevents incompatible checked-exception expansion.

However, the compiler **does not prevent arbitrary unchecked exceptions**. If a new implementation unexpectedly throws `UnsupportedOperationException` on valid input, it can violate LSP even while compiling cleanly. Exception behavior must therefore be evaluated as part of the contract, not just by comparing `throws` clauses.

### 5.2. Avoid Calling Overridable Methods from Constructors Without Controlling Risk

A classic inheritance design pitfall:

```java
class Base {
    Base() {
        initialize(); // calls an overridable method
    }

    void initialize() {
        // ...
    }
}

class Derived extends Base {
    private String config = "ready";

    @Override
    void initialize() {
        // When Base() invokes this method, config has not yet
        // been initialized by Derived's field initializer.
        System.out.println(config); // may print null
    }
}
```

Dynamic dispatch can invoke the subclass method **before** subclass instance initialization completes. This is a common source of broken object invariants. The standard practice is to avoid calling overridable methods inside constructors, moving complex setup to factories or controlled post-construction steps.

## 6. What Is Separation of Concerns (SoC)?

**Separation of Concerns (SoC)** is the practice of dividing a system into parts addressing distinct concerns so changes in one concern cause minimal unintended impact on others.

For example, in order processing:

- **Pricing:** calculating totals, shipping fees, taxes, discounts.
- **Business rules:** deciding whether an order can be confirmed or paid.
- **Persistence:** reading and writing orders to storage.
- **Notifications:** sending emails, SMS, or integration events.
- **External transport:** REST controllers, CLIs, or message consumers.

These responsibilities have different reasons to change. If a single class computes prices, writes to a database, serves HTTP, sends emails, and formats JSON, changing any layer forces edits to the same class and complicates testing.

### 6.1. Distinguishing SoC, SRP, and ISP

These related concepts are not identical:

| Principle | Key question | How to apply |
|---|---|---|
| **SoC** | Which concerns need separation? | Separate domain logic, persistence, transport, and presentation into bounded components |
| **SRP — Single Responsibility Principle** | Does this component have one cohesive reason to change? | Group behaviors sharing a responsibility into high-cohesion components |
| **ISP — Interface Segregation Principle** | Are clients forced to depend on methods they do not use? | Split large interfaces into smaller ones tailored to client needs |
| **LSP — Liskov Substitution Principle** | Can implementations be swapped safely under the contract? | Design interfaces and implementations to uphold identical behavioral commitments |

**SRP does not mean every class has only one method**, and SoC does not mean inventing a new class or interface for every line of code. The goal is boundaries aligned with real business or technical reasons to change.

### 6.2. Example of a Class Taking On Too Many Responsibilities

The structure below illustrates what to avoid:

```java
class OrderProcessor {
    void process(String orderId) {
        // 1. Read data from database
        // 2. Calculate prices and shipping fees
        // 3. Validate order status
        // 4. Persist changes to database
        // 5. Send confirmation email
        // 6. Build HTTP response payload
    }
}
```

The code might work, yet changing fee formulas, switching email providers, or altering the HTTP protocol drags the same class into every change. Testing a simple calculation may require setting up a database and mail server.

You do not necessarily need **six classes just because there are six steps**. Distinguish what belongs to **workflow orchestration**, what is **pure domain logic**, and what is **infrastructure integration**.

## 7. Designing with Interfaces and Composition

An effective approach is **composition**: a coordinating object receives collaborators through its constructor rather than extending a large class just to reuse a few helper methods.

Example:

```java
interface PricingPolicy {
    long shippingFee(long distanceKm);
}

interface OrderRepository {
    void save(String orderId, long totalVnd);
}

interface ReceiptSender {
    void sendReceipt(String orderId, long totalVnd);
}
```

These interfaces represent three distinct responsibilities. A coordinating service can be supplied with appropriate implementations:

```java
final class CheckoutService {
    private final PricingPolicy pricing;
    private final OrderRepository repository;
    private final ReceiptSender receipts;

    CheckoutService(
            PricingPolicy pricing,
            OrderRepository repository,
            ReceiptSender receipts
    ) {
        this.pricing = java.util.Objects.requireNonNull(pricing);
        this.repository = java.util.Objects.requireNonNull(repository);
        this.receipts = java.util.Objects.requireNonNull(receipts);
    }

    void checkout(String orderId, long goodsTotal, long distanceKm) {
        if (goodsTotal < 0 || distanceKm < 0) {
            throw new IllegalArgumentException("Negative input");
        }

        long delivery = pricing.shippingFee(distanceKm);
        long total = Math.addExact(goodsTotal, delivery);

        repository.save(orderId, total);
        receipts.sendReceipt(orderId, total);
    }
}
```

`CheckoutService` retains a single clear responsibility: **orchestrating the checkout use case**. It needs no knowledge of database queries, email formatting, or specific fee formulas. The contract boundaries of `PricingPolicy`, `OrderRepository`, and `ReceiptSender` must be well-defined before swapping implementations.

Note: the sequence `save` then `sendReceipt` here merely illustrates orchestration. In real systems, sending an email can fail after saving succeeds; proper transaction, outbox, or retry strategies are needed instead of assuming two independent operations are automatically atomic.

### 7.1. Why Composition Supports LSP

When a class accepts dependencies via interfaces, swapping implementations is straightforward. Yet composition **does not automatically guarantee LSP**: a new implementation must still fulfill the interface contract.

```java
CheckoutService checkout = new CheckoutService(
        new StandardPricing(),
        new DatabaseOrderRepository(),
        new EmailReceiptSender()
);
```

These class names illustrate roles rather than implementations defined above. A system might replace `EmailReceiptSender` with `QueueReceiptSender`, but must clarify `sendReceipt`'s contract: does returning mean the message **was sent**, or only **enqueued for sending**? Those semantics differ and affect substitutability.

**Design the contract first, then choose the implementation mechanism.** Do not use an interface as a thin wrapper over two fundamentally incompatible behaviors.

## 8. Complete Example: LSP Combined with SRP in Java 27

The code below is a **self-contained** program that can be saved as `LspAndResponsibilityDemo.java`. It separates order data, shipping fee policies, and total calculation. Both policies adhere to the same fee contract.

```java
import java.util.List;
import java.util.Objects;

record DistanceKm(int value) {
    DistanceKm {
        if (value < 0 || value > 1_000) {
            throw new IllegalArgumentException(
                    "Distance must be between 0 and 1000"
            );
        }
    }
}

record Order(long goodsTotalVnd, DistanceKm distance) {
    Order {
        if (goodsTotalVnd < 0) {
            throw new IllegalArgumentException(
                    "Goods total cannot be negative"
            );
        }
        Objects.requireNonNull(distance, "distance");
    }
}

interface ShippingFeePolicy {
    // Contract:
    // - distance is a non-null DistanceKm with value 0..1000.
    // - Every valid input yields a fee >= 0.
    // - Calculation causes no external state mutations.
    long feeFor(DistanceKm distance);
}

final class StandardFee implements ShippingFeePolicy {
    @Override
    public long feeFor(DistanceKm distance) {
        Objects.requireNonNull(distance, "distance");
        return 15_000L + 3_000L * distance.value();
    }
}

final class ExpressFee implements ShippingFeePolicy {
    @Override
    public long feeFor(DistanceKm distance) {
        Objects.requireNonNull(distance, "distance");
        return 30_000L + 5_000L * distance.value();
    }
}

final class OrderTotalCalculator {
    private final ShippingFeePolicy shippingFee;

    OrderTotalCalculator(ShippingFeePolicy shippingFee) {
        this.shippingFee = Objects.requireNonNull(shippingFee);
    }

    long totalFor(Order order) {
        Objects.requireNonNull(order, "order");

        long fee = shippingFee.feeFor(order.distance());
        return Math.addExact(order.goodsTotalVnd(), fee);
    }
}

public class LspAndResponsibilityDemo {
    public static void main(String[] args) {
        Order order = new Order(250_000L, new DistanceKm(25));

        List<ShippingFeePolicy> policies =
                List.of(new StandardFee(), new ExpressFee());

        for (ShippingFeePolicy policy : policies) {
            OrderTotalCalculator calculator =
                    new OrderTotalCalculator(policy);

            long total = calculator.totalFor(order);
            System.out.println(
                    policy.getClass().getSimpleName() + ": " + total
            );
        }
    }
}
```

Compile and run with JDK 27:

```bash
javac LspAndResponsibilityDemo.java
java LspAndResponsibilityDemo
```

Output:

```text
StandardFee: 340000
ExpressFee: 405000
```

Amount breakdown:

- `StandardFee`: 15,000 + 3,000 × 25 = 90,000 VND; total 250,000 + 90,000 = **340,000 VND**.
- `ExpressFee`: 30,000 + 5,000 × 25 = 155,000 VND; total 250,000 + 155,000 = **405,000 VND**.

### 8.1. LSP in the Example

`OrderTotalCalculator` knows only `ShippingFeePolicy`. It uses the exact same `feeFor` call for both implementations and gets contract-compliant results: every valid distance yields a non-negative fee. The client does not need `instanceof StandardFee` or `instanceof ExpressFee` to choose special logic.

If `LocalOnlyFee` from Section 3 is added to the list, calling it for 25 km fails despite a completely valid input. That is precisely where the LSP violation manifests in client code.

### 8.2. SoC and SRP in the Example

- `DistanceKm` enforces bounds on distance data.
- `Order` holds order inputs and order invariants.
- `ShippingFeePolicy` defines the shipping fee contract.
- `StandardFee` and `ExpressFee` are responsible solely for their respective fee rules.
- `OrderTotalCalculator` combines item subtotal and shipping fee.
- `LspAndResponsibilityDemo` acts only as the demo entry point.

Each piece has a clear reason to change. Changing the express fee formula requires no changes to `Order` or `OrderTotalCalculator`. Changing how orders are persisted does not touch fee calculation code.

### 8.3. Limitations to Keep in Mind

The program illustrates fee calculation only over 0..1,000 km. `Math.addExact` is used to **detect overflow when summing totals**; if the sum exceeds `long` bounds, it throws `ArithmeticException` instead of silently wrapping. Real-world applications should define explicit contracts for overflow and consider `BigDecimal`, dedicated currency types, or suitable arithmetic libraries when domain requirements demand them.

## 9. Contract Testing Across Multiple Implementations

Testing classes individually is not enough when they share an interface. Create a **contract test suite** executed against every implementation to verify shared guarantees.

Example using plain Java without test-framework dependencies:

```java
static void verifyShippingContract(ShippingFeePolicy policy) {
    for (int km : new int[] { 0, 1, 10, 11, 25, 100, 1_000 }) {
        long fee = policy.feeFor(new DistanceKm(km));

        if (fee < 0) {
            throw new AssertionError(
                    "Negative fee at distance " + km
            );
        }
    }
}
```

This helper assumes placement in a class with access to `ShippingFeePolicy` and `DistanceKm`. Calling it with `new StandardFee()` and `new ExpressFee()` checks key boundary points. For `LocalOnlyFee`, `11` km fails and exposes the incompatibility.

However, **a handful of test points does not prove the contract holds across the entire input domain**. For critical contracts, also add:

- Boundary-value and equivalence-class tests.
- Property-based tests over generated inputs across the valid domain.
- Exception tests for contract-invalid inputs.
- State-transition and call-sequence tests.
- Side-effect, idempotency, and concurrency tests when promised by the API.
- Running the same contract suite whenever a new implementation is added.

In projects using a testing framework, `verifyShippingContract` can become a shared test suite applied to all implementations. There is no need to create a separate test interface for classes that do not share a genuine contract.

## 10. Interface Segregation: Splitting Only What Clients Need

An overly broad interface can force implementations to supply methods that make no sense for them:

```java
interface OfficeDevice {
    void print(String document);
    void scan(String destination);
    void fax(String phoneNumber);
}
```

A print-only printer still has to implement `scan` and `fax`. If those two methods merely throw `UnsupportedOperationException`, clients can be caught off guard. This signals an abstraction bundling unrelated capabilities.

It can be split as:

```java
interface Printer {
    void print(String document);
}

interface Scanner {
    void scan(String destination);
}

interface FaxSender {
    void fax(String phoneNumber);
}

final class BasicPrinter implements Printer {
    @Override
    public void print(String document) {
        System.out.println(document);
    }
}

final class AllInOneDevice implements Printer, Scanner, FaxSender {
    @Override
    public void print(String document) {
        System.out.println(document);
    }

    @Override
    public void scan(String destination) {
        System.out.println("Scanning to " + destination);
    }

    @Override
    public void fax(String phoneNumber) {
        System.out.println("Faxing to " + phoneNumber);
    }
}
```

Clients that only print depend on `Printer`. Multi-function devices implement the capabilities they actually support.

**Note on `UnsupportedOperationException`:** throwing this exception is not automatically an LSP violation. Some Java APIs, such as optional mutating operations in the Collections Framework, **explicitly document** that implementations may not support an operation and may throw `UnsupportedOperationException`. Assessing LSP depends on the interface's actual documented contract, not merely the exception type name.

## 11. Inheritance or Composition?

Inheritance fits when there is a true subtype relationship **and** a stable behavioral contract, requiring polymorphism or shared extension mechanisms. Composition fits when a class simply needs to **use** capabilities from another component.

| Question | Inheritance | Composition |
|---|---|---|
| Is there a clear subtype relationship? | Required | Not required |
| Swapping behavior at runtime | Through instance method polymorphism | Through replacing the collaborator |
| Coupling to implementation details | Can be high if extending a concrete class | Typically lower when using interfaces |
| Code reuse | Possible via `protected` methods and superclass | Via delegates or reusable services |
| Risks | Fragile base class, incompatible overrides | Additional objects and forwarding steps |
| When to prefer | Genuine subtypes must uphold the same contract | Combining multiple independent capabilities |

You do not need to abandon inheritance entirely: interfaces, abstract classes, and classes designed for extension remain valuable. Yet if the sole goal is "reusing a few methods," injecting a collaborator via constructor makes dependencies explicit and avoids forcing clients into a false subtype relationship.

### 11.1. Be Careful with `protected` and Base Classes

If a subclass depends heavily on `protected` fields or internal call sequences of the superclass, a minor superclass change can break the subclass. This implementation coupling is commonly known as the *fragile base class* problem.

When allowing inheritance, the superclass should clearly define extension points, overriding contracts, and what must remain unchanged. If subclass customization is not intended, consider `final class` or `private` internals to avoid accidentally creating an inheritance API.

## 12. Modern Java Tools for Clearer Boundaries

### 12.1. Records for Structured Data

`record` fits when you need a data type carrying a fixed set of components. The compiler generates accessors, `equals`, `hashCode`, and `toString` aligned with the record components.

```java
record PriceQuote(long goodsTotal, long shippingFee) {
    PriceQuote {
        if (goodsTotal < 0 || shippingFee < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
    }

    long finalTotal() {
        return Math.addExact(goodsTotal, shippingFee);
    }
}
```

Records group values that belong together and keep validation close to the data. Records do not guarantee **deep immutability** if they hold references to mutable collections or mutable objects; use defensive copies or immutable structures when the contract requires it.

### 12.2. Sealed Types for Bounded Variant Sets

When a domain has a closed set of cases and **each case carries different data**, a sealed interface with records can be much clearer than a superclass full of nullable fields.

```java
sealed interface PaymentOutcome permits PaymentApproved, PaymentDeclined {}

record PaymentApproved(String transactionId)
        implements PaymentOutcome {}

record PaymentDeclined(String reason)
        implements PaymentOutcome {}

class PaymentMessages {
    static String describe(PaymentOutcome outcome) {
        return switch (outcome) {
            case PaymentApproved(var id) -> "Paid: " + id;
            case PaymentDeclined(var reason) -> "Declined: " + reason;
        };
    }
}
```

In Java 27, `sealed` types, record patterns, and pattern matching in `switch` are finalized features. A `switch` expression can verify branch exhaustiveness against the permitted subtypes.

**Distinguish two problems:**

- **Behavioral subtyping:** implementations fulfill the same capability and must be substitutable under one contract; e.g., `ShippingFeePolicy`.
- **Data variants:** each variant represents a distinct outcome; consumers may branch by type; e.g., `PaymentApproved` and `PaymentDeclined`.

Do not force every data variant into an interface full of meaningless methods just for "polymorphism." When a problem centers on classifying data shapes, sealed types and pattern matching usually express intent better.

### 12.3. Interfaces Should Describe Truly Shared Behavior

Do not create an interface merely because a project always "makes an interface for every class." An abstraction adds value when it expresses a stable contract, establishes a useful boundary, or supports multiple callers/implementations.

Sometimes a small `final class` with clear methods is sufficient. Adding dozens of interfaces and adapters without realistic substitution makes code harder to follow without increasing flexibility.

## 13. Module, Package, and Dependency Boundaries

At application scale, separation of concerns goes beyond individual classes. A common package layout:

```text
com.example.order.domain
    Order
    PriceQuote
    ShippingFeePolicy

com.example.order.application
    CheckoutService

com.example.order.persistence
    DatabaseOrderRepository

com.example.order.notification
    EmailReceiptSender

com.example.order.web
    CheckoutController
```

This illustrates **roles**, not a rigid template for every system. What matters is dependency direction:

- Domain should express business logic without depending on HTTP controllers or specific database drivers.
- Application services coordinate business workflows, transactions, and required dependencies.
- Persistence and notification hold integration code for external technologies.
- API/transport translates requests and responses to and from application data.

In Java projects with `module-info.java`, JPMS exports packages via `exports` and declares module dependencies via `requires`. Making a class or method `public` does not automatically expose its package to other modules. Split into modules only when doing so enforces useful boundaries; avoid creating numerous modules just to mirror an architecture diagram.

### 13.1. Avoid Cyclic Dependencies

For instance, domain logic should not call a REST controller while the REST controller calls domain logic. Cyclic dependencies make components hard to reuse independently and hard to test.

A clean approach is having adapters depend on contracts provided by the appropriate layer. In larger applications, dependency inversion can be applied: orchestration code depends on interfaces for external operations, and adapters implement those interfaces.

## 14. Process for Reviewing an Inheritance Relationship

When introducing inheritance or a new interface implementation, review it step by step:

1. **State the contract concretely:** valid inputs, outputs, exceptions, invariants, side effects, and valid call sequences.
2. **Identify a representative client:** a caller receiving the supertype with no knowledge of concrete subtypes.
3. **Test substitution:** pass every permitted implementation to the client and see if any assumption breaks.
4. **Check for strengthened preconditions:** does the subtype demand extra input constraints, state, or call order?
5. **Check for weakened postconditions:** can the subtype return `null`, negative numbers, wrong units, or omit promised side effects?
6. **Check separation of concerns:** which methods/classes carry multiple reasons to change? Which interfaces force clients to depend on unused capabilities?
7. **Choose the right mechanism:** refine the contract, split interfaces, use composition, or model data variants with records/sealed types.
8. **Write contract tests:** run a shared suite across all implementations of the contract.
9. **Consider evolution over time:** do behavioral rules and data formats remain compatible with older clients?

A clear contract consistently improves design, code review, testing, and API documentation.

## 15. Common Design Mistakes

| Mistake | Problem | Remedy |
|---|---|---|
| Inheriting just to reuse code | Claims an invalid *is-a* relationship | Use composition/delegation |
| Adding `UnsupportedOperationException` arbitrarily | Subtype rejects valid inputs | Separate capabilities or revise the contract |
| Believing `@Override` guarantees LSP | Compiler checks only language rules | Document contracts and test behavior |
| Subtype requires stricter preconditions | Breaks clients coded to the supertype | Keep or weaken preconditions |
| Subtype delivers weaker results than promised | Breaks postconditions | Ensure outputs match domain and meaning |
| Changing method side effects | Callers lose expected guarantees | Document and adhere to semantics |
| Calling overridable methods from constructors | Subclass state is not yet initialized | Avoid calling overridable methods in constructors |
| God class handling everything | Hard to modify or test independently | Separate domain, persistence, notification, and transport |
| Bloated interface | Clients depend on unused methods | Apply ISP by capability group |
| Creating an interface for every class | Unnecessary indirection | Create interfaces only for meaningful contracts/boundaries |
| Assuming records are deeply immutable | Mutable referenced fields can still change | Use defensive copies and immutable designs |
| Using exceptions arbitrarily for normal control flow | Inconsistent contract | Use result types or `Optional` when absence is normal |
| Confusing "same method name" with same behavior | Semantic contracts can differ | Compare preconditions, postconditions, and side effects |

## 16. Practice Exercises

### Exercise 1. Spotting an LSP Violation

A `DocumentReader` interface specifies that `String read(String path)` reads any document at a valid path and throws `IOException` on I/O errors. One implementation supports only `.txt` files and throws `UnsupportedOperationException` for `.pdf`.

Identify which part of the contract is broken and propose two redesigns: one keeping a unified interface and one explicitly modeling limited capability support.

### Exercise 2. Practicing the Shipping Fee Contract

Extend the Section 8 example with `EconomyFee`. Ensure the implementation accepts the entire valid distance range, returns non-negative fees, and has no side effects. Write a shared test function applied to all three implementations.

### Exercise 3. Separating Responsibilities

Suppose an `InvoiceManager` class currently does four things: computing totals, writing to a database, generating PDFs, and sending emails. Identify the distinct reasons to change, then propose appropriate class or interface boundaries. Avoid creating interfaces for responsibilities that do not yet need abstraction.

### Exercise 4. Designing Capability-Based Interfaces

Design a device management application covering printers, scanners, and all-in-one devices. Define minimal interfaces so printing clients do not depend on scanning or faxing capabilities. Explain why `BasicPrinter` should not have to throw `UnsupportedOperationException` for methods meaningless to its hardware.

### Exercise 5. Choosing Sealed Types vs. Behavioral Subtypes

Model payment results consisting of `Approved(transactionId)`, `Declined(reason)`, and `Pending(expiresAt)`. Use a sealed interface and records for the three variants, then write a `switch` expression returning a message for each case. Explain how this model differs from the `ShippingFeePolicy` interface.

### Exercise 6. Reviewing Side Effects

Two implementations implement `ReceiptSender`. Implementation A sends emails synchronously and returns only after the mail provider confirms delivery; implementation B merely enqueues the request and returns immediately. Propose an appropriate shared contract **if possible**, or split the API into two distinct capabilities. Identify what clients need to know so they do not mistakenly report "sent."

## 17. Summary

**LSP** requires a subtype or implementation to uphold the behavioral contract relied upon by clients of the supertype. Beyond return types and method signatures, contracts encompass input domains, guaranteed outputs, invariants, exceptions, side effects, and temporal interactions. Java assists with type checking, `@Override`, and override rules, yet does not prove LSP automatically.

**SoC** separates distinct concerns, **SRP** keeps components aligned to a cohesive reason to change, and **ISP** avoids forcing clients to depend on unused capabilities. `interface`, composition, constructor injection, `record`, and `sealed` types are all effective tools when matched to the right problem without over-abstraction.

When designing classes and objects in Java 27, **define behavior before deciding on inheritance**, keep APIs clear, separate responsibilities along real reasons to change, and apply contract tests so swapping implementations never breaks the program.

## References

- [Java Language Specification, Java SE 27 — §8.4.8 Inheritance, Overriding, and Hiding](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.4.8)
- [Java Language Specification, Java SE 27 — §8.4.8.3 Requirements in Overriding and Hiding](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.4.8.3)
- [Java Language Specification, Java SE 27 — §9 Interfaces](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html)
- [Java Language Specification, Java SE 27 — §8.10 Record Classes](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.10)
- [Java Language Specification, Java SE 27 — §15 Expressions (method invocation and switch expression)](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html)
