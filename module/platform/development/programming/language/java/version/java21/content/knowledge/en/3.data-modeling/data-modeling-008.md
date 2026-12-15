# Boundary between record-based data models and objects with behavior and lifecycle

In Java 21, both `record` and `class` define reference types, and both can contain data and methods. The difference lies in the meaning the type is meant to express: `record` describes a value defined by its data components; `class` is appropriate when an object needs to control state, protect invariants, and manage transitions throughout its lifecycle.

This is not a rule that “records only hold data, and only classes have behavior.” A record can still validate data and provide business methods. A class can also be immutable and hold only data. When designing, decide based on identity, equality, state mutability, and lifecycle management responsibilities.

## 1. Records represent a data value

A record explicitly declares the components that constitute its value. Java automatically generates basic members from that declaration:

- Component fields corresponding to each record component; these fields are `private final`.
- Accessors with the same names as the components, for example `quantity()`.
- A canonical constructor accepting the components.
- `equals()`, `hashCode()`, and `toString()` based on the components.

Example of a line item in an order:

```java
import java.math.BigDecimal;
import java.util.Objects;

public record OrderLine(
        String productCode,
        int quantity,
        BigDecimal unitPrice) {

    public OrderLine {
        Objects.requireNonNull(productCode, "productCode");
        Objects.requireNonNull(unitPrice, "unitPrice");
        productCode = productCode.trim();

        if (productCode.isEmpty()) {
            throw new IllegalArgumentException("productCode is required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("unitPrice cannot be negative");
        }
    }

    public BigDecimal lineTotal() {
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }
}
```

A compact constructor lets you validate or normalize parameters. Java automatically assigns parameters to component fields after the constructor body finishes normally. Thus, a record can still enforce data validity conditions and provide computation behavior directly tied to that value.

Two `OrderLine` instances with the same `productCode`, `quantity`, and `unitPrice` are considered equal under the record's default `equals()`, which relies on each component's `equals()` rules. This is value-based equality, appropriate when two objects carrying the same information are interchangeable in the business domain. Note that `BigDecimal.equals()` distinguishes scale, so `10.0` and `10.00` are not equal; if the business domain treats them as the same monetary value, normalize scale or define an appropriate equality policy before using a record.

## 2. Classes manage identity, state, and lifecycle transitions

When an object represents an entity with its own identity that changes over time, a class usually expresses that meaning more clearly. For example, an order has an identifier, a set of line items, a status, and a submission timestamp. State-changing operations must comply with business rules.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

enum OrderStatus {
    DRAFT, SUBMITTED, CANCELLED
}

final class Order {
    private final UUID id;
    private final Instant createdAt;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;
    private Instant submittedAt;

    Order(UUID id, Instant createdAt) {
        this.id = Objects.requireNonNull(id);
        this.createdAt = Objects.requireNonNull(createdAt);
    }

    void addLine(OrderLine line) {
        requireDraft();
        lines.add(Objects.requireNonNull(line));
    }

    void submit(Instant now) {
        requireDraft();
        if (lines.isEmpty()) {
            throw new IllegalStateException("An empty order cannot be submitted");
        }
        submittedAt = Objects.requireNonNull(now);
        status = OrderStatus.SUBMITTED;
    }

    void cancel() {
        if (status == OrderStatus.CANCELLED) {
            throw new IllegalStateException("Order is already cancelled");
        }
        status = OrderStatus.CANCELLED;
    }

    List<OrderLine> lines() {
        return List.copyOf(lines);
    }

    OrderStatus status() {
        return status;
    }

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only a draft order can be changed");
        }
    }
}
```

The `Order` class controls how its state changes. Callers cannot obtain the internal list and arbitrarily add line items or alter status. `addLine()` and `submit()` verify the status before executing; `lines()` returns an unmodifiable copy of the list. These rules enable the object to maintain its own invariants.

This example illustrates only a minimal order lifecycle. A real application needs to define valid business transitions such as cancelling a submitted order, payment, completion, or refund. What matters is that those transitions are expressed through controlled behavior, rather than letting external code mutate individual fields independently.

## 3. Comparison by modeling semantics

| Criterion | `record` | `class` representing a lifecycle entity |
|---|---|---|
| Primary meaning | A value described by its components | An object with identity and state to manage |
| Default equality | By component values | `Object.equals()` uses reference identity unless overridden |
| Data | Component fields are `private final` | Freely decides which fields are immutable or mutable |
| Mutability | Cannot reassign components after initialization | Can provide controlled state-transition operations |
| Business invariants | Can be validated in constructors and methods | Can be protected across all object operations |
| Inheritance | Records are `final`, cannot extend another class; can implement interfaces | Can extend classes or implement interfaces by design |
| Examples | `OrderLine`, `Address`, `Money`, snapshots, query results | `Order`, `Account`, `Subscription`, user sessions |

The table describes two common options, not an absolute boundary. A class can be an immutable value object; a record can have methods and validation rules. Choose the type that accurately expresses the semantics and usage of the data in the business domain.

## 4. Combining records and classes in the same model

Usually, you do not need to pick only one for the entire model. A lifecycle entity can hold immutable record values and publish its current state as a snapshot record.

```java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

record OrderSnapshot(
        UUID id,
        OrderStatus status,
        List<OrderLine> lines,
        Instant createdAt,
        Instant submittedAt) {

    OrderSnapshot {
        lines = List.copyOf(lines);
    }
}
```

Inside the `Order` class, you can add a method to create a snapshot:

```java
OrderSnapshot snapshot() {
    return new OrderSnapshot(
            id, status, lines, createdAt, submittedAt);
}
```

`Order` is responsible for transitioning state according to business rules. `OrderLine` represents each line item as a value. `OrderSnapshot` is a point-in-time data snapshot returned to read layers, logged, or sent to other components. This separation keeps the lifecycle-managing object from turning into a data structure that can be modified arbitrarily.

## 5. Caution regarding record immutability

A record's component fields are `final`, yet that only prevents reassigning the reference. It does not automatically make the referenced object immutable.

```java
import java.util.List;

record UnsafeSnapshot(List<String> tags) {}
```

The declaration above does not prevent the record creator from modifying the original list after passing it in, if that list is mutable. Nor does it prevent consumers from calling `tags().add(...)` if the component points to a mutable list.

You can create an unmodifiable copy of the collection directly in the constructor:

```java
record SafeSnapshot(List<String> tags) {
    SafeSnapshot {
        tags = List.copyOf(tags);
    }
}
```

`List.copyOf()` creates an unmodifiable collection and rejects `null` elements. This is a shallow copy: if the elements inside are mutable objects, the state of those objects can still change. For a truly immutable snapshot, the elements must also be immutable or copied according to an appropriate policy.

Record-generated equality likewise does not automatically perform deep comparison for every structure. For example, arrays use default equality based on array identity. For mutable components or those with special comparison rules, consider switching to an appropriate immutable value type or defining an explicit equality policy.

## 6. Choosing the right type for a specific requirement

You can use the following questions to guide the decision:

1. **Are two objects with the same data considered the same value?** If yes, a record is usually appropriate. If each object has its own identity even when current data matches, consider a class and define equality by identity or business identifier.
2. **Does the object evolve through multiple business steps?** If yes, a class helps encapsulate operations and control state transition order.
3. **Can the components remain immutable after creation?** If yes, a record is a concise choice that clearly states the data contract. If state must change, a class is usually more suitable.
4. **Do validity rules only need to be checked at creation or enforced throughout the lifecycle?** A record can validate conditions at initialization; a class can protect invariants across every state-changing method.
5. **How is the data shared externally?** Records are convenient for input/output data and snapshots, though you still need to check deep immutability and the contracts of any serialization or persistence frameworks in use.

| Need | Typically appropriate design direction |
|---|---|
| Address value containing street, city, postal code | Record |
| Line item containing product code, quantity, unit price | Record |
| Order creation request sent over an API | Record as request model if the API contract fits |
| Order requiring adding lines, submitting, cancelling by rules | Class |
| Order snapshot for display or publishing events | Record |
| Account with a balance and transactions modifying the balance | Class |

## 7. Distinguishing business lifecycle from memory lifetime

“Lifecycle” in modeling design here refers to the business lifecycle: for example, an order moving from `DRAFT` to `SUBMITTED`, and possibly to `CANCELLED`. These are states actively managed by the application.

Memory lifetime is a different matter. Both records and classes are Java objects and both have memory managed by the JVM. Using a record does not make an object live longer, get freed earlier, or use a separate garbage collection mechanism. Whether an object is still referenced does not determine its business state.

## 8. Design conclusions

Prefer a record when you want to declare a data value with a clear structure, component-based equality, and state that does not need to change after creation. Prefer a class when an object has identity, mutable state, state transition rules, or responsibility for maintaining invariants throughout its lifecycle.

Do not mechanically strip behavior from records: validation and calculations tied directly to the value itself still belong in a record. Nor should you choose a class merely out of thinking only classes can be immutable. A good boundary lies in the object's semantics and the state control the design needs to provide.

## 9. References

- [Java Language Specification — Classes](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html)
- [Java Language Specification — Records](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.10)
- [Java SE 21 API — java.lang.Record](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Record.html)
- [JEP 395 — Records](https://openjdk.org/jeps/395)
- [Oracle — Record Classes](https://docs.oracle.com/en/java/javase/21/language/records.html)
