# Building a Data Processor with Nested Record Patterns and Pattern Switch

This lab builds an order event processor using finalized features in Java 21: **records**, **sealed interfaces**, **nested record patterns**, and **pattern matching for switch**. The goal is to receive structured events, deconstruct data directly inside `switch` branches, apply conditions with `when`, and produce results corresponding to each event type.

The processor uses immutable data to model orders, customers, currencies, payments, and shipments. When a new event type is added to the sealed hierarchy, the compiler can require updating the switch expression, catching missing cases at compile time.

All features used in this lab are finalized in Java 21. No preview flags need to be enabled.

## 1. Lab Objectives

After completing this lab, you will be able to:

- Design a domain model using records and sealed interfaces.
- Use record patterns to extract record components without manually calling accessors.
- Nest record patterns to deconstruct multi-level data.
- Use pattern matching in a switch expression to handle multiple event types.
- Use `when` guard clauses to branch on values inside a record.
- Handle `null` explicitly in a switch.
- Rely on switch exhaustiveness over a sealed hierarchy.
- Write sample data, verify output, and extend the processor.

## 2. Problem Statement

An order service receives four types of domain events:

| Event | Data to Process | Expected Result |
|---|---|---|
| `OrderPlaced` | Order ID, customer, total amount, line items list | Confirm the order or report an order with no items |
| `PaymentReceived` | Order ID, payment amount, payment ID | Accept a positive payment or reject an invalid amount |
| `ShipmentSent` | Order ID, tracking code, destination address | Generate a shipment notification |
| `CustomerChanged` | Customer details, changed fields | Generate a profile update notification |

Each event is a distinct data type. Instead of writing a chain of `instanceof` checks followed by casts, we use a single switch expression to identify the event type and deconstruct the record directly in each case.

Some records contain other records. For example, `OrderPlaced` contains `Customer` and `Money`; `ShipmentSent` contains `Address`. This is where nested record patterns help code reflect the exact structure of the data.

## 3. Designing the Domain Model

Create a file named `Main.java`. First, declare the records used in the lab:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

record Customer(String id, String name, String email) {
    Customer {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(name, "name");
        Objects.requireNonNull(email, "email");

        if (id.isBlank() || name.isBlank()) {
            throw new IllegalArgumentException(
                    "Customer id and name must not be blank");
        }
    }
}

record Money(BigDecimal amount, String currency) {
    Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");

        if (currency.isBlank()) {
            throw new IllegalArgumentException(
                    "currency must not be blank");
        }
    }
}

record LineItem(String sku, int quantity, Money unitPrice) {
    LineItem {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(unitPrice, "unitPrice");

        if (sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException(
                    "sku must not be blank and quantity must be positive");
        }
    }
}

record Address(String city, String country) {
    Address {
        Objects.requireNonNull(city, "city");
        Objects.requireNonNull(country, "country");
    }
}
```

These records represent structured data:

- `Customer` describes a customer.
- `Money` holds an amount and a currency code.
- `LineItem` describes a line item in an order.
- `Address` describes a shipping destination.

Compact constructors are used to validate data when creating a record. This allows downstream processing logic to rely on basic invariants, such as `Customer.id` being non-null and `LineItem.quantity` being greater than 0.

Records provide shallow immutability: components cannot be reassigned after creating the record, but if a component references a mutable collection, that collection can still be modified. Therefore, events containing collections perform defensive copies with `List.copyOf` or `Set.copyOf`.

## 4. Declaring the Sealed Hierarchy for Events

Declare a sealed interface to restrict which event types are permitted:

```java
sealed interface DomainEvent
        permits OrderPlaced, PaymentReceived,
                ShipmentSent, CustomerChanged {
}

record OrderPlaced(
        String orderId,
        Customer customer,
        Money total,
        List<LineItem> items
) implements DomainEvent {
    OrderPlaced {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customer, "customer");
        Objects.requireNonNull(total, "total");
        items = List.copyOf(items);
    }
}

record PaymentReceived(
        String orderId,
        Money amount,
        String paymentId
) implements DomainEvent {
    PaymentReceived {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(paymentId, "paymentId");
    }
}

record ShipmentSent(
        String orderId,
        String trackingCode,
        Address destination
) implements DomainEvent {
    ShipmentSent {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(trackingCode, "trackingCode");
        Objects.requireNonNull(destination, "destination");
    }
}

record CustomerChanged(
        Customer customer,
        Set<String> changedFields
) implements DomainEvent {
    CustomerChanged {
        Objects.requireNonNull(customer, "customer");
        changedFields = Set.copyOf(changedFields);
    }
}
```

`DomainEvent` permits only the four subtypes listed in `permits`. The records in the example reside in the same package as the sealed interface, satisfying sealed type rules in an unnamed module.

Collections are copied in the event constructors. Because `LineItem`, `Customer`, `Money`, and `Address` are all immutable data records in this example, copying lists and sets prevents the event from being altered indirectly through a collection retained by the caller.

When adding a new event, such as `OrderCancelled`, you must add it to `permits`. The compiler will help locate switch expressions that do not yet handle the new type if they rely on sealed hierarchy exhaustiveness.

## 5. Writing a Switch Expression with Nested Record Patterns

The core of the lab is the `describe` method. It receives a `DomainEvent` and returns an appropriate descriptive string.

```java
static String describe(DomainEvent event) {
    return switch (event) {
        case null ->
                "INVALID: null event";

        case OrderPlaced(
                String orderId,
                Customer(var customerId, var name, var email),
                Money(var amount, var currency),
                var items
        ) when items.isEmpty() ->
                "ORDER_INVALID order=" + orderId
                        + " reason=no-items";

        case OrderPlaced(
                String orderId,
                Customer(var customerId, var name, var email),
                Money(var amount, var currency),
                var items
        ) ->
                "ORDER_PLACED order=" + orderId
                        + " customer=" + name + "(" + customerId + ")"
                        + " total=" + amount.toPlainString()
                        + " " + currency
                        + " items=" + formatItems(items);

        case PaymentReceived(
                String orderId,
                Money(var amount, var currency),
                String paymentId
        ) when amount.signum() <= 0 ->
                "PAYMENT_REJECTED order=" + orderId
                        + " payment=" + paymentId
                        + " amount=" + amount.toPlainString()
                        + " " + currency;

        case PaymentReceived(
                String orderId,
                Money(var amount, var currency),
                String paymentId
        ) ->
                "PAYMENT_RECEIVED order=" + orderId
                        + " payment=" + paymentId
                        + " amount=" + amount.toPlainString()
                        + " " + currency;

        case ShipmentSent(
                String orderId,
                String trackingCode,
                Address(var city, var country)
        ) ->
                "SHIPPED order=" + orderId
                        + " tracking=" + trackingCode
                        + " destination=" + city + ", " + country;

        case CustomerChanged(
                Customer(var customerId, var name, var email),
                var changedFields
        ) ->
                "CUSTOMER_CHANGED customer=" + customerId
                        + " fields=" + String.join(
                                ",",
                                changedFields.stream().sorted().toList()
                        );
    };
}
```

This switch demonstrates three key techniques:

1. **Pattern matching for switch:** each `case` identifies the event type.
2. **Nested record patterns:** `OrderPlaced` is deconstructed along with `Customer` and `Money`; `ShipmentSent` is deconstructed along with `Address`.
3. **Guard clauses:** `when items.isEmpty()` and `when amount.signum() <= 0` add conditions based on the deconstructed data.

Variables declared with `var` inside a record pattern receive the static type of the corresponding component. For example, `amount` has type `BigDecimal`, `items` has type `List<LineItem>`, and `city` has type `String`.

### 5.1. Why Are There Two OrderPlaced Cases?

Both cases deconstruct the same `OrderPlaced` structure, but handle two situations:

- The first case has the guard `items.isEmpty()`, so it only matches orders without items.
- The second case has no guard, so it handles all remaining orders.

A guard does not replace the pattern. It only adds an extra condition after the pattern has matched. If the guard evaluates to false, the switch continues checking subsequent cases.

Case ordering is therefore critical: a case with a more specific condition must come before a more general case.

### 5.2. Why Use var Patterns Inside a Record?

For example:

```java
Customer(var customerId, var name, var email)
```

This construct deconstructs the `Customer` record and binds its components to variables with inferred types. It avoids having to write:

```java
Customer customer = order.customer();
String customerId = customer.id();
String name = customer.name();
String email = customer.email();
```

Record patterns are especially useful when structures are nested and multiple components are needed in the same branch.

## 6. Adding an Item Formatting Helper

The `formatItems` method takes a list of line items and creates a readable string:

```java
static String formatItems(List<LineItem> items) {
    return items.stream()
            .map(item -> item.sku() + "x" + item.quantity())
            .collect(Collectors.joining(","));
}
```

For example, a list with two line items:

- SKU-1, quantity 2.
- SKU-2, quantity 1.

Produces:

```text
SKU-1x2,SKU-2x1
```

This helper is not strictly required by pattern matching, but it keeps event-handling branches focused on business meaning instead of repeating formatting logic.

## 7. Assembling the Complete Program

Add the `Main` class and sample data. The full `Main.java` file has the following structure:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

record Customer(String id, String name, String email) {
    Customer {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(name, "name");
        Objects.requireNonNull(email, "email");

        if (id.isBlank() || name.isBlank()) {
            throw new IllegalArgumentException(
                    "Customer id and name must not be blank");
        }
    }
}

record Money(BigDecimal amount, String currency) {
    Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");

        if (currency.isBlank()) {
            throw new IllegalArgumentException(
                    "currency must not be blank");
        }
    }
}

record LineItem(String sku, int quantity, Money unitPrice) {
    LineItem {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(unitPrice, "unitPrice");

        if (sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException(
                    "sku must not be blank and quantity must be positive");
        }
    }
}

record Address(String city, String country) {
    Address {
        Objects.requireNonNull(city, "city");
        Objects.requireNonNull(country, "country");
    }
}

sealed interface DomainEvent
        permits OrderPlaced, PaymentReceived,
                ShipmentSent, CustomerChanged {
}

record OrderPlaced(
        String orderId,
        Customer customer,
        Money total,
        List<LineItem> items
) implements DomainEvent {
    OrderPlaced {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customer, "customer");
        Objects.requireNonNull(total, "total");
        items = List.copyOf(items);
    }
}

record PaymentReceived(
        String orderId,
        Money amount,
        String paymentId
) implements DomainEvent {
    PaymentReceived {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(paymentId, "paymentId");
    }
}

record ShipmentSent(
        String orderId,
        String trackingCode,
        Address destination
) implements DomainEvent {
    ShipmentSent {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(trackingCode, "trackingCode");
        Objects.requireNonNull(destination, "destination");
    }
}

record CustomerChanged(
        Customer customer,
        Set<String> changedFields
) implements DomainEvent {
    CustomerChanged {
        Objects.requireNonNull(customer, "customer");
        changedFields = Set.copyOf(changedFields);
    }
}

public class Main {
    static String describe(DomainEvent event) {
        return switch (event) {
            case null ->
                    "INVALID: null event";

            case OrderPlaced(
                    String orderId,
                    Customer(var customerId, var name, var email),
                    Money(var amount, var currency),
                    var items
            ) when items.isEmpty() ->
                    "ORDER_INVALID order=" + orderId
                            + " reason=no-items";

            case OrderPlaced(
                    String orderId,
                    Customer(var customerId, var name, var email),
                    Money(var amount, var currency),
                    var items
            ) ->
                    "ORDER_PLACED order=" + orderId
                            + " customer=" + name + "(" + customerId + ")"
                            + " total=" + amount.toPlainString()
                            + " " + currency
                            + " items=" + formatItems(items);

            case PaymentReceived(
                    String orderId,
                    Money(var amount, var currency),
                    String paymentId
            ) when amount.signum() <= 0 ->
                    "PAYMENT_REJECTED order=" + orderId
                            + " payment=" + paymentId
                            + " amount=" + amount.toPlainString()
                            + " " + currency;

            case PaymentReceived(
                    String orderId,
                    Money(var amount, var currency),
                    String paymentId
            ) ->
                    "PAYMENT_RECEIVED order=" + orderId
                            + " payment=" + paymentId
                            + " amount=" + amount.toPlainString()
                            + " " + currency;

            case ShipmentSent(
                    String orderId,
                    String trackingCode,
                    Address(var city, var country)
            ) ->
                    "SHIPPED order=" + orderId
                            + " tracking=" + trackingCode
                            + " destination=" + city + ", " + country;

            case CustomerChanged(
                    Customer(var customerId, var name, var email),
                    var changedFields
            ) ->
                    "CUSTOMER_CHANGED customer=" + customerId
                            + " fields=" + String.join(
                                    ",",
                                    changedFields.stream()
                                            .sorted()
                                            .toList()
                            );
        };
    }

    static String formatItems(List<LineItem> items) {
        return items.stream()
                .map(item -> item.sku() + "x" + item.quantity())
                .collect(Collectors.joining(","));
    }

    static void verify(
            String description,
            String expected,
            String actual
    ) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    description + "\nExpected: " + expected
                            + "\nActual: " + actual
            );
        }
    }

    public static void main(String[] args) {
        Customer customer = new Customer(
                "C-01",
                "An",
                "an@example.com"
        );

        Money total = new Money(
                new BigDecimal("125.50"),
                "USD"
        );

        List<DomainEvent> events = List.of(
                new OrderPlaced(
                        "O-100",
                        customer,
                        total,
                        List.of()
                ),
                new OrderPlaced(
                        "O-101",
                        customer,
                        total,
                        List.of(
                                new LineItem(
                                        "SKU-1",
                                        2,
                                        new Money(
                                                new BigDecimal("50.00"),
                                                "USD"
                                        )
                                ),
                                new LineItem(
                                        "SKU-2",
                                        1,
                                        new Money(
                                                new BigDecimal("25.50"),
                                                "USD"
                                        )
                                )
                        )
                ),
                new PaymentReceived(
                        "O-101",
                        new Money(new BigDecimal("0.00"), "USD"),
                        "P-900"
                ),
                new PaymentReceived(
                        "O-101",
                        total,
                        "P-901"
                ),
                new ShipmentSent(
                        "O-101",
                        "VN-TRACK-001",
                        new Address("Ho Chi Minh City", "VN")
                ),
                new CustomerChanged(
                        customer,
                        Set.of("email", "name")
                )
        );

        List<String> actual = events.stream()
                .map(Main::describe)
                .toList();

        List<String> expected = List.of(
                "ORDER_INVALID order=O-100 reason=no-items",
                "ORDER_PLACED order=O-101 customer=An(C-01)"
                        + " total=125.50 USD items=SKU-1x2,SKU-2x1",
                "PAYMENT_REJECTED order=O-101 payment=P-900"
                        + " amount=0.00 USD",
                "PAYMENT_RECEIVED order=O-101 payment=P-901"
                        + " amount=125.50 USD",
                "SHIPPED order=O-101 tracking=VN-TRACK-001"
                        + " destination=Ho Chi Minh City, VN",
                "CUSTOMER_CHANGED customer=C-01 fields=email,name"
        );

        verify("Event processing", expected.toString(), actual.toString());
        verify(
                "Null handling",
                "INVALID: null event",
                describe(null)
        );

        actual.forEach(System.out::println);
        System.out.println(describe(null));
        System.out.println("All checks passed.");
    }
}
```

In the program, `verify` throws an `AssertionError` if the actual result differs from the expected result. This keeps the lab self-contained without needing an external test framework. In a real project, you can move these checks into JUnit Jupiter.

## 8. Compiling and Running with Java 21

Open a terminal in the directory containing `Main.java` and verify the JDK:

```bash
java --version
javac --version
```

Compile targeting Java 21:

```bash
javac --release 21 Main.java
```

Run the program:

```bash
java Main
```

Options such as `--enable-preview` or `--source 21` are not needed because record patterns and pattern matching for switch are finalized features in Java 21.

Expected output:

```text
ORDER_INVALID order=O-100 reason=no-items
ORDER_PLACED order=O-101 customer=An(C-01) total=125.50 USD items=SKU-1x2,SKU-2x1
PAYMENT_REJECTED order=O-101 payment=P-900 amount=0.00 USD
PAYMENT_RECEIVED order=O-101 payment=P-901 amount=125.50 USD
SHIPPED order=O-101 tracking=VN-TRACK-001 destination=Ho Chi Minh City, VN
CUSTOMER_CHANGED customer=C-01 fields=email,name
INVALID: null event
All checks passed.
```

If the output differs, check the input data, case ordering, guard clauses, and formatting logic. If the compiler reports syntax errors on `when` or record patterns, verify that both `java` and `javac` point to JDK 21 rather than an older JDK.

## 9. Understanding Switch Exhaustiveness

`DomainEvent` is a sealed interface with four declared subtypes. The switch expression handles all four subtypes and has a `null` branch, so no `default` branch is needed.

Exhaustiveness lets the compiler validate the processing structure. Try adding a new record:

```java
record OrderCancelled(String orderId, String reason)
        implements DomainEvent {
}
```

Then add `OrderCancelled` to the `permits` list of `DomainEvent`. The existing switch expression will no longer be exhaustive, and the compiler will require adding a case to handle the new type.

This is a major advantage when handling a controlled set of data types: changes to the data model can be detected at compile time instead of waiting for a new event to appear in production.

If you use `default` to catch all unknown types, the compiler no longer forces the switch to list every subtype. For an internal sealed hierarchy, consider keeping the switch exhaustive so domain model changes are caught automatically.

## 10. Role of case null

Pattern switches do not automatically treat `null` as a valid type to match against a type pattern. If the selector is null and the switch has no `case null`, the switch throws a `NullPointerException`.

In this lab, the branch:

```java
case null -> "INVALID: null event";
```

establishes an explicit policy for null input. In a real system, you can choose one of the following approaches:

- Return a validation error.
- Throw a domain exception.
- Route the invalid message to a dead-letter flow.
- Ignore it if the input contract allows it and metrics track it.

Do not silently ignore null if it indicates a data corruption or service integration bug.

## 11. Understanding the when Guard Clause

A guard clause adds a condition to a matched pattern:

```java
case PaymentReceived(
        String orderId,
        Money(var amount, var currency),
        String paymentId
) when amount.signum() <= 0 -> "PAYMENT_REJECTED";
```

The pattern determines the event structure. The guard checks the `amount` value after deconstruction. If the condition is true, the case is selected; if false, the switch continues evaluating the next case.

A guard can combine multiple conditions:

```java
case OrderPlaced(
        String orderId,
        Customer(var customerId, var name, var email),
        Money(var amount, var currency),
        var items
) when items.isEmpty() || amount.signum() <= 0 ->
        "ORDER_INVALID";
```

Keep guards readable and avoid cramming entire business rules into a long expression. If a condition becomes complex, extract it into a clearly named method such as `isValidOrder(amount, items)`.

## 12. Nested Record Patterns and Null Components

Record patterns check the record structure at every level. If a nested component is null, the nested record pattern does not match.

For example:

```java
case OrderPlaced(
        String orderId,
        Customer(var customerId, var name, var email),
        Money(var amount, var currency),
        var items
) -> ...
```

If the `customer` component of `OrderPlaced` is null, the `Customer(...)` pattern does not match. In this lab, `OrderPlaced`'s compact constructor uses `Objects.requireNonNull(customer)`, so this invariant is enforced when the event is created.

For data arriving from JSON, databases, or message brokers, validation at the system boundary is still essential. Never assume incoming data is valid simply because a Java type declares a component as another record.

If the domain allows an optional component, you can use `Optional` or design a subtype/record representing the missing state explicitly. Pattern matching should then reflect null or absent cases according to the data contract.

## 13. Extension Challenges

After running the basic program, complete the following exercises.

### Exercise A: Add OrderCancelled

Create the record:

```java
record OrderCancelled(
        String orderId,
        String reason
) implements DomainEvent {
}
```

Requirements:

1. Add this type to `permits`.
2. Add validation for `orderId` and `reason`.
3. Add a case to the switch.
4. Add a sample event.
5. Update expected output and re-run.

The goal is to observe the compiler detecting a non-exhaustive switch expression when the sealed hierarchy changes.

### Exercise B: Add a Guard for High-Value Orders

For `OrderPlaced`, add a case with the guard:

```java
when amount.compareTo(new BigDecimal("1000.00")) >= 0
```

Return status `HIGH_VALUE_ORDER`. Place this case before the general `OrderPlaced` case and after the empty-items case so empty orders are still reported as invalid.

### Exercise C: Calculate Total Line Item Value

Write a method to compute the total from `LineItem` entries:

```java
static BigDecimal calculateItemsTotal(List<LineItem> items) {
    return items.stream()
            .map(item -> item.unitPrice().amount()
                    .multiply(BigDecimal.valueOf(item.quantity())))
            .reduce(BigDecimal.ZERO, BigDecimal::add);
}
```

Compare the total calculated from the line items against `OrderPlaced.total()`. Define clear rounding and currency policies before using this in real business logic.

### Exercise D: Separate Formatters from the Dispatcher

Move per-event formatting into dedicated methods such as `describeOrder`, `describePayment`, and `describeShipment`. Keep the switch responsible only for dispatching and deconstructing data.

The goal is to balance the conciseness of pattern matching with maintainability as per-event logic grows.

## 14. Common Mistakes

| Mistake | Cause | How to Fix |
|---|---|---|
| Using `instanceof` and manual casts in every branch | Not utilizing pattern switch and record patterns | Use a switch pattern to dispatch and destructure |
| Placing a general case before a guarded case | The general case can shadow the specific case or cause a pattern dominance error | Place specific cases first |
| Forgetting to handle a new sealed interface subtype | The switch expression is no longer exhaustive | Add the missing case and recompile |
| Assuming `default` is always required | A sealed hierarchy can be handled exhaustively | List all subtypes when you want compiler verification |
| Assuming type patterns match null automatically | Type patterns do not match null | Add `case null` or validate input |
| Assuming nested record patterns match null components | Nested patterns fail if a record component is null | Validate invariants or handle null explicitly |
| Leaving mutable collections inside a record | Records only provide shallow immutability | Copy collections using `List.copyOf`/`Set.copyOf` |
| Writing overly long guards | Business rules become hard to read and test | Move complex conditions into a named method |
| Enabling preview flags unnecessarily | Confusing final Java 21 features with preview features | Use JDK 21 and `--release 21` |

## 15. Lab Completion Criteria

The lab is considered complete when:

- [ ] The domain model has a sealed interface and event records.
- [ ] Record constructors validate required data.
- [ ] Collections inside events are defensively copied.
- [ ] The switch expression uses nested record patterns.
- [ ] There are at least two `when` guard clauses.
- [ ] There is an explicit policy for `null`.
- [ ] The switch exhaustively handles all permitted event types.
- [ ] The program compiles with `javac --release 21`.
- [ ] Output matches the expected data.
- [ ] You tested adding a subtype to observe the compiler detecting missing cases.

## 16. Lab Conclusion

Nested record patterns express the domain's data structure directly, while pattern matching for switch selects behavior based on a record's type and contents. Combined with sealed interfaces, these features produce a data processor with clear structure and compiler-assisted exhaustiveness checking.

In Java 21, record patterns and pattern matching for switch are finalized features. You can use them in production code without preview flags. Keep record models with clear invariants, place specific guards before general cases, handle null intentionally, and leverage sealed hierarchies so the compiler detects event model changes.

## References

- [Oracle Java SE 21 — Record Classes](https://docs.oracle.com/en/java/javase/21/language/records.html)
- [Oracle Java SE 21 — Pattern Matching for switch](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html)
- [Oracle Java SE 21 — Record Patterns](https://docs.oracle.com/en/java/javase/21/language/record-patterns.html)
- [JEP 440 — Record Patterns (Final)](https://openjdk.org/jeps/440)
- [JEP 441 — Pattern Matching for switch (Final)](https://openjdk.org/jeps/441)
- [JEP 409 — Sealed Classes](https://openjdk.org/jeps/409)
